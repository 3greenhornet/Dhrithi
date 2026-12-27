"""Performer vs. Audience & AI balance target (`<home>/balance_target.json`).

At the operator's current stage (DSA / SQL / Java / aptitude / understanding their
own projects), active studying AND hands-on building both count as Performer
(`make`). Directing AI agents to build/audit features (`hand`), general
asking/meta chats (`join`), and passive watching (`watch`) form the
`Audience & AI` side — honest umbrella, never blurring watching with directing.

Override precedence:
    today (`YYYY-MM-DD`)  >  this week (`YYYY-Www`)  >  everyday default

Includes a milestone & slip-back state machine persisted in `<home>/balance_state.json`:
  - Quiet warmup: silent until >= min_minutes (default 60 min) of classifiable time.
  - 5% hysteresis deadband so hovering near a boundary never chatters.
  - 7 milestones: aud_half, aud_near, aud_over, perf_half, perf_near, perf_met, slip_back.
  - Exact recovery math: how many hands-on minutes bring the ratio back to target.
  - Rich rotating English-butler lines (zero repeating back-to-back) honoring `sir` /
    `Mr Bharath` / chosen address from `dhriti/butler.py`.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_MIN_PCT = 60
MIN_TRACKED_MINUTES = 60
HYSTERESIS_PCT = 5

MILESTONE_LINES: Dict[str, List[str]] = {
    "aud_half": [
        "Audience & AI has reached half of its allowance{addr_comma}. There is still ample room to bring Performer forward.",
        "A quiet word{addr_comma}: the scales are halfway toward the Audience & AI limit. Perhaps a stretch of hands-on study soon.",
        "Half the non-performer budget is spent{addr_comma}. A focused block now would keep the balance comfortable.",
    ],
    "aud_near": [
        "Audience & AI is three-quarters of the way to its limit{addr_comma}. {recover_hint}",
        "The scales are leaning noticeably now{addr_comma} — {other_pct}% Audience & AI. {recover_hint}",
        "A gentle reminder{addr_comma}: we are nearing the {max_other_pct}% Audience & AI line. {recover_hint}",
    ],
    "aud_over": [
        "We have crossed the {max_other_pct}% Audience & AI mark{addr_comma} ({perf_pct}% Performer so far). {recover_hint}",
        "The audience has had a generous share{addr_comma} — {perf_pct}% Performer against your {target}% aim. {recover_hint}",
        "You asked to hold at least {target}% Performer ({scope_lbl}){addr_comma}. Right now it stands at {perf_pct}%. {recover_hint}",
    ],
    "perf_half": [
        "Halfway to your {target}% Performer mark{addr_comma} ({perf_pct}% so far). Steady footing.",
        "A pleasing turn{addr_comma}: you have reached half of today's {target}% Performer goal.",
        "Half the distance covered{addr_comma} — {perf_pct}% Performer so far. Keep the rhythm calm.",
    ],
    "perf_near": [
        "Three-quarters of the way to your {target}% Performer aim{addr_comma} ({perf_pct}% so far). Nearly in balance.",
        "Close now{addr_comma}: {perf_pct}% Performer against your {target}% target.",
        "The scales are nearly level{addr_comma} — just a little further to reach {target}% Performer.",
    ],
    "perf_met": [
        "Mark held{addr_comma}: {perf_pct}% Performer, meeting your {target}% target. Well balanced.",
        "Your {target}% Performer aim is met{addr_comma} ({perf_pct}% so far). The ledger stands in good order.",
        "On course{addr_comma}: {perf_pct}% Performer has cleared the {target}% mark.",
    ],
    "slip_back": [
        "We had the scales higher earlier ({high_water}% Performer){addr_comma}, though they have slipped back to {perf_pct}%. {recover_hint}",
        "A little ground surrendered since earlier ({high_water}% down to {perf_pct}% Performer){addr_comma}. {recover_hint}",
        "The balance is beginning to tilt back{addr_comma} — from {high_water}% down to {perf_pct}% Performer. {recover_hint}",
    ],
}


def _iso_day(day: Optional[str] = None) -> str:
    return day or _dt.date.today().isoformat()


def _iso_week(day: Optional[str] = None) -> str:
    d = _dt.date.fromisoformat(_iso_day(day))
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def recovery_minutes(make_min: float, other_min: float, target_pct: int) -> int:
    """Exact additional hands-on minutes needed to restore `target_pct`% Performer."""
    t = max(0.05, min(0.95, target_pct / 100.0))
    need = (t * (make_min + other_min) - make_min) / (1.0 - t)
    return max(0, int(math.ceil(need))) if need > 0 else 0


class BalanceTarget:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.file = self.home / "balance_target.json"
        self.state_file = self.home / "balance_state.json"
        self._lock = threading.Lock()

    def _load(self) -> Dict[str, Any]:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {
                    "default": d.get("default") if isinstance(d.get("default"), dict) else {"enabled": False, "min_performer_pct": DEFAULT_MIN_PCT, "min_minutes": MIN_TRACKED_MINUTES},
                    "weeks": d.get("weeks") if isinstance(d.get("weeks"), dict) else {},
                    "days": d.get("days") if isinstance(d.get("days"), dict) else {},
                }
        except (OSError, ValueError):
            pass
        return {
            "default": {"enabled": False, "min_performer_pct": DEFAULT_MIN_PCT, "min_minutes": MIN_TRACKED_MINUTES},
            "weeks": {},
            "days": {},
        }

    def _save(self, d: Dict[str, Any]) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    def _load_state(self) -> Dict[str, Any]:
        try:
            d = json.loads(self.state_file.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_state(self, d: Dict[str, Any]) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.state_file)

    @staticmethod
    def _clamp_pct(val: Any) -> int:
        try:
            n = int(round(float(val)))
        except (TypeError, ValueError):
            n = DEFAULT_MIN_PCT
        return max(10, min(95, n))

    def _addr_string(self) -> str:
        try:
            from .butler import Butler
            addr = Butler(self.home).form_of()
        except Exception:
            addr = "you"
        if not addr or addr == "you":
            return ""
        return f", {addr}"

    def _pick_line(self, event: str, fmt: Dict[str, Any], day_state: Dict[str, Any]) -> str:
        bank = MILESTONE_LINES.get(event) or []
        if not bank:
            return ""
        last_map = day_state.setdefault("last_idx", {})
        prev = int(last_map.get(event, -1))
        idx = (prev + 1) % len(bank)
        last_map[event] = idx
        return bank[idx].format(**fmt)

    def effective(self, day: Optional[str] = None) -> Dict[str, Any]:
        d_str = _iso_day(day)
        w_str = _iso_week(d_str)
        with self._lock:
            store = self._load()
        if d_str in store["days"]:
            rec, src = store["days"][d_str], "day"
        elif w_str in store["weeks"]:
            rec, src = store["weeks"][w_str], "week"
        else:
            rec, src = store["default"], "default"
        min_p = self._clamp_pct(rec.get("min_performer_pct", DEFAULT_MIN_PCT))
        min_m = max(15, min(240, int(rec.get("min_minutes", store["default"].get("min_minutes", MIN_TRACKED_MINUTES)) or MIN_TRACKED_MINUTES)))
        return {
            "enabled": bool(rec.get("enabled", False)),
            "source": src,
            "day": d_str,
            "week": w_str,
            "min_performer_pct": min_p,
            "max_other_pct": 100 - min_p,
            "min_minutes": min_m,
            "has_day_override": d_str in store["days"],
            "has_week_override": w_str in store["weeks"],
            "default": {
                "enabled": bool(store["default"].get("enabled", False)),
                "min_performer_pct": self._clamp_pct(store["default"].get("min_performer_pct", DEFAULT_MIN_PCT)),
                "min_minutes": max(15, min(240, int(store["default"].get("min_minutes", MIN_TRACKED_MINUTES) or MIN_TRACKED_MINUTES))),
            },
        }

    def set_target(
        self,
        scope: str,
        min_performer_pct: Any,
        *,
        enabled: bool = True,
        day: Optional[str] = None,
        min_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        d_str = _iso_day(day)
        w_str = _iso_week(d_str)
        rec: Dict[str, Any] = {"enabled": bool(enabled), "min_performer_pct": self._clamp_pct(min_performer_pct)}
        if min_minutes is not None:
            rec["min_minutes"] = max(15, min(240, int(min_minutes)))
        with self._lock:
            store = self._load()
            if scope == "day":
                store["days"][d_str] = rec
            elif scope == "week":
                store["weeks"][w_str] = rec
            elif scope == "default":
                if "min_minutes" not in rec:
                    rec["min_minutes"] = int(store["default"].get("min_minutes", MIN_TRACKED_MINUTES) or MIN_TRACKED_MINUTES)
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

    def start_offline(self, subject: str = "Offline study", *, day: Optional[str] = None) -> Dict[str, Any]:
        """Start a manual offline study session (e.g. notebook DSA/SQL/aptitude)."""
        import time as _t
        d_str = _iso_day(day)
        clean_sub = " ".join(str(subject or "Offline study").split())[:80] or "Offline study"
        with self._lock:
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            ds["offline_active"] = {"subject": clean_sub, "started_at": _t.time()}
            self._save_state(all_st)
        return ds["offline_active"]

    def stop_offline(self, *, day: Optional[str] = None) -> int:
        """Stop an active offline study session and credit elapsed seconds to Performer."""
        import time as _t
        d_str = _iso_day(day)
        with self._lock:
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            act = ds.pop("offline_active", None)
            added = 0
            if isinstance(act, dict) and act.get("started_at"):
                added = max(0, min(8 * 3600, int(_t.time() - float(act["started_at"]))))
                ds["offline_secs"] = int(ds.get("offline_secs") or 0) + added
                ds.setdefault("offline_log", []).append({"subject": act.get("subject", "Offline study"), "secs": added})
                self._save_state(all_st)
        return added

    def set_no_goal_today(self, no_goal: bool, *, day: Optional[str] = None) -> Dict[str, Any]:
        """Confirm there is intentionally no goal today (silences the 3-hour goal nudge
        and surfaces a gentle offer to enable anti-springboarding)."""
        d_str = _iso_day(day)
        with self._lock:
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            ds["no_goal_today"] = bool(no_goal)
            self._save_state(all_st)
        return {"no_goal_today": bool(no_goal), "day": d_str}

    def goal_nudge(self, open_goals: int, total_min: int, *, day: Optional[str] = None) -> Dict[str, Any]:
        """3-hour no-goal nudge: fires after >= 180 min tracked with 0 open goals, unless
        the operator confirmed 'No goal today' (which then offers anti-springboarding)."""
        d_str = _iso_day(day)
        with self._lock:
            all_st = self._load_state()
            ds = all_st.get(d_str) or {}
            no_goal = bool(ds.get("no_goal_today", False))
        addr = self._addr_string()
        if open_goals > 0:
            return {"show": False, "no_goal_today": False, "offer_springboard": False, "message": ""}
        if no_goal:
            return {
                "show": True,
                "no_goal_today": True,
                "offer_springboard": True,
                "message": f"Understood{addr}: no goal today. Would you like to turn on anti-springboarding to keep browsing steady?",
            }
        if total_min >= 180:
            hrs = total_min // 60
            mins = total_min % 60
            dur = f"{hrs} h {mins} min" if mins else f"{hrs} h"
            return {
                "show": True,
                "no_goal_today": False,
                "offer_springboard": False,
                "message": f"You have been at the laptop for {dur} today with no goal set{addr}. Would you like to set one, or confirm there is no goal today?",
            }
        return {"show": False, "no_goal_today": False, "offer_springboard": False, "message": ""}

    def set_profile(self, profile: str, *, day: Optional[str] = None) -> str:
        """Switch current stage profile ('foundation' or 'engineering').
        Historical days keep their own saved profile so past ratios never rewrite."""
        p = "engineering" if str(profile or "").lower() == "engineering" else "foundation"
        d_str = _iso_day(day)
        with self._lock:
            store = self._load()
            store["profile"] = p
            self._save(store)
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            ds["profile"] = p
            self._save_state(all_st)
        return p

    def set_rest(self, resting: bool, *, day: Optional[str] = None) -> bool:
        """Mark intentional rest/leisure so balance nudges stay quiet while tracking continues."""
        d_str = _iso_day(day)
        with self._lock:
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            ds["rest_mode"] = bool(resting)
            self._save_state(all_st)
        return bool(resting)

    @staticmethod
    def weekly_weighted(week_days: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Weighted 7-day Performer ratio: sum(make) / sum(make + other).
        A 20-min day never weighs the same as an 8-hour day."""
        make_s = other_s = 0
        for row in week_days or []:
            parts = row.get("parts") or {}
            make_s += int(parts.get("make") or 0)
            other_s += int(parts.get("hand") or 0) + int(parts.get("join") or 0) + int(parts.get("watch") or 0)
        total_s = make_s + other_s
        perf_pct = round(100 * make_s / total_s) if total_s > 0 else 0
        return {
            "total_min": round(total_s / 60),
            "performer_min": round(make_s / 60),
            "other_min": round(other_s / 60),
            "performer_pct": perf_pct,
            "other_pct": (100 - perf_pct) if total_s > 0 else 0,
            "days_with_data": sum(1 for r in (week_days or []) if sum(int((r.get("parts") or {}).get(k) or 0) for k in ("make", "hand", "join", "watch")) >= 60),
        }

    def evaluate(
        self,
        parts: Dict[str, Any],
        *,
        day: Optional[str] = None,
        min_minutes: Optional[int] = None,
        week_days: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        import time as _t
        eff = self.effective(day)
        d_str = eff["day"]
        warmup = eff["min_minutes"] if min_minutes is None else max(1, int(min_minutes))
        with self._lock:
            store_cfg = self._load()
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            offline_saved = int(ds.get("offline_secs") or 0)
            offline_act = ds.get("offline_active") if isinstance(ds.get("offline_active"), dict) else None
            offline_live = max(0, int(_t.time() - float(offline_act["started_at"]))) if (offline_act and offline_act.get("started_at")) else 0
            offline_s = offline_saved + offline_live
            rest_mode = bool(ds.get("rest_mode", False))
            profile = str(ds.get("profile") or store_cfg.get("profile") or "foundation")

        make_s = int(parts.get("make") or 0) + offline_s
        hand_s = int(parts.get("hand") or 0)
        join_s = int(parts.get("join") or 0)
        watch_s = int(parts.get("watch") or 0)
        other_s = hand_s + join_s + watch_s
        total_s = make_s + other_s
        make_m = make_s / 60.0
        other_m = other_s / 60.0
        total_min = round(total_s / 60.0)

        perf_pct = round(100 * make_s / total_s) if total_s > 0 else 0
        other_pct = (100 - perf_pct) if total_s > 0 else 0
        target = eff["min_performer_pct"]
        max_other = eff["max_other_pct"]
        rec_min = recovery_minutes(make_m, other_m, target)
        below = bool(eff["enabled"] and not rest_mode and total_min >= warmup and perf_pct < target)
        status = "resting" if rest_mode else (
            "warming_up" if (eff["enabled"] and total_min < warmup) else (
                "off" if not eff["enabled"] else ("on_course" if perf_pct >= target else "at_risk")
            )
        )

        event = ""
        msg = ""
        high_water = 0
        with self._lock:
            all_st = self._load_state()
            ds = all_st.setdefault(d_str, {"high_water": 0, "fired": [], "last_idx": {}, "last_msg": "", "last_event": ""})
            fired = set(ds.get("fired") or [])
            high_water = int(ds.get("high_water") or 0)

            if eff["enabled"] and not rest_mode and total_min >= warmup:
                if perf_pct > high_water:
                    high_water = perf_pct
                    ds["high_water"] = high_water

                # Detect meaningful milestone crossings with 5% hysteresis
                if perf_pct >= target and "perf_met" not in fired:
                    event = "perf_met"
                elif perf_pct >= 0.75 * target and "perf_near" not in fired and "perf_met" not in fired:
                    event = "perf_near"
                elif perf_pct >= 0.50 * target and "perf_half" not in fired and "perf_near" not in fired and "perf_met" not in fired:
                    event = "perf_half"
                elif (
                    high_water >= 0.50 * target
                    and perf_pct <= high_water - HYSTERESIS_PCT
                    and perf_pct < target
                    and "slip_back" not in fired
                ):
                    event = "slip_back"
                elif other_pct > max_other and "aud_over" not in fired:
                    event = "aud_over"
                elif other_pct >= 0.75 * max_other and "aud_near" not in fired and "aud_over" not in fired:
                    event = "aud_near"
                elif other_pct >= 0.50 * max_other and "aud_half" not in fired and "aud_near" not in fired and "aud_over" not in fired:
                    event = "aud_half"

                if event:
                    fired.add(event)
                    ds["fired"] = sorted(fired)
                    scope_lbl = {"day": "today", "week": "this week", "default": "your daily target"}[eff["source"]]
                    recover_hint = (
                        "That mark is out of reach for today — a clean start tomorrow works better."
                        if rec_min > 360
                        else (
                            f"About {rec_min} min hands-on would restore your {target}% mark."
                            if rec_min > 0
                            else "A calm stretch now keeps the balance steady."
                        )
                    )
                    fmt = {
                        "addr_comma": self._addr_string(),
                        "target": target,
                        "max_other_pct": max_other,
                        "perf_pct": perf_pct,
                        "other_pct": other_pct,
                        "high_water": high_water,
                        "scope_lbl": scope_lbl,
                        "recover_hint": recover_hint,
                    }
                    msg = self._pick_line(event, fmt, ds)
                    ds["last_msg"] = msg
                    ds["last_event"] = event
                    self._save_state(all_st)
                else:
                    msg = str(ds.get("last_msg") or "")
                    event = str(ds.get("last_event") or "")
                    if perf_pct > int(ds.get("high_water_saved", 0)):
                        ds["high_water_saved"] = high_water
                        self._save_state(all_st)

        return {
            **eff,
            "status": status,
            "profile": profile,
            "rest_mode": rest_mode,
            "offline_min": round(offline_s / 60.0),
            "offline_active": offline_act,
            "weekly": self.weekly_weighted(week_days or []) if week_days is not None else None,
            "total_min": total_min,
            "performer_min": round(make_m),
            "other_min": round(other_m),
            "audience_min": round(watch_s / 60.0),
            "delegated_min": round(hand_s / 60.0),
            "asking_min": round(join_s / 60.0),
            "performer_pct": perf_pct,
            "other_pct": other_pct,
            "recovery_min": rec_min,
            "high_water_pct": high_water,
            "below_target": below,
            "milestone_event": event,
            "intervene_message": msg,
        }
