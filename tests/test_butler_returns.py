"""The butler's promises about parked thoughts and carried goals (2026-12-26):

- a thought stopped while a goal stands open is held for that goal and comes
  back once, together, when the goal is finished;
- a goal carried on the list for days is asked about once, and the answer
  decides whether it stays;
- the drift note says in plain words where the thread was lost, with its day.
"""
import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_plumbing import DhritiTestCase

from dhriti import focus as F, trail as T
from dhriti.drift_note import DriftNote
from dhriti.my_day import MyDay


class HeldCase(DhritiTestCase):
    """A day with a goal, a wandering thread, and the trail under both."""

    def setUp(self):
        super().setUp()
        self.t = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
        T._live.clear()
        self.d = MyDay(self.home, now=lambda: self.t + 7200)
        self.st = F.FocusStore(self.home)
        self.goal = self.st.add_goal("sql joins")["goals"][0]

    def span(self, at, secs, topic="", site="", app="Brave", entry="", kind=""):
        self.d.screen.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"s{at}", self.t + at, self.t + at + secs, app, site, topic, entry, kind))

    def entry(self, eid, at, parent="", surface="search", topic="Politics", label="", kind="know", mark="off", goal="", **kw):
        e = {"id": eid, "at": self.t + at, "surface": surface, "place": "", "topic": topic, "step": "close", "mark": mark, "goal": goal, "points": [], "h": "",
             "parent": parent, "also": "", "link": "", "sure": "", "move": "deeper", "label": label or eid, "guess": "", "secs": 0, "flag": "", "said": "", "worth": "",
             "kind": kind, "ask": "", "title": "", "chat": "", **kw}
        self.d.trail._save(e, False)

    def story(self):
        """A wandering line (25 minutes of knowing) and goal work after it."""
        self.entry("shanghai", 0, surface="youtube")
        self.entry("joins", 1600, topic="SQL databases", kind="read", mark="on", goal="sql joins")
        self.span(0, 1500, entry="shanghai", kind="know", site="x.test")
        self.span(1600, 500, entry="joins", kind="read", site="x.test")


class TestHeldBack(HeldCase):
    def test_a_held_thought_returns_with_the_finished_goal(self):
        self.story()
        self.parking.park("the film talked about in that video", source="pill", held_for="sql joins")
        out = self.d.finish(self.goal["id"], lot=self.parking)
        self.assertEqual([h["text"] for h in out["held_back"]], ["the film talked about in that video"])
        self.assertEqual(out["held_back"][0]["id"], self.parking.pending()[0]["id"])

    def test_it_returns_once(self):
        self.story()
        self.parking.park("held once", held_for="sql joins")
        self.assertTrue(self.parking.held_back("sql joins"))
        self.assertEqual(self.parking.held_back("sql joins"), [])

    def test_a_thought_held_for_another_goal_stays(self):
        self.story()
        self.parking.park("for another day", held_for="aptitude")
        self.assertEqual(self.d.finish(self.goal["id"], lot=self.parking)["held_back"], [])

    def test_a_thought_without_a_goal_is_not_held(self):
        self.story()
        self.parking.park("free-floating", source="pill")
        self.assertEqual(self.d.finish(self.goal["id"], lot=self.parking)["held_back"], [])

    def test_finish_without_a_lot_costs_nothing(self):
        self.story()
        out = self.d.finish(self.goal["id"])
        self.assertEqual(out["held_back"], [])
        self.assertEqual(out["goal"]["text"], "sql joins")

    def test_case_and_space_do_not_hide_the_promise(self):
        self.parking.park("  spaced  ", held_for="  SQL Joins ")
        self.assertEqual(len(self.parking.held_back("sql joins")), 1)

    def test_a_disposed_thought_does_not_return(self):
        row = self.parking.park("done already", held_for="sql joins")
        self.parking.dispose(row["id"], "explored")
        self.assertEqual(self.parking.held_back("sql joins"), [])


class TestPutOff(unittest.TestCase):
    """A goal carried for days: asked about once, on the answer of the person."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dhriti-put-off-")
        self.st = F.FocusStore(Path(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_young_goal_is_not_asked_about(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            self.st.add_goal("sql joins")
        with mock.patch.object(F, "_today", lambda: "2026-11-03"):   # day 2
            self.assertIsNone(self.st.put_off())

    def test_a_carried_goal_is_asked_about_once(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            self.st.add_goal("sql joins")
        with mock.patch.object(F, "_today", lambda: "2026-11-05"):   # day 4
            asked = self.st.put_off()
            self.assertEqual((asked["text"], asked["days"], asked["since"]), ("sql joins", 4, "2026-11-02"))
            self.st.put_off_answer("sql joins", "keep")
            self.assertIsNone(self.st.put_off())

    def test_take_it_off_removes_the_goal(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            self.st.add_goal("sql joins")
        with mock.patch.object(F, "_today", lambda: "2026-11-05"):
            self.st.put_off_answer("sql joins", "off")
            self.assertEqual(self.st.day()["goals"], [])
            self.assertIsNone(self.st.put_off())

    def test_not_now_keeps_it_quiet_for_a_week(self):
        with mock.patch.object(F, "_today", lambda: "2026-11-02"):
            self.st.add_goal("sql joins")
        with mock.patch.object(F, "_today", lambda: "2026-11-05"):
            self.st.put_off_answer("sql joins", "close")
            self.assertIsNone(self.st.put_off())

    def test_an_unknown_answer_is_refused(self):
        with self.assertRaises(ValueError):
            self.st.put_off_answer("sql joins", "later")

    def test_a_fresh_goal_of_today_is_never_asked_about(self):
        self.st.add_goal("brand new today")
        self.assertIsNone(self.st.put_off())


class TestDriftNote(HeldCase):
    def test_the_wandering_line_is_named_with_its_day(self):
        self.story()
        note = DriftNote(self.home, now=lambda: self.t + 7200).of()
        self.assertEqual(len(note), 1)
        e = note[0]
        self.assertEqual((e["name"], e["count"], e["mins"], e["back"]), ("shanghai", 1, 25, 1))
        self.assertEqual(e["day"], self.d.today())
        self.assertEqual(e["id"], "shanghai")

    def test_a_day_without_goals_has_no_note(self):
        self.st.remove_goal(self.goal["id"])             # the only goal, off today's list
        self.story()
        self.assertEqual(DriftNote(self.home, now=lambda: self.t + 7200).of(), [])

    def test_exploring_on_purpose_is_not_a_lost_thread(self):
        self.story()
        self.d.trail.set_branch("shanghai", flag="purpose")
        self.assertEqual(DriftNote(self.home, now=lambda: self.t + 7200).of(), [])

    def test_a_short_wandering_is_not_a_note(self):
        self.entry("shanghai", 0, surface="youtube")
        self.entry("joins", 200, topic="SQL databases", kind="read", mark="on", goal="sql joins")
        self.span(0, 200, entry="shanghai", kind="know", site="x.test")
        self.span(200, 400, entry="joins", kind="read", site="x.test")
        self.assertEqual(DriftNote(self.home, now=lambda: self.t + 7200).of(), [])


class WindowCase(HeldCase):
    """The availability the person named (2026-12-26): a parked thing with an hour of its own
    does not come back with a morning finish — it waits for the calm hour."""

    def test_a_thought_given_to_the_evening_waits_for_it(self):
        self.story()
        self.parking.park("the person who waited through the work", source="pill",
                          held_for="sql joins", window="evening")
        self.assertEqual(self.d.finish(self.goal["id"], lot=self.parking)["held_back"], [])
        self.assertEqual(len(self.parking.pending()), 1)         # it stays on the list, not disposed

    def test_a_thought_given_to_nine_comes_back_only_after_nine(self):
        self.story()                                             # the clock stands at 10 in the morning
        self.parking.park("the nine o'clock thought", held_for="sql joins", window="21:00")
        self.assertEqual(self.d.finish(self.goal["id"], lot=self.parking)["held_back"], [])
        self.clock.advance(hours=12)                             # 22:00 the same day
        self.assertEqual([h["question"] for h in self.parking.held_back("sql joins")],
                         ["the nine o'clock thought"])

    def test_a_thought_whose_hour_has_come_returns_with_the_finish(self):
        self.story()
        self.parking.park("the early one", held_for="sql joins", window="09:00")
        out = self.d.finish(self.goal["id"], lot=self.parking)
        self.assertEqual([h["text"] for h in out["held_back"]], ["the early one"])

    def test_a_thought_without_a_window_keeps_the_old_behaviour(self):
        self.story()
        self.parking.park("no hour named", held_for="sql joins")
        out = self.d.finish(self.goal["id"], lot=self.parking)
        self.assertEqual([h["text"] for h in out["held_back"]], ["no hour named"])


if __name__ == "__main__":
    unittest.main()
