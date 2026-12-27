"""What led to what: for each step of a day (a search, a question, a video, a page) the step it came from, or none.

It starts empty and knows nobody. What it goes by, strongest first:
  a word of the person   set by hand, never overwritten
  a fact                 a click, or the words stood on a page that was open (dhriti/ideas.py)
  one chat               messages of the same AI chat pull towards each other, without the minutes between them counting
  a weighing             every recent step is a candidate and "none of them" is one too; the shares add up to 1
  the world              only where the weighing is not clear: a name of one stands in the article about the other (dhriti/knowledge.py)

"None" is an answer, not a failure: the step is new and a line of thought starts there. Why it came up is not
guessed and not asked. Something is only stated when it is well ahead of the next best; else it is a "maybe".
Private steps and ordinary ones never see each other. No online model.
"""
from __future__ import annotations

import math
import re
from collections import Counter, deque
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Dict, List, Optional

from .ideas import STOP, norm
from .semantic import dot

LAST, OLDER = 40, 5         # candidates: the last steps, and older ones that share a rare name
HOLDS = 0.4                 # a name in common wears off with time this much less than a mood does
ASKED = 3                   # the encyclopedia is asked about so many of the likeliest steps
WAITS = 6 * 3600            # so long a step that fitted nowhere waits for one that explains it
PLAIN, SURE_TIE = 0.45, 7.0 # joined by a name in common, or by the encyclopedia, beyond doubt
SITTING = 3 * 3600          # what only the world joins belongs to one sitting: weeks apart it is chance
SPEAK = 5                   # so many steps of a line speak for it: a long line does not win by its length
STATE, LEAD = 0.6, 0.25     # stated from this share on, and this far ahead of the second
TYPED = ("search", "ask", "chat")
ASKS = re.compile(r"^\W*(who|what|whats|when|where|why|how|which|is|are|was|were|does|do|did|can|could|will|would|should|has|have|tell me|explain)\b|\?", re.I)
# Set once on 112 steps whose origin a reader had named (scripts/replay_observer.py), the same for everybody; judged on 119 others.
WEIGHTS: Dict[str, float] = {"none": 2.4, "seen": 3.0, "same": 4.0, "name": 3.0, "near": 6.0, "stands_out": 1.0, "asks": 0.3, "before": 2.0, "minutes": -0.7, "surface": 0.2, "music": -2.0, "apart": -0.3, "chat": 3.5}


def words(text: str) -> List[str]:
    out = []
    for w in norm(text).split()[:60]:
        if w not in STOP and (len(w) > 2 or not w.isascii()):
            out.append(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w)
    return list(dict.fromkeys(out))


@lru_cache(200_000)
def alike(a: str, b: str) -> float:
    """1 for the same word, a little less for one that was misspelled, 0 for another."""
    if a == b:
        return 1.0
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 2 or a[0] != b[0] or a.isdigit() or b.isdigit():
        return 0.0
    r = SequenceMatcher(None, a, b, autojunk=False).ratio()
    return r if r >= 0.8 else 0.0


# Universal title/platform boilerplate that falsely joins unrelated videos or pages (e.g. two movie "Official Teaser" trailers).
_TITLE_NOISE = {
    "official", "trailer", "teaser", "netflix", "prime", "video", "india",
    "github", "recap", "breakdown", "clip", "scene", "full", "fight",
    "explained", "edit", "shorts", "version", "part", "episode", "season",
    "hd", "4k", "hindi", "telugu", "tamil", "english",
}


class Links:
    def __init__(self, weights: Optional[dict] = None, know=None):
        self.w = {**WEIGHTS, **(weights or {})}
        self.know = know                    # knowledge.Knowledge, or None
        self.steps: Dict[str, dict] = {}
        self.order: Dict[bool, deque] = {False: deque(maxlen=LAST), True: deque(maxlen=LAST)}
        self.of_word: Dict[bool, Dict[str, list]] = {False: {}, True: {}}
        self.n: Counter = Counter()         # how many steps were seen, apart for private ones
        self.site: Dict[str, Counter] = {}      # what a site writes on its pages; "" counts the pages

    # -------------------------------------------------------- what two steps have in common
    def rare(self, w: str, private: bool) -> float:
        """How much a word says: one that turns up all the time says little. 200 steps are assumed at the start."""
        return math.log((self.n[private] + 200) / (len(self.of_word[private].get(w, ())) + 1))

    def common(self, a: dict, b: dict) -> tuple:
        """(share of the rarer half that both have, the words)."""
        got, sa = [], sum(self.rare(w, a["private"]) for w in a["words"])
        sb = sum(self.rare(w, a["private"]) for w in b["words"])
        s = 0.0
        for w in b["words"]:
            best = max(((alike(w, v), v) for v in a["words"]), default=(0.0, ""))
            if best[0]:
                r = best[0] * self.rare(w, a["private"])
                s += r
                got.append((r, w))
        return (min(1.0, s / max(8.0, min(sa, sb))) if s else 0.0), [w for _, w in sorted(got, reverse=True)]

    def compare(self, old: dict, new: dict, mean: float, place: int) -> dict:
        share, both = self.common(old, new)
        near = dot(old["vec"], new["vec"]) if old.get("vec") is not None and new.get("vec") is not None else None
        chat = bool(new.get("chat")) and new.get("chat") == old.get("chat")         # said in the same AI chat: time between does not part them
        mins = 0.0 if chat else max(0.0, (new["at"] - old["last"]) / 60)
        f = {"seen": float(old["id"] in new.get("saw", ())), "same": float(old["text"].lower() == new["text"].lower()), "name": share,
             "near": max(0.0, near - 0.5) * 2 if near is not None else 0.0, "stands_out": max(0.0, near - mean) * 4 if near is not None else 0.0,
             "asks": float(bool(ASKS.search(new["text"])) and share > 0), "before": float(place == 0), "minutes": math.log1p(mins) * (1 - HOLDS * share),
             "surface": float(old["surface"] == new["surface"]), "music": float((old["kind"] == "music") != (new["kind"] == "music")), "apart": float(mins > 30), "chat": float(chat)}
        return {"f": f, "words": both, "near": near}

    def candidates(self, s: dict) -> list:
        last = [self.steps[i] for i in reversed(self.order[s["private"]]) if i in self.steps]
        have, older = {x["id"] for x in last}, Counter()
        for w in s["words"]:
            ids = self.of_word[s["private"]].get(w, [])
            if len(ids) <= 25:
                for i in ids:
                    if i not in have:
                        older[i] += self.rare(w, s["private"])
        for i in s.get("saw", ()):
            if i in self.steps and i not in have and self.steps[i]["private"] == s["private"]:
                older[i] += 99
        return last + [self.steps[i] for i, v in older.most_common(OLDER) if v >= 4]

    def shares(self, s: dict) -> list:
        """[(share, candidate or None, comparison)], largest first."""
        cs = self.candidates(s)
        sims = [dot(c["vec"], s["vec"]) for c in cs if c.get("vec") is not None] if s.get("vec") is not None else []
        mean = sum(sims) / len(sims) if sims else 0.55
        got = []
        for k, c in enumerate(cs):
            m = self.compare(c, s, mean, k)
            got.append((sum(self.w.get(n, 0.0) * v for n, v in m["f"].items()), c, m))
        got.append((self.w["none"], None, None))
        top = max(x[0] for x in got)
        total = sum(math.exp(x[0] - top) for x in got)
        return sorted(((math.exp(x[0] - top) / total, x[1], x[2]) for x in got), key=lambda x: -x[0])

    @staticmethod
    def weigh(got: list) -> dict:
        """First the line, then the step in it: ten steps of one line are one answer, not ten small ones."""
        of: Dict[str, float] = {}
        seen: Counter = Counter()
        for p, c, _ in got:                     # largest first
            k = c["line"] if c else ""
            seen[k] += 1
            if seen[k] <= SPEAK:
                of[k] = of.get(k, 0.0) + p
        total = sum(of.values())
        of = {k: v / total for k, v in of.items()}
        first = max(of, key=of.get)
        second = max((v for k, v in of.items() if k != first), default=0.0)
        parent = next((c["id"] for _, c, _ in got if c and c["line"] == first), "") if first else ""
        return {"parent": parent, "share": round(of[first], 3), "sure": "clear" if of[first] >= STATE and of[first] - second >= LEAD else "maybe"}

    # -------------------------------------------------------- reading a step
    def prepare(self, s: dict) -> dict:
        ws, sign = words(s["text"]), self.site.get(s.get("surface", ""), {})
        if s["kind"] in ("page", "video", "music"):
            cleaned = [w for w in ws if w not in _TITLE_NOISE]
            if cleaned:
                ws = cleaned
            if sign.get("", 0) >= 5:
                site_clean = [w for w in ws if sign.get(w, 0) < 0.4 * sign[""]]         # its name and its menu say nothing about the page
                if site_clean:
                    ws = site_clean
        return {"private": False, "surface": "", "saw": (), "vec": None, **s, "last": s.get("last") or s["at"], "words": ws}

    def read(self, step: dict) -> dict:
        """One new step: where it came from. Takes it in for the ones that follow."""
        s = self.prepare(step)
        hand, fact = step.get("hand"), step.get("led") if step.get("led") in self.steps else ""
        if hand is not None:
            out = {"parent": hand if hand in self.steps else "", "share": 1.0, "sure": "you"}
        elif fact and self.steps[fact]["private"] == s["private"]:
            out = {"parent": fact, "share": 1.0, "sure": "fact"}
        else:
            got = self.shares(s)
            out = self.weigh(got)
            out["other"] = [c["id"] for _, c, _ in got if c and c["line"] != (self.steps[out["parent"]]["line"] if out["parent"] else "")][:1] if out["sure"] == "maybe" else []
            if self.know and (out["sure"] == "maybe" or not out["parent"]):
                out = self.world(s, got) or out
        parent = self.steps.get(out["parent"])
        now = next((self.steps[i] for i in reversed(self.order[s["private"]]) if i in self.steps and (self.steps[i]["kind"] == "music") == (s["kind"] == "music")), None)
        m = self.compare(parent, s, 0.55, 0 if parent is now else 1) if parent else None
        s["line"] = out["line"] = parent["line"] if parent else s["id"]
        out["bridge"], out["words"] = ("known", out.pop("known")) if "known" in out else self.bridge(parent, s, m, out["sure"]) if parent else ("", [])
        out["move"] = self.move(parent, s, now, m)
        if out["move"] == "jump" and self.know:         # the car that is in the film: what the world joins is no jump
            from .knowledge import CUT
            if out["bridge"] == "known" or self.know.tie(parent["text"], s["text"])[0] >= CUT:
                out["move"] = "on"
        self.take(s)
        return out

    def world(self, s: dict, got: list) -> Optional[dict]:
        """What an encyclopedia joins. Asked about the likeliest steps only: among many something always fits."""
        from .knowledge import CUT, SURE
        cs = [c for _, c, _ in got if c and c["kind"] != "music" and s["at"] - c["last"] < SITTING][:ASKED]
        near = [(self.know.tie(c["text"], s["text"]), c) for c in cs] if s["kind"] in TYPED else []
        best = max(near, key=lambda x: x[0][0], default=None)
        if not best or best[0][0] < CUT:
            return None
        (w, name, article), c = best
        return {"parent": c["id"], "share": round(min(0.95, w / 12), 3), "sure": "clear" if w >= SURE else "maybe", "known": [name, article], "other": []}

    def explains(self, s: dict, line: str) -> list:
        """Steps that fitted nowhere may belong after all: [(the waiting step, the step before it in its line, why)].
        s has just joined `line`. When it is plainly tied to a step that stood alone and also to a line that was there before
        that one, it is the missing piece between them. A step nothing ever explains stays a detour, and that is fine."""
        near = [self.steps[i] for i in self.order[s["private"]] if i != s["id"] and i in self.steps and self.steps[i]["kind"] != "music"]
        size, out = Counter(c["line"] for c in near), []
        for w in near:
            if w["line"] != w["id"] or size[w["id"]] > 1 or w.get("hand") is not None or s["at"] - w["last"] > WAITS:
                continue                                        # it has a line already, or the person said that it is new
            why = self.tied(w, s)
            if not why:
                continue
            before = [c for c in near if c["at"] < w["at"] and c["line"] != w["id"] and (c["line"] == line if line != w["id"] else s["at"] - c["last"] < WAITS and self.tied(c, s))]
            if before:
                out.append((w, max(before, key=lambda c: c["at"]), why))
        return out

    def tied(self, a: dict, b: dict) -> list:
        """Plainly joined: a telling name in common, or known to the encyclopedia. [] when not."""
        share, both = self.common(a, b)
        if share >= PLAIN:
            return both[:2]
        w, name, article = self.know.tie(a["text"], b["text"]) if self.know and a["kind"] in TYPED and b["kind"] in TYPED else (0, "", "")
        return [name, article] if w >= SURE_TIE else []

    def join(self, sid: str, parent: str) -> str:
        """A waiting step takes its place in a line, with everything that hung on it."""
        old, new = self.steps[sid]["line"], self.steps[parent]["line"]
        for x in self.steps.values():
            if x["line"] == old:
                x["line"] = new
        return new

    @staticmethod
    def bridge(old: dict, new: dict, m: dict, sure: str) -> tuple:
        """What carried from one to the other, as far as it can be seen."""
        f, both = m["f"], m["words"][:3]
        if f["same"]:
            return "again", both
        if new["kind"] in TYPED and ASKS.search(new["text"]) and (both or (m["near"] or 0) > 0.6):
            return "question", both
        if f["seen"]:
            return "seen", both
        if sure == "fact" and old["kind"] in ("search", "ask"):
            return "found", both
        if sure == "fact" and new["kind"] in ("video", "music", "page") and old["kind"] in ("video", "music", "page") and f["name"] < 0.3:
            return "offered", both
        if f["name"] >= 0.3:
            return "name", both
        if f.get("chat"):
            return "chat", both
        return ("subject", both) if (m["near"] or 0) >= 0.6 else ("next", both)

    @staticmethod
    def move(parent: Optional[dict], s: dict, now: Optional[dict], m: Optional[dict]) -> str:
        if s["kind"] == "music":
            return "beside"
        if parent is None:
            return "new" if now and s["at"] - now["last"] < 1800 else "start"
        if now is not None and parent["line"] != now["line"]:
            return "return"
        if m["f"].get("chat") and ((m["near"] or 0) >= 0.5 or len(s["text"].split()) < 10):     # a short remark in a chat is about the chat
            return "on"
        return "on" if m["f"]["name"] >= 0.3 or (m["near"] or 0) >= 0.62 or m["f"]["same"] else "jump"

    def take(self, s: dict) -> None:
        self.steps[s["id"]] = s
        self.order[s["private"]].append(s["id"])
        self.n[s["private"]] += 1
        if s["kind"] in ("page", "video", "music"):
            self.site.setdefault(s["surface"], Counter()).update(["", *words(s["text"])])
        for w in s["words"]:
            self.of_word[s["private"]].setdefault(w, []).append(s["id"])

    def again(self, sid: str, at: float) -> None:
        """Looked at once more: the same step, now the newest again."""
        s = self.steps.get(sid)
        if s:
            s["last"] = max(s["last"], at)
            q = self.order[s["private"]]
            if sid in q:
                q.remove(sid)
            q.append(sid)
