"""Static integration checks for workday choices, MyDay evidence, and Springboard threshold."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestGoalWorkdayUI(unittest.TestCase):
    def test_workday_days_are_explicit_and_accessibly_named(self):
        html = (ROOT / "dashboard" / "goals.html").read_text(encoding="utf-8")
        js = (ROOT / "dashboard" / "goals.js").read_text(encoding="utf-8")
        self.assertIn('id="workday-days"', html)
        self.assertIn('aria-label="Working days"', html)
        for day in range(7):
            self.assertIn(f'value="{day}"', html)
        self.assertIn('[data-workday-day]', js)
        self.assertIn('working_days });', js)

    def test_active_goal_time_comes_from_myday_and_is_not_claimed_as_a_stopwatch(self):
        js = (ROOT / "dashboard" / "goals.js").read_text(encoding="utf-8")
        service = (ROOT / "dhriti" / "my_day.py").read_text(encoding="utf-8")
        self.assertIn('post("/api/screen/day", { day: "" })', js)
        self.assertIn('effortByGoal.get(g.id)', js)
        self.assertIn("Tracked activity:", js)
        self.assertIn("not a stopwatch", js)
        self.assertIn("def goal(self, g:", service)


class TestSpringboardThreshold(unittest.TestCase):
    def test_two_unconfirmed_topic_jumps_trigger_butler_question(self):
        trail = (ROOT / "dhriti" / "trail.py").read_text(encoding="utf-8")
        focus_bar = (ROOT / "extension" / "focus_bar.js").read_text(encoding="utf-8")
        self.assertIn("JUMPS = 2", trail)
        self.assertIn("jumps >= ask", trail)
        self.assertIn("not_goal_chat", trail) if False else None
        self.assertIn("no_goal_chat", trail)
        self.assertIn("I cannot call this off-course", focus_bar)

    def test_no_goal_springboard_path_is_notice_only(self):
        trail = (ROOT / "dhriti" / "trail.py").read_text(encoding="utf-8")
        focus_bar = (ROOT / "extension" / "focus_bar.js").read_text(encoding="utf-8")
        self.assertIn('all(e["surface"] == "chat" and e["mark"] == "none" for e in stretch)', trail)
        self.assertIn("No block, pause, or answer-folding action", focus_bar)
        self.assertIn("As you have set no goal today, I cannot call this off-course", focus_bar)


if __name__ == "__main__":
    unittest.main()
