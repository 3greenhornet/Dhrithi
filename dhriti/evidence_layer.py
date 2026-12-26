"""Common evidence layer for Dhriti: strict Observation != Interpretation contract.

Lives alongside `dhriti/evidence.py` (`EvidenceService` = proof-of-work artifacts).
Every attention/reasoning subsystem (focus judge, hypotheses, shadow pipeline,
commitments, continuity tracker, and Vidura) can emit or consume the same
`EvidenceRecord` without inventing competing stories about the same event.

    observation      What actually happened (immutable fact)
    provenance       Where the observation came from (browser, vidura, search, swipe_feed, ...)
    timestamp        When it happened (epoch seconds)
    context          Relevant goal, lane, surface, or commitment
    obs_confidence   Reliability of the observation itself (0..1)
    interpretation   Possible explanations (hypotheses, stance, drift) — NEVER mixed into observation
    intervention     Graduated policy stage: abstain | observe | capture | remind | question | warn | hold | block
    user_correction  Optional operator confirmation or correction
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

INTERVENTION_LADDER = (
    "abstain",
    "observe",
    "capture",
    "remind",
    "question",
    "warn",
    "hold",
    "block",
)

TRUST_EVENTS = (
    "useful_reminder",
    "correct_abstention",
    "wrong_interpretation",
    "unwanted_interruption",
)


SENSOR_QUALITIES = ("captured", "partial", "inferred", "missed", "excluded", "unknown")
ATTENTION_LEVELS = ("available", "visible", "engaged", "understood")


@dataclass(frozen=True)
class EvidenceRecord:
    record_id: str
    observation: str
    provenance: str
    timestamp: float
    context: Dict[str, Any] = field(default_factory=dict)
    obs_confidence: float = 1.0
    sensor_quality: str = "captured"
    attention_level: str = "visible"
    interpretation: Dict[str, Any] = field(default_factory=dict)
    intervention: str = "observe"
    user_correction: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def graduated_policy(
    *,
    drift_state: str,
    provenance: str,
    obs_confidence: float,
    stance: str = "neutral_lookup",
    swipe_feed: bool = False,
    typing_active: bool = False,
    focus_timer_steady: bool = False,
    mark_only: bool = True,
    has_active_promise: bool = False,
    meta_streak: bool = False,
) -> str:
    """Choose the lightest defensible intervention stage (or explicitly abstain).

    Ladder: abstain -> observe -> capture -> remind -> question -> warn -> hold -> block.
    """
    if typing_active or focus_timer_steady:
        return "abstain"
    if obs_confidence < 0.35:
        return "abstain"
    if swipe_feed or provenance == "swipe_feed":
        return "capture"
    if stance in ("participant_study", "building_concrete"):
        return "observe"
    if drift_state == "settled_rest" and provenance in ("vidura", "saved", "direct"):
        return "abstain"
    if has_active_promise and provenance in ("autoplay", "offered") and drift_state == "spiral":
        return "hold" if mark_only else "block"
    if meta_streak:
        return "question"
    if drift_state == "spiral":
        if provenance in ("autoplay", "offered"):
            return "warn" if not mark_only else "question"
        return "remind"
    if drift_state == "unclear":
        return "observe"
    return "observe"


class TrustLedger:
    """Measurable user-trust record persisted at `<home>/trust.json`."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self.file = self.home / "trust.json"
        self._lock = threading.Lock()

    def _load_unlocked(self) -> Dict[str, Any]:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("counts"), dict):
                return d
        except (OSError, ValueError):
            pass
        return {"counts": {k: 0 for k in TRUST_EVENTS}, "recent": []}

    def _save_unlocked(self, d: Dict[str, Any]) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    def record(self, kind: str, *, record_id: str = "", note: str = "") -> Dict[str, Any]:
        if kind not in TRUST_EVENTS:
            raise ValueError(f"unknown trust event: {kind}")
        with self._lock:
            d = self._load_unlocked()
            d["counts"][kind] = int(d["counts"].get(kind, 0)) + 1
            d["recent"].append({
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "kind": kind,
                "record_id": str(record_id or "")[:60],
                "note": str(note or "")[:200],
            })
            if len(d["recent"]) > 100:
                d["recent"] = d["recent"][-100:]
            self._save_unlocked(d)
            return self._summary_unlocked(d)

    @staticmethod
    def _summary_unlocked(d: Dict[str, Any]) -> Dict[str, Any]:
        c = {k: int(d["counts"].get(k, 0)) for k in TRUST_EVENTS}
        good = c["useful_reminder"] + c["correct_abstention"]
        bad = c["wrong_interpretation"] + c["unwanted_interruption"]
        total = good + bad
        return {
            "counts": c,
            "total": total,
            "precision": round(good / total, 3) if total else None,
            "recent": list(reversed(d.get("recent", [])[-15:])),
        }

    def summary(self) -> Dict[str, Any]:
        with self._lock:
            return self._summary_unlocked(self._load_unlocked())
