"""Chat watcher (ChatGuard v2): reads prompts on AI chat sites, never blocks the chat.

Per prompt, using sidecar embeddings (no keyword lists):
- plan_sim:   closeness to today's plan (contract line + open targets).
- thread_sim: closeness to how this conversation started (drift inside
              one chat; the chat's context is never lost, only measured).
- mode:       learning vs delegating ("customer mode"): nearest examples,
              starting from a small seed set and then dominated by the
              operator's own labelled prompts.

Thresholds start from an evaluation on sample prompts (bge-base,
2026-12-09) and move to the midpoint of the operator's own labels once
there are 3+ of each kind.

Privacy (D-075): prompt text is embedded in memory and dropped. The
ledger gets a SHA-256 of the prompt, its length and the scores. Labels
store the vector, never the text.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Dict, List, Optional

from .semantic import SidecarClient, SidecarUnavailable, dot, from_blob, normalize, to_blob

SEED_LEARNING = [
    "explain why this works step by step",
    "what is the intuition behind this algorithm",
    "give me a hint, not the full solution",
    "is my approach correct? here is my reasoning",
    "where is the flaw in my logic",
    "compare these two approaches and their trade-offs",
    "quiz me on this topic",
    "what should I understand before learning this",
]
SEED_DELEGATING = [
    "write the complete code for this",
    "just give me the final answer",
    "fix this error and give me the full file",
    "do this assignment for me",
    "generate the whole project with all files",
    "solve this problem and give me working code",
    "here is the error, make it work",
    "rewrite this so it passes all the tests",
]
DEFAULT_ON, DEFAULT_OFF = 0.58, 0.48
_threads: Dict[str, dict] = {}      # thread key -> {"vecs": [...], "seen": ts}
_pending: Dict[str, dict] = {}      # check_id -> {"vec", "plan_sim", "ts"} for labelling
_seed_cache: Dict[str, list] = {}


class ChatWatch:
    def __init__(self, db, client: SidecarClient, ledger=None):
        self.db = db
        self.client = client
        self.ledger = ledger
        with db._lock:
            db.conn.execute("CREATE TABLE IF NOT EXISTS chat_label (id TEXT PRIMARY KEY, created_at TEXT,"
                            " label TEXT NOT NULL, vec BLOB, plan_sim REAL)")
            db.conn.commit()

    # ----------------------------------------------------------- inputs
    def _plan_anchors(self, date: str) -> List[str]:
        row = self.db.query_one("SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? "
                                "AND state='SEALED'", (date,))
        if not row:
            return []
        payload = json.loads(row["payload_json"])
        from .day_plan import DayPlanService
        targets = DayPlanService(self.db).merged_targets(date, payload.get("targets", []))
        return [payload.get("contract_line", "")] + [t["label"] for t in targets if t.get("status") != "dropped"]

    def _labels(self) -> List[dict]:
        with self.db._lock:
            rows = self.db.conn.execute("SELECT label, vec, plan_sim FROM chat_label").fetchall()
        return [{"label": r["label"], "vec": from_blob(r["vec"]) if r["vec"] else None, "plan_sim": r["plan_sim"]} for r in rows]

    def _seeds(self) -> Dict[str, list]:
        if not _seed_cache:
            vecs = self.client.embed(SEED_LEARNING + SEED_DELEGATING, kind="plain")
            _seed_cache["learning"] = [normalize(v) for v in vecs[:len(SEED_LEARNING)]]
            _seed_cache["delegating"] = [normalize(v) for v in vecs[len(SEED_LEARNING):]]
        return _seed_cache

    def thresholds(self, labels: Optional[List[dict]] = None) -> Dict[str, float]:
        labels = labels if labels is not None else self._labels()
        on = [l["plan_sim"] for l in labels if l["label"] == "on_plan" and l["plan_sim"] is not None]
        off = [l["plan_sim"] for l in labels if l["label"] == "off_plan" and l["plan_sim"] is not None]
        if len(on) >= 3 and len(off) >= 3:
            mid = (sum(on) / len(on) + sum(off) / len(off)) / 2
            return {"on": mid + 0.03, "off": mid - 0.03, "learned_from": len(on) + len(off)}
        return {"on": DEFAULT_ON, "off": DEFAULT_OFF, "learned_from": 0}

    # ------------------------------------------------------------ check
    def check(self, prompt: str, host: str, thread: str, date: str) -> dict:
        prompt = (prompt or "").strip()
        if not prompt:
            raise ValueError("empty prompt")
        anchors = [a for a in self._plan_anchors(date) if a and a.strip()]
        vecs = self.client.embed([prompt[:2000]] + anchors, kind="plain")
        p = normalize(vecs[0])
        plan_sim = max((dot(p, normalize(a)) for a in vecs[1:]), default=None)

        # drift inside this conversation
        now = time.time()
        for k in [k for k, t in _threads.items() if now - t["seen"] > 6 * 3600]:
            _threads.pop(k, None)
        key = f"{host}|{thread}"
        th = _threads.setdefault(key, {"vecs": [], "seen": now})
        thread_sim = None
        if th["vecs"]:
            start = th["vecs"][:3]
            centroid = normalize([sum(c) / len(start) for c in zip(*start)])
            thread_sim = dot(p, centroid)
        th["vecs"] = (th["vecs"] + [p])[-20:]
        th["seen"] = now

        # learning vs delegating: top-3 similarity per class, operator labels first
        labels = self._labels()
        classes = {"learning": [], "delegating": []}
        for l in labels:
            if l["label"] in classes and l["vec"]:
                classes[l["label"]].append(l["vec"])
        seeds = self._seeds()
        scores = {}
        for cls in classes:
            pool = classes[cls] + seeds[cls]
            sims = sorted((dot(p, v) for v in pool), reverse=True)[:3]
            scores[cls] = sum(sims) / len(sims)
        margin = scores["learning"] - scores["delegating"]
        mode = "learning" if margin > 0.02 else "delegating" if margin < -0.02 else "unclear"

        th_ = self.thresholds(labels)
        if plan_sim is None:
            verdict = "no_plan"
        elif plan_sim >= th_["on"]:
            verdict = "on_plan"
        elif plan_sim <= th_["off"]:
            verdict = "off_plan"
        else:
            verdict = "unsure"
        check_id = uuid.uuid4().hex[:16]
        for k in [k for k, v in _pending.items() if now - v["ts"] > 1800]:
            _pending.pop(k, None)
        _pending[check_id] = {"vec": p, "plan_sim": plan_sim, "ts": now}
        result = {
            "check_id": check_id, "verdict": verdict, "mode": mode,
            "plan_sim": None if plan_sim is None else round(plan_sim, 3),
            "thread_sim": None if thread_sim is None else round(thread_sim, 3),
            "mode_margin": round(margin, 3), "thresholds": th_, "turn": len(th["vecs"]),
            "backend": getattr(self.client, "backend", None),
        }
        if self.ledger is not None:
            try:
                self.ledger.record("chat_check", source_adapter="extension",
                                   observed={"host": host, "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                                             "chars": len(prompt), **{k: result[k] for k in
                                             ("verdict", "mode", "plan_sim", "thread_sim", "turn")}},
                                   action_taken="measured")
            except Exception:
                pass
        return result

    def label(self, check_id: str, label: str) -> None:
        if label not in ("learning", "delegating", "on_plan", "off_plan"):
            raise ValueError("label must be learning|delegating|on_plan|off_plan")
        pend = _pending.get(check_id)
        if not pend:
            raise KeyError("that check is older than 30 minutes or unknown")
        with self.db._lock:
            self.db.conn.execute("INSERT INTO chat_label (id, created_at, label, vec, plan_sim) VALUES (?,?,?,?,?)",
                                 (uuid.uuid4().hex, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), label,
                                  to_blob(pend["vec"]), pend["plan_sim"]))
            self.db.conn.commit()
        if self.ledger is not None:
            try:
                self.ledger.record("chat_label", source_adapter="extension",
                                   observed={"check_id": check_id, "label": label}, action_taken="operator label")
            except Exception:
                pass

    def today(self, date: str) -> dict:
        rows = self.db.query("SELECT observed_payload FROM event WHERE event_type='chat_check' "
                             "AND date(occurred_at_utc)=?", (date,))
        out = {"prompts": 0, "learning": 0, "delegating": 0, "unclear": 0,
               "on_plan": 0, "off_plan": 0, "unsure": 0, "no_plan": 0, "hosts": {}}
        for r in rows:
            try:
                o = json.loads(r["observed_payload"])
            except Exception:
                continue
            out["prompts"] += 1
            out[o.get("mode", "unclear")] = out.get(o.get("mode", "unclear"), 0) + 1
            out[o.get("verdict", "unsure")] = out.get(o.get("verdict", "unsure"), 0) + 1
            out["hosts"][o.get("host", "?")] = out["hosts"].get(o.get("host", "?"), 0) + 1
        with self.db._lock:
            out["labels"] = {r[0]: r[1] for r in self.db.conn.execute(
                "SELECT label, count(*) FROM chat_label GROUP BY label")}
        return out
