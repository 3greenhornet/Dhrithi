"""Classify an AI-chat prompt's stance: participant vs. builder vs. meta-avoidance.

Grounded directly in real Gemini + Google AI Mode prompt history (3,425 prompts):
  - `meta_validation`: seeking praise/acknowledgement, project-level philosophizing,
    repeatedly asking to "audit / evaluate my GitHub / find gaps / check if lazy
    or taking shortcuts" instead of learning or building. Uses PHRASE cues (not
    bare words like "special"!) to avoid false positives on posters/essays.
  - `participant_study`: genuinely learning/practicing — asking "explain / teach
    me / I don't understand", interview prep, Core Java / SQL / DSA / MCQ
    practice, or "write a Java/C/Python/SQL program" (even with NO IDE open!).
  - `building_concrete`: concrete debugging, tracebacks, errors, compile/test
    failures, exact command/schema/line fixes.
  - `neutral_lookup`: ordinary factual or everyday lookups.

Includes `MetaStreakTracker` to notice >= 3 consecutive `meta_validation` turns
inside 30 minutes and emit one calm, non-shaming mirror (never blocks on its own).

Pure stdlib, zero LLM calls, deterministic.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

# Phrase-first meta/validation cues (avoids false positives like "special guests"!)
_META_RX = re.compile(
    r"("
    r"\b(is (my|this) (project|idea|repo|work|app) (unique|good|special|rare|worth|impressive))\b"
    r"|\b(are (these|those)\b.{0,28}\b(good|unique|special|rare|impressive)\b.{0,12}\bideas?)\b"
    r"|\b(am i (special|good enough|behind|unique))\b"
    r"|\b(evaluate|rate|judge|review|praise|acknowledge|validate)\s+(my|this|our|the)\s+(project|repo|github|idea|work|app|architecture|ui)\b"
    r"|\b(honestly how good|what do you think of (my|this|our)|is it really (unique|special|good))\b"
    r"|\b(tak(e|ing) short[- ]?cuts?|short[- ]?cut[- ]?(based|approach)|lazy approach|half[- ]?(baked|assed)|blindly (merge|overwrite|copy|accept))\b"
    r"|\b((only|very|too) surface[- ]?level|looked at (very )?surface[- ]?level)\b"
    r"|\b(audit|find (more )?(gaps|problems)|potential (for )?improv\w*|what else can (we|you) (add|improv\w*))\b"
    r"|\b(philosophy|analogy|bigger picture)\b.{0,40}\b(project|dhriti|dhrithi|hari|ice|repo)\b"
    r"|\b(you'?re (ignoring|forgetting|dumping)|are you (dumping|just))\b"
    r")",
    re.I,
)

# Real participant / studying cues (works even with ZERO IDE/compiler open!)
_STUDY_RX = re.compile(
    r"("
    r"\b(explain( me| this| it)?|teach me|i (don'?t|do not) understand|walk me through|help me understand)\b"
    r"|\b(how does .{1,50} work|why does .{1,50} (work|happen|matter)|difference between)\b"
    r"|\b(interview questions?|cheat ?sheet|make notes|study|exam prep|practice|dry run|trace)\b"
    r"|\b(time complexity|space complexity|quicksort|mergesort|hashmap|linked list|binary tree|leetcode)\b"
    r"|\b(core java|inheritance|polymorphism|encapsulation|abstraction|jvm|jre|jdk|acid properties|normalization)\b"
    r"|\b(write a (c|c\+\+|java|python|sql|js|javascript) (program|query|function|code))\b"
    r"|\b(given an? (integer )?(array|string|matrix|list)|find the output|what is the output)\b"
    r"|\ba\.\s+.{1,60}\bb\.\s+"
    r")",
    re.I,
)

# Concrete building / debugging cues
_BUILD_RX = re.compile(
    r"\b(traceback|exception|syntaxerror|typeerror|keyerror|nameerror|nullpointerexception|"
    r"stack ?trace|compile error|build failed|test failed|crash(ed|ing)?|line \d+|"
    r"error:|failed:|not working|fix this (bug|error|code)|git push|commit|pytest|unittest)\b",
    re.I,
)

META_STREAK_MIN = 3
META_WINDOW_S = 30 * 60.0


@dataclass(frozen=True)
class StanceResult:
    stance: str            # "participant_study" | "building_concrete" | "meta_validation" | "neutral_lookup"
    confidence: float      # 0.0..1.0
    matched: str           # short phrase that matched (for transparency/UI)


@dataclass(frozen=True)
class MetaMirror:
    streak: int
    prompt_user: bool
    message: str


def classify_stance(text: str) -> StanceResult:
    """Classify one AI-chat prompt honestly using phrase-first rules."""
    clean = " ".join((text or "").split())
    if not clean:
        return StanceResult("neutral_lookup", 0.0, "")

    m_study = _STUDY_RX.search(clean)
    m_build = _BUILD_RX.search(clean)
    m_meta = _META_RX.search(clean)

    # Studying explicitly overrides vague meta words ("explain how to audit...")
    if m_study and not (m_meta and "lazy" in m_meta.group(0).lower() or m_meta and "shortcut" in m_meta.group(0).lower()):
        return StanceResult("participant_study", 0.85, m_study.group(0)[:48])
    if m_meta:
        return StanceResult("meta_validation", 0.80, m_meta.group(0)[:48])
    if m_build:
        return StanceResult("building_concrete", 0.80, m_build.group(0)[:48])
    return StanceResult("neutral_lookup", 0.50, "")


@dataclass
class MetaStreakTracker:
    """Track consecutive meta/validation prompts inside a 30-min rolling window."""
    timestamps: List[float] = field(default_factory=list)
    min_streak: int = META_STREAK_MIN
    window_s: float = META_WINDOW_S

    def observe(self, text: str, at_s: float) -> MetaMirror:
        res = classify_stance(text)
        # Drop expired events outside window
        self.timestamps = [t for t in self.timestamps if (at_s - t) <= self.window_s]
        if res.stance == "meta_validation":
            self.timestamps.append(at_s)
        elif res.stance in ("participant_study", "building_concrete"):
            # Genuine studying or concrete debugging resets the avoidance streak!
            self.timestamps.clear()

        n = len(self.timestamps)
        if n >= self.min_streak:
            return MetaMirror(
                streak=n,
                prompt_user=True,
                message=(
                    f"{n} AI prompts in a row asked for evaluation, validation, or audits "
                    "rather than learning or building. Keep going, or ask it to teach you one piece?"
                ),
            )
        return MetaMirror(streak=n, prompt_user=False, message="")
