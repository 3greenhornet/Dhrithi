"""Regression checks for keyboard access to the weeks map and accurate activity labels."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestWeeksMapAccessibility(unittest.TestCase):
    def test_interest_list_uses_selectable_buttons(self):
        js = (ROOT / "dashboard" / "map.js").read_text(encoding="utf-8")
        html = (ROOT / "dashboard" / "map.html").read_text(encoding="utf-8")

        self.assertIn('className: "int-pick"', js)
        self.assertIn('type: "button"', js)
        self.assertIn('aria: { pressed: i.id === at }', js)
        self.assertIn('onclick: () => pick(i.id)', js)
        self.assertIn('setAttribute("aria-pressed", String(i.id === at))', js)
        self.assertIn('Keyboard-accessible list of the same interests', html)
        self.assertIn('pick(at);', js)

    def test_interest_buttons_have_a_visible_keyboard_focus(self):
        css = (ROOT / "dashboard" / "thoughts.css").read_text(encoding="utf-8")
        self.assertIn(".int-pick:focus-visible", css)


class TestActivityLanguage(unittest.TestCase):
    def test_lessons_and_structured_study_are_not_defined_as_audience(self):
        html = (ROOT / "dashboard" / "day.html").read_text(encoding="utf-8").lower()
        self.assertIn("open-ended watching or reading", html)
        self.assertIn("structured learning or purposeful work", html)
        self.assertIn("worked examples and ai explanations", html)
        self.assertNotIn("lessons too", html)
        self.assertNotIn("question over a curiosity comes from groq", html)

    def test_online_analysis_is_not_described_as_guaranteed_local(self):
        html = (ROOT / "dashboard" / "day.html").read_text(encoding="utf-8").lower()
        self.assertIn("online ai provider", html)
        self.assertIn("does not guarantee that every step of analysis stayed on this device", html)
