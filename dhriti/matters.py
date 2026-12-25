"""What the person says matters, against what the days contain, over weeks.

For every goal that stands today: the pieces near it in meaning on this laptop, the time each took week by week, and the stand
the work reached. Said as hours and names; a goal with nothing near it is said as that — nothing near it. No judgement, only
the days compared with the words. This is the one-day comparison of goals, grown to weeks.
"""
from __future__ import annotations

import datetime as _dt
import time
from pathlib import Path
from typing import Dict, List

from .focus import FocusStore
from .observer import Observer
from .semantic import dot, from_blob, normalize
from .stands import Stands

NEAR = 0.74              # the same closeness the sorting of pieces uses
WEEKS = 4                # how many weeks back the hours are counted
MOST = 30 * 60           # one step counts at most half an hour


class Matters:
    def __init__(self, home, client, now=time.time):
        self.home, self.client, self.now = Path(home), client, now

    def _keys(self) -> List[str]:
        today = _dt.date.fromtimestamp(self.now())
        return [f"{(today - _dt.timedelta(days=7 * w)).isocalendar()[0]}-W{(today - _dt.timedelta(days=7 * w)).isocalendar()[1]:02d}" for w in range(WEEKS)][::-1]

    def of(self, private: bool = False) -> dict:
        f = FocusStore(self.home)
        goals = [g["text"] for g in f.day()["goals"]]
        rows = Observer(self.home, now=self.now).run("SELECT p.id AS piece, p.name, s.at, s.last, s.vec FROM piece p"
                                                     " JOIN placed x ON x.piece=p.id JOIN step s ON s.id=x.step WHERE p.private=?", (int(private),))
        if not goals:
            return {"goals": [], "weeks": self._keys()}
        gv = [normalize(v) for v in self.client.embed(goals, kind="plain")]
        near: Dict[int, Dict[str, dict]] = {}
        for r in rows:
            if not r["vec"]:
                continue
            v, mins = list(from_blob(r["vec"])), max(0.0, min((r["last"] or r["at"]) - r["at"], MOST))
            for i, g in enumerate(gv):
                if dot(v, g) < NEAR:
                    continue
                e = near.setdefault(i, {}).setdefault(r["piece"], {"name": r["name"], "weeks": {}, "steps": 0})
                e["steps"] += 1
                w = _dt.date.fromtimestamp(r["at"]).isocalendar()
                e["weeks"][f"{w[0]}-W{w[1]:02d}"] = e["weeks"].get(f"{w[0]}-W{w[1]:02d}", 0.0) + mins
        stands = Stands(Observer(self.home, now=self.now)).of(private)
        out = []
        for i, g in enumerate(goals):
            found = near.get(i, {})
            hours = sum(sum(e["weeks"].values()) for e in found.values())
            out.append({"text": g, "hours": round(hours / 3600, 1), "near": [{"name": e["name"], "stand": stands.get(p, {}).get("state", ""),
                                        "said": stands.get(p, {}).get("said", ""), "hours": round(sum(e["weeks"].values()) / 3600, 1),
                                        "weeks": {k: round(e["weeks"].get(k, 0) / 3600, 1) for k in self._keys()}} for p, e in
                       sorted(found.items(), key=lambda x: -sum(x[1]["weeks"].values()))[:5]]})
        return {"goals": out, "weeks": self._keys()}
