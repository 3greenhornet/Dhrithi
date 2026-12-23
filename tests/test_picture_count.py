"""The picture check counts what it could not check, corrections stick, and updates apply themselves."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dhriti import version
from dhriti.image_stats import ImageStats, sort_out
from dhriti.tester import TesterStore

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None
from dhriti.classifier_sidecar import image_axis as ia

ROOT = Path(__file__).resolve().parents[1]


class TmpCase(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.home = Path(t.name)


class TestCounts(TmpCase):
    def test_every_picture_ends_up_in_one_count(self):
        n = sort_out([{"i": 0, "score": 0.1}, {"i": 1, "score": 0.9}, {"i": 2, "score": None, "error": "Skip", "skip": True},
                      {"i": 3, "score": None, "error": "HTTPError"}, {"i": 4, "score": None, "error": "UnidentifiedImageError"}], 0.5, 6)
        self.assertEqual((n["checked"], n["blurred"], n["skipped"], n["failed"], n["again"]), (2, 1, 1, {"load": 2, "read": 1}, [3, 4, 5]))

    def test_days_and_reasons(self):
        day = ["2026-12-01"]
        s = ImageStats(self.home, today=lambda: day[0])
        s.add(checked=3, blurred=1, failed={"model": 4, "load": 1})
        self.assertEqual((s.day()["checked"], s.day()["failed"], s.day()["why"][0]), (3, 5, "the picture model did not answer"))
        for d in range(2, 20):
            day[0] = f"2026-12-{d:02}"
            s.add(checked=1)
        self.assertEqual((s.day()["failed"], len(json.loads(s.path.read_text()))), (0, 14))

    def test_a_broken_file_does_not_stop_the_check(self):
        s = ImageStats(self.home)
        s.path.write_text("{oops")
        s.add(checked=1)
        self.assertEqual(s.day()["checked"], 1)


@unittest.skipIf(np is None, "needs numpy and pillow")
class TestModel(TmpCase):
    def setUp(self):
        super().setUp()
        t = np.zeros((len(ia.BAD) + len(ia.OK), 3))
        t[:len(ia.BAD), 0] = 1
        t[len(ia.BAD):, 1] = 1
        rng = np.random.default_rng(1)
        a, b = (Image.fromarray(rng.integers(0, 255, (12, 12, 3), dtype=np.uint8)).resize((300, 300), Image.BICUBIC) for _ in "ab")
        self.pics = {"red": a, "red2": a.resize((120, 120)), "green": b}
        vec = lambda im: np.array([0, 1.0, 0] if im is b else [1.0, 0, 0])
        m = {"np": np, "t": t, "iv": mock.Mock(embed=lambda ims: [vec(i) for i in ims]), "special": None}
        def fetch(u):
            if u == "slow":
                raise TimeoutError
            return self.pics[u]
        ia._cache.clear()
        for p in (mock.patch.object(ia, "_models", return_value=m), mock.patch.object(ia, "_fetch", fetch), mock.patch.dict("os.environ", {"DHRITI_HOME": str(self.home)})):
            p.start()
            self.addCleanup(p.stop)

    def score(self, *urls):
        return {r["i"]: r["score"] for r in ia.score_urls(list(urls))["results"]}

    def test_corrections_hold_for_the_same_picture_in_another_size_and_after_a_restart(self):
        self.assertGreater(self.score("red")[0], 0.9)
        ia.learn("red", False)
        ia._cache.clear()
        ia._learned["path"] = None
        self.assertEqual(self.score("red", "red2", "green"), {0: 0.0, 1: 0.0, 2: self.score("green")[0]})
        ia.learn("red2", True)          # changed their mind: the later word counts
        ia._cache.clear()
        self.assertEqual(self.score("red")[0], 1.0)
        self.assertEqual(len(ia._learned["rows"]), 1)
        self.assertNotIn("red", (self.home / "image_labels.json").read_text())      # no address is kept

    def test_one_failing_picture_does_not_take_the_others_with_it(self):
        r = self.score("green", "slow", "red")
        self.assertIsNone(r[1])
        self.assertTrue(r[0] is not None and r[2] is not None)


class TestFetch(unittest.TestCase):
    def test_drawings_are_skipped_not_failed(self):
        for u in ("https://x.example/logo.SVG?v=2", "data:image/svg+xml,<svg/>"):
            with self.assertRaises(ia.Skip):
                ia._fetch(u)


class TestUpdate(TmpCase):
    def repo(self, sha):
        (self.home / ".git/refs/heads").mkdir(parents=True, exist_ok=True)
        (self.home / ".git/HEAD").write_text("ref: refs/heads/main\n")
        (self.home / ".git/refs/heads/main").write_text(sha + "\n")

    def test_only_a_commit_is_an_update(self):
        self.repo("a" * 40)
        self.assertEqual(version.on_disk(self.home), "a" * 40)
        (self.home / ".git/refs/heads/main").unlink()
        (self.home / ".git/packed-refs").write_text("# pack\n" + "b" * 40 + " refs/heads/main\n")
        self.assertEqual(version.on_disk(self.home), "b" * 40)
        self.assertEqual(version.on_disk(self.home / "nothing"), "")
        with mock.patch.object(version, "RUNNING", ""):
            self.assertFalse(version.state()["stale"])

    def test_the_browser_half_waits_for_the_program(self):
        bg = (ROOT / "extension/background.js").read_text(encoding="utf-8")
        self.assertRegex(bg, r'ensureConnected\("check"\)\.then\(updateDaemon\)\.then\(selfUpdate\)')
        self.assertLess(bg.index("v.busy)) return"), bg.index('"/api/tester/restart"'))
        self.assertLess(bg.index('cmd: "status"'), bg.index('"/api/tester/restart"'))       # a launcher first


class TestLogs(TmpCase):
    def test_what_was_searched_is_in_no_log(self):
        s = TesterStore(self.home)
        s.add_watch("page_check", "x", "https://www.google.com/search?q=zzsecret#sv=1")
        with s.watch_path.open("a", encoding="utf-8") as f:       # a row written by an older version
            f.write(json.dumps({"ts": "t", "feature": "general", "what": "y", "url": "https://a.b/c?q=zzold"}) + "\n")
        self.assertEqual([r["url"] for r in s.watch_log()], ["https://a.b/c", "https://www.google.com/search"])
        self.assertIsNone(re.search("zzsecret|zzold", s.watch_path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
