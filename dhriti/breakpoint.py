"""When to speak: token-bucket pacing, 1-slot breakpoint tray, sterile cockpit.

Problem #2 (interruptibility / breakpoint detection):
  - Token bucket: max 1 token, refilling after 25 min of quiet time (+ extra
    cooldown when a prompt is dismissed) so a quiet hour never unleashes a burst.
  - 1-slot pending tray: holds at most one queued nudge, expiring silently
    after 10 min if no natural subtask boundary arrives.
  - Natural motor seams: tab_close, tab_switch, video_end, input_pause (>=20s),
    timer_toggle.
  - Sterile-cockpit veto: suppresses non-critical advisories during sustained
    typing, active focus timer with steady dwell, or rapid form submission.
  - Frozen score snapshot: stamps the exact raw score & module name when queued
    so calibrate.py always grades the real threshold decision, never a later one.

Pure stdlib, deterministic, configurable via `BreakpointConfig`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional


NATURAL_SEAMS = frozenset({"tab_close", "tab_switch", "video_end", "input_pause", "timer_toggle"})


@dataclass(frozen=True)
class BreakpointConfig:
    refill_s: float = 25 * 60.0       # 1 token per 25 min quiet time
    dismiss_cooldown_s: float = 15 * 60.0  # extra quiet after user dismisses a nudge
    tray_ttl_s: float = 10 * 60.0     # expire queued nudge silently after 10 min
    min_pause_s: float = 20.0         # minimum input pause to count as a seam


@dataclass(frozen=True)
class FrozenPrompt:
    prompt_id: str
    event_id: str
    lane_id: str
    module: str                       # e.g. "drift_sprt" | "readings" | "patterns"
    raw_score: float                  # frozen score AT decision time (never recomputed!)
    message: str
    queued_at: float
    rival_scores: Dict[str, float] = field(default_factory=dict)


@dataclass
class BreakpointGate:
    config: BreakpointConfig = field(default_factory=BreakpointConfig)
    last_spoken_at: float = -1e9
    cooldown_until: float = -1e9
    pending: Optional[FrozenPrompt] = None

    def _tokens(self, now: float) -> float:
        if now < self.cooldown_until:
            return 0.0
        elapsed = max(0.0, now - self.last_spoken_at)
        return 1.0 if elapsed >= self.config.refill_s else 0.0

    def _expire_stale(self, now: float) -> None:
        if self.pending is not None and (now - self.pending.queued_at) > self.config.tray_ttl_s:
            self.pending = None

    def queue(self, prompt: FrozenPrompt, now: float) -> bool:
        """Hold at most one prompt in the pending tray (replaces only if empty)."""
        self._expire_stale(now)
        if self.pending is not None:
            return False
        self.pending = prompt
        return True

    def try_flush(
        self,
        now: float,
        *,
        seam: Optional[str] = None,
        pause_s: float = 0.0,
        typing_active: bool = False,
        focus_timer_steady: bool = False,
        rapid_form_submit: bool = False,
    ) -> Optional[FrozenPrompt]:
        """Release the pending prompt ONLY at a natural seam when cockpit is not sterile."""
        self._expire_stale(now)
        if self.pending is None:
            return None
        # Sterile-cockpit hard veto
        if typing_active or focus_timer_steady or rapid_form_submit:
            return None
        # Require a valid natural subtask boundary
        valid_seam = seam in NATURAL_SEAMS and (seam != "input_pause" or pause_s >= self.config.min_pause_s)
        if not valid_seam:
            return None
        # Shared token bucket (max 1 token)
        if self._tokens(now) < 1.0:
            return None
        out = self.pending
        self.pending = None
        self.last_spoken_at = now
        return out

    def mark_dismissed(self, now: float) -> None:
        """Add extra cooldown when the user dismisses a nudge."""
        self.cooldown_until = max(self.cooldown_until, now + self.config.dismiss_cooldown_s)
        self.pending = None
