"""When to say something, and when to stay silent.

Two things are noticed, from recorded time only (my_day.py): a long stretch as audience,
and half a day of it. Then one notice: the numbers, the operator's own sentence (a goal
or a conviction), and one small thing to make out of what was watched.

Silence is the rule: with goals at most three a day, without goals one, never within 90
minutes of another, never twice for the same thing on a day, never when something was
made in between. "On purpose" gives two hours, "Not today" the rest of the day. When
little was recorded, nothing is said: no record is not the same as nothing done.
What happened in the hour after is counted, so it can be seen whether they are any use.
"""
from __future__ import annotations

import datetime as _dt
import json
import threading
import time
from pathlib import Path
from typing import List, Optional

from .beliefs import Beliefs
from .doing import HAND, JOIN, MAKE, WATCH
from .my_day import MyDay
from .trail import OTHER, _bounds

GAP, REST = 90 * 60, 2 * 3600
STRETCH = {True: 60 * 60, False: 100 * 60}          # audience within the last two hours: with goals, without
HALF = {True: 2 * 3600, False: 3 * 3600}            # audience since the morning, over four hours or more
SUBSTITUTION = 45 * 60                              # JOIN + HAND in the last 2h with < LITTLE making while a goal is declared
MOST = {True: 3, False: 1}
LITTLE = 10 * 60                                    # this much making in that time: nothing to say
CODE = {"SQL databases", "Python coding", "Data analysis", "JavaScript coding", "Web pages", "Java coding", "C coding", "Coding puzzles", "Machine learning", "Computer basics", "Git and GitHub"}
HANDS = {"Maths": "Solve one problem of it on paper", "Statistics": "Solve one problem of it on paper", "Exam prep": "Do five questions of it without looking", "Recipes": "Cook one of them",
         "Fitness": "Do ten minutes of it", "Art, drawing": "Draw one, however rough", "Music": "Play or sing one", "Photos, video": "Take or edit one of your own", "Stories": "Write the first ten lines of your own", "Languages": "Say five sentences of it aloud",
         "Learn English": "Write five sentences with it"}
_lock = threading.RLock()


def small_step(name: str, topic: str) -> str:
    """One small thing to make from it; never made up beyond its name."""
    if topic in CODE:
        return f"Write one small working example of it: {name}"
    return f"{HANDS[topic]}: {name}" if topic in HANDS else f"Write what you think about it, in your own words: {name}"


class Nudges:
    def __init__(self, home, now=time.time, client=None):
        self.home, self.now, self.day = Path(home), now, MyDay(home, now)
        self.beliefs, self.path = Beliefs(home, client), Path(home) / "nudges.json"

    def load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {"log": d.get("log", []), "until": d.get("until", 0)}
        except (OSError, ValueError, AttributeError):
            return {"log": [], "until": 0}

    def _save(self, d: dict) -> None:
        d["log"] = d["log"][-300:]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def due(self) -> Optional[dict]:
        """What there is to say now, or None. Asking changes nothing; say() records it."""
        now, today = self.now(), self.day.today()
        a = _bounds(today)[0]
        d, goals = self.load(), [g["text"] for g in self.day.focus.day()["goals"]]
        mine = [x for x in d["log"] if x["at"] >= a]
        has = bool(goals)
        if now < d["until"] or len(mine) >= MOST[has] or (d["log"] and now - d["log"][-1]["at"] < GAP):
            return None
        rows = self.day.rows(a, now + 1)
        if not rows or now - rows[-1]["end"] > 300:         # only while it is going on
            return None
        last_r = rows[-1]["r"]
        cut = lambda since: [{**r, "secs": r["end"] - max(r["start"], since)} for r in rows if r["end"] > since]
        two, all_ = self.day.parts(cut(now - 7200)), self.day.parts(rows)
        flags = {t["id"]: t["flag"] for t in self.day.threads(today, rows)}
        here = rows[-1]["entry"] and next((t for t in self.day.threads(today, rows) if rows[-1]["entry"] in self._ids(t["id"])), None)
        if here and flags.get(here["id"]) == "purpose":
            return None
        kinds = {x["kind"] for x in mine}
        sub_answered = any(x["kind"] == "substitution" and x.get("answer") for x in mine)
        # Competence-preserving substitution (strict): when a goal is declared, heavy JOIN+HAND
        # with near-zero independent MAKE is surfaced honestly — never credited as studying.
        # Unanswered substitution nudges may re-surface after GAP (bounded by MOST[has]).
        sub_secs = two.get(JOIN, 0) + two.get(HAND, 0)
        if has and not sub_answered and last_r in (JOIN, HAND) and sub_secs >= SUBSTITUTION and two[MAKE] < LITTLE:
            kind, secs, made, since = "substitution", sub_secs, two[MAKE], max(rows[0]["start"], now - 7200)
        elif last_r != WATCH:
            return None
        elif "half" not in kinds and now - rows[0]["start"] >= 4 * 3600 and all_[WATCH] >= HALF[has] and all_[MAKE] < LITTLE:
            kind, secs, made, since = "half", all_[WATCH], all_[MAKE], rows[0]["start"]
        elif "stretch" not in kinds and two[WATCH] >= STRETCH[has] and two[MAKE] < LITTLE:
            kind, secs, made, since = "stretch", two[WATCH], two[MAKE], max(rows[0]["start"], now - 7200)
        else:
            return None
        return {"kind": kind, "app": rows[-1]["app"], "secs": secs, "made": made, "joined": (all_ if kind == "half" else two)[JOIN], "handed": (all_ if kind == "half" else two).get(HAND, 0), "since": since, **self._words(goals), **self._from(rows, since, kind=kind, goal=goals[0] if goals else "")}

    def _ids(self, root: str) -> set:
        return {r["id"] for r in self.day.trail.branch(root)}

    def _words(self, goals: List[str]) -> dict:
        """The operator's own words: today's goal first, else the conviction shown longest ago."""
        if goals:
            return {"words": goals[0], "from": "goal", "belief": ""}
        bs = sorted((b for b in self.beliefs.active() if b["toward"] in (MAKE, "less")), key=lambda b: b["shown"])
        return {"words": bs[0]["text"], "from": bs[0]["said"], "belief": bs[0]["id"]} if bs else {"words": "", "from": "", "belief": ""}

    def _from(self, rows, since, kind: str = "", goal: str = "") -> dict:
        """The subject most time went to in that stretch, and a concrete small step out of it."""
        roles = (JOIN, HAND) if kind == "substitution" else (WATCH,)
        t = {}
        for r in rows:
            if r["end"] > since and r["r"] in roles and r["topic"] not in ("", OTHER, "Small talk"):
                t[r["topic"]] = t.get(r["topic"], 0) + r["secs"]
        top = max(t, key=t.get) if t else ""
        if kind == "substitution" and goal:
            return {"topic": top or goal, "step": f"Return to independent practice on your goal: {goal}"}
        return {"topic": top, "step": small_step(top, top) if top else ""}

    def take(self) -> Optional[dict]:
        """due() and say() in one go: several browsers ask at the same moment, one gets it."""
        with _lock:
            n = self.due()
            return {**n, "id": self.say(n)} if n else None

    def say(self, n: dict) -> str:
        with _lock:
            d = self.load()
            nid = f"{round(self.now())}"
            d["log"].append({"id": nid, "at": self.now(), "kind": n["kind"], "secs": n["secs"], "answer": ""})
            self._save(d)
        if n.get("belief"):
            self.beliefs.shown(n["belief"])
        return nid

    def answer(self, nid: str, got: str) -> None:
        if got not in ("do", "purpose", "today", "close"):
            raise ValueError("unknown answer")
        with _lock:
            d, now = self.load(), self.now()
            for x in d["log"]:
                if x["id"] == str(nid):
                    x["answer"] = got
            if got == "purpose":
                d["until"] = now + REST
            elif got == "today":
                d["until"] = _bounds(self.day.today())[1]
            self._save(d)

    def use(self) -> dict:
        """Of the notices more than an hour old: after how many something was made within the hour (5 minutes or more)."""
        old = [x for x in self.load()["log"] if self.now() - x["at"] > 3600][-40:]
        after = sum(self.day.parts([{**r, "secs": min(r["end"], x["at"] + 3600) - max(r["start"], x["at"])} for r in self.day.rows(x["at"], x["at"] + 3600)])[MAKE] >= 300 for x in old)
        return {"said": len(old), "made": after}
