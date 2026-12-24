"""What a message to an AI is after: to know, to get something done, to have faults found, to hear a yes, or to tell something.

Asking for a yes is normal and no fault. It is worth seeing when most of a chat is that, because the other side is a program
that agrees easily: the feeling of progress comes without any. So it is counted together with how often the answer agreed,
and only said as numbers. No mood, no character, no advice. Read on this laptop only, also for private windows.
Judge changes with tests/want_samples.py (half of it is not looked at while tuning), never on one message.
"""
from __future__ import annotations

import re
from typing import Dict, List

from .semantic import dot, normalize

KNOW, DO, FAULTS, YES, TELL = "know", "do", "faults", "yes", "tell"
SAY = {KNOW: "wants to know", DO: "wants something done", FAULTS: "wants faults or better ideas", YES: "asks for a yes", TELL: "tells something"}
EXAMPLES: Dict[str, List[str]] = {
    KNOW: ["how does a heat pump work", "what is the difference between these two", "why did the empire fall", "who played the villain in that film", "when should i water it", "what does this error mean", "is it raining there in december",
           "how long does it take to get there", "explain this to me simply", "what happens to her at the end", "how much does it cost"],
    DO: ["write a function that sorts this list", "make me a plan day by day", "translate this into french", "check the file and tell me what changed", "summarise this article", "suggest more films like that", "fix this code",
         "give me five names for it", "make it shorter", "read this page and tell me about it", "list all of them"],
    FAULTS: ["what is wrong with my plan", "where does it fall short", "tell me the weak points honestly", "what would you improve", "what did i miss", "criticise my essay", "what would you do differently", "any better ideas than mine", "find the problems in it",
             "what still needs work", "why would this fail"],
    YES: ["is my idea good", "so it has potential right", "this is not a beginner project is it", "did i do well", "it is quite an ambitious thing isn't it", "do i look serious about it", "so i am ahead of most people", "is it already good enough to show",
          "that was hard to build no", "do you think i am smart", "nobody else has thought of this right", "so it is unique then", "would people be impressed by it", "is this good work"],
    TELL: ["i remember playing it as a child and i still miss it", "i feel tired of all this", "i really liked that scene where he comes home", "today i finally finished it", "i notice that i keep doing this", "it made me think of my father",
           "sigh i did it again", "i have always liked rainy days", "i am worried about tomorrow", "honestly i just wanted to talk"],
}
# The person, or what is theirs, is what the yes is about: "is it good" about a camera is a question to know.
_RATED = re.compile(r"\b(promising|potential|ambitious|impress\w*|unique|special|genius|clever|smart|talented|serious(?:ly)?|undertaking|portfolio|good enough|good work|great work|well done|proud|ahead of|level|vibe.?coded|amateur|beginner|persistent|"
                    r"right\s*\?*$|isn'?t it|huh)", re.I)      # a "no?" alone does not count: some people end every question with it
# Asking for a yes needs a word that rates something and the form of a question. Without both, "ok", a proposal ending in "right?" and a fact
# with "huh" behind it were taken for it (2026-12-25: in 3 of 10 older chats it was claimed wrongly). Better to miss one than to claim one.
_JUDGE = re.compile(r"\b(good|great|nice|nicer|best|better than|better thought|more than|ahead|bad for|promising|potential|ambitious|impress\w*|amaz\w*|unique|original|special|genius|clever|smart|talent\w*|natural at|skill\w*|serious(?:ly)?|undertaking|portfolio|"
                    r"well done|proud|vibe.?coded|amateur|persistent|thoughtful|big thing|hard|easy|difficult|a toy|hobby|normal|typical|complicated|just a(?:nother)?)\b", re.I)
_ASKED = re.compile(r"\?|\b(right|huh|no|isn'?t it|was it|is it|honest(?:ly)?)\W*$|^\W*(so|is|are|am|do|does|did|would|was|not bad)\b", re.I)
_NOD = re.compile(r"^\W*(?:(?:ok(?:ay)?|k|yes|yeah|yep|no|sure|done|fine|thanks?|thank you|go on|go ahead|next(?: one)?|continue|got it|cool|nice+)\W*){1,4}$", re.I)
LONGEST = 45                    # words: a longer message carries more than a wish for a yes
_FAULTS = re.compile(r"\b(lack\w*|improve\w*|audit\w*|wrong|weak\w*|missing|missed|criti\w+|flaws?|faults?|problems?|better (?:ideas?|ways?)|shortcoming\w*|not address\w*|fall short|lazy|honest(?:ly)? feedback)\b", re.I)
# How an answer that agrees begins. "No, it is not a small project" agrees too, so a "no" counts when the question hoped for it.
_AGREES = re.compile(r"^\W*(yes\b|yeah|yep|absolutely|exactly|definitely|certainly|of course|totally|100|you(?:'|’)?re (?:absolutely |completely |totally )?right|that(?:'|’)?s (?:a )?(?:great|right|exactly|excellent|true|very)|you nailed|great (?:question|idea|point)|spot on|indeed|"
                     r"honestly,? .{0,40}\b(?:already|strong|impressive|good|great)|good (?:call|point)|you definitely|fair (?:call|point)|got it|i agree|agreed)", re.I)
_HOPED_NO = re.compile(r"\b(not|isn'?t|aren'?t|never|just a)\b", re.I)
ENOUGH, SHARE = 3, 0.4          # so many messages of a chat, and this part of it, before it is said at all
_vecs: Dict[str, list] = {}


def _examples(client) -> Dict[str, list]:
    if len(_vecs) != len(EXAMPLES):
        for k, t in EXAMPLES.items():
            _vecs[k] = [normalize(v) for v in client.embed(t, kind="plain")]
    return _vecs


def of(client, texts: List[str]) -> List[str]:
    """What each message is after."""
    ex, out = _examples(client), []
    for i in range(0, len(texts), 12):
        part = [" ".join(str(t or "").split())[:400] for t in texts[i:i + 12]]
        for t, v in zip(part, client.embed(part, kind="plain")):
            v, s = normalize(v), {}
            for k, vs in ex.items():
                top = sorted((dot(v, x) for x in vs), reverse=True)[:3]
                s[k] = 0.6 * top[0] + 0.25 * top[1] + 0.15 * top[2]
            if _FAULTS.search(t):
                s[FAULTS] += 0.08
            if _RATED.search(t):
                s[YES] += 0.06
            if not (_JUDGE.search(t) and _ASKED.search(t)) or len(t.split()) > LONGEST:
                s.pop(YES)
            out.append(TELL if _NOD.match(t) else max(s, key=s.get))
    return out


def agrees(question: str, answer: str) -> bool:
    a = " ".join(str(answer or "").split())
    return bool(_AGREES.match(a[:120]) or (re.match(r"^\W*no\b", a, re.I) and _HOPED_NO.search(question)))


def sum_up(units: List[dict]) -> dict:
    """units: [{"q", "a", "want"}] of one chat -> numbers, and "said" when there is something to say."""
    n, yes = len([u for u in units if u.get("want")]), [u for u in units if u.get("want") == YES]
    got = sum(agrees(u["q"], u["a"]) for u in yes)
    answered = sum(bool(u["a"]) for u in yes)
    out = {"n": n, "yes": len(yes), "agreed": got, "answered": answered, "said": ""}
    if len(yes) >= ENOUGH and len(yes) >= SHARE * n:
        out["said"] = f"{len(yes)} of {n} messages asked whether something is good or special." + (f" The answer agreed {got} of {answered} times." if answered else "")
    return out
