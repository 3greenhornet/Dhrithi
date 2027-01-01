"""Your day: one record, seen as doing and as knowing.

Reads what other parts stored (screen_time.py: time, trail.py: what led to what,
focus.py: goals) and stores nothing itself except through them.

- Time is `try`, `read`, `know` or not clear (doing.py). Whatever the operator
  corrected wins; something that served a goal counts as reading at least.
- A thread is a branch of the trail. When a goal is finished, and in the evening,
  threads that only wandered are packed: parked as one piece, to be opened later.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

from .doing import HAND, JOIN, KNOW, MAKE, READ, TRY, UNCLEAR, WATCH, Kinds, by_place, role
from .focus import FocusStore
from .screen_time import ScreenTime
from .trail import OTHER, Trail, _bounds, name

STEPS, LONG = 3, 300        # a thread worth keeping: three entries, or five minutes
SURFACE = {"youtube": "videos", "search": "searches", "chat": "chats"}
# Threads discussing the user's own projects, audits, feature ideas, or portfolio viability are
# honest "meta" work (design/direction), NEVER counted as hands-on competency study.
# Explicit hands-on practice/study cues that count as competency even before a user enters today's goal.
_STUDY_RE = re.compile(
    r"\b(sql|java|dsa|leetcode|hackerrank|interview|python|algorithm|compiler|dbms|os|cn|oops|system design|aptitude|gate|pgecet|mcq|coding|debug|postgres|pgvector|spring|react|fastapi|sqlite)\b",
    re.I,
)
_META_RE = re.compile(
    r"\b(dhrithi|dhriti|hari|repo[- ]?intel|butler|portfolio|git[- ]?hub|ambition|project (description|progress|scope|potential|depth|usefulness|aspect|review|audit|check|feature)|"
    r"performer vs|audience ratio|goal[- ]?setting|ai delegation|competency (vs|importance)|missing benefits|reading mode|build next|check github)\b",
    re.I,
)
_AUDIENCE_RE = re.compile(
    r"\b(pinterest|reddit|instagram|tiktok|twitter|facebook|tumblr|memes?|trailers?|shorts?|reels?|netflix|hotstar|prime video|gossip|celebrity)\b",
    re.I,
)


def _empty() -> dict:
    return {TRY: 0, READ: 0, HAND: 0, JOIN: 0, KNOW: 0, "unclear": 0}


class MyDay:
    def __init__(self, home, now=time.time):
        self.home, self.now = Path(home), now
        self.screen, self.trail, self.focus = ScreenTime(home, now), Trail(home, now=now), FocusStore(self.home)
        self.fixed = Kinds(home).all()

    def today(self) -> str:
        return _dt.date.fromtimestamp(self.now()).isoformat()

    # -------------------------------------------------------------- kinds
    def _entries(self, ids) -> Dict[str, dict]:
        ids, out = [i for i in set(ids) if i], {}
        for n in range(0, len(ids), 400):
            part = ids[n:n + 400]
            out.update({r["id"]: r for r in self.trail._run(f"SELECT id, parent, topic, label, mark, goal, kind FROM trail WHERE id IN ({','.join('?' * len(part))})", part)})
        return out

    def kind(self, s: dict, e: Optional[dict]) -> str:
        """One row of screen time; e: the search, chat or video it belongs to."""
        if e and e["kind"].endswith("!"):
            return e["kind"][:-1]
        for k in (s["site"] or s["app"], s["topic"]):
            if k and k.lower() in self.fixed:
                return self.fixed[k.lower()]
        k = by_place(s["app"], s["site"]) or s["kind"] or (e["kind"] if e else UNCLEAR)
        return READ if e and e["mark"] == "on" and k in (KNOW, UNCLEAR) else k

    def _fixed(self, s: dict, e: Optional[dict]) -> bool:
        return bool(e and e["kind"].endswith("!")) or any(k and k.lower() in self.fixed for k in (s["site"] or s["app"], s["topic"]))

    def rows(self, a: float, b: float) -> List[dict]:
        rows = self.screen.rows(a, b)
        by = self._entries(r["entry"] for r in rows)
        out = [{**r, "secs": r["end"] - r["start"], "k": self.kind(r, by.get(r["entry"])), "e": by.get(r["entry"])} for r in rows]
        # Preserve HAND ("Delegated to AI") so the dropdown agrees 100% with the top bar
        return [{**r, "r": role(r["app"], r["site"], r["k"], self._fixed(r, r["e"]))} for r in out]

    @staticmethod
    def parts(rows) -> dict:
        """The operator's part in it: audience, taking part, handed to an AI, in a place where things get made."""
        t = {MAKE: 0, HAND: 0, JOIN: 0, WATCH: 0, "unclear": 0}
        for r in rows:
            t[r["r"] or "unclear"] += r["secs"]
        return {k: round(v) for k, v in t.items()}

    @staticmethod
    def add(rows) -> dict:
        t = _empty()
        for r in rows:
            t[r["k"] or "unclear"] += r["secs"]
        return {k: round(v) for k, v in t.items()}

    # -------------------------------------------------------------- goals
    def goal(self, g: dict, rows: Optional[List[dict]] = None) -> dict:
        """What was done for a goal since it was set. Time counts when a page served the goal,
        or when something was practised or studied on the same subject."""
        a = _bounds(g["since"])[0]
        es = self.trail._run("SELECT id, topic, label, link, surface, kind, secs, at FROM trail WHERE at>=? AND mark='on' AND goal=? ORDER BY at", (a, g["text"][:200]))
        ids, topics = {e["id"] for e in es}, {e["topic"] for e in es} - {OTHER, "Small talk"}
        mine = [r for r in (self.rows(a, self.now() + 1) if rows is None else rows)
                if r["entry"] in ids or (r["topic"] in topics and r["k"] in (TRY, READ))]
        t = self.add(mine)
        if not mine:                    # screen time is off: the seconds the pages themselves counted
            t = self.add([{"k": {HAND: READ}.get(e["kind"], (e["kind"] or "").rstrip("!") or READ), "secs": e["secs"] or 0} for e in es])
        covered = list(dict.fromkeys(name(e) for e in es if e["link"] != "again" and name(e) != OTHER))
        return {
            TRY: t[TRY],
            READ: t[READ],
            KNOW: t[KNOW],
            HAND: t[HAND],
            JOIN: t[JOIN],
            "unclear": t["unclear"],
            "parts": self.parts(mine),
            "steps": len({e["id"] for e in es if e["link"] != "again"}),
            "covered": covered[:12],
        }

    # ------------------------------------------------------------ threads
    def threads(self, day: str, rows: Optional[List[dict]] = None, allow_llm: bool = True) -> List[dict]:
        a, b = _bounds(day)
        rows = self.rows(a, b) if rows is None else rows
        by: Dict[str, float] = {}
        for r in rows:
            if r["entry"]:
                by[r["entry"]] = by.get(r["entry"], 0) + r["secs"]
        active_goals = [g["text"] for g in (self.focus.day().get("goals") or []) if g.get("text")]
        active_beliefs: List[str] = []
        try:
            from .beliefs import Beliefs
            active_beliefs = [b["text"] for b in Beliefs(self.home).active()]
        except Exception:
            active_beliefs = []
        classifier = None
        llm_budget = 8 if allow_llm else 0
        try:
            from .classifier import ActivityClassifier
            classifier = ActivityClassifier(self.home)
        except Exception:
            classifier = None
        out = []
        for t in self.trail.day(day)["branches"]:
            nodes, todo = [], [t["top"]]
            while todo:
                n = todo.pop()
                nodes.append(n)
                todo += n["children"]
            nodes.sort(key=lambda n: n["at"])
            tally, kinds = {}, {}
            for n in nodes:
                tally[SURFACE.get(n["surface"], "searches")] = tally.get(SURFACE.get(n["surface"], "searches"), 0) + n["times"]
                k = {HAND: READ}.get(n["kind"], n["kind"].rstrip("!"))
                kinds[k] = kinds.get(k, 0) + 1
            hand = next((n["kind"][:-1] for n in nodes if n["kind"].endswith("!")), "")
            doing = kinds.get(TRY, 0) + kinds.get(READ, 0)
            kind = hand or ((TRY if kinds.get(TRY, 0) >= kinds.get(READ, 0) else READ) if doing > kinds.get(KNOW, 0) else KNOW if kinds.get(KNOW) else UNCLEAR)
            path = [n["name"] for i, n in enumerate(nodes) if n["name"] != OTHER and n["name"] not in [x["name"] for x in nodes[:i]]]
            blob = " ".join([t.get("title") or "", t.get("name") or "", *path])
            secs = round(max(t["secs"], sum(by.get(n["id"], 0) for n in nodes)))

            ai_reason, ai_topic, ai_source = "", "", "fallback"
            bucket = ""
            if hand == TRY or hand == HAND:
                bucket, ai_source = "competency", "override"      # the person's own word: attempted or made
            elif hand == READ:
                bucket, ai_source = "learner", "override"         # ... or studied — learning, honestly named
            elif hand == KNOW:
                bucket, ai_source = "curiosity", "override"
            elif classifier is not None:
                res = classifier.classify_thread(
                    entry_ids=[n["id"] for n in nodes],
                    title=t.get("title") or t.get("name") or "",
                    path=path,
                    secs=secs,
                    goals=active_goals,
                    beliefs=active_beliefs,
                    allow_online=llm_budget > 0,
                )
                if res and res.get("source") != "cache":
                    llm_budget -= 1
                if res and res.get("confidence", 0) >= 0.6:
                    bucket = res["bucket"]
                    kind = res["kind"]
                    ai_topic = res.get("topic") or ""
                    ai_reason = res.get("reason") or ""
                    ai_source = res.get("source") or "llm"

            # Deterministic fallback ONLY when offline or LLM unavailable
            if not bucket:
                if not kind and not hand and not t["goal"] and _AUDIENCE_RE.search(blob):
                    kind = KNOW
                meta_hits = sum(1 for p in path if _META_RE.search(p)) + (1 if _META_RE.search(t.get("title") or "") else 0)
                study_hits = sum(1 for p in path if _STUDY_RE.search(p) and not _META_RE.search(p))
                if meta_hits and meta_hits >= study_hits:
                    bucket = "meta"
                elif kind == TRY and (study_hits or t["goal"]):
                    bucket = "competency"      # an attempt on a study subject, or practice under a chosen goal
                elif t["goal"]:
                    bucket, ai_source = "learner", "goal"   # goal-linked study is learning, never skill
                elif study_hits and kind in (READ, KNOW, UNCLEAR):
                    bucket = "learner"
                else:
                    bucket = "curiosity"
            out.append({**{k: t[k] for k in ("id", "name", "title", "guess", "flag", "worth", "count", "start", "end", "goal")},
                        "kind": kind, "bucket": bucket, "fixed": bool(hand),
                        "ai_reason": ai_reason, "ai_topic": ai_topic, "ai_source": ai_source,
                        "secs": secs, "tally": tally, "path": path, "goals": sorted({n["goal"] for n in nodes if n["goal"]}),
                        "guessed": bool(t["title"]) and not self.trail._get(self.trail.path_to(self.trail._get(t["id"], False))[0]["id"], False)["title"],
                        "open": nodes[-1]["id"], "from": t["top"]["from"]})
        return out

    def loose(self, day: str, threads: Optional[List[dict]] = None) -> List[dict]:
        """Curiosities of a day that had a goal: long enough to keep, not for the goal, nothing decided yet."""
        d = self.focus._load()
        had = d.get("days", {}).get(day, {}).get("goals") or any(_dt.date.fromtimestamp(r["at"]).isoformat() == day for r in d.get("finished", []))
        if not had:
            return []
        return [t for t in (self.threads(day) if threads is None else threads)
                if t["kind"] == KNOW and not t["goal"] and not t["flag"] and not t["worth"] and (t["count"] >= STEPS or t["secs"] >= LONG)]

    def pack(self, day: str = "") -> List[dict]:
        out = self.loose(day or self.today())
        for t in out:
            self.trail.set_branch(t["id"], flag="parked")
        return out

    def pack_yesterday(self) -> None:
        """The laptop was off in the evening: the days before today, once."""
        f, today = self.home / "packed.json", self.today()
        try:
            last = json.loads(f.read_text(encoding="utf-8"))["day"]
        except (OSError, ValueError, KeyError, TypeError):
            last = today            # nothing older than this feature is touched
        if last < today:
            first = max(_dt.date.fromisoformat(last), _dt.date.fromisoformat(today) - _dt.timedelta(days=7))
            while first.isoformat() < today:
                self.pack(first.isoformat())
                first += _dt.timedelta(days=1)
        if last != today or not f.exists():
            f.write_text(json.dumps({"day": today}), encoding="utf-8")

    def finish(self, goal_id: str, pack: bool = True, lot=None) -> dict:
        """The goal's facts, the branches packed for later, and the written-down
        thoughts that were stopped while this goal stood open: they come back now,
        once, together (dhriti/review.py held_back)."""
        g = self.focus.goal(goal_id)
        held = []
        if lot is not None:
            try:
                held = lot.held_back(g["text"])
            except Exception:
                held = []       # a return must never cost the goal its finish
        return {"goal": self.focus.finish_goal(goal_id, self.goal(g)),
                "waiting": self.pack() if pack else [],
                "held_back": [{"id": r["id"], "text": r["question"], "at": r["created_at"]} for r in held]}

    # --------------------------------------------------------------- page
    def view(self, day: str = "") -> dict:
        day = day or self.today()
        a, b = _bounds(day)
        rows = self.rows(a, b)
        threads = self.threads(day, rows)
        strip: List[dict] = []
        for r in rows:
            p = strip[-1] if strip else None
            if p and p["kind"] == (r["k"] or "unclear") and p["part"] == (r["r"] or "unclear") and r["start"] - p["end"] < 60:
                p["end"] = r["end"]
            else:
                strip.append({"at": r["start"], "end": r["end"], "kind": r["k"] or "unclear", "part": r["r"] or "unclear"})
        # Derive kind_of.place from the computed role r["r"] so top bar and dropdowns ALWAYS agree.
        # Derive kind_of.topic from content/entry evidence r["k"] (never blindly inheriting an app's `hand` role).
        _ROLE_TO_KIND = {MAKE: TRY, HAND: HAND, JOIN: JOIN, WATCH: KNOW, "": "unclear"}
        where: Dict[str, dict] = {}
        for r in rows:
            place_k = _ROLE_TO_KIND.get(r["r"], "unclear")
            topic_k = r["k"] or "unclear"
            if topic_k == HAND and r["topic"].lower() not in self.fixed:
                topic_k = "unclear"
            for what, key, shown_k in (("place", r["site"] or r["app"], place_k), ("topic", r["topic"], topic_k)):
                if key:
                    x = where.setdefault(what + key, {"name": key, "what": what, "secs": 0, "by": _empty()})
                    x["secs"] += r["secs"]
                    x["by"][shown_k] += r["secs"]
        kinds = {w: {x["name"]: {"kind": max(x["by"], key=x["by"].get), "fixed": x["name"].lower() in self.fixed} for x in where.values() if x["what"] == w} for w in ("place", "topic")}
        done = [r for r in self.focus.finished() if a <= r["at"] < b]
        # The three measures kept apart, because each can be real without the
        # others: time learning (study, questions, notes), time practising and
        # building, and the threads the practice rested on — never one number.
        measures = {
            "learning": round(sum(t["secs"] for t in threads if t["bucket"] == "learner")),
            "doing": round(sum(t["secs"] for t in threads if t["bucket"] == "competency")),
            "evidence": [{"title": t["title"] or t["name"], "kind": t["kind"], "secs": t["secs"]}
                         for t in threads if t["bucket"] == "competency"][:8],
        }
        return {"kinds": self.add(rows), "parts": self.parts(rows), "strip": strip, "kind_of": kinds, "threads": threads,
                "measures": measures,
                "goals": [{**g, **self.goal(g)} for g in self.focus.day()["goals"]] if day == self.today() else [],
                "finished": done, "week": self.week(day)}

    def week(self, day: str) -> List[dict]:
        last, fin, out = _dt.date.fromisoformat(day), self.focus.finished(), []
        for i in range(6, -1, -1):
            d = (last - _dt.timedelta(days=i)).isoformat()
            a, b = _bounds(d)
            rows = self.rows(a, b)
            out.append({"day": d, **self.add(rows), "parts": self.parts(rows), "finished": [r["text"] for r in fin if a <= r["at"] < b]})
        return out
