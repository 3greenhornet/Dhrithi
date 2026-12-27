"""Classify an AI-chat prompt's stance WITH stateful thread inheritance.

Grounded directly in real Gemini + Google AI Mode prompt history (3,425 prompts):
  - `meta_validation`: seeking praise/acknowledgement, project-level philosophizing,
    repeatedly asking to "audit / evaluate my GitHub / find gaps / check if lazy
    or taking shortcuts" instead of learning or building.
  - `participant_study`: genuinely learning/practicing — asking "explain / teach
    me / I don't understand", interview prep, Core Java / SQL / DSA / MCQ
    practice, or "write a Java/C/Python/SQL program" (even with NO IDE open!).
  - `building_concrete`: concrete debugging, tracebacks, errors, compile/test
    failures, exact command/schema/line fixes.
  - `neutral_lookup`: ordinary factual or everyday lookups.

Key insight from real conversations:
  Users do NOT repeat "let's study SQL" in every prompt. After Turn 1 starts a
  SQL study session, Turns 2..15 are often just "next?", "ok", "why?", or a short
  quiz answer ("1. allow both  2. c  3. CHAR(2), DECIMAL").
  `ThreadStanceTracker` keeps an `active_stance` per conversation/lane (with a
  30-min idle decay) so continuations and short replies INHERIT the live stance
  (both for `participant_study` AND for `meta_validation`), while explicit new
  stance cues switch immediately.

Pure stdlib, zero LLM calls, deterministic.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Phrase-first meta/validation cues (avoids false positives like "special guests" or "iPhone shortcut")
_META_RX = re.compile(
    r"("
    r"\b(is (my|this) (project|idea|repo|work|app) (unique|good|special|rare|worth|impressive))\b"
    r"|\b(are (these|those)\b.{0,28}\b(good|unique|special|rare|impressive)\b.{0,12}\bideas?)\b"
    r"|\b(am i (special|good enough|behind|unique))\b"
    r"|\b(evaluate|rate|judge|review|praise|acknowledge|validate)\s+(my|this|our|the)\s+(project|repo|github|idea|work|app|architecture|ui)\b"
    r"|\b(honestly how good|what do you think of (my|this|our)|is it really (unique|special|good))\b"
    r"|\b(tak(e|ing) short[- ]?cuts?|short[- ]?cut[- ]?(based|approach)|lazy approach|half[- ]?(baked|assed)|blindly (merge|overwrite|copy|accept))\b"
    r"|\b((only|very|too) surface[- ]?level|looked at (very )?surface[- ]?level)\b"
    r"|\b(audit(or|ing|ed|s)?|find (more )?(gaps|problems)|potential (for )?improv\w*|what else can (we|you) (add|improv\w*))\b"
    r"|\b(how can i improve (this|my|the) (project|repo|app|system|idea))\b"
    r"|\b(invite contributions|file analysis request|integration request)\b"
    r"|\b(philosophy|analogy|bigger picture)\b.{0,40}\b(project|dhriti|dhrithi|hari|ice|repo)\b"
    r"|\b(you'?re (ignoring|forgetting|dumping)|are you (dumping|just))\b"
    r"|\b(ambitious (or serious )?project|worth (continuing|a project)|maturing (or proceeding )?quite nicely|real portfolio|portfolio (project|piece)|new kind of project|for a fresher)\b"
    r"|\b(what do you think of it|skimmed through (the )?reade? ?me|just reade? ?me|read its code|check the github again|evaluate.{0,18}improve)\b"
    r"|\b(what is this project|what is missing|he is trying to solve|hope all (the )?work is not.{0,16}waste)\b"
    r")",
    re.I,
)

# Real participant / studying cues (works even with ZERO IDE/compiler open!)
_STUDY_RX = re.compile(
    r"("
    r"\b(explain( me| this| it)?|teach me|i (don'?t|do not) understand|walk me through|help me understand)\b"
    r"|\b(how does .{1,50} work|why does .{1,50} (work|happen|matter)|difference between)\b"
    r"|\b(interview questions?|mock interview|technical and hr|hr interviews?|interview tomorrow|tell me about one of your projects|cheat ?sheet|make notes|(i am |let'?s |started |need to |want to )?(studying|revision|revise|exam prep|practice|dry run|trace|roadmap))\b"
    r"|\b(help (me )?understanding|what is (?!this\b|that\b|your\b|my\b|it\b|there\b|missing\b)[a-z]{4,}|why oops\b|controller\s*[→>-]+\s*service\s*[→>-]+\s*repository)\b"
    r"|\b(time complexity|space complexity|quicksort|mergesort|hashmap|linked list|binary tree|leetcode)\b"
    r"|\b(core java|inheritance|polymorphism|encapsulation|abstraction|jvm|jre|jdk|acid properties|normalization)\b"
    r"|\b(write a (c|c\+\+|java|python|sql|js|javascript) (program|query|function|code))\b"
    r"|\b(given an? (integer )?(array|string|matrix|list)|find the output|what is the output)\b"
    r"|\b(select|group by|having|inner join|left join|foreign key|primary key|varchar|decimal)\b"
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

# Short conversational continuations / quiz replies that should INHERIT the live thread stance
_CONT_RX = re.compile(
    r"^\s*("
    r"(next|continue|go on|keep going|proceed|more|again|done|ready|ok|okay|yes|yep|yeah|no|nope|got it|understood|clear|same|why|how)\b"
    r"|(\(?[1-5a-d][\)\.\:]\s*\S+)"   # numbered / lettered quiz answers like "1. allow both 2. c"
    r"|step\s*\d+|part\s*\d+|phase\s*\d+|question\s*\d+"
    r")",
    re.I,
)

# Assistant-side tutoring cues (when safeHtmlItem / live reply is available)
_TUTOR_ASST_RX = re.compile(
    r"\b(phase \d+|step \d+|practice questions?|quick (pattern )?check|say ['\"]?next['\"]?|shall we continue|expected (learning )?outcome)\b",
    re.I,
)

META_STREAK_MIN = 3
META_WINDOW_S = 30 * 60.0
THREAD_IDLE_S = 30 * 60.0


@dataclass(frozen=True)
class StanceResult:
    stance: str            # "participant_study" | "building_concrete" | "meta_validation" | "neutral_lookup"
    confidence: float      # 0.0..1.0
    matched: str           # short phrase or "inherited"
    inherited: bool = False


@dataclass(frozen=True)
class MetaMirror:
    streak: int
    prompt_user: bool
    message: str


def _is_continuation(clean: str) -> bool:
    """True for short follow-ups ("next?", "ok", "why?", "1. allow both 2. c 3. CHAR(2)")."""
    words = clean.split()
    if not words:
        return False
    if _CONT_RX.match(clean) and len(words) <= 20:
        return True
    if len(words) <= 4 and clean.endswith("?"):
        return True
    # Bare numbered/lettered answer list (e.g., "1. both  2. c  3. decimal")
    if len(re.findall(r"(?:^|\s)[1-5][\.\)]\s*", clean)) >= 2 and len(words) <= 30:
        return True
    return False


_ENTERTAINMENT_NOISE_RX = re.compile(
    r"(#\s*(shorts|viral|edit|meme|funny|reel|reels|trending|marvel|dc)\b|\b(movie|ending|story|scene)\s+explain(ed)?\b)",
    re.I,
)


def classify_stance(text: str) -> StanceResult:
    """Classify one AI-chat prompt in isolation using phrase-first rules."""
    clean = " ".join((text or "").split())
    if not clean:
        return StanceResult("neutral_lookup", 0.0, "")
    if _ENTERTAINMENT_NOISE_RX.search(clean):
        return StanceResult("neutral_lookup", 0.4, "")
    # Score the user's own live ask (not pasted AI essays inside triple quotes)
    try:
        from .entry_focus import partition_entry
        live = partition_entry(clean).live_ask or clean
        clean = live if len(live.split()) >= 2 else clean
    except Exception:
        pass

    m_study = _STUDY_RX.search(clean)
    m_build = _BUILD_RX.search(clean)
    m_meta = _META_RX.search(clean)

    # Explicit meta/validation about own project overrides loose study matches
    if m_meta and not (m_study and re.search(r"\b(teach me|i (don'?t|do not) understand|walk me through|mock interview|revision)\b", clean, re.I)):
        return StanceResult("meta_validation", 0.85, m_meta.group(0)[:48])
    if m_study:
        return StanceResult("participant_study", 0.85, m_study.group(0)[:48])
    if m_build:
        return StanceResult("building_concrete", 0.80, m_build.group(0)[:48])
    return StanceResult("neutral_lookup", 0.50, "")


@dataclass
class _ThreadState:
    active_stance: str = "neutral_lookup"
    last_at: float = 0.0
    tutor_mode: bool = False
    turns_in_stance: int = 0


class ThreadStanceTracker:
    """Per-conversation/lane stance tracker that preserves study/meta mode across short replies."""

    def __init__(self, idle_s: float = THREAD_IDLE_S):
        self.idle_s = idle_s
        self.threads: Dict[str, _ThreadState] = {}

    def observe(
        self,
        thread_id: str,
        text: str,
        at_s: float,
        *,
        assistant_text: str = "",
    ) -> StanceResult:
        clean = " ".join((text or "").split())
        st = self.threads.get(thread_id)
        if st is None or (at_s - st.last_at) > self.idle_s:
            st = _ThreadState()
            self.threads[thread_id] = st

        direct = classify_stance(clean)
        asst_tutoring = bool(assistant_text and _TUTOR_ASST_RX.search(assistant_text))

        if direct.stance != "neutral_lookup":
            # Explicit new stance cue takes over immediately
            if direct.stance == st.active_stance:
                st.turns_in_stance += 1
            else:
                st.active_stance = direct.stance
                st.turns_in_stance = 1
            st.tutor_mode = asst_tutoring or (direct.stance == "participant_study")
            st.last_at = at_s
            return direct

        # Neutral-looking turn: check if it's a continuation / quiz reply inside a live thread
        if st.active_stance != "neutral_lookup" and (_is_continuation(clean) or (st.tutor_mode and len(clean.split()) <= 18)):
            st.turns_in_stance += 1
            st.last_at = at_s
            if asst_tutoring:
                st.tutor_mode = True
            return StanceResult(
                st.active_stance,
                0.72,
                f"inherited ({st.turns_in_stance} turns)",
                inherited=True,
            )

        # Assistant itself clearly resumed a structured lesson (e.g. "Phase 1, Step 2 ... say next")
        if asst_tutoring:
            st.active_stance = "participant_study"
            st.tutor_mode = True
            st.turns_in_stance = max(1, st.turns_in_stance + 1)
            st.last_at = at_s
            return StanceResult("participant_study", 0.70, "assistant lesson cues", inherited=True)

        # Genuinely unrelated neutral turn
        st.last_at = at_s
        return direct


@dataclass
class MetaStreakTracker:
    """Track consecutive meta/validation prompts inside a 30-min rolling window."""
    timestamps: List[float] = field(default_factory=list)
    min_streak: int = META_STREAK_MIN
    window_s: float = META_WINDOW_S
    threads: ThreadStanceTracker = field(default_factory=ThreadStanceTracker)

    def observe(self, text: str, at_s: float, *, thread_id: str = "default", assistant_text: str = "") -> MetaMirror:
        res = self.threads.observe(thread_id, text, at_s, assistant_text=assistant_text)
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
