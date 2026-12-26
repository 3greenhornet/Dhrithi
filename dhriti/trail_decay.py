"""Temporal decay & session-boundary scoring for trail links.

Synthesizes four ideas directly into Dhriti's existing trail vocabulary
(`parent`, `also`, `sure`, `GAP`, `REACH` in dhriti/trail.py):

  1. Hawkes immigration-birth branching (seismology / finance):
     Outside-cause rate mu(dt) competes against decaying self-excitation
     phi(dt) = w_sem * sim * exp(-lambda * dt), yielding P(new_root).
  2. Time-dependent background rate:
     mu grows after idle gaps or explicit context shifts (wake, new window).
  3. BCPA persistence timescale (wildlife ecology):
     A 20-second typo/mix-up (e.g., butler -> cobbler) decays quickly;
     a 25-minute deep research thread keeps a longer echo tail.
  4. TransPhylo "unobserved bridge" (genomic epidemiology):
     High similarity after a long gap starts a NEW root tree (never merging
     two sittings), with an optional faint cross-tree `echo` link (`also`).

Pure stdlib, zero LLM calls, deterministic and fully unit-testable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

# Weights & thresholds
W_PROV = 0.65          # explicit click/resume overrides long gaps (>= ATTACH_MIN)
W_SEM = 0.70           # semantic pull when freshly typed (P = 0)
ATTACH_MIN = 0.60      # solid child node in the current tree
TENTATIVE_MIN = 0.25   # dashed tentative child node ("possible_association")
ECHO_SIM_MIN = 0.60    # faint cross-tree ghost link after a long gap
ECHO_GAP_MIN = 60.0    # minutes before a strong similarity becomes an echo, not a child

# Base half-life ~30 min (matches trail.GAP = 30 * 60): ln(2) / 30 ~= 0.0231 / min
BASE_HALF_LIFE_MIN = 30.0
BASE_LAMBDA = math.log(2.0) / BASE_HALF_LIFE_MIN

# Hawkes background immigration rate mu(dt)
MU_BASE = 0.20         # baseline chance a fresh search is an outside event
MU_GAP_BOOST = 0.35    # extra outside-event prior after a long gap
MU_SHIFT_BOOST = 0.25  # extra outside-event prior on new window / wake-from-sleep


@dataclass(frozen=True)
class LinkDecision:
    action: str               # "attach" | "tentative" | "new_root"
    sure: str                 # "fact" | "clear" | "maybe" | ""
    score: float              # combined attachment score S in [0, 1+]
    decay: float              # exp(-lambda * dt_min) in (0, 1]
    half_life_min: float      # effective half-life scaled by prior persistence
    p_new_root: float         # Hawkes immigration probability mu / (mu + phi)
    echo_parent: bool         # True => attach faint cross-tree `also` ghost link
    reason: str               # plain-English explanation for the UI / logs


def effective_half_life(prior_secs: float = 0.0, prior_depth: int = 1) -> float:
    """Scale persistence timescale from prior engagement (BCPA intuition).

    - Brief 20 s mix-up (depth 1): ~18 min half-life (decays fast).
    - Ordinary single step (default): ~30 min half-life (matches trail.GAP).
    - Deep 25 min / multi-step thread: up to ~60 min half-life (longer echo tail).
    """
    secs = max(0.0, float(prior_secs or 0.0))
    depth = max(1, int(prior_depth or 1))
    # Smoothly scale from ~0.6x (brief glance) up to ~2.0x (deep research)
    time_factor = 0.6 + 0.9 * (1.0 - math.exp(-secs / 600.0))
    depth_factor = min(0.5, 0.1 * (depth - 1))
    return round(BASE_HALF_LIFE_MIN * min(2.0, time_factor + depth_factor), 2)


def score_link(
    dt_seconds: float,
    similarity: float,
    provenance: bool = False,
    *,
    prior_secs: float = 120.0,
    prior_depth: int = 1,
    context_shift: bool = False,
) -> LinkDecision:
    """Decide how to attach event B relative to candidate parent A.

    Args:
        dt_seconds: elapsed seconds between A and B (clamped >= 0).
        similarity: semantic cosine similarity sim(A, B), clamped to [0, 1].
        provenance: True if B came directly from A's tab/page (click/resumed tab).
        prior_secs: seconds spent on A's session/branch before the gap.
        prior_depth: number of consecutive steps in A's branch.
        context_shift: True on wake-from-sleep, new browser window, or idle return.
    """
    dt_min = max(0.0, float(dt_seconds or 0.0)) / 60.0
    sim = max(0.0, min(1.0, float(similarity or 0.0)))
    hl = effective_half_life(prior_secs=prior_secs, prior_depth=prior_depth)
    lam = math.log(2.0) / max(1.0, hl)
    decay = math.exp(-lam * dt_min)

    phi = W_SEM * sim * decay
    prov_term = W_PROV if provenance else 0.0
    score = round(prov_term + phi, 4)

    # Time-dependent Hawkes immigration rate mu(dt)
    mu = MU_BASE + MU_GAP_BOOST * (1.0 - math.exp(-dt_min / 60.0)) + (MU_SHIFT_BOOST if context_shift else 0.0)
    total = mu + phi + prov_term
    p_new_root = round(mu / total if total > 0 else 1.0, 4)

    # 1. Explicit provenance overrides long gaps (resumed tab / direct click)
    if provenance:
        reason = (
            f"resumed/clicked directly from earlier tab after {dt_min:.0f} min"
            if dt_min >= ECHO_GAP_MIN
            else "clicked directly from the previous page"
        )
        return LinkDecision(
            action="attach",
            sure="fact",
            score=score,
            decay=round(decay, 4),
            half_life_min=hl,
            p_new_root=p_new_root,
            echo_parent=False,
            reason=reason,
        )

    # 2. Solid vs. tentative attachment in the current sitting
    if score >= ATTACH_MIN:
        return LinkDecision(
            action="attach",
            sure="clear",
            score=score,
            decay=round(decay, 4),
            half_life_min=hl,
            p_new_root=p_new_root,
            echo_parent=False,
            reason=f"strong semantic continuity ({sim:.2f}) within active window ({dt_min:.0f} min)",
        )
    if score >= TENTATIVE_MIN:
        return LinkDecision(
            action="tentative",
            sure="maybe",
            score=score,
            decay=round(decay, 4),
            half_life_min=hl,
            p_new_root=p_new_root,
            echo_parent=False,
            reason=f"possible association ({sim:.2f}) after {dt_min:.0f} min; treat as tentative",
        )

    # 3. New root tree — with optional TransPhylo "unobserved bridge" echo link
    echo = (sim >= ECHO_SIM_MIN and dt_min >= ECHO_GAP_MIN)
    if echo:
        reason = f"new sitting after {dt_min:.0f} min; possible echo from earlier (unobserved gap)"
    else:
        reason = f"new sitting after {dt_min:.0f} min (outside-cause probability {p_new_root:.0%})"
    return LinkDecision(
        action="new_root",
        sure="",
        score=score,
        decay=round(decay, 4),
        half_life_min=hl,
        p_new_root=p_new_root,
        echo_parent=echo,
        reason=reason,
    )
