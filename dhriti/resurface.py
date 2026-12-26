"""Quiet spaced resurfacing for Vidura (FSRS power-law + Thompson + MMR).

Splits vidura_home.py into two distinct surfaces:
  - Slots 1..N (context-gated): matches active lane / today's goal.
  - Final slot (quiet forgotten gem): off-topic item inside the Goldilocks
    recall band (0.55 <= R <= 0.85) from a shelf not shown in earlier slots.

Includes desert seed-bank staggered dormancy so saving 20 videos in one binge
trickles out over months instead of flooding one week. Every threshold is
configurable via `ResurfaceConfig`.

Pure stdlib, zero LLM calls, deterministic when passed a seeded `random.Random`.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class ResurfaceConfig:
    r_min: float = 0.55
    r_max: float = 0.85
    context_peak: float = 0.70
    gem_peak: float = 0.68
    context_slots: int = 3
    gem_slots: int = 1
    context_min: float = 0.25        # minimum lexical/Rocchio score for context slots
    fallow_mult: float = 0.50        # cooldown multiplier for shelf shown last session
    mmr_penalty: float = 0.35        # diversity penalty vs. already-picked items
    weekly_decay: float = 0.95       # gentle forgetting on shelf Beta(alpha, beta)
    s_watch_later: float = 3.0       # default stability (days) for Watch Later saves
    s_liked: float = 7.0             # default stability (days) for Liked videos
    s_max: float = 365.0
    s_min: float = 2.0


@dataclass
class VideoMemory:
    item_id: str
    shelf: str
    channel: str
    last_seen_days: float
    stability_days: float = 3.0
    shown_count: int = 0
    muted: bool = False
    context_score: float = 0.0       # fast active-context match (0..1)
    vec: Sequence[float] = ()        # optional vector for MMR diversity


@dataclass
class ShelfStats:
    alpha: float = 1.5
    beta: float = 1.5

    def sample(self, rng: random.Random, *, on_cooldown: bool = False, fallow_mult: float = 0.5) -> float:
        raw = rng.betavariate(max(0.1, self.alpha), max(0.1, self.beta))
        return raw * fallow_mult if on_cooldown else raw

    def decay_week(self, mult: float = 0.95) -> None:
        self.alpha = max(1.0, self.alpha * mult)
        self.beta = max(1.0, self.beta * mult)


def retrievability(elapsed_days: float, stability_days: float) -> float:
    """FSRS power-law forgetting curve: equals exactly 0.90 when elapsed == stability."""
    t = max(0.0, float(elapsed_days))
    s = max(0.5, float(stability_days))
    return (1.0 + (19.0 / 81.0) * (t / s)) ** (-0.5)


def stagger_batch_stability(base_stability: float, batch_index: int, *, watch_rate: float = 0.35) -> float:
    """Desert seed-bank bet hedging: stagger initial dormancy for batch saves.

    Only a fraction matching `watch_rate` sprouts on the earliest cycle; the
    rest receive longer initial stability so 20 saved videos trickle out gently.
    """
    rate = max(0.1, min(1.0, float(watch_rate)))
    group = int(batch_index * rate)  # 0 sprouts earliest, higher groups wait longer
    return round(base_stability * (1.0 + 0.8 * group), 2)


def update_memory(
    mem: VideoMemory,
    action: str,
    now_days: float,
    cfg: ResurfaceConfig = ResurfaceConfig(),
) -> None:
    """Update a video's stability & mute state from user action.

    action: "watched" (>=30%) | "bounced" (<30%) | "ignored" (2 days) | "snooze"
    """
    mem.last_seen_days = float(now_days)
    if action == "watched":
        mem.stability_days = min(cfg.s_max, round(mem.stability_days * 2.4, 2))
    elif action == "bounced":
        mem.stability_days = max(cfg.s_min, round(mem.stability_days * 0.9, 2))
    elif action == "ignored":
        mem.shown_count += 1
        mem.stability_days = min(cfg.s_max, round(mem.stability_days * 1.8, 2))
        if mem.shown_count >= 2:
            mem.muted = True
    elif action == "snooze":
        mem.stability_days = min(cfg.s_max, round(mem.stability_days * 2.5, 2))


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na > 0 and nb > 0 else 0.0


def pick_slots(
    items: Sequence[VideoMemory],
    now_days: float,
    *,
    shelf_stats: Optional[Dict[str, ShelfStats]] = None,
    last_shelves: Sequence[str] = (),
    cfg: ResurfaceConfig = ResurfaceConfig(),
    rng: Optional[random.Random] = None,
) -> List[VideoMemory]:
    """Select context-gated slots (1..3) + quiet forgotten gem slot (4) with MMR."""
    rgen = rng or random.Random(0)
    stats = shelf_stats or {}
    cooldown = set(last_shelves)

    # Sample once per shelf so one shelf doesn't dominate across independent draws
    shelf_draw: Dict[str, float] = {}
    for it in items:
        if it.shelf not in shelf_draw:
            st = stats.get(it.shelf) or ShelfStats()
            shelf_draw[it.shelf] = st.sample(rgen, on_cooldown=it.shelf in cooldown, fallow_mult=cfg.fallow_mult)

    def _band_ok(it: VideoMemory) -> Tuple[bool, float]:
        if it.muted:
            return False, 0.0
        r = retrievability(now_days - it.last_seen_days, it.stability_days)
        return (cfg.r_min <= r <= cfg.r_max), r

    eligible: List[Tuple[VideoMemory, float]] = []
    for it in items:
        ok, r = _band_ok(it)
        if ok:
            eligible.append((it, r))

    picked: List[VideoMemory] = []
    picked_channels = set()
    picked_shelves = set()
    picked_ids = set()

    # Slots 1..context_slots (context-gated)
    for _ in range(cfg.context_slots):
        best_it, best_score = None, -1e9
        for it, r in eligible:
            if it.item_id in picked_ids or it.channel in picked_channels:
                continue
            if it.context_score < cfg.context_min:
                continue
            mem_term = 1.0 - abs(r - cfg.context_peak) / max(0.01, (cfg.r_max - cfg.r_min) / 2.0)
            base = 0.55 * it.context_score + 0.30 * mem_term + 0.15 * shelf_draw.get(it.shelf, 0.5)
            max_sim = max((_cosine(it.vec, p.vec) for p in picked), default=0.0)
            score = base - cfg.mmr_penalty * max_sim
            if score > best_score:
                best_score, best_it = score, it
        if best_it is None:
            break
        picked.append(best_it)
        picked_ids.add(best_it.item_id)
        picked_channels.add(best_it.channel)
        picked_shelves.add(best_it.shelf)

    # Final gem slot(s): off-topic, distinct shelf, peaked at R = gem_peak
    for _ in range(cfg.gem_slots):
        best_it, best_score = None, -1e9
        for it, r in eligible:
            if it.item_id in picked_ids or it.channel in picked_channels:
                continue
            if it.shelf in picked_shelves:
                continue
            mem_term = 1.0 - abs(r - cfg.gem_peak) / max(0.01, (cfg.r_max - cfg.r_min) / 2.0)
            base = 0.70 * mem_term + 0.30 * shelf_draw.get(it.shelf, 0.5)
            max_sim = max((_cosine(it.vec, p.vec) for p in picked), default=0.0)
            score = base - cfg.mmr_penalty * max_sim
            if score > best_score:
                best_score, best_it = score, it
        if best_it is None:
            break
        picked.append(best_it)
        picked_ids.add(best_it.item_id)
        picked_channels.add(best_it.channel)
        picked_shelves.add(best_it.shelf)

    return picked
