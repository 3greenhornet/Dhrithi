"""Tests for dhriti/prompt_stance.py (validated against real Takeout failure modes)."""
import unittest

from dhriti.prompt_stance import MetaStreakTracker, classify_stance


class TestPromptStance(unittest.TestCase):
    def test_poster_special_guests_is_not_meta_validation(self):
        # Real false positive caught in 3,425 Gemini prompts!
        r = classify_stance("no need for photos or symbols just an artistic poster, and no need to highlight the special guests.")
        self.assertNotEqual(r.stance, "meta_validation")

    def test_detects_real_meta_validation_and_audit_seeking(self):
        self.assertEqual(classify_stance("Are these good or kind of unique ideas for my placements").stance, "meta_validation")
        self.assertEqual(classify_stance("are you taking shortcuts or lazy approaches in this project?").stance, "meta_validation")
        self.assertEqual(classify_stance("evaluate my github repo and find more gaps").stance, "meta_validation")

    def test_recognizes_studying_even_without_ide(self):
        self.assertEqual(classify_stance("Explain the principles of Scientific Management in easy way").stance, "participant_study")
        self.assertEqual(classify_stance("Find the time complexity of T(n) = T(n-5) + n^2 a. O(nlogn) b. O(n^3)").stance, "participant_study")
        self.assertEqual(classify_stance("Write a C program to read elements in a matrix and multiply them").stance, "participant_study")
        self.assertEqual(classify_stance("teach me this project, I don't understand how bridge.py works").stance, "participant_study")

    def test_detects_concrete_building_debugging(self):
        self.assertEqual(classify_stance("NameError: name 'Path' is not defined on line 42").stance, "building_concrete")

    def test_meta_streak_fires_on_3_in_a_row_and_resets_on_study(self):
        tr = MetaStreakTracker()
        self.assertFalse(tr.observe("is my project unique?", 0).prompt_user)
        self.assertFalse(tr.observe("evaluate my repo and tell me what you think", 120).prompt_user)
        m3 = tr.observe("are you taking shortcuts or lazy approaches?", 240)
        self.assertTrue(m3.prompt_user)
        self.assertEqual(m3.streak, 3)
        # Switching to actual studying resets the avoidance streak!
        reset = tr.observe("explain how HashMap collision works in Core Java", 300)
        self.assertFalse(reset.prompt_user)
        self.assertEqual(reset.streak, 0)


if __name__ == "__main__":
    unittest.main()
