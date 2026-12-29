"""The extension exposes a truthful browser-notification self-test."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestButlerNotificationSelfTest(unittest.TestCase):
    def test_popup_has_a_test_button_and_accessible_result(self):
        html = (ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
        js = (ROOT / "extension" / "popup.js").read_text(encoding="utf-8")
        self.assertIn('id="btn-butler-test"', html)
        self.assertIn('id="butler-test-msg"', html)
        self.assertIn("TEST_BUTLER_NOTIFICATION", js)
        self.assertIn("The browser accepted the notification request", js)

    def test_background_restricts_self_test_to_its_popup_and_reports_platform_error(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn("TEST_BUTLER_NOTIFICATION", js)
        self.assertIn('sender.url.endsWith("/popup.html")', js)
        self.assertIn("chrome.notifications.create(id", js)
        self.assertIn("chrome.runtime.lastError", js)
        self.assertIn("butler-test|", js)


if __name__ == "__main__":
    unittest.main()
