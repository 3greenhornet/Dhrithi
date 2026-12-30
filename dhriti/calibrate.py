"""Sparse threshold calibration (Learn-then-Test + deadband + hysteresis).

NOTE (statistical honesty): the Wilson upper confidence bound is a nominal
binomial approximation when applied to time-decayed or fractional weights.
Always evaluate chosen thresholds on held-out sessions separate from tuning,
and track raw unweighted click counts alongside effective weight.

Designed for Dhriti's knobs (`readings.FIT`, `patterns.SHIFT_PEN`,
`compares` margin): learns safely from 10-20 sparse Right/Wrong clicks
without oscillating on a single misclick. Every grid, cost, and guard is
configurable via `CalibConfig` so nothing is locked into rigid magic numbers.

Pure stdlib, zero LLM calls, deterministic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

FIT_GRID = (0.46, 0.49, 0.52, 0.55, 0.58, 0.61, 0.64, 0.67, 0.70)
SHIFT_PEN_GRID = (0.60, 0.75, 0.90, 1.05, 1.20, 1.35, 1.50, 1.65, 1.80)
MARGIN_GRID = (0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16)

# 90% one-sided normal quantile (z_{0.90}) for Wilson upper confidence bound
Z_90 = 1.2816


@dataclass(frozen=True)
class CalibConfig:
    grid: Tuple[float, ...] = FIT_GRID
    default_value: float = 0.58
    target_fp: float = 0.25          # upper bound on allowed false-alarm rate
    cost_fp: float = 3.0             # false alarms hurt 3x more than quiet misses
    cost_fn: float = 1.0
    min_weight: float = 6.0          # ~6 explicit clicks before moving off default
    half_life_days: float = 60.0     # slow decay on old habits
    deadband_rel: float = 0.10       # winner must beat current by >= 10% lower loss
    tighten_streak: int = 2          # net evaluations needed to raise threshold
    loosen_streak: int = 4           # net evaluations needed to lower threshold
    implicit_miss_weight: float = 0.2


@dataclass(frozen=True)
class FeedbackEvent:
    score: float                     # raw detector score at decision time
    is_right: bool                   # True = Right, False = Wrong
    at_days: float                   # timestamp in days
    weight: float = 1.0              # 1.0 explicit click, 0.2 implicit miss, etc.


@dataclass
class KnobState:
    config: CalibConfig
    current_idx: int = -1
    pending_dir: int = 0             # +1 tighten, -1 loosen, 0 none
    pending_count: int = 0
    events: List[FeedbackEvent] = field(default_factory=list)

    def __post_init__(self):
        if self.current_idx < 0:
            # Anchor at closest grid value to default_value
            self.current_idx = min(
                range(len(self.config.grid)),
                key=lambda i: abs(self.config.grid[i] - self.config.default_value),
            )

    @property
    def value(self) -> float:
        return self.config.grid[self.current_idx]


@dataclass(frozen=True)
class CalibResult:
    value: float
    moved: bool
    direction: int                   # +1 tightened, -1 loosened, 0 held
    effective_weight: float
    certified_idx: Optional[int]
    reason: str


def wilson_upper(k: float, n: float, z: float = Z_90) -> float:
    """One-sided Wilson score upper confidence bound on proportion k / n."""
    if n <= 0:
        return 1.0
    p = max(0.0, min(1.0, k / n))
    z2 = z * z
    denom = 1.0 + z2 / n
    center = p + z2 / (2.0 * n)
    margin = z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return min(1.0, (center + margin) / denom)


def _decay_weight(ev: FeedbackEvent, now_days: float, half_life_days: float) -> float:
    dt = max(0.0, now_days - ev.at_days)
    if half_life_days <= 0:
        return ev.weight
    return ev.weight * math.exp(-(math.log(2.0) / half_life_days) * dt)


def record_feedback(
    state: KnobState,
    score: float,
    is_right: bool,
    at_days: float,
    *,
    explicit: bool = True,
    weight: Optional[float] = None,
) -> None:
    """Append one explicit Right/Wrong click or implicit silent miss."""
    w = weight if weight is not None else (1.0 if explicit else state.config.implicit_miss_weight)
    state.events.append(FeedbackEvent(float(score), bool(is_right), float(at_days), max(0.0, float(w))))


def cross_inhibit(state: KnobState, rival_score: float, at_days: float, *, nudge_weight: float = 0.25) -> None:
    """Small cross-inhibitory nudge when a competing detector was marked Wrong (bee stop signal)."""
    record_feedback(state, rival_score, False, at_days, explicit=False, weight=nudge_weight)


def evaluate_knob(state: KnobState, now_days: float) -> CalibResult:
    """Run Learn-then-Test + deadband + directional hysteresis on the knob's ledger."""
    cfg = state.config
    weighted = [(ev, _decay_weight(ev, now_days, cfg.half_life_days)) for ev in state.events]
    eff_w = sum(w for _, w in weighted)

    if eff_w < cfg.min_weight:
        return CalibResult(
            state.value, False, 0, round(eff_w, 3), None,
            f"holding default {state.value} (effective weight {eff_w:.1f} < {cfg.min_weight:.1f})",
        )

    def _stats(theta: float) -> Tuple[float, float, float, float]:
        surfaced = fp = fn = 0.0
        for ev, w in weighted:
            if ev.score >= theta:
                surfaced += w
                if not ev.is_right:
                    fp += w
            elif ev.is_right:
                fn += w
        loss = cfg.cost_fp * fp + cfg.cost_fn * fn
        return surfaced, fp, fn, loss

    # Learn-then-Test: certify grid points whose Wilson upper FP bound <= target_fp
    certified: List[Tuple[int, float]] = []
    for idx, theta in enumerate(cfg.grid):
        surfaced, fp, _, loss = _stats(theta)
        u = wilson_upper(fp, surfaced) if surfaced > 0 else 0.0
        if u <= cfg.target_fp:
            certified.append((idx, loss))

    cur_loss = _stats(state.value)[3]
    if certified:
        best_idx, best_loss = min(certified, key=lambda x: (x[1], -x[0]))
        cert_idx: Optional[int] = best_idx
        # Deadband: ignore tiny improvements
        if best_idx == state.current_idx or (cur_loss > 0 and (cur_loss - best_loss) / cur_loss < cfg.deadband_rel):
            state.pending_dir = 0
            state.pending_count = 0
            return CalibResult(state.value, False, 0, round(eff_w, 3), cert_idx, "within deadband; held steady")
        direction = 1 if best_idx > state.current_idx else -1
    else:
        # Nothing clears target_fp -> nudge one notch tighter (never jump to ceiling)
        cert_idx = None
        if state.current_idx >= len(cfg.grid) - 1:
            return CalibResult(state.value, False, 0, round(eff_w, 3), None, "already at tightest bound")
        direction = 1

    # Directional hysteresis: harder to loosen than tighten
    if direction == state.pending_dir:
        state.pending_count += 1
    else:
        state.pending_dir = direction
        state.pending_count = 1

    needed = cfg.tighten_streak if direction > 0 else cfg.loosen_streak
    if state.pending_count < needed:
        return CalibResult(
            state.value, False, 0, round(eff_w, 3), cert_idx,
            f"waiting for hysteresis confirmation ({state.pending_count}/{needed})",
        )

    # Move at most 1 grid step per recalibration cycle
    state.current_idx = max(0, min(len(cfg.grid) - 1, state.current_idx + direction))
    state.pending_dir = 0
    state.pending_count = 0
    verb = "tightened" if direction > 0 else "loosened"
    return CalibResult(state.value, True, direction, round(eff_w, 3), cert_idx, f"{verb} 1 grid step to {state.value}")


def split_evaluate(
    events: Sequence[FeedbackEvent],
    cfg: CalibConfig = CalibConfig(),
    *,
    holdout_fraction: float = 0.3,
) -> dict:
    """Honest chronological train/holdout evaluation reporting raw unweighted counts.

    Prevents evaluating a threshold on the same events that selected it:
    selects on the earlier `(1 - holdout_fraction)` observations, then reports
    unweighted false-positive / surfaced counts on the held-out tail.
    """
    ordered = sorted(events, key=lambda e: e.at_days)
    n = len(ordered)
    if n < 4:
        return {"ok": False, "reason": "need at least 4 events for chronological split", "raw_total": n}
    cut = max(2, min(n - 2, int(round(n * (1.0 - holdout_fraction)))))
    train, test = ordered[:cut], ordered[cut:]
    state = KnobState(config=cfg, events=list(train))
    res = evaluate_knob(state, now_days=train[-1].at_days)
    theta = res.value
    surf = sum(1 for e in test if e.score >= theta)
    fp = sum(1 for e in test if e.score >= theta and not e.is_right)
    tp = sum(1 for e in test if e.score >= theta and e.is_right)
    return {
        "ok": True,
        "selected_threshold": theta,
        "train_raw_n": len(train),
        "holdout_raw_n": len(test),
        "holdout_surfaced": surf,
        "holdout_tp": tp,
        "holdout_fp": fp,
        "holdout_fp_rate": round(fp / surf, 3) if surf > 0 else None,
        "holdout_wilson_upper": round(wilson_upper(fp, surf), 3) if surf > 0 else None,
    }
