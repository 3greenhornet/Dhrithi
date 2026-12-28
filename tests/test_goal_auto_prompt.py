"""Regression tests for goal-presence auto-monitoring across browser surfaces."""
from pathlib import Path
import unittest

from dhriti.focus import DEFAULT_LIMITS


ROOT = Path(__file__).resolve().parents[1]


class TestGoalAwareMonitoring(unittest.TestCase):
    def test_default_attention_threshold_is_three_consecutive_checks(self):
        self.assertEqual(DEFAULT_LIMITS["chat_in_a_row"], 3)
        self.assertEqual(DEFAULT_LIMITS["search_in_a_row"], 3)

    def test_goal_presence_upgrades_ai_chat_watch_to_non_blocking_prompt(self):
        js = (ROOT / "extension" / "chatguard_content.js").read_text(encoding="utf-8")
        self.assertIn('return { level: "on", goalAuto: true };', js)
        self.assertIn('const policy = await goalAwareLevel(), lv = policy.level, goalAutoPrompt = policy.goalAuto;', js)
        self.assertIn('if (lv === "on" && !goalAutoPrompt && node) fold(node, j);', js)
        self.assertIn('if (F) F.prompt({ mode: "banner", surface: "chat"', js)

    def test_goal_presence_upgrades_search_watch_without_overriding_off(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('const goalAutoPrompt = activeGoal && configured === "watch";', js)
        self.assertIn('const lvl = goalAutoPrompt ? "on" : configured;', js)

    def test_goal_presence_does_not_pause_youtube_automatically(self):
        js = (ROOT / "extension" / "youtube_chain.js").read_text(encoding="utf-8")
        self.assertIn('const goalAutoPrompt = configuredLevel === "watch" && await hasActiveGoal();', js)
        self.assertIn('if (!goalAutoPrompt) v.pause();', js)


if __name__ == "__main__":
    unittest.main()
