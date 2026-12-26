"""Bounded 4-lane router for interleaved browser threads (A -> B -> A -> C -> B).

Synthesizes the load-bearing parts of TOMHT (active/searching/closed lanes),
auditory streaming (cumulative split + within-lane timing minus away time),
and dual prototype/latest routing with frozen centroids during tentative steps.

Intentionally omits heavyweight distributed rollback machinery: a tiny
confirmed/pending split per lane gives clean thread assignment in ~180 lines
of pure stdlib Python with zero LLM calls.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

MAX_LANES = 4
REACH_S = 3 * 3600.0           # matches trail.REACH (3 hours)
TAB_PRIOR_BONUS = 0.35         # strong prior, NOT an unconditional lock
PROTO_FLOOR = 0.25             # below this, a fresh search in the same tab may switch lanes
MATCH_MIN = 0.42               # minimum blended score to join an existing lane
RUNNER_MARGIN = 0.12           # clear margin over runner-up before locking directly
PENDING_MAX = 3                # tiny ROB-lite window for tentative steps
HALF_LIFE_S = 30 * 60.0        # matches trail.GAP (30 min)


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na > 0 and nb > 0 else 0.0


def _blend_vec(old: List[float], new: Sequence[float], count: int) -> List[float]:
    if not new:
        return old
    if not old or len(old) != len(new) or count <= 0:
        return [float(x) for x in new]
    w = 1.0 / (count + 1)
    return [(1.0 - w) * o + w * float(n) for o, n in zip(old, new)]


@dataclass
class LaneEvent:
    event_id: str
    at: float
    tab_id: str = ""
    domain: str = ""
    vec: Sequence[float] = ()
    fresh_search: bool = False     # True when typed in address bar / new search box
    dwell_s: float = 0.0


@dataclass
class Lane:
    lane_id: str
    status: str                    # "tracking" | "searching" | "closed"
    tab_ids: set = field(default_factory=set)
    domains: set = field(default_factory=set)
    confirmed_ids: List[str] = field(default_factory=list)
    pending: List[LaneEvent] = field(default_factory=list)
    prototype: List[float] = field(default_factory=list)   # frozen on confirmed only!
    last_vec: List[float] = field(default_factory=list)
    last_active_at: float = 0.0
    away_s: float = 0.0            # accumulated time spent in OTHER lanes
    total_dwell_s: float = 0.0

    def weight(self, now: float) -> float:
        """Retention score for eviction: depth x recency (never raw age alone)."""
        dt = max(0.0, now - self.last_active_at)
        recency = math.exp(-(math.log(2.0) / HALF_LIFE_S) * dt)
        depth = 1.0 + math.log1p(len(self.confirmed_ids)) + math.log1p(self.total_dwell_s / 60.0)
        return depth * recency


@dataclass(frozen=True)
class RouteResult:
    lane_id: str
    event_status: str              # "confirmed" | "pending"
    action: str                    # "stay" | "switch" | "new_lane" | "rehydrate"
    from_lane: Optional[str]
    split_ids: Tuple[str, ...]     # pending events split out when another lane resumed
    within_lane_gap_s: float       # wall-clock gap minus time spent in other lanes
    pinball: bool                  # True when rapid sub-minute bouncing hits 3+ lanes


class LaneRouter:
    def __init__(self, max_lanes: int = MAX_LANES, reach_s: float = REACH_S):
        self.max_lanes = max_lanes
        self.reach_s = reach_s
        self.lanes: Dict[str, Lane] = {}
        self.closed: Dict[str, Lane] = {}    # kept up to reach_s for tab rehydration
        self.active_id: Optional[str] = None
        self._seq = 0
        self._switches: List[Tuple[float, str]] = []   # (at, lane_id) for pinball check

    def _new_lane_id(self) -> str:
        self._seq += 1
        return f"lane-{self._seq}"

    def _retire_stale(self, now: float) -> None:
        for lid in [k for k, l in self.lanes.items() if now - l.last_active_at > self.reach_s]:
            l = self.lanes.pop(lid)
            l.status = "closed"
            self.closed[lid] = l
        for lid in [k for k, l in self.closed.items() if now - l.last_active_at > self.reach_s]:
            self.closed.pop(lid, None)

    def _evict_lowest(self, now: float) -> None:
        """Evict the lowest remaining weight (depth x recency), not oldest timestamp."""
        if len(self.lanes) < self.max_lanes:
            return
        victim = min(self.lanes.values(), key=lambda l: l.weight(now))
        self.lanes.pop(victim.lane_id)
        victim.status = "closed"
        self.closed[victim.lane_id] = victim
        if self.active_id == victim.lane_id:
            self.active_id = None

    def _score(self, lane: Lane, ev: LaneEvent) -> float:
        sim_proto = _cosine(lane.prototype, ev.vec) if (lane.prototype and ev.vec) else 0.0
        sim_last = _cosine(lane.last_vec, ev.vec) if (lane.last_vec and ev.vec) else 0.0
        sem = 0.6 * sim_proto + 0.4 * sim_last
        bonus = 0.0
        if ev.tab_id and ev.tab_id in lane.tab_ids:
            # Dual-purpose tab guard: fresh search with very low similarity loses the tab lock
            if not (ev.fresh_search and ev.vec and lane.prototype and sim_proto < PROTO_FLOOR):
                bonus += TAB_PRIOR_BONUS
        elif ev.domain and ev.domain in lane.domains and not ev.fresh_search:
            bonus += 0.12
        return sem + bonus

    def _commit(self, lane: Lane, ev: LaneEvent) -> None:
        n = len(lane.confirmed_ids)
        lane.confirmed_ids.append(ev.event_id)
        if ev.vec:
            lane.prototype = _blend_vec(lane.prototype, ev.vec, n)
            lane.last_vec = [float(x) for x in ev.vec]
        if ev.tab_id:
            lane.tab_ids.add(ev.tab_id)
        if ev.domain:
            lane.domains.add(ev.domain)
        lane.last_active_at = ev.at
        lane.total_dwell_s += max(0.0, ev.dwell_s)

    def _is_pinball(self, now: float) -> bool:
        """True when >= 4 rapid switches occurred across >= 3 lanes within 3 minutes."""
        recent = [(t, lid) for t, lid in self._switches if now - t <= 180.0]
        self._switches = recent
        return len(recent) >= 4 and len({lid for _, lid in recent}) >= 3

    def route(self, ev: LaneEvent) -> RouteResult:
        self._retire_stale(ev.at)
        prev_id = self.active_id
        prev_lane = self.lanes.get(prev_id) if prev_id else None

        # Accumulate away time on searching/coasting lanes
        if prev_lane and ev.at > prev_lane.last_active_at:
            dt = ev.at - prev_lane.last_active_at
            for l in self.lanes.values():
                if l.lane_id != prev_id and l.status == "searching":
                    l.away_s += dt

        # Check closed lanes for exact tab rehydration within REACH
        if ev.tab_id and not ev.fresh_search:
            for cid, cl in list(self.closed.items()):
                if ev.tab_id in cl.tab_ids and (ev.at - cl.last_active_at <= self.reach_s):
                    self.closed.pop(cid)
                    self._evict_lowest(ev.at)
                    gap = max(0.0, ev.at - cl.last_active_at - cl.away_s)
                    if prev_lane:
                        prev_lane.status = "searching"
                    cl.status = "tracking"
                    cl.away_s = 0.0
                    self.lanes[cid] = cl
                    self._commit(cl, ev)
                    self.active_id = cid
                    self._switches.append((ev.at, cid))
                    return RouteResult(cid, "confirmed", "rehydrate", prev_id, (), round(gap, 1), self._is_pinball(ev.at))

        # Score all live lanes
        ranked = sorted(
            ((self._score(l, ev), l) for l in self.lanes.values()),
            key=lambda x: x[0],
            reverse=True,
        )
        best_score, best_lane = ranked[0] if ranked else (0.0, None)
        runner_score = ranked[1][0] if len(ranked) > 1 else 0.0

        # No good match -> open a new lane (evicting lowest-weight lane if full)
        if best_lane is None or best_score < MATCH_MIN:
            if prev_lane:
                prev_lane.status = "searching"
            self._evict_lowest(ev.at)
            lid = self._new_lane_id()
            nl = Lane(lane_id=lid, status="tracking", last_active_at=ev.at)
            self._commit(nl, ev)
            self.lanes[lid] = nl
            self.active_id = lid
            if prev_id:
                self._switches.append((ev.at, lid))
            return RouteResult(lid, "confirmed", "new_lane", prev_id, (), 0.0, self._is_pinball(ev.at))

        # Returning to a lane wakes it & flushes any stale pending events out of prev_lane
        split_ids: List[str] = []
        within_gap = max(0.0, ev.at - best_lane.last_active_at - best_lane.away_s)
        action = "stay" if best_lane.lane_id == prev_id else "switch"

        if action == "switch" and prev_lane:
            if prev_lane.pending:
                # ROB-lite resolution: pending items left on the previous lane are isolated
                split_ids = [p.event_id for p in prev_lane.pending]
                prev_lane.pending.clear()
            prev_lane.status = "searching"
            self._switches.append((ev.at, best_lane.lane_id))

        best_lane.status = "tracking"
        best_lane.away_s = 0.0
        self.active_id = best_lane.lane_id

        # If score clears runner-up cleanly (or same confirmed tab), commit; else hold pending
        confident = (best_score - runner_score >= RUNNER_MARGIN) or (
            ev.tab_id and ev.tab_id in best_lane.tab_ids and not ev.fresh_search
        )
        if confident:
            # Flush matching pending items into confirmed first
            if best_lane.pending:
                for p in best_lane.pending:
                    self._commit(best_lane, p)
                best_lane.pending.clear()
            self._commit(best_lane, ev)
            status = "confirmed"
        else:
            best_lane.pending.append(ev)
            best_lane.pending = best_lane.pending[-PENDING_MAX:]
            best_lane.last_active_at = ev.at
            status = "pending"

        return RouteResult(
            best_lane.lane_id, status, action, prev_id,
            tuple(split_ids), round(within_gap, 1), self._is_pinball(ev.at),
        )
