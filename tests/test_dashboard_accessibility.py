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


class TestGuideSearchAccessibility(unittest.TestCase):
    def test_search_results_are_keyboard_buttons(self):
        js = (ROOT / "dashboard" / "guide.js").read_text(encoding="utf-8")
        self.assertIn('role: "button"', js)
        self.assertIn('tabIndex: 0', js)
        self.assertIn('e.key === "Enter" || e.key === " "', js)
        self.assertIn('aria: { label: `Open ${h.title}` }', js)


class TestTrailTimelineAccessibility(unittest.TestCase):
    def test_timeline_points_are_keyboard_buttons(self):
        js = (ROOT / "dashboard" / "noticed.js").read_text(encoding="utf-8")
        css = (ROOT / "dashboard" / "noticed.css").read_text(encoding="utf-8")
        self.assertIn('role: "group"', js)
        self.assertIn('role: "button", tabindex: "0", focusable: "true"', js)
        self.assertIn('e.key === "Enter" || e.key === " "', js)
        self.assertIn('c.addEventListener("click", activate)', js)
        self.assertIn('.map circle:focus-visible', css)


class TestFirstRunGuidanceAccessibility(unittest.TestCase):
    def test_first_run_steps_have_direct_routes_and_semantic_heading(self):
        html = (ROOT / "dashboard" / "guide.html").read_text(encoding="utf-8")
        self.assertIn('aria-labelledby="g-start-title"', html)
        self.assertIn('id="g-start-title"', html)
        for route in ("/goals", "/butler", "/parked", "/tester", "/guide#recipes", "/now", "/data"):
            self.assertIn(f'href="{route}"', html)
        self.assertIn("Dhriti.bat", html)
        self.assertIn("Repair", html)

    def test_workday_and_intervention_controls_keep_accessible_names(self):
        goals = (ROOT / "dashboard" / "goals.html").read_text(encoding="utf-8")
        receipt = (ROOT / "extension" / "blocked.html").read_text(encoding="utf-8")
        popup = (ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
        self.assertIn("<legend>Working days</legend>", goals)
        self.assertIn('aria-live="polite"', goals)
        self.assertIn('aria-label="Details of this intervention"', receipt)
        self.assertIn('aria-label="Recent Butler notification attempts"', popup)
        self.assertIn('role="status"', popup)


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
