"""Unified forward pipeline & feedback loop connecting Dhriti's 7 new modules:

  1. entry_focus.py   -> cleans raw text (live_ask / short-query Rocchio)
  2. lanes.py         -> routes into 4-lane pool (within_lane_gap_s, split_ids, pinball)
  3. trail_decay.py   -> multi-parent Hawkes scoring on the lane's own clock
  4. drift_sprt.py    -> per-lane break vs. spiral detection (capped pinball nudge)
  5. breakpoint.py    -> token bucket + 1-slot tray + sterile-cockpit delivery
  6. calibrate.py     -> grades the FROZEN raw score snapshot on Right/Wrong
  7. resurface.py     -> reads confirmed lane context (never pending detours)

Pure stdlib, deterministic, zero LLM calls. One shared event envelope prevents
double-counting, stale centroid drift, and out-of-sync timestamps.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .breakpoint import BreakpointGate, FrozenPrompt
from .calibrate import CalibConfig, FIT_GRID, KnobState, SHIFT_PEN_GRID, cross_inhibit, evaluate_knob, record_feedback
from .drift_sprt import DriftSnapshot, DriftState, StepEvent, reset_drift, update_drift
from .entry_focus import EntryPartition, ShortQueryResult, content_tokens, directional_overlap, expand_short_query, partition_entry
from .evidence_layer import EvidenceRecord, graduated_policy
from .lanes import LaneEvent, LaneRouter, RouteResult
from .prompt_stance import MetaMirror, MetaStreakTracker, StanceResult
from .trail_decay import CandidateNode, RankedDecision, rank_candidates


PINBALL_MAX_NUDGE = 0.25   # capped to one small nudge per multi-lane burst (no double count!)
_ECHO_SKIP = frozenset({"yes", "no", "ok", "okay", "sure", "continue", "more", "next", "thanks", "thank", "done", "yep", "yeah"})

_SWIPE_URL_RX = re.compile(
    r"(/shorts/|/reels?/|tiktok\.com|youtube\.com/shorts|instagram\.com/reels?|"
    r"reddit\.com/(?:\?|$|best/?$|hot/?$|top/?$|popular/?$))",
    re.I,
)
_SWIPE_TEXT_RX = re.compile(r"(#\s*(shorts?|reels?|fyp|tiktok)\b)", re.I)


def is_swipe_feed(text: str = "", url: str = "", surface: str = "") -> bool:
    """True for algorithmic swipe feeds (Shorts, Reels, TikTok, Reddit home feed)
    whose random unrelated hops must never be counted as intentional springboarding."""
    if surface in ("shorts", "reels", "tiktok", "swipe_feed"):
        return True
    if url and _SWIPE_URL_RX.search(url):
        return True
    if text and _SWIPE_TEXT_RX.search(text):
        return True
    return False


@dataclass(frozen=True)
class IncomingEvent:
    event_id: str
    at: float
    text: str
    tab_id: str = ""
    domain: str = ""
    vec: Sequence[float] = ()
    dwell_s: float = 0.0
    provenance: str = "direct"        # "vidura" | "saved" | "search" | "direct" | "offered" | "autoplay"
    fresh_search: bool = False
    local_sim: float = 0.5
    goal_sim: float = 0.5
    seam: Optional[str] = None
    pause_s: float = 0.0
    typing_active: bool = False
    focus_timer_steady: bool = False
    rapid_form_submit: bool = False


@dataclass(frozen=True)
class PipelineOutput:
    event_id: str
    partition: EntryPartition
    short_query: Optional[ShortQueryResult]
    route: RouteResult
    link: RankedDecision
    drift: DriftSnapshot
    delivered_prompt: Optional[FrozenPrompt]
    stance: Optional[StanceResult] = None
    meta_mirror: Optional[MetaMirror] = None
    swipe_feed: bool = False
    evidence: Optional[EvidenceRecord] = None


class IntelligencePipeline:
    """Single conductor holding one clock, one event envelope, and frozen snapshots."""

    def __init__(self, *, timer_break: bool = False):
        self.router = LaneRouter()
        self.gate = BreakpointGate()
        self.stance_tracker = MetaStreakTracker()
        self.drifts: Dict[str, DriftState] = {}
        self.nodes: Dict[str, dict] = {}
        self.rejected_pairs: Set[Tuple[str, str]] = set()
        self.rejected_docs: List[str] = []
        self.knobs: Dict[str, KnobState] = {
            "drift_sprt": KnobState(CalibConfig(grid=(2.0, 2.4, 2.77, 3.1, 3.5), default_value=2.77)),
            "readings": KnobState(CalibConfig(grid=FIT_GRID, default_value=0.58)),
            "patterns": KnobState(CalibConfig(grid=SHIFT_PEN_GRID, default_value=1.00)),
        }
        self._timer_break = timer_break
        self._last_pinball_at: float = -1e9
        self._prompt_seq = 0
        self._history_by_id: Dict[str, FrozenPrompt] = {}

    def _drift_for(self, lane_id: str) -> DriftState:
        if lane_id not in self.drifts:
            self.drifts[lane_id] = DriftState(timer_break=self._timer_break)
        return self.drifts[lane_id]

    def process(self, ev: IncomingEvent, *, context_docs: Sequence[str] = (), prior_text: str = "") -> PipelineOutput:
        # 1. Clean raw text first
        part = partition_entry(ev.text, prior_text=prior_text)

        # 1a. Algorithmic swipe feed boundary (Shorts / Reels / TikTok / Reddit home feed):
        # Never pollute lanes, topic centroids, pinball counts, trail links, or study stance!
        if ev.provenance == "swipe_feed" or is_swipe_feed(ev.text, surface=ev.domain):
            return PipelineOutput(
                event_id=ev.event_id,
                partition=part,
                short_query=None,
                route=RouteResult(
                    lane_id="swipe_feed",
                    event_status="ignored",
                    action="ignore_swipe_feed",
                    from_lane=None,
                    split_ids=(),
                    within_lane_gap_s=ev.dwell_s,
                    pinball=False,
                ),
                link=RankedDecision(
                    action="ignore_swipe_feed",
                    parent_id=None,
                    also_id=None,
                    is_echo=False,
                    sure="fact",
                    score=0.0,
                    p_new_root=0.0,
                    ranked=(),
                    reason="algorithmic swipe feed isolated from springboarding",
                ),
                drift=DriftSnapshot(
                    state="settled_rest",
                    log_odds=0.0,
                    useful_yield=0.0,
                    dwell_accel=0.0,
                    n_steps=0,
                    elapsed_s=ev.dwell_s,
                    mirror="",
                ),
                delivered_prompt=None,
                stance=StanceResult("neutral_lookup", 0.4, "swipe_feed", inherited=False),
                meta_mirror=None,
                swipe_feed=True,
                evidence=EvidenceRecord(
                    record_id=ev.event_id,
                    observation=f"Opened swipe feed item: {part.live_ask[:140] or ev.text[:140]}",
                    provenance="swipe_feed",
                    timestamp=ev.at,
                    context={"domain": ev.domain, "tab_id": ev.tab_id, "dwell_s": ev.dwell_s},
                    obs_confidence=0.95,
                    interpretation={"swipe_feed": True, "stance": "neutral_lookup", "drift": "settled_rest"},
                    intervention="capture",
                ),
            )

        sq: Optional[ShortQueryResult] = None
        if part.mode == "short" and context_docs:
            sq = expand_short_query(part.live_ask, context_docs, rejected_docs=self.rejected_docs)

        # 1b. Stateful AI-chat stance (participant_study vs building_concrete vs meta_validation)
        # Inherits live stance across short replies ("next?", "ok", quiz answers).
        st_thread = ev.tab_id or ev.domain or "default"
        meta_m = self.stance_tracker.observe(part.live_ask or ev.text, ev.at, thread_id=st_thread)
        st_res = self.stance_tracker.threads.threads.get(st_thread)
        stance_obj = StanceResult(
            st_res.active_stance if st_res else "neutral_lookup",
            0.75 if (st_res and st_res.active_stance != "neutral_lookup") else 0.50,
            f"{st_res.turns_in_stance} turn(s)" if st_res else "",
            inherited=bool(st_res and st_res.turns_in_stance > 1),
        )

        # 2. Route into 4-lane pool
        rt = self.router.route(LaneEvent(
            event_id=ev.event_id,
            at=ev.at,
            tab_id=ev.tab_id,
            domain=ev.domain,
            vec=ev.vec,
            fresh_search=ev.fresh_search,
            dwell_s=ev.dwell_s,
        ))

        # Clean up any pending items retroactively split out of the previous lane
        for sid in rt.split_ids:
            self.nodes.pop(sid, None)

        # 3. Multi-parent Hawkes scoring inside the lane's own clock
        candidates: List[CandidateNode] = []
        rejected_for_ev = {p for (e, p) in self.rejected_pairs if e == ev.event_id}
        for nid, info in self.nodes.items():
            dt = max(0.0, ev.at - info["at"])
            if dt > 3 * 3600.0:
                continue
            # Prefer within_lane_gap_s when scoring nodes in the active lane
            eff_dt = rt.within_lane_gap_s if info["lane_id"] == rt.lane_id else dt
            # Echo/link guard (caught by 365-day replay): require >= 2 real content tokens
            # and skip punctuation, boilerplate ("Prompted"), and short-inside-giant-reply hits.
            cur_ct = set(content_tokens(part.live_ask))
            cand_ct = set(content_tokens(info["live_ask"]))
            if len(cur_ct) < 2 or len(cand_ct) < 2:
                sim = 0.0
            else:
                shared = len(cur_ct & cand_ct)
                if shared < 2:
                    sim = 0.0
                else:
                    # Blend symmetric Jaccard with directional containment so a giant AI reply
                    # containing 2 common words can't swallow an unrelated short search.
                    jacc = shared / len(cur_ct | cand_ct)
                    d_ov = directional_overlap(cur_ct, cand_ct)
                    sim = jacc if (len(cand_ct) > 3 * len(cur_ct)) else min(d_ov, max(jacc * 1.6, d_ov * 0.85))
            candidates.append(CandidateNode(
                node_id=nid,
                dt_seconds=eff_dt,
                similarity=sim,
                provenance_kind="click" if (ev.tab_id and ev.tab_id == info["tab_id"] and not ev.fresh_search) else "none",
                prior_secs=info["dwell_s"],
                echo_count=info["echo_count"],
            ))
        link = rank_candidates(candidates, rejected_ids=rejected_for_ev, context_shift=ev.fresh_search)
        if link.is_echo and link.also_id in self.nodes:
            self.nodes[link.also_id]["echo_count"] += 1

        self.nodes[ev.event_id] = {
            "at": ev.at,
            "lane_id": rt.lane_id,
            "tab_id": ev.tab_id,
            "live_ask": part.live_ask,
            "dwell_s": ev.dwell_s,
            "echo_count": 0,
        }

        # 4. Per-lane SPRT drift detection (capped pinball nudge prevents double-counting)
        ds = self._drift_for(rt.lane_id)
        if rt.pinball and (ev.at - self._last_pinball_at) > 60.0:
            ds.log_odds = min(4.5, ds.log_odds + PINBALL_MAX_NUDGE)
            self._last_pinball_at = ev.at
        drift = update_drift(ds, StepEvent(
            dwell_s=ev.dwell_s,
            switch_gap_s=rt.within_lane_gap_s,
            local_sim=ev.local_sim,
            goal_sim=ev.goal_sim,
            same_domain=(rt.action == "stay"),
            provenance=ev.provenance,
        ))

        # 5. Breakpoint gate with FROZEN raw score snapshot
        if drift.state == "spiral":
            self._prompt_seq += 1
            pid = f"p-{self._prompt_seq}"
            fp = FrozenPrompt(
                prompt_id=pid,
                event_id=ev.event_id,
                lane_id=rt.lane_id,
                module="drift_sprt",
                raw_score=drift.log_odds,   # frozen at decision time!
                message=drift.mirror,
                queued_at=ev.at,
            )
            self._history_by_id[pid] = fp
            self.gate.queue(fp, ev.at)

        delivered = self.gate.try_flush(
            ev.at,
            seam=ev.seam,
            pause_s=ev.pause_s,
            typing_active=ev.typing_active,
            focus_timer_steady=ev.focus_timer_steady,
            rapid_form_submit=ev.rapid_form_submit,
        )
        obs_conf = 0.9 if (ev.vec or len(part.live_ask.split()) >= 3) else 0.45
        s_qual = "captured" if (ev.vec or len(part.live_ask.split()) >= 3) else "partial"
        att_lvl = "engaged" if (ev.dwell_s >= 15.0 or ev.fresh_search or stance_obj.stance in ("participant_study", "building_concrete")) else "visible"
        intervention = graduated_policy(
            drift_state=drift.state,
            provenance=ev.provenance,
            obs_confidence=obs_conf,
            stance=stance_obj.stance,
            swipe_feed=False,
            typing_active=ev.typing_active,
            focus_timer_steady=ev.focus_timer_steady,
            meta_streak=bool(meta_m and meta_m.prompt_user),
        )
        evidence = EvidenceRecord(
            record_id=ev.event_id,
            observation=part.live_ask[:180] or ev.text[:180],
            provenance=ev.provenance,
            timestamp=ev.at,
            context={
                "domain": ev.domain,
                "lane_id": rt.lane_id,
                "tab_id": ev.tab_id,
                "dwell_s": ev.dwell_s,
                "within_lane_gap_s": round(rt.within_lane_gap_s, 1),
            },
            obs_confidence=obs_conf,
            sensor_quality=s_qual,
            attention_level=att_lvl,
            interpretation={
                "link_action": link.action,
                "parent_id": link.parent_id,
                "is_echo": link.is_echo,
                "drift_state": drift.state,
                "log_odds": round(drift.log_odds, 3),
                "local_sim": round(ev.local_sim, 3),
                "goal_sim": round(ev.goal_sim, 3),
                "stance": stance_obj.stance,
                "stance_inherited": stance_obj.inherited,
                "pinball": rt.pinball,
            },
            intervention=intervention,
        )
        return PipelineOutput(ev.event_id, part, sq, rt, link, drift, delivered, stance_obj, meta_m, False, evidence)

    def reject_link(self, event_id: str, parent_id: str) -> dict:
        """One-click 'Unrelated — started fresh': zero future excitation & subtract from Rocchio."""
        if not event_id or not parent_id:
            return {"ok": False, "error": "event_id and parent_id required"}
        self.rejected_pairs.add((event_id, parent_id))
        info = self.nodes.get(parent_id)
        if info and info.get("live_ask"):
            self.rejected_docs.append(info["live_ask"])
        return {"ok": True, "rejected": [event_id, parent_id], "rejected_count": len(self.rejected_pairs)}

    def record_user_feedback(
        self,
        prompt_id: str,
        *,
        is_right: bool,
        at: float,
        rejected_parent: Optional[str] = None,
        dismissed: bool = False,
        resting: bool = False,
    ) -> dict:
        """Fan one user click out cleanly using the frozen raw-score snapshot."""
        fp = self._history_by_id.get(prompt_id)
        if fp is None:
            return {"ok": False, "error": "unknown prompt_id"}

        now_days = at / 86400.0
        knob = self.knobs.get(fp.module)
        calib_res = None
        if knob is not None:
            record_feedback(knob, fp.raw_score, is_right, now_days, explicit=True)
            calib_res = evaluate_knob(knob, now_days)
            if not is_right and fp.rival_scores:
                for rival_name, rival_score in fp.rival_scores.items():
                    if rival_name in self.knobs:
                        cross_inhibit(self.knobs[rival_name], rival_score, now_days)

        if not is_right and rejected_parent:
            self.rejected_pairs.add((fp.event_id, rejected_parent))
            info = self.nodes.get(rejected_parent)
            if info and info.get("live_ask"):
                self.rejected_docs.append(info["live_ask"])

        if dismissed:
            self.gate.mark_dismissed(at)
        if resting and fp.lane_id in self.drifts:
            reset_drift(self.drifts[fp.lane_id], timer_break=True)

        return {
            "ok": True,
            "frozen_score": fp.raw_score,
            "module": fp.module,
            "calibrated": calib_res.value if calib_res else None,
        }
