"""Timed sites: closed by default, opened for minutes with a reason."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from dhriti import blocklist
from dhriti.timed_sites import TimedSites


class TestTimedSites(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.guard = self.home / "guard_state.json"
        self.write("[timed_sites]\nhttps://www.example.com/x\nexample.org\n")
        self.ts = TimedSites(self.home, guard_state=self.guard)
        self.now = time.mktime((2026, 11, 2, 10, 0, 0, 0, 0, -1))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        (self.home / "blocklist.txt").write_text(text, encoding="utf-8")
        blocklist._cache.clear()

    def row(self, site="example.com", at=0):
        return next(r for r in self.ts.state(self.now + at)["sites"] if r["site"] == site)

    def test_closed_until_opened_and_closes_by_itself(self):
        self.assertEqual(self.row()["until"], 0)
        self.ts.open("example.com", 10, "layout ideas", self.now)
        self.assertEqual(self.row()["until"], int(self.now + 600))
        self.assertEqual(self.row("example.org")["until"], 0)
        r = self.row(at=601)
        self.assertEqual((r["until"], r["times_today"], r["minutes_today"]), (0, 1, 10))
        self.assertEqual(self.row(at=86400)["times_today"], 0)

    def test_needs_reason_known_length_and_cannot_stack(self):
        for site, m, why in (("example.com", 10, " "), ("example.com", 600, "ideas"), ("other.example", 10, "ideas")):
            with self.assertRaises(ValueError):
                self.ts.open(site, m, why, self.now)
        self.ts.open("example.com", 10, "ideas", self.now)
        with self.assertRaises(ValueError):
            self.ts.open("example.com", 30, "ideas", self.now + 5)

    def test_close_early_counts_only_the_time_used(self):
        self.ts.open("example.com", 30, "ideas", self.now)
        self.ts.close("example.com", self.now + 300)
        r = self.row(at=400)
        self.assertEqual((r["until"], r["minutes_today"]), (0, 5))

    def test_moving_a_locked_site_waits_24_hours(self):
        now = time.time()
        self.write("[sites]\nexample.net\n[timed_sites]\nexample.net\n")
        blocklist.load(self.home)
        self.assertTrue(self.ts.state(now)["sites"][0]["waiting"])
        self.write("[timed_sites]\nexample.net\n")
        self.assertIn("example.net", blocklist.load(self.home)["sites"])
        r = self.ts.state(now)["sites"][0]
        self.assertTrue(r["waiting"])
        self.assertAlmostEqual(r["opens_at"], now + 86400, delta=60)
        with self.assertRaises(ValueError):
            self.ts.open("example.net", 10, "ideas", now)

    def test_waits_for_the_windows_layer_too(self):
        self.guard.write_text(json.dumps({"sites": {"example.com": self.now - 3600}}), encoding="utf-8")
        self.assertTrue(self.row()["waiting"])
        self.assertFalse(self.row(at=24 * 3600)["waiting"])


if __name__ == "__main__":
    unittest.main()
