"""Explicit cross-day postponement and carried-goal review (2026-12-29)."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dhriti import focus as F


class TestPostponedGoals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dhriti-postponed-")
        self.store = F.FocusStore(Path(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add(self, text="Finish the report"):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            return self.store.add_goal(text)["goals"][0]

    def test_postpone_moves_goal_out_of_today_and_keeps_reason(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            item = self.store.postpone_goal(goal["id"], "Waiting for the data")
            day = self.store.day()
        self.assertEqual(day["goals"], [])
        self.assertEqual(len(day["postponed"]), 1)
        self.assertEqual(day["postponed"][0]["id"], item["id"])
        self.assertEqual(day["postponed"][0]["postponed_reason"], "Waiting for the data")
        self.assertEqual(day["postponed"][0]["status"], "postponed")

    def test_postponed_goal_can_be_resumed_into_today(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            item = self.store.postpone_goal(goal["id"])
            resumed = self.store.resume_postponed(item["id"])
            day = self.store.day()
        self.assertEqual(resumed["text"], goal["text"])
        self.assertEqual(resumed["source"], "resumed")
        self.assertEqual([g["text"] for g in day["goals"]], [goal["text"]])
        self.assertEqual(day["postponed"], [])

    def test_resume_refuses_to_duplicate_an_active_goal(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            item = self.store.postpone_goal(goal["id"])
            self.store.add_goal(goal["text"])
            with self.assertRaisesRegex(ValueError, "already active"):
                self.store.resume_postponed(item["id"])
        self.assertEqual(len(self.store.postponed()), 1)

    def test_drop_and_delete_are_distinct_actions(self):
        goal = self.add("Prepare the slides")
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            dropped = self.store.postpone_goal(goal["id"])
            self.store.drop_postponed(dropped["id"], "No longer needed")
            self.assertEqual(self.store.postponed(), [])
        self.assertEqual(self.store._load()["dropped"][-1]["reason"], "No longer needed")

        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            goal = self.store.add_goal("Review the notes")["goals"][0]
            deleted = self.store.postpone_goal(goal["id"])
            self.store.delete_postponed(deleted["id"])
        self.assertEqual(self.store.postponed(), [])

    def test_carried_goal_is_exposed_until_owner_acknowledges_it(self):
        with mock.patch.object(F, "_today", return_value="2026-12-28"):
            self.store.add_goal("Complete the chapter")
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            day = self.store.day()
            self.assertEqual(len(day["carry_notice"]), 1)
            goal = day["carry_notice"][0]
            self.store.acknowledge_carried(goal["id"])
            day = self.store.day()
        self.assertEqual(day["carry_notice"], [])
        self.assertTrue(day["goals"][0]["carry_acknowledged"])

    def test_similarity_suggests_a_related_postponed_goal_without_merging(self):
        goal = self.add("Finish the SQL assignment")
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            item = self.store.postpone_goal(goal["id"])
            matches = self.store.similar_goals("Complete SQL assignment")
        self.assertTrue(matches)
        self.assertEqual(matches[0]["id"], item["id"])
        self.assertEqual(matches[0]["status"], "postponed")
        self.assertEqual(len(self.store.postponed()), 1)

    def test_similarity_is_local_and_returns_no_match_for_unrelated_text(self):
        self.add("Prepare the maths chapter")
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            self.assertEqual(self.store.similar_goals("Call the electricity provider"), [])

    def test_single_shared_keyword_does_not_create_a_weak_match(self):
        self.add("Study SQL deeply")
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            self.assertEqual(self.store.similar_goals("Buy SQL software"), [])

    def test_resume_date_is_validated(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
                self.store.postpone_goal(goal["id"], resume_on="tomorrow")

    def test_postponed_goal_can_be_scheduled_and_rescheduled(self):
        goal = self.add()
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            item = self.store.postpone_goal(goal["id"])
            scheduled = self.store.schedule_postponed(item["id"], "2026-12-31")
            self.assertEqual(scheduled["resume_on"], "2026-12-31")
            cleared = self.store.schedule_postponed(item["id"], "")
        self.assertEqual(cleared["resume_on"], "")

    def test_resume_requires_an_existing_postponed_item(self):
        with mock.patch.object(F, "_today", return_value="2026-12-29"):
            with self.assertRaisesRegex(ValueError, "no longer available"):
                self.store.resume_postponed("missing")


if __name__ == "__main__":
    unittest.main()
