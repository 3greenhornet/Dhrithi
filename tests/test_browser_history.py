"""The browsers' history as a second source, and the testing mode that marks instead of blocking."""
import json
import re
import sqlite3
import unittest
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import tester
from dhriti.browser_history import EPOCH, collect, missed, opened
from dhriti.browser_history import BACK
from dhriti.record import Record, blocked, marked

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
        c.executescript("CREATE TABLE IF NOT EXISTS urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT); CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER, from_visit INTEGER DEFAULT 0, transition INTEGER DEFAULT 0);"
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
        self.visit(chrome, (BACK + 2) * 86400, "https://old.example/", "Old")
        self.assertEqual([collect(self.r, self.base)["new"], collect(self.r, self.base)["new"]], [2, 0])
        rows = self.r.history_on()
        self.assertEqual([(x["who"], x["term"], x["title"]) for x in rows], [("Brave, Default", "why is rice sticky", "rice"), ("Chrome, Profile 1", "", "News")])
        self.assertNotIn("abc", rows[0]["url"])
        self.r.forget(all_=True); self.assertEqual(self.r.history_on(), [])

    def test_how_a_page_was_opened(self):
        self.assertEqual([opened(x) for x in (0x30000000, 0x32000001, 0x01000000, -2147483648, 0x30000005, 0x30000007)], ["link", "address bar", "back or forward", "redirect", "search in the address bar", "form"])

    def test_a_page_opened_in_a_new_tab_names_its_source(self):
        d = "BraveSoftware/Brave-Browser/User Data/Default"
        self.visit(d, 300, "https://a.example/list", "List")
        self.visit(d, 200, "https://a.example/one", "One")
        c = sqlite3.connect(self.base / d / "History")
        c.execute("ALTER TABLE visits ADD COLUMN opener_visit INTEGER DEFAULT 0"); c.execute("UPDATE visits SET opener_visit=1 WHERE id=2"); c.commit(); c.close()
        collect(self.r, self.base)
        self.assertEqual([x["came"] for x in self.r.history_on()], ["", "https://a.example/list"])

    def test_a_copy_of_the_first_version_is_read_again(self):
        c = sqlite3.connect(self.r.path); c.execute("CREATE TABLE history (id TEXT PRIMARY KEY, at REAL, who TEXT, term TEXT, title TEXT, url TEXT)"); c.commit(); c.close()
        self.visit("Google/Chrome/User Data/Default", 60, "https://a.example/", "A")
        collect(self.r, self.base)
        self.assertEqual([x["how"] for x in self.r.history_on()], ["link"])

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

    def test_one_switch_no_lock_and_nothing_interrupts(self):
        """The operator asked three times for free testing: no typed text in front of it, and no feature may still act."""
        self.assertNotIn("mark_only", tester.LOCKED_OFF)
        texts = [(ROOT / p).read_text(encoding="utf-8") for p in ("extension/background.js", "extension/features.js")]
        lists = [{n: json.loads(re.search(rf"const {n} = (\[[^\]]+\])", s)[1]) for n in ("MARKED", "SEEN", "CALM")} for s in texts]
        self.assertEqual(lists[0], lists[1])
        acting = {f["id"] for f in tester.FEATURES if "watch" in f["levels"]} - {"block_list", "guidance"}       # the list is lifted by stops()
        self.assertEqual({x for n in lists[0].values() for x in n}, acting)

    def test_no_rule_of_the_browser_blocks_while_marking(self):
        bg = (ROOT / "extension/background.js").read_text(encoding="utf-8")
        self.assertIn('lvl === "on" && !t.mark', bg); self.assertIn('const on = stops(t, "block_list")', bg); self.assertIn('levelOf(t, "page_check") === "on" && !t.mark', bg)


if __name__ == "__main__":
    unittest.main()
