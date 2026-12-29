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

    def test_event_notices_are_not_disabled_by_the_separate_guidance_switch(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        notices = js.index("await butlerDailyNotices(tester);")
        guidance = js.index('if (levelOf(tester, "guidance") === "off") return;', notices)
        self.assertLess(notices, guidance)

    def test_due_postponed_work_is_a_reminder_not_an_automatic_goal(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('g.resume_on <= today', js)
        self.assertIn("They remain postponed until you choose to bring one back", js)
        self.assertIn('"/api/parked"', js)

    def test_workday_end_and_parked_thoughts_have_live_destinations(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('title: "Your work window has ended"', js)
        self.assertIn('title: "A parked thought is waiting"', js)
        self.assertIn(' + "/parked"', js)
        bridge = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/focus/end_workday"', bridge)
        self.assertIn('path == "/api/focus/workday"', bridge)


    def test_workday_ui_persists_selected_weekdays(self):
        html = (ROOT / "dashboard" / "goals.html").read_text(encoding="utf-8")
        js = (ROOT / "dashboard" / "goals.js").read_text(encoding="utf-8")
        self.assertIn('id="workday-days"', html)
        for day in range(7):
            self.assertIn(f'value="{day}"', html)
        self.assertIn('querySelectorAll(\'input[type="checkbox"]:checked\')', js)
        self.assertIn('working_days });', js)

    def test_topic_comparison_does_not_survive_a_browser_restart(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('chrome.storage.session.get("dhriti_butler_foreground_topic")', js)
        self.assertIn('chrome.storage.session.set({ dhriti_butler_foreground_topic:', js)

    def test_manual_workday_close_also_triggers_end_review(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('const isDayEnd = windowState === "ended" || windowState === "closed";', js)
        self.assertIn('if (isDayEnd && noticeState.dhriti_butler_workday_end_day !== today)', js)

    def test_topic_switch_is_a_question_not_an_automatic_off_goal_verdict(self):
        js = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('title: "A change of topic"', js)
        self.assertIn("I cannot tell from a tab switch alone whether this is unrelated", js)
        self.assertIn('buttons: [{ title: "Yes, intentional" }, { title: "Review my goal" }]', js)
        self.assertIn('levelOf(tester, "springboard") !== "on"', js)

    def test_completed_goals_archive_after_30_days_and_can_be_deleted(self):
        focus = (ROOT / "dhriti" / "focus.py").read_text(encoding="utf-8")
        page = (ROOT / "dashboard" / "goals.js").read_text(encoding="utf-8")
        self.assertIn("30 * 86400", focus)
        self.assertIn('d.setdefault("archived", [])', focus)
        self.assertIn('"/api/focus/delete_history"', page)

if __name__ == "__main__":
    unittest.main()
