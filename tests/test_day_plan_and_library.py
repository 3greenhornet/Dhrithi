"""Day plan (quick seal, changes after the seal) and the Vidura library
(browse, status, operator labels, channel backfill). Bridge tests use a
temp database and a patched Vidura path, never the operator's home."""
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dhriti import constants  # noqa: E402
from test_plumbing import DhritiTestCase  # noqa: E402
from dhriti.bridge import BridgeServer, BridgeState  # noqa: E402
from dhriti.contract import ContractService, validate  # noqa: E402
from dhriti.day_plan import DayPlanError, DayPlanService  # noqa: E402
from dhriti.db import Database  # noqa: E402
from dhriti.errors import ContractError  # noqa: E402
from dhriti.ledger import Ledger  # noqa: E402
from dhriti.vidura_corpus import ViduraCorpus  # noqa: E402

T1 = [{"id": "t-1", "label": "3 tree problems", "kind": "dsa", "evidence": {"class": "manual"}}]


class TestQuickContract(unittest.TestCase):
    def test_quick_plan_needs_only_what_was_typed(self):
        validate({"form": "quick", "contract_line": "trees", "targets": T1})

    def test_belief_group_stays_all_or_nothing(self):
        with self.assertRaises(ContractError):
            validate({"form": "quick", "contract_line": "trees", "targets": T1,
                      "main_belief_metric": "problems solved"})

    def test_full_form_is_unchanged(self):
        with self.assertRaises(ContractError):
            validate({"contract_line": "trees", "targets": T1})


class TestDayPlan(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dhriti-plan-"))
        self.db = Database(self.dir / "d.sqlite3")
        ContractService(self.db).seal("2026-12-09", {"form": "quick", "contract_line": "trees", "targets": T1})
        self.plan = DayPlanService(self.db)

    def tearDown(self):
        self.db.conn.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_sealed_contract_is_never_rewritten(self):
        self.plan.add_target("2026-12-09", "graphs", kind="dsa")
        self.plan.drop_target("2026-12-09", "t-1", "moved to tomorrow")
        sealed = ContractService(self.db).payload_of(ContractService(self.db).for_day("2026-12-09"))
        self.assertEqual(sealed["targets"], T1)

    def test_add_done_drop_merge(self):
        a = self.plan.add_target("2026-12-09", "graphs BFS", kind="DSA", minutes=40)
        self.assertEqual(a["id"], "a-1")
        self.assertTrue(a["added_after_seal"])
        self.plan.set_done("2026-12-09", "a-1")
        self.plan.drop_target("2026-12-09", "t-1", "moved to tomorrow")
        merged = {t["id"]: t for t in self.plan.merged_targets("2026-12-09", T1)}
        self.assertEqual(merged["t-1"]["status"], "dropped")
        self.assertEqual(merged["t-1"]["drop_reason"], "moved to tomorrow")
        self.assertEqual(merged["a-1"]["status"], "done")
        self.plan.set_done("2026-12-09", "a-1", False)
        merged = {t["id"]: t for t in self.plan.merged_targets("2026-12-09", T1)}
        self.assertEqual(merged["a-1"]["status"], "open")

    def test_dropping_needs_a_reason_adding_does_not(self):
        with self.assertRaises(DayPlanError):
            self.plan.drop_target("2026-12-09", "t-1", "  ")
        with self.assertRaises(DayPlanError):
            self.plan.add_target("2026-12-09", "   ")

    def test_kind_suggestions_lead_with_own_history(self):
        self.plan.add_target("2026-12-09", "x", kind="system design")
        kinds = self.plan.kind_history()
        self.assertEqual(kinds[:2], ["dsa", "system design"])


class TestLibrary(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dhriti-lib-"))
        self.c = ViduraCorpus(self.dir / "v.sqlite3")
        self.c.ingest_youtube_playlist_json({"entries": [
            {"id": "aaa", "title": "Binary trees in one shot", "channel": "Striver", "duration": 3600},
            {"id": "bbb", "title": "Relaxing rain", "uploader": "Calm", "duration": 600},
        ]})

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_channel_is_searchable(self):
        r = self.c.browse(q="striver")
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["items"][0]["title"], "Binary trees in one shot")

    def test_status_and_operator_label(self):
        iid = self.c.browse(q="rain")["items"][0]["id"]
        self.c.set_status(iid, "archived")
        self.c.set_facet(iid, "domain", "Music")
        item = self.c.browse(filters={"status": "archived"})["items"][0]
        self.assertEqual(item["facet_domain"], "music")
        self.assertEqual(item["domain_by"], "operator")
        self.assertEqual(self.c.counts()["labelled_by_you"]["domain"], 1)
        with self.assertRaises(ValueError):
            self.c.set_status(iid, "deleted")
        with self.assertRaises(KeyError):
            self.c.set_status("nope", "completed")

    def test_backfill_fills_channel_and_joins_collection(self):
        """A video in Watch Later and Liked is TWO facts: the origin column
        keeps the first import, the second sync joins the Liked videos
        collection. The old behaviour relabelled the origin — losing the
        Watch Later membership — which was a membership-destroying bug."""
        self.c.add_item(url="https://youtu.be/ccc", title="Old import", kind="video",
                        source="youtube_watch_later", external_id="ccc")
        res = self.c.backfill_from_playlist_json({"entries": [{"id": "ccc", "channel": "NeetCode"}]},
                                                 source="youtube_liked")
        self.assertEqual(res, {"channels_filled": 1, "collections_joined": 1})
        item = self.c.browse(q="neetcode")["items"][0]
        # the origin stays what it was; the membership is what grew
        self.assertEqual(item["source"], "youtube_watch_later")
        self.assertIn("Liked videos", item["collections"])
        self.assertIn("Watch Later", item["collections"])
        # counts see the collection, and the collection filter finds it
        self.assertEqual(self.c.counts()["collection"].get("Liked videos"), 1)
        self.assertEqual(self.c.browse(filters={"collection": "Liked videos"})["total"], 1)


class TestBridgeRoutes(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dhriti-br-"))
        self.db = Database(self.dir / "d.sqlite3")
        self.vpath = self.dir / "v.sqlite3"
        ViduraCorpus(self.vpath).ingest_youtube_playlist_json(
            {"entries": [{"id": "aaa", "title": "Graphs playlist", "channel": "Striver", "duration": 900}]})
        self.patch = mock.patch.object(constants, "DB_VIDURA_PATH", self.vpath)
        self.patch.start()
        self.server = BridgeServer("127.0.0.1", 0, "tok", BridgeState(), ledger=Ledger(self.db), home=self.dir)
        self.server.start()
        self.base = f"http://127.0.0.1:{self.server.port_bound}"

    def tearDown(self):
        self.server.stop()
        self.patch.stop()
        self.db.conn.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _req(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), ""

    def test_seal_stores_only_typed_fields(self):
        code, body, _ = self._req("/ritual/seal", {"contract_line": "trees", "targets": [{"label": "3 problems", "kind": "dsa"}, {"label": "  "}]})
        self.assertEqual(code, 200, body)
        row = self.db.query_one("SELECT payload_json FROM contract WHERE kind='daily' AND state='SEALED'")
        payload = json.loads(row["payload_json"])
        self.assertEqual(payload["form"], "quick")
        self.assertNotIn("identity_statement", payload)       # nothing invented (OD-5)
        self.assertNotIn("main_belief", payload)
        self.assertEqual([t["label"] for t in payload["targets"]], ["3 problems"])

    def test_plan_changes_need_a_sealed_plan(self):
        code, _, _ = self._req("/ritual/target/add", {"label": "x"})
        self.assertEqual(code, 409)

    def test_add_then_state_and_targets_include_it(self):
        self._req("/ritual/seal", {"contract_line": "trees", "targets": [{"label": "3 problems"}]})
        code, _, _ = self._req("/ritual/target/add", {"label": "Graphs playlist", "kind": "dsa"})
        self.assertEqual(code, 200)
        code, _, _ = self._req("/ritual/target/drop", {"target_id": "t-1", "reason": ""})
        self.assertEqual(code, 400)
        _, body, _ = self._req("/ritual/state")
        st = json.loads(body)
        self.assertEqual([t["label"] for t in st["targets"]], ["3 problems", "Graphs playlist"])
        self.assertIn("dsa", st["kind_suggestions"])

    def test_library_routes(self):
        _, body, _ = self._req("/api/vidura/browse?q=striver")
        d = json.loads(body)
        self.assertEqual(d["total"], 1)
        iid = d["items"][0]["id"]
        code, _, _ = self._req("/api/vidura/item", {"item_id": iid, "status": "completed", "domain": "dsa"})
        self.assertEqual(code, 200)
        _, body, _ = self._req("/api/vidura/counts")
        counts = json.loads(body)["counts"]
        self.assertEqual(counts["status"], {"completed": 1})
        self.assertEqual(counts["labelled_by_you"]["domain"], 1)

    def test_search_route_strong_gate_and_collections(self):
        """The banner's request (?strong=1) only gets strong matches and
        every item says which collections it lives in; the punctuation
        query gets an empty list, not the newest items."""
        _, body, _ = self._req("/api/vidura/search?q=striver&strong=1")
        d = json.loads(body)
        self.assertEqual(d["count"], 1)
        self.assertEqual(d["items"][0]["match"], "strong")
        self.assertIn("Watch Later", d["items"][0]["collections"])
        _, body, _ = self._req("/api/vidura/search?q=!!")
        self.assertEqual(json.loads(body)["count"], 0)
        _, body, _ = self._req("/api/vidura/search?q=striver")
        d = json.loads(body)
        self.assertEqual(d["count"], 1)         # a manual search keeps every match

    def test_hypotheses_route_keeps_the_rival_stories(self):
        code, body, _ = self._req("/api/hypotheses",
                                  {"goal": "sql for the interview",
                                   "text": "watched a comedy clip (youtube)", "witness": "operator"})
        self.assertEqual(code, 200, body)
        d = json.loads(body)
        keys = {c["key"] for c in d["situation"]["candidates"]}
        self.assertIn("recommendation_driven", keys)
        self.assertIn("observation_error", keys)
        code, body, _ = self._req("/api/hypotheses?goal=sql%20for%20the%20interview")
        page = json.loads(body)
        self.assertEqual(len(page["situations"]), 1)
        self.assertIsNotNone(page["situations"][0]["contrarian"])

    def test_dashboard_fonts_are_served_and_escapes_refused(self):
        code, body, ctype = self._req("/fonts/lora.woff2")
        self.assertEqual(code, 200)
        self.assertEqual(ctype, "font/woff2")
        code, _, _ = self._req("/fonts/montserrat.woff2")
        self.assertEqual(code, 200)
        code, _, _ = self._req("/..%2f..%2fdhriti%2fbridge.py")
        self.assertNotEqual(code, 200)

    def test_dashboard_has_no_invented_numbers(self):
        html = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "dashboard").glob("*.*") if p.suffix in (".html", ".js"))
        for fake in ("88% (3h 40m)", "Session Active: 42m", "2.3h", "15m / 15m",
                     "LeetCode Binary Tree Traversals", "Kunal Kushwaha"):
            self.assertNotIn(fake, html)
        self.assertNotIn("I am a sovereign engineer", (ROOT / "dhriti/bridge.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class TestAppLauncher(unittest.TestCase):
    """Blockers with tamper protection (Cold Turkey) close the browser when
    their extension is disabled, so the default launch must keep the
    operator's own profile and extensions."""

    def _launch_args(self, **kw):
        from dhriti import app
        with mock.patch.object(app, "ensure_daemon_running"), \
                mock.patch.object(app, "ensure_sidecar_running"), \
                mock.patch.object(app, "find_browser_app_binary", return_value=r"C:\x\brave.exe"), \
                mock.patch.object(app.subprocess, "Popen") as popen, \
                mock.patch("builtins.print"), \
                tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(app.os.environ, {"DHRITI_HOME": tmp}):
            app.launch_desktop_app(**kw)   # never opens a real window or touches ~/.dhriti
        return popen.call_args[0][0]

    def test_default_keeps_profile_and_extensions(self):
        args = self._launch_args()
        self.assertTrue(any(a.startswith("--app=") for a in args))
        self.assertFalse(any(a.startswith(("--user-data-dir", "--disable-extensions", "--load-extension")) for a in args))

    def test_isolated_never_disables_other_extensions_by_flag(self):
        args = self._launch_args(isolated=True)
        self.assertTrue(any(a.startswith("--user-data-dir") for a in args))
        self.assertFalse(any(a.startswith("--disable-extensions-except") for a in args))


class _FakeEmbed:
    """Deterministic stand-in for the sidecar: bag-of-words vectors."""
    backend = "fake"
    VOCAB = ["tree", "graph", "bfs", "dfs", "anime", "goku", "probability", "write", "code", "explain", "why", "hint", "full", "kafka"]

    def embed(self, texts, kind="plain"):
        out = []
        for t in texts:
            w = t.lower()
            v = [float(w.count(x)) for x in self.VOCAB] + [0.01]
            out.append(v)
        return out


class TestSemantic(DhritiTestCase):
    def test_vidura_index_search_and_plan_picks(self):
        import sqlite3, tempfile
        from dhriti import vidura_semantic as vs
        d = Path(tempfile.mkdtemp()) / "v.sqlite3"
        c = sqlite3.connect(d)
        c.execute("CREATE TABLE content_item (id TEXT PRIMARY KEY, kind TEXT, source TEXT, external_id TEXT, url TEXT, title TEXT, description TEXT, duration_s INT, saved_at TEXT, status TEXT, facet_domain TEXT)")
        rows = [("a", "Binary tree traversal", "unopened"), ("b", "Goku anime fights", "unopened"),
                ("c", "Graph BFS DFS", "completed"), ("d", "Kafka in 10 minutes", "unopened")]
        c.executemany("INSERT INTO content_item (id,title,description,status,url) VALUES (?,?,'',?,'u')", rows)
        c.commit(); c.close()
        vs._cache.clear(); vs._status["running"] = False
        st = vs.build_index(d, _FakeEmbed())
        self.assertIsNone(st["error"])
        self.assertEqual(vs.status(d)["indexed"], 4)
        hits = vs.search(d, _FakeEmbed(), "tree problems", k=2)
        self.assertEqual(hits[0]["id"], "a")
        groups = vs.for_plan(d, _FakeEmbed(), ["graph bfs practice"])
        self.assertNotIn("c", [i["id"] for i in groups[0]["items"]])   # completed items are not offered
        self.assertEqual(vs.suggest_domains(d, _FakeEmbed(), ["a"]), {})  # no labels -> no guesses

    def test_chat_watch_never_stores_text_and_learns(self):
        from dhriti.chat_watch import ChatWatch
        cw = ChatWatch(self.db, _FakeEmbed(), ledger=self.ledger)
        r = cw.check("why does a tree traversal work", "chatgpt.com", "/c/1", "2026-11-02")
        self.assertEqual(r["verdict"], "no_plan")
        cw.label(r["check_id"], "learning")
        raw = json.dumps([dict(x) for x in self.db.query("SELECT * FROM event WHERE event_type IN ('chat_check','chat_label')")])
        self.assertNotIn("traversal", raw)
        self.assertIn("prompt_sha256", raw)
        with self.assertRaises(ValueError):
            cw.label(r["check_id"], "nonsense")


class TestIntent(DhritiTestCase):
    def test_query_check_hashes_and_learns_from_corrections(self):
        from dhriti import intent as I
        I._seed_cache.clear()
        svc = I.IntentService(self.db, _FakeEmbed(), ledger=self.ledger, home=self.home)
        r = svc.check_query("explain tree traversal", "google")
        self.assertIn(r["verdict"], ("allow", "block"))
        svc.label(r["check_id"], "bad")
        again = svc.check_query("explain tree traversal", "google")
        self.assertEqual((again["verdict"], again["reason"]), ("block", "your earlier correction"))
        raw = json.dumps([dict(x) for x in self.db.query("SELECT * FROM event WHERE event_type LIKE 'intent_%'")])
        self.assertNotIn("traversal", raw)

    def test_operator_topics_come_from_tester_settings(self):
        from dhriti import intent as I
        from dhriti.tester import TesterStore
        I._seed_cache.clear()
        TesterStore(self.home).set_extra(bad_topics=["anime goku fights", " "], youtube_offplan_limit=99)
        st = TesterStore(self.home).load()
        self.assertEqual(st["bad_topics"], ["anime goku fights"])
        self.assertEqual(st["youtube_offplan_limit"], 20)
        r = I.IntentService(self.db, _FakeEmbed(), home=self.home).check_query("goku anime", "youtube")
        self.assertEqual(r["topic"], "anime goku fights")


class TestListedWhilePaused(DhritiTestCase):
    def test_list_words_hold_without_any_model(self):
        from dhriti import intent as I
        (self.home / "blocklist.txt").write_text("[words]\nzebrafish\nowl\n", encoding="utf-8")
        svc = I.IntentService(self.db, None, ledger=self.ledger, home=self.home)   # no model at all
        v = lambda **k: svc.listed(**k)["verdict"]
        self.assertEqual(v(text="cute zebra*ish pictures"), "block")
        self.assertEqual(v(text="java collections"), "allow")
        self.assertEqual(v(host="rokuzebrafish.com"), "block")
        self.assertEqual(v(host="zebrafish2read.net"), "block")
        self.assertEqual(v(host="knowledge-bowl.org"), "allow")       # short words never match inside names
        self.assertEqual(v(host="myzebrafishery.org"), "allow")       # in the middle: not a match
        raw = json.dumps([dict(x) for x in self.db.query("SELECT * FROM event")])
        self.assertNotIn("zebrafish", raw)

    def test_pause_never_lifts_the_locked_switches(self):
        bg = (Path(__file__).resolve().parents[1] / "extension" / "background.js").read_text(encoding="utf-8")
        for bad in ('levelOf(t, "block_list") === "on"', 'levelOf(t, "image_search_block") === "on"'):
            self.assertNotIn(bad, bg)     # levelOf answers "off" while paused


class TestFocus(DhritiTestCase):
    def test_goals_judge_and_trackers(self):
        from dhriti import focus as F
        F._state.clear(); F._vec_cache.clear()
        judge = F.FocusJudge(self.home, db=None, client=_FakeEmbed(), ledger=self.ledger, llm_enabled=False)
        self.assertEqual(judge.judge("tree bfs", "search")["verdict"], "no_focus")     # idle without goals
        judge.store.add_goal("tree graph bfs dfs", "test")
        judge.store.add_goal("tree graph bfs dfs", "test")                            # no duplicates
        self.assertEqual(len(judge.store.day()["goals"]), 1)
        self.assertEqual(judge.judge("graph bfs", "search")["verdict"], "on")
        off = judge.judge("goku anime", "chat")
        self.assertEqual(off["verdict"], "off")
        acts = [judge.track("chat", off, key="t1")["action"] for _ in range(3)]
        self.assertEqual(acts, ["none", "none", "remind"])                           # several, never one reply
        self.assertEqual(judge.track("chat", {"verdict": "on"}, key="t1")["tracker"]["off_in_a_row"], 0)
        judge.store.set_limits({"youtube_minutes": 1})
        self.assertEqual(judge.track("youtube", off, seconds=30)["action"], "none")
        self.assertEqual(judge.track("youtube", off, seconds=30)["action"], "remind")
        judge.store.grant("youtube", 10)
        self.assertEqual(judge.track("youtube", off, seconds=30)["action"], "none")    # grant holds it off
        judge.store.correct(off["text_sha256"], True)
        self.assertEqual(judge.judge("goku anime", "chat")["by"], "your correction")


class TestNativeHost(unittest.TestCase):
    def test_unknown_command_and_frame_roundtrip(self):
        import io, struct
        from dhriti import native_host as N
        self.assertFalse(N.handle({"cmd": "nope"})["ok"])
        buf = io.BytesIO()
        class _O:  # stdout stand-in with .buffer
            buffer = buf
        old = sys.stdout
        sys.stdout = _O()
        try:
            N._write({"a": 1})
        finally:
            sys.stdout = old
        raw = buf.getvalue()
        self.assertEqual(json.loads(raw[4:4 + struct.unpack("<I", raw[:4])[0]]), {"a": 1})


class TestLocksAndCarry(unittest.TestCase):
    def test_typing_lock(self):
        from dhriti.tester import new_challenge, check_challenge
        ch = new_challenge("image_search_block")
        self.assertGreaterEqual(len(ch["text"]), 250)
        self.assertFalse(check_challenge(ch["id"], "image_search_block", "wrong"))
        ch = new_challenge("image_search_block")
        self.assertTrue(check_challenge(ch["id"], "image_search_block", "  " + ch["text"].replace(" ", "\n", 3)))
        self.assertFalse(check_challenge(ch["id"], "image_search_block", ch["text"]))  # single use

    def test_carry_and_grant_cap(self):
        import tempfile, datetime as dt
        from dhriti.focus import FocusStore
        with tempfile.TemporaryDirectory() as d:
            st = FocusStore(Path(d))
            y = (dt.date.today() - dt.timedelta(days=1)).isoformat()
            st._save({"days": {y: {"goals": [{"id": "a", "text": "Java OOP"}], "grants": []}}})
            self.assertEqual([g["source"] for g in st.day()["goals"]], ["carried"])
            st.grant("youtube", 10); st.grant("youtube", 10)
            with self.assertRaises(ValueError):
                st.grant("youtube", 10)


class TestDisguiseCleaner(unittest.TestCase):
    # "zzbadword" stands in for an operator list entry; no real list terms in the repo
    LIST = ["zzbadwords", "zzbadword", "two word"]

    def test_tricks_caught_and_normal_words_pass(self):
        from dhriti.intent import disguised_hit
        for q in ["zz*adword", "zzbadwoord", "z z b a d w o r d", "zzb@dword", "p0rn", "n*de pics", "two  word"]:
            self.assertIsNotNone(disguised_hit(q, self.LIST), q)
        for q in ["authentication error java", "stephen king", "kitchen hen recipe", "graph nodes",
                  "baked cake", "erratic behaviour", "hamster cage setup", "itching skin", "nicole kidman", "philosophy",
                  "bootstrap tutorial", "booking.com", "horn of africa", "heat movie al pacino"]:
            self.assertIsNone(disguised_hit(q, self.LIST), q)


class TestBlockListFileDeleted(unittest.TestCase):
    def test_deleting_the_whole_file_also_waits(self):
        import tempfile
        from dhriti import blocklist
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(blocklist.load(d)["sites"], [])
            f = Path(d) / "blocklist.txt"
            f.write_text("[sites]\nexample.com\n", encoding="utf-8")
            self.assertEqual(blocklist.load(d)["sites"], ["example.com"])
            f.unlink()
            self.assertEqual(blocklist.load(d)["sites"], ["example.com"])


class TestBlockListLocks(unittest.TestCase):
    def test_a_listed_word_is_not_a_guess_but_a_near_spelling_is(self):
        from dhriti.intent import disguised_hit, spelling_guess
        w = ["zzbadword"]
        for q, guess in (("zzbadword", False), ("the zzbadword pics", False), ("zz*badword", False), ("zzb4dword", False), ("zzbadwrd", True)):
            self.assertTrue(disguised_hit(q, w), q)
            self.assertEqual(spelling_guess(q, w), guess, q)

    def test_time_sinks_change_at_once(self):
        import tempfile
        from dhriti import blocklist as b
        d = Path(tempfile.mkdtemp())
        (d / "blocklist.txt").write_text("[distraction_sites]\na.example\n", encoding="utf-8")
        b._cache.clear(); self.assertEqual(b.load(d)["distraction_sites"], ["a.example"])
        (d / "blocklist.txt").write_text("[distraction_sites]\n", encoding="utf-8")
        b._cache.clear(); self.assertEqual(b.load(d)["distraction_sites"], [])

    def test_block_list_is_typing_locked(self):
        from dhriti.tester import LOCKED_OFF
        self.assertIn("block_list", LOCKED_OFF)
        self.assertIn("image_search_block", LOCKED_OFF)

    def test_removed_entries_cool_off_for_24h(self):
        import json, tempfile
        from dhriti import blocklist as b
        d = Path(tempfile.mkdtemp())
        (d / "blocklist.txt").write_text("[sites]\na.example\nb.example\n", encoding="utf-8")
        b._cache.clear(); self.assertEqual(sorted(b.load(d)["sites"]), ["a.example", "b.example"])
        (d / "blocklist.txt").write_text("[sites]\na.example\n", encoding="utf-8")
        b._cache.clear(); self.assertIn("b.example", b.load(d)["sites"])      # still in force
        st = json.loads((d / "blocklist_state.json").read_text())
        st["sites"]["b.example"] -= 25 * 3600
        (d / "blocklist_state.json").write_text(json.dumps(st))
        b._cache.clear(); self.assertNotIn("b.example", b.load(d)["sites"])   # after 24 h
