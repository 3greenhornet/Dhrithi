"""When Dhriti does not answer, the way out is written where the trouble shows
itself: the banner names the exact steps, Dhriti.bat registers the launcher so
the browser's Repair starts the program by itself, and the dashboard carries the
controls in its own Help card — nothing that matters is reachable only through
the popup. The manual answers the questions the operator actually asked (where
the icon is; why the two health messages can both be true)."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8", errors="replace")


class TestTheBanner(unittest.TestCase):
    def setUp(self):
        self.js = read("dashboard", "nav.js")

    def test_names_the_puzzle_piece_and_pinning(self):
        self.assertIn("puzzle-piece", self.js)
        self.assertIn("pinning it once", self.js)

    def test_names_the_repair_and_the_bat(self):
        self.assertIn("Repair", self.js)
        self.assertIn("Dhriti.bat", self.js)

    def test_says_it_keeps_asking_and_nothing_is_lost(self):
        self.assertIn("keeps asking", self.js)
        self.assertIn("Nothing was lost", self.js)


class TestTheLauncherRegistration(unittest.TestCase):
    def setUp(self):
        self.bat = read("Dhriti.bat")

    def test_dhriti_bat_registers_the_launcher_itself(self):
        self.assertIn("native_host", self.bat)
        self.assertIn("--install", self.bat)

    def test_the_start_stays_silent_and_windowless(self):
        self.assertIn("pythonw", self.bat)

    def test_the_native_host_can_start_a_dead_daemon(self):
        host = read("dhriti", "native_host.py")
        self.assertIn('"start"', host)          # cmd: start spawns daemon and sidecar
        self.assertIn("find_extension_ids", host)  # ids found, no terminal needed


class TestTheHelpCardInTheDashboard(unittest.TestCase):
    def setUp(self):
        self.html = read("dashboard", "tester.html")
        self.js = read("dashboard", "settings.js")

    def test_the_when_it_does_not_answer_card_leads_help(self):
        self.assertIn("When Dhriti does not answer", self.html)
        self.assertIn("puzzle-piece", self.html)

    def test_stop_is_in_the_dashboard_too_two_presses(self):
        self.assertIn('id="stop-all"', self.html)
        self.assertIn("stop-all", self.js)
        self.assertIn("Press again to stop", self.js)
        self.assertIn("/api/daemon/stop", self.js)

    def test_restart_stays(self):
        self.assertIn('id="restart"', self.html)

    def test_exam_and_holds_are_pointed_at(self):
        self.assertIn("Before an exam", self.html)
        self.assertIn("how long it holds", self.html)


class TestTheManualAnswersHim(unittest.TestCase):
    def setUp(self):
        self.guide = read("USER_GUIDE.md")

    def test_where_the_icon_is(self):
        self.assertIn("Where is the Dhriti icon", self.guide)
        self.assertIn("puzzle-piece", self.guide)

    def test_what_repair_really_does(self):
        self.assertIn("What Repair really does", self.guide)
        self.assertIn("launcher", self.guide)

    def test_the_sync_question_answered(self):
        self.assertIn("but the popup said everything works", self.guide)
        self.assertIn("self-check result, not a right-now claim", self.guide)

    def test_the_console_window_warning(self):
        self.assertIn("closing that black window stops Dhriti", self.guide)


class TestTheInterviewDocument(unittest.TestCase):
    def setUp(self):
        self.doc = read("docs", "design", "INTERVIEW_STORIES.md")

    def test_thirteen_stories(self):
        for story in ("The greeting that summoned", "A greeting was judged",
                      "The sidebar that was not a feed", "Watch Later ate the likes",
                      "Paying twice", "A guess and a click looked the same",
                      "Two programs on one port", "The mechanism behind the terminal",
                      "The program that died quietly", "The exam trap",
                      "were not changes", "LiteLLM", "The exam that has not been taken"):
            self.assertIn(story, self.doc, story)
        self.assertEqual(self.doc.count("\n## "), 13)

    def test_every_story_names_where_it_lives(self):
        for block in self.doc.split("\n## ")[1:]:
            self.assertIn("`", block, block.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
