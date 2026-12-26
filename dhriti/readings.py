"""The living hypothesis: two or three rival readings of a line of thought, each new step weighed against them.

The sentence (thought.py) says what a line seems to be about; up to two other readings say what else it
might be. Until now nothing used them: the next step arrived and they were not asked. Here every new step
of a line speaks for a reading, against it, or for neither, compared on this laptop only, with no request.

The rules, taken from the operator's other projects and changed to fit (docs/FROM_ICE_AND_HARI.md, section 2):
- two or three readings, never one for long; what `thought.py` gives is the start
- a step speaks for, against or for neither; "against" is rare (a step that fits a rival clearly better while
  fitting this one not at all), "neither" is normal and lowers nothing
- one source is one witness: the same words again, a page reloaded, things picked from one suggestion list
- thin evidence is pulled towards "not sure": sure = (for - against) / (for + against + TWO)
- close readings are "not sure"; a reading must be able to lose
- a reading that falls keeps its place, with its counts (versions are never overwritten)
- the person's own words stand above everything, a click above every reading, and a sentence from Groq
  is never counted as a step: readings are born with no witnesses

Private lines get no sentence, so they have no readings. Nothing here blocks, asks or suggests. The exam
of invented people said yes (16 of 39 against 8, `scripts/check_readings.py`), so the strongest reading
is shown on `/thoughts`; the pill may read from it only after the same exam wins on held-back real days.
"""
from __future__ import annotations

import json
from typing import Callable, Dict, List, Optional, Tuple

from .links import Links, words
from .semantic import SidecarClient, SidecarUnavailable, dot, from_blob, normalize, to_blob

TWO, LEAD, FIT, AHEAD = 2, 0.25, 0.58, 0.25    # the pull towards "not sure"; a clear lead; fitting (swept 2026-12-26: 17/39 vs 16/39 at 0.65, aligns with NEAR=0.74); a clear rival
MOST = 3                                       # readings a line keeps at most, the strongest first


def witness(s: dict, got: dict) -> str:
    """One source is one witness: the same words again on the same site is the same voice, and so is
    everything picked from one recommendation list (a run of "offered" steps from the same parent)."""
    if got.get("bridge") == "offered" and got.get("parent"):
        return f"offered by {got['parent']}"
    return "|".join((s["kind"], s.get("surface", ""), " ".join(sorted(words(s["text"]))[:4])))


def fit(s: dict, r: dict, k: Links) -> float:
    """How well a step fits a reading: near in meaning, or by the names they share. 0 when neither.
    r: {"text", "vec": blob or list, "private"}; s: a step as links.prepare() made it."""
    rv = r["vec"]
    share = max(0.0, dot(list(from_blob(rv)) if isinstance(rv, (bytes, bytearray)) else rv, s["vec"]) - 0.45) * 2 if s.get("vec") is not None and rv is not None else 0.0
    a = k.prepare({"id": "r", "at": 0, "kind": "ask", "surface": "", "text": r["text"], "vec": None, "private": s.get("private", False), "saw": ()})
    b = k.prepare({"id": s["id"], "at": 0, "kind": s["kind"], "surface": s.get("surface", ""), "text": s["text"], "vec": None, "private": a["private"], "saw": ()})
    return max(share, k.common(a, b)[0])


class Readings:
    def __init__(self, observer):
        self.o = observer
        self.o.run("CREATE TABLE IF NOT EXISTS reading (line TEXT, text TEXT, at REAL, by TEXT, sure REAL, fell REAL, who TEXT, vec BLOB, PRIMARY KEY (line, text))")

    # ------------------------------------------------------------ what a line is read as
    def taken(self, line: str, texts: List[Tuple[str, str]], hidden: Callable[[str], bool] = lambda t: False,
              vec: Optional[dict] = None) -> None:
        """A sentence was taken (thought.py). `texts`: (the reading, who worded it), the main one first.
        Readings that are not among them any more keep their place, marked fallen."""
        fresh = []
        for t, by in texts:
            t = " ".join(str(t or "").split())
            if t and t.lower() not in {x[0].lower() for x in fresh} and not hidden(t):
                fresh.append((t, by))
        fresh = fresh[:MOST]                                 # two or three, never more
        have = {r["text"].lower() for r in self.o.run("SELECT text FROM reading WHERE line=? AND fell IS NULL", (line,))}
        now = self.o.now()
        for r in self.o.run("SELECT text, by FROM reading WHERE line=? AND fell IS NULL", (line,)):
            if r["text"].lower() not in {x[0].lower() for x in fresh} and r["by"] != "you":
                self.o.run("UPDATE reading SET fell=? WHERE line=? AND text=?", (now, line, r["text"]))
        for t, by in fresh:
            if t.lower() in have:
                continue
            v = (vec or {}).get(t) if vec is not None else self._vec(t)
            self.o.run("INSERT OR REPLACE INTO reading VALUES (?,?,?,?,?,?,?,?)", (line, t, now, by, 0.0, None, "{}", to_blob(v) if v is not None else None))

    def add(self, line: str, text: str, by: str) -> None:
        """One more reading of a line, usually the person's own words for it. What is there stays; nothing falls."""
        text = " ".join(str(text or "").split())
        if not text:
            return
        row = self.o.run("SELECT at FROM reading WHERE line=? AND text=?", (line, text))
        if row:
            self.o.run("UPDATE reading SET fell=NULL, by=? WHERE line=? AND text=?", (by, line, text))
            return
        v = self._vec(text)
        self.o.run("INSERT OR REPLACE INTO reading VALUES (?,?,?,?,?,?,?,?)", (line, text, self.o.now(), by, 0.0, None, "{}", to_blob(v) if v is not None else None))

    def not_it(self, line: str) -> None:
        """The person said the sentence is not it: every reading of the line keeps its place and falls."""
        self.o.run("UPDATE reading SET fell=? WHERE line=? AND fell IS NULL", (self.o.now(), line))

    def _vec(self, text: str) -> Optional[list]:
        """The meaning of a reading, from the model on this laptop. No answer: names alone will do."""
        try:
            return normalize(list(SidecarClient(self.o.home, timeout=20).embed([text[:300]])[0]))
        except (SidecarUnavailable, OSError):
            return None

    # ------------------------------------------------------------ each new step
    def see(self, s: dict, got: dict, links: Optional[Links] = None) -> None:
        """A step was read (observer._read, after links.read). It speaks for the readings of its line,
        against them, or for neither. Private lines have no readings, so this says nothing for them.
        Says nothing back and changes nothing about the step: a reading never overrides a click or a
        correction."""
        live = [r for r in self.o.run("SELECT * FROM reading WHERE line=? AND fell IS NULL", (got["line"],))]
        if not live:
            return
        k = links or Links()
        w = witness(s, got)
        said: Dict[str, float] = {r["text"]: fit(s, r, k) for r in live}
        best = max(live, key=lambda r: said[r["text"]])
        for r in live:
            mine, theirs = said[r["text"]], said[best["text"]] if best["text"] != r["text"] else 0.0
            who = json.loads(r["who"] or "{}")
            if mine >= FIT:
                who[w] = "for"
            elif best["text"] != r["text"] and mine <= 0.0 and theirs >= FIT + AHEAD:
                who[w] = "against"                            # rare: what came speaks for the rival, not for this one
            else:
                continue
            self._count(r, who)

    def _count(self, r: dict, who: dict) -> None:
        for_ = sum(v == "for" for v in who.values())
        against = sum(v == "against" for v in who.values())
        sure = (for_ - against) / (for_ + against + TWO)
        self.o.run("UPDATE reading SET sure=?, who=? WHERE line=? AND text=?", (round(sure, 3), json.dumps(who, ensure_ascii=False), r["line"], r["text"]))

    # ------------------------------------------------------------ what can be said
    def of(self, line: str) -> List[dict]:
        """The readings of a line: the live ones first, the strongest before the weaker, then the fallen.
        The leading one carries `lead`: how far it is ahead of the runner-up; below LEAD the line is "not sure".
        The vector stays in (pages that show readings take it out again)."""
        def counts(r):
            who = json.loads(r["who"] or "{}")
            return sum(v == "for" for v in who.values()), sum(v == "against" for v in who.values())
        rows = [dict(r) for r in self.o.run("SELECT * FROM reading WHERE line=?", (line,))]
        live = sorted((r for r in rows if r["fell"] is None), key=lambda r: (r["by"] != "you", -r["sure"], r["at"]))
        for n, r in enumerate(live):
            r["for_i"], r["against"] = counts(r)
            r["lead"] = round(r["sure"] - (live[n + 1]["sure"] if n + 1 < len(live) else 0.0), 3)
        return live + sorted((r for r in rows if r["fell"] is not None), key=lambda r: -r["at"])
