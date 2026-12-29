"""Owner-controlled goal work sessions are persisted and stop at goal/day boundaries."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dhriti import focus as F


class AfterWorkday(F._dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 29, 18, 0)


class DuringWorkday(F._dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 29, 16, 30)


class GoalWorkSessions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dhriti-goal-session-")
        self.store = F.FocusStore(Path(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add(self, text="Build the feature"):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            return self.store.add_goal(text)["goals"][-1]

    def test_owner_can_start_and_pause_a_session_and_time_is_persisted(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=1000):
            started = self.store.start_goal_session(goal["id"])
        self.assertTrue(started["session_running"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=1017):
            paused = self.store.pause_goal_session(goal["id"])
            current = self.store.day()["goals"][0]
        self.assertEqual(paused["work_seconds"], 17)
        self.assertFalse(current["session_running"])
        self.assertEqual(current["work_seconds"], 17)
        self.assertEqual(current["session_history"][-1]["reason"], "owner_paused")

    def test_only_one_goal_session_runs_at_a_time(self):
        first = self.add("Write the tests")
        second = self.add("Review the UI")
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F._dt, "datetime", DuringWorkday), mock.patch.object(F.time, "time", return_value=2000):
            self.store.start_goal_session(first["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F._dt, "datetime", DuringWorkday), mock.patch.object(F.time, "time", return_value=2030):
            self.store.start_goal_session(second["id"])
            rows = {g["id"]: g for g in self.store.day()["goals"]}
        self.assertFalse(rows[first["id"]]["session_running"])
        self.assertEqual(rows[first["id"]]["work_seconds"], 30)
        self.assertEqual(rows[first["id"]]["session_history"][-1]["reason"], "switched_goal")
        self.assertTrue(rows[second["id"]]["session_running"])

    def test_postponing_pauses_and_resuming_preserves_accumulated_work(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=3000):
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=3025):
            item = self.store.postpone_goal(goal["id"])
            self.assertEqual(item["work_seconds"], 25)
            self.assertIsNone(item["session_started_at"])
            resumed = self.store.resume_postponed(item["id"])
        self.assertEqual(resumed["work_seconds"], 25)
        self.assertIsNone(resumed["session_started_at"])

    def test_manual_workday_close_pauses_every_running_goal(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=4000):
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=4060):
            self.store.close_workday()
            current = self.store.day()["goals"][0]
        self.assertFalse(current["session_running"])
        self.assertEqual(current["work_seconds"], 60)
        self.assertEqual(current["session_history"][-1]["reason"], "workday_closed")

    def test_dropped_goal_keeps_its_work_session_history(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=4500):
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=4515):
            self.store.remove_goal(goal["id"])
        dropped = self.store._load()["dropped"][-1]
        self.assertEqual(dropped["work_seconds"], 15)
        self.assertEqual(dropped["session_history"][-1]["reason"], "goal_removed")

    def test_goal_completion_closes_the_session_and_keeps_the_duration(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=5000):
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=5012):
            finished = self.store.finish_goal(goal["id"], {"try": 0, "read": 0})
        self.assertEqual(finished["work_seconds"], 12)
        self.assertEqual(finished["session_history"][-1]["reason"], "goal_completed")

    def test_natural_workday_end_caps_a_running_session_at_the_configured_end(self):
        goal = self.add()
        start = F._dt.datetime(2026, 12, 29, 16, 30).timestamp()
        end = F._dt.datetime(2026, 12, 29, 18, 0).timestamp()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", DuringWorkday), mock.patch.object(F.time, "time", return_value=start):
            self.store.set_workday("09:00", "17:00", [1])
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", DuringWorkday), mock.patch.object(F.time, "time", return_value=F._dt.datetime(2026, 12, 29, 16, 59).timestamp()):
            self.store.heartbeat_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", AfterWorkday), mock.patch.object(F.time, "time", return_value=end):
            current = self.store.day()["goals"][0]
        self.assertFalse(current["session_running"])
        self.assertEqual(current["work_seconds"], 30 * 60)
        self.assertEqual(current["session_history"][-1]["reason"], "workday_end")

    def test_dashboard_exposes_manual_timer_and_backend_routes(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "dashboard" / "goals.js").read_text(encoding="utf-8")
        html = (root / "dashboard" / "goals.html").read_text(encoding="utf-8")
        bridge = (root / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        self.assertIn("Start work timer", page)
        self.assertIn("Pause work timer", page)
        self.assertIn("Session time:", page)
        self.assertIn("effortByGoal.get(g.id)", page)
        self.assertIn("Tracked activity:", page)
        self.assertIn('id="workday-days"', html)
        self.assertIn('"/api/focus/session/start"', page)
        self.assertIn('"/api/focus/session/pause"', page)
        self.assertIn('path == "/api/focus/session/start"', bridge)
        self.assertIn('path == "/api/focus/session/pause"', bridge)
        self.assertIn('path == "/api/focus/session/heartbeat"', bridge)
        manifest = (root / "extension" / "manifest.json").read_text(encoding="utf-8")
        background = (root / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('"idle"', manifest)
        self.assertIn("chrome.idle.queryState(300", background)
        self.assertIn('"/api/focus/session/heartbeat"', background)
        self.assertIn('if (await isDhritiStopped())', background)
        self.assertIn('node.dataset.pauseReason', page)

    def test_missing_activity_heartbeat_stops_counting_after_grace_period(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=7000):
            self.store.start_goal_session(goal["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=7300):
            current = self.store.day()["goals"][0]
        self.assertFalse(current["session_running"])
        self.assertEqual(current["work_seconds"], 180)
        self.assertEqual(current["session_history"][-1]["reason"], "activity_heartbeat_lost")

    def test_session_start_is_refused_after_a_configured_workday(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", AfterWorkday):
            self.store.set_workday("09:00", "17:00", [1])
            with self.assertRaisesRegex(ValueError, "open workday"):
                self.store.start_goal_session(goal["id"])


if __name__ == "__main__":
    unittest.main()
