"""The redesigned pages (2026-12-25): one look, one menu, nothing missing, nothing from outside, and the list Parked."""
import json
import re
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti import bridge, tester  # noqa: E402
from dhriti import observer as ob  # noqa: E402
from dhriti.bridge import BridgeServer, BridgeState  # noqa: E402
from dhriti.db import Database  # noqa: E402
from dhriti.ledger import Ledger  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "dashboard"


class TestFiles(unittest.TestCase):
    def test_every_page_has_the_one_look(self):
        for p in DASH.glob("*.html"):
            t = p.read_text(encoding="utf-8")
            self.assertIn('href="/base.css"', t, p.name)
            self.assertIn('src="/look.js"', t, p.name)
            self.assertIn("viewport", t, p.name)
            self.assertIn("<title>", t, p.name)

    def test_nothing_a_page_names_is_missing_or_from_outside(self):
        for p in list(DASH.glob("*.html")) + list(DASH.glob("*.css")) + list((ROOT / "extension").glob("*.css")):
            t = p.read_text(encoding="utf-8")
            for ref in re.findall(r"""(?:src|href)="([^"#]+)"|url\("([^"]+)"\)""", t):
                ref = ref[0] or ref[1]
                self.assertFalse(ref.startswith(("http", "//")), f"{p.name}: {ref}")
                if "." in ref.rsplit("/", 1)[-1] and not ref.startswith("/api/"):
                    self.assertTrue((p.parent / ref.lstrip("/")).is_file(), f"{p.name}: {ref}")

    def test_every_painting_is_there_with_its_name(self):
        for a in json.loads((DASH / "art/paintings.json").read_text(encoding="utf-8")):
            self.assertTrue(a["title"] and a["by"] and a["year"])
            for end in (".jpg", "-s.jpg"):
                self.assertTrue((DASH / "art" / (a["id"] + end)).is_file())

    def test_every_door_of_the_menu_leads_to_a_page(self):
        for door in re.findall(r'\["/(\w+)"', (DASH / "nav.js").read_text(encoding="utf-8")):
            self.assertTrue((DASH / f"{door}.html").is_file(), door)
            self.assertTrue(door in bridge.PAGES or door == "tester", door)

    def test_every_switch_has_a_plain_name(self):
        js = (DASH / "tester.js").read_text(encoding="utf-8")
        box = js[js.index("const PLAIN = {"):js.index("};", js.index("const PLAIN = {"))]
        self.assertEqual(sorted(re.findall(r"^    (\w+): \[", box, re.M)), sorted(f["id"] for f in tester.FEATURES))

    def test_the_words_searched_for_never_stand_in_an_address(self):
        for p in [*DASH.glob("*.js"), ROOT / "extension/background.js"]:
            self.assertIsNone(re.search(r"/(dashboard|find|library)/?[?#][^`\"']*\$\{", p.read_text(encoding="utf-8")), p.name)


class TestParked(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        db = Database(self.home / "dhriti.sqlite3")
        self.server = BridgeServer("127.0.0.1", 0, "tok", BridgeState(), ledger=Ledger(db), home=self.home)
        self.server.start()
        self.addCleanup(self.server.stop)
        self.base = f"http://127.0.0.1:{self.server.port_bound}"

    def ask(self, path, body=None, **headers):
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def parked(self, path="/api/parked", body=None):
        code, raw = self.ask(path, body)
        self.assertEqual(code, 200, raw)
        return json.loads(raw)

    def test_every_page_opens_without_a_token(self):
        for page in ["dashboard", "tester", *sorted(bridge.PAGES)]:
            code, raw = self.ask("/" + page)
            self.assertEqual((code, raw[:9].lower()), (200, b"<!doctype"), page)

    def test_a_thought_is_parked_done_brought_back_and_deleted(self):
        self.assertEqual(self.ask("/api/focus/park", {"text": "why rye bread is dense"})[0], 200)
        d = self.parked()
        self.assertEqual([x["text"] for x in d["items"]], ["why rye bread is dense"])
        one = {"id": d["items"][0]["id"], "kind": "thought"}
        d = self.parked("/api/parked/done", one)
        self.assertEqual((len(d["items"]), len(d["done"])), (0, 1))
        self.assertEqual(len(self.parked("/api/parked/undo", one)["items"]), 1)
        d = self.parked("/api/parked/delete", one)
        self.assertEqual((d["items"], d["done"]), ([], []))

    def test_listed_words_are_counted_and_not_shown(self):
        self.ask("/api/focus/park", {"text": "a harmless stand-in"})
        with mock.patch("dhriti.intent.IntentService.on_list", return_value=True):
            d = self.parked()
        self.assertEqual((d["items"], d["hidden"]), ([], 1))

    def test_another_website_is_refused(self):
        self.assertNotEqual(self.ask("/api/parked", None, Origin="https://news.example")[0], 200)
        self.assertNotEqual(self.ask("/api/parked/delete", {"id": "x"}, Origin="https://news.example")[0], 200)

    def test_an_unsorted_library_still_shows_its_videos(self):
        from dhriti.vidura_corpus import ViduraCorpus
        from dhriti.vidura_home import catalogue
        ViduraCorpus(self.home / "v.sqlite3").ingest_youtube_playlist_json({"entries": [{"id": "abcdefghijk", "title": "Bread at home", "channel": "A baker", "duration": 900}]})
        self.assertEqual([v["title"] for v in catalogue(self.home / "v.sqlite3")], ["Bread at home"])


class TestWeb(unittest.TestCase):
    def test_links_between_interests_are_counted_and_guesses_apart(self):
        rows = [{"a": "x", "b": "y", "sure": "clear"}, {"a": "y", "b": "x", "sure": "maybe"}, {"a": "x", "b": "z", "sure": "clear"}]

        class Fake:
            run = staticmethod(lambda q, a: rows)
        book = next(c for c in vars(ob).values() if isinstance(c, type) and "web" in vars(c))
        self.assertEqual(book.web(Fake(), {"x", "y"}), [{"a": "x", "b": "y", "n": 1, "maybe": 1}])


class TestPoemCards(unittest.TestCase):
    """The operator, 2026-12-25: a poem is read downwards. Three that fit stay in one column; four are 1, 2 and beside them 3, 4; always in the middle."""
    def test_stanzas_hang_in_columns_around_the_middle(self):
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        run = """
global.window = global; global.document = { readyState: "loading", addEventListener() {} };
require(process.argv[1]);
const out = {}; for (const room of [340, 900, 1160, 1900]) for (let n = 1; n <= 6; n++) for (const w of [300, 360, 466]) for (const h of [130, 158, 186]) out[[room, n, w, h]] = DhritiChimes.place(Array.from({ length: n }, () => ({ _cardW: w, _cardH: h })), room, 730);
console.log(JSON.stringify(out));"""
        got = json.loads(subprocess.run(["node", "-e", run, str(ROOT / "dashboard/physics_chimes.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
        for key, lay in got.items():
            room, n, w, h = map(int, key.split(","))
            cols = {}
            for p in lay["places"]:
                cols.setdefault(p["col"], []).append(p)
            xs = sorted(cols)
            self.assertEqual(sum(xs) / len(xs), (lay["gridW"] - 1) / 2, key)                                      # around the middle string
            self.assertTrue(all((b - a) * lay["cellWidth"] >= w + 20 for a, b in zip(xs, xs[1:])), key)           # never on top of each other
            if room >= w:
                self.assertLessEqual((xs[-1] - xs[0]) * lay["cellWidth"] + w, room + 1, key)
            self.assertEqual([p["stanzaIdx"] for x in xs for p in sorted(cols[x], key=lambda p: p["startRow"])], list(range(n)), key)       # down, then the next column
            for x in xs:
                ys = [p["startRow"] * lay["cellHeight"] for p in cols[x]]
                self.assertTrue(all(b - a >= h + 5 for a, b in zip(ys, ys[1:])), key)
                self.assertLess(ys[-1] + h, lay["height"], key)
            sizes = [len(cols[x]) for x in xs]
            if room == 340:
                self.assertEqual(sizes, [n], key)
            if room == 1900 and h < 186:
                self.assertEqual(sizes, {1: [1], 2: [2], 3: [3], 4: [2, 2], 5: [3, 2], 6: [3, 3]}[n], key)


class TestOldPages(unittest.TestCase):
    def test_every_script_can_be_read_by_a_browser(self):
        """A name used twice in nav.js once took the menu and the painting away, and no test saw it."""
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        files = [*(ROOT / "dashboard").glob("*.js"), *(ROOT / "extension").glob("*.js")]
        self.assertGreater(len(files), 30)
        bad = [f.name for f in files if subprocess.run(["node", "--check", str(f)], capture_output=True, timeout=60).returncode]
        self.assertEqual(bad, [])

    def test_a_page_left_open_renews_itself_after_an_update(self):
        """On 2026-12-25 the operator looked at the old dashboard in an open tab, minutes after the new one was live."""
        nav, bg = [(ROOT / p).read_text(encoding="utf-8") for p in ("dashboard/nav.js", "extension/background.js")]
        self.assertRegex(nav, r"d\.run !== code && !typing\(\)\) return location\.reload")
        self.assertIn(".then(renewOldPages)", bg)
        self.assertIn('"run": RUNNING', (ROOT / "dhriti/bridge.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
