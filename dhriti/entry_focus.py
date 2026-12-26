"""Handle both extremes of user text for intent.py, focus.py, and vidura_corpus.py.

  - Short entries (1-3 content tokens, e.g. "Spring", "Python", "Rust"):
    Uses corpus-driven Rocchio/RM3 pseudo-relevance expansion from active
    context (goal, lane terms, saved-library hits minus rejected terms)
    and abstains when context has zero overlap or top groups tie.
  - Long entries (> 40 tokens or pasted blocks):
    Separates quoted/pasted reference plateaus from the user's live ask
    using structural quote cues + TextTiling-lite lexical valley scoring
    + novelty gating against already-seen session text.

Pure stdlib, zero LLM calls, deterministic and CPU-only.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset({
    "the", "a", "an", "and", "or", "but", "if", "then", "of", "to", "in",
    "on", "for", "with", "at", "by", "from", "as", "is", "are", "was",
    "were", "be", "been", "it", "its", "this", "that", "these", "those",
    "not", "no", "do", "does", "did", "i", "you", "we", "they", "he",
    "she", "them", "there", "here", "what", "which", "who", "when",
    "where", "why", "how", "all", "any", "some", "so", "than", "too",
    "very", "can", "will", "just", "should", "now", "again", "back",
    "into", "about", "over", "under", "my", "your", "our", "me",
})
_ASK_CUE = re.compile(r"\?|\b(can|could|should|would|what|why|how|which|do we|is there|help|fix|explain)\b", re.I)
_QUOTE_OPEN = re.compile(r'^\s*(>|```|"{2,}|“)')

SHORT_MAX_TOKENS = 3
LONG_MIN_TOKENS = 40
VALLEY_THRESHOLD = 0.25


def content_tokens(text: str) -> List[str]:
    return [t for t in _WORD.findall((text or "").lower()) if len(t) > 1 and t not in _STOP]


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def directional_overlap(narrow: Iterable[str], broad: Iterable[str]) -> float:
    """Asymmetric containment (WeedsPrec-lite): fraction of `narrow` found in `broad`.

    Prevents umbrella terms ("notes", "guide", "framework") inside a huge paste
    from looking equally close to every goal or shelf.
    """
    n_set = set(narrow)
    b_set = set(broad)
    if not n_set or not b_set:
        return 0.0
    return round(len(n_set & b_set) / len(n_set), 4)


# ---------------------------------------------------------------- Long entries
@dataclass(frozen=True)
class EntryPartition:
    mode: str                         # "short" | "medium" | "long"
    live_ask: str                     # focused text for intent.py / focus.py
    reference_blocks: Tuple[str, ...] # background blocks for vidura_corpus.py
    seam_index: Optional[int]         # TextTiling valley index where live voice separated
    novelty: float                    # fraction of live_ask tokens NOT already in prior_text


def _split_blocks(text: str) -> List[str]:
    """Split on blank lines or quote fences, keeping order."""
    raw = re.split(r"\n\s*\n+", (text or "").replace("\r\n", "\n").strip())
    return [b.strip() for b in raw if b.strip()]


def _is_quoted(block: str) -> bool:
    lines = [l for l in block.splitlines() if l.strip()]
    if not lines:
        return False
    quoted_lines = sum(1 for l in lines if _QUOTE_OPEN.match(l))
    return quoted_lines >= max(1, len(lines) // 2) or block.startswith('"""') or block.startswith("```")


def _find_valley(blocks: List[str]) -> Optional[int]:
    """TextTiling-lite: find deepest lexical similarity dip between adjacent blocks."""
    if len(blocks) < 3:
        return None
    tok_sets = [set(content_tokens(b)) for b in blocks]
    sims = [_jaccard(tok_sets[i], tok_sets[i + 1]) for i in range(len(tok_sets) - 1)]
    best_i, best_depth = None, 0.0
    for i, s in enumerate(sims):
        left_peak = max(sims[:i + 1])
        right_peak = max(sims[i:])
        depth = (left_peak - s) + (right_peak - s)
        if depth > best_depth:
            best_depth = depth
            best_i = i + 1  # seam starts at block i+1
    return best_i if best_depth >= VALLEY_THRESHOLD else None


def _is_code_or_brace_only(block: str) -> bool:
    """True for trailing brace/punctuation/code stubs like '}\\n}' caught in real Gemini logs."""
    letters = re.findall(r"[a-zA-Z]{2,}", block or "")
    if len(letters) < 2:
        return True
    if not _ASK_CUE.search(block) and len(re.findall(r"[{};<>]", block)) >= max(3, len(letters) // 2):
        return True
    return False


def partition_entry(text: str, *, prior_text: str = "") -> EntryPartition:
    """Partition short, medium, or long pasted entries cleanly."""
    clean = (text or "").strip()
    toks = content_tokens(clean)
    prior_set = set(content_tokens(prior_text))

    def _nov(s: str) -> float:
        st = set(content_tokens(s))
        if not st:
            return 0.0
        return round(len(st - prior_set) / len(st), 4) if prior_set else 1.0

    if len(toks) <= SHORT_MAX_TOKENS:
        return EntryPartition("short", clean, (), None, _nov(clean))

    blocks = _split_blocks(clean)
    has_quotes = any(_is_quoted(b) for b in blocks)
    if len(toks) < LONG_MIN_TOKENS and not has_quotes:
        return EntryPartition("medium", clean, (), None, _nov(clean))

    # Separate quoted/pasted blocks from unquoted candidate live blocks
    seam = _find_valley(blocks)
    live_blocks: List[str] = []
    ref_blocks: List[str] = []
    for idx, b in enumerate(blocks):
        if _is_quoted(b):
            ref_blocks.append(b)
            continue
        if _is_code_or_brace_only(b) and not _ASK_CUE.search(b):
            ref_blocks.append(b)
            continue
        # Score unquoted block: prefer opening/closing, questions, and novel text
        edge = (idx == 0 or idx == len(blocks) - 1 or (seam is not None and idx >= seam))
        is_ask = bool(_ASK_CUE.search(b))
        b_nov = _nov(b)
        if (edge or is_ask) and b_nov >= 0.20:
            live_blocks.append(b)
        elif len(content_tokens(b)) > 30 and not is_ask:
            ref_blocks.append(b)
        else:
            live_blocks.append(b)

    if not live_blocks:
        # Prefer the last non-code/non-brace block so we never return "}\n}" as live_ask
        prose = [b for b in blocks if not _is_code_or_brace_only(b)]
        if prose:
            pick = prose[-1]
            live_blocks = [pick]
            ref_blocks = [b for b in blocks if b is not pick]
        else:
            live_blocks = [blocks[-1]]
            ref_blocks = blocks[:-1]

    live_ask = "\n\n".join(live_blocks)
    return EntryPartition("long", live_ask, tuple(ref_blocks), seam, _nov(live_ask))


# ---------------------------------------------------------------- Short queries
@dataclass(frozen=True)
class ShortQueryResult:
    query: str
    expanded_terms: Tuple[str, ...]
    winner_score: float
    abstain: bool
    reason: str


def expand_short_query(
    query: str,
    context_docs: Sequence[str],
    *,
    rejected_docs: Sequence[str] = (),
    top_k: int = 5,
    tie_margin: float = 0.10,
) -> ShortQueryResult:
    """Corpus-driven Rocchio/RM3-lite expansion for 1-3 token ambiguous queries.

    Pulls high-signal neighbor terms from matching context docs (active goal,
    lane notes, saved Vidura hits) and subtracts terms from rejected docs.
    Abstains when no context doc shares the query term or top docs tie with
    unrelated vocabularies.
    """
    q_toks = content_tokens(query)
    q_set = set(q_toks)
    if not q_set:
        return ShortQueryResult(query, (), 0.0, True, "no content tokens")

    neg_set: Set[str] = set()
    neg_tf: Counter = Counter()
    for doc in rejected_docs:
        for t in content_tokens(doc):
            if t not in q_set:
                neg_set.add(t)
                neg_tf[t] += 1

    # Gather matching positive context docs (skipping docs dominated by rejected terms)
    pos_hits: List[Counter] = []
    for doc in context_docs:
        d_toks = content_tokens(doc)
        d_set = set(d_toks)
        if not (q_set & d_set):
            continue
        other = d_set - q_set
        if other and neg_set and len(other & neg_set) / len(other) >= 0.5:
            continue
        pos_hits.append(Counter(d_toks))

    if not pos_hits:
        return ShortQueryResult(query, (), 0.0, True, "no context overlap; abstain rather than guess")

    # Check if top two matching contexts are completely disjoint (ambiguous tie)
    if len(pos_hits) == 2:
        s0 = set(pos_hits[0]) - q_set
        s1 = set(pos_hits[1]) - q_set
        if s0 and s1 and _jaccard(s0, s1) < tie_margin:
            return ShortQueryResult(
                query, (), 0.0, True,
                "two unrelated context matches tied; abstain rather than forcing one sense",
            )

    pos_tf: Counter = Counter()
    df: Counter = Counter()
    n_docs = len(pos_hits)
    for c in pos_hits:
        for t, cnt in c.items():
            if t not in q_set:
                pos_tf[t] += cnt
                df[t] += 1

    # Rocchio-lite score: positive TF-IDF minus 0.5 * negative count
    scored: List[Tuple[str, float]] = []
    for t, cnt in pos_tf.items():
        idf = math.log((n_docs + 1.0) / (df[t] + 0.5)) + 1.0
        sc = cnt * idf - 0.5 * neg_tf.get(t, 0)
        if sc > 0:
            scored.append((t, sc))

    scored.sort(key=lambda x: x[1], reverse=True)
    terms = tuple(t for t, _ in scored[:top_k])
    win = round(scored[0][1], 3) if scored else 0.0
    if not terms:
        return ShortQueryResult(query, (), 0.0, True, "context held only rejected or identical terms")
    return ShortQueryResult(query, terms, win, False, "expanded from active local context")
