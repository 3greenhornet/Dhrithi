"""One ledger of what Dhriti said or guessed, and what became of it.

Nothing is written here and nothing new is said: it only gathers what the parts already know, so that
one place shows whether they help (docs/FROM_ICE_AND_HARI.md, 3: ICE's outcome ledger, made small).
What the counts mean is the operator's reading; a part that does not help over weeks is to go quiet
by itself, and that decision stays with the operator.

- sentences (thought.py, readings.py): the newest sentence of each line. kept: its reading still led,
  with at least two steps speaking for it. not it: the person said so. yours: they named the line
  themselves. open: neither yet; after two quiet days it counts as nothing came of it.
- questions (trail.py, table ask): asked once about a stretch of wandering. answered: a button was
  pressed. open: waiting; after two days, passed over.
- marks (record.py, the verdicts of the testing stage): right or wrong, said by the person.

Private windows are not counted anywhere. No words of what was said leave the laptop; this file holds
no text at all, only the counts for the page /thoughts.
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

DAYS, QUIET = 7, 2 * 86400


class Helped:
    def __init__(self, home):
        self.home = Path(home)

    def tally(self, now: float = None) -> dict:
        """{"sentence": {...}, "ask": {...}, "mark": {...}}, of the last DAYS days. now: for tests."""
        now = now if now is not None else _dt.datetime.now().timestamp()
        since = now - DAYS * 86400
        out = {"sentence": {"kept": 0, "not_it": 0, "yours": 0, "open": 0, "nothing": 0}, "ask": {"answered": 0, "open": 0, "passed": 0}, "mark": {"right": 0, "wrong": 0}}
        out["sentence"] = self._sentences(since, now)
        out["ask"] = self._asks(since, now)
        out["mark"] = self._marks(since)
        return out

    def _sentences(self, since: float, now: float) -> dict:
        from .observer import Observer
        from .readings import Readings
        got = {"kept": 0, "not_it": 0, "yours": 0, "open": 0, "nothing": 0}
        o = Observer(self.home)
        if not o.path.exists():
            return got
        for line in {r["line"] for r in o.run("SELECT line FROM thought WHERE at>=?", (since,))}:
            v = o.run("SELECT * FROM thought WHERE line=? ORDER BY at DESC, rowid DESC LIMIT 1", (line,))
            if not v:
                continue
            v = v[0]
            if v["by"] == "no":
                got["not_it"] += 1
            elif v["by"] == "you":
                got["yours"] += 1
            else:
                r = next((x for x in Readings(o).of(line) if x["text"] == v["seems"] and x["fell"] is None), None)
                if r and r["for_i"] >= 2:
                    got["kept"] += 1
                elif now - v["at"] < QUIET:
                    got["open"] += 1
                else:
                    got["nothing"] += 1
        return got

    def _asks(self, since: float, now: float) -> dict:
        import sqlite3
        p = self.home / "trail.sqlite3"
        got = {"answered": 0, "open": 0, "passed": 0}
        if not p.exists():
            return got
        try:
            c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, timeout=5)
            try:
                c.row_factory = sqlite3.Row
                rows = [dict(r) for r in c.execute("SELECT at, answered FROM ask WHERE at>=?", (since,))]
            finally:
                c.close()
        except sqlite3.Error:
            return got                                     # no such table yet: nothing was asked
        for r in rows:
            if r["answered"] is not None:
                got["answered"] += 1
            elif now - r["at"] < QUIET:
                got["open"] += 1
            else:
                got["passed"] += 1                          # never answered: the question went after two days
        return got

    def asking(self) -> dict:
        """Today's requests: what left the laptop, by part, and what the day's allowance still has
        (caching.py). Counts only, no words, so it is shown also in a private view."""
        from .caching import Requests
        out = Requests(self.home).tally()
        try:
            from .trail_links import MODEL
            out["left"] = Requests(self.home).left_of(MODEL)
        except Exception:
            out["left"] = None
        return out

    def _marks(self, since: float) -> dict:
        import sqlite3
        p = self.home / "record.sqlite3"
        got = {"right": 0, "wrong": 0}
        if not p.exists():
            return got
        try:
            c = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, timeout=5)
            try:
                c.row_factory = sqlite3.Row
                rows = [dict(r) for r in c.execute("SELECT verdict, COUNT(*) AS n FROM item WHERE verdict<>'' AND at>=? GROUP BY verdict", (since,))]
            finally:
                c.close()
        except sqlite3.Error:
            return got                                     # no such table yet: nothing was marked
        got.update({r["verdict"]: r["n"] for r in rows if r["verdict"] in got})
        return got
