"""The butler's own notes on where the thread was lost, in plain words.

For each of the last seven days that had a goal: the lines of thought that
wandered off it — knowing, not for the goal, not on purpose — grouped by
where they went. Each note says how many times, how long, around what hour,
and how often goal work came back after them. The trail and the day page hold
the exact steps; this is the reading of them, and every entry names its day
and its branch, so the provenance is one click away. Recorded data only, no
request, nothing said anywhere: a page shows it, and pages ask nothing.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import List

from .doing import KNOW, TRY, READ
from .my_day import MyDay

MOST = 5                     # the largest wanderings shown
LONG_ENOUGH = 5 * 60         # a wandering shorter than this is not a note


class DriftNote:
    def __init__(self, home, now=time.time):
        self.home, self.now = Path(home), now
        self.day = MyDay(home, now)

    def of(self) -> List[dict]:
        md, out = self.day, {}
        today = md.today()
        for i in range(7):
            d = _days_ago(today, i)
            threads = md.threads(d)
            if not threads or not self._had_goal(d):
                continue
            served = [t for t in threads if self._served(t)]
            for t in threads:
                if t["kind"] != KNOW or t["goal"] or t["flag"] or t["secs"] < LONG_ENOUGH:
                    continue
                key = t["title"] or t["name"]
                e = out.setdefault(key.lower(), {"name": key, "count": 0, "secs": 0, "hours": set(),
                                                 "back": 0, "day": d, "id": t["id"]})
                e["count"], e["secs"] = e["count"] + 1, e["secs"] + t["secs"]
                e["hours"].add(time.localtime(t["start"]).tm_hour)
                if any(s["start"] >= t["end"] - 60 for s in served):
                    e["back"] += 1
                e["day"], e["id"] = d, t["id"]
        notes = [{"name": e["name"], "count": e["count"], "mins": round(e["secs"] / 60),
                  "hours": sorted(e["hours"]), "back": e["back"], "day": e["day"], "id": e["id"]}
                 for e in out.values() if e["count"] >= 2 or e["secs"] >= 20 * 60]
        return sorted(notes, key=lambda n: -n["mins"])[:MOST]

    def _had_goal(self, day: str) -> bool:
        d = self.day.focus._load()
        return bool(d.get("days", {}).get(day, {}).get("goals")) or \
            any(_same_day(r["at"], day) for r in d.get("finished", []))

    @staticmethod
    def _served(t: dict) -> bool:
        """A line of thought that served a goal: its own goal, or making/trying
        on a subject one of today's goals had."""
        return bool(t["goal"] or t["goals"]) or t["kind"] in (TRY, READ)


def _days_ago(today: str, n: int) -> str:
    import datetime as _dt
    return (_dt.date.fromisoformat(today) - _dt.timedelta(days=n)).isoformat()


def _same_day(at: float, day: str) -> bool:
    import datetime as _dt
    return _dt.date.fromtimestamp(at).isoformat() == day
