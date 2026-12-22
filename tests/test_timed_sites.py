"""Timed sites: which sites ask for minutes. Open times live in the extension."""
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
        self.ts = TimedSites(self.home, guard_state=self.guard)
        self.f = self.home / "blocklist.txt"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        self.f.write_bytes(text.encode("utf-8"))
        blocklist._cache.clear()

    def names(self):
        return [r["site"] for r in self.ts.state()["sites"]]

    def test_moving_a_time_sink_works_at_once_and_keeps_the_rest_of_the_file(self):
        self.write("# mine\r\n[sites]\r\nlocked.example\r\n[distraction_sites]\r\n# sinks\r\nexample.com\r\nexample.org\r\n[words]\r\nzzword\r\n")
        blocklist.load(self.home)
        r = self.ts.add("https://www.example.com/some/page")
        self.assertEqual(r["sites"], [{"site": "example.com", "waiting": False, "opens_at": 0}])
        bl = blocklist.load(self.home)
        self.assertEqual((bl["sites"], bl["distraction_sites"], bl["words"]), (["locked.example"], ["example.org"], ["zzword"]))
        text = self.f.read_bytes().decode()
        self.assertIn("# mine\r\n", text); self.assertIn("# sinks\r\n", text)
        self.assertNotIn("\n", text.replace("\r\n", ""))
        self.ts.add("example.com")
        self.assertEqual(self.names(), ["example.com"])
        self.ts.remove("example.com")
        self.assertEqual(self.names(), [])

    def test_locked_sites_cannot_be_made_timed(self):
        self.write("[sites]\nlocked.example\n")
        for s in ("locked.example", "www.locked.example", "a.locked.example", "not a site", "", "x\n[sites]"):
            with self.assertRaises(ValueError, msg=s):
                self.ts.add(s)
        self.write("[timed_sites]\nlocked.example\n")       # moved by hand: still waits
        self.assertTrue(self.ts.state()["sites"][0]["waiting"])

    def test_waits_for_the_windows_layer(self):
        self.write("[timed_sites]\nexample.com\n")
        self.guard.write_text(json.dumps({"sites": {"example.com": time.time() - 3600}}), encoding="utf-8")
        self.assertTrue(self.ts.state()["sites"][0]["waiting"])
        self.assertFalse(self.ts.state(time.time() + 86400)["sites"][0]["waiting"])


if __name__ == "__main__":
    unittest.main()
