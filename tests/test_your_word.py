"""The operator's word: convictions that stay, promises that hold, and notices that know when to be silent."""
import datetime as dt
import unittest

from test_plumbing import DhritiTestCase

from dhriti import trail as T
from dhriti.beliefs import Beliefs, sentences
from dhriti.doing import handed, role
from dhriti.nudge import Nudges, small_step
from dhriti.promises import OPEN, SLIP, WAIT, Promises


class TestRole(unittest.TestCase):
    def test_audience_taking_part_making(self):
        for app, site, kind, want in (("Brave", "youtube.com", "read", "watch"), ("Brave", "youtube.com", "know", "watch"), ("Brave", "netflix.com", "know", "watch"), ("Brave", "chatgpt.com", "know", "join"),
                                      ("Brave", "leetcode.com", "try", "make"), ("VS Code", "", "try", "make"), ("Word", "", "", "make"), ("Brave", "docs.google.com", "", "make"), ("WhatsApp", "", "", "join"),
                                      ("Brave", "google.com", "know", "join"), ("Brave", "notgoogle.community", "read", "watch"), ("File Explorer", "", "", ""),
                                      # what a text is about does not make it the operator's work: only the place does
                                      ("Brave", "chatgpt.com", "try", "join"), ("Brave", "chatgpt.com", "hand", "hand"), ("Claude app", "", "hand", "hand"), ("Brave", "google.com", "try", "join"), ("Brave", "youtube.com", "try", "watch"),
                                      ("Brave", "leetcode.com", "read", "make")):
            self.assertEqual(role(app, site, kind), want, (app, site, kind))


        self.assertEqual(role("Word Processor X", "", "try", sure=True), "make")            # the operator said so

    def test_an_order_to_an_ai_is_not_practice(self):
        for x in ("write a program to find prime numbers", "Can you please build me a small web shop", "yes fix them and add tests", "ok now generate the css", "give me the full code", "create a study plan for two weeks",
                  "please rewrite this email so it sounds friendly", "could you refactor this class", "I want you to design a logo", "implement login with google", "Make a table of these numbers", "translate this into French"):
            self.assertTrue(handed(x), x)
        for x in ("why does my loop never stop", "how do i write a program to find primes", "what is a build tool", "is my answer correct", "make sense of this paragraph", "my code fails, what am i doing wrong",
                  "explain how to create a table in sql", "design patterns explained", "who wrote this song", "make it clear why this works", "here is my solution, check it", "coding interview tips", ""):
            self.assertFalse(handed(x), x)


class TestPromises(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_800_000_000.0
        self.p = Promises(self.home, lambda: self.t)

    def tie(self, knot, days=1):
        return self.p.tie("No films until my test", ["films"], ["https://www.Example.com/x"], self.t + days * 86400, knot)["id"]

    def test_hold_does_not_open_and_ends_by_itself(self):
        i = self.tie("hold")
        self.assertIn("example.com", self.p.active()[0]["sites"]); self.assertIn("netflix.com", self.p.active()[0]["sites"])
        self.t += SLIP + 1
        for f in (lambda: self.p.ask(i, "please please let me in"), lambda: self.p.end(i), lambda: self.p.longer(i, self.t + 60)):
            with self.assertRaises(ValueError):
                f()
        self.t += 86400
        self.assertEqual(self.p.active(), [])

    def test_a_slip_can_be_undone_for_ten_minutes(self):
        i = self.tie("hold"); self.t += SLIP - 5
        self.p.end(i)
        self.assertEqual(self.p.active(), [])

    def test_reason_opens_for_a_while_only(self):
        i = self.tie("reason"); self.t += SLIP + 1
        with self.assertRaises(ValueError):
            self.p.ask(i, "x")
        self.assertTrue(self.p.ask(i, "class assigned this film")["open"])
        self.t += OPEN + 1
        self.assertEqual(self.p.active()[0]["open"], 0)

    def test_wait_opens_later_and_can_be_taken_back(self):
        i = self.tie("wait"); self.t += SLIP + 1
        v = self.p.ask(i, "class assigned this film")
        self.assertEqual((v["open"], round(v["opens_at"] - self.t)), (0, WAIT))
        self.p.stay(i); self.t += WAIT + 1
        self.assertEqual(self.p.active()[0]["open"], 0)
        self.p.ask(i, "class assigned this film"); self.t += WAIT + 1
        self.assertGreater(self.p.active()[0]["open"], self.t)
        self.t += OPEN + 1
        self.assertEqual((self.p.active()[0]["open"], self.p.active()[0]["on"]), (0, True))

    def test_what_cannot_be_tied(self):
        for a in (("No films", [], [], 86400, "hold"), ("No films", ["films"], [], 86400 * 30, "hold"), ("No films", ["films"], [], 10, "reason"), ("No films", [], ["localhost"], 86400, "hold"), ("No films", ["films"], [], 86400, "")):
            with self.assertRaises(ValueError):
                self.p.tie(a[0], a[1], a[2], self.t + a[3], a[4])


class TestBeliefs(DhritiTestCase):
    def test_sentences(self):
        self.assertEqual(sentences("I want to explore things, but i also want to build things. can you fix this code? i want you to be short"), ["but i also want to build things"])

    def test_change_keeps_the_earlier_words_and_gone_is_gone(self):
        b = Beliefs(self.home)
        i = b.add("I want to build things")["id"]
        with self.assertRaises(ValueError):
            b.add("i want to build THINGS")
        self.assertEqual(b.change(i, text="I want to build useful things")["before"][0]["text"], "I want to build things")
        b.change(i, state="rest"); self.assertEqual((len(b.all()), b.active()), (1, []))
        b.change(i, state="gone"); self.assertEqual(b.all(), [])


class NudgeCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        T._live.clear()
        self.base = dt.datetime.now().replace(hour=8, minute=0, second=0, microsecond=0).timestamp()
        self.t = self.base
        self.n = Nudges(self.home, now=lambda: self.t)

    def span(self, minutes, site="youtube.com", app="Brave", topic="Politics", kind="know"):
        self.n.day.screen.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"s{self.t}", self.t, self.t + minutes * 60, app, site, topic, "", kind))
        self.t += minutes * 60


class TestNudges(NudgeCase):
    def test_stretch_with_own_words(self):
        b = Beliefs(self.home); i = b.add("I want to build things")["id"]; b.change(i, toward="make")
        self.span(90); self.assertIsNone(self.n.due())                                  # no goal: later
        self.span(20); g = self.n.due()
        self.assertEqual((g["kind"], g["secs"], g["made"], g["words"]), ("stretch", 6600, 0, "I want to build things"))
        self.assertIn("Politics", g["step"])
        self.n.say(g); self.span(100)
        self.assertIsNone(self.n.due())                                                 # one a day without goals

    def test_goal_comes_first_and_earlier(self):
        self.n.day.focus.add_goal("sql joins")
        self.span(65)
        self.assertEqual((self.n.due()["words"], self.n.due()["from"]), ("sql joins", "goal"))

    def test_silent_when_something_was_made_or_it_is_over(self):
        self.span(60); self.span(15, "", "VS Code", kind="try"); self.span(60)
        self.assertIsNone(self.n.due())
        self.span(120); self.assertIsNotNone(self.n.due())
        self.t += 600; self.assertIsNone(self.n.due())                                  # nobody is there any more
        self.t += 60; self.span(5, "chatgpt.com"); self.assertIsNone(self.n.due())      # taking part now

    def test_several_browsers_ask_and_one_gets_it(self):
        import threading
        self.span(120); got = []
        ts = [threading.Thread(target=lambda: got.append(self.n.take())) for _ in range(3)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sum(g is not None for g in got), 1)
        self.assertEqual(next(g for g in got if g)["app"], "Brave")

    def test_on_purpose_and_not_today(self):
        self.n.day.focus.add_goal("sql joins")
        self.span(65); i = self.n.say(self.n.due()); self.n.answer(i, "today")
        self.span(200); self.assertIsNone(self.n.due())

    def test_nothing_recorded_says_nothing(self):
        self.assertIsNone(self.n.due())

    def test_small_step(self):
        self.assertTrue(small_step("SQL databases", "SQL databases").startswith("Write one small working example"))
        self.assertTrue(small_step("Politics", "Politics").startswith("Write what you think"))


if __name__ == "__main__":
    unittest.main()
