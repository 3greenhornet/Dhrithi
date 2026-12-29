"""Owner-controlled goal work sessions are persisted and stop at goal/day boundaries."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dhriti import focus as F


class GoalWorkSessions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dhriti-goal-session-")
        self.store = F.FocusStore(Path(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add(self, text="Build the feature"):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            return self.store.add_goal(text)["goals"][0]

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
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=2000):
            self.store.start_goal_session(first["id"])
        with mock.patch.object(F, "_today", return_value="2026-12-29"), mock.patch.object(F.time, "time", return_value=2030):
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

    def test_session_start_is_refused_after_a_configured_workday(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            self.store.set_workday("09:00", "17:00", [1])
            with mock.patch.object(F._dt, "datetime") as dt:
                dt.now.return_value = F._dt.datetime(2026, 12, 29, 18, 0)
                dt.strptime = F._dt.datetime.strptime
                dt.fromisoformat = F._dt.datetime.fromisoformat
                dt.combine = F._dt.datetime.combine
                dt.time = F._dt.time
                dt.date = F._dt.date
                with self.assertRaisesRegex(ValueError, "open workday"):
                    self.store.start_goal_session(goal["id"])


if __name__ == "__main__":
    unittest.main()
