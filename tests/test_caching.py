"""Never paying twice for the same thing (dhriti/caching.py): answers of the goal and the safety
check kept on disk by fingerprint, one diary of every request that leaves the laptop, and the
day's budget that survives a restart. No model runs here; the answers are made up.

The rules under test come from docs/WORK_LEFT.md, section 3.
"""
import json
import tempfile
import time
import unittest
from pathlib import Path

from dhriti import focus, intent, trail_links
from dhriti.caching import AnswerCache, Requests
from test_observer import T0, st


class CacheCase(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)


class TestAnswerCache(CacheCase):
    def test_an_answer_comes_back_after_a_restart_and_not_when_the_fingerprint_changes(self):
        a, b = AnswerCache(self.home), AnswerCache(self.home)          # a restart in between
        a.put("goal", "v1", "groq:m", "the goals and the text", {"relevant": True, "why": "it helps"})
        self.assertEqual(b.get("goal", "v1", "groq:m", "the goals and the text"), {"relevant": True, "why": "it helps"})
        for part, version, model, ctx in [("goal", "v2", "groq:m", "the goals and the text"),      # the prompt changed
                                          ("safety", "v1", "groq:m", "the goals and the text"),    # another part
                                          ("goal", "v1", "groq:other", "the goals and the text"),  # another model
                                          ("goal", "v1", "groq:m", "other goals")]:                # other goals
            self.assertIsNone(b.get(part, version, model, ctx), (part, version, model))

    def test_wipe_empties_the_answers_for_the_end_of_the_teaching(self):
        a = AnswerCache(self.home)
        a.put("goal", "v1", "groq:m", "key", {"relevant": False, "why": "off topic"})
        self.assertEqual(a.wipe(), 1)
        self.assertIsNone(AnswerCache(self.home).get("goal", "v1", "groq:m", "key"))
        self.assertEqual(a.wipe(), 0)                                    # nothing left the second time


class TestRequests(CacheCase):
    def test_one_count_for_all_parts_that_survives_a_restart(self):
        r = Requests(self.home)
        r.sent("links", "big", 900, 8)
        r.sent("chats", "big", 1200, 12)
        r.sent("goal", "big", 300, 2, cached=True, changed=True)
        again = Requests(self.home)                                     # a restart
        self.assertEqual(again.count(), 2)                              # a cache hit is no request that left
        self.assertEqual(again.count("big"), 2)
        t = again.tally()
        self.assertEqual((t["all"], t["parts"]["chats"]["chars"], t["parts"]["goal"]["cached"], t["parts"]["goal"]["n"]), (2, 1200, 1, 1))

    def test_groqs_own_count_is_kept_over_a_restart(self):
        r = Requests(self.home)
        r.seen_left("big", 41, 100, T0)
        self.assertEqual(Requests(self.home).left_of("big"), (41, 100, T0))

    def test_the_diary_keeps_no_words_of_the_person(self):
        r = Requests(self.home)
        r.sent("links", "big", 900, 8)
        self.assertNotIn(b"links", b"")  # the row holds counts and short part names only
        raw = (self.home / "requests.sqlite3").read_bytes()
        for word in (b"query", b"text", b"prompt", b"question"):
            self.assertNotIn(word, raw)


class Words:
    """Stand-in for the sidecar: a text is the bag of its words."""
    def embed(self, texts, kind=""):
        out = []
        for t in texts:
            v = [0.0] * 64
            for w in str(t).lower().split():
                v[sum(map(ord, w)) % 64] += 1.0
            out.append(v if any(v) else [1.0] + [0.0] * 63)
        return out


class TestGoalCheck(CacheCase):
    def setUp(self):
        super().setUp()
        self.said = []

    def test_the_same_question_is_not_asked_again_also_after_a_restart(self):
        focus.FocusStore(self.home).add_goal("finish the thesis")
        real = focus.ask_llm

        def fake(env_file, goals, text, kind, timeout=4.0):
            self.said.append(text)
            return {"relevant": True, "why": "works on it", "topic": "", "points": [], "provider": "groq"}, 400, 9
        focus.ask_llm = fake
        focus.ON, focus.OFF = 2.0, -2.0                    # every text lands in the unsure band, so the model is asked
        try:
            j = focus.FocusJudge(self.home, client=Words())
            self.assertEqual(j.judge("how do rivers form", "search")["by"], "llm:groq")
            focus._llm_cache.clear()                       # a restart
            j2 = focus.FocusJudge(self.home, client=Words())
            self.assertEqual(j2.judge("how do rivers form", "search")["by"], "cache:groq")
            focus.FocusStore(self.home).add_goal("learn the piano")     # the day's goals changed
            self.assertEqual(j2.judge("how do rivers form", "search")["by"], "llm:groq")
        finally:
            focus.ask_llm, focus.ON, focus.OFF = real, 0.58, 0.48
            focus._llm_cache.clear()
        self.assertEqual(len(self.said), 2)                # only the first ask and the one after the goals changed
        t = Requests(self.home).tally()
        self.assertEqual((t["parts"]["goal"]["n"], t["parts"]["goal"]["cached"]), (3, 1))   # one of the three answered without asking


class TestSafetyCheck(CacheCase):
    def setUp(self):
        super().setUp()
        self.said, self.real = [], (focus.open_online, focus._env_keys)

    def tearDown(self):
        focus.open_online, focus._env_keys = self.real
        intent._llm_cache.clear()

    def test_the_second_ask_of_the_same_text_comes_from_the_disk(self):
        class Reply:
            def read(self):
                return json.dumps({"choices": [{"message": {"content": '{"block": false, "why": "a film title"}'}}]}).encode()

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def open_online(req, timeout):
            self.said.append(1)
            return Reply()

        focus.open_online = open_online
        focus._env_keys = lambda env: {"GROQ_API_KEY": "k"}
        first = intent.ask_safety_llm(self.home, "heat movie", "search")
        intent._llm_cache.clear()                          # a restart
        again = intent.ask_safety_llm(self.home, "heat movie", "search", lean=True)
        self.assertEqual((first["block"], again["block"], again["why"]), (False, False, "a film title"))
        self.assertEqual(len(self.said), 1)                # asked once, answered twice
        t = Requests(self.home).tally()
        self.assertEqual((t["parts"]["safety"]["n"], t["parts"]["safety"]["cached"]), (2, 1))
        self.assertEqual(t["parts"]["safety"]["changed"], 1)   # the local model leaned block; the answer let it through


class TestTrailDiary(CacheCase):
    def test_a_sent_request_is_counted_even_when_it_is_refused(self):
        import urllib.error
        from dhriti import trail_links

        def open_online(req, timeout):
            raise urllib.error.HTTPError("url", 429, "no", {"retry-after": "30", "x-ratelimit-remaining-requests": "0",
                                                           "x-ratelimit-limit-requests": "100"}, None)

        real, real_keys, real_open = trail_links._diary, focus._env_keys, focus.open_online
        trail_links._diary = lambda: Requests(self.home)
        focus._env_keys = lambda env: {"GROQ_API_KEY": "k"}
        focus.open_online = open_online
        try:
            with self.assertRaises(trail_links.Busy):
                trail_links.ask_whole(str(self.home / ".env"), "the text", 3.0)
        finally:
            from dhriti import llm
            trail_links._diary, focus._env_keys, focus.open_online = real, real_keys, real_open
            trail_links.LEFT.clear()
            llm.LEFT.clear()
            llm._cooldown.clear()
        self.assertEqual(Requests(self.home).count(), 0)          # a refused request is not a used one...
        self.assertEqual(Requests(self.home).tally()["parts"]["links"]["n"], 1)   # ...but it stands in the diary
        self.assertEqual(Requests(self.home).left_of(trail_links.MODEL)[:2], (0, 100))   # Groq's own count, kept


class TestChatsSendOnlyWhatIsNew(CacheCase):
    def setUp(self):
        super().setUp()
        from dhriti import chats as C
        from dhriti.chats import Chats
        self.C, self.Chats = C, Chats
        self.t = 1_800_000_000.0
        self.c = Chats(self.home, Words(), now=lambda: self.t)

    def say(self, *qs):
        conv = ""
        for i, q in enumerate(qs):
            self.t += 60
            conv = self.c.add(f"e{i}", "chatgpt.com/c/1", "ChatGPT", q)
            self.c.answer(f"e{i}", f"answer about {q}")
        return conv

    def test_a_later_reading_sends_the_state_and_the_new_not_the_old_again(self):
        conv = self.say(*[f"question {i} about the trip to lisbon" for i in range(1, 21)])
        self.c.read(conv, lambda p: {"items": [], "why": {}, "about": {}})      # a reading that gave nothing: lines are the laptop's
        self.c.run("UPDATE conv SET upto=14 WHERE id=?", (conv,))
        self.c.run("UPDATE line SET name='Trip to Lisbon', aim='what to see in Lisbon', sure='high' WHERE conv=? AND line=1", (conv,))
        sent, shown = [], [14, 15, 16, 17, 18, 19, 20]      # the last one of the old line, then what is new

        def ask(p):
            sent.append(p)
            return {"why": {}, "about": {str(n): "follows" for n in shown},
                    "items": [{"line": 1, "name": "Trip to Lisbon", "aim": "what to see in Lisbon", "changed": "", "from": 0,
                               "messages": sorted(shown), "sure": "high"}]}

        self.c.read(conv, ask)
        p = sent[0]
        self.assertIn("An earlier reading of this chat found the lines below", p)   # the state, in place of old messages
        self.assertIn('Line 1 "Trip to Lisbon"', p)
        self.assertIn("question 15 about the trip to lisbon", p)                     # what is new is sent...
        self.assertIn("question 20 about the trip to lisbon", p)
        self.assertNotIn("question 3 about the trip to lisbon", p)                   # ...the old messages are not
        self.assertEqual(shown[-6:], [15, 16, 17, 18, 19, 20])                       # new ones, with one old for the handover

    def test_the_first_reading_still_sends_the_whole_window(self):
        conv = self.say("butler that watches me", "not like a parent", "how would it know", "what would it say", "is that not spying")
        sent = []
        self.c.read(conv, lambda p: (sent.append(p), {"items": [], "why": {}, "about": {}})[1])
        self.assertNotIn("An earlier reading", sent[0])
        for q in ("butler that watches me", "is that not spying"):
            self.assertIn(q, sent[0])


class TestTheSentenceWeighedAgain(CacheCase):
    def setUp(self):
        super().setUp()
        from dhriti import observer as ob
        from dhriti import thought as th
        from test_observer import vec
        self.th, self.ob = th, ob
        self.t = T0 + 3000
        self.o = ob.Observer(self.home, lambda: self.t)
        ob._mind.pop(str(self.o.path), None)
        th.LEFT.clear()
        self.sent = []
        for s in (st(0, "bee hive in winter"), st(1, "honey from the bee hive in winter"), st(2, "queen of the bee hive", at=3000)):
            self.o._read(self.o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})

    def think(self):
        return self.th.Thoughts(self.o).think(lambda p: (self.sent.append(p), {"items": []})[1], lambda t: False)

    def test_an_old_sentence_is_weighed_against_the_real_steps_without_its_own_words(self):
        self.o.run("INSERT INTO thought VALUES (?,?,?,?,?,?,?,?)", ("s0", self.t - 7 * 3600, "Finding out how bees winter", "high", "[]", "[]", "groq", 2))
        self.th.LEFT[self.th.MODEL] = (99, 100, time.time())        # the day's allowance is not the thing tested here
        self.think()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("bee hive in winter", self.sent[0])           # the real steps stand there
        self.assertNotIn("read earlier as", self.sent[0])           # its own earlier sentence does not
        self.t += 700
        self.think()
        self.assertEqual(len(self.sent), 1)                         # once a day a line, not more

    def test_a_fresh_sentence_is_not_weighed_again(self):
        self.o.run("INSERT INTO thought VALUES (?,?,?,?,?,?,?,?)", ("s0", self.t - 600, "Finding out how bees winter", "high", "[]", "[]", "groq", 3))
        self.th.LEFT[self.th.MODEL] = (99, 100, time.time())
        self.t += 700
        self.assertEqual(self.think(), 0)
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
