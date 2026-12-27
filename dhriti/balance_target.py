"""Performer vs. non-performer time balance target (`<home>/balance_target.json`).

Operator-configurable ratio with three clean override scopes:
    today (`YYYY-MM-DD`)  >  this week (`YYYY-Www`)  >  everyday default

    performer      = make  (hands-on Doing & studying)
    non_performer  = hand + join + watch  (Delegated to AI + Asking & talking + Audience)
    (unclear time is excluded so blank tabs / Explorer never skew the ratio)

When enabled and enough time is recorded (>= min_minutes), Dhriti surfaces a
calm factual reminder if performer % stays below target (or non-performer %
exceeds 100 - target).
"""
from __future__ import annotations

import datetime as _dt
import json
import threading
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_MIN_PCT = 60
MIN_TRACKED_MINUTES = 20


def _iso_day(day: Optional[str] = None) -> str:
    return day or _dt.date.today().isoformat()


def _iso_week(day: Optional[str] = None) -> str:
    d = _dt.date.fromisoformat(_iso_day(day))
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


class BalanceTarget:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.file = self.home / "balance_target.json"
        self._lock = threading.Lock()

    def _load(self) -> Dict[str, Any]:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {
                    "default": d.get("default") if isinstance(d.get("default"), dict) else {"enabled": False, "min_performer_pct": DEFAULT_MIN_PCT},
                    "weeks": d.get("weeks") if isinstance(d.get("weeks"), dict) else {},
                    "days": d.get("days") if isinstance(d.get("days"), dict) else {},
                }
        except (OSError, ValueError):
            pass
        return {
            "default": {"enabled": False, "min_performer_pct": DEFAULT_MIN_PCT},
            "weeks": {},
            "days": {},
        }

    def _save(self, d: Dict[str, Any]) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    @staticmethod
    def _clamp_pct(val: Any) -> int:
        try:
            n = int(round(float(val)))
        except (TypeError, ValueError):
            n = DEFAULT_MIN_PCT
        return max(10, min(95, n))

    def effective(self, day: Optional[str] = None) -> Dict[str, Any]:
        d_str = _iso_day(day)
        w_str = _iso_week(d_str)
        with self._lock:
            store = self._load()
        if d_str in store["days"]:
            rec = store["days"][d_str]
            src = "day"
        elif w_str in store["weeks"]:
            rec = store["weeks"][w_str]
            src = "week"
        else:
            rec = store["default"]
            src = "default"
        min_p = self._clamp_pct(rec.get("min_performer_pct", DEFAULT_MIN_PCT))
        return {
            "enabled": bool(rec.get("enabled", False)),
            "source": src,
            "day": d_str,
            "week": w_str,
            "min_performer_pct": min_p,
            "max_other_pct": 100 - min_p,
            "has_day_override": d_str in store["days"],
            "has_week_override": w_str in store["weeks"],
            "default": {
                "enabled": bool(store["default"].get("enabled", False)),
                "min_performer_pct": self._clamp_pct(store["default"].get("min_performer_pct", DEFAULT_MIN_PCT)),
            },
        }

    def set_target(
        self,
        scope: str,
        min_performer_pct: Any,
        *,
        enabled: bool = True,
        day: Optional[str] = None,
    ) -> Dict[str, Any]:
        d_str = _iso_day(day)
        w_str = _iso_week(d_str)
        rec = {"enabled": bool(enabled), "min_performer_pct": self._clamp_pct(min_performer_pct)}
        with self._lock:
            store = self._load()
            if scope == "day":
                store["days"][d_str] = rec
            elif scope == "week":
                store["weeks"][w_str] = rec
            elif scope == "default":
                store["default"] = rec
            else:
                raise ValueError("scope must be 'day', 'week', or 'default'")
            self._save(store)
        return self.effective(d_str)

    def clear_override(self, scope: str, *, day: Optional[str] = None) -> Dict[str, Any]:
        d_str = _iso_day(day)
        w_str = _iso_week(d_str)
        with self._lock:
            store = self._load()
            if scope == "day":
                store["days"].pop(d_str, None)
            elif scope == "week":
                store["weeks"].pop(w_str, None)
            elif scope == "default":
                store["default"]["enabled"] = False
            else:
                raise ValueError("scope must be 'day', 'week', or 'default'")
            self._save(store)
        return self.effective(d_str)

    def evaluate(
        self,
        parts: Dict[str, Any],
        *,
        day: Optional[str] = None,
        min_minutes: int = MIN_TRACKED_MINUTES,
    ) -> Dict[str, Any]:
        eff = self.effective(day)
        make_s = int(parts.get("make") or 0)
        hand_s = int(parts.get("hand") or 0)
        join_s = int(parts.get("join") or 0)
        watch_s = int(parts.get("watch") or 0)
        other_s = hand_s + join_s + watch_s
        total_s = make_s + other_s
        total_min = round(total_s / 60)

        perf_pct = round(100 * make_s / total_s) if total_s > 0 else 0
        other_pct = (100 - perf_pct) if total_s > 0 else 0
        below = bool(
            eff["enabled"]
            and total_min >= min_minutes
            and (perf_pct < eff["min_performer_pct"] or other_pct > eff["max_other_pct"])
        )
        msg = ""
        if below:
            scope_lbl = {"day": "today", "week": "this week", "default": "your daily target"}[eff["source"]]
            try:
                from .butler import Butler
                addr = Butler(self.home).form_of()
            except Exception:
                addr = "you"
            if addr == "Mr Bharath":
                msg = (
                    f"Mr Bharath, you aimed for at least {eff['min_performer_pct']}% performer ({scope_lbl}). "
                    f"So far: {perf_pct}% performer, {other_pct}% non-performer "
                    f"(delegated/asking/audience). Perhaps it is time to switch back to doing it yourself."
                )
            elif addr and addr != "you":
                msg = (
                    f"You aimed for at least {eff['min_performer_pct']}% performer ({scope_lbl}). "
                    f"So far: {perf_pct}% performer, {other_pct}% non-performer "
                    f"(delegated/asking/audience). Perhaps it is time to switch back to doing it yourself, {addr}."
                )
            else:
                msg = (
                    f"You aimed for at least {eff['min_performer_pct']}% performer ({scope_lbl}). "
                    f"So far: {perf_pct}% performer, {other_pct}% non-performer "
                    f"(delegated/asking/audience). Perhaps it is time to switch back to doing it yourself."
                )
        return {
            **eff,
            "total_min": total_min,
            "performer_min": round(make_s / 60),
            "other_min": round(other_s / 60),
            "performer_pct": perf_pct,
            "other_pct": other_pct,
            "below_target": below,
            "intervene_message": msg,
        }
