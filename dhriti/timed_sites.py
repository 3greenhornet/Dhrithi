"""Timed sites: useful but distracting, so closed until the operator opens one
from the extension popup for a set number of minutes, with a reason.

Which sites: section [timed_sites] of <home>/blocklist.txt (dhriti/blocklist.py).
Opens are kept in <home>/timed_sites.json. A site still listed under [sites] or
[distraction_sites], or still waiting out its 24 h after being moved from there,
cannot be opened: moving a line is not a way around the lock.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from . import blocklist

MINUTES = (10, 20, 30)
MIN_REASON = 3
KEEP_DAYS = 14
FILENAME = "timed_sites.json"


def _guard_state() -> Path:
    return Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Dhriti Guard" / "state.json"


def _read(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class TimedSites:
    def __init__(self, home, guard_state: Optional[Path] = None):
        self.home = Path(home)
        self.path = self.home / FILENAME
        self.guard_state = guard_state or _guard_state()

    def _opens(self) -> list:
        v = _read(self.path).get("opens")
        return v if isinstance(v, list) else []

    def _save(self, opens: list, now: float):
        opens = [o for o in opens if o["at"] > now - KEEP_DAYS * 86400]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"opens": opens}, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def _locked_until(self, site: str) -> float:
        """When the 24 h wait after leaving the locked list ends (0 = no wait)."""
        removed = [0.0]
        st = _read(self.home / "blocklist_state.json")
        for sec in ("sites", "distraction_sites"):
            removed.append(float((st.get(sec) or {}).get(site) or 0))
        # the Windows layer keeps its own clock, a couple of minutes behind
        g = float((_read(self.guard_state).get("sites") or {}).get(site) or 0)
        removed.append(g + 120 if g else 0)
        last = max(removed)
        return last + blocklist.COOL_OFF_HOURS * 3600 if last else 0.0

    def state(self, now: Optional[float] = None) -> dict:
        now = time.time() if now is None else now
        bl = blocklist.load(self.home)
        locked = set(bl["sites"]) | set(bl["distraction_sites"])
        midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        rows = []
        opens = self._opens()
        for s in bl["timed_sites"]:
            wait = self._locked_until(s)
            waiting = s in locked or wait > now
            mine = [o for o in opens if o["site"] == s]
            cur = next((o for o in reversed(mine) if o["until"] > now), None)
            today = [o for o in mine if o["until"] > midnight]
            used = sum(min(o["until"], now) - max(o["at"], midnight) for o in today)
            rows.append({"site": s, "until": int(cur["until"]) if cur and not waiting else 0,
                         "why": cur["why"] if cur and not waiting else "",
                         "waiting": waiting, "opens_at": int(wait) if wait > now else 0,
                         "times_today": len(today), "minutes_today": int(round(used / 60))})
        return {"ok": True, "now": int(now), "minutes": list(MINUTES), "sites": rows}

    def open(self, site: str, minutes: int, why: str, now: Optional[float] = None) -> dict:
        now = time.time() if now is None else now
        row = next((r for r in self.state(now)["sites"] if r["site"] == site), None)
        if row is None:
            raise ValueError("not a timed site")
        if row["waiting"]:
            raise ValueError("still on the locked list; the 24 hour wait is not over")
        if row["until"]:
            raise ValueError("already open")
        if int(minutes) not in MINUTES:
            raise ValueError(f"minutes must be one of {MINUTES}")
        why = " ".join(str(why or "").split())[:200]
        if len(why) < MIN_REASON:
            raise ValueError("write what you need it for")
        self._save(self._opens() + [{"site": site, "at": now, "until": now + int(minutes) * 60, "why": why}], now)
        return self.state(now)

    def close(self, site: str, now: Optional[float] = None) -> dict:
        now = time.time() if now is None else now
        opens = self._opens()
        for o in opens:
            if o["site"] == site and o["until"] > now:
                o["until"] = now
        self._save(opens, now)
        return self.state(now)
