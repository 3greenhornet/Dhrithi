"""The browsers' history as a second source, and the testing mode that marks instead of blocking."""
import re
import sqlite3
import unittest
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import tester
from dhriti.browser_history import EPOCH, collect, missed
from dhriti.record import KEEP_DAYS, Record, blocked, marked

ROOT = Path(__file__).resolve().parents[1]


class TestHistory(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_800_000_000.0
        self.r = Record(self.home, now=lambda: self.t)
        self.base = Path(self.home) / "local"
        self.n = 0

    def visit(self, folder, ago, url, title="", term=""):
        f = self.base / folder / "History"
        f.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(f)
        c.executescript("CREATE TABLE IF NOT EXISTS urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT); CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER);"
                        "CREATE TABLE IF NOT EXISTS keyword_search_terms (url_id INTEGER, term TEXT);")
        u = c.execute("INSERT INTO urls (url, title) VALUES (?,?)", (url, title)).lastrowid
        c.execute("INSERT INTO visits (url, visit_time) VALUES (?,?)", (u, int((self.t - ago + EPOCH) * 1e6)))
        if term:
            c.execute("INSERT INTO keyword_search_terms VALUES (?,?)", (u, term))
        c.commit(); c.close()

    def test_every_profile_once_and_nothing_of_money_sites(self):
        brave, chrome = "BraveSoftware/Brave-Browser/User Data/Default", "Google/Chrome/User Data/Profile 1"
        self.visit(brave, 300, "https://www.google.com/search?q=why+is+rice+sticky&token=abc", "rice", "why is rice sticky")
        self.visit(chrome, 200, "https://news.example/a", "News")
        self.visit(chrome, 100, "https://www.mybank.example/me", "Bank")
        self.visit(chrome, (KEEP_DAYS + 2) * 86400, "https://old.example/", "Old")
        self.assertEqual([collect(self.r, self.base)["new"], collect(self.r, self.base)["new"]], [2, 0])
        rows = self.r.history_on()
        self.assertEqual([(x["who"], x["term"], x["title"]) for x in rows], [("Brave, Default", "why is rice sticky", "rice"), ("Chrome, Profile 1", "", "News")])
        self.assertNotIn("abc", rows[0]["url"])
        self.r.forget(all_=True); self.assertEqual(self.r.history_on(), [])

    def test_a_broken_file_is_named_and_the_others_are_read(self):
        self.visit("Google/Chrome/User Data/Default", 60, "https://a.example/", "A")
        bad = self.base / "Microsoft/Edge/User Data/Default/History"; bad.parent.mkdir(parents=True); bad.write_bytes(b"not a database, not a database")
        self.assertEqual(collect(self.r, self.base), {"new": 1, "failed": ["Edge, Default"]})

    def test_what_the_recorder_missed(self):
        d = "Google/Chrome/User Data/Default"
        self.visit(d, 900, "https://g.example/?q=before", "", "before the recorder")
        self.r.typed({"id": "a", "at": self.t - 600, "text": "Why is  rice sticky", "url": "https://g.example/"}, False)
        self.visit(d, 500, "https://g.example/?q=1", "", "why is rice sticky"); self.visit(d, 400, "https://g.example/?q=2", "", "a lost search")
        collect(self.r, self.base)
        self.assertEqual([x["term"] for x in missed(self.r)], ["a lost search"])


class TestMark(DhritiTestCase):
    def test_marked_is_not_blocked(self):
        r = Record(self.home)
        r.checked("zz", {"verdict": "block", "reason": "your block list"}, True, "google", "https://www.google.com/search?q=zz", walls=False)
        r.seen({"wall": "your locked list", "mark": True, "url": "https://www.google.com/search?q=zz", "q": "zz"}, True)
        x, = r.day()
        self.assertEqual((x["text"], blocked(x), marked(x), len(x["steps"])), ("zz", False, True, 1))

    def test_only_the_typed_text_switches_it_on(self):
        self.assertEqual(tester.LOCKED_ON, {"mark_only"})
        self.assertEqual({f["id"]: f["default"] for f in tester.FEATURES}["mark_only"], "off")
        bridge, bg = ((ROOT / p).read_text(encoding="utf-8") for p in ("dhriti/bridge.py", "extension/background.js"))
        self.assertIn('fid in LOCKED_ON and lvl == "on" and cur != "on" and not check_challenge(', bridge)
        self.assertIn('msg.id === "mark_only" ? msg.level === "on"', bg)

    def test_no_rule_of_the_browser_blocks_while_marking(self):
        bg = (ROOT / "extension/background.js").read_text(encoding="utf-8")
        self.assertIn('lvl === "on" && !t.mark', bg); self.assertIn('const on = stops(t, "block_list")', bg); self.assertIn('levelOf(t, "page_check") === "on" && !t.mark', bg)
        same = r'\["adult_intent", "page_check"\]'
        self.assertTrue(re.search(same, bg) and re.search(same, (ROOT / "extension/features.js").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
