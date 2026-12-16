"""Day plan changes after the seal (OD-3 ratchet, docs/OPERATOR_OVERHAUL.md).

The sealed contract stays immutable (principle 1). What the operator
does to the plan during the day is a separate, append-only list:

- add:  a new target. A tightening, so it is instant.
- drop: a sealed or added target set aside. A loosening, so it needs a
        typed reason, which the review shows.
- done / undone: the operator marks a target finished, a manual claim
        that is labelled as manual wherever it is shown.

Every change is also put on the ledger (labels and reasons are the
operator's own plan text, not chat content, so D-075 does not apply).
"""
from __future__ import annotations

import json
import uuid
from typing import Optional

from .db import Database
from .errors import DhritiError
from .timeutil import Clock, RealClock

KIND_SUGGESTIONS = ["dsa", "aptitude", "project", "course", "reading", "revision"]


class DayPlanError(DhritiError):
    pass


class DayPlanService:
    def __init__(self, db: Database, clock: Optional[Clock] = None, ledger=None):
        self.db = db
        self.clock = clock or RealClock()
        self.ledger = ledger
        with self.db._lock:
            self.db.conn.execute(
                "CREATE TABLE IF NOT EXISTS day_plan_change ("
                " id TEXT PRIMARY KEY, scope_date TEXT NOT NULL, action TEXT NOT NULL,"
                " target_id TEXT NOT NULL, payload_json TEXT, created_at TEXT NOT NULL)")
            self.db.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_day_plan_change_date ON day_plan_change(scope_date)")
            self.db.conn.commit()

    # ------------------------------------------------------------ write
    def _record(self, date: str, action: str, target_id: str, payload: dict) -> dict:
        row = {"id": str(uuid.uuid4()), "scope_date": date, "action": action,
               "target_id": target_id, "payload_json": json.dumps(payload, ensure_ascii=False),
               "created_at": self.clock.iso()}
        with self.db._lock:
            self.db.conn.execute(
                "INSERT INTO day_plan_change (id, scope_date, action, target_id, payload_json, created_at)"
                " VALUES (:id, :scope_date, :action, :target_id, :payload_json, :created_at)", row)
            self.db.conn.commit()
        if self.ledger is not None:
            try:
                self.ledger.record(f"plan_target_{action}", source_adapter="dashboard",
                                   observed={"date": date, "target_id": target_id, **payload},
                                   action_taken=f"day plan: {action}")
            except Exception:
                pass
        return row

    def add_target(self, date: str, label: str, kind: str = "", url: str = "",
                   minutes: Optional[int] = None, source: str = "") -> dict:
        label = (label or "").strip()
        if not label:
            raise DayPlanError("a target needs a label")
        n = 1 + len([c for c in self.changes(date) if c["action"] == "add"])
        target = {"id": f"a-{n}", "label": label[:300], "kind": (kind or "").strip()[:40],
                  "evidence": {"class": "manual"}, "added_after_seal": True}
        if url:
            target["url"] = url.strip()[:600]
        if minutes:
            target["minutes"] = max(1, min(int(minutes), 24 * 60))
        if source:
            target["source"] = source[:80]
        self._record(date, "add", target["id"], {"target": target})
        return target

    def drop_target(self, date: str, target_id: str, reason: str) -> None:
        reason = (reason or "").strip()
        if len(reason) < 3:
            raise DayPlanError("dropping a target needs a typed reason (it shows in the review)")
        self._record(date, "drop", target_id, {"reason": reason[:500]})

    def set_done(self, date: str, target_id: str, done: bool = True) -> None:
        self._record(date, "done" if done else "undone", target_id, {})

    # ------------------------------------------------------------- read
    def changes(self, date: str) -> list:
        with self.db._lock:
            rows = self.db.conn.execute(
                "SELECT * FROM day_plan_change WHERE scope_date=? ORDER BY created_at, rowid",
                (date,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["payload"] = json.loads(d.pop("payload_json") or "{}")
            out.append(d)
        return out

    def merged_targets(self, date: str, sealed_targets: list) -> list:
        """Sealed targets plus additions, each with status
        open | done | dropped (and the drop reason)."""
        targets = [dict(t) for t in (sealed_targets or [])]
        for i, t in enumerate(targets):
            t.setdefault("id", f"t-{i + 1}")
        by_id = {str(t["id"]): t for t in targets}
        for c in self.changes(date):
            tid = str(c["target_id"])
            if c["action"] == "add":
                t = dict(c["payload"]["target"])
                targets.append(t)
                by_id[tid] = t
            elif tid in by_id:
                t = by_id[tid]
                if c["action"] == "drop":
                    t["status"] = "dropped"
                    t["drop_reason"] = c["payload"].get("reason", "")
                elif c["action"] == "done":
                    t["status"] = "done"
                    t["done_at"] = c["created_at"]
                elif c["action"] == "undone" and t.get("status") == "done":
                    t["status"] = "open"
        for t in targets:
            t.setdefault("status", "open")
        return targets

    def kind_history(self, limit: int = 12) -> list:
        """Target kinds the operator has typed before, most used first.
        Suggestions come only from the operator's own history plus a
        short neutral list (OD-5)."""
        counts: dict = {}
        with self.db._lock:
            sealed_rows = self.db.conn.execute(
                "SELECT payload_json FROM contract WHERE kind='daily' AND state='SEALED'"
                " ORDER BY scope_date DESC LIMIT 60").fetchall()
            added_rows = self.db.conn.execute(
                "SELECT payload_json FROM day_plan_change WHERE action='add'"
                " ORDER BY created_at DESC LIMIT 200").fetchall()
        for r in sealed_rows:
            try:
                for t in json.loads(r["payload_json"]).get("targets", []):
                    k = (t.get("kind") or "").strip().lower() if isinstance(t, dict) else ""
                    if k:
                        counts[k] = counts.get(k, 0) + 1
            except Exception:
                continue
        for r in added_rows:
            try:
                k = (json.loads(r["payload_json"])["target"].get("kind") or "").strip().lower()
                if k:
                    counts[k] = counts.get(k, 0) + 1
            except Exception:
                continue
        mine = sorted(counts, key=lambda k: -counts[k])[:limit]
        return mine + [k for k in KIND_SUGGESTIONS if k not in mine]
