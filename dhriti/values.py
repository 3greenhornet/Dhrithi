"""Whether a thing deserves the moment — five questions, asked before any word is said.

Not every step means something. Before the butler says or does anything about an incoming thing
(a search, a video, a page, a thought), it weighs five things, each answerable without guessing:

    relevance      does it serve today's focus or an open area of what is coming?
    urgency        does a near day make it needful now?
    continuity    does it continue what was already going — or does it cut it?
    consequence    what is lost by following it: a thread, a settled matter, the near day?
    availability   can it simply wait — be written down and kept for a calmer hour?

What the weighing permits, in order: silence first (free time stays free), then the promise the
person tied, then the near day, then what serves, then what continues, then the pen (park it),
then one question — and only what the person tied beforehand is ever held. Every verdict carries
its reason in plain words; no motives, no diagnosis, no shaming.

The numbers come from the caller (similarity already computed elsewhere — focus.py for the goals,
values.py never asks a model). This file only weighs and word.
"""
from __future__ import annotations

from typing import Dict, List, Optional

# what may be done about a thing, weakest to strongest
WHATS = ("let", "park", "remind", "question", "warn", "return", "protect")

# how deep a chain of one-more-thing must go before the carnival line is offered
CHAIN_STOP = 4
# minutes inside one thread before breaking it costs something
THREAD_GROWN = 10


def weigh(event: dict, context: Optional[dict] = None) -> dict:
    """event: {relevance 0-1, continuity 0-1, unfinished bool, promised_site bool, promise text,
               hops (chain depth), kind}. context: {rest bool, urgency 0-1, thread_minutes,
               site, what (the thing's own words)}.
    Returns the five answers, what to do, and why — in plain words, never a motive."""
    event = event or {}
    context = context or {}
    rel = float(event.get("relevance", 0.0) or 0.0)
    cont = float(event.get("continuity", 0.0) or 0.0)
    urg = float(context.get("urgency", 0.0) or 0.0)
    hops = int(event.get("hops", 0) or 0)
    thread = float(context.get("thread_minutes", 0.0) or 0.0)
    unfinished = bool(event.get("unfinished"))
    promised = bool(event.get("promised_site"))
    rest = bool(context.get("rest"))
    what = str(context.get("what", ""))[:60] or "this"

    # consequence: what following it would cost — a grown thread, an unfinished matter, or a near day
    consequence = max((0.6 if thread >= THREAD_GROWN and cont >= 0.5 else 0.0),
                      (0.5 if unfinished else 0.0),
                      (0.8 if urg >= 0.8 and rel < 0.5 else 0.0))
    # availability: can it wait without loss — a question can be written down; a near-day matter cannot
    availability = max(0.0, 1.0 - urg) * (0.6 if unfinished else 1.0)

    what_to_do, why = _decide(rel, cont, urg, consequence, availability, hops, promised, rest, unfinished)
    return {"relevance": rel, "urgency": urg, "continuity": cont, "consequence": round(consequence, 2),
            "availability": round(availability, 2), "what": what_to_do, "why": why,
            "manner": _manner(what_to_do, urg, hops)}


def _decide(rel, cont, urg, consequence, availability, hops, promised, rest, unfinished):
    """The ladder, in order. Silence wins unless something stands against it."""
    if promised:
        return "protect", "you tied this yourself before it opened — your own words are shown, nothing added"
    if rest and urg < 0.7 and rel < 0.6:
        return "let", "free time stays free; nothing is asked only because nothing is happening"
    if urg >= 0.8 and rel < 0.5:
        return "warn", f"a near day asks for the open areas, and {what_is(unfinished)} is not one of them"
    if rel >= 0.6:
        return "let", "it serves today's focus or an open area — no word needed"
    if cont >= 0.5:
        return "let", "it continues what was already going"
    if hops >= CHAIN_STOP and cont < 0.3:
        return "park", f"{hops} steps in a row without settling — the carnival does not close; this one can be kept for the evening"
    if unfinished and rel >= 0.4:
        return "return", "it picks up a matter that stood half-done — the thread is offered back, not forced"
    if consequence >= 0.5 and availability >= 0.5:
        return "park", "it can be written down and kept; the thread that stands here is worth more than the switch"
    if urg >= 0.4 and availability >= 0.5 and rel >= 0.25:
        return "park", "it can wait without loss — written down, one line, one glance, back to work"
    if 0.35 <= rel < 0.6 and not rest:
        return "question", "it is not clear whether this belongs to today — asked once, not guessed"
    return "let", "nothing in it stands out; not every step means something"


def may_speak(home, event: dict, context: Optional[dict] = None, now: Optional[float] = None) -> dict:
    """Unified speaking gate: combines weigh() with nudge.py's cooldown & daily silence limits
    so cooldown state lives in one place (nudges.json). Promises ("protect") always pass."""
    import time as _time
    verdict = weigh(event, context)
    if verdict["what"] in ("protect", "let"):
        return verdict
    t = _time.time() if now is None else now
    try:
        from .nudge import GAP, Nudges
        d = Nudges(home, now=lambda: t).load()
        if t < d.get("until", 0) or (d.get("log") and t - d["log"][-1]["at"] < GAP):
            return {**verdict, "what": "let", "suppressed": verdict["what"],
                    "why": "resting after an earlier word; silence stays the rule"}
    except Exception:
        pass
    return verdict


def what_is(unfinished: bool) -> str:
    return "a matter that stood half-done" if unfinished else "this"


def _manner(what_to_do: str, urg: float, hops: int) -> str:
    """Which manner the word is said in, when one is said at all."""
    if what_to_do == "protect":
        return "decisive and explanatory"
    if what_to_do == "warn":
        return "serious and attentive"
    if what_to_do == "park" and hops >= CHAIN_STOP:
        return "the carnival"
    if what_to_do in ("question", "return"):
        return "consultative"
    return "polite and quiet"


def situation_of(notice: dict) -> Dict[str, object]:
    """A commitment notice (commitments.py) becomes the situation the butler words: which kind,
    which manner, and the facts for it. The escalation is counting, not feeling: the level and
    the number of laters choose the kind."""
    level, later = notice.get("level", "quiet"), int(notice.get("later", 0))
    if level == "critical":
        kind = "deadline"
    elif level == "serious":
        kind = "postponed" if later >= 2 else "deadline"
    elif later >= 3:
        kind = "postponed"
    else:
        kind = "reminder"
    return {"kind": kind, "facts": {"what": notice.get("title", ""), "day": notice.get("day", ""),
                                    "days": notice.get("days"), "later": later,
                                    "outstanding": notice.get("outstanding", []),
                                    "high": notice.get("high", [])}}


def today_proposal(propose: dict, chosen: List[str]) -> Dict[str, object]:
    """A proposal of one or two areas for today (commitments.py propose) becomes the situation:
    consultative when two could take the day, acknowledging when one is settled."""
    pick = propose.get("pick") or []
    if len(pick) >= 2:
        return {"kind": "unclear", "facts": {"a": pick[0], "b": pick[1]}}
    if len(pick) == 1:
        return {"kind": "reminder", "facts": {"what": propose.get("commitment", ""), "day": "",
                                              "outstanding": pick, "days": None}}
    return {"kind": "done", "facts": {"area": chosen[0] if chosen else "", "outstanding": []}}
