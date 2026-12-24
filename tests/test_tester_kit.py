"""Beta tester kit (dhriti/tester.py): switches, blocklist, notes, bridge
endpoints, and the extension's copies of the defaults."""
import json
import re
import shutil
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dhriti import tester as T  # noqa: E402
from dhriti.bridge import BridgeServer, BridgeState  # noqa: E402


class TestStore(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="dhriti-tester-"))
        self.store = T.TesterStore(self.home)

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def test_defaults_are_safe(self):
        s = self.store.load()
        self.assertEqual(s["master"], "on")
        # nothing that blocks a page outright is on by default
        self.assertEqual(s["features"]["site_blocking"], "watch")
        self.assertEqual(s["features"]["incognito_close"], "off")
        self.assertEqual(s["features"]["close_blocked_tabs"], "off")
        self.assertEqual(s["features"]["chat_guard"], "watch")
        # chat sites are never blocked by default (safety invariant 3)
        for host in ("chatgpt.com", "claude.ai", "chat.deepseek.com", "gemini.google.com"):
            self.assertIn(host, s["blocklist"]["never"])
        # OD-5: no domain the operator didn't choose is stored
        self.assertEqual(s["blocklist"]["domains"], [])
        self.assertEqual(s["blocklist"]["categories"], [])

    def test_level_change_persists_across_instances(self):
        self.store.set_level("site_blocking", "always", source="test")
        again = T.TesterStore(self.home)
        self.assertEqual(again.load()["features"]["site_blocking"], "always")

    def test_unsupported_level_is_refused(self):
        with self.assertRaises(T.TesterError):
            self.store.set_level("checklist_overlay", "watch")
        with self.assertRaises(T.TesterError):
            self.store.set_level("chat_guard", "always")
        with self.assertRaises(T.TesterError):
            self.store.set_level("no_such_feature", "on")

    def test_corrupt_settings_file_falls_back_to_defaults(self):
        (self.home / "tester.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(self.store.load()["features"]["images_exile"], "on")

    def test_blocklist_normalises_and_never_wins(self):
        st = self.store.set_blocklist(
            categories=["games", "not-a-category"],
            domains=["https://www.Pixiv.net/en/", "deviantart.com", "chat.deepseek.com"])
        bl = st["settings"]["blocklist"]
        self.assertEqual(bl["categories"], ["games"])
        self.assertIn("pixiv.net", bl["domains"])
        self.assertIn("pixiv.net", st["effective_blocklist"])
        self.assertIn("roblox.com", st["effective_blocklist"])
        self.assertNotIn("chat.deepseek.com", st["effective_blocklist"])
        self.assertNotIn("pixiv.net", st["suggested_domains"])

    def test_reset_one_feature_and_everything(self):
        self.store.set_level("images_exile", "off")
        self.store.set_level("site_blocking", "always")
        self.store.reset("images_exile")
        s = self.store.load()
        self.assertEqual(s["features"]["images_exile"], "on")
        self.assertEqual(s["features"]["site_blocking"], "always")
        self.store.set_master("paused")
        self.store.reset()
        s = self.store.load()
        self.assertEqual(s["features"]["site_blocking"], "watch")
        self.assertEqual(s["master"], "on")

    def test_notes_lifecycle_and_export(self):
        n = self.store.add_note("white page on deepseek", kind="bug",
                                feature="site_blocking", url="https://chat.deepseek.com/")
        self.assertEqual(n["status"], "open")
        self.assertEqual(n["context"]["settings"]["site_blocking"], "watch")
        self.store.add_note("images card looks fine", kind="works", feature="images_exile")
        with self.assertRaises(T.TesterError):
            self.store.add_note("   ")
        self.store.update_note(n["id"], "fixed")
        notes = {x["id"]: x for x in self.store.notes()}
        self.assertEqual(notes[n["id"]]["status"], "fixed")
        md_open = self.store.export_markdown()
        self.assertNotIn("white page on deepseek", md_open)
        self.assertIn("images card looks fine", md_open)
        md_all = self.store.export_markdown(include_closed=True)
        self.assertIn("white page on deepseek", md_all)
        self.assertIn("## site_blocking", md_all)

    def test_watch_log_is_newest_first(self):
        self.store.add_watch("site_blocking", "would block a.com", "https://a.com")
        self.store.add_watch("images_exile", "would replace Google Images", "")
        rows = self.store.watch_log()
        self.assertEqual(rows[0]["feature"], "images_exile")

    def test_changes_are_recorded_on_the_ledger(self):
        recorded = []

        class FakeLedger:
            def record(self, event_type, **kw):
                recorded.append((event_type, kw.get("observed")))

        store = T.TesterStore(self.home, ledger=FakeLedger())
        store.set_level("site_blocking", "on", source="test")
        store.add_note("x", feature="general")
        types = [t for t, _ in recorded]
        self.assertIn("tester_setting_changed", types)
        self.assertIn("tester_note", types)
        # the note TEXT is not put on the ledger, only its id/kind/feature
        note_obs = [o for t, o in recorded if t == "tester_note"][0]
        self.assertNotIn("text", note_obs)


class TestBridgeEndpoints(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="dhriti-tester-br-"))
        self.server = BridgeServer("127.0.0.1", 0, "secret-token", BridgeState(), home=self.home)
        self.server.start()
        self.base = f"http://127.0.0.1:{self.server.port_bound}"

    def tearDown(self):
        self.server.stop()
        shutil.rmtree(self.home, ignore_errors=True)

    def _get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")

    def _post(self, path, body):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_page_and_assets_served_without_token(self):
        for path, ctype in (("/tester", "text/html"), ("/tester.js", "javascript"),
                            ("/tester.css", "text/css")):
            status, body, got = self._get(path)
            self.assertEqual(status, 200, path)
            self.assertIn(ctype, got)
            self.assertTrue(body)

    def test_state_change_note_roundtrip(self):
        status, body, _ = self._get("/api/tester/state")
        st = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual({f["id"] for f in st["registry"]}, set(T.FEATURE_IDS))
        code, st = self._post("/api/tester/feature", {"id": "images_exile", "level": "watch", "source": "test"})
        self.assertEqual(code, 200)
        self.assertEqual(st["settings"]["features"]["images_exile"], "watch")
        code, err = self._post("/api/tester/feature", {"id": "chat_guard", "level": "always"})
        self.assertEqual(code, 400)
        code, res = self._post("/api/tester/notes", {"text": "test note", "feature": "images_exile"})
        self.assertEqual(code, 200)
        status, body, ctype = self._get("/api/tester/notes.md")
        self.assertIn("test note", body.decode("utf-8"))
        self.assertIn("markdown", ctype)
        code, _ = self._post("/api/tester/watch", {"rows": [{"feature": "site_blocking", "what": "would block x"}]})
        self.assertEqual(code, 200)
        status, body, _ = self._get("/api/tester/watch")
        self.assertEqual(json.loads(body)["rows"][0]["what"], "would block x")
        code, _ = self._post("/api/tester/master", {"master": "paused"})
        self.assertEqual(code, 200)
        self.assertEqual(T.TesterStore(self.home).load()["master"], "paused")

    def test_other_routes_still_need_the_token(self):
        req = urllib.request.Request(self.base + "/status")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(cm.exception.code, 401)


class TestExtensionCopies(unittest.TestCase):
    """The extension carries offline copies of the defaults; they must
    match dhriti/tester.py or behaviour differs when the daemon is down."""

    def _js_defaults(self, rel, var):
        text = (ROOT / rel).read_text(encoding="utf-8")
        m = re.search(var + r"\s*=\s*\{(.*?)\}", text, re.S)
        self.assertIsNotNone(m, f"{var} not found in {rel}")
        return dict(re.findall(r"(\w+)\s*:\s*\"(\w+)\"", m.group(1)))

    def test_defaults_match(self):
        py = {f["id"]: f["default"] for f in T.FEATURES}
        self.assertEqual(self._js_defaults("extension/features.js", "DEFAULTS"), py)
        self.assertEqual(self._js_defaults("extension/background.js", "TESTER_DEFAULTS"), py)

    def test_every_switch_stands_in_one_group_of_the_page(self):
        js = (ROOT / "dashboard/tester.js").read_text(encoding="utf-8")
        box = js[js.index("const GROUPS = {"):js.index("};", js.index("const GROUPS = {"))]
        self.assertEqual(sorted(re.findall(r'"([a-z_]+)"', box)), sorted(f["id"] for f in T.FEATURES))

    def test_every_content_script_loads_the_switch_helper_first(self):
        m = json.loads((ROOT / "extension/manifest.json").read_text(encoding="utf-8"))
        for cs in m["content_scripts"]:
            if cs["js"] == ["tester_relay.js"]:
                continue
            self.assertEqual(cs["js"][0], "features.js", cs["js"])
        all_js = [j for cs in m["content_scripts"] for j in cs["js"]]
        self.assertIn("images_exile.js", all_js)
        self.assertIn("scripting", m["permissions"])

    def test_wall_rules_skip_never_block_hosts(self):
        bg = (ROOT / "extension/background.js").read_text(encoding="utf-8")
        self.assertIn("!hostIn(d, t.never)", bg)
        # stale-rule fix: rules to remove are read from Chrome, not memory
        self.assertIn("getDynamicRules()", bg)


if __name__ == "__main__":
    unittest.main()
