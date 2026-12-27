"""Interests over days: what a person comes back to, goes deeper into, keeps on a shelf, lets sleep.

It starts with nothing. A step joins an interest that shares its names or its meaning, or opens one. One that
was touched once is not called an interest: it needs more than one step, and most of what is said needs days.

touched      one or two steps, one day
followed     several steps, or two days
deepening    on later days the person's own searches and questions brought new names: it goes further in
shelf        on three days or more, looked at rather than searched further: gone back to for what it is
everyday     the same pages again and again: a tool, not an interest
asleep       quiet for much longer than its own rhythm (only once that rhythm is known)
awake again  back after having been asleep

How alive one is: ln(sum of days-since-each-visit ^ -0.5), as memories fade (Anderson and Schooler 1991).
Only ever "since I have seen it": when it really began is not known. No online model.
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Dict, List, Optional

from .links import alike
from .semantic import dot, normalize

JOIN, JOIN_ONE, JOIN_TWO = 0.78, 0.70, 0.62     # how close the meaning has to be: alone, with one name in common, with two
RHYTHM = 3                          # days on which it was there before "asleep" can be said
OWN = ("search", "ask")


class Interests:
    def __init__(self):
        self.all: Dict[str, dict] = {}
        self.of: Dict[str, str] = {}            # step -> interest
        self.n = Counter()                      # word -> in how many interests

    def rare(self, w: str) -> float:
        return math.log((len(self.all) + 60) / (self.n[w] + 1))

    def fit(self, i: dict, s: dict) -> float:
        """How well a step belongs to an interest; 1 is the line to cross."""
        near = dot(i["vec"], s["vec"]) if i["vec"] is not None and s.get("vec") is not None else None
        if near is not None and near < JOIN_TWO:
            return 0.0
        core = [v for v, n in i["words"].items() if n > 1 or i["n"] < 4]
        both = [r for r in (max((alike(w, v) * self.rare(v) for v in core), default=0.0) for w in s["words"][:12]) if r >= 2.0]
        if near is None:
            return sum(both) / 7.0
        return near / (JOIN_TWO if len(both) >= 2 else JOIN_ONE if both else JOIN)

    def add(self, s: dict, read: Optional[dict] = None, into: Optional[str] = None) -> str:
        """s: a step as links.prepare() made it. read: what links said about it. into: where it was put before."""
        best, top = self.all.get(into) if into else None, 1.0
        home = self.of.get((read or {}).get("parent", ""), "")
        for i in self.all.values() if into is None else ():
            if i["private"] != s["private"]:
                continue
            f = self.fit(i, s)
            if i["id"] == home and read["sure"] != "maybe" and read["move"] == "on":
                f += 0.25                       # it came from there, without a jump
            if f >= top:
                best, top = i, f
        if best is None:
            k = into or s["id"]
            best = self.all[k] = {"id": k, "private": s["private"], "n": 0, "kinds": Counter(), "again": 0, "words": Counter(), "texts": Counter(), "vec": None, "first": s["at"], "last": s["at"], "days": {}, "fresh": {}, "own": {}}
        self.of[s["id"]] = best["id"]
        d = s["day"]
        new = [w for w in s["words"][:12] if w not in best["words"]]
        self.n.update(new)
        best["words"].update(s["words"][:12])
        best["texts"][s["text"].lower()[:200]] += 1
        best["n"] += 1
        best["kinds"][s["kind"]] += 1
        best["last"] = max(best["last"], s["at"])
        best["days"][d] = best["days"].get(d, 0) + 1
        best["fresh"][d] = best["fresh"].get(d, 0) + len(new)
        if s["kind"] in OWN and new:
            best["own"][d] = best["own"].get(d, 0) + 1
        if s.get("vec") is not None:
            k = min(best["n"], 12)     # an interest moves on: the last dozen steps say where it is now
            best["vec"] = normalize([a * (k - 1) / k + b / k for a, b in zip(best["vec"], s["vec"])]) if best["vec"] is not None else list(s["vec"])
        return best["id"]

    # -------------------------------------------------------- what stays when its steps go
    @staticmethod
    def core(i: dict, whole: dict) -> dict:
        """What is kept of an interest for good: its recurring words, days and counts. No search, title or address.
        i: the part whose steps go. whole: the same interest with what is still there; steps go one by one, so only
        this one knows which words recur."""
        words = {w: i["words"][w] for w, c in whole["words"].most_common() if c > 1 and w in i["words"]}
        words = dict(list(words.items())[:12])
        return {"id": i["id"], "first": i["first"], "last": i["last"], "n": i["n"], "kinds": dict(i["kinds"]), "words": words,
                "again": i["again"] + sum(c for t, c in i["texts"].items() if whole["texts"][t] > 1), **{k: {str(d): v for d, v in i[k].items()} for k in ("days", "fresh", "own")}}

    def put_back(self, c: dict, vec=None) -> None:
        """A kept one, before the steps that are still there are added to it."""
        self.all[c["id"]] = {**c, "private": False, "kinds": Counter(c["kinds"]), "words": Counter(c["words"]), "texts": Counter(), "vec": vec, **{k: {int(d): v for d, v in c[k].items()} for k in ("days", "fresh", "own")}}
        self.n.update(c["words"].keys())

    # -------------------------------------------------------- what can be said about one
    @staticmethod
    def alive(i: dict, today: int) -> float:
        return math.log(sum(max(0.5, today - d) ** -0.5 for d in i["days"]))

    def name(self, i: dict, n: int = 3) -> List[str]:
        """Its own words: those it keeps coming back to and others do not have."""
        filler = {
            "anything", "etc", "less", "worth", "just", "really", "good", "maybe", "things", "thing",
            "something", "continuing", "reaching", "still", "also", "want", "need", "know", "tell",
            "give", "make", "like", "much", "more", "well", "here", "there", "kind", "way", "ways",
            "one", "use", "using", "look", "looking", "see", "get", "getting", "say", "said", "yes",
        }
        got = sorted(i["words"].items(), key=lambda x: -(x[1] ** 0.7) * self.rare(x[0]))
        picked = [w for w, c in got if (c > 1 or i["n"] < 3) and w.lower() not in filler]
        return (picked or [w for w, c in got if c > 1 or i["n"] < 3])[:n]

    def stage(self, i: dict, today: int) -> dict:
        ds, n = sorted(i["days"]), i["n"]
        gaps = [b - a for a, b in zip(ds, ds[1:])]
        usual = sorted(gaps)[len(gaps) // 2] if gaps else 0
        quiet = today - ds[-1]
        sleep = lambda g, before: len(before) >= RHYTHM - 1 and g > max(7, 3 * sorted(before)[len(before) // 2])
        kinds = i["kinds"]
        same = (i["again"] + sum(c for c in i["texts"].values() if c > 1)) / n
        further = sum(v for d, v in i["own"].items() if d != ds[0])
        out = {"days": len(ds), "steps": n, "usual": usual, "quiet": quiet, "alive": round(self.alive(i, today), 2), "kinds": dict(kinds), "further": further}
        if kinds["page"] + kinds["chat"] == n and (same >= 0.4 or 0 < len(i["texts"]) < 4):
            st = "everyday" if len(ds) >= 3 else "touched"
        elif len(ds) >= 4 and kinds["page"] + kinds["chat"] > n * 0.7 and same >= 0.5:
            st = "everyday"
        elif sleep(quiet, gaps):
            st = "asleep"
        elif len(gaps) >= RHYTHM and quiet <= 7 and sleep(gaps[-1], gaps[:-1]):
            st = "awake again"
        elif further >= 2:
            st = "deepening"
        elif len(ds) >= 3:
            st = "shelf"
        elif n >= 3 or len(ds) == 2:
            st = "followed"
        else:
            st = "touched"
        return {**out, "stage": st}

    def seen(self, today: int, private: bool = False) -> List[dict]:
        """Everything that may be called an interest, the most alive first."""
        out = []
        for i in self.all.values():
            if i["private"] != private:
                continue
            s = self.stage(i, today)
            if s["stage"] != "touched":
                out.append({"id": i["id"], "name": self.name(i), "first": i["first"], "last": i["last"], **s})
        return sorted(out, key=lambda x: -x["alive"])
