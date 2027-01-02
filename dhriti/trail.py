"""The trail: what the operator searched and asked, as a tree of short names.

One list for searches, AI chats and YouTube. An entry holds the time, the
place, a topic from trail_topics (never the text itself), how far it is from
the entry before, and whether it served a focus goal. It is shown by the
pill (extension/focus_bar.js), the popup and the page /trail.

What led to what: `parent` is the entry this one came from, `link` says how,
`sure` is fact (the operator clicked from one to the other) | clear | maybe |
you (corrected by hand). The browser's own evidence comes first, then the
local model (same subject), then Groq (trail_links.py), which also gives a
short `label` and one `guess` sentence. This file keeps the tree, the times
and the counts; the model only proposes links. A branch is an entry without
a parent plus everything under it; marks on a branch (`flag`, `said`) are
stored on that first entry.

- Naming is done by the local model. When FocusJudge already asked the
  online model about a text, that answer also picks the topic.
- Links: link_waiting() sends queued searches and chat questions to Groq when
  the switch trail_links is on. Videos and private windows are never queued.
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

from .chat_context import read
from .chats import conv_id
from .doing import HAND, KINDS, handed, kind_of
from .semantic import SidecarClient, dot, normalize
from .trail_links import Busy, ask_prompt, keep_not, prompt, scrub, tidy
from .trail_topics import TOPICS, related

OTHER = "Other topic"
NAME_GAP, NAME_SURE = 0.03, 0.65     # a name of a person or a film lies a little near everything ("Physics 57, Biology 56"): then it is no subject.
                                     # 25 ordinary searches and 20 names, 2026-12-24: nonsense 14 -> 2, wrong 3 -> 0, right stays 22
NAME_FROM = 0.55        # below this the local model is guessing (50 sample searches, 2026-12-23)
SHORT_FROM = 0.68       # 1-2 word bare strings ("Inter", "Merriweather") are ambiguous; abstain unless very clear
CHAT_DUP_WINDOW = 900   # identical chat prompt re-captured on tab refocus/scroll within 15 min is one capture
SURE_FROM = 0.60        # from here the online answer may not rename it: knowing the goal, it called panda tails "Data analysis"
VIDEO_FROM = 0.58       # titles say more than searches: 17 of 22 related pairs, the strangers it joined were two coding courses (2026-12-24)
CLOSE_FROM = 0.62       # "pandas have tails" / "pandas groupby" is 0.60 and is a jump
GAP = 30 * 60           # a longer break starts a new trail
EVENING = 20            # the hour from which the pill shows the day once; changed on the trail page
JUMPS = 2               # two consecutive unconfirmed topic jumps, none marked on the active goal, before Butler asks
STALE = 2 * 86400       # so long an unanswered question is dropped; what it asked about stays "not sure"
REACH = 3 * 3600        # how far back something may still have led to a new search
_lock, _naming, _linking = threading.RLock(), threading.Lock(), threading.Lock()
_queue: List[str] = []            # entry ids waiting for Groq; memory only, like their texts in _live
_wait = {"until": 0.0, "failed": 0}
_topic_vecs: list = []
_live: Dict[str, dict] = {}       # entry id -> {"h": text hash, "vec", "key"}; memory only
_private: List[dict] = []
_hushed: Dict[str, float] = {}    # hashes of blocked texts; memory only
_calm: Dict[bool, float] = {}     # private? -> when the operator answered the last reminder
# "explain that again", "why?", "give an example": about whatever the chat was about
FOLLOW_UP = re.compile(r"\b(it|this|that|these|those|above|again|more|examples?|continue|simpler|shorter|longer|next|yes|no|ok|okay|why|mean)\b", re.I)
DOMAINS = (
    "Software & AI",
    "Design & Media",
    "Fiction & Entertainment",
    "Knowledge & Science",
    "Philosophy & Religion",
    "Career & Work",
    "Personal & Life",
    "Learning",
    "Other",
)
FIELDS = "id, at, surface, place, topic, step, mark, goal, points, h, parent, also, link, sure, move, label, guess, secs, flag, said, worth, kind, ask, title, chat, domain, project"
ADDED = {"secs": "REAL DEFAULT 0", **{k: "TEXT DEFAULT ''" for k in ("parent", "also", "link", "sure", "move", "label", "guess", "flag", "said", "worth", "kind", "ask", "title", "chat", "domain", "project")}}
_ready: set = set()               # database files whose columns were checked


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
                c.execute("CREATE TABLE IF NOT EXISTS ask (root TEXT, at REAL, answered REAL)")
                c.execute("CREATE TABLE IF NOT EXISTS no (entry TEXT, parent TEXT, at REAL, PRIMARY KEY (entry, parent))")
                if str(self.path) not in _ready:
                    have = {r[1] for r in c.execute("PRAGMA table_info(trail)")}
                    for k, kind in ADDED.items():
                        if k not in have:
                            c.execute(f"ALTER TABLE trail ADD COLUMN {k} {kind}")
                    _ready.add(str(self.path))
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
            self._run(f"INSERT OR REPLACE INTO trail ({FIELDS}) VALUES ({','.join('?' * len(FIELDS.split(', ')))})",
                      [json.dumps(e[k]) if k == "points" else e.get(k, "") for k in FIELDS.split(", ")])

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
    def _name(self, vecs: List[list], texts: Optional[List[str]] = None) -> List[tuple]:
        with _naming:       # two requests at once must not both fill the list
            if not _topic_vecs:
                _topic_vecs.extend(self._topics())
        names, out = list(TOPICS), []
        for idx, v in enumerate(vecs):
            (score, i), *rest = sorted(((dot(v, t), i) for i, t in enumerate(_topic_vecs)), reverse=True)[:2]
            raw = texts[idx] if texts and idx < len(texts) else ""
            short = bool(raw) and len(str(raw).split()) <= 2
            floor = SHORT_FROM if short else NAME_FROM
            clear = score >= floor and (score >= NAME_SURE or not rest or score - rest[0][0] >= NAME_GAP)
            out.append((names[i] if clear else OTHER, score))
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
    def add(self, text: str, surface: str, place: str = "", key: str = "", private: bool = False, hidden=None,
            came_from: str = "", online: bool = False, context=None) -> dict:
        """hidden(text, vec) -> True when the text may not leave any trace here.
        came_from: the entry whose page was clicked to get here. online: may be queued for Groq.
        context: the chat's first and last exchanges as they stand on the page (chat_context.py)."""
        text = " ".join(str(text or "").split())[:1500]
        if not text:
            raise ValueError("empty text")
        h, now = text_hash(text), self.now()
        for k in [k for k, t in _hushed.items() if now - t > 3600]:
            _hushed.pop(k)
        if h in _hushed:
            return {"entry": None, "hidden": True}
        recent = [e for e in self._last(private) if now - e["at"] < CHAT_DUP_WINDOW]
        again = next((e for e in reversed(recent) if (_live.get(e["id"]) or {}).get("h") == h and e["surface"] == surface), None)
        if again and (again["id"] == recent[-1]["id"] or (surface == "chat" and again["place"] == str(place)[:60])):
            return {"entry": again, "hidden": False}      # the same page reloaded or chat tab refocused
        vec = normalize(self.client.embed([text], kind="plain")[0])
        if hidden and hidden(text, vec):
            return {"entry": None, "hidden": True}
        topic, score = self._name([vec], texts=[text])[0]
        try:
            kind = HAND if surface == "chat" and handed(text) else kind_of(self.client, vec, text, "" if topic == OTHER else topic, self.home)
        except Exception:               # the examples are still being prepared: not clear, the entry stays
            kind = ""
        weak, same = False, None
        talk = read(self.client, text, context, vec) if surface == "chat" and context else None
        about = began = OTHER
        if talk:
            names = [t for t, _ in self._name(talk["vecs"][::-1] + [talk["first"]])]        # the newest first
            about = next((t for t in names[:-1] if t not in (OTHER, "Small talk")), OTHER)
            began = names[-1] if names[-1] not in (OTHER, "Small talk") else about
        with _lock:
            if h in _hushed:
                return {"entry": None, "hidden": True}
            last = self._last(private)
            prev = last[-1] if last else None
            chat = conv_id(key) if surface == "chat" and key else ""
            if chat:            # stored, so a restart in the middle of a chat does not cut it in two
                same = next((e for e in reversed(last) if e["chat"] == chat), None) or self._of_chat(chat, private)
            if talk:
                if talk["rel"] == "on" and topic != (same["topic"] if same else about) and (score < SURE_FROM or topic == "Small talk"):
                    topic = same["topic"] if same else about         # a short question inside a chat has the chat's subject
                weak = topic == OTHER
                if same and talk["rel"] == "on" and not kind:
                    kind = same["kind"].rstrip("!")
            elif surface == "chat" and (topic in (OTHER, "Small talk") or (len(text.split()) <= 8 and FOLLOW_UP.search(text))):
                weak = True        # the answer may still name it better: see mark()
                if same and same.get("mark") != "off" and (topic == "Small talk" or (len(text.split()) <= 8 and FOLLOW_UP.search(text))):
                    topic = same["topic"]
            e = {"id": uuid.uuid4().hex[:12], "at": now, "surface": str(surface)[:20], "place": str(place)[:60], "topic": topic,
                 "step": "back" if again else self._step(topic, vec, prev, now), "mark": "pending", "goal": "", "points": [], "h": "",
                 "parent": "", "also": "", "link": "", "sure": "", "move": "", "label": "", "guess": "", "secs": 0, "flag": "", "said": "", "worth": "",
                 "kind": kind, "ask": "", "title": "", "chat": chat, "domain": "", "project": ""}
            if surface == "youtube":
                e["label"] = short_title(text)
                if score < SURE_FROM:
                    e["topic"] = OTHER             # "Life inside a coffin home" was filed under horror
            _live[e["id"]] = {"h": h, "vec": vec, "key": key, "weak": weak, "sure": score >= SURE_FROM and not weak, "video": surface == "youtube",
                              "text": "" if private or surface == "youtube" else scrub(text)}
            near = [x for x in last if now - x["at"] < REACH]
            clicked = next((x for x in near if x["id"] == came_from), None)
            if again:
                e.update(parent=again["id"], link="again", sure="fact", move="deeper", label=again["label"], guess=again["guess"])
            elif talk and same:
                gone, home = talk["rel"] == "away", talk["rel"] == "back"
                up = next((x for x in last if x["chat"] == chat), same) if home else same
                e.update(parent=up["id"], link="same chat", sure="clear", move="away" if gone else "deeper",
                         step="jump" if gone else "back" if home or not prev or prev["id"] != same["id"] else "same" if topic == same["topic"] else "close")
                if not gone and topic == up["topic"]:
                    e.update(label=up["label"], guess=up["guess"])
            elif talk and talk["rel"] == "away":
                e.update(step="jump")          # the chat is older than the trail: nothing here to link it to
            elif same:
                shifted = topic != same["topic"] and topic not in (OTHER, "Small talk") and score >= SURE_FROM
                e.update(
                    parent=same["id"],
                    link="same chat",
                    sure="clear",
                    move="away" if shifted else "deeper",
                    step="jump" if shifted else e["step"],
                    label="" if shifted else same["label"],
                    guess="" if shifted else same["guess"],
                )
            elif clicked:
                e.update(parent=clicked["id"], link="clicked from there", sure="fact", move="deeper" if self._near(e, clicked) else "away")
            else:
                self._link_here(e, near)
            if talk:
                _live[e["id"]].update(fixed=bool(same) or talk["rel"] == "away", talk={"rel": talk["rel"], "turns": talk["turns"], "about": "" if about == OTHER else about, "began": "" if began == OTHER else began})
            if online and _live[e["id"]]["text"] and not again and not e["label"] and not same:
                _queue.append(e["id"])
                del _queue[:-12]
            while len(_live) > 300:
                _live.pop(next(iter(_live)))
            self._save(e, private)
        return {"entry": e, "hidden": False}

    def rekey(self, was: str, key: str, private: bool) -> None:
        a, b = conv_id(was), conv_id(key)
        with _lock:
            for x in _private if private else ():
                if x["chat"] == a:
                    x["chat"] = b
            if not private:
                self._run("UPDATE trail SET chat=? WHERE chat=?", (b, a))

    def _of_chat(self, chat: str, private: bool) -> Optional[dict]:
        if private:
            return next((dict(x) for x in reversed(_private) if x["chat"] == chat), None)
        rows = self._run(f"SELECT {FIELDS} FROM trail WHERE chat=? ORDER BY at DESC LIMIT 1", (chat,))
        return {**rows[0], "points": json.loads(rows[0]["points"] or "[]")} if rows else None

    def _chats_due(self) -> str:
        from .chats import Chats
        return Chats(self.home, now=self.now).due() if (self.home / "chats.sqlite3").exists() else ""

    def from_chat(self, view: dict) -> None:
        """A chat was read as a whole (chats.py): its entries here get their line's subject, their own short name and their place in it."""
        lines = {l["line"]: l for l in view["lines"]}
        us = [u for u in view["units"] if u["line"] in lines]
        named = {n: l for n, l in lines.items() if l["aim"]}
        topics = {}
        if named:
            for n, (t, _) in zip(named, self._name([normalize(v) for v in self.client.embed([f"{l['name']}. {l['aim']}" for l in named.values()], kind="plain")])):
                topics[n] = t if t != "Small talk" else OTHER
        with _lock:
            rows = {r["id"]: {**r, "points": json.loads(r["points"] or "[]")} for r in self._run(f"SELECT {FIELDS} FROM trail WHERE chat=?", (view["id"],))}
            last_of: Dict[int, str] = {}
            before = None
            for i, u in enumerate(us):
                e, l = rows.get(u["id"]), lines[u["line"]]
                if not e:
                    continue
                back = u["line"] in last_of
                llm_fixed = bool((_live.get(e["id"]) or {}).get("llm_topic"))
                if u["line"] in topics and not llm_fixed and e["sure"] != "you":
                    e["topic"] = topics[u["line"]]
                elif back and e["topic"] == OTHER and not llm_fixed:
                    e["topic"] = rows[last_of[u["line"]]]["topic"]
                e["label"] = u["about"] or e["label"]
                e["guess"] = l["aim"] and (l["aim"][:1].upper() + l["aim"][1:])
                if e["sure"] not in ("fact", "you") and not (i == 0 and not back):          # the first message of the chat may come from a search or a video
                    up = last_of.get(u["line"]) or last_of.get(l["up"], "")
                    if before or up:
                        e.update(parent=up, also="", link=("same chat" if back else "grew out of it, same chat") if up else "", sure=("you" if u["hand"] else "clear") if up else "",
                                 move=("deeper" if back else "away") if up else "",
                                 step=("same" if before["line"] == u["line"] else "back") if back and before else "jump")
                if not back and l["name"] and l["aim"] and not e["ask"]:
                    e["ask"] = f"0|{l['name']}"
                last_of[u["line"]], before = e["id"], u
                _live.setdefault(e["id"], {"h": "", "vec": None, "key": "", "weak": False, "sure": True, "video": False, "text": ""})["fixed"] = True
                self._save(e, False)

    # -------------------------------------------------------------- links
    def _near(self, a: dict, b: dict) -> bool:
        va, vb = ((_live.get(x["id"]) or {}).get("vec") for x in (a, b))
        return (a["topic"] != OTHER and related(a["topic"], b["topic"])) or bool(va and vb and dot(va, vb) >= (VIDEO_FROM if "youtube" in (a["surface"], b["surface"]) else CLOSE_FROM))

    def _link_here(self, e: dict, near: List[dict]) -> None:
        """The local model's part: the same subject, the newest first. It cannot know that Bond drives an Aston Martin."""
        if e["surface"] == "youtube":       # the closest one, not the newest
            me = (_live.get(e["id"]) or {}).get("vec")
            near = sorted(near, key=lambda x: dot(me, (_live.get(x["id"]) or {}).get("vec") or [0.0] * len(me))) if me else near
        newest = max(near, key=lambda x: x["at"])["id"] if near else ""
        comp_rx = re.compile(r"\b(java|sql|python|c\+\+|c|js|javascript)\s+(compiler|editor|ide|playground)\b", re.I)
        for x in reversed(near):
            # Never weld an unrelated AI chat onto a quick compiler search unless the chat actually mentions coding/that language.
            if {e["surface"], x["surface"]} == {"search", "chat"}:
                srch = e if e["surface"] == "search" else x
                chat = x if e["surface"] == "search" else e
                m_comp = comp_rx.search(f"{srch.get('text', '')} {srch.get('label', '')}")
                if m_comp:
                    lang = re.escape(m_comp.group(1).lower())
                    chat_txt = f"{chat.get('text', '')} {chat.get('label', '')}".lower()
                    if not re.search(rf"\b({lang}|code|coding|compile|compiler|program|query|syntax|error|array|loop|select|join)\b", chat_txt):
                        continue
            if self._near(e, x):
                e.update(parent=x["id"], link="same subject", sure="maybe", move="deeper")
                if x["id"] != newest and e["step"] in ("jump", "unclear"):
                    e["step"] = "back"
                return

    def link_waiting(self, ask, clean=lambda t: True, note=lambda eid, said, after, shown: None) -> dict:
        """Send what is queued in one request. ask(prompt) -> items; clean(text) -> may be shown."""
        with _linking:
            now = self.now()
            if now < _wait["until"]:
                return {"wait": round(_wait["until"] - now)}
            with _lock:
                ids = [i for i in _queue if i in _live][:6]
                # a video goes by its topic; without a certain one it misleads (5 of 10 links wrong, 1 when left out)
                rows = [r for r in self._last(False) if now - r["at"] < REACH and (r["surface"] != "youtube" or r["topic"] != OTHER)]
                new = [r for r in rows if r["id"] in ids]
                if not new:
                    _queue.clear()
                    return {}
                old = [r for r in rows if r["id"] not in ids and r["at"] < new[-1]["at"] and r["link"] != "again"][-14:]
                old = [r for r in self.parked() if r["id"] not in {x["id"] for x in old}][:4] + old
            num = {r["id"]: n for n, r in enumerate(sorted(old + new, key=lambda r: r["at"]), 1)}
            by = {n: r for r in old + new for n in [num[r["id"]]]}
            def row(r):
                text = (_live.get(r["id"]) or {}).get("text") or (r["label"] if r["surface"] != "youtube" else "") or r["topic"]
                return {"n": num[r["id"]], "text": text, "from": num.get(r["parent"]) if r not in new or r["sure"] in ("fact", "you") else None,
                        "kind": {"chat": "asked an AI", "youtube": "a video about"}.get(r["surface"], "search")}
            said = {num[r["id"]]: r["said"] for r in old if r["said"]}
            key = lambda r: num[r["id"]]
            try:
                items = ask(prompt([row(r) for r in sorted(old, key=key)], [row(r) for r in sorted(new, key=key)], said, topics=list(TOPICS), domains=list(DOMAINS)))
            except Busy as b:
                _wait["until"] = self.now() + b.wait
                return {"wait": round(b.wait)}
            except Exception as x:      # no key, no network, a broken answer: the local links stay
                _wait["failed"] += 1
                hold = 60 if _wait["failed"] < 3 else 600       # they stay in the queue and are asked again, less often; the gear rests meanwhile
                _wait["until"] = self.now() + hold
                return {"error": type(x).__name__, "wait": hold}
            _wait["failed"] = 0
            got = {i["n"]: i for i in items if isinstance(i.get("n"), int)}
            with _lock:
                for r in new:
                    if r["id"] in _queue:
                        _queue.remove(r["id"])
                    if num[r["id"]] in got:
                        self._take(r["id"], got[num[r["id"]]], num, by, clean)
                        note(r["id"], got[num[r["id"]]], self._get(r["id"], False), {num[x["id"]]: row(x)["text"] for x in old + new})
            return {"linked": len(got)}

    def name_question(self, ask, clean=lambda t: True) -> None:
        """The question underneath the newest branch: from three searches or chats on, again when it doubled."""
        with _linking:
            if self.now() < _wait["until"] or not (last := self._last(False, 1)):
                return
            rows = self.branch(last[0]["id"])
            told = [t for r in rows if r["surface"] != "youtube" and r["link"] != "again" for t in [(_live.get(r["id"]) or {}).get("text") or r["label"]] if t]
            root = rows[0] if rows else None
            if not root or root["title"] or len(told) < 3 or len(told) < 2 * int(root["ask"].split("|")[0] or 0):
                return
            try:
                got = ask(ask_prompt(told[:4] + told[4:][-10:]))
            except Busy as b:
                _wait["until"] = self.now() + b.wait
                return
            except Exception:
                return
            q = tidy(got[0].get("ask"), 12, 80) if got else ""
            with _lock:
                if fresh := self._get(root["id"], False):
                    self._save({**fresh, "ask": f"{len(told)}|{q if q and clean(q) else ''}"}, False)

    def _take(self, eid: str, i: dict, num: dict, by: dict, clean) -> None:
        """One proposed link. The code decides whether it can stand."""
        e = self._get(eid, False)
        if not e:
            return
        text = lambda k, w, c: (lambda s: s if s and clean(s) else "")(tidy(i.get(k), w, c))
        e["label"], e["guess"] = (x[:1].upper() + x[1:] for x in (text("label", 4, 28), text("guess", 18, 120)))
        e["label"] = keep_not((_live.get(eid) or {}).get("text", ""), e["label"])
        older = lambda n: by[n]["id"] if isinstance(n, int) and n in by and n < num[eid] and self._get(by[n]["id"], False) else ""
        away = i.get("move") != "deeper"
        if e["sure"] == "fact":
            e["move"] = "away" if away else "deeper"
            e["link"] = text("link", 8, 48) or e["link"]
        elif (_live.get(eid) or {}).get("fixed"):
            pass            # the whole conversation was read here; Groq saw only the questions
        elif e["sure"] != "you":
            p = older(i.get("parent")) if i.get("sure") in ("high", "medium") else ""
            no = {r["parent"] for r in self._run("SELECT parent FROM no WHERE entry=?", (eid,))} if self.path.exists() else set()
            if p and (p in ((_live.get(eid) or {}).get("not") or ()) or p in no):
                p = ""
            if p or not e["parent"] or e["parent"] in {r["id"] for r in by.values()}:       # a video it was not shown: the local link stays
                e.update(parent=p, sure=("clear" if i["sure"] == "high" else "maybe") if p else "", move=("away" if away else "deeper") if p else "",
                         link=text("link", 8, 48) if p else "")
        if not e["parent"] and re.match(r"(started|began|moved)\b", e["guess"], re.I):
            e["guess"] = ""         # nothing led here, so there is no line to tell
        a = older(i.get("also"))
        e["also"] = a if a and a != e["parent"] else ""
        # Open-vocabulary dynamic identity: domain (coarse shelf) + project (free-form, never closed-list) + topic (legacy compat).
        d_cand = str(i.get("domain") or "").strip()
        if d_cand in DOMAINS and i.get("sure") in ("high", "medium"):
            e["domain"] = d_cand
        p_cand = tidy(i.get("project"), 5, 40)
        if p_cand and clean(p_cand) and i.get("sure") in ("high", "medium"):
            e["project"] = p_cand
        t_cand = str(i.get("topic") or "").strip()
        if e["sure"] != "you" and i.get("sure") in ("high", "medium") and (t_cand in TOPICS or t_cand == OTHER):
            if t_cand != e["topic"]:
                e["topic"] = t_cand
                self._sync_screen_topic(eid, t_cand)
            if eid in _live:
                _live[eid]["llm_topic"] = True
                _live[eid]["sure"] = i.get("sure") == "high"
        if not (_live.get(eid) or {}).get("fixed"):
            self._restep(e)
        self._save(e, False)

    def _sync_screen_topic(self, eid: str, topic: str) -> None:
        """Keep screen.sqlite3 span topic aligned with the resolved trail entry topic."""
        sp = self.home / "screen.sqlite3"
        if not eid or not sp.exists():
            return
        try:
            sc = sqlite3.connect(sp, timeout=5)
            try:
                sc.execute("UPDATE span SET topic=? WHERE entry=?", (topic, eid))
                sc.commit()
            finally:
                sc.close()
        except Exception:
            pass

    def _restep(self, e: dict) -> None:
        """A link says more than the distance between two fixed topics."""
        if e["step"] in ("start", "same") or e["link"] == "again":
            return
        before = [x for x in self._last(False) if x["at"] < e["at"] and x["id"] != e["id"]]
        path = self.path_to(e)[:-1]
        home = bool(before) and any(self._near(e, x) for x in path)     # biryani, saffron, sql, biryani again: a return
        if e["parent"] and (e["move"] == "deeper" or home):
            e["step"] = "close" if before and before[-1]["id"] == e["parent"] else "back"
        elif e["parent"] or e["step"] != "close":
            e["step"] = "jump"

    def relink(self, eid: str, parent: str = "", private: bool = False) -> None:
        """The operator's own link; parent "" = connected to nothing."""
        with _lock:
            e, p = self._get(eid, private), self._get(parent, private) if parent else None
            if not e or (parent and (not p or any(x["id"] == eid for x in self.path_to(p, private)))):
                raise ValueError("that would put a branch under itself")
            if e["parent"] and e["parent"] != parent:
                if eid in _live:
                    _live[eid].setdefault("not", []).append(e["parent"])
                if not private:
                    self._run("INSERT OR IGNORE INTO no VALUES (?,?,?)", (eid, e["parent"], self.now()))   # never proposed again, also after a restart
            e.update(parent=parent, also="", link="linked by you" if parent else "", sure="you", move=("deeper" if p and self._near(e, p) else "away") if p else "")
            if not private:
                self._restep(e)
            self._save(e, private)

    def path_to(self, e: dict, private: bool = False) -> List[dict]:
        """From the first entry of the branch to this one; repeats left out."""
        out, seen = [e], {e["id"]}
        while out[0]["parent"] and out[0]["parent"] not in seen:
            p = self._get(out[0]["parent"], private)
            if not p:
                break
            seen.add(p["id"])
            if out[0]["link"] == "again":
                out[0] = {**p, "at": e["at"]} if len(out) == 1 else p
            else:
                out.insert(0, p)
        return out

    def branch(self, eid: str, private: bool = False) -> List[dict]:
        """The first entry of the branch and everything under it, oldest first."""
        e = self._get(eid, private)
        if not e:
            return []
        root = self.path_to(e, private)[0]
        rows = [dict(x) for x in _private] if private else [
            {**r, "points": json.loads(r["points"] or "[]")} for r in self._run(f"SELECT {FIELDS} FROM trail WHERE at>=? ORDER BY at", (root["at"] - 1,))]
        inside = {root["id"]}
        for r in rows:              # a parent is always older than its child, except after relink
            if r["parent"] in inside:
                inside.add(r["id"])
        for _ in range(3):
            inside |= {r["id"] for r in rows if r["parent"] in inside}
        return [r for r in rows if r["id"] in inside]

    def here(self, private: bool = False) -> Optional[dict]:
        """The branch the newest entry is on."""
        last = self._last(private, 1)
        if not last or self.now() - last[0]["at"] > REACH:
            return None
        e, path = last[0], self.path_to(last[0], private)
        rows, root = self.branch(e["id"], private), path[0]
        shown = [x for x, after in zip(path, path[1:] + [None]) if not after or name(after) != name(x) or after["move"] == "away"]
        return {"root": root["id"], "path": [{"id": x["id"], "name": name(x), "mark": x["mark"], "move": x["move"], "sure": x["sure"]} for x in shown],
                "steps": sum(x["move"] == "away" for x in path[1:]), "link": path[-1]["link"], "sure": path[-1]["sure"],
                "guess": root["said"] or e["guess"], "count": sum(r["link"] != "again" for r in rows),
                "secs": round(sum(r["secs"] or 0 for r in rows)), "flag": root["flag"], "title": question(root),
                "know": sum(r["kind"].startswith("know") for r in rows) * 2 > len(rows) and not any(r["mark"] == "on" for r in rows)}

    def set_branch(self, eid: str, private: bool = False, **what) -> List[dict]:
        """flag: "" | purpose | parked | gone; said, title: the operator's own words; worth: yes | no; kind: see doing.py."""
        with _lock:
            rows = self.branch(eid, private)
            if not rows:
                raise ValueError("that entry is gone")
            root = rows[0]
            if what.get("flag") in ("", "purpose", "parked", "gone"):
                root["flag"] = what["flag"]
            if what.get("said") is not None:
                root["said"] = " ".join(str(what["said"]).split())[:160]
            if what.get("title") is not None:
                root["title"] = " ".join(str(what["title"]).split())[:90]
            self._save(root, private)
            if what.get("kind") in KINDS:                  # "!" = corrected by hand, nothing overrides it
                for r in rows:
                    r["kind"] = what["kind"] + "!"
                    self._save(r, private)
            if what.get("worth") in ("yes", "no", ""):     # on every entry, so later branches can be compared by topic
                for r in rows:
                    self._save({**(root if r["id"] == root["id"] else r), "worth": what["worth"] and f"{what['worth']}:{root['id']}"}, private)
            return self.branch(eid, private)

    def parked(self) -> List[dict]:
        rows = self._run(f"SELECT {FIELDS} FROM trail WHERE flag='parked' ORDER BY at DESC LIMIT 30")
        return [{**r, "points": json.loads(r["points"] or "[]")} for r in rows]

    def spent(self, eid: str, seconds: float, private: bool = False) -> None:
        """Seconds the page was really in front, sent by the pill."""
        with _lock:
            e = self._get(eid, private)
            if e:
                self._save({**e, "secs": (e["secs"] or 0) + max(0.0, min(60.0, float(seconds)))}, private)

    def lesson(self, topic: str) -> dict:
        """How earlier branches that wandered to this topic were judged by the operator."""
        n = {"yes": 0, "no": 0}
        if topic != OTHER:
            for r in self._run("SELECT DISTINCT worth FROM trail WHERE topic=? AND worth<>'' AND mark<>'on'", (topic,)):
                n[r["worth"].split(":")[0]] += 1
        return n

    # ----------------------------------------------------------- marking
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
                if not private:
                    self._sync_screen_topic(eid, topic)
                if (_live.get(eid) or {}).get("fixed") or e["step"] == "back" or e["label"] or e["sure"] in ("fact", "you"):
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
        for t, score in self._name([normalize(v) for v in self.client.embed(lines, kind="plain")]):
            if t not in (OTHER, "Small talk") and (score >= SURE_FROM or len(lines) >= 5):      # one or two lines: a guess is not a fact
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
            if eid in _queue:
                _queue.remove(eid)
            for private in (True, False):       # what came from it now hangs on what it came from
                e = self._get(eid, private) if private or self.path.exists() else None
                for r in ([x for x in _private if x["parent"] == eid] if private else self._run(f"SELECT {FIELDS} FROM trail WHERE parent=? OR also=?", (eid, eid))) if e else []:
                    r["points"] = r["points"] if private else json.loads(r["points"] or "[]")
                    r["also"] = "" if r["also"] == eid else r["also"]
                    if r["parent"] == eid:
                        r["parent"] = e["parent"]
                        r["link"], r["sure"] = ("", "maybe") if e["parent"] else ("", "")
                        if not e["parent"] and not r["flag"]:
                            r["flag"], r["said"] = e["flag"], e["said"]
                    self._save(r, private)
            _private[:] = [x for x in _private if x["id"] != eid]
            if self.path.exists():
                self._run("DELETE FROM trail WHERE id=?", (eid,))

    def forget_private(self) -> int:
        """Remove private-window Trail entries held only in process memory."""
        with _lock:
            ids = {str(x.get("id") or "") for x in _private if x.get("id")}
            n = len(ids)
            for eid in ids:
                _live.pop(eid, None)
                if eid in _queue:
                    _queue.remove(eid)
            _private[:] = []
            return n

    def forget_all(self) -> int:
        """Erase persisted and memory-only Trail state, including cached branches."""
        with _lock:
            n = len(_private)
            _private.clear()
            _live.clear()
            _queue.clear()
            _hushed.clear()
            if self.path.exists():
                con = sqlite3.connect(self.path, timeout=10)
                try:
                    con.execute("PRAGMA secure_delete=ON")
                    try:
                        n += int(con.execute("SELECT COUNT(*) FROM trail").fetchone()[0])
                    except sqlite3.Error:
                        pass
                    for table in ("trail", "ask", "no"):
                        try:
                            con.execute(f'DELETE FROM "{table}"')
                        except sqlite3.Error:
                            pass
                    con.commit()
                    con.execute("VACUUM")
                finally:
                    con.close()
            return n

    def clear(self, day: str) -> int:
        a, b = _bounds(day)
        n = self._run("SELECT COUNT(*) AS n FROM trail WHERE at>=? AND at<?", (a, b))[0]["n"]
        self._run("DELETE FROM trail WHERE at>=? AND at<?", (a, b))
        return n

    def calm(self, private: bool = False) -> None:
        if not private and self.path.exists():
            _, first, _, _ = self._stretch(False)          # before _calm moves: the stretch the question was about
            if first:
                self._run("UPDATE ask SET answered=? WHERE root=? AND answered IS NULL", (self.now(), first["id"]))
        _calm[private] = self.now()

    def _may_ask(self, first, newest_at: float, now: float) -> bool:
        """One question about a stretch of wandering, then none about it until something new happened
        (ICE's refractory time, changed for Dhriti; docs/FROM_ICE_AND_HARI.md, 3). The row of an
        unanswered question stands: after two days the ledger reads it as passed over."""
        if not first:
            return True
        root = first["id"]
        rows = self._run("SELECT answered FROM ask WHERE root=? ORDER BY at DESC LIMIT 1", (root,))
        if not rows or (rows[0]["answered"] is not None and newest_at > rows[0]["answered"]):
            self._run("INSERT INTO ask VALUES (?,?,NULL)", (root, now))     # a question stands: once asked, once
            return True
        return rows[0]["answered"] is None

    # ----------------------------------------------------------- reading
    def _stretch(self, private: bool = False) -> tuple:
        """The unbroken row of jumps that ends at the newest entry: (last, its first entry, jumps, topics)."""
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
                if e["mark"] == "on" or e["step"] in ("start", "back"):
                    break
        return last, first, jumps, topics

    def run(self, private: bool = False) -> dict:
        """The unbroken row of jumps that ends at the newest entry."""
        last, first, jumps, topics = self._stretch(private)
        stretch = [e for e in last if first and e["at"] >= first["at"]]
        # With no goal, "off-focus" is not a valid verdict. In one AI chat,
        # two completed exchanges across distinct subjects are enough to show
        # the Springboard path and ask whether the change was intentional.
        no_goal_chat = (len(stretch) >= 2 and
                        all(e["surface"] == "chat" and e["mark"] == "none" for e in stretch))
        ask, why = (1 if no_goal_chat else JUMPS), {"yes": 0, "no": 0}
        if jumps >= 1:
            why = self.lesson(last[-1]["topic"])
            if not no_goal_chat:
                ask += -1 if why["no"] >= 2 and why["no"] > why["yes"] else 2 if why["yes"] >= 2 and why["yes"] > why["no"] else 0
        waiting = bool(last) and last[-1]["id"] in _queue and self.now() >= _wait["until"]
        calm = bool(last) and self.path_to(last[-1], private)[0]["flag"] == "purpose"
        return {"jumps": jumps, "topics": len(topics), "minutes": round((last[-1]["at"] - first["at"]) / 60) if first else 0,
                "from": {"id": first["id"], "topic": first["topic"], "name": name(first)} if first else None,
                "no_goal_chat": no_goal_chat,
                "ask": jumps >= ask and last[-1]["mark"] != "pending" and not waiting and not calm
                        and (private or self._may_ask(first, last[-1]["at"], self.now())),
                "regretted": why["no"] if ask < JUMPS and not no_goal_chat else 0}

    def state(self, private: bool = False) -> dict:
        last = [e for e in self._last(private, 12) if self.now() - e["at"] < 3 * 3600]
        return {"recent": [{**e, "name": name(e)} for e in last[-3:]], "run": self.run(private), "here": self.here(private),
                "linking": not private and (bool(_queue) or bool(self._chats_due())) and self.now() >= _wait["until"],
                "talk": (_live.get(last[-1]["id"]) or {}).get("talk") if last else None,
                "back": (_live.get(last[-1]["id"]) or {}).get("back") if last and not private else None,
                "evening": not private and self._evening_due()}

    # ----------------------------------------------------------- evening
    def evening_set(self, **what) -> dict:
        """{"hour": from when the pill shows the day, "shown": the last day it did}"""
        f, d = self.home / "trail_evening.json", {"hour": EVENING, "shown": ""}
        try:
            d.update(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        if what:
            d.update(what)
            f.write_text(json.dumps(d), encoding="utf-8")
        return d

    def _evening_due(self) -> bool:
        n, d = _dt.datetime.fromtimestamp(self.now()), self.evening_set()
        return n.hour >= d["hour"] and d["shown"] != n.date().isoformat()

    def evening(self) -> Optional[dict]:
        """Today in short, once per evening; None when there is little to say."""
        with _lock:
            if not self._evening_due():
                return None
            day = self.day()
            if not day["short"]:
                return None
            self.evening_set(shown=day["day"])
            return day["short"]

    def _short(self, rows: List[dict], branches: List[dict]) -> Optional[dict]:
        """Where the measured time went, and the change of subject that took the most of it."""
        total = sum(r["secs"] or 0 for r in rows)
        if total < 300:
            return None
        top = sorted((b for b in branches if b["secs"] >= 60), key=lambda b: -b["secs"])
        by, away = {r["id"]: r for r in rows}, None
        root = {}
        for b in branches:
            todo = [b["top"]]
            while todo:
                n = todo.pop()
                root[n["id"]] = b
                todo += n["children"]
        for i, r in enumerate(rows):
            b = root.get(r["id"])
            if not b or b["flag"] == "purpose" or b["worth"] == "yes" or r["mark"] == "on" or r["link"] == "again":
                continue
            left = by.get(r["parent"]) if r["parent"] else rows[i - 1] if i else None
            if not left or name(left) == name(r) or not (r["move"] == "away" if r["parent"] else r["step"] == "jump"):
                continue
            under, secs = {r["id"]}, 0
            for x in rows[i:]:
                if x["id"] in under or x["parent"] in under:
                    under.add(x["id"])
                    secs += (x["secs"] or 0) if x["mark"] != "on" else 0
            if secs >= 120 and (not away or secs > away["secs"]):
                away = {"id": r["id"], "from": name(left), "to": name(r), "at": r["at"], "secs": round(secs)}
        def _branch_label(b):
            if b.get("title"):
                return b["title"]
            # Never blame a 0-second root entry (e.g. a quick compiler lookup) for 50 min spent on child chats.
            best = b["top"]
            todo = [b["top"]]
            while todo:
                n = todo.pop()
                if (n.get("secs") or 0) > (best.get("secs") or 0):
                    best = n
                todo += n.get("children") or []
            return name(best) if (b["top"].get("secs") or 0) < 15 and (best.get("secs") or 0) >= 60 else b["name"]

        return {"secs": round(total), "on": round(sum(r["secs"] or 0 for r in rows if r["mark"] == "on")), "goals": any(r["mark"] in ("on", "off") for r in rows),
                "top": [{"id": b["id"], "name": _branch_label(b), "secs": b["secs"]} for b in top[:3]], "more": len(top[3:]), "away": away}

    def _provenance(self, ids: List[str]) -> Dict[str, dict]:
        """Privacy-safe read-only provenance lookup for trail entry IDs.

        Pulls the operator's actual prompt/search/title snippet and safe http(s)
        URL from record.sqlite3 (falling back to chats.sqlite3) without ever
        storing raw text in trail.sqlite3. Strictly skips private/hidden rows.
        """
        ids = [i for i in ids if i]
        if not ids:
            return {}
        out: Dict[str, dict] = {}
        marks = ",".join("?" * len(ids))
        rec_db = self.home / "record.sqlite3"
        if rec_db.exists():
            try:
                c = sqlite3.connect(rec_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        f"SELECT entry, text, title, url FROM item "
                        f"WHERE entry IN ({marks}) AND COALESCE(private,0)=0 AND COALESCE(hidden,0)=0",
                        ids,
                    ):
                        txt = " ".join(str(r["text"] or "").split())[:260]
                        title = " ".join(str(r["title"] or "").split())[:160]
                        url = str(r["url"] or "").strip()
                        if not url.startswith(("http://", "https://")):
                            url = ""
                        if txt or title or url:
                            out[r["entry"]] = {"detail": txt or title, "url": url}
                finally:
                    c.close()
            except Exception:
                pass
        missing = [i for i in ids if i not in out]
        chats_db = self.home / "chats.sqlite3"
        if missing and chats_db.exists():
            try:
                c = sqlite3.connect(chats_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    m2 = ",".join("?" * len(missing))
                    for r in c.execute(
                        f"SELECT id, q FROM unit WHERE id IN ({m2}) AND COALESCE(hidden,0)=0",
                        missing,
                    ):
                        txt = " ".join(str(r["q"] or "").split())[:260]
                        if txt:
                            out[r["id"]] = {"detail": txt, "url": ""}
                finally:
                    c.close()
            except Exception:
                pass
        return out

    def day(self, day: str = "") -> dict:
        day = day or _dt.date.fromtimestamp(self.now()).isoformat()
        a, b = _bounds(day)
        rows = self._run(f"SELECT {FIELDS} FROM trail WHERE at>=? AND at<? ORDER BY at", (a, b))
        days = [r["d"] for r in self._run("SELECT DISTINCT date(at,'unixepoch','localtime') AS d FROM trail ORDER BY d DESC LIMIT 400")]
        rows = [{**r, "points": json.loads(r["points"] or "[]")} for r in rows]
        prov = self._provenance([r["id"] for r in rows])
        from .redact import Redactions, placeholder
        redacted_ids = Redactions(self.home).ids()
        for r in rows:
            if r["id"] in redacted_ids:
                r["label"] = placeholder(r.get("surface", ""), r.get("place", ""))
                r["topic"] = r["label"]
                r["domain"] = ""
                r["project"] = ""
                r["detail"] = ""
                r["url"] = ""
                r["redacted"] = True
            else:
                p = prov.get(r["id"]) or {}
                r["detail"] = p.get("detail", "")
                r["url"] = p.get("url", "")
                r["redacted"] = False
        tree = self._tree(rows)
        return {"day": day, "days": days, "entries": rows, "branches": tree, "short": self._short(rows, tree), "hour": self.evening_set()["hour"],
                "parked": [self._about(self.branch(r["id"])) for r in self.parked()]}

    def _about(self, rows: List[dict]) -> dict:
        """A branch in one line: rows[0] is its first entry."""
        root, real = rows[0], [r for r in rows if r["link"] != "again"]
        return {"id": root["id"], "name": name(root), "title": question(root), "guess": root["said"] or next((r["guess"] for r in reversed(rows) if r["guess"]), ""),
                "said": bool(root["said"]), "flag": root["flag"], "worth": root["worth"].split(":")[0], "count": len(real),
                "secs": round(sum(r["secs"] or 0 for r in rows)), "start": root["at"], "end": rows[-1]["at"],
                "last": name(real[-1])}

    def _tree(self, rows: List[dict]) -> List[dict]:
        """The day's entries as branches, the newest activity first."""
        by = {r["id"]: r for r in rows}
        stand = {}                              # a repeat stands for the entry it repeats
        for r in rows:
            stand[r["id"]] = stand.get(r["parent"], r["parent"]) if r["link"] == "again" and r["parent"] in by else r["id"]
        nodes = {}
        for r in rows:
            if stand[r["id"]] != r["id"]:
                n = nodes[stand[r["id"]]]
                n["secs"], n["times"], n["end"] = n["secs"] + (r["secs"] or 0), n["times"] + 1, r["at"]
                continue
            nodes[r["id"]] = {**{k: r[k] for k in ("id", "at", "surface", "place", "topic", "mark", "goal", "points", "h", "link", "sure", "move", "secs", "kind")},
                              "domain": r.get("domain", ""), "project": r.get("project", ""),
                              "name": name(r), "detail": r.get("detail", ""), "url": r.get("url", ""),
                              "redacted": bool(r.get("redacted")),
                              "end": r["at"], "times": 1, "steps": 0, "children": [], "also": "", "from": ""}
        tops = []
        for i, n in nodes.items():
            r = by[i]
            a = self._get(r["also"], False) if r["also"] else None
            n["also"] = name(a) if a else ""
            up = nodes.get(stand.get(r["parent"], ""))
            if up and up is not n:
                up["children"].append(n)
                continue
            tops.append(n)
            old = self._get(r["parent"], False) if r["parent"] else None
            n["from"] = {"name": name(old), "day": _dt.date.fromtimestamp(old["at"]).isoformat()} if old else ""
        out = []
        for t in tops:
            inside, todo = [], [t]
            while todo:
                n = todo.pop()
                inside.append(n)
                for c in n["children"]:
                    c["steps"] = n["steps"] + (c["move"] == "away")
                todo += n["children"]
            ids = {n["id"] for n in inside}
            out.append({**self._about([r for r in rows if stand[r["id"]] in ids]), "top": t, "steps": max(n["steps"] for n in inside),
                        "goal": sum(n["mark"] == "on" for n in inside)})
        return sorted(out, key=lambda b: -b["end"])


def name(e: dict) -> str:
    return e.get("label") or e["topic"]


def question(root: dict) -> str:
    """What the branch is about underneath: the operator's name for it, or the model's guess."""
    return root.get("title") or (root.get("ask") or "").partition("|")[2]


SMALL = {"the", "a", "an", "is", "are", "was", "were", "so", "how", "why", "what", "this", "that", "to", "with", "and", "my", "your", "you", "i", "of"}


def short_title(title: str) -> str:
    """Up to five telling words of a video title, made here: the title itself is not kept and not sent."""
    title = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", str(title or "")) or title
    parts = [p for p in re.split(r"\s[-–—]\s|[:|(\[#!?]", re.sub(r"[^\w\s:|()\[\]#!?'&.+–—-]", " ", str(title or ""))) if len(p.split()) >= 2]
    words = [w for w in (parts or [str(title or "")])[0].split() if w.lower() not in SMALL]
    out = ""
    for w in words[:5]:
        if len(out) + len(w) > 32:
            break
        out += (" " if out else "") + (w.capitalize() if w.isupper() and len(w) > 4 else w)
    return out[:1].upper() + out[1:]


def _bounds(day: str):
    d = _dt.datetime.strptime(str(day), "%Y-%m-%d")
    return d.timestamp(), (d + _dt.timedelta(days=1)).timestamp()
