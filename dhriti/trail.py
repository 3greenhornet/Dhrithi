"""The trail: what the operator searched and asked, as two-word topics.

One list for searches, AI chats and YouTube. An entry holds the time, the
place, a topic from trail_topics (never the text itself), how far it is from
the entry before, and whether it served a focus goal. It is shown by the
pill (extension/focus_bar.js), the popup and the page /trail.

- Naming is done by the local model. When FocusJudge already asked the
  online model about a text, that answer also picks the topic: the trail
  itself never sends anything online.
- Text that hits the block list or reads as explicit gets no entry.
- Private windows have a trail of their own, in memory only.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from .semantic import SidecarClient, dot, normalize
from .trail_topics import TOPICS, related

OTHER = "Other topic"
NAME_FROM = 0.50        # below this the local model is guessing (50 sample searches, 2026-12-23)
SURE_FROM = 0.60        # from here the online answer may not rename it: knowing the goal, it called panda tails "Data analysis"
CLOSE_FROM = 0.62       # "pandas have tails" / "pandas groupby" is 0.60 and is a jump
GAP = 30 * 60           # a longer break starts a new trail
JUMPS = 3               # jumps in a row, none of them on a goal, before the pill asks
_lock, _naming = threading.RLock(), threading.Lock()
_topic_vecs: list = []
_live: Dict[str, dict] = {}       # entry id -> {"h": text hash, "vec", "key"}; memory only
_private: List[dict] = []
_hushed: Dict[str, float] = {}    # hashes of blocked texts; memory only
_calm: Dict[bool, float] = {}     # private? -> when the operator answered the last reminder
# "explain that again", "why?", "give an example": about whatever the chat was about
FOLLOW_UP = re.compile(r"\b(it|this|that|these|those|above|again|more|examples?|continue|simpler|shorter|longer|next|yes|no|ok|okay|why|mean)\b", re.I)
FIELDS = "id, at, surface, place, topic, step, mark, goal, points, h"


def text_hash(text: str) -> str:
    return hashlib.sha256(" ".join(str(text or "").lower().split()).encode()).hexdigest()


class Trail:
    def __init__(self, home: Path, client: Optional[SidecarClient] = None, now=time.time):
        self.home, self.now = Path(home), now
        self.client = client or SidecarClient(self.home, timeout=8)
        self.path = self.home / "trail.sqlite3"

    # ------------------------------------------------------------- store
    def _run(self, sql: str, args=()) -> List[dict]:
        with _lock:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                c.row_factory = sqlite3.Row
                c.execute("CREATE TABLE IF NOT EXISTS trail (id TEXT PRIMARY KEY, at REAL, surface TEXT, place TEXT,"
                          " topic TEXT, step TEXT, mark TEXT, goal TEXT, points TEXT, h TEXT)")
                rows = [dict(r) for r in c.execute(sql, args).fetchall()]
                c.commit()
                return rows
            finally:
                c.close()

    def _save(self, e: dict, private: bool) -> None:
        if private:
            _private[:] = [x for x in _private if x["id"] != e["id"] and x["at"] > self.now() - 3600] + [e]
            _private.sort(key=lambda x: x["at"])
        else:
            self._run(f"INSERT OR REPLACE INTO trail ({FIELDS}) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      [json.dumps(e[k]) if k == "points" else e[k] for k in FIELDS.split(", ")])

    def _last(self, private: bool, n: int = 40) -> List[dict]:
        """Newest last."""
        if private:
            return [dict(x) for x in _private if x["at"] > self.now() - 3600][-n:]
        rows = self._run(f"SELECT {FIELDS} FROM trail ORDER BY at DESC LIMIT ?", (n,))
        return [{**r, "points": json.loads(r["points"] or "[]")} for r in reversed(rows)]

    def _get(self, eid: str, private: bool) -> Optional[dict]:
        if private:
            return next((dict(x) for x in _private if x["id"] == eid), None)
        rows = self._run(f"SELECT {FIELDS} FROM trail WHERE id=?", (eid,))
        return {**rows[0], "points": json.loads(rows[0]["points"] or "[]")} if rows else None

    # ------------------------------------------------------------ naming
    def _name(self, vecs: List[list]) -> List[tuple]:
        with _naming:       # two requests at once must not both fill the list
            if not _topic_vecs:
                _topic_vecs.extend(self._topics())
        names, out = list(TOPICS), []
        for v in vecs:
            score, i = max((dot(v, t), i) for i, t in enumerate(_topic_vecs))
            out.append((names[i] if score >= NAME_FROM else OTHER, score))
        return out

    def _topics(self) -> List[list]:
        """The topics' vectors: slow to compute on a busy laptop, so once, then from disk."""
        words = list(TOPICS.values())
        f = self.home / "trail_topics.json"
        key = hashlib.sha256("|".join(words).encode()).hexdigest()
        probe = self.client.embed(words[:1], kind="plain")[0]     # another model means other vectors
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d["key"] == key and len(d["vecs"]) == len(words) and dot(normalize(probe), d["vecs"][0]) > 0.99:
                return d["vecs"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        patient = SidecarClient(self.home, timeout=60) if isinstance(self.client, SidecarClient) else self.client
        vecs = [normalize(v) for i in range(0, len(words), 12) for v in patient.embed(words[i:i + 12], kind="plain")]
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps({"key": key, "vecs": [[round(x, 6) for x in v] for v in vecs]}), encoding="utf-8")
        tmp.replace(f)
        return vecs

    def _step(self, topic: str, vec, prev: Optional[dict], at: float) -> str:
        """start | same | close | jump | unclear (or back, set by add): how far from the entry before."""
        if prev is None or at - prev["at"] > GAP:
            return "start"
        if topic == prev["topic"] and topic != OTHER:
            return "same"
        if related(topic, prev["topic"]) and topic != OTHER:
            return "close"
        before = (_live.get(prev["id"]) or {}).get("vec")
        if vec and before and dot(vec, before) >= CLOSE_FROM:
            return "close"
        return "unclear" if OTHER in (topic, prev["topic"]) else "jump"

    # ----------------------------------------------------------- writing
    def add(self, text: str, surface: str, place: str = "", key: str = "", private: bool = False, hidden=None) -> dict:
        """hidden(text, vec) -> True when the text may not leave any trace here."""
        text = " ".join(str(text or "").split())[:1500]
        if not text:
            raise ValueError("empty text")
        h, now = text_hash(text), self.now()
        for k in [k for k, t in _hushed.items() if now - t > 3600]:
            _hushed.pop(k)
        if h in _hushed:
            return {"entry": None, "hidden": True}
        recent = [e for e in self._last(private) if now - e["at"] < 600]
        again = next((e for e in reversed(recent) if (_live.get(e["id"]) or {}).get("h") == h and e["surface"] == surface), None)
        if again and again["id"] == recent[-1]["id"]:
            return {"entry": again, "hidden": False}      # the same page reloaded
        vec = normalize(self.client.embed([text], kind="plain")[0])
        if hidden and hidden(text, vec):
            return {"entry": None, "hidden": True}
        topic, score = self._name([vec])[0]
        weak = False
        with _lock:
            if h in _hushed:
                return {"entry": None, "hidden": True}
            last = self._last(private)
            prev = last[-1] if last else None
            if surface == "chat" and (topic in (OTHER, "Small talk") or (len(text.split()) <= 8 and FOLLOW_UP.search(text))):
                weak = True        # the answer may still name it better: see mark()
                same = next((e for e in reversed(last) if key and (_live.get(e["id"]) or {}).get("key") == key), None)
                topic = same["topic"] if same else topic
            e = {"id": uuid.uuid4().hex[:12], "at": now, "surface": str(surface)[:20], "place": str(place)[:60], "topic": topic,
                 "step": "back" if again else self._step(topic, vec, prev, now), "mark": "pending", "goal": "", "points": [], "h": ""}
            _live[e["id"]] = {"h": h, "vec": vec, "key": key, "weak": weak, "sure": score >= SURE_FROM and not weak}
            while len(_live) > 300:
                _live.pop(next(iter(_live)))
            self._save(e, private)
        return {"entry": e, "hidden": False}

    def mark(self, eid: str, verdict: str, goal: str = "", h: str = "", topic: str = "", points=None, private: bool = False) -> None:
        with _lock:
            e = self._get(eid, private)
            if not e:
                return
            if (_live.get(eid) or {}).get("sure"):
                topic = ""
            e["mark"] = verdict if verdict in ("on", "off", "unsure") else "none"
            e["goal"], e["h"] = (goal if verdict == "on" else "")[:200], h or e["h"]
            if points:
                if not topic and (_live.get(eid) or {}).get("weak") and points[0] in TOPICS:
                    topic = points[0]
                e["points"] = points[:3]
                e["points"] = [p for p in e["points"] if p != (topic or e["topic"])]
            if topic in TOPICS and topic != e["topic"]:
                e["topic"] = topic
                if e["step"] == "back":
                    return self._save(e, private)
                before = [x for x in self._last(private) if x["at"] < e["at"] and x["id"] != eid]
                e["step"] = self._step(topic, (_live.get(eid) or {}).get("vec"), before[-1] if before else None, e["at"])
            self._save(e, private)

    def points(self, reply: str, main: str) -> List[str]:
        """Up to three topics a chat answer covers (local model)."""
        lines = [x.strip()[:220] for x in str(reply or "").splitlines() if len(x.strip()) >= 25]
        if not lines:
            return []
        lines = lines[::max(1, len(lines) // 10)][:10]
        n: Dict[str, int] = {}
        for t, _ in self._name([normalize(v) for v in self.client.embed(lines, kind="plain")]):
            if t not in (OTHER, "Small talk"):
                n[t] = n.get(t, 0) + 1
        need = 2 if len(lines) >= 5 else 1
        return [t for t in sorted(n, key=lambda t: -n[t]) if n[t] >= need and t != main][:3]

    def hush(self, text: str) -> None:
        """A check found this text blocked: no entry now, and none later."""
        h = text_hash(text)
        with _lock:
            _hushed[h] = self.now()
            gone = [i for i, m in _live.items() if m["h"] == h]
            for i in gone:
                self.drop(i)

    def drop(self, eid: str) -> None:
        with _lock:
            _live.pop(eid, None)
            _private[:] = [x for x in _private if x["id"] != eid]
            if self.path.exists():
                self._run("DELETE FROM trail WHERE id=?", (eid,))

    def clear(self, day: str) -> int:
        a, b = _bounds(day)
        n = self._run("SELECT COUNT(*) AS n FROM trail WHERE at>=? AND at<?", (a, b))[0]["n"]
        self._run("DELETE FROM trail WHERE at>=? AND at<?", (a, b))
        return n

    def calm(self, private: bool = False) -> None:
        _calm[private] = self.now()

    # ----------------------------------------------------------- reading
    def run(self, private: bool = False) -> dict:
        """The unbroken row of jumps that ends at the newest entry."""
        last, now = self._last(private), self.now()
        jumps, topics, first = 0, [], None
        if last and last[-1]["step"] == "jump" and last[-1]["mark"] != "on" and now - last[-1]["at"] < GAP:
            for e in reversed(last):
                if e["at"] <= _calm.get(private, 0):
                    break
                first = e
                if e["topic"] not in topics:
                    topics.insert(0, e["topic"])
                jumps += e["step"] == "jump" and e["mark"] != "on"
                if e["mark"] == "on" or e["step"] == "start":
                    break
        return {"jumps": jumps, "topics": len(topics), "minutes": round((last[-1]["at"] - first["at"]) / 60) if first else 0,
                "from": {"id": first["id"], "topic": first["topic"]} if first else None,
                "ask": jumps >= JUMPS and last[-1]["mark"] != "pending"}

    def state(self, private: bool = False) -> dict:
        last = [e for e in self._last(private, 12) if self.now() - e["at"] < 3 * 3600]
        return {"recent": last[-3:], "run": self.run(private)}

    def day(self, day: str = "") -> dict:
        day = day or _dt.date.fromtimestamp(self.now()).isoformat()
        a, b = _bounds(day)
        rows = self._run(f"SELECT {FIELDS} FROM trail WHERE at>=? AND at<? ORDER BY at", (a, b))
        days = [r["d"] for r in self._run("SELECT DISTINCT date(at,'unixepoch','localtime') AS d FROM trail ORDER BY d DESC LIMIT 400")]
        return {"day": day, "days": days, "entries": [{**r, "points": json.loads(r["points"] or "[]")} for r in rows]}


def _bounds(day: str):
    d = _dt.datetime.strptime(str(day), "%Y-%m-%d")
    return d.timestamp(), (d + _dt.timedelta(days=1)).timestamp()
