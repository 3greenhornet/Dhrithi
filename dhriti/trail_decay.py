"""Temporal decay & session-boundary scoring for trail links.

Synthesizes four mechanisms directly into Dhriti's existing trail vocabulary
(`parent`, `also`, `sure`, `GAP`, `REACH` in dhriti/trail.py):

  1. Hawkes immigration-birth branching (seismology / finance):
     Competes a time-dependent outside-cause rate mu(dt) against the SUM
     of decaying self-excitations phi_i across ALL open candidates inside
     the 3-hour REACH window (not just pairwise!).
  2. BCPA persistence timescale (wildlife ecology):
     A 20-second typo/mix-up (butler -> cobbler) decays fast; a 25-minute
     deep thread keeps a longer echo tail; user-pinned trails (`sure="you"`)
     hold their half-life near the ceiling.
  3. Split provenance tiers:
     - "click": in-page link / referrer chain -> always `sure="fact"`.
     - "tab_reuse": typing a fresh query inside an idle tab past 30 min ->
       downgraded to `clear` (or `maybe` with low similarity + context shift).
  4. TransPhylo "unobserved bridge" (`echo_parent`) with hub & tie guards:
     Starts a NEW root tree after a long gap instead of merging sittings,
     and attaches at most ONE faint cross-tree `also` echo badge only when
     the older node is specific (not a broad hub) and clearly beats ties.

Pure stdlib, zero LLM calls, deterministic and fully unit-testable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Optional, Set, Tuple

# Weights & thresholds
W_PROV = 0.65            # explicit click/resume overrides long gaps (>= ATTACH_MIN)
W_TAB_REUSE = 0.45       # weaker than direct click when reusing an idle tab
W_SEM = 0.70             # semantic pull when freshly typed (P = 0)
ATTACH_MIN = 0.60        # solid child node in the current tree
TENTATIVE_MIN = 0.25     # dashed tentative child node ("possible_association")
ECHO_SIM_MIN = 0.60      # faint cross-tree ghost link after a long gap
ECHO_GAP_MIN = 60.0      # minutes before a strong similarity becomes an echo, not a child
ECHO_TIE_MARGIN = 0.05   # abstain from echo if runner-up similarity is within this margin
IDLE_REUSE_MIN = 30.0    # minutes before address-bar re-entry is treated as tab reuse

# Base half-life ~30 min (matches trail.GAP = 30 * 60): ln(2) / 30 ~= 0.0231 / min
BASE_HALF_LIFE_MIN = 30.0
MAX_HALF_LIFE_MIN = 60.0

# Hawkes background immigration rate mu(dt)
MU_BASE = 0.20           # baseline chance a fresh search is an outside event
MU_GAP_BOOST = 0.35      # extra outside-event prior after a long gap
MU_SHIFT_BOOST = 0.25    # extra outside-event prior on new window / wake-from-sleep
MU_REJECT_BOOST = 0.08   # per rejected candidate in this sitting (feedback from `no` table)


@dataclass(frozen=True)
class LinkDecision:
    action: str               # "attach" | "tentative" | "new_root"
    sure: str                 # "fact" | "clear" | "maybe" | ""
    score: float              # combined attachment score S
    decay: float              # exp(-lambda * dt_min) in (0, 1]
    half_life_min: float      # effective half-life scaled by prior persistence
    p_new_root: float         # Hawkes immigration probability mu / (mu + sum(phi))
    echo_parent: bool         # True => attach faint cross-tree `also` ghost link
    reason: str               # plain-English explanation for the UI / logs


@dataclass(frozen=True)
class CandidateNode:
    """One candidate parent inside the REACH window for multi-parent competition."""
    node_id: str
    dt_seconds: float
    similarity: float
    provenance_kind: str = "none"   # "none" | "click" | "tab_reuse"
    prior_secs: float = 120.0
    prior_depth: int = 1
    user_pinned: bool = False       # True if previously linked by hand (sure="you")
    echo_count: int = 0             # how many `also` echo links this node already spawned


@dataclass(frozen=True)
class RankedDecision:
    action: str                     # "attach" | "tentative" | "new_root"
    parent_id: Optional[str]        # winning parent (None when action == "new_root")
    also_id: Optional[str]          # secondary runner-up or single echo_parent bridge
    is_echo: bool                   # True when also_id is a TransPhylo unobserved bridge
    sure: str                       # "fact" | "clear" | "maybe" | ""
    score: float                    # winning score
    p_new_root: float               # normalized mu / (mu + sum(phi_i)) across ALL candidates
    ranked: Tuple[Tuple[str, float], ...]  # (node_id, normalized_share) sorted desc
    reason: str


def effective_half_life(
    prior_secs: float = 0.0,
    prior_depth: int = 1,
    *,
    user_pinned: bool = False,
) -> float:
    """Scale persistence timescale from prior engagement (BCPA intuition).

    - Brief 20 s mix-up (depth 1): ~18 min half-life (decays fast).
    - Ordinary single step (default): ~30 min half-life (matches trail.GAP).
    - Deep 25 min / multi-step thread: up to ~60 min half-life.
    - User-pinned trail (`sure="you"`): held near the ceiling (60 min).
    """
    if user_pinned:
        return MAX_HALF_LIFE_MIN
    secs = max(0.0, float(prior_secs or 0.0))
    depth = max(1, int(prior_depth or 1))
    time_factor = 0.6 + 0.9 * (1.0 - math.exp(-secs / 600.0))
    depth_factor = min(0.5, 0.1 * (depth - 1))
    return round(min(MAX_HALF_LIFE_MIN, BASE_HALF_LIFE_MIN * (time_factor + depth_factor)), 2)


def _prov_weight(provenance_kind: str, dt_min: float) -> Tuple[float, str]:
    """Return (weight, tier) separating direct clicks from idle tab reuse."""
    pk = (provenance_kind or "none").lower()
    if pk == "click":
        return W_PROV, "click"
    if pk == "tab_reuse":
        return (W_PROV, "click") if dt_min < IDLE_REUSE_MIN else (W_TAB_REUSE, "tab_reuse")
    return 0.0, "none"


def score_link(
    dt_seconds: float,
    similarity: float,
    provenance: bool = False,
    *,
    provenance_kind: Optional[str] = None,
    prior_secs: float = 120.0,
    prior_depth: int = 1,
    user_pinned: bool = False,
    context_shift: bool = False,
) -> LinkDecision:
    """Pairwise convenience wrapper for deciding B relative to a single parent A."""
    pk = provenance_kind if provenance_kind is not None else ("click" if provenance else "none")
    dt_min = max(0.0, float(dt_seconds or 0.0)) / 60.0
    sim = max(0.0, min(1.0, float(similarity or 0.0)))
    hl = effective_half_life(prior_secs=prior_secs, prior_depth=prior_depth, user_pinned=user_pinned)
    lam = math.log(2.0) / max(1.0, hl)
    decay = math.exp(-lam * dt_min)

    phi = W_SEM * sim * decay
    prov_term, tier = _prov_weight(pk, dt_min)
    score = round(prov_term + phi, 4)

    mu = MU_BASE + MU_GAP_BOOST * (1.0 - math.exp(-dt_min / 60.0)) + (MU_SHIFT_BOOST if context_shift else 0.0)
    total = mu + phi + prov_term
    p_new_root = round(mu / total if total > 0 else 1.0, 4)

    if tier == "click":
        reason = (
            f"resumed/clicked directly from earlier tab after {dt_min:.0f} min"
            if dt_min >= ECHO_GAP_MIN
            else "clicked directly from the previous page"
        )
        return LinkDecision("attach", "fact", score, round(decay, 4), hl, p_new_root, False, reason)

    if tier == "tab_reuse":
        if context_shift and sim < 0.35:
            return LinkDecision(
                "tentative", "maybe", score, round(decay, 4), hl, p_new_root, False,
                f"reused idle tab after {dt_min:.0f} min with low similarity ({sim:.2f})",
            )
        return LinkDecision(
            "attach" if score >= ATTACH_MIN else "tentative",
            "clear" if score >= ATTACH_MIN else "maybe",
            score, round(decay, 4), hl, p_new_root, False,
            f"reused idle tab after {dt_min:.0f} min (weaker than direct link click)",
        )

    if score >= ATTACH_MIN:
        return LinkDecision(
            "attach", "clear", score, round(decay, 4), hl, p_new_root, False,
            f"strong semantic continuity ({sim:.2f}) within active window ({dt_min:.0f} min)",
        )
    if score >= TENTATIVE_MIN:
        return LinkDecision(
            "tentative", "maybe", score, round(decay, 4), hl, p_new_root, False,
            f"possible association ({sim:.2f}) after {dt_min:.0f} min; treat as tentative",
        )

    echo = (sim >= ECHO_SIM_MIN and dt_min >= ECHO_GAP_MIN)
    reason = (
        f"new sitting after {dt_min:.0f} min; possible echo from earlier (unobserved gap)"
        if echo
        else f"new sitting after {dt_min:.0f} min (outside-cause probability {p_new_root:.0%})"
    )
    return LinkDecision("new_root", "", score, round(decay, 4), hl, p_new_root, echo, reason)


def rank_candidates(
    candidates: Iterable[CandidateNode],
    *,
    rejected_ids: Optional[Set[str]] = None,
    context_shift: bool = False,
) -> RankedDecision:
    """Competing-parent Hawkes normalization across all open nodes in REACH.

    - Zeroes excitation for any pair in `rejected_ids` (from trail's `no` table)
      and nudges background rate mu upward slightly for rejected low-provenance jumps.
    - Normalizes mu + sum(phi_i) so shares sum to 1.0.
    - Guards `echo_parent` against broad hub nodes and close similarity ties.
    """
    rejected = rejected_ids or set()
    items = list(candidates)
    if not items:
        return RankedDecision("new_root", None, None, False, "", 0.0, 1.0, (), "no earlier candidates")

    scored: List[dict] = []
    rejected_hits = 0
    max_dt_min = 0.0

    for c in items:
        dt_min = max(0.0, float(c.dt_seconds or 0.0)) / 60.0
        max_dt_min = max(max_dt_min, dt_min)
        sim = max(0.0, min(1.0, float(c.similarity or 0.0)))
        if c.node_id in rejected:
            rejected_hits += 1
            continue
        hl = effective_half_life(prior_secs=c.prior_secs, prior_depth=c.prior_depth, user_pinned=c.user_pinned)
        lam = math.log(2.0) / max(1.0, hl)
        decay = math.exp(-lam * dt_min)
        prov_term, tier = _prov_weight(c.provenance_kind, dt_min)
        phi = W_SEM * sim * decay
        total_c = prov_term + phi
        # Hub penalty only affects echo eligibility (never direct clicks)
        hub_penalty = 1.0 / (1.0 + 0.35 * max(0, int(c.echo_count)))
        scored.append({
            "id": c.node_id,
            "dt_min": dt_min,
            "sim": sim,
            "tier": tier,
            "phi": phi,
            "prov": prov_term,
            "score": total_c,
            "echo_score": sim * hub_penalty,
            "echo_count": int(c.echo_count),
        })

    if not scored:
        return RankedDecision(
            "new_root", None, None, False, "", 0.0, 1.0, (),
            "all earlier candidates were rejected by hand",
        )

    mu = (
        MU_BASE
        + MU_GAP_BOOST * (1.0 - math.exp(-max_dt_min / 60.0))
        + (MU_SHIFT_BOOST if context_shift else 0.0)
        + MU_REJECT_BOOST * rejected_hits
    )
    denom = mu + sum(s["score"] for s in scored)
    p_new_root = round(mu / denom if denom > 0 else 1.0, 4)

    scored.sort(key=lambda s: (s["tier"] == "click", s["score"], s["sim"]), reverse=True)
    ranked = tuple((s["id"], round(s["score"] / denom, 4) if denom > 0 else 0.0) for s in scored)
    top = scored[0]
    runner = scored[1] if len(scored) > 1 else None

    # Direct click provenance overrides time gap
    if top["tier"] == "click":
        also = runner["id"] if (runner and runner["score"] >= TENTATIVE_MIN) else None
        return RankedDecision(
            "attach", top["id"], also, False, "fact", round(top["score"], 4), p_new_root, ranked,
            "clicked directly from earlier page",
        )

    # Idle tab reuse past GAP -> downgraded from fact
    if top["tier"] == "tab_reuse":
        if context_shift and top["sim"] < 0.35:
            return RankedDecision(
                "tentative", top["id"], None, False, "maybe", round(top["score"], 4), p_new_root, ranked,
                f"reused idle tab after {top['dt_min']:.0f} min with low similarity ({top['sim']:.2f})",
            )
        act = "attach" if top["score"] >= ATTACH_MIN else "tentative"
        sure = "clear" if act == "attach" else "maybe"
        return RankedDecision(
            act, top["id"], None, False, sure, round(top["score"], 4), p_new_root, ranked,
            f"reused idle tab after {top['dt_min']:.0f} min (weaker than direct link click)",
        )

    # Active-session attachment / tentative association
    if top["score"] >= ATTACH_MIN:
        also = runner["id"] if (runner and runner["score"] >= TENTATIVE_MIN) else None
        return RankedDecision(
            "attach", top["id"], also, False, "clear", round(top["score"], 4), p_new_root, ranked,
            f"strongest competing parent ({top['sim']:.2f} sim, {top['dt_min']:.0f} min ago)",
        )
    if top["score"] >= TENTATIVE_MIN:
        also = runner["id"] if (runner and runner["score"] >= TENTATIVE_MIN) else None
        return RankedDecision(
            "tentative", top["id"], also, False, "maybe", round(top["score"], 4), p_new_root, ranked,
            f"possible association ({top['sim']:.2f} sim, {top['dt_min']:.0f} min ago)",
        )

    # New root tree — check hub-guarded, tie-checked TransPhylo echo bridge
    echo_pool = [s for s in scored if s["dt_min"] >= ECHO_GAP_MIN and s["sim"] >= ECHO_SIM_MIN and s["echo_count"] < 3]
    echo_pool.sort(key=lambda s: s["echo_score"], reverse=True)
    if echo_pool:
        best_e = echo_pool[0]
        if len(echo_pool) > 1 and (best_e["echo_score"] - echo_pool[1]["echo_score"]) < ECHO_TIE_MARGIN:
            return RankedDecision(
                "new_root", None, None, False, "", round(top["score"], 4), p_new_root, ranked,
                "new sitting; abstained from echo bridge because two older nodes tied closely",
            )
        return RankedDecision(
            "new_root", None, best_e["id"], True, "", round(top["score"], 4), p_new_root, ranked,
            f"new sitting after {best_e['dt_min']:.0f} min; possible echo from earlier (unobserved gap)",
        )

    return RankedDecision(
        "new_root", None, None, False, "", round(top["score"], 4), p_new_root, ranked,
        f"new sitting (outside-cause probability {p_new_root:.0%})",
    )
