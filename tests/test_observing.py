"""Watching without blocking: the chat as a conversation, screen time by subject, the daily copy, and the pause that leaves them on."""
import datetime as dt
import json
import re
import sqlite3
import unittest
import zipfile
from pathlib import Path

from test_plumbing import DhritiTestCase

from dhriti import chat_context as C, screen_time as S, trail as T
from dhriti.tester import THROUGH_PAUSE

ROOT = Path(__file__).resolve().parents[1]


class Model:
    """Each known word is a direction of its own."""
    WORDS = ["java", "tree", "node", "biryani", "rice", "goa", "beach"]
    def embed(self, texts, kind="plain"):
        out = []
        for t in texts:
            v = [float(w in t.lower()) for w in self.WORDS] + [0.05]
            out.append(v)
        return out


class Probe:
    def __init__(self): self.win, self.quiet = ("code", "main.py - VS Code"), 0
    def front(self): return self.win
    def idle(self): return self.quiet


TREE = {"first": {"q": "java tree", "a": "a tree of node objects"}, "last": [{"q": "java tree", "a": "a tree of node objects"}, {"q": "delete a node", "a": "java tree node code"}]}


class TestChat(unittest.TestCase):
    def rel(self, text, ctx): return C.read(Model(), text, ctx)["rel"]

    def test_on_away_and_back(self):
        self.assertEqual(self.rel("balance a java tree", TREE), "on")
        self.assertEqual(self.rel("best biryani", TREE), "away")
        self.assertEqual(self.rel("explain that again", TREE), "on")       # points at the chat
        self.assertEqual(self.rel("why does biryani use rice", TREE), "away")
        gone = {"first": TREE["first"], "last": [{"q": "biryani", "a": "rice"}, {"q": "rice", "a": "biryani rice"}]}
        self.assertEqual(self.rel("java tree node", gone), "back")
        self.assertIsNone(C.read(Model(), "hello", {"last": []}))
        self.assertIsNone(C.read(Model(), "hello", "nonsense"))


class TestTrailReadsTheChat(DhritiTestCase):
    def test_leaving_the_subject_inside_a_chat_is_a_jump(self):
        T._live.clear(); T._topic_vecs[:] = []; T._queue.clear()
        tr = T.Trail(self.home, Model())
        tr._topics = lambda: [[1.0 if i == 0 else 0.0] * 8 for i in range(len(T.TOPICS))]
        a = tr.add("java tree", "chat", "ChatGPT", key="c1")["entry"]
        b = tr.add("delete a node of the java tree", "chat", "ChatGPT", key="c1", context=TREE)["entry"]
        c = tr.add("best biryani", "chat", "ChatGPT", key="c1", context=TREE)["entry"]
        self.assertEqual((b["parent"], b["move"], b["link"]), (a["id"], "deeper", "same chat"))
        self.assertEqual((c["parent"], c["move"], c["step"]), (b["id"], "away", "jump"))
        self.assertEqual(tr.state()["talk"]["rel"], "away")
        self.assertEqual(tr.state()["talk"]["turns"], 2)
        for f in self.home.iterdir():              # the answers are never on disk
            if f.is_file():
                self.assertNotIn(b"node objects", f.read_bytes())


class TestScreen(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = dt.datetime(2026, 11, 2, 10, 0).timestamp()
        self.p, self.level = Probe(), True
        self.s = S.Sampler(self.home, self.p, lambda title, site: ("", False) if "secret" in title else ("Java coding" if "java" in title else "", True), lambda: self.level, now=lambda: self.t)
        self.st = S.ScreenTime(self.home, now=lambda: self.t)
        S._tab.clear(); S._forgot["at"] = 0

    def go(self, secs):
        for _ in range(int(secs / 5)):
            self.t += 5; self.s.tick(); self.s.name_waiting()

    def rows(self): return self.st.run("SELECT * FROM span ORDER BY start")

    def test_a_site_needs_the_same_title_as_the_window(self):
        S.tab_seen({"browser": "brave", "site": "docs.test", "title": "java trees", "entry": "e1"}, self.t)
        self.p.win = ("brave", "java trees - Brave"); self.go(120)
        self.p.win = ("brave", "something else - Brave"); self.go(120)       # not told about, or private
        self.p.win = ("notepad", "x"); self.go(60)
        r = self.rows()
        self.assertEqual([(x["app"], x["site"], x["topic"], x["entry"]) for x in r[:2]], [("Brave", "docs.test", "Java coding", "e1"), ("Brave", "", "", "")])
        self.assertAlmostEqual(r[0]["end"] - r[0]["start"], 120, delta=6)

    def test_private_and_explicit_leave_nothing(self):
        S.tab_seen({"private": True, "site": "hidden.test", "title": "java hidden"}, self.t)
        self.p.win = ("brave", "java hidden - Brave (Private)"); self.go(60)
        S.tab_seen({"browser": "brave", "site": "bad.test", "title": "secret page"}, self.t)
        self.p.win = ("brave", "secret page - Brave"); self.go(120)
        self.p.win = ("notepad", "x"); self.go(30)
        raw = (self.home / "screen.sqlite3").read_bytes()
        for x in (b"hidden.test", b"bad.test", b"secret", b"java hidden"):
            self.assertNotIn(x, raw)

    def test_nobody_there(self):
        self.go(60)
        for _ in range(60):
            self.p.quiet += 5; self.go(5)
        self.assertLess(sum(x["end"] - x["start"] for x in self.rows()), 80)        # the idle minutes are taken off again
        self.p.quiet = 0; self.p.win = ("lockapp", ""); n = len(self.rows()); self.go(60)
        self.assertEqual(len(self.rows()), n)
        self.level = False; self.p.win = ("code", "a"); self.go(60)
        self.assertEqual(len(self.rows()), n)

    def test_sleep_is_a_gap(self):
        self.go(60); self.t += 3600; self.go(60)
        self.assertLess(sum(x["end"] - x["start"] for x in self.rows()), 130)

    def test_skip_deletes_and_stops(self):
        self.go(60); self.st.skip("vs code", True); self.go(60)
        self.assertEqual(self.rows(), [])
        self.st.skip("VS Code", False); self.go(60)
        self.assertTrue(self.rows())
        self.st.clear("2026-11-02"); n = self.t; self.go(60)
        self.assertTrue(all(r["start"] >= n for r in self.rows()))

    def put(self, at, secs, topic, app="Brave", site=""):
        self.st.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"{at}", at, at + secs, app, site, topic, "", ""))

    def test_day_patterns_and_where_you_were(self):
        for i in range(3):
            a = self.t - i * 86400
            self.put(a, 1500, "Java coding", site="docs.test")
            self.put(a + 1500, 20, "Music", site="tunes.test")                # a glance does not break it
            self.put(a + 1520, 600, "Java coding", site="docs.test")
            self.put(a + 2120, 600, "News", site="news.test")
            self.put(a + 2720, 900, "Java coding", site="docs.test")
        self.t += 3620
        d = self.st.day()
        self.assertEqual((d["changes"], d["longest"]["secs"], d["topics"][0]["name"]), (2, 2100, "Java coding"))
        p = d["patterns"]
        self.assertEqual((p["days"], p["to"][0]["name"], p["to"][0]["times"], p["to"][0]["back"], p["wait"]), (3, "news.test", 3, 3, 600))
        self.assertIsNone(self.st.resume())
        self.put(self.t + 1200, 10, "", app="VS Code"); self.t += 1215
        r = self.st.resume()
        self.assertEqual((r["name"], r["where"]), ("Java coding", "docs.test"))
        self.st.settings(resumed=r["id"]); self.assertIsNone(self.st.resume())

    def test_too_few_days_say_nothing(self):
        self.put(self.t, 3600, "News")
        self.t += 3700
        self.assertEqual(self.st.day()["patterns"], {"days": 1, "need": 3})


class TestCopy(DhritiTestCase):
    def test_one_a_day_seven_kept(self):
        from dhriti import daily_copy as B
        c = sqlite3.connect(self.home / "trail.sqlite3"); c.execute("CREATE TABLE x (a)"); c.execute("INSERT INTO x VALUES (7)"); c.commit(); c.close()
        (self.home / "bridge_token").write_text("t"); (self.home / "focus.json").write_text("{}")
        (self.home / "backups").mkdir(exist_ok=True); (self.home / "backups" / "mine.zip").write_text("not ours")
        for i in range(10):
            p = B.ensure(self.home, dt.date(2026, 11, 1) + dt.timedelta(days=i))
        self.assertEqual(len(B.copies(self.home)), 7)
        self.assertTrue((self.home / "backups" / "mine.zip").exists())
        with zipfile.ZipFile(p) as z:
            self.assertNotIn("bridge_token", z.namelist()); self.assertIn("focus.json", z.namelist())
            z.extract("trail.sqlite3", self.home / "back")
        c = sqlite3.connect(self.home / "back" / "trail.sqlite3"); self.assertEqual(c.execute("SELECT a FROM x").fetchone(), (7,)); c.close()


class TestWhatLeavesTheLaptop(DhritiTestCase):
    def test_of_a_chat_only_the_question(self):
        from dhriti.focus import FocusJudge
        T._topic_vecs[:] = []
        j = FocusJudge(self.home, client=Model())
        from unittest import mock
        with mock.patch.object(T.Trail, "points", return_value=["Java coding"]):
            out = j._to_send("User: how do nodes work Assistant: my very own answer text", "chat")
        self.assertIn("how do nodes work", out); self.assertIn("Java coding", out)
        self.assertNotIn("very own answer", out)

    def test_private_and_listed_are_never_asked_online(self):
        s = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        a = s[s.index('if path in ("/api/focus/judge"'):]
        self.assertLess(a.index('payload.get("private")'), a.index("judge.judge("))
        self.assertIn('record=path.endswith("judge") and not payload.get("private")', a)


class TestPause(unittest.TestCase):
    def test_the_same_list_in_three_places(self):
        for f in ("features.js", "background.js"):
            s = (ROOT / "extension" / f).read_text(encoding="utf-8")
            self.assertEqual(tuple(json.loads(re.search(r"THROUGH_PAUSE = (\[[^\]]+\])", s)[1])), THROUGH_PAUSE)
            self.assertIn("!THROUGH_PAUSE.includes(id)) return \"off\"", s)


class TestSearchEscape(DhritiTestCase):
    def test_counts_without_the_words(self):
        from unittest import mock
        from dhriti.search_escape import SearchEscapeDetector
        d = SearchEscapeDetector(self.db, {}, self.clock)
        with mock.patch.object(SearchEscapeDetector, "_join", return_value=("dsa", 4, 12)):
            self.assertTrue(d.note("my very own words", "Google search"))
        r = dict(self.db.query_one("SELECT * FROM search_escape"))
        self.assertEqual((r["matched_category"], r["unopened_count"]), ("dsa", 4))
        self.assertNotIn("very own", json.dumps(r, default=str))


if __name__ == "__main__":
    unittest.main()
