"""The daily self-check, the evening summary and parked thoughts that come back."""
import datetime as dt
import json
import re
import sqlite3
import unittest
from unittest import mock

from test_trail import ROOT, TrailCase
from dhriti import parked_return as P
from dhriti import self_check as S
from dhriti import tester


class TestSelfCheck(TrailCase):
    def setUp(self):
        super().setUp()
        for n in S.NAMES:
            if n not in S.FROM_BROWSER:
                p = mock.patch.object(S.SelfCheck, "_" + n, lambda s: "fine")
                p.start()
                self.addCleanup(p.stop)
        p = mock.patch.object(S, "STARTED", 0)
        p.start()
        self.addCleanup(p.stop)
        self.c = S.SelfCheck(self.tr.home, now=lambda: self.t)
        self.good = [{"id": i, "state": "ok", "say": "x"} for i in S.FROM_BROWSER]

    def fail(self, name="_model"):
        def broken(s):
            raise S.Broken("it does not answer")
        return mock.patch.object(S.SelfCheck, name, broken)

    def test_once_a_day_and_silent_while_all_works(self):
        self.assertTrue(self.c.state()["due"])
        st = self.c.run(self.good)
        self.assertEqual((st["due"], st["tell"]), (False, []))
        self.t += 86400
        self.assertTrue(self.c.state()["due"])

    def test_told_only_when_broken_twice_and_gone_once_repaired(self):
        with self.fail():
            self.assertEqual(self.c.run(self.good)["tell"], [])
            self.assertFalse(self.c.state()["due"])
            self.t += S.AGAIN
            self.assertTrue(self.c.state()["due"] and self.c.state()["repair"])
            self.assertEqual([r["id"] for r in self.c.run(self.good)["tell"]], ["model"])
            self.t += S.AGAIN
            self.assertFalse(self.c.state()["due"])
            self.t += S.LATER
            self.assertTrue(self.c.state()["due"])
        self.assertEqual(self.c.run(self.good)["tell"], [])

    def test_one_cause_is_told_once(self):
        with self.fail():
            self.c.run(self.good)
            r = {x["id"]: x["state"] for x in self.c.run(self.good)["results"]}
        self.assertEqual([k for k, v in r.items() if v == "bad"], ["model"])

    def test_a_missing_browser_report_is_not_called_working(self):
        r = {x["id"]: x["state"] for x in self.c.run([{"id": "model", "state": "bad"}])["results"]}
        self.assertEqual((r["list"], r["model"]), ("skip", "ok"))       # the browser may only speak for its own part

    def test_switch_off_but_check_now_still_works(self):
        tester.TesterStore(self.tr.home).set_level("self_check", "off")
        self.assertFalse(self.c.state()["due"])
        self.c.ask()
        self.assertTrue(self.c.state()["due"])
        self.t += 5
        self.assertFalse(self.c.run(self.good)["due"])

    def test_the_picture_is_a_real_png(self):
        self.assertNotEqual(S.test_picture(), S.test_picture())
        try:
            from PIL import Image
        except ImportError:
            return
        import base64
        import io
        im = Image.open(io.BytesIO(base64.b64decode(S.test_picture().split(",")[1])))
        im.load()
        self.assertEqual(im.size, (64, 64))


class TestDataCheck(TrailCase):
    def test_damaged_file_is_found(self):
        c = S.SelfCheck(self.tr.home)
        sqlite3.connect(self.tr.home / "dhriti.sqlite3").close()
        (self.tr.home / "trail.sqlite3").write_bytes(b"this is no database, not at all" * 200)
        with self.assertRaises(S.Broken):
            c._data()

    def test_no_listed_name_leaves_the_browser(self):
        src = (ROOT / "extension/background.js").read_text(encoding="utf-8")
        part = src[src.index("async function browserCheck"):src.index("SELF_CHECK_ASK")]
        self.assertNotRegex(part, r"put\([^\n]*\$\{s\}")
        self.assertIn("inIncognitoContext", src[src.index("async function selfCheck"):][:300])


class TestEvening(TrailCase):
    def setUp(self):
        super().setUp()
        self.t = dt.datetime(2026, 12, 20, 14, 0).timestamp()

    def day(self):
        a = self.go("left join", "on"); self.tr.spent(a["id"], 60); self.tr.spent(a["id"], 60); self.tr.spent(a["id"], 60)
        b = self.go("dolphin", "off")
        for _ in range(8):
            self.tr.spent(b["id"], 60)
        return a, b

    def test_where_the_time_went(self):
        a, b = self.day()
        s = self.tr.day()["short"]
        self.assertEqual((s["secs"], s["on"], s["goals"]), (660, 180, True))
        self.assertEqual([x["name"] for x in s["top"]], ["Animal facts", "SQL databases"])
        self.assertEqual((s["away"]["from"], s["away"]["to"], s["away"]["secs"]), ("SQL databases", "Animal facts", 480))
        self.tr.set_branch(b["id"], flag="purpose")         # exploring on purpose led nobody away
        self.assertIsNone(self.tr.day()["short"]["away"])

    def test_once_per_evening_from_the_chosen_hour(self):
        self.day()
        self.assertIsNone(self.tr.evening())
        self.tr.evening_set(hour=15)
        self.t = dt.datetime(2026, 12, 20, 15, 5).timestamp()
        self.assertTrue(self.tr.state()["evening"])
        self.assertFalse(self.tr.state(private=True)["evening"])
        self.assertEqual(self.tr.evening()["secs"], 660)
        self.assertIsNone(self.tr.evening())
        self.assertFalse(self.tr.state()["evening"])

    def test_little_time_is_not_reported(self):
        self.go("left join")
        self.assertIsNone(self.tr.day()["short"])


class Lot:
    def __init__(self, at, *texts):
        self.rows = [{"id": str(i), "question": t, "created_at": dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")} for i, t in enumerate(texts)]

    def pending(self):
        return self.rows


class TestListedDigits(unittest.TestCase):
    def test_a_listed_word_with_digits_is_recognised_as_written(self):
        """Found by the first self-check on the operator's own list."""
        from dhriti.intent import disguised_hit
        self.assertEqual(disguised_hit("Best Zq77 clips", ["zq77"]), "zq77")
        for harmless in ("zq771 manual", "azq77", "zq 7", "77"):
            self.assertIsNone(disguised_hit(harmless, ["zq77"]), harmless)


class TestRoutes(unittest.TestCase):
    def test_every_address_the_pages_use_is_answered(self):
        """A button once called an address nobody answered."""
        import tempfile
        from pathlib import Path
        from dhriti.bridge import BridgeServer, BridgeState
        import urllib.error
        import urllib.request
        used = set()
        for f in ("extension/focus_bar.js", "extension/popup.js", "extension/background.js"):
            used |= set(re.findall(r'"(/api/focus/(?:park|trail)[a-z_]*)"', (ROOT / f).read_text(encoding="utf-8")))
        used |= {"/api/focus/" + x for x in re.findall(r'api\("(trail_[a-z]+)"', (ROOT / "dashboard/trail.js").read_text(encoding="utf-8"))}
        self.assertIn("/api/focus/park_done", used)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            srv = BridgeServer("127.0.0.1", 0, "secret-token", BridgeState(), home=Path(t))
            srv.start()
            self.addCleanup(srv.stop)
            for path in sorted(used - {"/api/focus/trail_link"}):
                req = urllib.request.Request(f"http://127.0.0.1:{srv.port_bound}{path}", data=b"{}", method="POST", headers={"Content-Type": "application/json"})
                try:
                    body = urllib.request.urlopen(req, timeout=20).read()
                except urllib.error.HTTPError as e:
                    body = e.read()
                self.assertNotIn(b"unknown endpoint", body, path)


class TestParked(TrailCase):
    def setUp(self):
        super().setUp()
        P._vecs.clear()

    def match(self, e, lot, **kw):
        from dhriti import trail
        return P.Parked(self.tr.home, lot, self.tr, self.tr.client, lambda: self.t).match(e, trail._live[e["id"]]["vec"], **kw)

    def test_related_subject_brings_it_back_once_a_day(self):
        lot = Lot(self.t - 86400, "do dolphin sleep", "a biryani idea")
        self.assertIsNone(self.match(self.go("left join"), lot))
        self.assertEqual(self.match(self.go("pandas have tails"), lot)["text"], "do dolphin sleep")
        self.assertIsNone(self.match(self.go("dolphin facts"), lot))
        self.t += 86400
        self.assertEqual(self.match(self.go("dolphin sounds"), lot)["id"], "0")

    def test_not_right_after_parking_and_not_when_listed(self):
        self.assertIsNone(self.match(self.go("dolphin facts"), Lot(self.t - 600, "do dolphin sleep")))
        self.assertIsNone(self.match(self.go("dolphin song"), Lot(self.t - 86400, "do dolphin sleep"), clean=lambda t: False))

    def test_parked_branch_comes_back_but_not_to_itself(self):
        a = self.go("dolphin facts")
        self.tr.set_branch(a["id"], flag="parked", said="dolphin questions")
        self.t += P.REST + 60
        self.assertIsNone(self.match(self.tr._get(a["id"], False), Lot(self.t)))
        e = self.go("pandas have tails")
        self.tr.relink(e["id"], "")
        hit = self.match(self.tr._get(e["id"], False), Lot(self.t))
        self.assertEqual((hit["kind"], hit["id"]), ("branch", a["id"]))


if __name__ == "__main__":
    unittest.main()
