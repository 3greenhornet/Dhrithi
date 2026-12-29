"""Owner-controlled workday boundaries and honest elapsed-goal age."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dhriti import focus as F


class WorkdayStart(F._dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 29, 10, 15)


class WorkdayAfternoon(F._dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 29, 16, 30)


class WorkdayClosed(F._dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 29, 18, 5)


class TestWorkdayLifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dhriti-workday-")
        self.store = F.FocusStore(Path(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_workday_window_uses_local_clock_and_reports_active_state(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayAfternoon):
            saved = self.store.set_workday("09:00", "17:00")
            day = self.store.day()
        self.assertEqual(saved["start"], "09:00")
        self.assertEqual(saved["end"], "17:00")
        self.assertEqual(saved["clock"], "computer local time")
        self.assertEqual(day["workday_status"]["state"], "active")

    def test_workday_validation_requires_a_pair_and_valid_times(self):
        with self.assertRaisesRegex(ValueError, "both"):
            self.store.set_workday("09:00", "")
        with self.assertRaisesRegex(ValueError, "HH:MM"):
            self.store.set_workday("9am", "17:00")
        with self.assertRaisesRegex(ValueError, "cannot be the same"):
            self.store.set_workday("09:00", "09:00")
        with self.assertRaisesRegex(ValueError, "overnight windows"):
            self.store.set_workday("22:00", "06:00")
        with self.assertRaisesRegex(ValueError, "at least one working day"):
            self.store.set_workday("09:00", "17:00", [])

    def test_end_workday_is_idempotent_and_preserves_unfinished_goals(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayAfternoon):
            self.store.add_goal("Finish the chapter")
            first = self.store.close_workday()
            second = self.store.close_workday()
            day = self.store.day()
        self.assertEqual(first["closed_at"], second["closed_at"])
        self.assertEqual(first["unfinished_count"], 1)
        self.assertEqual(len(day["goals"]), 1)
        self.assertEqual(day["workday_status"]["state"], "closed")

    def test_owner_can_reopen_a_closed_workday(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayAfternoon):
            self.store.set_workday("09:00", "17:00")
            self.store.close_workday()
            self.assertTrue(self.store.reopen_workday())
            self.assertFalse(self.store.reopen_workday())
            self.assertEqual(self.store.day()["workday_status"]["state"], "active")

    def test_ended_window_is_distinct_from_manually_closed_day(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayClosed):
            self.store.set_workday("09:00", "17:00")
            self.assertEqual(self.store.day()["workday_status"]["state"], "ended")

    def test_goal_elapsed_time_is_calendar_age_not_active_work_time(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayStart):
            self.store.add_goal("Prepare the report")
        with mock.patch.object(F, "_today", return_value="2026-12-29"), \
             mock.patch.object(F._dt, "datetime", WorkdayAfternoon):
            goal = self.store.day()["goals"][0]
        self.assertEqual(goal["elapsed_total_hours"], 6)
        self.assertEqual(goal["elapsed_days"], 0)
        self.assertIn("created_at", goal)

    def test_completed_goal_is_archived_after_30_days_not_deleted(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            goal = self.store.add_goal("Finish the report")["goals"][0]
            self.store.finish_goal(goal["id"], {"try": 0, "read": 0})
            data = self.store._load()
            data["finished"][0]["at"] = F.time.time() - 31 * 86400
            self.store._save(data)
            day = self.store.day()
        self.assertEqual(self.store.finished(), [])
        self.assertEqual(day["archived"][0]["text"], "Finish the report")
        self.assertEqual(day["archive_notice"]["count"], 1)

    def test_owner_can_immediately_delete_an_archived_goal_history(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            goal = self.store.add_goal("Finish the report")["goals"][0]
            self.store.finish_goal(goal["id"], {"try": 0, "read": 0})
            data = self.store._load()
            data["finished"][0]["at"] = F.time.time() - 31 * 86400
            self.store._save(data)
            archived = self.store.day()["archived"][0]
            removed = self.store.delete_goal_history(archived["id"])
            self.assertEqual(removed["text"], "Finish the report")
            self.assertEqual(self.store.day()["archived"], [])


if __name__ == "__main__":
    unittest.main()
