"""Proactive Butler delivery is gated by Butler duty and the owner's chosen features."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestProactiveButlerWiring(unittest.TestCase):
    def test_extension_checks_butler_duty_before_speaking(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('butlerApi("/api/now/butler", { status: true })', js)
        self.assertIn("if (!duty.enabled) return;", js)
        self.assertIn('levelOf(tester, "guidance") === "off"', js)

    def test_no_goal_invitation_is_limited_to_springboard_and_is_not_a_block(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('levelOf(tester, "springboard") === "on"', js)
        self.assertIn("Shall we set a goal?", js)
        self.assertIn("Nothing is being blocked or judged", js)
        self.assertIn("dhriti_butler_no_goal_day", js)

    def test_carried_goal_notification_uses_the_existing_carry_notice(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn("focus.carry_notice || []", js)
        self.assertIn('title: "A goal has been carried forward"', js)
        self.assertIn('"/goals"', js)
        self.assertIn("dhriti_butler_carry_ids", js)

    def test_butler_status_endpoint_does_not_generate_drafts(self):
        bridge = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        self.assertIn('if p.get("status"):', bridge)
        self.assertIn('{"ok": True, "enabled": bool(b._mind().get("enabled", True))}', bridge)


if __name__ == "__main__":
    unittest.main()
