"""It compares: what is being started with what was already tried, and what was decided before with what is being decided now.

A piece born today and an older piece about the same thing — close in meaning on this laptop, or the same name — say on the card
what that one came to: its stand, the step that decided it, and whether anything came out. Never a judgement about the person.

Also an AI's answer against its question: does it merely agree, is it shown or only claimed, was it answered. Private chats too,
because nothing leaves the laptop for this: agreement shows in its opening words, showing in code, steps or numbers, and "answered"
in content words shared with the question — a weak sign, so it is only ever said as "seems to have answered it".
"""
from __future__ import annotations

import re
from typing import Dict, List

from .observer import Observer
from .semantic import dot, from_blob, normalize
from .stands import Stands

NEAR = 0.74                    # the same closeness the sorting of pieces uses
CENTROID_SCREEN = 0.45         # fast pre-filter on piece centroids before exact vector scan
AGREE = re.compile(r"^\W*(?:that'?s?\s+(?:a\s+)?(?:great|good|excellent|perfect|wonderful|sharp)\b.{0,40}?!|"
                   r"(?:great|good|excellent|perfect|wonderful|sharp)\s+(?:question|point|observation|catch)\b|"
                   r"you'?re?\s+(?:absolutely\s+)?(?:right|correct)|you\s+(?:are|have)\s+(?:absolutely\s+)?right|"
                   r"absolutely[!,.]|exactly[!,.]|i\s+(?:completely\s+)?agree|that\s+is\s+correct|well\s+noted)", re.I)
SHOWN = re.compile(r"```|`[^`\n]{2,}`|^\s*(?:[-*\u2022]\s|\d+[.)]\s)|\b\d{2,}\b", re.M | re.I)
STOP = {"what", "when", "where", "which", "with", "that", "this", "have", "does", "your", "about", "there", "would", "could",
        "should", "explain", "tell", "give", "make", "help", "please", "thanks", "question", "answer",
        "the", "and", "for", "are", "but", "not", "you", "all", "can", "had", "her", "was", "one", "our", "out",
        "has", "his", "how", "its", "may", "new", "now", "old", "see", "two", "way", "who", "did", "get", "let",
        "put", "say", "she", "too", "use", "is", "it", "in", "to", "of", "on", "at", "by", "as", "or", "an", "be",
        "do", "go", "if", "me", "my", "no", "so", "up", "we"}


class Before:
    """What was tried and decided before, for a piece that starts again."""

    def __init__(self, observer: Observer):
        self.o = observer

    def of(self, private: bool = False, stands: Dict[str, dict] = None) -> Dict[str, List[dict]]:
        stands = stands if stands is not None else Stands(self.o).of(private)
        rows = self.o.run("SELECT x.piece, s.at, s.vec FROM placed x JOIN step s ON s.id=x.step"
                          " WHERE s.private=? AND s.vec IS NOT NULL", (int(private),))
        vecs: Dict[str, list] = {}
        first: Dict[str, float] = {}
        for r in rows:
            vecs.setdefault(r["piece"], []).append(list(from_blob(r["vec"])))
            first[r["piece"]] = min(first.get(r["piece"], r["at"]), r["at"])
        centroids: Dict[str, list] = {}
        for pid, vs in vecs.items():
            if vs:
                dim = len(vs[0])
                centroids[pid] = normalize([sum(v[i] for v in vs) / len(vs) for i in range(dim)])
        names = {p["id"]: p["name"].lower() for p in self.o.run("SELECT id, name FROM piece WHERE private=?", (int(private),))}
        out: Dict[str, List[dict]] = {}
        for piece in first:
            if stands.get(piece, {}).get("by") == "you":     # the person already knows where this one stands
                continue
            cp = centroids.get(piece)
            for other in first:
                if other == piece or first[piece] - first[other] < 86400:
                    continue
                st = stands.get(other, {})
                same_name = names.get(piece) == names.get(other)
                co = centroids.get(other)
                near = False
                if not same_name and cp is not None and co is not None and dot(cp, co) >= CENTROID_SCREEN:
                    near = any(dot(x, y) >= NEAR for x in vecs.get(piece, []) for y in vecs.get(other, []))
                if not (near or same_name) or not st:
                    continue
                decided = next((e["text"] for e in reversed(st.get("story", [])) if e["state"] == "decided"), "")
                out.setdefault(piece, []).append({"piece": other, "name": names.get(other, ""), "state": st.get("state", ""),
                                                  "at": st.get("last", 0), "decided": decided, "out": bool(st.get("out"))})
        return {k: sorted(v, key=lambda e: -e["at"])[:3] for k, v in out.items() if v}


def against(q: str, a: str, vec_sim: float = None) -> dict:
    """One AI answer against its question. Laptop only, no request.
    Optional vec_sim (cosine similarity from local embeddings) catches synonym answers
    when literal word overlap misses."""
    if not a or not a.strip():
        return {}
    ago = bool(AGREE.search(a[:160]))
    shown = bool(SHOWN.search(a[:800]))
    asked = {w for w in re.findall(r"[a-z0-9+.#]{2,}", (q or "").lower()) if w not in STOP}
    word_hit = bool(asked & set(re.findall(r"[a-z0-9+.#]{2,}", a[:800].lower())))
    sem_hit = vec_sim is not None and float(vec_sim) >= 0.62
    answered = bool(shown and not ago and (word_hit or sem_hit))
    if ago and not shown:
        word = "agrees more than it answers"
    elif ago:
        word = "agrees, and shows it"
    elif answered:
        word = "seems to have answered it, and shows it"
    elif shown:
        word = "shows something, not surely the answer"
    else:
        word = "only claimed, nothing shown"
    return {"agrees": ago, "shown": shown, "answered": answered, "said": word}
