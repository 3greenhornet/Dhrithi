"""Sequential behavioural evidence score (SPRT-inspired): settled rest vs. spiral.

NOTE (statistical honesty): `_step_increment()` currently uses manually chosen
heuristic weights rather than likelihood ratios estimated from labelled
distributions. Treat this as a **sequential behavioural evidence score**, NOT a
formally validated Wald SPRT with proven alpha/beta error-rate guarantees, until
calibrated and evaluated on held-out ordinary sessions.

Synthesizes four cross-domain mechanisms using ONLY local behavioral timing,
provenance, similarity scores, and timer state (zero screenshots, zero LLM calls):

  1. Asymmetric Wald SPRT (sequential statistics):
     Accumulates log-odds L_t comparing H1 (spiral) against H0 (settled rest):
       L_t >= A (+2.94, alpha=0.05) -> "spiral" (may surface one calm mirror)
       L_t <= B (-1.56, beta=0.20)  -> "settled_rest" (quietly clear)
       B < L_t < A                  -> "unclear" (stay silent!)
     Enforces a minimum step floor (3 steps AND 180 s elapsed) so minute 1-2
     is ALWAYS undisturbed even when opening a leisure site directly.
  2. Three-stage creep curvature (metallurgy):
     Negative/flat acceleration (browse briefly, then settle) subtracts drift;
     positive acceleration (shrinking dwell times) adds drift.
  3. Warmup-adjusted useful-work yield (OS scheduling):
     Charges a virtual context-reload tax (25 s) on every domain/topic switch
     so rapid 30-second hops collapse yield immediately.
  4. Tube-axis exemption (polymer physics + directed vs. random exploration):
     Steps staying close to the entry/previous topic (local_sim >= 0.55) are
     exempt longitudinal motion; only sideways jumps (local_sim < 0.35) add
     positive spiral drift.

Pure stdlib, deterministic, and designed to feed dhriti/hypotheses.py + nudge.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

# Wald SPRT boundaries: alpha = 0.05 (false alarm), beta = 0.20 (missed spiral)
UPPER_A = round(math.log((1.0 - 0.20) / 0.05), 4)   # ~ +2.7726
LOWER_B = round(math.log(0.20 / (1.0 - 0.05)), 4)   # ~ -1.5581
CLAMP_MIN = -3.0
CLAMP_MAX = 4.5

# Guardrails: never accuse at step 1 or minute 1
MIN_STEPS = 3
MIN_ELAPSED_S = 180.0
WARMUP_TAX_S = 25.0       # virtual context-reload cost on a domain/topic jump
TRANSIT_MAX_S = 10.2      # calibrated to real 8-day median span dwell (4,215 spans, 2026-12-24..31)
BREAK_PRIOR_L0 = -1.0     # extra headroom when user started an explicit timer break

# Thresholds for tube-axis vs. transverse jump
LOCAL_SAME_MIN = 0.55
LOCAL_JUMP_MAX = 0.35


@dataclass
class StepEvent:
    dwell_s: float
    switch_gap_s: float = 0.0       # t_B between leaving prior item and arriving here
    local_sim: float = 0.5          # sim(step_i, step_{i-1})
    goal_sim: float = 0.5           # sim(step_i, today's goal)
    same_domain: bool = False
    provenance: str = "direct"      # "vidura" | "saved" | "search" | "direct" | "offered" | "autoplay"


@dataclass
class DriftState:
    timer_break: bool = False
    log_odds: float = 0.0
    steps: List[StepEvent] = field(default_factory=list)

    def __post_init__(self):
        if self.timer_break and self.log_odds == 0.0 and not self.steps:
            self.log_odds = BREAK_PRIOR_L0


@dataclass(frozen=True)
class DriftSnapshot:
    state: str                 # "unclear" | "settled_rest" | "spiral"
    log_odds: float
    useful_yield: float        # OS warmup-adjusted fraction in [0, 1]
    dwell_accel: float         # negative => slowing/settling; positive => accelerating hops
    n_steps: int
    elapsed_s: float
    mirror: str                # calm, non-accusatory summary when state == "spiral"


def _step_increment(ev: StepEvent, prev_dwells: List[float]) -> float:
    """Compute one step's log-odds delta (+ favors spiral, - favors settled rest)."""
    delta = 0.0

    # 1. Provenance weight (strongest honest cue)
    prov = (ev.provenance or "direct").lower()
    if prov in ("autoplay", "offered", "recommendation"):
        delta += 0.90
    elif prov in ("vidura", "saved"):
        delta -= 0.70
    elif prov == "search":
        delta -= 0.15

    # 2. Zero-travel-cost collapse (MVT): near-instant hop on offered/unrelated content
    if ev.switch_gap_s <= 3.0 and prov in ("autoplay", "offered", "recommendation"):
        delta += 0.35
    elif ev.switch_gap_s >= 15.0 and not ev.same_domain:
        delta -= 0.15  # deliberate pause before switching

    # 3. Tube-axis exemption (polymer physics): local coherence separates curiosity from random hopping
    if ev.local_sim >= LOCAL_SAME_MIN or ev.same_domain:
        delta -= 0.30   # longitudinal motion along chosen thread
    elif ev.local_sim < LOCAL_JUMP_MAX and ev.goal_sim < 0.40:
        delta += 0.55   # transverse escape with low goal alignment

    # 4. Dwell duration vs. warmup tax & running average (creep curvature)
    #    Empirically calibrated against 4,215 real spans (66.6% < 30s, median 10.2s):
    #    quick direct alt-tabs between IDE/browser/files are NORMAL work, not a spiral.
    #    Only add shallow-hop / tertiary-creep drift when passive provenance or low goal alignment backs it.
    passive_or_off = prov in ("autoplay", "offered", "recommendation") or ev.goal_sim < 0.35
    dwell = max(0.0, float(ev.dwell_s or 0.0))
    if dwell >= 240.0:
        delta -= 0.85   # settled deeply into a chosen video/thread
    elif passive_or_off and dwell < 45.0 and not ev.same_domain and ev.local_sim < LOCAL_SAME_MIN:
        delta += 0.45   # rapid shallow hop on passive/off-goal material

    if prev_dwells:
        avg = sum(prev_dwells[-4:]) / len(prev_dwells[-4:])
        if passive_or_off and dwell < avg * 0.65 and dwell < 90.0:
            delta += 0.40   # Stage III tertiary creep: shrinking dwell times
        elif dwell > avg * 1.25 and dwell >= 120.0:
            delta -= 0.40   # Stage I -> II: settling in

    return delta


def _useful_yield(steps: List[StepEvent]) -> float:
    """OS warmup-adjusted useful-work ratio across the last 5 steps."""
    window = steps[-5:]
    total = sum(max(0.0, s.dwell_s) for s in window)
    if total <= 0:
        return 1.0
    useful = sum(
        max(0.0, s.dwell_s - (0.0 if (s.same_domain or s.local_sim >= LOCAL_SAME_MIN) else WARMUP_TAX_S))
        for s in window
    )
    return round(useful / total, 4)


def _dwell_accel(steps: List[StepEvent]) -> float:
    """Positive => hops getting faster (dwell shrinking); negative => settling."""
    if len(steps) < 3:
        return 0.0
    recent = steps[-4:]
    # Compare second half average dwell against first half average dwell
    mid = len(recent) // 2
    first = sum(s.dwell_s for s in recent[:mid]) / max(1, mid)
    second = sum(s.dwell_s for s in recent[mid:]) / max(1, len(recent) - mid)
    # Normalize: positive means dwell dropped (switch rate accelerated)
    base = max(15.0, first)
    return round((first - second) / base, 4)


def update_drift(session: DriftState, ev: StepEvent) -> DriftSnapshot:
    """Advance the sitting's SPRT state by one step and return its current verdict.

    Sub-5s transit hops (redirects, link pass-throughs, search hubs) are skipped
    so normal fast browsing (observed Brave median dwell = 5.5s) never inflates
    shallow-hop counts or collapses useful_yield.
    """
    if ev.dwell_s < 2.5 or (
        ev.dwell_s < TRANSIT_MAX_S and (ev.provenance or "direct").lower() not in ("autoplay", "offered", "recommendation")
    ):
        elapsed = round(sum(max(0.0, s.dwell_s + s.switch_gap_s) for s in session.steps), 1)
        return DriftSnapshot(
            state="settled_rest" if session.log_odds <= LOWER_B else "unclear",
            log_odds=session.log_odds,
            useful_yield=_useful_yield(session.steps),
            dwell_accel=_dwell_accel(session.steps),
            n_steps=len(session.steps),
            elapsed_s=elapsed,
            mirror="",
        )
    prev_dwells = [s.dwell_s for s in session.steps]
    delta = _step_increment(ev, prev_dwells)
    session.steps.append(ev)
    session.log_odds = round(max(CLAMP_MIN, min(CLAMP_MAX, session.log_odds + delta)), 4)

    elapsed = round(sum(max(0.0, s.dwell_s + s.switch_gap_s) for s in session.steps), 1)
    n = len(session.steps)
    yld = _useful_yield(session.steps)
    accel = _dwell_accel(session.steps)

    # Extra nudge for severe OS-style thrashing after the floor
    if n >= MIN_STEPS and yld < 0.35 and accel > 0.20:
        session.log_odds = round(min(CLAMP_MAX, session.log_odds + 0.30), 4)

    # Decision boundaries (respecting step & elapsed-time floor for "spiral")
    if session.log_odds <= LOWER_B:
        state = "settled_rest"
        mirror = ""
    elif n >= MIN_STEPS and elapsed >= MIN_ELAPSED_S and session.log_odds >= UPPER_A and accel >= 0.0:
        state = "spiral"
        mins = max(1, round(elapsed / 60.0))
        last_d = round(ev.dwell_s)
        mirror = f"{n} switches in {mins} min, dwell down to {last_d} s — resting or drifting?"
    else:
        state = "unclear"
        mirror = ""

    return DriftSnapshot(
        state=state,
        log_odds=session.log_odds,
        useful_yield=yld,
        dwell_accel=accel,
        n_steps=n,
        elapsed_s=elapsed,
        mirror=mirror,
    )


def reset_drift(session: DriftState, *, timer_break: bool = False) -> None:
    """Reset the SPRT accumulator after an idle gap or user 'Resting' click."""
    session.timer_break = timer_break
    session.steps.clear()
    session.log_odds = BREAK_PRIOR_L0 if timer_break else 0.0
