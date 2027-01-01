"""AI chats read as conversations: one exchange is one unit, with its reason, kept across restarts, correctable."""
import json
import unittest
import urllib.request
import urllib.error

from test_plumbing import DhritiTestCase

from dhriti import chats as C, trail as T
from dhriti.chats import Chats, conv_id


class Words:
    """Stand-in for the model: a text is the bag of its words, so tests say what is close."""
    def embed(self, texts, kind=""):
        out = []
        for t in texts:
            v = [0.0] * 64
            for w in str(t).lower().split():
                v[sum(map(ord, w)) % 64] += 1.0
            out.append(v if any(v) else [1.0] + [0.0] * 63)
        return out


def reply(items, why=None, about=None):
    return lambda p: {"items": items, "why": why or {}, "about": about or {}}


class ChatCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        C._vecs.clear(); C._words.clear(); T._live.clear(); T._queue.clear()
        self.t = 1_800_000_000.0
        self.c = Chats(self.home, Words(), now=lambda: self.t)

    def say(self, *qs, start=0, **kw):
        for i, q in enumerate(qs, start):
            self.t += 60
            conv = self.c.add(f"e{i}", "chatgpt.com/c/1", "ChatGPT", q, **kw)
            self.c.answer(f"e{i}", f"answer about {q}")
        return conv


class TestKeeping(ChatCase):
    def test_exchange_is_one_unit_and_survives_a_restart(self):
        conv = self.say("butler that watches me", "not like a parent")
        C._vecs.clear(); C._words.clear()                       # a restart
        again = Chats(self.home, Words(), now=lambda: self.t)
        again.add("e9", "chatgpt.com/c/1", "ChatGPT", "back to the butler")
        u = again.units(conv)
        self.assertEqual([(x["n"], x["q"], x["a"][:12]) for x in u], [(1, "butler that watches me", "answer about"), (2, "not like a parent", "answer about"), (3, "back to the butler", "")])

    def test_what_stood_on_the_page_before_is_taken_in_once_and_in_order(self):
        old = [{"q": "first question", "a": "one"}, {"q": "second question", "a": "two"}]
        conv = self.c.add("x", "k", "ChatGPT", "third question", old)
        self.c.add("y", "k", "ChatGPT", "fourth", old + [{"q": "third  question!", "a": "three"}])
        self.assertEqual([(u["n"], u["q"], u["a"]) for u in self.c.units(conv)], [(1, "first question", "one"), (2, "second question", "two"), (3, "third question", "three"), (4, "fourth", "")])

    def test_listed_words_and_switched_off_words_are_not_stored(self):
        conv = self.c.add("a", "k", "ChatGPT", "the secretword here", hidden=lambda t, answer=False: "secretword" in t)
        self.c.add("b", "k", "ChatGPT", "plain question", hidden=lambda t, answer=False: "secretword" in t)
        self.c.answer("b", "an answer with secretword", hidden=lambda t, answer=False: "secretword" in t)
        self.c.add("c", "k", "ChatGPT", "unstoredphrase", keep=False)
        self.c.answer("c", "unstoredanswer", keep=False)
        raw = (self.home / "chats.sqlite3").read_bytes()
        for w in (b"secretword", b"unstoredphrase", b"unstoredanswer"):
            self.assertNotIn(w, raw)
        self.assertEqual([u["hidden"] for u in self.c.units(conv)], [1, 0, 0])

    def test_forget(self):
        conv = self.say("one thing", "another")
        self.assertEqual(self.c.forget(conv), 2)
        self.assertEqual(self.c.list(), [])


class TestReading(ChatCase):
    def test_groq_never_sees_an_answer(self):
        conv = self.say("butler idea", "beliefs")
        sent = []
        self.c.read(conv, lambda p: sent.append(p) or {"items": [{"line": 1, "name": "Butler", "aim": "a", "messages": [1, 2]}]})
        self.assertIn("butler idea", sent[0]); self.assertNotIn("answer about", sent[0])

    def test_a_later_reading_corrects_the_earlier_and_the_change_is_kept(self):
        conv = self.say("alpha", "beta", "gamma")
        self.c.read(conv, reply([{"line": 1, "name": "Alpha", "aim": "know alpha", "messages": [1]}, {"line": 2, "name": "Beta", "aim": "know beta", "messages": [2, 3]}], {"2": "something else"}))
        self.assertFalse(self.c.read(conv, reply([])))              # nothing new, nothing asked
        self.say("delta", start=3)
        self.c.read(conv, reply([{"line": 1, "name": "Greek letters", "aim": "learn the letters", "changed": "from one to all", "messages": [1, 2, 3, 4], "sure": "high"}]))
        v = self.c.view(conv)
        self.assertEqual([(l["name"], l["messages"]) for l in v["lines"]], [("Greek letters", [1, 2, 3, 4])])
        self.assertEqual([len(h["lines"]) for h in v["history"]], [2, 1])

    def test_every_unit_says_why_and_what_was_seen(self):
        conv = self.say("alpha", "beta", "rice")
        self.c.read(conv, reply([{"line": 1, "name": "A", "aim": "x", "messages": [1, 2]}, {"line": 2, "name": "Rice", "aim": "y", "messages": [3]}], {"3": "a cooking question"}, {"3": "cooking rice"}))
        u = self.c.view(conv)["units"]
        self.assertEqual([x["why"] for x in u], ["the first message", "goes on from message 1", "a cooking question"])
        self.assertEqual((u[2]["about"], u[2]["seen"], u[2]["reader"]), ("Cooking rice", [1, 2], "groq"))

    def test_half_an_answer_is_no_reading(self):
        conv = self.say("alpha", "beta", "gamma")
        self.c.read(conv, reply([{"line": 1, "name": "A", "messages": [1]}]))
        self.assertEqual({x["reader"] for x in self.c.view(conv)["units"]}, {"laptop"})
        self.assertTrue(all(x["line"] for x in self.c.units(conv)))

    def test_the_operator_wins_over_every_later_reading(self):
        conv = self.say("alpha", "beta", "gamma")
        two = [{"line": 1, "name": "A", "aim": "x", "messages": [1, 2]}, {"line": 2, "name": "G", "aim": "y", "messages": [3]}]
        self.c.read(conv, reply(two))
        lines = {l["name"]: l["line"] for l in self.c.view(conv)["lines"]}
        self.c.move("e1", lines["G"]); self.c.rename(conv, lines["A"], "My name")
        self.c.move("e0", lines["A"])                                  # the same line = "right"
        self.say("delta", start=3)
        self.c.read(conv, reply([{"line": 1, "name": "A", "aim": "x", "messages": [1, 2, 4]}, {"line": 2, "name": "G", "aim": "y", "messages": [3]}]))
        v = {l["name"]: l["messages"] for l in self.c.view(conv)["lines"]}
        self.assertEqual(v, {"My name": [1, 4], "G": [2, 3]})
        self.assertEqual(self.c.score(), {"right": 1, "wrong": 1})

    def test_a_long_chat_is_read_through_a_window_that_remembers_older_lines(self):
        conv = self.say(*[f"trip {i}" for i in range(6)], *[f"java {i}" for i in range(6)])
        self.c.read(conv, reply([{"line": 1, "name": "Trip", "aim": "t", "sure": "high", "messages": list(range(1, 7))}, {"line": 2, "name": "Java", "aim": "j", "sure": "high", "messages": list(range(7, 13))}]))
        self.say(*[f"java again {i}" for i in range(12)], "trip once more", start=12)
        seen = [u["n"] for u in self.c.window(self.c.units(conv))]
        self.assertEqual(seen[:4], [1, 6, 7, 11])                      # first and last of each older line
        self.assertEqual(len(seen), 4 + C.WINDOW)
        self.c.read(conv, reply([{"line": 5, "name": "Trip", "aim": "t", "sure": "high", "messages": [1, 6, 25]}, {"line": 9, "name": "Java", "aim": "j", "sure": "high", "messages": [7, 11, *range(12, 25)]}]))
        v = {l["name"]: l["messages"] for l in self.c.view(conv)["lines"]}
        self.assertEqual(v, {"Trip": [1, 2, 3, 4, 5, 6, 25], "Java": list(range(7, 25))})      # those outside the window stay with their line

    def test_back_to_it_returns_past_the_aside_without_groq(self):
        conv = self.say("plan trip to goa beach", "java compiler error", "back to it. what about food")
        self.c.here(conv)
        us = self.c.units(conv)
        self.assertEqual((us[2]["line"], us[1]["line"] != us[0]["line"]), (us[0]["line"], True))
        self.assertIn("says it goes back", us[2]["why"])

    def test_long_message_goes_out_as_beginning_and_end(self):
        g = C.gist("My own words first. " + "pasted " * 300 + "and my real question at the end?")
        self.assertTrue(g.startswith("My own words") and g.endswith("at the end?") and len(g) < 480)


class TestTrail(ChatCase):
    def test_entries_follow_the_reading_of_the_chat(self):
        tr = T.Trail(self.home, Words(), now=lambda: self.t)
        tr._name = lambda vecs, texts=None: [(T.OTHER, 0.1) for _ in vecs]
        ids = []
        for q in ("butler idea", "seven films a day", "sticky rice", "store the beliefs"):
            self.t += 60
            T._live.clear()                                              # restarts between the messages do not cut the chat
            e = tr.add(q, "chat", "ChatGPT", key="k")["entry"]; ids.append(e["id"])
            self.c.add(e["id"], "k", "ChatGPT", q)
        conv = conv_id("k")
        self.assertEqual({tr._get(i, False)["chat"] for i in ids}, {conv})
        self.c.read(conv, reply([{"line": 1, "name": "Personal observer", "aim": "build an observer", "messages": [1, 2, 4]}, {"line": 2, "name": "Rice", "aim": "cook rice", "messages": [3]}], {}, {"1": "Butler idea", "2": "Films", "3": "Sticky rice", "4": "Beliefs"}))
        tr.from_chat(self.c.view(conv))
        e = [tr._get(i, False) for i in ids]
        self.assertEqual([x["parent"] for x in e], ["", ids[0], "", ids[1]])
        self.assertEqual([x["label"] for x in e], ["Butler idea", "Films", "Sticky rice", "Beliefs"])
        self.assertEqual(e[3]["step"], "back")
        self.assertEqual([b["title"] for b in tr.day(T._dt.date.fromtimestamp(self.t).isoformat())["branches"]], ["Personal observer", "Rice"])


class TestAddresses(DhritiTestCase):
    def test_a_web_page_cannot_give_orders(self):
        from types import SimpleNamespace
        from dhriti.bridge import BridgeHandler
        foreign = lambda o, h: BridgeHandler._foreign(SimpleNamespace(headers={k: v for k, v in (("Origin", o), ("Host", h)) if v}))
        for origin, host, want in (("https://evil.example", "127.0.0.1:1", True), ("null", "127.0.0.1:1", True), (None, "evil.example:7311", True), (None, "127.0.0.1:7311", False),
                                   ("http://127.0.0.1:7311", "127.0.0.1:7311", False), ("chrome-extension://abcdef", "127.0.0.1:7311", False)):
            self.assertEqual(foreign(origin, host), want, (origin, host))


class TestNames(unittest.TestCase):
    def test_own_words_keep_their_meaning(self):
        from dhriti.chats import own_words
        self.assertEqual(own_words("btw how do i make rice not sticky"), "Make rice not sticky")
        from dhriti.trail_links import keep_not
        for text, label, want in (("how do i make rice not sticky", "Rice sticky", "Rice not sticky"), ("exercise without equipment", "Equipment exercise", "Without equipment exercise"),
                                  ("why is my rice not cooked", "Cooking rice", "Cooking rice"), ("rice sticky", "Rice sticky", "Rice sticky"), ("i do not want to be late", "Avoid being late", "Avoid being late")):
            self.assertEqual(keep_not(text, label), want)
        self.assertEqual(own_words("so"), "So")
        self.assertLessEqual(len(own_words("explain " + "x" * 90)), 40)


if __name__ == "__main__":
    unittest.main()
