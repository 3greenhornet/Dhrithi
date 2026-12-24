"""What Dhriti is doing can be seen: every job tells when it ran and why it failed, and nothing hidden is told."""
import re
import tempfile
import time
import unittest
from pathlib import Path

from dhriti import works
from dhriti.record import Record
from dhriti.semantic import SidecarUnavailable
from dhriti.tester import TesterStore

ROOT = Path(__file__).resolve().parents[1]


class TestWorks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.st = TesterStore(self.home)
        for f in ("full_record", "chat_record", "record_private", "observer"):
            self.st.set_level(f, "on")

    def one(self, i):
        return next(j for j in works.now(self.home)["jobs"] if j["id"] == i)

    def test_a_job_is_seen_working_and_then_with_what_came_of_it(self):
        with works.job(self.home, "chats") as j:
            self.assertEqual(self.one("chats")["state"], "busy")
            j.said = "2 chats brought up to date"
        got = self.one("chats")
        self.assertEqual((got["state"], got["said"]), ("ready", "2 chats brought up to date"))
        self.assertEqual(works.pulse(self.home)["trouble"], [])

    def test_a_failure_is_told_in_plain_words_and_does_not_end_the_loop(self):
        for _ in range(2):
            with works.job(self.home, "observer"):
                raise SidecarUnavailable("x")
        got = self.one("observer")
        self.assertEqual((got["state"], got["failed"]), ("trouble", "the model on this laptop did not answer"))
        self.assertEqual([t["id"] for t in works.pulse(self.home)["trouble"]], ["observer"])
        with works.job(self.home, "observer"):
            pass
        self.assertEqual(self.one("observer")["state"], "ready")

    def test_switched_off_is_no_trouble_and_names_its_switch(self):
        self.st.set_level("observer", "off")
        self.assertEqual((self.one("observer")["state"], self.one("observer")["off"]), ("off", ["The observer"]))

    def test_a_round_that_asked_nothing_does_not_wipe_a_failure(self):
        """Groq fails, then ten minutes pass in which nothing is asked: the page must still say that it is broken."""
        from unittest import mock
        from dhriti import observer
        with mock.patch("dhriti.intent.IntentService"), mock.patch("dhriti.thought.Thoughts") as T:
            T.return_value.think.side_effect = OSError("down")
            for _ in range(2):
                observer._think(self.home, {"trail_links": "on"}, mock.Mock())
            self.st.set_level("trail_links", "on")
            self.assertEqual(self.one("sentence")["state"], "trouble")
            T.return_value.think.side_effect = None
            T.return_value.think.return_value = 0
            observer._think(self.home, {"trail_links": "on"}, mock.Mock())
            self.assertEqual(self.one("sentence")["state"], "trouble")

    def test_the_same_again_is_one_line(self):
        for _ in range(5):
            works.did(self.home, "chats", failed="it did not work")
        self.assertEqual(len([x for x in works.now(self.home)["feed"] if x["kind"] == "job"]), 1)

    def test_what_is_hidden_or_private_is_named_without_its_words(self):
        r = Record(self.home)
        r.item("PRIVATEWORD in a window", "search", "Google", True)
        r.item("HIDDENWORD thing", "search", "Google", hidden=True)
        r.item("LISTEDWORD thing", "search", "Google")
        r.step(r.item("how do bees winter", "search", "Google"), "subject", "laptop", "Biology")
        got = works.now(self.home, lambda t: "LISTEDWORD" in (t or ""))
        self.assertIsNone(re.search("PRIVATEWORD|HIDDENWORD|LISTEDWORD", str(got)))
        self.assertEqual(len(got["feed"]), 4)
        self.assertIn({"what": "subject", "by": "laptop", "said": "Biology"}, next(x for x in got["feed"] if x["text"])["read"])

    def test_it_is_remembered_across_a_restart(self):
        works.did(self.home, "chats", "1 chat brought up to date")
        works._state.clear()
        self.assertEqual(self.one("chats")["said"], "1 chat brought up to date")

    def test_every_page_has_the_same_doors(self):
        for p in (ROOT / "dashboard").glob("*.html"):
            t = p.read_text(encoding="utf-8")
            self.assertIn('src="/nav.js"', t, p.name)
        nav = (ROOT / "dashboard" / "nav.js").read_text(encoding="utf-8")
        for p in (ROOT / "dashboard").glob("*.html"):
            self.assertIn('"/%s"' % {"index": "dashboard"}.get(p.stem, p.stem), nav)
        pop = (ROOT / "extension" / "popup.js").read_text(encoding="utf-8")
        for door in re.findall(r'\["(/\w+)"', nav):
            self.assertIn(f'"{door}"', pop)


if __name__ == "__main__":
    unittest.main()
