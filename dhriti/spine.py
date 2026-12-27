"""Unified read spine for Dhriti.

Instead of letting `observer.sqlite3`, `trail.sqlite3`, `screen.sqlite3`, and
`chats.sqlite3` each tell a slightly different version of the day, `UnifiedDay`
provides one canonical read-only snapshot combining all four (without any
destructive DB migration):

  - `time`: honest foreground breakdown from `screen.sqlite3` + `my_day.py`,
    with `private_window_secs` separated cleanly from unattributed browser time.
  - `observer_lines`: the strongest cross-site / cross-day activity graph
    (powered by `steps.py`, `links.py`, `knowledge.sqlite3`, and `tiebreak()`).
  - `pieces`: named cross-site clusters from `observer.sqlite3`.
  - `trail_summary`: concise summary of `trail.sqlite3` focus checks.
  - `divergence`: explicit drift signals whenever the stores disagree, so
    mismatches surface immediately instead of hiding silently across pages.
"""
from __future__ import annotations

import datetime as _dt
import time
from pathlib import Path
from typing import Any, Dict, List


class UnifiedDay:
    """Single canonical read model across observer, trail, screen, and chats."""

    def __init__(self, home, now=time.time):
        self.home = Path(home)
        self.now = now

    def snapshot(self, day: str = "") -> Dict[str, Any]:
        day = day or _dt.date.fromtimestamp(self.now()).isoformat()
        from .my_day import MyDay
        from .observer import Observer
        from .screen_time import ScreenTime
        from .trail import Trail, _bounds

        a, b = _bounds(day)
        md = MyDay(self.home, now=self.now)
        dv = md.view(day)
        st = ScreenTime(self.home, now=self.now)
        raw_spans = st.rows(a, b)
        private_secs = round(sum(r["end"] - r["start"] for r in raw_spans if r.get("topic") == "Private window"))
        unattrib_browser_secs = round(
            sum(
                r["end"] - r["start"]
                for r in raw_spans
                if (r.get("app") or "").lower() in ("brave", "chrome", "edge", "firefox")
                and not (r.get("site") or "")
                and r.get("topic") != "Private window"
            )
        )

        # Canonical cross-site story from observer.sqlite3
        obs = Observer(self.home, now=self.now)
        lines = obs.lines(day, private=False) if obs.path.exists() else []
        obs_steps = [s for ln in lines for s in ln.get("steps", [])]
        pieces: List[Dict[str, Any]] = []
        if obs.path.exists():
            try:
                pieces = obs.run(
                    "SELECT p.name, COUNT(*) AS steps FROM piece p "
                    "JOIN placed pl ON pl.piece=p.id "
                    "GROUP BY p.id ORDER BY steps DESC LIMIT 12"
                )
            except Exception:
                pieces = []

        # Trail summary (focus checks, NOT the sole source of activity history)
        tr = Trail(self.home, now=self.now)
        td = tr.day(day)
        trail_short = td.get("short") or {}

        # Chats count
        chats_count = 0
        chats_db = self.home / "chats.sqlite3"
        if chats_db.exists():
            try:
                import sqlite3
                c = sqlite3.connect(chats_db, timeout=5)
                try:
                    chats_count = int(c.execute("SELECT COUNT(*) FROM conv").fetchone()[0])
                finally:
                    c.close()
            except Exception:
                chats_count = 0

        # Explicit cross-store divergence checks (no silent lies!)
        divergence: List[str] = []
        if unattrib_browser_secs >= 1800:
            divergence.append(
                f"{round(unattrib_browser_secs / 60)} min of browser time had no tab site "
                "(pre-ping transition, new tab, or extensionless page)."
            )
        if private_secs >= 60:
            divergence.append(
                f"{round(private_secs / 60)} min was in a private window (content intentionally not recorded)."
            )
        if len(obs_steps) > 0 and len(td.get("entries") or []) > 0:
            ratio = len(obs_steps) / max(1, len(td.get("entries") or []))
            if ratio < 0.35 or ratio > 3.0:
                divergence.append(
                    f"Observer ({len(obs_steps)} steps) and Trail ({len(td.get('entries') or [])} entries) "
                    "differ substantially for this day."
                )

        return {
            "ok": True,
            "day": day,
            "time": {
                "parts": dv.get("parts") or {},
                "kinds": dv.get("kinds") or {},
                "private_window_secs": private_secs,
                "unattributed_browser_secs": unattrib_browser_secs,
                "patterns": st.patterns(),
            },
            "observer": {
                "line_count": len(lines),
                "step_count": len(obs_steps),
                "fact_links": sum(1 for s in obs_steps if s.get("sure") == "fact"),
                "orphans": sum(1 for s in obs_steps if not s.get("parent")),
                "pieces": pieces,
            },
            "trail": {
                "entry_count": len(td.get("entries") or []),
                "short": trail_short,
            },
            "chats": {
                "conversations": chats_count,
            },
            "threads": dv.get("threads") or [],
            "divergence": divergence,
        }
