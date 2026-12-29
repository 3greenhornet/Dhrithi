"""Today's focus and the one relevance judge every surface uses.

Focus goals are plain text the operator adds at any moment (tester page,
popup, the on-page focus bar, or the "add as goal" button on a prompt).
They are a testing-stage instrument: adding is instant, removing is
instant, every change is in the ledger. A sealed day plan, when present,
is added to the anchors.

judge(text, kind) answers "does this serve today's focus?":
1. local embedding similarity to every goal (sidecar, bge-base);
2. in the unsure band, optionally an LLM (Groq / OpenRouter / OpenAI key
   from an env file the operator named) asked with the goals; cached;
3. the operator's own corrections ("this is on focus") win next time.

Trackers turn verdicts into behaviour per surface, never on one sample:
- chat: streak of off-focus replies (prompt + the AI's answer) per thread;
- search: off-focus searches within 20 minutes;
- youtube: off-focus watch minutes today since the last grant.
"""
from __future__ import annotations

import hashlib
import http.client
import datetime as _dt
import difflib
import json
import re
import os
import socket
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from .constants import DEFAULT_HOME
from .semantic import SidecarClient, SidecarUnavailable, dot, normalize
from .trail_topics import TOPICS

ON, OFF = 0.58, 0.48          # bge-base, evaluated 2026-12-09 on on/off-plan prompts
GOAL_V = "2026-12-25"         # version of the goal check's prompt; a new one invalidates the cached answers
DEFAULT_LIMITS = {"chat_in_a_row": 3, "search_in_a_row": 3, "youtube_minutes": 3, "grant_minutes": 10, "grants_per_day": 2}
DEFAULT_WORKDAY = {"start": "", "end": "", "working_days": [0, 1, 2, 3, 4, 5, 6]}
DEFAULT_ENV_FILE = str(DEFAULT_HOME / ".env")      # keys of its own, outside the repo and never in the daily copy
_lock = threading.Lock()
_vec_cache: Dict[str, list] = {}
_llm_cache: Dict[str, dict] = {}
_state: Dict[str, dict] = {}   # per-day trackers (in memory; ledger keeps the history)


BACK = (3, 10, 30)      # days until a finished goal is asked about


def _plus(days: int) -> str:
    return (_dt.date.fromisoformat(_today()) + _dt.timedelta(days=days)).isoformat()


def _today() -> str:
    import datetime as _dt
    return _dt.date.today().isoformat()


# ------------------------------------------------------------------ store
class FocusStore:
    def __init__(self, home: Path):
        self.path = Path(home) / "focus.json"

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, d: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def _archive_expired_finished(self) -> dict:
        """Move completed goals older than 30 days to a retained archive, never delete them."""
        with _lock:
            d = self._load()
            cutoff = time.time() - 30 * 86400
            keep, expired = [], []
            for row in d.get("finished", []):
                stamp = row.get("at")
                if isinstance(stamp, (int, float)) and stamp <= cutoff:
                    expired.append({**row, "archived_at": time.time(),
                                    "archive_reason": "Completed more than 30 days ago"})
                else:
                    keep.append(row)
            if expired:
                d["finished"] = keep
                d.setdefault("archived", []).extend(expired)
                # Completed records are retained without an arbitrary count-based expiry.
                d["archive_notice"] = {"date": _today(), "count": len(expired)}
                self._save(d)
            return d

    @staticmethod
    def _pause_goal_session(goal: dict, stop_at: float, reason: str) -> bool:
        started = goal.get("session_started_at")
        if not started:
            return False
        try:
            start = float(started)
        except (TypeError, ValueError):
            goal["session_started_at"] = None
            goal["session_heartbeat_at"] = None
            goal["session_state"] = "paused"
            return True
        end = max(start, min(float(stop_at), time.time()))
        seconds = max(0, int(end - start))
        goal["work_seconds"] = max(0, int(goal.get("work_seconds") or 0)) + seconds
        goal.setdefault("session_history", []).append({
            "started_at": start, "ended_at": end, "seconds": seconds, "reason": reason
        })
        goal["session_history"] = goal["session_history"][-100:]
        goal["session_started_at"] = None
        goal["session_heartbeat_at"] = None
        goal["session_state"] = "paused"
        return True

    @staticmethod
    def _workday_boundary(d: dict, date: str) -> float:
        close = d.get("workday_closes", {}).get(date)
        if close and close.get("closed_at"):
            try:
                return _dt.datetime.fromisoformat(close["closed_at"]).timestamp()
            except (TypeError, ValueError):
                pass
        workday = {**DEFAULT_WORKDAY, **d.get("workday", {})}
        try:
            day = _dt.date.fromisoformat(date)
            if workday.get("start") and workday.get("end") and day.weekday() in workday.get("working_days", []):
                end = _dt.datetime.strptime(workday["end"], "%H:%M").time()
                return _dt.datetime.combine(day, end).timestamp()
            return _dt.datetime.combine(day + _dt.timedelta(days=1), _dt.time.min).timestamp()
        except (TypeError, ValueError):
            return _dt.datetime.combine(_dt.date.fromisoformat(date) + _dt.timedelta(days=1), _dt.time.min).timestamp()

    def _pause_day_sessions(self, d: dict, date: str, stop_at: float, reason: str) -> bool:
        rows = d.get("days", {}).get(date, {}).get("goals", [])
        changed = False
        for goal in rows:
            changed = self._pause_goal_session(goal, stop_at, reason) or changed
        return changed

    def day(self, date: Optional[str] = None) -> dict:
        d = self._archive_expired_finished()
        date = date or _today()
        if date == _today() and date not in d.get("days", {}):
            d = self._carry_forward(date) or d
        workday = {**DEFAULT_WORKDAY, **d.get("workday", {})}
        close = d.get("workday_closes", {}).get(date)
        now = _dt.datetime.now()
        workday_state = "not_configured"
        if close:
            workday_state = "closed"
        elif date != _today():
            workday_state = "past" if date < _today() else "future"
        elif not workday.get("start") or not workday.get("end"):
            workday_state = "not_configured"
        elif _dt.date.fromisoformat(date).weekday() not in workday.get("working_days", []):
            workday_state = "non_working_day"
        else:
            local_time = now.strftime("%H:%M")
            workday_state = "before" if local_time < workday["start"] else ("ended" if local_time >= workday["end"] else "active")
        if date == _today():
            with _lock:
                latest = self._load()
                rows = latest.get("days", {}).get(date, {}).get("goals", [])
                now_epoch = time.time()
                boundary = self._workday_boundary(latest, date) if workday.get("start") and workday.get("end") else now_epoch
                stale_changed = False
                for goal in rows:
                    started = goal.get("session_started_at")
                    if not started:
                        continue
                    try:
                        heartbeat = float(goal.get("session_heartbeat_at") or started)
                        if now_epoch - heartbeat > 180:
                            stop_at = min(now_epoch, heartbeat + 180, boundary)
                            reason = "workday_end" if workday_state in ("ended", "closed", "past") and boundary <= heartbeat + 180 else "activity_heartbeat_lost"
                            stale_changed = self._pause_goal_session(goal, stop_at, reason) or stale_changed
                    except (TypeError, ValueError):
                        stale_changed = self._pause_goal_session(goal, now_epoch, "activity_heartbeat_invalid") or stale_changed
                if stale_changed:
                    self._save(latest)
                d = latest
        if workday_state in ("ended", "closed", "past"):
            with _lock:
                latest = self._load()
                latest_close = latest.get("workday_closes", {}).get(date)
                stop_at = self._workday_boundary(latest, date) if workday_state != "closed" else (
                    _dt.datetime.fromisoformat(latest_close["closed_at"]).timestamp()
                    if latest_close and latest_close.get("closed_at") else time.time())
                if self._pause_day_sessions(latest, date, stop_at, "workday_end"):
                    self._save(latest)
                d = latest
        day = d.get("days", {}).get(date) or {"goals": [], "grants": []}
        goals = []
        for g in day.get("goals", []):
            since = g.get("since") or self._since(d, g["text"], date)
            created = None
            try:
                created = _dt.datetime.fromisoformat(str(g.get("created_at") or ""))
            except ValueError:
                try:
                    created = _dt.datetime.combine(_dt.date.fromisoformat(since),
                                                   _dt.datetime.strptime(str(g.get("added_at") or "00:00"), "%H:%M").time())
                except ValueError:
                    created = _dt.datetime.combine(_dt.date.fromisoformat(since), _dt.time.min)
            elapsed = max(0, int((now - created).total_seconds() // 3600))
            goals.append({**g, "since": since,
                          "days": (_dt.date.fromisoformat(date) - _dt.date.fromisoformat(since)).days + 1,
                          "elapsed_total_hours": elapsed,
                          "elapsed_days": elapsed // 24,
                          "work_seconds": max(0, int(g.get("work_seconds") or 0)),
                          "session_running": bool(g.get("session_started_at")),
                          "session_pause_reason": ((g.get("session_history") or [])[-1].get("reason", "")
                                                   if not g.get("session_started_at") and g.get("session_history") else "")})
        return {"date": date, "goals": goals,
                "carry_notice": [g for g in goals if g.get("source") == "carried" and not g.get("carry_acknowledged")],
                "postponed": self.postponed(),
                "archived": d.get("archived", [])[-100:],
                "archive_notice": d.get("archive_notice", {}),
                "workday": workday,
                "workday_status": {"state": workday_state, "closed_at": close.get("closed_at", "") if close else "",
                                   "active_goals": len(goals), "date": date},
                "grants": day.get("grants", []),
                "playlists": d.get("playlists", []), "limits": {**DEFAULT_LIMITS, **d.get("limits", {})},
                "corrections": d.get("corrections", []), "llm": d.get("llm", {"env_file": DEFAULT_ENV_FILE})}

    @staticmethod
    def _since(d: dict, text: str, date: str) -> str:
        """The first day of the unbroken row of days a goal was carried through."""
        first = date
        for k in sorted((k for k in d.get("days", {}) if k < date), reverse=True):
            if not any(g["text"].lower() == text.lower() for g in d["days"][k].get("goals", [])):
                break
            first = k
        return first

    def _carry_forward(self, date: str):
        """A new day starts with the most recent day's unfinished goals (source "carried"),
        so checks never go idle at midnight. Finishing or removing them all keeps the next day empty."""
        with _lock:
            d = self._load()
            days = d.setdefault("days", {})
            if date in days:
                return d
            prev = sorted(k for k in days if k < date)
            if not prev or not days[prev[-1]].get("goals"):
                return None
            previous_date = prev[-1]
            if self._pause_day_sessions(d, previous_date, self._workday_boundary(d, previous_date), "day_rollover"):
                pass
            days[date] = {"goals": [{**g, "since": g.get("since") or self._since(d, g["text"], previous_date),
                                     "id": uuid.uuid4().hex[:8], "source": "carried",
                                     "carried_from": prev[-1], "carry_acknowledged": False,
                                     "added_at": time.strftime("%H:%M")} for g in days[prev[-1]]["goals"]],
                          "grants": []}
            self._save(d)
            return d

    def _mutate(self, fn) -> dict:
        with _lock:
            d = self._load()
            d.setdefault("days", {})
            fn(d)
            self._save(d)
        return self.day()

    def add_goal(self, text: str, source: str = "unknown") -> dict:
        text = " ".join(str(text or "").split())[:200]
        if len(text) < 2:
            raise ValueError("goal text is empty")
        def fn(d):
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            if not any(g["text"].lower() == text.lower() for g in day["goals"]):
                day["goals"].append({"id": uuid.uuid4().hex[:8], "text": text, "source": source, "since": _today(),
                                     "added_at": time.strftime("%H:%M"),
                                     "created_at": _dt.datetime.now().isoformat(timespec="seconds"),
                                     "work_seconds": 0, "session_started_at": None,
                                     "session_heartbeat_at": None,
                                     "session_state": "not_started", "session_history": []})
        return self._mutate(fn)

    def remove_goal(self, goal_id: str) -> dict:
        def fn(d):
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            gone = [g for g in day["goals"] if g["id"] == goal_id]
            for g in gone:
                self._pause_goal_session(g, time.time(), "goal_removed")
                d.setdefault("dropped", []).append({"text": g["text"], "at": time.time(),
                                                   "work_seconds": int(g.get("work_seconds") or 0),
                                                   "session_history": g.get("session_history", [])})
            day["goals"] = [g for g in day["goals"] if g["id"] != goal_id]
            d["dropped"] = d.get("dropped", [])[-200:]
        return self._mutate(fn)

    # ----------------------------------------------------- postponed goals
    def postponed(self) -> List[dict]:
        """All deliberately postponed goals, across dates; separate from carried-forward work."""
        d = self._load()
        out = []
        now = time.time()
        for item in d.get("postponed", []):
            row = dict(item)
            if not row.get("created_at"):
                try:
                    day = _dt.date.fromisoformat(str(row.get("since") or _today()))
                    clock = _dt.datetime.strptime(str(row.get("added_at") or "00:00"), "%H:%M").time()
                    row["created_at"] = _dt.datetime.combine(day, clock).isoformat(timespec="seconds")
                except ValueError:
                    pass
            at = row.get("postponed_at")
            row["postponed_days"] = max(0, int((now - at) // 86400)) if isinstance(at, (int, float)) else 0
            try:
                created = _dt.datetime.fromisoformat(str(row.get("created_at") or ""))
            except ValueError:
                created = None
            if created is not None:
                clock_now = _dt.datetime.now(created.tzinfo) if created.tzinfo else _dt.datetime.now()
                row["elapsed_total_hours"] = max(0, int((clock_now - created).total_seconds() // 3600))
            out.append(row)
        return sorted(out, key=lambda x: (str(x.get("resume_on") or "9999-12-31"), float(x.get("postponed_at") or 0)))

    def similar_goals(self, text: str, limit: int = 3) -> List[dict]:
        """Conservative local-only suggestions across today's and postponed goals; never merges automatically."""
        clean = " ".join(str(text or "").casefold().split())[:200]
        tokens = set(re.findall(r"[a-z0-9]+", clean))
        stop = {"a", "an", "the", "to", "for", "of", "on", "in", "and", "or", "my", "with", "from", "please"}
        tokens -= stop
        if not clean:
            return []
        d = self._load()
        today_goals = self.day().get("goals", [])
        candidates = []
        candidates.extend({**g, "status": "active"} for g in today_goals)
        candidates.extend({**g, "status": "postponed"} for g in d.get("postponed", []))
        found = []
        seen = set()
        for item in candidates:
            title = " ".join(str(item.get("text") or "").casefold().split())
            if not title or item.get("id") in seen:
                continue
            other = set(re.findall(r"[a-z0-9]+", title)) - stop
            shared = len(tokens & other)
            seq = difflib.SequenceMatcher(None, clean, title).ratio()
            if title != clean and shared < 2 and seq < 0.82:
                continue
            overlap = shared / max(1, len(tokens | other))
            containment = shared / max(1, min(len(tokens), len(other)))
            score = max(seq, overlap, containment * 0.82)
            if score >= 0.58:
                seen.add(item.get("id"))
                found.append({"id": item.get("id"), "text": item.get("text", ""),
                              "status": item.get("status"), "resume_on": item.get("resume_on", ""),
                              "score": round(score, 2)})
        found.sort(key=lambda x: (-x["score"], x["status"] != "postponed", x["text"].casefold()))
        return found[:max(1, min(5, int(limit)))]

    def postpone_goal(self, goal_id: str, reason: str = "", resume_on: str = "") -> dict:
        """Move one active goal to the cross-day postponed list without dropping its history."""
        goal_id = str(goal_id or "")[:40]
        reason = " ".join(str(reason or "").split())[:300]
        resume_on = str(resume_on or "").strip()[:10]
        if resume_on:
            try:
                _dt.date.fromisoformat(resume_on)
            except ValueError as exc:
                raise ValueError("resume date must be YYYY-MM-DD") from exc
        result = {}
        def fn(d):
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            current = next((g for g in day["goals"] if g.get("id") == goal_id), None)
            if not current:
                raise ValueError("that active goal is no longer on today's list")
            self._pause_goal_session(current, time.time(), "postponed")
            item = {**current, "id": uuid.uuid4().hex[:12], "source_goal_id": goal_id,
                    "postponed_at": time.time(), "postponed_reason": reason,
                    "resume_on": resume_on, "status": "postponed"}
            day["goals"] = [g for g in day["goals"] if g.get("id") != goal_id]
            d.setdefault("postponed", []).append(item)
            d["postponed"] = d["postponed"][-500:]
            result.update(item)
        self._mutate(fn)
        return result

    def schedule_postponed(self, item_id: str, resume_on: str = "") -> dict:
        """Set or clear the intended resume date; the owner still chooses when to activate it."""
        item_id = str(item_id or "")[:40]
        resume_on = str(resume_on or "").strip()[:10]
        if resume_on:
            try:
                _dt.date.fromisoformat(resume_on)
            except ValueError as exc:
                raise ValueError("resume date must be YYYY-MM-DD") from exc
        result = {}
        def fn(d):
            item = next((x for x in d.setdefault("postponed", []) if x.get("id") == item_id), None)
            if not item:
                raise ValueError("that postponed goal is no longer available")
            item["resume_on"] = resume_on
            result.update(item)
        self._mutate(fn)
        return result

    def resume_postponed(self, item_id: str) -> dict:
        """Put a postponed goal into today's active list by explicit owner choice."""
        item_id = str(item_id or "")[:40]
        result = {}
        def fn(d):
            rows = d.setdefault("postponed", [])
            item = next((x for x in rows if x.get("id") == item_id), None)
            if not item:
                raise ValueError("that postponed goal is no longer available")
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            if any(g.get("text", "").casefold() == str(item.get("text", "")).casefold() for g in day["goals"]):
                raise ValueError("a goal with this title is already active today")
            goal = {"id": uuid.uuid4().hex[:8], "text": item["text"],
                    "source": "resumed", "since": item.get("since") or _today(),
                    "created_at": item.get("created_at") or _dt.datetime.now().isoformat(timespec="seconds"),
                    "work_seconds": max(0, int(item.get("work_seconds") or 0)),
                    "session_started_at": None, "session_heartbeat_at": None, "session_state": "paused",
                    "session_history": item.get("session_history", []),
                    "added_at": time.strftime("%H:%M"), "resumed_from": item_id}
            day["goals"].append(goal)
            rows.remove(item)
            result.update(goal)
        self._mutate(fn)
        return result

    def drop_postponed(self, item_id: str, reason: str = "") -> dict:
        """Owner drops a postponed goal; keep a compact record in dropped history."""
        item_id = str(item_id or "")[:40]
        reason = " ".join(str(reason or "").split())[:300]
        result = {}
        def fn(d):
            rows = d.setdefault("postponed", [])
            item = next((x for x in rows if x.get("id") == item_id), None)
            if not item:
                raise ValueError("that postponed goal is no longer available")
            rows.remove(item)
            record = {"text": item.get("text", ""), "at": time.time(),
                      "reason": reason or item.get("postponed_reason", ""),
                      "source": "postponed", "postponed_at": item.get("postponed_at"),
                      "work_seconds": int(item.get("work_seconds") or 0),
                      "session_history": item.get("session_history", [])}
            d.setdefault("dropped", []).append(record)
            d["dropped"] = d["dropped"][-200:]
            result.update(record)
        self._mutate(fn)
        return result

    def delete_postponed(self, item_id: str) -> dict:
        """Immediately and permanently remove a postponed item from the active store."""
        item_id = str(item_id or "")[:40]
        removed = {}
        def fn(d):
            rows = d.setdefault("postponed", [])
            item = next((x for x in rows if x.get("id") == item_id), None)
            if not item:
                raise ValueError("that postponed goal is no longer available")
            rows.remove(item)
            removed.update(item)
        self._mutate(fn)
        return removed

    def acknowledge_carried(self, goal_id: str) -> dict:
        """Record that the owner has reviewed a goal carried into today."""
        goal_id = str(goal_id or "")[:40]
        def fn(d):
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            goal = next((g for g in day["goals"] if g.get("id") == goal_id), None)
            if not goal or goal.get("source") != "carried":
                raise ValueError("that carried-forward goal is no longer awaiting review")
            goal["carry_acknowledged"] = True
        return self._mutate(fn)

    # ------------------------------------------------- workday window
    def set_workday(self, start: str = "", end: str = "", working_days=None) -> dict:
        """Save the owner's local-time work window. Empty start and end disable automatic timing."""
        start, end = str(start or "").strip(), str(end or "").strip()
        for label, value in (("start", start), ("end", end)):
            if value:
                try:
                    _dt.datetime.strptime(value, "%H:%M")
                except ValueError as exc:
                    raise ValueError(f"workday {label} must use HH:MM") from exc
        if bool(start) != bool(end):
            raise ValueError("enter both a start and an end time, or leave both blank")
        if start and start == end:
            raise ValueError("workday start and end cannot be the same")
        if start and end <= start:
            raise ValueError("workday end must be later than start; overnight windows are not supported yet")
        if working_days is None:
            working_days = self._load().get("workday", DEFAULT_WORKDAY).get("working_days", DEFAULT_WORKDAY["working_days"])
        try:
            days = sorted(set(int(x) for x in working_days))
        except (TypeError, ValueError):
            raise ValueError("working days must be numbers from 0 (Monday) to 6 (Sunday)")
        if not days or any(x < 0 or x > 6 for x in days):
            raise ValueError("choose at least one working day from Monday to Sunday")
        config = {"start": start, "end": end, "working_days": days, "clock": "computer local time"}
        def fn(d):
            d["workday"] = config
        self._mutate(fn)
        return config

    def close_workday(self) -> dict:
        """Record an explicit end-of-day review without dropping unfinished goals."""
        result = {}
        def fn(d):
            date = _today()
            rows = d.setdefault("days", {}).setdefault(date, {"goals": [], "grants": []}).get("goals", [])
            closes = d.setdefault("workday_closes", {})
            if date in closes:
                result.update(closes[date])
                return
            closed_at = _dt.datetime.now().isoformat(timespec="seconds")
            self._pause_day_sessions(d, date, time.time(), "workday_closed")
            record = {"closed_at": closed_at,
                      "unfinished_count": len(rows), "unfinished_goal_ids": [g.get("id", "") for g in rows]}
            closes[date] = record
            result.update(record)
        self._mutate(fn)
        return result

    def reopen_workday(self) -> bool:
        """Undo today's explicit close when the owner reopens the workday."""
        removed = []
        def fn(d):
            removed.append(d.setdefault("workday_closes", {}).pop(_today(), None))
        self._mutate(fn)
        return bool(removed and removed[0])

    # ------------------------------------------------- explicit work sessions
    def start_goal_session(self, goal_id: str) -> dict:
        state = self.day()["workday_status"]["state"]
        if state in ("before", "ended", "closed", "non_working_day", "past", "future"):
            raise ValueError("a work session can start only inside an open workday; configure a window or reopen today's workday")
        goal_id = str(goal_id or "")[:40]
        now = time.time()
        def fn(d):
            rows = d.setdefault("days", {}).setdefault(_today(), {"goals": [], "grants": []})["goals"]
            goal = next((g for g in rows if g.get("id") == goal_id), None)
            if not goal:
                raise ValueError("that goal is not active today")
            for other in rows:
                if other.get("session_started_at") and other.get("id") != goal_id:
                    self._pause_goal_session(other, now, "switched_goal")
            if not goal.get("session_started_at"):
                goal["session_started_at"] = now
                goal["session_heartbeat_at"] = now
                goal["session_state"] = "running"
                goal.setdefault("work_seconds", 0)
                goal.setdefault("session_history", [])
        self._mutate(fn)
        return self.goal(goal_id)

    def pause_goal_session(self, goal_id: str, reason: str = "owner_paused") -> dict:
        goal_id = str(goal_id or "")[:40]
        result = {}
        def fn(d):
            rows = d.setdefault("days", {}).setdefault(_today(), {"goals": [], "grants": []})["goals"]
            goal = next((g for g in rows if g.get("id") == goal_id), None)
            if not goal:
                raise ValueError("that goal is not active today")
            self._pause_goal_session(goal, time.time(), reason)
            result.update(goal)
        self._mutate(fn)
        return result

    def heartbeat_goal_session(self, goal_id: str) -> bool:
        """Refresh the extension's active/idle lease; missing heartbeats never count as work."""
        goal_id = str(goal_id or "")[:40]
        changed = []
        def fn(d):
            rows = d.setdefault("days", {}).setdefault(_today(), {"goals": [], "grants": []})["goals"]
            goal = next((g for g in rows if g.get("id") == goal_id), None)
            if not goal or not goal.get("session_started_at"):
                return
            goal["session_heartbeat_at"] = time.time()
            changed.append(True)
        self._mutate(fn)
        return bool(changed)

    # ------------------------------------------------- finished goals
    def goal(self, goal_id: str) -> dict:
        g = next((g for g in self.day()["goals"] if g["id"] == goal_id), None)
        if not g:
            raise ValueError("that goal is not on today's list any more")
        return g

    def finish_goal(self, goal_id: str, stats: dict) -> dict:
        """Off today's list and into the finished ones, with what my_day.py measured."""
        g = self.goal(goal_id)
        ask = stats["try"] + stats["read"] >= 600        # studied for ten minutes or more: worth a question later
        rec = {"id": g["id"], "text": g["text"], "since": g["since"], "days": g["days"],
               "created_at": g.get("created_at", ""), "completed_at": _dt.datetime.now().isoformat(timespec="seconds"),
               "work_seconds": int(g.get("work_seconds") or 0), "session_history": g.get("session_history", []),
               "at": time.time(), "note": "", "answers": [],
               "next": _plus(BACK[0]) if ask else "", "n": 0, **stats}
        def fn(d):
            rows = d["days"].setdefault(_today(), {"goals": [], "grants": []})["goals"]
            current = next((x for x in rows if x.get("id") == goal_id), None)
            if not current:
                raise ValueError("that goal is no longer active")
            self._pause_goal_session(current, time.time(), "goal_completed")
            rec["work_seconds"] = int(current.get("work_seconds") or 0)
            rec["session_history"] = current.get("session_history", [])
            rows[:] = [x for x in rows if x["id"] != goal_id]
            d.setdefault("finished", []).append(rec)
        self._mutate(fn)
        return rec

    def finished(self) -> List[dict]:
        return self._load().get("finished", [])

    def delete_goal_history(self, goal_id: str) -> dict:
        """Immediately remove one completed or archived goal after explicit owner confirmation."""
        goal_id = str(goal_id or "")[:40]
        removed = {}
        def fn(d):
            for bucket in ("finished", "archived"):
                rows = d.setdefault(bucket, [])
                item = next((row for row in rows if str(row.get("id")) == goal_id), None)
                if item:
                    rows.remove(item)
                    removed.update(item)
                    return
            raise ValueError("that completed or archived goal is no longer available")
        self._mutate(fn)
        return removed

    def _finished(self, goal_id: str, fn) -> dict:
        out = {}
        def go(d):
            r = next((r for r in d.get("finished", []) if r["id"] == goal_id), None)
            if not r:
                raise ValueError("that finished goal is gone")
            fn(d, r)
            out.update(r)
        self._mutate(go)
        return out

    def reopen(self, goal_id: str) -> dict:
        def fn(d, r):
            d["finished"].remove(r)
            goals = d["days"].setdefault(_today(), {"goals": [], "grants": []})["goals"]
            if not any(g["text"].lower() == r["text"].lower() for g in goals):
                goals.append({"id": r["id"], "text": r["text"], "source": "reopened", "since": r["since"],
                              "created_at": r.get("created_at", ""), "work_seconds": int(r.get("work_seconds") or 0),
                              "session_started_at": None, "session_heartbeat_at": None, "session_state": "paused",
                              "session_history": r.get("session_history", []), "added_at": time.strftime("%H:%M")})
        return self._finished(goal_id, fn)

    def note(self, goal_id: str, note: str) -> dict:
        """One line of what stuck. Written down means it can be asked back, however short the time."""
        def fn(d, r):
            r["note"] = " ".join(str(note or "").split())[:300]
            if r["note"] and not r["next"] and not r["answers"]:
                r["next"] = _plus(BACK[0])
        return self._finished(goal_id, fn)

    def due(self) -> Optional[dict]:
        """A finished goal to ask about, at most one a day."""
        d = self._load()
        if d.get("asked_on") == _today():
            return None
        r = next((r for r in d.get("finished", []) if r.get("next") and r["next"] <= _today()), None)
        if r:
            self._mutate(lambda d: d.__setitem__("asked_on", _today()))
        return r

    def recalled(self, goal_id: str, got: str) -> dict:
        """got: yes | partly | no | later | stop. Known: asked again after 10, then 30 days."""
        if got not in ("yes", "partly", "no", "later", "stop"):
            raise ValueError("unknown answer")
        def fn(d, r):
            if got in ("yes", "partly", "no"):
                r["answers"].append({"at": time.time(), "got": got})
            r["n"] = r["n"] + 1 if got == "yes" else r["n"]
            r["next"] = "" if got == "stop" or r["n"] >= len(BACK) else _plus(1 if got == "later" else BACK[r["n"]])
        return self._finished(goal_id, fn)

    def carry_yesterday(self) -> dict:
        import datetime as _dt
        y = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
        prev = self._load().get("days", {}).get(y, {}).get("goals", [])
        for g in prev:
            self.add_goal(g["text"], source="carried")
        return self.day()

    # ---------------------------------------------------- a goal put off
    def put_off(self) -> Optional[dict]:
        """A goal carried on the list for days without being asked about:
        offered back once. "Keep" and "off" end it for that goal; a closed
        question without an answer may come back after a week, no sooner."""
        d = self._load()
        asked = {a["text"].lower(): a for a in d.get("asked_off", [])}
        for g in self.day()["goals"]:
            if g["days"] < 4:
                continue
            a = asked.get(g["text"].lower())
            if a and (a.get("got") in ("keep", "off")
                      or (a.get("at") and time.time() - a["at"] < 7 * 86400)):
                continue
            return {"id": g["id"], "text": g["text"], "since": g["since"], "days": g["days"]}
        return None

    def put_off_answer(self, text: str, got: str) -> dict:
        """got: keep | off | close. "off" also takes the goal off today's list."""
        if got not in ("keep", "off", "close"):
            raise ValueError("unknown answer")

        def fn(d):
            entries = [a for a in d.get("asked_off", [])
                       if a["text"].lower() != str(text or "").strip().lower()]
            entries.append({"text": str(text or "").strip()[:200], "got": got, "at": time.time()})
            d["asked_off"] = entries[-200:]
            if got == "off":
                day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
                day["goals"] = [g for g in day["goals"] if g["text"].lower() != str(text or "").strip().lower()]
                d.setdefault("dropped", []).append({"text": str(text or "").strip()[:200], "at": time.time()})
                d["dropped"] = d.get("dropped", [])[-200:]
        return self._mutate(fn)

    def add_playlist(self, list_id: str, title: str = "") -> dict:
        list_id = str(list_id or "").strip()[:64]
        if not list_id:
            raise ValueError("playlist id is empty")
        def fn(d):
            pl = d.setdefault("playlists", [])
            if not any(p["id"] == list_id for p in pl):
                pl.append({"id": list_id, "title": str(title)[:200]})
        return self._mutate(fn)

    def grant(self, surface: str, minutes: int) -> dict:
        cap = int(self.day()["limits"].get("grants_per_day", 2))
        used = sum(1 for g in self.day()["grants"] if g.get("surface") == surface)
        if used >= cap:
            raise ValueError(f"no more minutes today: {used} of {cap} already used on {surface}")
        def fn(d):
            day = d["days"].setdefault(_today(), {"goals": [], "grants": []})
            day.setdefault("grants", []).append({"surface": surface, "minutes": int(minutes), "at": time.time()})
        return self._mutate(fn)

    def set_limits(self, limits: dict) -> dict:
        def fn(d):
            cur = d.setdefault("limits", {})
            for k in DEFAULT_LIMITS:
                if k in limits:
                    cur[k] = max(1, min(240, int(limits[k])))
        return self._mutate(fn)

    def set_llm(self, env_file: str) -> dict:
        return self._mutate(lambda d: d.__setitem__("llm", {"env_file": str(env_file).strip()}))

    def correct(self, text_hash: str, on_focus: bool) -> dict:
        def fn(d):
            c = d.setdefault("corrections", [])
            c[:] = [x for x in c if x["h"] != text_hash][-499:]
            c.append({"h": text_hash, "on": bool(on_focus)})
        return self._mutate(fn)


# -------------------------------------------------------------------- llm
def _env_keys(env_file: str) -> Dict[str, str]:
    keys = {}
    try:
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                keys[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY"):
        if os.environ.get(k):
            keys[k] = os.environ[k]
    return keys


_ctx = None


def _ssl_ctx():
    """HTTPS context that survives a malformed certificate in the Windows
    store (it breaks ssl.create_default_context on this machine): certifi
    if installed, else Windows roots loaded one at a time."""
    global _ctx
    if _ctx is not None:
        return _ctx
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = True, ssl.CERT_REQUIRED
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        for store in ("ROOT", "CA"):
            try:
                for cert, enc, trust in ssl.enum_certificates(store):
                    if enc == "x509_asn":
                        try:
                            ctx.load_verify_locations(cadata=cert)
                        except Exception:
                            pass
            except Exception:
                pass
    _ctx = ctx
    return ctx


class _HTTPS(http.client.HTTPSConnection):
    """IPv4 first. Where IPv6 is announced but never answers (this machine,
    2026-12-23), the default order spends the whole timeout on every IPv6
    address before each request: 17 s instead of 0.6."""

    def connect(self):
        found = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        last = OSError("no address")
        for family, kind, proto, _, addr in sorted(found, key=lambda x: x[0] != socket.AF_INET):
            s = socket.socket(family, kind, proto)
            try:
                s.settimeout(self.timeout)
                s.connect(addr)
                self.sock = self._context.wrap_socket(s, server_hostname=self.host)
                return
            except OSError as e:
                s.close()
                last = e
        raise last


class _Handler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_HTTPS, req, context=_ssl_ctx())


def open_online(req, timeout: float):
    """urlopen for the online models."""
    return urllib.request.build_opener(_Handler()).open(req, timeout=timeout)


PROVIDERS = [
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-20b"),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions", "meta-llama/llama-3.1-8b-instruct"),
    ("OPENAI_API_KEY", "https://api.openai.com/v1/chat/completions", "gpt-4o-mini"),
]


def llm_status(env_file: str) -> dict:
    keys = _env_keys(env_file)
    if keys.get("GROQ_API_KEY"):
        return {"available": True, "provider": "groq", "model": PROVIDERS[0][2]}
    return {"available": False, "provider": None, "model": None}


def _llm_model(env_file: str) -> str:
    """Which model the goal check asks (Groq-only policy via dhriti/llm.py)."""
    keys = _env_keys(env_file)
    if keys.get("GROQ_API_KEY"):
        return f"groq:{PROVIDERS[0][2]}"
    return "none"


def ask_llm(env_file: str, goals: List[str], text: str, kind: str, timeout: float = 4.0) -> tuple:
    """-> (answer | None, how large the ask was, how long it took). Groq-only via llm.py switchboard."""
    from . import llm
    prompt = (
        "You check whether someone's current activity serves their goals for today.\n"
        f"Goals today:\n- " + "\n- ".join(goals) + "\n\n"
        f"Activity ({kind}):\n{text[:1800]}\n\n"
        "Topics to choose from: " + "; ".join(t for t in TOPICS if kind == "chat" or t != "Small talk") + "\n\n"
        "Count it as relevant if it directly works on a goal OR is a needed side-question for one "
        "(a concept, error, tool or prerequisite of a goal). Entertainment, trivia, shopping, gossip, "
        "nostalgia and unrelated curiosity are not relevant.\n"
        'Reply with JSON only: {"relevant": true|false, "why": "<= 12 words", '
        '"topic": "the closest topic from the list, copied exactly"'
        + "}")
    try:
        d, _, chars, ms, _ = llm.call_json(
            env_file=env_file, prompt=prompt, part="goal",
            models=("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
            max_tokens=400, timeout=timeout, opener=open_online,
        )
    except llm.Busy:
        return None, 0, 0
    if not d:
        return None, 0, 0
    return {"relevant": bool(d.get("relevant")), "why": str(d.get("why", ""))[:120],
            "topic": d.get("topic") if d.get("topic") in TOPICS else "",
            "points": [str(p)[:32] for p in d.get("points") or [] if isinstance(p, str)][:3],
            "provider": "groq"}, chars, ms


def _hypothesis_meta(extra: Optional[dict]) -> dict:
    """Structured navigation provenance forwarded to hypotheses.py (no extra LLM call)."""
    e = extra or {}
    out = {}
    for k in ("origin", "from_offered", "from_search", "in_vidura", "returned_to_goal", "same_branch", "topic_sim"):
        if k in e and e[k] is not None:
            out[k] = e[k]
    return out


def _hypothesis_text(text: str, kind: str, extra: Optional[dict]) -> str:
    """Include real navigation provenance in the observation text when callers provide it."""
    e = extra or {}
    tags = []
    if e.get("from_offered") or e.get("origin") in ("offered", "autoplay", "recommendation"):
        tags.append("offered autoplay recommendation")
    if e.get("from_search") or e.get("origin") == "search":
        tags.append("searched")
    if e.get("in_vidura") or e.get("origin") == "vidura":
        tags.append("watched from saved vidura playlist")
    if e.get("returned_to_goal"):
        tags.append("came back resumed")
    suffix = (" [" + ", ".join(tags) + "]") if tags else ""
    return f"off-focus: {text[:200]} ({kind}){suffix}"


# ------------------------------------------------------------------ judge
class FocusJudge:
    def __init__(self, home: Path, db=None, client: Optional[SidecarClient] = None, ledger=None, llm_enabled: bool = True):
        self.home = Path(home)
        self.store = FocusStore(self.home)
        self.db, self.ledger = db, ledger
        self.client = client or SidecarClient(self.home, timeout=8)
        self.llm_enabled = llm_enabled

    def anchors(self) -> List[str]:
        day = self.store.day()
        out = [g["text"] for g in day["goals"]]
        if self.db is not None:
            try:
                from .chat_watch import ChatWatch
                row = self.db.query_one("SELECT 1 FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'", (_today(),))
                if row:
                    out += [a for a in ChatWatch(self.db, self.client)._plan_anchors(_today()) if a and a.strip()]
            except Exception:
                pass
        # Wire open promised commitments whose day is near enough to matter (attentive+)
        if (self.home / "commitments.json").exists():
            try:
                from .commitments import Commitments
                cm = Commitments(self.home, today=_today)
                for c in cm.open_(_today()):
                    if c.get("authority") != "promised":
                        continue
                    u = cm.urgency(c, _today())
                    if u["level"] in ("attentive", "serious", "critical"):
                        out += [r["label"] for r in u["outstanding"] if r.get("label")]
            except Exception:
                pass
        return [a for a in dict.fromkeys(out) if a.strip()]

    def _vecs(self, texts: List[str]) -> List[list]:
        miss = [t for t in texts if t not in _vec_cache]
        if miss:
            for t, v in zip(miss, self.client.embed(miss, kind="plain")):
                _vec_cache[t] = normalize(v)
            if len(_vec_cache) > 4000:
                _vec_cache.clear()
        return [_vec_cache[t] for t in texts]

    def judge(self, text: str, kind: str, record: bool = True, extra: Optional[dict] = None) -> dict:
        text = " ".join(str(text or "").split())[:3000]
        goals = self.anchors()
        h = hashlib.sha256(text.lower().encode()).hexdigest()
        base = {"kind": kind, "text_sha256": h, "goals": len(goals)}
        if not text:
            raise ValueError("empty text")
        if not goals:
            res = {**base, "verdict": "no_focus", "score": None, "by": "none", "why": "no focus goals set today"}
            return self._out(res, record, extra)
        corr = next((c for c in self.store.day()["corrections"] if c["h"] == h), None)
        vecs = self._vecs([text] + goals)
        sims = [dot(vecs[0], g) for g in vecs[1:]]
        best = max(range(len(sims)), key=lambda i: sims[i])
        score = sims[best]
        res = {**base, "score": round(score, 3), "closest_goal": goals[best]}
        if corr:
            res.update(verdict="on" if corr["on"] else "off", by="your correction", why="you marked this before")
        elif score >= ON:
            res.update(verdict="on", by="model", why=f"close to: {goals[best]}")
        elif score <= OFF - 0.06 or not self.llm_enabled:
            res.update(verdict="off" if score <= OFF else "unsure", by="model", why="far from every goal")
        else:
            ck = hashlib.sha256((h + "|" + "|".join(goals)).encode()).hexdigest()
            ans, cached, chars, ms = _llm_cache.get(ck), False, 0, 0
            from .caching import AnswerCache, Requests
            ac = AnswerCache(self.home)
            ac.prune()
            if ans is None:                      # in memory no more: the disk answer, by fingerprint with goals, prompt and model
                env = self.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE)
                ans = ac.get("goal", GOAL_V, _llm_model(env), ck)
                cached = ans is not None
            if ans is None:
                ans, chars, ms = ask_llm(self.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE), goals, self._to_send(text, kind), kind)
                if ans is not None:
                    _llm_cache[ck] = ans
                    ac.put("goal", GOAL_V, _llm_model(self.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE)), ck, ans)
            if ans is None:
                res.update(verdict="off" if score <= OFF else "unsure", by="model", why="LLM unavailable")
            else:
                without = "off" if score <= OFF else "unsure"           # what the verdict would have been without the model
                res.update(verdict="on" if ans["relevant"] else "off", by=("cache:" if cached else "llm:") + ans["provider"], why=ans["why"],
                           topic=ans.get("topic", ""), points=ans.get("points") or [])
                try:                              # one diary row per check, asked or answered from the cache (caching.py)
                    Requests(self.home).sent("goal", "cache" if cached else _llm_model(self.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE)),
                                            chars, ms, cached=cached, changed=res["verdict"] != without)
                except Exception:
                    pass
        if record and res.get("verdict") == "off" and not (extra or {}).get("private"):
            # A rival-story page is kept for this goal (hypotheses.py): one
            # story is never enough, because "off-focus" has several live
            # explanations — work under another name, a chosen side-line, a
            # deliberate break, a recommendation chain, an interruption, or
            # Dhriti misreading it. Nothing is acted on here; it only reasons.
            try:
                from .hypotheses import Hypotheses
                Hypotheses(self.home).observe(
                    res.get("closest_goal") or "(no goal)",
                    _hypothesis_text(text, kind, extra),
                    witness=str((extra or {}).get("witness") or "focus judge"),
                    meta=_hypothesis_meta(extra))
            except Exception:
                pass
        return self._out(res, record, extra)

    def _to_send(self, text: str, kind: str) -> str:
        """What may leave this laptop: of a chat the question, and only the names of the answer's topics."""
        from .trail import Trail
        from .trail_links import scrub
        asked, sep, reply = text.partition(" Assistant: ") if kind == "chat" else (text, "", "")
        names = Trail(self.home, self.client).points("\n".join(re.split(r"(?<=[.!?:;])\s+", reply)), "") if reply.strip() else []
        return scrub(asked) + (f" (asked an AI; the answer is about {', '.join(names)})" if names else "")

    def _out(self, res: dict, record: bool, extra: Optional[dict]) -> dict:
        res = {**res, **(extra or {})}
        if record and self.ledger is not None:
            try:
                obs = {k: v for k, v in res.items() if k not in ("closest_goal", "why", "title", "topic", "points")}
                if res.get("kind") == "youtube" and extra and extra.get("title"):
                    obs["title"] = extra["title"][:200]
                self.ledger.record("focus_judgement", source_adapter="extension", observed=obs, action_taken="measured")
            except Exception:
                pass
        return res

    # ------------------------------------------------------------ trackers
    def track(self, surface: str, res: dict, key: str = "", seconds: int = 0) -> dict:
        """Update the per-surface tracker and say what the surface should do."""
        lim = self.store.day()["limits"]
        now = time.time()
        st = _state.setdefault(_today(), {"chat": {}, "search": [], "youtube": {"off_s": 0, "on_s": 0, "unsure_s": 0}})
        grants = [g for g in self.store.day()["grants"] if g["surface"] == surface and now - g["at"] < g["minutes"] * 60]
        granted = bool(grants)
        act, detail = "none", {}
        v = res.get("verdict")
        if surface == "chat":
            th = st["chat"].setdefault(key, {"off_in_a_row": 0, "turns": 0, "off": 0})
            th["turns"] += 1
            if v == "off":
                th["off_in_a_row"] += 1; th["off"] += 1
            else:
                # Only a run of clearly off-focus turns counts as consecutive.
                th["off_in_a_row"] = 0
            detail = dict(th)
            if th["off_in_a_row"] >= lim["chat_in_a_row"] and not granted:
                act = "remind"
        elif surface == "search":
            st["search"] = [x for x in st["search"] if now - x[0] < 1200]
            st["search"].append((now, v))
            recent_off = 0
            for _, vv in reversed(st["search"]):
                if vv == "off":
                    recent_off += 1
                else:
                    break
            detail = {"off_in_a_row": recent_off}
            if recent_off >= lim["search_in_a_row"] and not granted:
                act = "remind"
        elif surface == "youtube":
            yt = st["youtube"]
            bucket = {"off": "off_s", "on": "on_s"}.get(v, "unsure_s")
            yt[bucket] += max(0, min(120, int(seconds)))
            since = yt.setdefault("off_since_grant", 0)
            yt["off_since_grant"] = since + (int(seconds) if v == "off" else 0)
            if granted:
                yt["off_since_grant"] = 0
            detail = {"off_min": round(yt["off_s"] / 60, 1), "on_min": round(yt["on_s"] / 60, 1),
                      "unsure_min": round(yt["unsure_s"] / 60, 1),
                      "off_since_grant_min": round(yt["off_since_grant"] / 60, 1), "limit_min": lim["youtube_minutes"]}
            if yt["off_since_grant"] >= lim["youtube_minutes"] * 60 and not granted:
                act = "remind"
        return {"action": act, "granted": granted, "limits": lim, "tracker": detail}

    def summary(self) -> dict:
        st = _state.get(_today(), {})
        chat = st.get("chat", {})
        return {"youtube": st.get("youtube", {}),
                "chat_threads": len(chat), "chat_off_replies": sum(t["off"] for t in chat.values()),
                "searches_20min": len(st.get("search", []))}
