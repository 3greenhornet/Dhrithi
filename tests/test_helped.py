"""The ledger of what was said or guessed, and what became of it (helped.py).

Counts only, all of them invented here: sentences with their outcome, questions the pill asked, marks
of the testing stage. No model runs; the meanings are made by hand (test_observer.vec).
"""
import tempfile
import unittest
from pathlib import Path

from dhriti import observer as ob
from dhriti import thought as th
from dhriti.helped import DAYS, QUIET, Helped
from dhriti.readings import Readings
from dhriti.record import Record
from test_observer import T0, st, vec

BEE, TRAIN = "how bees get through winter", "steam trains in winter"


class TestHelped(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home, self.t = Path(d.name), T0 + 3000
        self.o = ob.Observer(self.home, lambda: self.t)
        ob._mind.pop(str(self.o.path), None)
        th.LEFT.clear()
        self.go(st(0, "bee hive in winter"), st(1, "how much honey does a hive give"))
        self.h = Helped(self.home)

    def go(self, *ss):
        for s in ss:
            self.o._read(self.o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})

    def say(self, line, words):
        th.Thoughts(self.o).say(line, words)

    def born(self, line, texts=(BEE, TRAIN)):
        Readings(self.o).taken(line, [(t, "groq") for t in texts], vec={t: vec(t) for t in texts})
        th.Thoughts(self.o)._put(line, texts[0], "high", [], [], "groq", 2)

    def test_nothing_yet(self):
        self.assertEqual(self.h.tally(now=self.t), {"sentence": {"kept": 0, "not_it": 0, "yours": 0, "open": 0, "nothing": 0},
                                                    "ask": {"answered": 0, "open": 0, "passed": 0}, "mark": {"right": 0, "wrong": 0}})

    def test_sentences_by_their_outcome(self):
        self.born("s0")
        self.go(st(2, "honey from the bee hive in winter", at=400), st(3, "queen of the bee hive", at=500))   # two witnesses: kept
        self.go(st(5, "chess gambit opening", at=5000), st(6, "steam trains of britain", at=10000), st(7, "bread oven steam", at=15000))
        self.born("s5", ("learning kitchen basics", "buying kitchen tools"))
        self.say("s5", "")                                                                                     # the person: not it
        self.born("s6", ("finding out how trains run", "steam trains in winter"))
        self.say("s6", "my own words for it")                                                                  # theirs
        self.born("s7", ("how bread rises", "buying an oven"))                                                 # no witness, a quiet week
        self.o.run("UPDATE thought SET at=? WHERE line='s7'", (self.t - 3 * 86400,))
        got = Helped(self.home).tally(now=self.t)["sentence"]
        self.assertEqual((got["kept"], got["not_it"], got["yours"], got["nothing"]), (1, 1, 1, 1))

    def test_an_open_sentence_of_a_quiet_day_counts_as_nothing(self):
        self.born("s0")
        self.assertEqual(Helped(self.home).tally(now=self.t)["sentence"]["open"], 1)
        self.assertEqual(Helped(self.home).tally(now=self.t + QUIET + 1)["sentence"]["nothing"], 1)

    def test_questions_by_their_outcome(self):
        from dhriti.trail import Trail
        tr = Trail(self.home, now=lambda: self.t)
        tr._run("INSERT INTO ask VALUES ('a', ?, NULL)", (self.t - 86400,))      # asked yesterday, never answered
        tr._run("INSERT INTO ask VALUES ('b', ?, ?)", (self.t - 3 * 86400, self.t - 3 * 86400 + 60))   # answered
        tr._run("INSERT INTO ask VALUES ('c', ?, NULL)", (self.t - 3 * 86400,))  # old and never answered
        self.assertEqual(Helped(self.home).tally(now=self.t)["ask"], {"answered": 1, "open": 1, "passed": 1})

    def test_marks_of_the_testing_stage(self):
        rec = Record(self.home, lambda: self.t)
        a = rec.item("bee hive", "search", "Google search", url="https://www.google.com/search?q=bee+hive")
        b = rec.item("bee honey", "search", "Google search", url="https://www.google.com/search?q=bee+honey")
        rec.say(a, "right")
        rec.say(b, "wrong")
        self.assertEqual(Helped(self.home).tally(now=self.t)["mark"], {"right": 1, "wrong": 1})
        self.assertEqual(Helped(self.home).tally(now=self.t + (DAYS + 1) * 86400)["mark"], {"right": 0, "wrong": 0})   # only the week


if __name__ == "__main__":
    unittest.main()
