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
        self.assertIn('if(iv.setting==="on"&&!goalAutoPrompt&&node)', js)
        self.assertIn('fold(node,j,iv)', js.replace(" ", ""))
        self.assertIn('streak===2&&streak<threshold', js.replace(" ", ""))
        self.assertIn('F.butler(', js)
        self.assertIn('Your current setting is Watch', js)

    def test_goal_chat_warns_after_two_off_goal_replies_and_respects_setting(self):
        js = (ROOT / "extension" / "chatguard_content.js").read_text(encoding="utf-8")
        self.assertIn('streak===2&&streak<threshold', js.replace(" ", ""))
        self.assertIn('fold(node,j,iv)', js.replace(" ", ""))
        self.assertIn('Your current setting is Watch', js)
        self.assertIn('Show this answer', js)
        bridge = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        self.assertIn('out["intervention"]', bridge)
        self.assertIn('stage = str(payload.get("stage")', bridge)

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
