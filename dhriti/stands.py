"""Where a piece of work stands: idea, reading, comparing, decided, being made, tried, done or left — each with the step that shows it.

Also how the idea became something (where it first appeared, what fed it, what came out) and going round in circles: the same
question again, comparing after deciding, one more lesson without trying. Counts only, never a motive.

No model and no request: the steps themselves say it. A decision shows in past-tense words ("ordered", "signed up", "going with"),
comparing in a question about alternatives, making in a place where things get made (`doing.py`: an editor or practice site, or
telling an AI to make it). The same question again means the same words again — a question in other words is not counted.
What the person sets by hand stands above everything and is never overwritten. A piece with no step for three weeks is said to be
quiet; done and left are the person's words, not Dhriti's guess.
"""
from __future__ import annotations

import re
from typing import Dict, List

from .doing import MAKE_SITES, PRACTICE, handed
from .observer import Observer

STATES = ("idea", "reading", "comparing", "decided", "being_made", "tried", "done", "left")
WORDS = {"idea": "an idea", "reading": "reading about it", "comparing": "comparing", "decided": "decided", "being_made": "being made",
         "tried": "tried", "done": "done", "left": "left"}
DECIDED = re.compile(r"\b(?:bought|ordered|purchased|booked|enrolled|subscribed|signed up|applied for|going with|settled on|decided on|chose)\b", re.I)
COMPARE = re.compile(r"\b(?:vs\.?|versus|or better|better than|difference between|compare|comparison|which is (?:better|best)|alternatives? to|instead of)\b", re.I)
LESSON = ("page", "video")           # read or watched: an audience, not a making
QUIET_AFTER = 21 * 86400             # no step for three weeks: quiet, said as that
TYPED = ("search", "ask")


def norm(t: str) -> str:
    """The same words again, as one shape: lower case, no punctuation."""
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split())


class Stands:
    def __init__(self, observer: Observer):
        self.o = observer
        self.o.run("CREATE TABLE IF NOT EXISTS stand (piece TEXT PRIMARY KEY, state TEXT, by TEXT, at REAL)")

    # ------------------------------------------------------------ what the steps say
    @staticmethod
    def _kind(s: dict) -> str:
        """The state one step shows, or ""."""
        if s["kind"] in TYPED:
            if DECIDED.search(s["text"] or ""):
                return "decided"
            if COMPARE.search(s["text"] or ""):
                return "comparing"
            if s["kind"] == "ask" and handed(s["text"]):
                return "being_made"
        elif s["kind"] in LESSON:
            if MAKE_SITES.search(s["surface"] or ""):
                return "being_made"
            if PRACTICE.search(s["surface"] or ""):
                return "tried"
        return ""

    def _one(self, piece: str, steps: List[dict], texts: Dict[str, str]) -> dict:
        now, order = self.o.now(), sorted(steps, key=lambda s: s["at"])
        events = [{"state": "idea", "step": order[0]["id"], "at": order[0]["at"], "text": order[0]["text"], "surface": order[0]["surface"], "kind": order[0]["kind"]}]
        for s in order:
            k = self._kind(s)
            # a typed step is always part of the story; editor and practice visits only when something changes
            if k and (s["kind"] in TYPED or events[-1]["state"] != k):
                events.append({"state": k, "step": s["id"], "at": s["at"], "text": s["text"], "surface": s["surface"], "kind": s["kind"]})
        hand = self.o.run("SELECT state, at FROM stand WHERE piece=?", (piece,))
        last, mine = max(s["last"] for s in steps), {s["id"] for s in steps}
        made = [e for e in events if e["state"] in ("decided", "comparing", "being_made", "tried")]
        if hand:
            state, by, step, at = hand[0]["state"], "you", "", hand[0]["at"]
        elif made:
            e = max(made, key=lambda e: e["at"])
            state, by, step, at = e["state"], "dhriti", e["step"], e["at"]
        else:
            state, by, step, at = ("idea" if len(steps) < 2 else "reading"), "dhriti", order[0]["id"], order[0]["at"]
        fed = [{"step": s["parent"], "at": s["at"], "text": texts.get(s["parent"], "")} for s in order if s["parent"] and s["parent"] not in mine]
        return {"state": state, "by": by, "step": step, "at": at, "said": WORDS[state],
                "first": {"step": order[0]["id"], "at": order[0]["at"], "text": order[0]["text"]}, "story": events, "fed": fed,
                "out": [e for e in events if e["state"] in ("being_made", "tried")], "circles": self._circles(order, events),
                "quiet": now - last > QUIET_AFTER, "last": last}

    @staticmethod
    def _circles(order: List[dict], events: List[dict]) -> dict:
        """The same question again (the same words), comparing after deciding, one more lesson without trying. Counts only."""
        again: Dict[str, int] = {}
        for s in order:
            if s["kind"] in TYPED:
                again[norm(s["text"])] = again.get(norm(s["text"]), 0) + 1
        counts = {"again": sum(n - 1 for n in again.values() if n > 1), "after_deciding": 0, "lessons_without_trying": 0}
        was = [e for e in events if e["state"] == "decided"]
        if was:
            at = was[-1]["at"]
            counts["after_deciding"] = sum(1 for e in events if e["state"] == "comparing" and e["at"] > at)
            if not any(e["state"] in ("being_made", "tried") and e["at"] > at for e in events):
                counts["lessons_without_trying"] = sum(1 for s in order if s["kind"] in LESSON and s["at"] > at)
        return counts

    def of(self, private: bool = False) -> Dict[str, dict]:
        """Every piece with its stand, its story and its circles."""
        rows = self.o.run("SELECT p.id AS piece, s.id, s.at, s.last, s.kind, s.surface, s.text, s.parent FROM piece p"
                          " JOIN placed x ON x.piece=p.id JOIN step s ON s.id=x.step WHERE p.private=? ORDER BY s.at", (int(private),))
        pieces: Dict[str, List[dict]] = {}
        for r in rows:
            pieces.setdefault(r["piece"], []).append(r)
        parents = {s["parent"] for ps in pieces.values() for s in ps if s["parent"]}
        texts = {r["id"]: r["text"] for r in self.o.run("SELECT id, text FROM step WHERE id IN (%s)" % ",".join("?" * len(parents)), list(parents))} if parents else {}
        return {k: self._one(k, v, texts) for k, v in pieces.items()}

    # ------------------------------------------------------------ the person's word
    def set(self, piece: str, state: str) -> str:
        """The person says where it stands; "" = back to what the steps say. Says what it was, so it can be taken back."""
        if state and state not in STATES:
            raise ValueError("that is not one of them")
        if not self.o.run("SELECT 1 FROM piece WHERE id=?", (piece,)):
            raise ValueError("that piece is gone")
        was = self.o.run("SELECT state FROM stand WHERE piece=?", (piece,))
        if state:
            self.o.run("INSERT OR REPLACE INTO stand VALUES (?,?,?,?)", (piece, state, "you", self.o.now()))
        else:
            self.o.run("DELETE FROM stand WHERE piece=?", (piece,))
        return (was[0]["state"] if was else "")


def clean(o: Observer) -> None:
    """Stands of pieces that are gone go."""
    if o.run("SELECT 1 FROM sqlite_master WHERE name='stand'"):
        o.run("DELETE FROM stand WHERE piece NOT IN (SELECT id FROM piece)")
