"""One search over everything that was kept: it finds, it hides what is hidden, and nothing is written about what was asked."""
import tempfile
import unittest
from pathlib import Path

from dhriti.find import find
from dhriti.record import Record


class TestFind(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.r = Record(self.home)

    def texts(self, q, **k):
        return [h["text"] for g in find(self.home, q, **k)["groups"] for h in g["hits"]]

    def test_all_words_and_beginnings_count_parts_inside_do_not(self):
        self.r.item("how do bees survive winter", "search", "Google")
        self.r.item("winter tyres", "search", "Google")
        self.assertEqual(self.texts("winter bee"), ["how do bees survive winter"])
        self.assertEqual(self.texts("inter"), [])

    def test_private_hidden_and_listed_are_only_counted(self):
        self.r.item("bees one", "search", "Google", True)
        self.r.item("bees two", "search", "Google", hidden=True)
        self.r.item("bees three", "search", "Google")
        self.r.item("bees four", "search", "Google")
        got = find(self.home, "bees", lambda t: "three" in t)
        self.assertEqual(([h["text"] for g in got["groups"] for h in g["hits"]], got["kept_back"]), (["bees four"], 3))
        with self.assertRaises(ValueError):
            find(self.home, "three", lambda t: "three" in t)

    def test_what_was_asked_for_is_written_nowhere(self):
        self.r.item("bees", "search", "Google")
        find(self.home, "zanzibarword")
        for f in self.home.rglob("*"):
            if f.is_file():
                self.assertNotIn(b"zanzibarword", f.read_bytes(), f.name)

    def test_nothing_kept_yet_is_no_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(find(Path(d), "bees")["groups"], [])


if __name__ == "__main__":
    unittest.main()
