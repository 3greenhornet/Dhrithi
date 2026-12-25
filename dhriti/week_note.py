"""The notebook for the week, in plain words: what grew, what was put off, what came back, how sure it is.

Pieces of the last seven days. Grew: the most new steps. Came back: steps again after three quiet days. Put off: nothing for
days while it stood half-done. How sure: the strength of the leading reading of each of its lines that has one. Never a
judgement — the notebook only says what the days hold, and a line with no reading is not counted at all.
"""
from __future__ import annotations

from typing import Dict, List

from .observer import Observer
from .readings import Readings
from .stands import Stands

WEEK = 7 * 86400
GAP = 3 * 86400              # three quiet days: coming back
MOST = 30 * 60               # one step counts at most half an hour


class WeekNote:
    def __init__(self, observer: Observer):
        self.o = observer

    def of(self, private: bool = False) -> dict:
        now, rows = self.o.now(), self.o.run("SELECT p.id AS piece, p.name, s.id, s.at, s.last, s.line FROM piece p"
                                             " JOIN placed x ON x.piece=p.id JOIN step s ON s.id=x.step WHERE p.private=? ORDER BY s.at", (int(private),))
        pieces: Dict[str, List[dict]] = {}
        for r in rows:
            pieces.setdefault(r["piece"], []).append(r)
        stands, reads = Stands(self.o).of(private), Readings(self.o)
        grew, came, off, sure_sum, sure_of = [], [], [], 0.0, 0
        for pid, steps in pieces.items():
            ats = sorted(s["at"] for s in steps)
            week = [s for s in steps if s["at"] > now - WEEK]
            stand = stands.get(pid, {})
            for line in {s["line"] for s in week if s["line"]}:
                lead = next((r for r in reads.of(line) if r["fell"] is None), None)
                if lead:
                    sure_sum, sure_of = sure_sum + lead["sure"], sure_of + 1
            if week:
                order = sorted(steps, key=lambda s: s["at"])
                back = next(((s["at"] - p["at"], s["at"]) for s, p in zip(order[1:], order[:-1]) if s["at"] - p["at"] >= GAP and s["at"] > now - WEEK), None)
                if back:
                    came.append({"name": steps[0]["name"], "gap": round(back[0] / 86400)})
                if len(week) >= 2:
                    grew.append({"name": steps[0]["name"], "new": len(week), "hours": round(sum(max(0.0, min(s["last"] - s["at"], MOST)) for s in week) / 3600, 1),
                                 "stand": stand.get("state", ""), "said": stand.get("said", "")})
            elif 3 * 86400 < now - ats[-1] <= 3 * WEEK and stand.get("state") not in ("done", "left", "idea"):
                off.append({"name": steps[0]["name"], "quiet": round((now - ats[-1]) / 86400), "stand": stand.get("state", ""), "said": stand.get("said", "")})
        grew.sort(key=lambda g: (-g["new"], -g["hours"]))
        return {"grew": grew[:5], "came_back": came[:5], "put_off": off[:6], "sure": round(sure_sum / sure_of, 2) if sure_of else None, "sure_of": sure_of}
