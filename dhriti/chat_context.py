"""An AI chat read as a conversation: does the new question go on from it, or away?

The extension sends what stands on the page: the chat's first exchange and the
last four (question and answer). They are compared here, on this laptop, held in
memory for the comparison and never stored; only the names of their topics are kept.

Measured on 40 sample questions in five chats (2026-12-24, bge-base): the closest of
the last exchanges, question and answer together, tells "goes on" from "goes away"
in 39; the earlier questions alone in 36, the last exchange alone in 35.
"""
from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from typing import List, Optional

from .semantic import dot, normalize

NEAR = 0.47             # highest "away" 0.45, lowest "goes on" but one 0.49
KEEP = 4
# "explain that again" points at the chat itself; "why do parrots talk" does not
POINTS_BACK = re.compile(r"\b(it|its|this|that|these|those|above|again|they|them|he|she|same|previous|earlier)\b", re.I)
BARE = re.compile(r"^\W*(yes|no|ok|okay|sure|why|how|how so|more|continue|go on|next|simpler|shorter|longer|thanks|thank you|and|an? example|examples?)\b[\w\s]{0,12}\W*$", re.I)
_vecs: "OrderedDict[str, list]" = OrderedDict()


def _embed(client, texts: List[str]) -> List[list]:
    keys = [hashlib.sha256(t.encode()).hexdigest() for t in texts]
    new = [(k, t) for k, t in dict(zip(keys, texts)).items() if k not in _vecs]
    if new:
        for (k, _), v in zip(new, client.embed([t for _, t in new], kind="plain")):
            _vecs[k] = normalize(v)
    out = [_vecs[k] for k in keys]
    for k in keys:
        _vecs.move_to_end(k)
    while len(_vecs) > 400:
        _vecs.popitem(last=False)
    return out


def exchanges(raw) -> List[str]:
    out = []
    for x in raw if isinstance(raw, list) else []:
        if isinstance(x, dict):
            t = " ".join(f"{str(x.get('q') or '')[:300]} {str(x.get('a') or '')[:700]}".split())
            if len(t) >= 3:
                out.append(t)
    return out[-KEEP:]


def read(client, text: str, context, vec=None) -> Optional[dict]:
    """{"rel": on | away | back, "turns": exchanges compared, "vecs": theirs, "first": vector of the start}; None: nothing to compare."""
    context = context if isinstance(context, dict) else {}
    last, first = exchanges(context.get("last")), exchanges([context.get("first")])
    if not last:
        return None
    vecs = _embed(client, last + first)
    v, near = vec or _embed(client, [text])[0], vecs[:len(last)]
    start = vecs[-1] if first else near[0]
    words = len(text.split())
    points_back = bool(BARE.match(text)) or (words <= 12 and bool(POINTS_BACK.search(text)))
    score = max(dot(v, x) for x in near)
    if score >= NEAR or points_back:
        # the last two answers were somewhere else and this question is not about them: a return
        off = len(near) >= 2 and max(dot(start, x) for x in near[-2:]) < NEAR and max(dot(v, x) for x in near[-2:]) < NEAR
        rel = "back" if off and not points_back and dot(v, start) >= NEAR else "on"
    else:
        rel = "back" if dot(v, start) >= NEAR else "away"
    return {"rel": rel, "score": round(score, 3), "turns": len(last), "vecs": near, "first": start}
