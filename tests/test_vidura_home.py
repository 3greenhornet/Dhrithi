"""Vidura's video feed: matching, marks, and no way around the YouTube block."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from dhriti import vidura_home as vh
from dhriti import vidura_semantic as vs

ROOT = Path(__file__).resolve().parent.parent


class FakeClient:
    def embed(self, texts, kind="plain"):
        return [[1.0, 0.0] for _ in texts]


class TestViduraHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self.tmp.name) / "v.sqlite3"
        c = sqlite3.connect(self.db)
        c.execute("CREATE TABLE content_item (id TEXT, source TEXT, external_id TEXT, title TEXT, description TEXT, duration_s INT, facet_domain TEXT, status TEXT, saved_at TEXT)")
        rows = [("a", "youtube_liked", "aaaaaaaaaaa", "Spring Boot basics", 600), ("a2", "youtube_watch_later", "aaaaaaaaaaa", "Spring Boot basics", 600),
                ("b", "youtube_liked", "bbbbbbbbbbb", "Spring event in a game", 300), ("c", "youtube_liked", "ccccccccccc", "zzword compilation", 300),
                ("d", "youtube_liked", "ddddddddddd", "[Private video]", 0), ("e", "chrome_bookmarks", None, "An article", 0)]
        c.executemany("INSERT INTO content_item VALUES (?,?,?,?,'channel: Some One.',?,'web-dev','unopened','2026-11-21')", rows)
        c.commit(); c.close()
        self.old = vs._matrix
        from dhriti.semantic import Matrix
        vs._matrix = lambda p: Matrix(["a2", "b", "c"], [[1.0, 0.0], [0.8, 0.6], [0.3, 0.95]])

    def tearDown(self):
        vs._matrix = self.old
        self.tmp.cleanup()

    def test_catalogue_lists_each_video_once_without_private_ones(self):
        self.assertEqual([(v["id"], v["channel"]) for v in vh.catalogue(self.db)], [("a2", "Some One"), ("b", "Some One"), ("c", "Some One")])

    def test_listed_words_match_whole_words_only(self):
        ids = lambda words: [v["id"] for v in vh.drop_listed(vh.catalogue(self.db), words)]
        self.assertEqual(ids(["zzword"]), ["a2", "b"])
        self.assertEqual(ids(["zzwor"]), ["a2", "b", "c"])

    def test_model_answer_is_checked_kept_and_not_asked_twice(self):
        asked = []
        def ask(goal, videos):
            asked.append([v["id"] for v in videos])
            return {"by": "groq", "groups": vh._parse_groups('x {"groups":[{"name":"Basics","videos":[1,1,99,"2"]},{"name":"","videos":[2]},5]} y', len(videos))}
        for goal in ("Spring  Boot", "spring boot"):
            r = vh.goal_groups(self.db, FakeClient(), goal, ask, ["zzword"])
            self.assertEqual(r["groups"], [{"name": "Basics", "ids": ["a2"]}])
        self.assertEqual(asked, [["a2", "b"]])

    def test_without_the_model_only_close_matches_and_nothing_kept(self):
        r = vh.goal_groups(self.db, FakeClient(), "spring boot", None)
        self.assertEqual((r["by"], r["groups"]), ("local", [{"name": "Closest matches", "ids": ["a2", "b"]}]))
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM goal_pick").fetchone()[0], 0)
        c.close()

    def test_not_for_this_goal_and_undo(self):
        ids = lambda g: [i for x in vh.goal_groups(self.db, FakeClient(), g)["groups"] for i in x["ids"]]
        vh.reject(self.db, "Spring Boot", "a2")
        self.assertEqual((ids("spring boot"), ids("java")), (["b"], ["a2", "b"]))
        vh.reject(self.db, "spring boot", "a2", undo=True)
        self.assertEqual(ids("spring boot"), ["a2", "b"])

    def test_progress(self):
        vh.save_progress(self.db, "b", 42)
        v = {x["id"]: x for x in vh.catalogue(self.db)}["b"]
        self.assertEqual((v["pos"], v["status"]), (42, "in_progress"))
        with self.assertRaises(KeyError):
            vh.save_progress(self.db, "nope", 1)

    def test_broken_model_answers_are_refused(self):
        for bad in ("", "no json", '{"groups": 3}', '{"other": []}', "[1]"):
            self.assertIsNone(vh._parse_groups(bad, 3))


class TestMayPlay(unittest.TestCase):
    """A sealed plan that blocks YouTube also blocks playing in Vidura."""

    def ask(self, policy, tester):
        from dhriti.bridge import BridgeHandler, BridgeState
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tester.json").write_text(json.dumps(tester), encoding="utf-8")
            h = BridgeHandler.__new__(BridgeHandler)
            h.home, h.ledger, h.state = Path(d), None, BridgeState()
            h.state._policy = policy
            got = {}
            h._send = lambda code, body: got.update(body, code=code)
            h._vidura_home("/api/vidura/home/may_play", {})
            return got

    def test_may_play(self):
        blocks = {"enforce": True, "blocked_domains": ["m.youtube.com"], "expires_at": "2026-11-02T18:00:00+05:30"}
        on = {"features": {"site_blocking": "on"}}
        self.assertTrue(self.ask(blocks, on)["blocked"])
        self.assertFalse(self.ask({**blocks, "enforce": False}, on)["blocked"])
        self.assertFalse(self.ask({**blocks, "blocked_domains": ["reddit.com"]}, on)["blocked"])
        self.assertFalse(self.ask(blocks, {**on, "master": "paused"})["blocked"])
        self.assertFalse(self.ask(blocks, {"features": {"site_blocking": "watch"}})["blocked"])


class TestExplainedBlocks(unittest.TestCase):
    def test_wall_says_who_and_how_to_change(self):
        html = (ROOT / "extension" / "blocked.html").read_text(encoding="utf-8")
        for row in ("What I stopped", "Check applied", "Why I intervened", "Decision made by", "Evidence available", "When", "To review or change"):
            self.assertIn(f"<dt>{row}</dt>", html)

    def test_browser_policy_page_is_replaced(self):
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["incognito"], "split")   # "spanning" makes Brave refuse the wall in private windows
        self.assertIn('"webNavigation"', (ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        bg = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn("ERR_BLOCKED_BY_ADMINISTRATOR", bg)
        self.assertIn('wallTab(tabId, "list", LIST_WHY', bg)   # locked sites are never named


class TestRefusedPost(unittest.TestCase):
    def test_the_next_request_on_the_same_connection_still_works(self):
        import http.client
        from dhriti.bridge import BridgeServer, BridgeState
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            srv = BridgeServer("127.0.0.1", 0, "tok", BridgeState(), home=d)
            srv.start()
            try:
                c = http.client.HTTPConnection("127.0.0.1", srv.port_bound, timeout=5)
                c.request("POST", "/events", '{"type":"x"}', {"X-Dhriti-Token": "old"})
                r = c.getresponse(); r.read(); self.assertEqual(r.status, 401)
                c.request("GET", "/healthz")
                r = c.getresponse(); r.read(); self.assertEqual(r.status, 200)
                c.close()
            finally:
                srv.stop()


class TestStaleBrowserPolicy(unittest.TestCase):
    def test_a_site_dhriti_no_longer_blocks_waits_instead_of_bouncing(self):
        bg = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        fn = bg[bg.index("async function explainPolicyBlock"):bg.index("chrome.webNavigation.onErrorOccurred")]
        self.assertIn('TIMED_GATE + "?held=1&u=" + url', fn)
        self.assertIn('lockedOn(t, "image_search_block")', fn)
        gate = (ROOT / "extension" / "timegate.js").read_text(encoding="utf-8")
        self.assertIn("ERR_BLOCKED_BY_ADMINISTRATOR", gate)      # asks the browser before moving on
        self.assertNotIn("few seconds", gate)


class TestPopup(unittest.TestCase):
    def test_popup_stays_small(self):
        html = (ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("<section>"), 5)   # where you are, the two watchers, park, goals, timed sites
        self.assertEqual(html.count("<details"), 2)      # all pages, more for this page
        self.assertEqual(html.count("<script"), 1)


if __name__ == "__main__":
    unittest.main()
