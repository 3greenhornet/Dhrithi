"""The trail: topics instead of text, jumps, reminders, and what is never kept."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dhriti import trail as T  # noqa: E402
from dhriti.trail_topics import FAMILIES, TOPICS, related  # noqa: E402

NAMES = list(TOPICS)


class FakeModel:
    """A text's vector points at the topic named in WORDS; anything else at no topic."""
    WORDS = {"join": "SQL databases", "python": "Python coding", "tail": "Animal facts", "dolphin": "Animal facts",
             "movie": "Movies", "biryani": "Recipes", "ipl": "Cricket", "thanks": "Small talk"}

    def embed(self, texts, kind="plain"):
        out = []
        for t in texts:
            v = [0.0] * (len(NAMES) + 1)
            if t in TOPICS.values():
                v[list(TOPICS.values()).index(t)] = 1.0
            else:
                name = next((n for w, n in self.WORDS.items() if w in t.lower()), None)
                v[NAMES.index(name) if name else -1] = 1.0
            out.append(v)
        return out


class TrailCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for s in (T._topic_vecs, T._live, T._private, T._hushed, T._calm):
            s.clear()
        self.t = 1_800_000_000.0
        self.tr = T.Trail(Path(self.tmp.name), FakeModel(), now=lambda: self.t)

    def go(self, text, mark="none", **kw):
        self.t += 60
        e = self.tr.add(text, kw.pop("surface", "search"), "Google search", **kw)["entry"]
        self.tr.mark(e["id"], mark, private=kw.get("private", False))
        return e


class TestTopics(unittest.TestCase):
    def test_labels_are_short_and_families_use_real_labels(self):
        self.assertTrue(all(len(n.split()) <= 3 and len(n) <= 20 for n in NAMES))
        self.assertEqual(set().union(*FAMILIES) - set(NAMES), set())
        self.assertTrue(related("SQL databases", "Python coding"))
        self.assertFalse(related("SQL databases", "Animal facts"))


class TestTrail(TrailCase):
    def test_steps(self):
        self.assertEqual(self.go("left join")["step"], "start")
        self.assertEqual(self.go("inner join")["step"], "same")
        self.assertEqual(self.go("python list")["step"], "close")
        e = self.go("pandas have tails??")
        self.assertEqual((e["topic"], e["step"]), ("Animal facts", "jump"))
        self.assertEqual(self.go("qwerty")["step"], "unclear")
        self.t += T.GAP
        self.assertEqual(self.go("heat movie")["step"], "start")

    def test_text_is_never_stored(self):
        self.go("do pandas have tails zzsecret")
        raw = b"".join(p.read_bytes() for p in Path(self.tmp.name).iterdir())
        self.assertNotIn(b"zzsecret", raw)
        self.assertNotIn(T.text_hash("do pandas have tails zzsecret").encode(), raw)

    def test_same_search_again_adds_nothing(self):
        a, b = self.go("left join"), self.go("Left  JOIN")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(self.tr._last(False)), 1)

    def test_going_back_to_an_earlier_search_shows_it_and_is_no_jump(self):
        for x in ("left join", "dolphin", "left join"):
            self.go(x)
        self.assertEqual([(e["topic"], e["step"]) for e in self.tr.state()["recent"]],
                         [("SQL databases", "start"), ("Animal facts", "jump"), ("SQL databases", "back")])

    def test_short_new_question_in_a_chat_is_not_a_follow_up(self):
        self.go("explain a left join in detail please", surface="chat", key="c1")
        self.assertEqual(self.go("do dolphin exist", surface="chat", key="c1")["topic"], "Animal facts")

    def test_the_answer_names_a_vague_chat_message(self):
        self.go("explain a left join in detail please", surface="chat", key="c1")
        e = self.go("and more", surface="chat", key="c1")
        self.tr.mark(e["id"], "off", points=["Movies"])
        self.assertEqual(self.tr._get(e["id"], False)["topic"], "Movies")

    def test_three_jumps_ask_with_or_without_goals_and_answering_calms(self):
        self.go("left join")
        self.go("dolphin")
        self.go("heat movie")
        self.assertFalse(self.tr.run()["ask"])
        self.go("biryani")
        r = self.tr.run()
        self.assertTrue(r["ask"])
        self.assertEqual((r["jumps"], r["topics"], r["from"]["topic"]), (3, 4, "SQL databases"))
        self.tr.calm()
        self.assertFalse(self.tr.run()["ask"])
        self.go("ipl")
        self.assertFalse(self.tr.run()["ask"])

    def test_waiting_for_the_goal_check_does_not_ask(self):
        for x in ("left join", "dolphin", "heat movie"):
            self.go(x)
        e = self.go("biryani", mark="none")
        self.tr._run("UPDATE trail SET mark='pending' WHERE id=?", (e["id"],))
        self.assertFalse(self.tr.run()["ask"])

    def test_something_on_a_goal_ends_the_run(self):
        for x in ("dolphin", "heat movie", "biryani"):
            self.go(x, "off")
        self.go("left join", "on")
        self.assertEqual(self.tr.run()["jumps"], 0)
        self.go("ipl", "off")
        self.assertEqual(self.tr.run()["jumps"], 1)

    def test_hidden_and_blocked_leave_nothing(self):
        r = self.tr.add("left join", "search", hidden=lambda t, v: True)
        self.assertTrue(r["hidden"] and r["entry"] is None)
        e = self.go("dolphin")
        self.tr.hush("Dolphin")     # the slower check blocked it after all
        self.assertIsNone(self.tr._get(e["id"], False))
        self.assertTrue(self.tr.add("dolphin", "search")["hidden"])

    def test_private_windows_stay_in_memory_and_apart(self):
        self.go("left join")
        e = self.go("dolphin", private=True)
        self.assertEqual(e["step"], "start")
        self.assertEqual([x["topic"] for x in self.tr.state(True)["recent"]], ["Animal facts"])
        self.assertEqual([x["topic"] for x in self.tr.state(False)["recent"]], ["SQL databases"])
        self.assertEqual(len(self.tr.day()["entries"]), 1)
        self.t += 3700
        self.assertEqual(self.tr.state(True)["recent"], [])

    def test_follow_up_in_a_chat_keeps_its_topic(self):
        self.go("explain a left join in detail please", surface="chat", key="c1")
        self.go("python", surface="search")
        self.assertEqual(self.go("explain that again", surface="chat", key="c1")["topic"], "SQL databases")

    def test_better_name_from_the_online_answer_moves_the_step(self):
        self.go("left join")
        e = self.go("qwerty")
        self.tr.mark(e["id"], "off", topic="Movies", points=["Movies", "plot holes"])
        e = self.tr._get(e["id"], False)
        self.assertEqual((e["topic"], e["step"], e["points"]), ("Movies", "jump", ["plot holes"]))
        self.tr.mark(e["id"], "off", topic="something it made up")
        self.assertEqual(self.tr._get(e["id"], False)["topic"], "Movies")

    def test_online_answer_does_not_rename_a_sure_topic(self):
        e = self.go("pandas have tails??")
        self.tr.mark(e["id"], "off", topic="Data analysis")
        self.assertEqual(self.tr._get(e["id"], False)["topic"], "Animal facts")

    def test_points_of_an_answer(self):
        long = lambda w: f"this line talks about {w} for a while"
        self.assertEqual(self.tr.points("\n".join([long("join")] * 4 + [long("python")] * 3 + [long("movie")]), "SQL databases"), ["Python coding"])
        self.assertEqual(self.tr.points("ok", "x"), [])

    def test_two_requests_at_once_load_the_topics_once(self):
        import threading
        import time
        class Slow(FakeModel):
            def embed(self, texts, kind="plain"):
                time.sleep(0.05)
                return super().embed(texts, kind)
        self.tr.client = Slow()
        ts = [threading.Thread(target=self.tr._name, args=([[1.0]],)) for _ in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(len(T._topic_vecs), len(NAMES))
        T._topic_vecs.clear()       # after a restart: read from disk, not computed again
        asked = []
        class Count(FakeModel):
            def embed(self, texts, kind="plain"):
                asked.extend(texts)
                return super().embed(texts, kind)
        self.tr.client = Count()
        self.assertEqual(len(self.tr._topics()), len(NAMES))
        self.assertEqual(len(asked), 1)

    def test_day_drop_and_clear(self):
        a = self.go("left join")
        self.go("dolphin")
        self.tr.drop(a["id"])
        d = self.tr.day()
        self.assertEqual([e["topic"] for e in d["entries"]], ["Animal facts"])
        self.assertEqual(self.tr.clear(d["day"]), 1)
        self.assertEqual(self.tr.day()["entries"], [])


class TestOnline(unittest.TestCase):
    def test_a_dead_ipv6_address_is_not_tried_first(self):
        import socket
        from unittest import mock
        from dhriti import focus
        tried = []
        class Sock:
            def __init__(self, family, *_): self.family = family
            def settimeout(self, _): pass
            def close(self): pass
            def connect(self, addr):
                tried.append(self.family)
                raise OSError("closed")
        found = [(socket.AF_INET6, 1, 6, "", ("::1", 443, 0, 0)), (socket.AF_INET, 1, 6, "", ("127.0.0.1", 443))]
        with mock.patch.object(focus.socket, "getaddrinfo", return_value=found), mock.patch.object(focus.socket, "socket", Sock):
            with self.assertRaises(OSError):
                focus._HTTPS("x", 443, timeout=1, context=focus._ssl_ctx()).connect()
        self.assertEqual(tried, [socket.AF_INET, socket.AF_INET6])


class TestSurfaces(unittest.TestCase):
    def test_pill_has_no_see_through_text_and_page_keys_do_not_leak(self):
        js = (ROOT / "extension" / "focus_bar.js").read_text(encoding="utf-8")
        self.assertRegex(js, r"\.pill\{[^}]*background:#141726")
        self.assertIn("stopPropagation", js)

    def test_page_files_exist_and_every_path_is_a_route(self):
        bridge = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        for f in ("extension/focus_bar.js", "extension/popup.js", "extension/background.js", "extension/chatguard_content.js", "extension/youtube_chain.js"):
            for p in re.findall(r'"/api/focus/([a-z_]+)"', (ROOT / f).read_text(encoding="utf-8")):
                self.assertIn(f'"/api/focus/{p}"', bridge, f)
        for p in re.findall(r'api\("([a-z_]+)"', (ROOT / "dashboard" / "trail.js").read_text(encoding="utf-8")):
            self.assertIn(f'"/api/focus/{p}"', bridge)


if __name__ == "__main__":
    unittest.main()
