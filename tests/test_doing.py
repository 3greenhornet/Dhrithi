"""Doing and knowing kept apart, goals that can be finished, curiosities packed as one piece."""
import datetime as dt
import json
import unittest
from unittest import mock

from test_plumbing import DhritiTestCase

from dhriti import doing as D, focus as F, trail as T
from dhriti.my_day import MyDay
from dhriti.trail import short_title


class DayCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
        T._live.clear()
        self.d = MyDay(self.home, now=lambda: self.t + 7200)
        self.st = F.FocusStore(self.home)

    def span(self, at, secs, topic="", site="", app="Brave", entry="", kind=""):
        self.d.screen.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"s{at}", self.t + at, self.t + at + secs, app, site, topic, entry, kind))

    def entry(self, eid, at, parent="", surface="search", topic="Politics", label="", kind="know", mark="off", goal="", **kw):
        e = {"id": eid, "at": self.t + at, "surface": surface, "place": "", "topic": topic, "step": "close", "mark": mark, "goal": goal, "points": [], "h": "",
             "parent": parent, "also": "", "link": "", "sure": "", "move": "deeper", "label": label or eid, "guess": "", "secs": 0, "flag": "", "said": "", "worth": "",
             "kind": kind, "ask": "", "title": "", "chat": "", **kw}
        self.d.trail._save(e, False)

    def story(self):
        """Shanghai to Lee Kuan Yew, then a goal about SQL."""
        self.entry("shanghai", 0, surface="youtube"); self.entry("coffin", 300, "shanghai", "youtube"); self.entry("lky", 600, "coffin")
        self.entry("joins", 1000, topic="SQL databases", kind="read", mark="on", goal="sql joins"); self.entry("mine", 1500, "joins", "chat", "SQL databases", kind="try", mark="on", goal="sql joins")
        for a, s, e, k in ((0, 300, "shanghai", "know"), (300, 300, "coffin", ""), (600, 400, "lky", "know"), (1000, 500, "joins", "read"), (1500, 400, "mine", "try")):
            self.span(a, s, entry=e, kind=k, site="x.test")
        self.span(1900, 600, app="VS Code"); self.span(2500, 300, app="VS Code", topic="SQL databases"); self.span(2800, 120, app="Outlook")


class TestKinds(DayCase):
    def test_places_and_corrections(self):
        self.assertEqual(D.by_place("Brave", "leetcode.com"), "try")
        self.assertEqual(D.by_place("Brave", "notleetcode.com"), "")
        self.assertEqual(D.by_place("VS Code"), "try")
        self.assertEqual(D.kind_of(None, None), "")
        self.assertEqual(D.kind_of(None, [1.0], "Inbox"), "")
        D.Kinds(self.home).set("Outlook", "try")
        self.span(0, 100, app="Outlook"); self.span(200, 100, app="Outlook", kind="know")
        self.assertEqual(MyDay(self.home, self.d.now).view()["kinds"]["try"], 200)
        with self.assertRaises(ValueError):
            D.Kinds(self.home).set("x", "nonsense")

    def test_the_story_is_two_piles(self):
        self.story()
        v = self.d.view()
        self.assertEqual(v["kinds"], {"try": 1300, "read": 500, "hand": 0, "join": 0, "know": 1000, "unclear": 120})        # a video without a kind of its own has its entry's
        t = {x["id"]: x for x in v["threads"]}
        self.assertEqual((t["shanghai"]["kind"], t["shanghai"]["count"], t["shanghai"]["secs"], t["shanghai"]["tally"]), ("know", 3, 1000, {"videos": 2, "searches": 1}))
        self.assertIn(t["joins"]["kind"], ("try", "read"))
        self.assertEqual(v["week"][-1]["know"], 1000)

    def test_a_day_of_asking_and_ordering_shows_nothing_as_made(self):
        for n, (kind, site) in enumerate((("try", "chatgpt.com"), ("hand", "claude.ai"), ("read", "chatgpt.com"), ("know", "youtube.com"))):
            self.entry(f"e{n}", n * 1000, surface="youtube" if "you" in site else "chat", topic="Python coding", kind=kind)
            self.span(n * 1000, 900, entry=f"e{n}", kind=kind, site=site, topic="Python coding")
        p = self.d.view()["parts"]
        self.assertEqual((p["make"], p["hand"], p["join"], p["watch"]), (0, 900, 1800, 900))

    def test_hand_correction_of_a_line(self):
        self.story()
        self.d.trail.set_branch("shanghai", kind="read", title="my essay")
        v = self.d.view()
        self.assertEqual((v["kinds"]["know"], v["kinds"]["read"]), (0, 1500))
        t = next(x for x in v["threads"] if x["id"] == "shanghai")
        self.assertEqual((t["kind"], t["fixed"], t["title"]), ("read", True, "my essay"))


class TestGoals(DayCase):
    def test_done_keeps_what_it_took_and_packs_the_curiosity(self):
        g = self.st.add_goal("sql joins")["goals"][0]
        self.story()
        out = self.d.finish(g["id"])
        r = out["goal"]
        self.assertEqual((r["try"], r["read"], r["covered"], r["days"]), (700, 500, ["joins", "mine"], 1))     # VS Code without a subject is not claimed for it
        self.assertEqual([w["id"] for w in out["waiting"]], ["shanghai"])
        self.assertEqual([x["id"] for x in self.d.trail.parked()], ["shanghai"])
        self.assertEqual(self.st.day()["goals"], [])
        self.assertEqual([x["text"] for x in self.d.view()["finished"]], ["sql joins"])
        self.assertEqual(self.d.pack(), [])                                   # once
        self.st.reopen(g["id"])
        self.assertEqual([x["text"] for x in self.st.day()["goals"]], ["sql joins"])
        self.assertEqual(self.st.finished(), [])

    def test_nothing_is_packed_without_a_goal_or_against_the_operator(self):
        self.story()
        self.assertEqual(self.d.pack(), [])
        self.st.add_goal("sql joins")
        self.d.trail.set_branch("shanghai", flag="purpose")
        self.assertEqual(self.d.pack(), [])

    def test_a_finished_goal_does_not_come_back_the_next_morning(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            g = self.st.add_goal("sql joins")["goals"][0]; self.st.add_goal("aptitude")
        with mock.patch.object(F, "_today", lambda: "2026-11-03"):
            day = self.st.day()
            self.assertEqual([(x["text"], x["days"], x["since"]) for x in day["goals"]], [("sql joins", 2, "2026-11-02"), ("aptitude", 2, "2026-11-02")])
            for x in day["goals"]:
                self.st.finish_goal(x["id"], {"try": 0, "read": 0, "covered": [], "steps": 0})
        with mock.patch.object(F, "_today", lambda: "2026-11-04"):
            self.assertEqual(self.st.day()["goals"], [])
        self.assertNotEqual(g["id"], "")

    def test_older_goals_get_their_first_day(self):
        self.st._save({"days": {"2026-11-01": {"goals": [{"id": "a", "text": "SQL"}]}, "2026-11-02": {"goals": [{"id": "b", "text": "sql"}]}}})
        with mock.patch.object(F, "_today", lambda: "2026-11-03"):
            self.assertEqual(self.st.day()["goals"][0]["days"], 3)

    def test_asked_back_after_3_10_30_days(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            g = self.st.add_goal("sql joins")["goals"][0]
            self.st.finish_goal(g["id"], {"try": 900, "read": 0, "covered": [], "steps": 1})
            self.assertIsNone(self.st.due())
        with mock.patch.object(F, "_today", lambda: "2026-11-05"):
            self.assertEqual(self.st.due()["text"], "sql joins")
            self.assertIsNone(self.st.due())                                    # once a day
            self.assertEqual(self.st.recalled(g["id"], "yes")["next"], "2026-11-15")
        with mock.patch.object(F, "_today", lambda: "2026-11-15"):
            self.assertEqual(self.st.recalled(g["id"], "no")["next"], "2026-11-25")
            self.assertEqual(self.st.recalled(g["id"], "stop")["next"], "")

    def test_a_goal_without_study_is_not_quizzed_unless_a_line_was_written(self):
        g = self.st.add_goal("call the bank")["goals"][0]
        r = self.st.finish_goal(g["id"], {"try": 0, "read": 0, "covered": [], "steps": 0})
        self.assertEqual(r["next"], "")
        self.assertNotEqual(self.st.note(g["id"], "ask for the form 12")["next"], "")


class TestNames(DayCase):
    def test_short_titles(self):
        self.assertEqual(short_title("Life inside a coffin home"), "Life inside coffin home")
        self.assertEqual(short_title("Inside Shanghai: the city that never stops growing"), "Inside Shanghai")
        self.assertEqual(short_title("HEAT (1995) bank robbery scene"), "HEAT bank robbery scene")
        self.assertLessEqual(len(short_title("Extraordinarily " * 9)), 32)

    def test_video_words_never_go_online(self):
        sent = []
        self.entry("v", 0, surface="youtube", topic=T.OTHER, label="Life inside coffin home"); self.entry("w", 5, surface="youtube", topic="Movies", label="Bank robbery scene")
        for i, t in enumerate(("why is power like this", "who is lee", "singapore housing")):
            self.entry(f"q{i}", 10 + i, f"q{i - 1}" if i else "w", label=t)
            T._live[f"q{i}"] = {"h": str(i), "vec": None, "text": t}
        self.d.trail.now = lambda: self.t + 60
        T._queue[:] = ["q2"]; T._wait.update(until=0.0, failed=0)
        ask = lambda p: sent.append(p) or [{"n": 1, "ask": "Why can't we have good leaders?"}]
        self.d.trail.link_waiting(ask); self.d.trail.name_question(ask)
        self.assertEqual(len(sent), 2)
        for p in sent:
            self.assertNotIn("coffin", p); self.assertNotIn("robbery", p)
        self.assertEqual(self.d.trail.here()["title"], "Why can't we have good leaders?")
        n = len(sent); self.d.trail.name_question(ask); self.assertEqual(len(sent), n)          # not asked again for every step

    def test_link_to_a_video_that_was_left_out_stays(self):
        self.entry("v", 0, surface="youtube", topic=T.OTHER); self.entry("q", 10, "v", sure="maybe")
        self.d.trail._take("q", {"n": 1, "parent": 0, "label": "Shanghai power", "sure": "low"}, {"q": 1}, {1: {"id": "q"}}, lambda t: True)
        self.assertEqual(self.d.trail._get("q", False)["parent"], "v")


if __name__ == "__main__":
    unittest.main()
