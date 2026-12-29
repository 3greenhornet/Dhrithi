"""The observer: it comes into the house knowing nothing, notices, and slowly gets to know how somebody moves.

Every two minutes it takes the new steps out of the record (steps.py), reads where each came from (links.py) and
what it belongs to (interests.py), and writes that into its own notebook, <home>/observer.sqlite3. It is never fed
a history. It keeps to itself: nothing here blocks, asks, notifies or suggests.

Steps stay 90 days, like the record. Interests stay longer (the operator's decision, 2026-12-24), as their recurring
words, days and counts: never one from a private window, nor one a word of the block list touches. Deleting the record
or finishing the teaching deletes them too; nothing of this is in the daily copy. Private windows are kept apart from
the rest and never named beside it. A correction by hand stands above everything else.
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
import threading
import time
from collections import Counter
from pathlib import Path
from typing import List, Optional

from . import knowledge
from .interests import RHYTHM, Interests
from .links import Links, words
from .readings import Readings
from .record import KEEP_DAYS, Record
from .semantic import SidecarClient, SidecarUnavailable, from_blob, normalize, to_blob
from .steps import _clean_url, steps

EVERY, SETTLE, PATIENCE = 120, 50, 900          # a step is read when its page has settled; without the model after 15 min
COLS = "id, at, last, private, kind, surface, text, says, url, led, saw, self, vec, parent, share, sure, line, bridge, words, move, interest, hand, other, chat"
_lock = threading.RLock()
_mind: dict = {}            # one mind per home, rebuilt from the notebook at the start


def _day(at: float) -> int:
    return _dt.date.fromtimestamp(at).toordinal()


class Observer:
    def __init__(self, home, now=time.time, client=None):
        self.home, self.now = Path(home), now
        self.path, self.client = self.home / "observer.sqlite3", client

    def run(self, sql: str, args=()) -> List[dict]:
        with _lock:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                c.row_factory = sqlite3.Row
                c.execute("PRAGMA secure_delete=ON")
                c.execute("CREATE TABLE IF NOT EXISTS step (id TEXT PRIMARY KEY, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT, says TEXT, url TEXT, led TEXT, saw TEXT, self INTEGER, vec BLOB,"
                          " parent TEXT, share REAL, sure TEXT, line TEXT, bridge TEXT, words TEXT, move TEXT, interest TEXT, hand TEXT)")
                if "other" not in [x[1] for x in c.execute("PRAGMA table_info(step)")]:
                    c.execute("ALTER TABLE step ADD COLUMN other TEXT DEFAULT '[]'")
                if "chat" not in {r[1] for r in c.execute("PRAGMA table_info(step)")}:
                    c.execute("ALTER TABLE step ADD COLUMN chat TEXT DEFAULT ''")
                c.execute("CREATE TABLE IF NOT EXISTS was (step TEXT, at REAL, parent TEXT, sure TEXT, bridge TEXT, by TEXT)")
                c.execute("CREATE INDEX IF NOT EXISTS step_at ON step (at)")
                c.execute("CREATE TABLE IF NOT EXISTS kept (id TEXT PRIMARY KEY, what TEXT, vec BLOB)")
                c.execute("CREATE TABLE IF NOT EXISTS thought (line TEXT, at REAL, seems TEXT, sure TEXT, steps TEXT, others TEXT, by TEXT, typed INTEGER)")
                c.execute("CREATE TABLE IF NOT EXISTS mark (name TEXT PRIMARY KEY, at REAL)")
                c.execute("CREATE TABLE IF NOT EXISTS llm_checked (step TEXT PRIMARY KEY, at REAL, decision TEXT)")
                rows = [dict(r) for r in c.execute(sql, args).fetchall()]
                c.commit()
                return rows
            finally:
                c.close()

    def born(self) -> float:
        """When it came into the house. What the record holds from before that is not looked at."""
        self.run("INSERT OR IGNORE INTO mark VALUES ('born', ?)", (self.now(),))
        return self.run("SELECT at FROM mark WHERE name='born'")[0]["at"]

    # ------------------------------------------------------------ the mind
    def mind(self) -> dict:
        k = str(self.path)
        with _lock:
            if k not in _mind:
                _mind[k] = m = {"links": Links(know=knowledge.load(self.home)), "interests": Interests(), "readings": Readings(self)}
                self._kept_into(m["interests"])
                for r in self.run(f"SELECT {COLS} FROM step ORDER BY at"):
                    self._put(m, r)
            return _mind[k]

    def _kept_into(self, i: Interests) -> None:
        for r in self.run("SELECT * FROM kept"):
            i.put_back(json.loads(r["what"]), list(from_blob(r["vec"])) if r["vec"] else None)

    def _let_go(self, old: float) -> None:
        """Steps from before this moment go. What was a real interest stays as a summary."""
        from .blocklist import load
        from .word_rules import in_site, in_text
        with _lock:
            gone = self.run(f"SELECT {COLS} FROM step WHERE at<? ORDER BY at", (old,))
            whole = self.mind()["interests"]
            real = {i["id"] for i in whole.seen(_day(self.now())) if i["stage"] != "everyday"}
            lists = load(self.home)
            listed = [*lists.get("words", []), *lists.get("risky", [])]
            bad = {r["interest"] for r in self.run("SELECT interest, text, says, surface FROM step") if in_text(f"{r['text']} {r['says']}", listed) or in_site(r["surface"], listed)}
            part = {"links": Links(), "interests": Interests()}
            self._kept_into(part["interests"])
            for r in gone:
                if r["interest"] in real and not r["private"]:
                    self._put(part, r)
            for k, i in part["interests"].all.items():
                core = Interests.core(i, whole.all[k])
                if k in bad or not core["words"] or in_text(" ".join(core["words"]), listed):
                    self.run("DELETE FROM kept WHERE id=?", (k,))
                else:
                    self.run("INSERT OR REPLACE INTO kept VALUES (?,?,?)", (k, json.dumps(core, ensure_ascii=False), to_blob(i["vec"]) if i["vec"] is not None else None))
            self.run("DELETE FROM step WHERE at<?", (old,))
            self.run("DELETE FROM was WHERE step NOT IN (SELECT id FROM step)")
            self.run("DELETE FROM thought WHERE line NOT IN (SELECT id FROM step)")
            tables = {r["name"] for r in self.run("SELECT name FROM sqlite_master WHERE type='table'")}
            if "reading" in tables:
                self.run("DELETE FROM reading WHERE line NOT IN (SELECT id FROM step)")
            self.run("DELETE FROM llm_checked WHERE step NOT IN (SELECT id FROM step)")
            self._pieces()
            _mind.pop(str(self.path), None)

    def _pieces(self) -> None:
        from .pieces import clean
        from .stands import clean as stand_clean
        clean(self)
        stand_clean(self)

    @staticmethod
    def _put(m: dict, r: dict) -> None:
        """A step from the notebook, as it was read then."""
        s = m["links"].prepare({**r, "private": bool(r["private"]), "saw": json.loads(r["saw"] or "[]"), "vec": list(from_blob(r["vec"])) if r["vec"] else None})
        s["line"], s["day"] = r["line"], _day(r["at"])
        m["links"].take(s)
        if not r["self"]:
            m["interests"].add(s, into=r["interest"])

    def _vectors(self, texts: List[str]) -> Optional[list]:
        try:
            return [normalize(v) for v in (self.client or SidecarClient(self.home, timeout=40)).embed([t[:300] for t in texts])]
        except SidecarUnavailable:
            return None

    def reread(self, why: str) -> bool:
        """Once after a change in how steps are read: everything noticed is read again from the record. Not when the person corrected something."""
        if self.run("SELECT 1 FROM mark WHERE name=?", (f"reread {why}",)):
            return False
        self.run("INSERT OR REPLACE INTO mark VALUES (?,?)", (f"reread {why}", self.now()))
        if self.run("SELECT 1 FROM step WHERE hand IS NOT NULL LIMIT 1") or self.run("SELECT 1 FROM thought WHERE by IN ('you','no') LIMIT 1") or self.run("SELECT 1 FROM kept LIMIT 1"):
            return False
        with _lock:
            for t in ("step", "was", "thought"):
                self.run(f"DELETE FROM {t}")
            _mind.pop(str(self.path), None)
        return True

    def tick(self) -> int:
        """Take in what is new. Says how many steps that were."""
        born, old = self.born(), self.now() - KEEP_DAYS * 86400
        if self.run("SELECT 1 FROM step WHERE at<? LIMIT 1", (old,)):
            self._let_go(old)
        rec, n = Record(self.home, self.now), 0
        from . import ideas
        ideas.keep(rec)                                     # where the words stood before: steps.py needs it
        last = self.run("SELECT MAX(at) AS t FROM step")[0]["t"] or born
        a = _dt.datetime.combine(_dt.date.fromtimestamp(max(last, old)), _dt.time()).timestamp()
        got = rec.run("SELECT at FROM moves WHERE at>=? UNION SELECT at FROM typed WHERE at>=?", (a, a))
        for day in sorted({_dt.date.fromtimestamp(r["at"]).isoformat() for r in got}):      # empty days cost nothing
            prior_urls = {}
            for r in self.run("SELECT id, private, url FROM step WHERE at>=? AND url<>'' ORDER BY at", (self.now() - 7 * 86400,)):
                prior_urls[(bool(r["private"]), r["url"])] = r["id"]
                cu = _clean_url(r["url"])
                if cu:
                    prior_urls[(bool(r["private"]), cu)] = r["id"]
            n += self._day_in([s for s in steps(rec, day, prior_urls=prior_urls) if s["at"] >= max(born, old)])
        return n

    def _day_in(self, ss: List[dict]) -> int:
        have = {r["id"]: r["last"] for r in self.run("SELECT id, last FROM step")}
        new = [s for s in ss if s["id"] not in have and s["at"] < self.now() - SETTLE]
        m = self.mind()
        for s in ss:
            if s["id"] in have and s["last"] > have[s["id"]] + 20:
                self.run("UPDATE step SET last=? WHERE id=?", (s["last"], s["id"]))
                with _lock:
                    m["links"].again(s["id"], s["last"])
        vec = self._vectors([s["text"] for s in new]) if new else []
        n = 0
        for i, s in enumerate(new):
            if vec is None and self.now() - s["at"] < PATIENCE:
                break                                       # the model is still waking up: in this order, a little later
            self._read(m, {**s, "vec": vec[i] if vec else None})
            n += 1
        return n

    def _read(self, m: dict, s: dict) -> None:
        with _lock:
            got = m["links"].read(s)
            full = {**m["links"].steps[s["id"]], "day": _day(s["at"])}
            iid = "" if s.get("self") else m["interests"].add(full, got)
            self.run(f"INSERT OR REPLACE INTO step ({COLS}) VALUES ({','.join('?' * 24)})",
                     (s["id"], s["at"], s.get("last") or s["at"], int(bool(s["private"])), s["kind"], s["surface"], s["text"], s.get("says", ""), "" if s["private"] else s.get("url", ""), s.get("led", ""), json.dumps(s.get("saw") or []),
                      int(bool(s.get("self"))), to_blob(s["vec"]) if s.get("vec") else None, got["parent"], got["share"], got["sure"], got["line"], got["bridge"], json.dumps(got["words"], ensure_ascii=False), got["move"], iid, s.get("hand"), json.dumps(got.get("other") or []), s.get("chat", "")))
            if s["kind"] != "music":
                m["readings"].see(full, got, m["links"])      # the living hypothesis: what the new step says about the line's readings
                for w, before, why in m["links"].explains(full, got["line"]):
                    self._joins(m, w, before, why, s["id"])
            if not s.get("private") and (self.home / "commitments.json").exists():
                try:
                    from .commitments import Commitments
                    mins = max(1.0, min(30.0, ((s.get("last") or s["at"]) - s["at"]) / 60.0))
                    cm = Commitments(self.home, today=lambda: _day(s["at"]))
                    for c in cm.open_(_day(s["at"])):
                        if c.get("authority") == "promised":
                            cm.counted(c["id"], s["text"], mins, _day(s["at"]))
                except Exception:
                    pass

    def _joins(self, m: dict, w: dict, before: dict, why: list, by: str) -> None:
        """A step that stood alone found its place, because of a later one. What was thought before is kept (table `was`)."""
        old = w["line"]
        line = m["links"].join(w["id"], before["id"])
        r = self.run("SELECT parent, sure, bridge FROM step WHERE id=?", (w["id"],))[0]
        self.run("INSERT INTO was VALUES (?,?,?,?,?,?)", (w["id"], self.now(), r["parent"], r["sure"], r["bridge"], by))
        self.run("UPDATE step SET parent=?, sure='maybe', bridge='later', words=?, move='on' WHERE id=?", (before["id"], json.dumps(why, ensure_ascii=False), w["id"]))
        self.run("UPDATE step SET line=? WHERE line=?", (line, old))

    # ------------------------------------------------------------ the person's word
    def correct(self, sid: str, parent: str) -> None:
        """Where a step really came from: another step before it, or "" for new. What came after is read again."""
        me = self.run("SELECT * FROM step WHERE id=?", (sid,))
        if not me:
            raise ValueError("that step is gone")
        if parent and not self.run("SELECT 1 FROM step WHERE id=? AND private=? AND at<?", (parent, me[0]["private"], me[0]["at"])):
            raise ValueError("it can only come from a step before it")
        with _lock:
            self.run("UPDATE step SET hand=? WHERE id=?", (parent, sid))
            later = self.run(f"SELECT {COLS} FROM step WHERE at>=? ORDER BY at", (me[0]["at"],))
            self.run("DELETE FROM step WHERE at>=?", (me[0]["at"],))
            for r in later:                                 # they are read afresh, so what later steps had said about them goes
                self.run("DELETE FROM was WHERE step=? AND by<>'you'", (r["id"],))
            self.run("INSERT INTO was VALUES (?,?,?,?,?,'you')", (sid, self.now(), me[0]["parent"], me[0]["sure"], me[0]["bridge"]))
            _mind.pop(str(self.path), None)
            m = self.mind()
            for r in later:
                self._read(m, {**r, "private": bool(r["private"]), "saw": json.loads(r["saw"] or "[]"), "vec": list(from_blob(r["vec"])) if r["vec"] else None})

    def forget(self, private: bool = False, all_: bool = False, sid: str = "") -> None:
        if not self.path.exists():
            return
        with _lock:
            # Cross-day project case files are derived from every placed step in a
            # piece. A single source deletion invalidates that piece's summaries;
            # otherwise a deleted question can survive in an old narrative.
            tables = {r["name"] for r in self.run("SELECT name FROM sqlite_master WHERE type='table'")}
            affected_pieces = set()
            if "placed" in tables:
                if all_:
                    affected_pieces = {str(r["piece"]) for r in self.run("SELECT DISTINCT piece FROM placed WHERE piece<>''")}
                elif private:
                    affected_pieces = {str(r["piece"]) for r in self.run(
                        "SELECT DISTINCT p.piece FROM placed p JOIN step s ON s.id=p.step WHERE s.private=1 AND p.piece<>''"
                    )}
                elif sid:
                    affected_pieces = {str(r["piece"]) for r in self.run(
                        "SELECT DISTINCT piece FROM placed WHERE step=? AND piece<>''", (sid,)
                    )}
            self.run("DELETE FROM step" if all_ else "DELETE FROM step WHERE private=1" if private else "DELETE FROM step WHERE id=?", () if all_ or private else (sid,))
            self.run("DELETE FROM was WHERE step NOT IN (SELECT id FROM step)")
            self.run("DELETE FROM thought WHERE line NOT IN (SELECT id FROM step)")
            if sid:                                 # a sentence made with a step that is gone goes too
                self.run("DELETE FROM thought WHERE steps LIKE ?", (f'%"{sid}"%',))
            tables = {r["name"] for r in self.run("SELECT name FROM sqlite_master WHERE type='table'")}
            if "reading" in tables:
                self.run("DELETE FROM reading WHERE line NOT IN (SELECT id FROM step)")
            self.run("DELETE FROM llm_checked WHERE step NOT IN (SELECT id FROM step)")
            if all_:
                self.run("DELETE FROM kept")
            self._pieces()
            if "case_file" in tables:
                if all_:
                    self.run("PRAGMA secure_delete=ON")
                    self.run("DELETE FROM case_file")
                elif affected_pieces:
                    marks = ",".join("?" for _ in affected_pieces)
                    self.run("PRAGMA secure_delete=ON")
                    self.run(f"DELETE FROM case_file WHERE piece IN ({marks})", tuple(affected_pieces))
                # Also remove summaries whose piece has already disappeared.
                self.run("DELETE FROM case_file WHERE piece NOT IN (SELECT id FROM piece)")
            _mind.pop(str(self.path), None)

    def forget_chat(self, chat: str, text: str = "", at: Optional[float] = None,
                    private: Optional[bool] = None) -> int:
        """Remove Observer steps derived from a saved AI conversation.

        When text and time are supplied, only that exchange is removed. With
        only a conversation ID, every retained Observer step from the chat goes.
        """
        if not self.path.exists() or not chat:
            return 0
        clauses, args = ["chat=?"], [chat]
        if text:
            clauses.append("text=?")
            args.append(text)
        if at is not None:
            clauses.append("ABS(at-?)<900")
            args.append(float(at))
        if private is not None:
            clauses.append("private=?")
            args.append(int(private))
        ids = [str(r["id"]) for r in self.run(
            "SELECT id FROM step WHERE " + " AND ".join(clauses), tuple(args)
        )]
        for sid in ids:
            self.forget(sid=sid)
        return len(ids)

    def forget_thought(self, line: str) -> int:
        """Delete all generated and user-corrected readings for one line, not its source steps."""
        if not self.path.exists() or not line:
            return 0
        with _lock:
            count = self.run("SELECT COUNT(*) AS n FROM thought WHERE line=?", (line,))[0]["n"]
            self.run("PRAGMA secure_delete=ON")
            self.run("DELETE FROM thought WHERE line=?", (line,))
            tables = {r["name"] for r in self.run("SELECT name FROM sqlite_master WHERE type='table'")}
            if "reading" in tables:
                self.run("DELETE FROM reading WHERE line=?", (line,))
            _mind.pop(str(self.path), None)
            return int(count)

    def forget_interest(self, interest: str) -> int:
        """Delete a retained long-term interest summary and refresh the in-memory mind."""
        if not self.path.exists() or not interest:
            return 0
        with _lock:
            count = self.run("SELECT COUNT(*) AS n FROM kept WHERE id=?", (interest,))[0]["n"]
            self.run("DELETE FROM kept WHERE id=?", (interest,))
            _mind.pop(str(self.path), None)
            return int(count)

    # ------------------------------------------------------------ what it can say
    def knows(self, private: bool = False) -> dict:
        """How well it knows the house by now, and what is needed for the next stage."""
        rows = self.run("SELECT at FROM step WHERE private=? ORDER BY at", (int(private),))
        days = {_day(r["at"]) for r in rows}
        span = _day(self.now()) - min(days) + 1 if days else 0
        with _lock:
            again = sum(len(i["days"]) >= RHYTHM for i in self.mind()["interests"].all.values() if i["private"] == private)
        at = "new" if len(days) < 3 else "noticing" if not again else "recognising" if span < 21 else "rhythm"
        return {"stage": at, "steps": len(rows), "days": len(days), "span": span, "again": again}

    def lines(self, day: str = "", private: bool = False) -> List[dict]:
        """The lines of thought of a day, each with its steps and what carried from one to the next. A jump begins a
        line of its own here, with the step it came from: a long evening is one chain, but not one thought."""
        d = _dt.date.fromisoformat(day) if day else _dt.date.fromtimestamp(self.now())
        a, b = (_dt.datetime.combine(d + _dt.timedelta(days=n), _dt.time()).timestamp() for n in (0, 1))
        rows = self.run(f"SELECT {COLS} FROM step WHERE at>=? AND at<? AND private=? ORDER BY at", (a, b, int(private)))
        was: dict = {}
        for r in self.run("SELECT * FROM was WHERE step IN (SELECT id FROM step WHERE at>=? AND at<? AND private=?) ORDER BY at", (a, b, int(private))):
            was.setdefault(r["step"], []).append(r)
        text = {r["id"]: r["text"] for r in rows}
        need = {i for r in rows for i in [r["parent"], *json.loads(r["other"] or "[]")]} | {i for x in was.values() for r in x for i in (r["parent"], r["by"])}
        for i in need - set(text):
            text.update({r["id"]: r["text"] for r in self.run("SELECT id, text FROM step WHERE id=?", (i,))})
        out: dict = {}
        own: dict = {}
        for r in rows:
            r.pop("vec"), r.pop("says")
            r["words"], r["private"], r["from"] = json.loads(r["words"] or "[]"), bool(r["private"]), text.get(r["parent"], "")
            r["other"] = [text[i] for i in json.loads(r["other"] or "[]") if i in text]
            r["was"] = [{"from": text.get(w["parent"], ""), "by": "you" if w["by"] == "you" else text.get(w["by"], "")} for w in was.get(r["id"], [])]
            own[r["id"]] = r["id"] if r["move"] == "jump" or r["parent"] not in own else own[r["parent"]]
            out.setdefault(own[r["id"]], []).append(r)
        return sorted(({"id": k, "start": v[0]["at"], "end": max(x["last"] for x in v), "older": bool(v[0]["parent"]), "about": self.about(v), "steps": v} for k, v in out.items()), key=lambda x: -x["end"])

    def about(self, steps: List[dict]) -> List[str]:
        """What runs through a line: the words that come again in it and are not everywhere. Only what stood there, no guess at a purpose."""
        k, n = self.mind()["links"], Counter(w for t in {s["text"].lower() for s in steps} for w in words(t))
        private = bool(steps[0]["private"])
        return [w for w, _ in sorted(((w, c * k.rare(w, private)) for w, c in n.items() if c > 1), key=lambda x: -x[1])][:3]

    def interests(self, private: bool = False) -> List[dict]:
        with _lock:
            today, m = _day(self.now()), self.mind()["interests"]
            return [{**i, "on": [today - d for d in m.all[i["id"]]["days"] if today - d < 28]} for i in m.seen(today, private)]

    def web(self, shown: set, private: bool = False) -> List[dict]:
        """How interests hang together: how often a step in one led to a step in the other. Guesses are counted apart."""
        got: dict = {}
        for r in self.run("SELECT s.interest AS a, p.interest AS b, s.sure FROM step s JOIN step p ON p.id=s.parent WHERE s.private=? AND p.private=? AND s.interest<>p.interest", (int(private), int(private))):
            if r["a"] in shown and r["b"] in shown:
                e = got.setdefault(tuple(sorted((r["a"], r["b"]))), {"n": 0, "maybe": 0})
                e["maybe" if r["sure"] == "maybe" else "n"] += 1
        return [{"a": a, "b": b, **e} for (a, b), e in got.items()]

    def days(self, private: bool = False) -> List[str]:
        return sorted({_dt.date.fromtimestamp(r["at"]).isoformat() for r in self.run("SELECT at FROM step WHERE private=?", (int(private),))})

    def ways(self, private: bool = False) -> dict:
        """What carries this person from one thing to the next, counted over everything seen. Only what was stated."""
        got = Counter(r["bridge"] for r in self.run("SELECT bridge FROM step WHERE parent<>'' AND sure<>'maybe' AND private=? AND kind<>'music'", (int(private),)))
        new = self.run("SELECT COUNT(*) AS n FROM step WHERE parent='' AND private=? AND kind<>'music'", (int(private),))[0]["n"]
        return {"ways": dict(got.most_common()), "new": new, "all": sum(got.values()) + new}

    def tiebreak(self, model, hidden, limit: int = 8, lookback_s: int = 24 * 3600, min_conf: float = 0.72) -> int:
        """Ask an LLM to resolve genuinely ambiguous/orphaned non-private steps against recent candidates.
        Never overrides manual (`hand`) corrections, never sends private or blocklisted text, and always marks
        accepted links as `sure='maybe'` (never masquerading as a deterministic browser `fact`)."""
        since = self.now() - 48 * 3600
        rows = self.run(
            f"SELECT id, at, kind, surface, text, parent, sure, bridge, line FROM step "
            f"WHERE private=0 AND hand IS NULL AND kind<>'music' AND at>=? "
            f"AND (parent='' OR sure='maybe') "
            f"AND id NOT IN (SELECT step FROM llm_checked) "
            f"ORDER BY at DESC LIMIT ?",
            (since, limit),
        )
        linked = 0
        for r in rows:
            if hidden(r["text"]):
                self.run("INSERT OR REPLACE INTO llm_checked VALUES (?,?,'hidden')", (r["id"], self.now()))
                continue
            cands = [
                c for c in self.run(
                    "SELECT id, at, kind, surface, text, line FROM step "
                    "WHERE private=0 AND kind<>'music' AND at<? AND at>=? ORDER BY at DESC LIMIT 8",
                    (r["at"], r["at"] - lookback_s),
                )
                if not hidden(c["text"])
            ]
            if not cands:
                self.run("INSERT OR REPLACE INTO llm_checked VALUES (?,?,'no_cands')", (r["id"], self.now()))
                continue
            valid = {c["id"]: c for c in cands}
            cand_lines = "\n".join(
                f"- id={c['id']} | {int(max(0, (r['at'] - c['at']) / 60))}m ago | {c['kind']}/{c['surface']} | {c['text'][:140]}"
                for c in cands
            )
            prompt = (
                "Decide whether the NEW browsing/search step continues or branches from one of the RECENT steps "
                "(including aliases, abbreviations, domain pairs like pgvector/PostgreSQL or character/franchise names, "
                "or sub-tasks like checking a photo spec/PIN code while filling a form). "
                "If it is genuinely unrelated or a brand-new topic, return empty parent_id.\n"
                "Return ONLY JSON: {\"parent_id\": \"<id or empty>\", \"bridge\": \"alias|task|domain|continuation|none\", "
                "\"confidence\": 0.0-1.0, \"why\": \"<short reason>\"}\n\n"
                f"NEW STEP: {r['kind']}/{r['surface']} | {r['text'][:200]}\n\n"
                f"RECENT STEPS:\n{cand_lines}\n"
            )
            raw = model(prompt)
            if not isinstance(raw, dict):
                try:
                    text = str(raw).strip()
                    if text.startswith("```"):
                        text = text.strip("`").split("\n", 1)[-1].rsplit("```", 1)[0].strip()
                    parsed = json.loads(text)
                except (TypeError, ValueError):
                    self.run("INSERT OR REPLACE INTO llm_checked VALUES (?,?,'bad_json')", (r["id"], self.now()))
                    continue
            else:
                parsed = raw
            pid = str(parsed.get("parent_id") or "").strip()
            try:
                conf = float(parsed.get("confidence", 0.0))
            except (TypeError, ValueError):
                conf = 0.0
            bridge = str(parsed.get("bridge") or "alias").strip().lower()[:24] or "alias"
            if pid and pid in valid and conf >= min_conf and pid != r["parent"]:
                with _lock:
                    parent = valid[pid]
                    self.run("INSERT INTO was VALUES (?,?,?,?,?,'llm')", (r["id"], self.now(), r["parent"], r["sure"], r["bridge"]))
                    self.run(
                        "UPDATE step SET parent=?, sure='maybe', bridge=?, line=?, share=?, move='on' WHERE id=? AND hand IS NULL",
                        (pid, bridge, parent["line"], round(min(0.95, conf), 3), r["id"]),
                    )
                    self.run("INSERT OR REPLACE INTO llm_checked VALUES (?,?,?)", (r["id"], self.now(), f"linked:{pid}:{conf:.2f}"))
                    _mind.pop(str(self.path), None)
                    linked += 1
            else:
                self.run("INSERT OR REPLACE INTO llm_checked VALUES (?,?,?)", (r["id"], self.now(), f"kept:{pid or 'none'}:{conf:.2f}"))
        return linked


def _think(home, lv: dict, db) -> None:
    """The sentence for a line, by Groq, within the switch for searches and AI questions. Quiet when Groq is."""
    if db is None or lv.get("trail_links", "off") != "on":
        return
    from .works import did
    from .focus import FocusStore
    from .intent import IntentService, reads_explicit
    from .thought import Thoughts
    from .trail import _wait
    from .trail_links import Busy, ask_whole
    if time.time() < _wait["until"]:
        return
    client = SidecarClient(home, timeout=20)
    svc, env = IntentService(db, client, home=home), FocusStore(home).day()["llm"]["env_file"]
    hidden = lambda t: svc.listed(t)["verdict"] == "block" or reads_explicit(svc, normalize(client.embed([t[:1500]], kind="plain")[0]), True)
    o, why, sent, n = Observer(home), "", [], 0
    try:
        n = Thoughts(o).think(lambda p: sent.append(1) or ask_whole(env, p, 25, part="sentence"), hidden)
    except Busy as b:
        _wait["until"], why = time.time() + min(b.wait, 300), "Groq's limit is reached"
    except SidecarUnavailable:
        why = "the local model did not answer"
    except LookupError:
        why = "there is no Groq key"
    except (OSError, ValueError) as e:              # no net, or an answer that cannot be read: later again, but never silently
        why = f"Groq did not answer properly ({getattr(e, 'code', '') or type(e).__name__})"
    if sent or why:                     # a round in which nothing was asked says nothing about whether asking works
        did(home, "sentence", "" if why or not n else f"{n} sentence{'s' if n != 1 else ''} written", failed=why)
    if why:
        o.run("DELETE FROM mark WHERE name LIKE 'failed %'")
        o.run("INSERT OR REPLACE INTO mark VALUES (?,?)", (f"failed {why}", time.time()))


def _sort(home, lv: dict, db) -> None:
    """What belongs together (pieces.py). First what needs no asking, then Groq for what is new, then the pages that hang on it."""
    from .pieces import MODELS, Pieces
    from .works import did
    p = Pieces(Observer(home))
    p.follow(True, alone=True)                      # private windows: on this laptop only
    if db is None or lv.get("trail_links", "off") != "on":
        p.follow(alone=True)
        return
    p.follow()
    from .focus import FocusStore
    from .intent import IntentService, reads_explicit
    from .trail_links import Busy, ask_whole
    client = SidecarClient(home, timeout=20)
    svc, env = IntentService(db, client, home=home), FocusStore(home).day()["llm"]["env_file"]
    hidden = lambda t: svc.on_list(t) or reads_explicit(svc, normalize(client.embed([t[:1500]], kind="plain")[0]), True)
    sent, why, n = [], "", 0

    def model(text):
        sent.append(1)
        for i, m in enumerate(MODELS):              # each has a free allowance of its own
            try:
                return ask_whole(env, text, 40, m, part="works")
            except Busy:
                if i == len(MODELS) - 1:
                    raise
    try:
        n = p.ask(model, hidden)
    except Busy:
        why = "Groq's limit is reached; it is tried again later"
    except SidecarUnavailable:
        why = "the local model did not answer"
    except LookupError:
        why = "there is no Groq key"
    except (OSError, ValueError) as e:
        why = f"Groq did not answer properly ({getattr(e, 'code', '') or type(e).__name__})"
    if n:
        p.follow()
    if sent or why:
        did(home, "pieces", f"{n} searches and questions sorted" if n else "", n, failed=why or ("" if n else "the answer could not be used"))


def _chats(home, lv: dict, db) -> str:
    """The page Chats, kept in step with the raw log: whole chats with their answers (talks.py)."""
    if db is None or lv.get("chat_record", "off") != "on":
        return ""
    from .intent import IntentService, reads_explicit
    from .talks import follow
    client = SidecarClient(home, timeout=40)
    svc = IntentService(db, client, home=home)
    def hidden(t, answer=False):
        return svc.listed(t)["verdict"] == "block" or (not answer and reads_explicit(svc, normalize(client.embed([t[:1500]], kind="plain")[0]), True))
    n = follow(home, client, hidden, private=lv.get("record_private", "off") == "on")
    return f"{n} chat{'s' if n != 1 else ''} brought up to date" if n else ""


def _tiebreak(home, lv: dict, db) -> None:
    """Resolve ambiguous/orphaned non-private steps using Groq when `trail_links` is enabled."""
    if db is None or lv.get("trail_links", "off") != "on":
        return
    from .focus import FocusStore
    from .intent import IntentService, reads_explicit
    from .trail import _wait
    from .trail_links import Busy, ask_whole
    from .works import did
    if time.time() < _wait["until"]:
        return
    client = SidecarClient(home, timeout=20)
    svc, env = IntentService(db, client, home=home), FocusStore(home).day()["llm"]["env_file"]
    if not env:
        return
    hidden = lambda t: svc.listed(t)["verdict"] == "block" or reads_explicit(svc, normalize(client.embed([t[:1500]], kind="plain")[0]), True)
    sent, why, n = [], "", 0
    try:
        n = Observer(home).tiebreak(lambda p: sent.append(1) or ask_whole(env, p, 25, part="tiebreak"), hidden)
    except Busy as b:
        _wait["until"], why = time.time() + min(b.wait, 300), "Groq's limit is reached"
    except SidecarUnavailable:
        why = "the local model did not answer"
    except LookupError:
        why = "there is no Groq key"
    except (OSError, ValueError) as e:
        why = f"Groq did not answer properly ({getattr(e, 'code', '') or type(e).__name__})"
    if sent or why:
        did(home, "tiebreak", f"{n} ambiguous link{'s' if n != 1 else ''} resolved" if n else "", n, failed=why)


def start(home, db=None) -> None:
    def go():
        from .record import wanted
        from .tester import TesterStore
        from .works import job
        time.sleep(75)
        while True:
            try:
                lv = TesterStore(home).load()["features"]
                if wanted(lv, False) and lv.get("observer", "on") == "on":
                    with job(home, "observer") as j:
                        Observer(home).reread("chats hold together")
                        n = Observer(home).tick()
                        j.said, j.n = f"{n} step{'s' if n != 1 else ''} read and linked" if n else "", n
                    _think(home, lv, db)
                    _sort(home, lv, db)
                    _tiebreak(home, lv, db)
                if wanted(lv, False) and lv.get("chat_record", "off") == "on":
                    with job(home, "chats") as j:
                        j.said = _chats(home, lv, db)
            except Exception as e:
                print(f"observer: {type(e).__name__}", flush=True)
            time.sleep(EVERY)
    threading.Thread(target=go, daemon=True, name="dhriti-observer").start()
