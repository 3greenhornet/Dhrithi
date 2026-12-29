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
        for s in (T._topic_vecs, T._live, T._private, T._hushed, T._calm, T._queue):
            s.clear()
        T._wait.update(until=0.0, failed=0)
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

    def test_no_goal_chat_prompts_after_two_distinct_subject_exchanges(self):
        first = self.go("explain a left join in detail", surface="chat", key="c1", mark="none")
        second = self.go("do pandas have tails", surface="chat", key="c1", mark="none")
        self.assertEqual(first["step"], "start")
        self.assertEqual(second["step"], "jump")
        result = self.tr.run()
        self.assertTrue(result["no_goal_chat"])
        self.assertTrue(result["ask"])
        self.assertEqual(result["jumps"], 1)

    def test_no_goal_chat_does_not_prompt_when_subject_is_unchanged(self):
        self.go("explain a left join in detail", surface="chat", key="c1", mark="none")
        self.go("show another left join example", surface="chat", key="c1", mark="none")
        self.assertFalse(self.tr.run()["ask"])

    def test_three_jumps_ask_with_or_without_goals_and_answering_calms(self):
        self.go("left join")
        self.go("dolphin")
        self.assertFalse(self.tr.run()["ask"])
        self.go("heat movie")
        r = self.tr.run()
        self.assertTrue(r["ask"])
        self.assertEqual((r["jumps"], r["topics"], r["from"]["topic"]), (2, 3, "SQL databases"))
        self.tr.calm()
        self.assertFalse(self.tr.run()["ask"])
        self.go("biryani")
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


class TestTree(TrailCase):
    """What led to what. The model proposes; this code decides and counts."""

    def bond(self):
        ids = [self.go(x, online=True)["id"] for x in ("heat movie", "qwerty car", "biryani of actors")]
        asked = []
        def ask(p):
            asked.append(p)
            return [{"n": 1, "parent": 0, "sure": "low", "label": "James Bond", "guess": "Looking at Bond films."},
                    {"n": 2, "parent": 1, "sure": "high", "move": "away", "link": "the DB5 is Bond\u2019s car", "label": "Aston\u2011Martin DB5", "guess": "Exploring the cars in Bond films"},
                    {"n": 3, "parent": 2, "sure": "medium", "move": "away", "link": "supercars", "label": "Actors' cars", "also": 1}]
        self.assertEqual(self.tr.link_waiting(ask), {"linked": 3})
        return ids, asked[0]

    def get(self, i):
        return self.tr._get(i, False)

    def test_links_names_and_one_request_for_all_that_wait(self):
        (a, b, c), text = self.bond()
        self.assertIn("heat movie", text)
        self.assertEqual([self.get(x)["parent"] for x in (a, b, c)], ["", a, b])
        self.assertEqual((self.get(b)["label"], self.get(b)["sure"], self.get(c)["sure"], self.get(c)["also"]), ("Aston-Martin DB5", "clear", "maybe", a))
        h = self.tr.here()
        self.assertEqual(([x["name"] for x in h["path"]], h["steps"], h["count"]), (["James Bond", "Aston-Martin DB5", "Actors' cars"], 2, 3))
        self.assertEqual([x["sure"] for x in h["path"]], ["", "clear", "maybe"])    # the pill draws one kind of arrow per kind of evidence
        t = self.tr.day()["branches"]
        self.assertEqual((len(t), t[0]["name"], t[0]["guess"], t[0]["steps"]), (1, "James Bond", "Exploring the cars in Bond films", 2))
        self.assertEqual(self.tr.link_waiting(lambda p: self.fail("nothing waits")), {})

    def test_going_deeper_is_no_jump_and_back_to_the_start_ends_the_run(self):
        (a, b, c), _ = self.bond()
        self.assertEqual([self.get(x)["step"] for x in (b, c)], ["jump", "jump"])
        d = self.go("tail of craig", online=True)["id"]
        self.assertTrue(self.tr.run()["jumps"] >= 2)
        self.tr.link_waiting(lambda p: [{"n": 4, "parent": 1, "sure": "high", "move": "deeper", "label": "Daniel Craig"}])
        self.assertEqual(self.get(d)["step"], "back")
        self.assertEqual(self.tr.run()["jumps"], 0)

    def test_returning_to_the_start_is_no_jump_whatever_the_model_calls_it(self):
        for x in ("biryani", "price of ipl", "left join", "biryani rice"):
            self.go(x, online=True)
        self.tr.link_waiting(lambda p: [{"n": 2, "parent": 1, "sure": "high", "move": "away"}, {"n": 4, "parent": 2, "sure": "high", "move": "away"}])
        self.assertEqual(self.tr._last(False)[-1]["step"], "back")
        self.assertFalse(self.tr.run()["ask"])

    def test_follow_ups_do_not_repeat_the_name_in_the_path(self):
        self.go("explain a left join in detail please", surface="chat", key="c")
        self.go("explain that again", surface="chat", key="c")
        self.assertEqual([x["name"] for x in self.tr.here()["path"]], ["SQL databases"])

    def test_a_link_the_person_rejected_is_not_proposed_again(self):
        (a, b, c), _ = self.bond()
        self.tr.relink(b, "")                                     # the person: not from there
        T._live.clear()                                           # what even a restart forgets
        self.assertEqual([(r["entry"], r["parent"]) for r in self.tr._run("SELECT entry, parent FROM no")], [(b, a)])
        self.tr._run("UPDATE trail SET sure='' WHERE id=?", (b,))  # read afresh, as a later round may
        num, by = {a: 1, b: 2, c: 3}, {1: {"id": a}, 2: {"id": b}, 3: {"id": c}}
        self.tr._take(b, {"n": 2, "parent": 1, "sure": "high", "move": "away", "link": "another wording"}, num, by, lambda t: True)
        self.assertEqual(self.get(b)["parent"], "")               # in other words: still no
        self.tr._take(c, {"n": 3, "parent": 1, "sure": "high", "move": "away"}, num, by, lambda t: True)
        self.assertEqual(self.get(c)["parent"], a)                # another origin is not refused

    def test_bad_answers_cannot_break_the_tree(self):
        a, b = self.go("heat movie", online=True)["id"], self.go("biryani", online=True)["id"]
        self.tr.link_waiting(lambda p: [{"n": 1, "parent": 2, "sure": "high"}, {"n": 2, "parent": 77, "sure": "high", "label": None}, {"n": "x"}, {}])
        self.assertEqual((self.get(a)["parent"], self.get(b)["parent"]), ("", ""))
        self.go("dolphin", online=True)
        self.tr.link_waiting(lambda p: [{"n": 3, "parent": 1, "sure": "high", "label": "badword here"}], clean=lambda t: "badword" not in t)
        self.assertEqual(T.name(self.tr._last(False)[-1]), "Animal facts")

    def test_what_is_never_sent(self):
        self.go("dolphin", online=False)
        self.go("heat movie zz", surface="youtube", online=True)
        self.go("biryani", private=True, online=False)
        self.assertEqual(T._queue, [])
        self.go("mail me at a.b@c.com or +91 98480 12345 about sk-abcDEF1234567890abcdef99", online=True)
        sent = []
        self.tr.link_waiting(lambda p: sent.append(p) or [])
        for x in ("a.b@c.com", "98480", "abcDEF", "biryani", "heat movie zz"):
            self.assertNotIn(x, sent[0])
        self.assertIn("[email]", sent[0])
        e = self.go("ipl", online=True)
        self.tr.hush("ipl")
        self.assertNotIn(e["id"], T._queue)

    def test_groq_limit_waits_and_then_sends_the_rest(self):
        self.go("heat movie", online=True)
        def full(p):
            raise T.Busy(20)
        self.assertEqual(self.tr.link_waiting(full), {"wait": 20})
        self.assertFalse(self.tr.state()["linking"])
        self.tr.link_waiting(lambda p: self.fail("too early"))
        self.go("biryani", online=True)
        self.assertTrue(self.tr.state()["linking"])
        self.assertEqual(self.tr.link_waiting(lambda p: [{"n": 1}, {"n": 2}]), {"linked": 2})

    def test_a_request_that_keeps_failing_rests_and_is_not_lost(self):
        a = self.go("biryani")["id"]
        e = self.go("heat movie", online=True)["id"]
        def broken(p):
            raise OSError("no network")
        for _ in range(3):
            self.assertEqual(self.tr.link_waiting(broken)["error"], "OSError")
            self.t += 61
        self.assertEqual((T._queue, self.tr.state()["linking"]), ([e], False))      # no turning gear, no hammering
        self.assertGreater(self.tr.link_waiting(broken)["wait"], 400)
        self.t += 600
        self.tr.link_waiting(lambda p: [{"n": 2, "parent": 1, "sure": "high", "link": "food"}])
        self.assertEqual((T._queue, self.get(e)["parent"]), ([], a))

    def test_a_click_is_a_fact_and_the_operators_word_is_final(self):
        a, b = self.go("heat movie")["id"], self.go("biryani")["id"]
        c = self.go("ipl", came_from=a, online=True)["id"]
        self.tr.link_waiting(lambda p: [{"n": 3, "parent": 2, "sure": "high", "link": "food"}])
        self.assertEqual((self.get(c)["parent"], self.get(c)["sure"]), (a, "fact"))
        self.tr.relink(c, b)
        self.assertEqual((self.get(c)["parent"], self.get(c)["sure"]), (b, "you"))
        with self.assertRaises(ValueError):
            self.tr.relink(b, c)
        self.tr.relink(c, "")
        self.assertEqual(self.get(c)["parent"], "")

    def test_without_groq_the_same_subject_is_still_linked(self):
        a = self.go("left join")["id"]
        self.go("dolphin")
        e = self.go("inner join")
        self.assertEqual((e["parent"], e["sure"], e["step"]), (a, "maybe", "back"))

    def test_deleting_the_start_keeps_the_rest_together(self):
        (a, b, c), _ = self.bond()
        self.tr.drop(b)
        self.assertEqual(self.get(c)["parent"], a)
        self.tr.set_branch(a, flag="parked")
        self.tr.drop(a)
        self.assertEqual((self.get(c)["parent"], self.get(c)["flag"]), ("", "parked"))

    def test_on_purpose_is_left_alone(self):
        (a, *_), _ = self.bond()
        d = self.go("ipl", online=True)["id"]
        self.assertFalse(self.tr.run()["ask"])      # the link is still being looked for
        self.tr.link_waiting(lambda p: [{"n": 4, "parent": 3, "sure": "high", "move": "away"}])
        self.assertTrue(self.tr.run()["ask"])
        self.tr.set_branch(d, flag="purpose")
        self.assertEqual(self.get(a)["flag"], "purpose")
        self.assertFalse(self.tr.run()["ask"])

    def test_answers_about_worth_move_the_reminder(self):
        def one_jump():
            self.t += 4 * 3600
            for x in ("left join", "dolphin"):
                e = self.go(x)
            return e["id"]
        def two_jumps():
            self.t += 4 * 3600
            for x in ("left join", "dolphin", "heat movie"):
                e = self.go(x)
            return e["id"]
        for _ in range(2):
            i = one_jump()
            self.assertFalse(self.tr.run()["ask"])
            self.tr.set_branch(i, worth="no")
        one_jump()
        self.assertEqual((self.tr.run()["ask"], self.tr.run()["regretted"]), (True, 2))

    def test_time_and_repeats_are_added_up(self):
        a = self.go("left join")["id"]
        self.go("dolphin")
        b = self.go("left join")["id"]
        self.tr.spent(a, 40); self.tr.spent(b, 40); self.tr.spent(b, 9999)
        t = next(x for x in self.tr.day()["branches"] if x["top"]["id"] == a)
        self.assertEqual((t["count"], t["top"]["times"], t["secs"], t["top"]["secs"]), (1, 2, 140, 140))

    def test_a_file_from_before_the_tree_opens(self):
        import sqlite3
        c = sqlite3.connect(self.tr.path)
        c.execute("CREATE TABLE trail (id TEXT PRIMARY KEY, at REAL, surface TEXT, place TEXT, topic TEXT, step TEXT, mark TEXT, goal TEXT, points TEXT, h TEXT)")
        c.execute("INSERT INTO trail VALUES ('old',?, 'search','Google search','Movies','start','none','','[]','')", (self.t,))
        c.commit(); c.close()
        self.assertEqual(self.go("heat movie")["parent"], "old")
        self.assertEqual(self.tr.day()["branches"][0]["count"], 2)


class TestOnline(unittest.TestCase):
    def test_links_ask_groq_and_no_one_else(self):
        src = (ROOT / "dhriti" / "trail_links.py").read_text(encoding="utf-8")
        llm_src = (ROOT / "dhriti" / "llm.py").read_text(encoding="utf-8")
        self.assertIn("llm.call_json(", src)
        self.assertIn("GROQ_API_KEY", llm_src)
        # trail_links calls the Groq-only call_json() switchboard (never call_multi_json).
        self.assertNotIn("call_multi_json", (Path(__file__).resolve().parents[1] / "dhriti" / "trail_links.py").read_text(encoding="utf-8"))
        call_json_src = llm_src.split("def call_multi_json")[0]
        self.assertNotIn("OPENROUTER_API_KEY", call_json_src)
        self.assertNotIn("OPENAI_API_KEY", llm_src)
        from dhriti.focus import PROVIDERS
        self.assertEqual(PROVIDERS[0][0], "GROQ_API_KEY")
        self.assertEqual(PROVIDERS[0][0], "GROQ_API_KEY")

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


class TestAskLedger(TrailCase):
    """One question about a stretch of wandering, then none about it until something new happened
    (docs/FROM_ICE_AND_HARI.md, 3: ICE's refractory time and its stale questions, changed for Dhriti)."""

    def wander(self):
        ids = [self.go(x, online=True)["id"] for x in ("heat movie", "qwerty car", "biryani of actors", "tail of craig")]
        self.tr.link_waiting(lambda p: [{"n": 2, "parent": 1, "sure": "high", "move": "away", "label": "James Bond"},
                                        {"n": 3, "parent": 2, "sure": "high", "move": "away"}, {"n": 4, "parent": 3, "sure": "high", "move": "away"}])
        return ids[0]

    def test_one_question_and_not_again_until_something_new_happened(self):
        a = self.wander()
        self.assertTrue(self.tr.run()["ask"])
        self.assertTrue(self.tr.run()["ask"])                    # still standing, not a second question
        self.assertEqual(self.tr._run("SELECT COUNT(*) AS n FROM ask")[0]["n"], 1)
        self.tr.calm()
        self.assertEqual(self.tr._run("SELECT answered IS NOT NULL AS got FROM ask WHERE root=?", (a,))[0]["got"], 1)
        self.assertFalse(self.tr.run()["ask"])                   # answered: the stretch ends at the answer
        T._calm.clear()                                           # what a restart forgets (the calm is memory only)
        self.assertFalse(self.tr.run()["ask"])                    # answered, and nothing new happened: no question again
        self.go("price of ipl", online=True)
        self.tr.link_waiting(lambda p: [{"n": 5, "parent": 4, "sure": "high", "move": "away"}])
        self.assertTrue(self.tr.run()["ask"])                    # something new happened: it may ask again
        self.assertEqual(self.tr._run("SELECT COUNT(*) AS n FROM ask")[0]["n"], 2)

    def test_after_a_break_a_new_stretch_is_a_new_question(self):
        self.wander()
        self.tr.calm()
        self.t += T.GAP + 60
        self.go("price of ipl", online=True)                      # a new stretch begins on its own
        self.assertFalse(self.tr.run()["ask"])                    # one jump is not three


class TestSurfaces(unittest.TestCase):
    def test_pill_has_no_see_through_text_and_page_keys_do_not_leak(self):
        js = (ROOT / "extension" / "focus_bar.js").read_text(encoding="utf-8")
        self.assertRegex(js, r"\.pill\{[^}]*background:#14151d")
        self.assertIn("stopPropagation", js)

    def test_the_pill_claims_no_link_it_does_not_know(self):
        """A jump is not a statement about connection, and a guess must not look like a click."""
        js = (ROOT / "extension" / "focus_bar.js").read_text(encoding="utf-8")
        self.assertNotIn("Not connected to", js)                     # a jump says only: not seen
        self.assertIn("New, or I do not see the link.", js)
        self.assertIn('.ln.guess .way{stroke-dasharray', js)         # a guess draws a dotted line
        self.assertIn('.ln.none{', js)                               # unknown draws no arrow at all
        self.assertIn('SAID = { fact: "opened from there"', js)      # each kind of arrow says what it is

    def test_page_files_exist_and_every_path_is_a_route(self):
        bridge = (ROOT / "dhriti" / "bridge.py").read_text(encoding="utf-8")
        for f in ("extension/focus_bar.js", "extension/popup.js", "extension/background.js", "extension/chatguard_content.js", "extension/youtube_chain.js"):
            for p in re.findall(r'"/api/focus/([a-z_]+)"', (ROOT / f).read_text(encoding="utf-8")):
                self.assertIn(f'"/api/focus/{p}"', bridge, f)
        for p in re.findall(r'api\("([a-z_]+)"', (ROOT / "dashboard" / "trail.js").read_text(encoding="utf-8")):
            self.assertIn(f'"/api/focus/{p}"', bridge)


if __name__ == "__main__":
    unittest.main()
