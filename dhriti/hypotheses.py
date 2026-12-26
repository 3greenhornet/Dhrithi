"""The hypothesis engine: rival explanations of an ambiguous situation,
adapted from the operator's ICE project (case_engine/induction.py).

What it is for. When activity moves away from a stated goal, a detector
has one story ("distracted"). This engine keeps SEVERAL live stories at
once — each fully structured, each with what supports it, what weakens it,
what it predicts, what would tell it apart from the others, and what
would falsify it:

    Field                  What it answers
    -------------------    -----------------------------------------------
    statement              what might be happening
    mechanism              how that would account for the observations
    supporting             which observations speak for it
    contradicting          which observations speak against it
    predictions            what else should show up if it is true
    discriminating_test    what separates it from its competitors
    falsification         what observation would reject or downgrade it
    assumptions            what it relies on but has not established
    provenance             where the story came from
    descriptors            relation x mechanism — the coordinates of the
                           quality-diversity archive

Pipeline (ICE's generate -> diversify -> critique -> tournament, all
DETERMINISTIC here — no model calls, nothing leaves the laptop):

    1. GENERATE    six candidate classes are instantiated, always,
                   including the contrarian one ("Dhriti may be misreading
                   this"), because a single confident story is exactly
                   the false-positive disease.
    2. DIVERSIFY   a MAP-Elites-lite archive keeps the best candidate per
                   (relation x mechanism) cell, so one popular story
                   cannot crowd out every alternative.
    3. CRITIQUE    unsupported assumptions and unexplained observations
                   are recorded on each candidate.
    4. TOURNAMENT  candidates ordered by coverage, support, testability
                   (ICE's deterministic ordering).
    5. PERSIST     confidence deliberately LOW (0.3) at birth: a story
                   earns belief through its predictions coming true, not
                   through being plausible.

The six classes (the operator's own table, held apart from each other):
    task_continuity      the activity IS the work, under another name
    related_exploration  a deliberately chosen relevant side-line
    intentional_leisure  a deliberate break, taken on purpose
    recommendation_driven a chain of recommendations displaced the work
    context_interruption interrupted; the person means to return
    observation_error    the contrarian: Dhriti misread the situation
                         (and so: no intervention is warranted)

Nothing here blocks, hides or nags. It reasons; a separate mechanism,
inside the operator's authorised boundaries, decides. Unknown must not
mean off-focus, and off-focus must not mean harmful.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

_LOCK = threading.RLock()
_BORN = 0.3          # ICE: new explanations start at low confidence
_CAP = 0.9           # a prediction coming true raises confidence, capped
_FLOOR = 0.15        # a falsification floors it, never deletes the story
_CONFIRM = 0.1       # what one confirmed prediction is worth

_WORD = re.compile(r"[a-z0-9]+")

_STOP = {
    "the", "a", "an", "and", "or", "but", "if", "then", "of", "to", "in",
    "on", "for", "with", "at", "by", "from", "as", "is", "are", "was",
    "were", "be", "been", "it", "its", "this", "that", "these", "those",
    "not", "no", "do", "does", "did", "i", "you", "we", "they", "he",
    "she", "them", "there", "here", "what", "which", "who", "when",
    "where", "why", "how", "all", "any", "some", "so", "than", "too",
    "very", "can", "will", "just", "should", "now", "again", "back",
    "into", "about", "over", "under",
}


def _tokens(text: str) -> set:
    return {t for t in _WORD.findall((text or "").lower())
            if len(t) > 2 and t not in _STOP}


_NEGATION_WORDS = frozenset({"not", "no", "never", "without", "non", "wasnt", "isnt", "didnt", "dont", "arent", "werent"})


def _has_phrase(text: str, phrase: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text))


def _match_polarity(text: str, phrase: str) -> str:
    """Return 'none', 'for', or 'negated' (adapted from ICE causal.py ACH polarity check)."""
    m = re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text)
    if not m:
        return "none"
    prefix_tokens = _WORD.findall(text[max(0, m.start() - 32):m.start()].replace("'", ""))[-3:]
    if any(tok in _NEGATION_WORDS for tok in prefix_tokens):
        return "negated"
    return "for"


def _overlap(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


# ---------------------------------------------------------------- templates

# how an observation speaks for a class: words that support it, and words
# that contradict it. Deliberately small, deliberately readable — the
# grounding vocabulary stays open to inspection, not hidden in a model.
_CANDIDATES: List[dict] = [
    {
        "key": "task_continuity",
        "statement": "The activity is actually part of the work — a different form of the same goal",
        "mechanism": "Work is not only reading or typing: looking something up, comparing tools or watching a walkthrough of the same subject is the work continuing under another name",
        "relation": "on_task", "mechanism_class": "deliberate_search",
        "support": ("research", "looked up", "searched", "documentation", "docs", "tutorial",
                    "reading", "reference", "prerequisite", "walkthrough", "example", "how to", "setup"),
        "contradict": ("unrelated", "off focus", "not about", "different subject"),
        "predictions": [
            "The activity's title or subject names the goal or a part of it",
            "When it ends, the person returns to the original task",
            "The person's own mark (a correction or a note) names it as on-focus",
        ],
        "discriminating_test": "Compare the activity's subject with the goal's words and the operator's own marks",
        "falsification": "The person marks the activity off-focus, and its subject shares nothing with the goal",
        "assumptions": ["The goal's own words describe what counts as working on it"],
    },
    {
        "key": "related_exploration",
        "statement": "A deliberately chosen side-line, related to the work",
        "mechanism": "The person followed a thread they chose themselves — adjacent material, a different angle on the same preparation",
        "relation": "adjacent", "mechanism_class": "deliberate_search",
        "support": ("related", "similar", "also about", "channel", "creator", "series",
                    "part two", "next in", "same topic", "deeper"),
        "contradict": ("random", "nothing to do", "unrelated"),
        "predictions": [
            "The activity stays near the goal's subject even when it does not name it",
            "The chain of activity returns toward the goal within the same sitting",
        ],
        "discriminating_test": "Check whether the later activity was reached by search or by a deliberate choice, and whether its subject neighbours the goal",
        "falsification": "Every step after the first moves further from the goal, and each was offered, not chosen",
        "assumptions": ["Nearness of subject can be measured at all"],
    },
    {
        "key": "intentional_leisure",
        "statement": "A deliberate break — the person chose to step away for a while",
        "mechanism": "People take breaks on purpose; the break was selected directly, not reached by drift, and the operator's own rules allow leisure windows",
        "relation": "intentional_alternative", "mechanism_class": "deliberate_choice",
        "support": ("break", "rest", "pause", "relax", "watched from saved", "vidura",
                    "playlist", "music", "liked", "entertainment", "leisure", "decompress"),
        "contradict": ("autoplay", "recommendation", "suggested", "drifted"),
        "predictions": [
            "The activity is one the person saved or liked before (a chosen thing, not a offered one)",
            "The break has a visible boundary: it ends and the work resumes",
            "No new distraction chain grows out of it",
        ],
        "discriminating_test": "Was the item chosen from the person's own saved collection, and does the session end without a chain?",
        "falsification": "The activity was reached by autoplay or a suggestion, or one break follows another without end",
        "assumptions": ["A chosen break and a drifted one can be told apart by how the activity was reached"],
    },
    {
        "key": "recommendation_driven",
        "statement": "A chain of recommendations displaced the original activity",
        "mechanism": "One video or post led to the next through offered links and autoplay; the person did not search for the later material",
        "relation": "unrelated", "mechanism_class": "recommendation_chain",
        "support": ("recommend", "suggested", "autoplay", "up next", "home feed",
                    "sidebar", "trending", "for you", "offered", "chain"),
        "contradict": ("searched", "looked up", "chose", "saved"),
        "predictions": [
            "The next activity arrives from an offered link, not a search box",
            "Subjects drift further from the goal as the chain grows",
            "The session ends by exhaustion, not by a decision",
        ],
        "discriminating_test": "Compare the navigation source of each step: search box vs offered link",
        "falsification": "The person searched for each later subject themselves",
        "assumptions": ["The navigation source of each step is observable"],
    },
    {
        "key": "context_interruption",
        "statement": "Interrupted — something pulled the person away, and they are likely to return",
        "mechanism": "A message, a call, a doorbell, a stray thought parked for later; the original task was left open, not abandoned",
        "relation": "uncertain", "mechanism_class": "interruption",
        "support": ("switched", "interrupted", "message", "notification", "phone",
                    "quick", "came back", "resumed", "open", "unfinished"),
        "contradict": ("completed the work", "closed the task", "finished"),
        "predictions": [
            "The original task is still open and returns within the day",
            "The interrupting activity is short and its subject is not a competing interest",
        ],
        "discriminating_test": "Watch whether the original task is resumed after the interruption",
        "falsification": "The original task stays untouched for days while this pattern repeats",
        "assumptions": ["Returning is observable"],
    },
    {
        "key": "observation_error",
        "statement": "Dhriti may be misreading the situation (no intervention is warranted)",
        "mechanism": "A mis-classified page, a title that reads unlike its subject, a missing signal: the observation itself may be wrong, and the confident detector is the failure mode",
        "relation": "uncertain", "mechanism_class": "measurement",
        "support": ("unsure", "unclear", "score", "guessed", "not read yet", "private",
                    "empty", "short", "unknown"),
        "contradict": ("operator confirmed", "marked", "corrected", "clear"),
        "predictions": [
            "Independent signals (the operator's marks, a correction) disagree with the reading",
            "The same page judged twice gets two different verdicts",
            "Given the choice, the operator overrules the reading",
        ],
        "discriminating_test": "Re-measure through a different path: ask, or watch what the operator actually does with it",
        "falsification": "Every independent signal agrees with the original reading",
        "assumptions": ["Some independent signal exists to disagree"],
    },
]

# ICE's Key Assumptions Check: the contrarian is always retained.
_CONTRARIAN = "observation_error"


class Hypotheses:
    """Situation-level rival explanations, persisted as JSON in the home
    directory (the same convention as patterns.json). One situation per
    (goal, day); observations accumulate; stories earn belief only
    through their predictions."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self.file = self.home / "hypotheses.json"

    # ------------------------------------------------------------- the store
    def load(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("situations"), dict) else {"situations": {}}
        except (OSError, ValueError):
            return {"situations": {}}

    def _save(self, d: dict) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    @staticmethod
    def _key(goal: str, day: Optional[str] = None) -> str:
        norm_goal = " ".join(str(goal or "").lower().split())[:120] or "(no goal)"
        d = day if day else time.strftime("%Y-%m-%d", time.localtime())
        return f"{d}::{norm_goal}"

    # ------------------------------------------------------------- generate
    def _candidates(self, observations: List[dict]) -> List[dict]:
        """Instantiate every class, grounded in THIS situation's
        observations: each observation speaks for a class when its words
        match the class's support vocabulary, against it on a contradict
        match. ICE's grounding rule, in the open."""
        out = []
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for tpl in _CANDIDATES:
            supporting, contradicting = [], []
            strong_sup = strong_con = 0
            for o in observations:
                text = (o.get("text") or "").lower()
                m = o.get("meta") or {}
                sup = con = False
                is_strong_sup = is_strong_con = False
                if any(_has_phrase(text, w) for w in tpl["contradict"]):
                    con = True
                for w in tpl["support"]:
                    pol = _match_polarity(text, w)
                    if pol == "negated":
                        con = True
                    elif pol == "for":
                        sup = True
                # Structured provenance from Observer/extension is strong evidence (ACH 'S'/'C')
                if tpl["key"] == "recommendation_driven":
                    if m.get("from_offered") or m.get("origin") in ("offered", "autoplay", "recommendation"):
                        sup = is_strong_sup = True
                    elif m.get("from_search") or m.get("in_vidura") or m.get("origin") in ("search", "vidura"):
                        con = is_strong_con = True
                elif tpl["key"] == "intentional_leisure":
                    if m.get("in_vidura") or m.get("origin") == "vidura":
                        sup = is_strong_sup = True
                    elif m.get("from_offered") or m.get("origin") in ("offered", "autoplay", "recommendation"):
                        con = is_strong_con = True
                elif tpl["key"] == "task_continuity":
                    if m.get("returned_to_goal") or (m.get("topic_sim") is not None and float(m["topic_sim"]) >= 0.55):
                        sup = is_strong_sup = True
                elif tpl["key"] == "related_exploration":
                    if m.get("from_search") and m.get("topic_sim") is not None and 0.35 <= float(m["topic_sim"]) < 0.55:
                        sup = is_strong_sup = True
                elif tpl["key"] == "context_interruption":
                    if m.get("returned_to_goal"):
                        sup = is_strong_sup = True
                if con:
                    contradicting.append((o.get("text") or "")[:160])
                    if is_strong_con:
                        strong_con += 1
                elif sup:
                    supporting.append((o.get("text") or "")[:160])
                    if is_strong_sup:
                        strong_sup += 1
            cand = {
                "key": tpl["key"],
                "statement": tpl["statement"],
                "mechanism": tpl["mechanism"],
                "supporting": supporting,
                "contradicting": contradicting,
                "strong_support": strong_sup,
                "strong_conflict": strong_con,
                "predictions": [{"statement": p, "status": "open"} for p in tpl["predictions"]],
                "discriminating_test": tpl["discriminating_test"],
                "falsification": tpl["falsification"],
                "assumptions": list(tpl["assumptions"]),
                "provenance": "dhriti_induction (from ICE case_engine/induction.py, adapted)",
                "descriptors": {"relation": tpl["relation"], "mechanism": tpl["mechanism_class"]},
                "confidence": _BORN,
                "falsified": False,
                "born": now,
            }
            self._score(cand)
            out.append(cand)
        return out

    # --------------------------------------------------------------- scoring
    @staticmethod
    def _score(cand: dict) -> float:
        """Coverage - conflict + testability (ICE compute_score), with the
        breakdown kept on the candidate: silent scoring is forbidden."""
        support, conflict = len(cand["supporting"]), len(cand["contradicting"])
        # Strong provenance evidence ('S'/'C' from ACH) counts 2x weak text keyword hits ('s'/'c')
        s_sup = cand.get("strong_support", 0)
        s_con = cand.get("strong_conflict", 0)
        w_support = support + s_sup
        w_conflict = conflict + s_con
        total = w_support + w_conflict
        coverage = (w_support / total) if total else 0.5
        testability = ((0.4 if cand["predictions"] else 0.0)
                       + (0.3 if cand["discriminating_test"] else 0.0)
                       + (0.3 if cand["falsification"] else 0.0))
        support_bonus = min(1.0, w_support / 5.0)
        raw = 0.5 * coverage + 0.3 * support_bonus + 0.2 * testability
        cand["score_factors"] = {"coverage": round(coverage, 3), "support_count": support,
                                "conflict_count": conflict, "strong_support": s_sup,
                                "strong_conflict": s_con, "support_bonus": round(support_bonus, 3),
                                "testability": round(testability, 3)}
        cand["score"] = round(max(0.0, min(1.0, raw)), 4)
        return cand["score"]

    # -------------------------------------------------------------- pipeline
    def _diversify(self, cands: List[dict]) -> List[dict]:
        """MAP-Elites lite (ICE quality_diversity_select): the best
        candidate per (relation x mechanism) cell. The contrarian keeps
        its own cell, so the archive ALWAYS holds a competing story."""
        cells: Dict[tuple, List[dict]] = {}
        for c in cands:
            key = (c["descriptors"]["relation"], c["descriptors"]["mechanism"])
            cells.setdefault(key, []).append(c)
        out = []
        for key in sorted(cells):
            cell = sorted(cells[key], key=lambda c: (-c["score"], c["key"] == _CONTRARIAN))
            out.extend(cell[:1])
        return out

    @staticmethod
    def _critique(cand: dict, observations: List[dict]) -> dict:
        """The offline critic (ICE _deterministic_critique): unsupported
        assumptions and unexplained observations, recorded, not acted on."""
        texts = [o.get("text") or "" for o in observations]
        explained = set(cand["supporting"])
        unexplained = [t[:120] for t in texts if t[:160] not in explained][:5]
        return {
            "unsupported_assumptions": [
                a for a in cand["assumptions"]
                if not any(_tokens(a) & _tokens(t) for t in texts)
            ],
            "evidence_conflicts": list(cand["contradicting"][:3]),
            "unexplained_observations": unexplained,
        }

    @staticmethod
    def _tournament(cands: List[dict]) -> List[dict]:
        """ICE's deterministic ordering: score, support, then
        testability. The contrarian is kept regardless of its rank."""
        return sorted(cands, key=lambda c: (-c["score"],
                                            -len(c["supporting"]),
                                            -len(c["predictions"]),
                                            c["key"] == _CONTRARIAN))

    def explain(self, goal: str, observations: List[dict]) -> List[dict]:
        """The whole pipeline for a fresh set of observations. Returns the
        archived, critiqued, ordered candidates."""
        cands = self._candidates(observations)
        cands = self._diversify(cands)
        obs_tokens = [_tokens(t.get("text") or "") for t in observations]
        for c in cands:
            c["critique"] = self._critique(c, observations)
        return self._tournament(cands)

    # -------------------------------------------------------------- observe
    @staticmethod
    def _verify_signal(cand_key: str, text: str, meta: dict) -> Optional[str]:
        """Typed behavioral verification using structured observation metadata.
        Returns 'confirmed', 'falsified', or None (still open)."""
        if not meta:
            return None
        prov = str(meta.get("provenance") or meta.get("origin") or "").lower()
        ret = meta.get("returned_to_goal")
        same_b = meta.get("same_branch")
        in_v = bool(meta.get("in_vidura"))
        stance = str(meta.get("stance") or "")
        goal_sim = meta.get("goal_sim")
        local_sim = meta.get("local_sim")
        dwell = meta.get("dwell_s")

        if cand_key == "task_continuity":
            if ret is True or (same_b is True and isinstance(goal_sim, (int, float)) and goal_sim >= 0.55):
                return "confirmed"
            if stance == "participant_study" or stance == "building_concrete":
                return "confirmed"
            if prov in ("autoplay", "offered") and ret is False:
                return "falsified"
        elif cand_key == "related_exploration":
            if isinstance(local_sim, (int, float)) and local_sim >= 0.5 and prov in ("search", "direct", "vidura"):
                return "confirmed"
            if prov == "autoplay" and isinstance(goal_sim, (int, float)) and goal_sim < 0.2:
                return "falsified"
        elif cand_key == "intentional_leisure":
            if prov in ("direct", "vidura") and isinstance(dwell, (int, float)) and dwell >= 120:
                return "confirmed"
            if prov == "autoplay" and isinstance(dwell, (int, float)) and dwell < 30:
                return "falsified"
        elif cand_key == "recommendation_driven":
            if prov in ("autoplay", "offered") and ret is False:
                return "confirmed"
            if ret is True or in_v:
                return "falsified"
        elif cand_key == "context_interruption":
            if ret is True:
                return "confirmed"
            if isinstance(dwell, (int, float)) and dwell >= 900 and ret is False:
                return "falsified"
        elif cand_key == "observation_error":
            if meta.get("user_rejected") is True or meta.get("mark_wrong") is True:
                return "confirmed"
        return None

    def observe(self, goal: str, text: str, witness: str = "", meta: Optional[dict] = None, day: Optional[str] = None) -> dict:
        """A new observation for a (goal, day) situation. One source is one
        witness: the same words from the same witness count once. Structured
        meta signals confirm/falsify hypotheses reliably; token overlap is
        kept only as a strict fallback (3+ tokens, >=0.72 overlap)."""
        with _LOCK:
            d = self.load()
            key = self._key(goal, day=day)
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            sit = d["situations"].get(key) or {
                "goal": str(goal or "")[:200], "day": key.split("::", 1)[0], "created": now,
                "observations": [], "candidates": []}
            wit = witness or f"obs:{len(sit['observations']) + 1}"
            if any(o.get("witness") == wit and (o.get("text") or "").strip() == str(text).strip()
                   for o in sit["observations"]):
                return sit
            entry = {"text": str(text)[:300], "witness": wit, "at": now}
            if meta:
                entry["meta"] = dict(meta)
            sit["observations"].append(entry)
            if len(sit["observations"]) > 60:
                sit["observations"] = sit["observations"][-60:]
            observations = sit["observations"]

            fresh = {c["key"]: c for c in self.explain(goal, observations)}
            for old in sit.get("candidates") or []:
                if old["key"] in fresh:
                    fresh[old["key"]]["confidence"] = old.get("confidence", _BORN)
                    fresh[old["key"]]["falsified"] = old.get("falsified", False)
                    fresh[old["key"]]["born"] = old.get("born", fresh[old["key"]]["born"])
                    for p_old in old.get("predictions", []):
                        for p_new in fresh[old["key"]]["predictions"]:
                            if p_new["statement"] == p_old["statement"]:
                                p_new["status"] = p_old.get("status", "open")

            # Resolve predictions via typed behavioral signals first; strict token fallback only without meta
            o_toks = _tokens(text)
            for cand in fresh.values():
                verdict = self._verify_signal(cand["key"], text, meta or {})
                if verdict == "confirmed":
                    open_p = next((p for p in cand["predictions"] if p["status"] == "open"), None)
                    if open_p:
                        open_p["status"] = "confirmed"
                    cand["confidence"] = min(_CAP, cand.get("confidence", _BORN) + _CONFIRM)
                elif verdict == "falsified":
                    cand["falsified"] = True
                    cand["confidence"] = _FLOOR
                elif not meta:
                    for p in cand["predictions"]:
                        p_toks = _tokens(p["statement"])
                        if p["status"] == "open" and len(o_toks & p_toks) >= 3 and _overlap(o_toks, p_toks) >= 0.72:
                            p["status"] = "confirmed"
                            cand["confidence"] = min(_CAP, cand.get("confidence", _BORN) + _CONFIRM)
                    if len(o_toks & _tokens(cand["falsification"])) >= 3 and _overlap(o_toks, _tokens(cand["falsification"])) >= 0.75:
                        cand["falsified"] = True
                        cand["confidence"] = _FLOOR
                self._score(cand)

            # re-critique with the full observation set, then order
            for cand in fresh.values():
                cand["critique"] = self._critique(cand, observations)
            sit["candidates"] = self._tournament(list(fresh.values()))
            sit["updated"] = now
            d["situations"][key] = sit
            self._save(d)
            return sit

    # ---------------------------------------------------------------- pages
    def page(self, goal: Optional[str] = None) -> dict:
        """The situations with their leading live candidates — what Dhriti
        currently believes MIGHT be happening, with its counts. The
        contrarian is always listed (it is never crowded out)."""
        with _LOCK:
            d = self.load()
        keys = [self._key(goal)] if goal else list(d["situations"])
        out = []
        for k in keys:
            sit = d["situations"].get(k)
            if not sit:
                continue
            live = [c for c in sit["candidates"] if not c.get("falsified")]
            contrarian = next((c for c in live if c["key"] == _CONTRARIAN), None)
            leading = live[0] if live else None
            out.append({
                "goal": sit.get("goal"),
                "day": sit.get("day") or (k.split("::", 1)[0] if "::" in k else ""),
                "observations": len(sit.get("observations", [])),
                "updated": sit.get("updated"),
                "leading": ({k2: leading[k2] for k2 in
                             ("key", "statement", "mechanism", "confidence", "score",
                              "supporting", "contradicting", "predictions",
                              "assumptions", "discriminating_test", "falsification",
                              "critique", "descriptors") if k2 in leading}
                            if leading else None),
                "contrarian": ({k2: contrarian[k2] for k2 in
                                ("key", "statement", "confidence", "predictions", "discriminating_test")
                                if k2 in contrarian}
                               if contrarian else None),
                "candidates": [{k2: c[k2] for k2 in
                               ("key", "statement", "confidence", "score", "falsified",
                                "descriptors", "supporting", "contradicting",
                                "predictions", "assumptions", "discriminating_test", "falsification")
                                if k2 in c}
                               for c in live],
            })
        return {"situations": out}
