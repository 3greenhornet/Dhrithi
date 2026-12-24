"""The sentence for a line of thought: what is sent, what is taken, what stays. No real Groq: a made-up answer."""
import tempfile
import unittest

from dhriti import observer as ob
from dhriti import thought as th
from test_observer import T0, st


class TestThought(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.t = T0 + 3000
        self.o = ob.Observer(d.name, lambda: self.t)
        ob._mind.pop(str(self.o.path), None)
        th.LEFT.clear()
        self.th, self.sent = th.Thoughts(self.o), []
        self.answer = {"items": [{"line": 1, "rests_on": [1, 3], "seems": "Finding out how bees winter", "sure": "high", "others": ["starting a hive", "finding out how bees winter"]}]}
        self.go(st(0, "bee hive in winter"), st(1, "SECRET TITLE bee hive", kind="video", led="s0"), st(2, "honey from the bee hive in winter"))

    def test_a_failure_is_told_until_a_later_request_goes_through(self):
        self.assertEqual(self.th.failed(), "")
        self.o.run("INSERT INTO mark VALUES ('failed there is no Groq key', ?)", (self.t,))
        self.assertEqual(self.th.failed(), "there is no Groq key")
        self.o.run("INSERT INTO mark VALUES ('asked later', ?)", (self.t + 60,))
        self.assertEqual(self.th.failed(), "")

    def test_reading_again_happens_once_and_never_over_a_correction(self):
        self.o.run("UPDATE step SET hand='s0' WHERE id='s2'")
        self.assertFalse(self.o.reread("a"))
        self.assertEqual(len(self.o.run("SELECT id FROM step")), 3)
        self.o.run("UPDATE step SET hand=NULL")
        self.assertFalse(self.o.reread("a"))            # tried once already
        self.assertTrue(self.o.reread("b"))
        self.assertEqual(self.o.run("SELECT id FROM step"), [])

    def go(self, *ss):
        for s in ss:
            self.o._read(self.o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})

    def think(self, hidden=lambda t: False):
        return self.th.think(lambda p: (self.sent.append(p), self.answer)[1], hidden)

    def test_a_guess_with_its_steps(self):
        self.assertEqual(self.think(), 1)
        v = self.th.of("s0")[0]
        self.assertEqual((v["seems"], v["steps"], v["others"], v["by"]), ("Finding out how bees winter", ["s0", "s2"], ["starting a hive"], "groq"))

    def test_only_own_words_are_sent(self):
        self.think()
        self.assertIn("bee hive in winter", self.sent[0])
        self.assertNotIn("SECRET TITLE", self.sent[0])

    def test_nothing_of_a_touched_or_private_line_is_sent(self):
        self.assertEqual((self.think(lambda t: "SECRET" in t), self.sent), (0, []))
        self.o.forget(all_=True)
        self.go(st(5, "bee hive in winter", private=True), st(6, "honey from the bee hive", private=True))
        self.assertEqual((self.think(), self.sent), (0, []))

    def test_an_answer_that_proves_nothing_is_not_taken(self):
        for bad in ({"rests_on": [1, 99]}, {"rests_on": [1, 2]}, {"rests_on": "all"}, {"rests_on": [True, 1]}, {"seems": ""}, {"seems": ["x"]}):
            self.o.run("DELETE FROM thought"), self.o.run("DELETE FROM mark")
            self.answer = {"items": [{"line": 1, "rests_on": [1, 3], "seems": "x y z", **bad}]}
            self.assertEqual(self.think(), 0, bad)
            self.assertEqual(self.th.of("s0")[0]["seems"], "")
        for bad in ({}, {"items": "no"}, {"items": [3, {"line": [1]}]}):
            self.o.run("DELETE FROM thought"), self.o.run("DELETE FROM mark")
            self.answer = bad
            self.assertEqual(self.think(), 0, bad)

    def test_not_in_the_middle_not_twice_and_not_too_often(self):
        self.t = T0 + 150
        self.assertEqual(self.think(), 0)               # still at it
        self.t = T0 + 3000
        self.think(); self.t += 3600; self.think()
        self.assertEqual(len(self.sent), 1)             # nothing new in the line
        for n in range(3, 60):
            self.go(st(n, f"bee hive honey number {n}", at=n * 1000))
            self.t = T0 + n * 1000 + 700
            self.think()
        self.assertLessEqual(len(self.sent), th.A_DAY)

    def test_versions_stay_and_own_words_win(self):
        self.think()
        self.go(st(3, "queen of the bee hive", at=4000), st(4, "bee hive honey price", at=4060))
        self.t = T0 + 6000
        self.answer["items"][0]["seems"] = "getting a hive"
        self.think()
        self.assertIn("Finding out how bees winter", self.sent[1])
        self.assertEqual([v["seems"] for v in self.th.of("s0")], ["getting a hive", "Finding out how bees winter"])
        self.th.say("s0", "a present for my aunt")
        self.go(st(5, "bee hive honey jar", at=7000), st(6, "bee hive honey label", at=7060))
        self.t = T0 + 9000
        self.think()
        self.assertEqual((len(self.sent), self.th.of("s0")[0]["seems"], self.th.of("s0")[0]["by"]), (2, "a present for my aunt", "you"))

    def test_the_rest_of_dhriti_keeps_its_share(self):
        import time
        th.LEFT[th.MODEL] = (th.SPARE - 1, 100, time.time())
        self.assertEqual((self.think(), self.sent), (0, []))

    def test_gone_with_a_step_and_with_the_record(self):
        self.think()
        self.o.forget(sid="s2")
        self.assertEqual(self.th.of("s0"), [])
        self.o.run("DELETE FROM mark")
        self.go(st(2, "honey from the bee hive in winter")); self.think()
        self.o.forget(all_=True)
        self.assertEqual(self.o.run("SELECT * FROM thought"), [])


if __name__ == "__main__":
    unittest.main()
