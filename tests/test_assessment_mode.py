"""Assessment mode: the exam-safe state has one door from the popup and two from
the folder, and each part lifts only what is Dhriti's own.

These tests pin the surfaces — the files the operator double-clicks and the
popup's one button — because the Windows parts cannot run here; the guard script
itself is exercised by tests/test_windows_guard.py on a Windows machine. What
they hold to: nothing is deleted by exam mode, the lock is disabled (not merely
stopped, it re-applies every two minutes), the clean stop route is used before
any force, and the manual names every hold with its button."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8", errors="replace")


class TestExamModeBat(unittest.TestCase):
    def setUp(self):
        self.text = read("Exam-Mode.bat")

    def test_stops_the_daemon_its_own_clean_way_first(self):
        self.assertIn("/api/daemon/stop", self.text)

    def test_force_stops_whatever_is_left(self):
        self.assertIn("Stop-Process", self.text)

    def test_the_windows_lock_is_paused_through_the_guard_script(self):
        self.assertIn("exam-guard.ps1", self.text)

    def test_says_the_one_browser_step(self):
        self.assertIn("chrome://extensions", self.text)
        self.assertIn("Exam-Over.bat", self.text)

    def test_deletes_nothing(self):
        for gone in ("Remove-Item", "rmdir", "del ", "Unregister-ScheduledTask"):
            self.assertNotIn(gone, self.text, gone)


class TestExamOverBat(unittest.TestCase):
    def setUp(self):
        self.text = read("Exam-Over.bat")

    def test_brings_the_windows_lock_back_through_the_guard_script(self):
        self.assertIn("exam-guard.ps1", self.text)
        self.assertIn("-Back", self.text)

    def test_starts_dhriti_the_usual_way(self):
        self.assertIn("Dhriti.bat", self.text)

    def test_deletes_nothing(self):
        for gone in ("Remove-Item", "rmdir", "del ", "Unregister-ScheduledTask"):
            self.assertNotIn(gone, self.text, gone)


class TestExamGuardScript(unittest.TestCase):
    def setUp(self):
        self.text = read("integrations", "windows", "exam-guard.ps1")

    def test_disables_the_task_not_merely_stops_it(self):
        # the guard's task re-applies every two minutes, so a stop alone
        # would see the rules return in the middle of an exam
        self.assertIn("Disable-ScheduledTask", self.text)

    def test_clears_only_through_the_guards_own_clear(self):
        self.assertIn("-Clear", self.text)
        self.assertIn("'Dhriti Guard'", self.text)
        self.assertNotIn("Remove-Item", self.text)
        self.assertNotIn("Unregister-ScheduledTask", self.text)

    def test_back_enables_and_starts_the_task(self):
        self.assertIn("Enable-ScheduledTask", self.text)
        self.assertIn("Start-ScheduledTask", self.text)

    def test_asks_windows_for_permission_itself_only_when_there_is_work(self):
        self.assertIn("-Verb RunAs", self.text)
        self.assertIn("nothing to lift", self.text)

    def test_lifts_the_research_hosts_block_too_when_it_was_applied(self):
        self.assertIn("hosts\\APPLIED", self.text)
        self.assertIn("hosts-block.ps1", self.text)


class TestThePopupsExamButton(unittest.TestCase):
    def setUp(self):
        self.js = read("extension", "popup.js")
        self.html = read("extension", "popup.html")

    def test_the_button_stands_in_the_footer_next_to_stop(self):
        self.assertIn('id="exam-btn"', self.html)
        self.assertIn("Before an exam", self.html)

    def test_two_presses_like_stop(self):
        self.assertIn('$("exam-btn")', self.js)
        self.assertIn("examArmed", self.js)
        self.assertIn("Press again for the exam", self.js)

    def test_stops_the_daemon_the_clean_way_and_says_the_windows_lock(self):
        self.assertIn('ask({ type: "STOP_ALL" })', self.js)
        self.assertIn("images_policy", self.js)      # asks the guard is installed before stopping
        background = read("extension", "background.js")
        self.assertIn('msg.type === "STOP_ALL"', background)
        self.assertIn("stopAllExtensionBlocking()", background)
        self.assertIn('"/api/daemon/stop"', background)  # the worker performs the clean daemon stop
        self.assertIn("Exam-Mode.bat", self.js)
        self.assertIn("Exam-Over.bat", self.js)

    def test_opens_the_browsers_own_page_for_the_one_switch(self):
        self.assertIn("chrome://extensions/?id=", self.js)


class TestTheManualNamesItAll(unittest.TestCase):
    def setUp(self):
        self.guide = read("USER_GUIDE.md")

    def test_the_exam_section_with_both_ways_and_the_way_back(self):
        self.assertIn("Before an online exam", self.guide)
        self.assertIn("Exam-Mode.bat", self.guide)
        self.assertIn("Exam-Over.bat", self.guide)

    def test_the_holds_table_names_every_hold_with_its_button(self):
        self.assertIn("When something holds you, and where the button is", self.guide)
        for hold in ("A mark on a page", "The locked list", "Timed sites",
                     "A promise", "A sealed day", "Pause", "The Windows lock"):
            self.assertIn(hold, self.guide, hold)

    def test_the_two_new_faq_entries(self):
        self.assertIn("online assessment is coming", self.guide)
        self.assertIn("cannot find the button", self.guide)

    def test_the_honest_word_about_the_real_exam(self):
        self.assertIn("not yet been tried in a real proctored exam", self.guide)


if __name__ == "__main__":
    unittest.main()
