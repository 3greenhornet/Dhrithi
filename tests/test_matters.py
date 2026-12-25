"""What the person says matters against what the days contain (dhriti/matters.py), on invented weeks. No model: vectors by hand."""
import unittest

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import observer as ob
from dhriti.focus import FocusStore
from dhriti.matters import Matters
from dhriti.pieces import Pieces
from dhriti.stands import Stands


class MattersCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t, self.n = 1_798_000_000.0, 0
        self.o = ob.Observer(self.home, now=lambda: self.t, client=Model())
        Pieces(self.o)
        Stands(self.o)
        self.f = FocusStore(self.home)

    def step(self, text, mins=30, private=False):
        self.t += 60; self.n += 1
        sid = f"s{self.n}"
        at = self.t
        self.o._read(self.o.mind(), {"id": sid, "at": at, "last": at + mins * 60, "private": private, "kind": "search", "surface": "x.example",
                                     "text": text, "vec": vec(text), "chat": "", "saw": [], "url": ""})
        return sid

    def piece(self, name, steps, private=False):
        pid = "p" + steps[0]
        self.o.run("INSERT OR IGNORE INTO piece VALUES (?,?,?,?,?, 'you')", (pid, name, "", int(private), self.t))
        for sid in steps:
            self.o.run("INSERT OR REPLACE INTO placed VALUES (?,?,?,?, 'you')", (sid, pid, "", self.t))
        return pid

    def test_a_goal_is_told_its_pieces_hours_and_stand(self):
        self.f.add_goal("Keep the bees through winter")
        a = self.step("bee hive winter insulation", mins=40)
        self.piece("Winter bees", [a])
        got = Matters(self.home, Model(), now=lambda: self.t).of()
        self.assertEqual(len(got["goals"]), 1)
        g = got["goals"][0]
        self.assertEqual(g["near"][0]["name"], "Winter bees")
        self.assertEqual(g["hours"], 0.5)                     # forty minutes, half an hour counted
        self.assertEqual(g["near"][0]["stand"], "idea")

    def test_a_goal_with_nothing_near_it_says_so(self):
        self.f.add_goal("Learn to sail")
        self.step("bee hive winter insulation")
        got = Matters(self.home, Model(), now=lambda: self.t).of()
        self.assertEqual(got["goals"][0]["near"], [])
        self.assertEqual(got["goals"][0]["hours"], 0)

    def test_the_hours_are_counted_by_week(self):
        self.f.add_goal("Keep the bees through winter")
        a = self.step("bee hive winter insulation", mins=30)
        self.piece("Winter bees", [a])
        self.t += 8 * 86400
        b = self.step("bee hive winter again", mins=30)
        self.piece("Winter bees 2", [b])
        got = Matters(self.home, Model(), now=lambda: self.t).of()
        weeks = got["weeks"]
        self.assertEqual(len(weeks), 4)
        self.assertEqual(got["goals"][0]["hours"], 1.0)
        self.assertTrue(any(p["name"] == "Winter bees" and sum(p["weeks"].values()) == 0.5 for p in got["goals"][0]["near"]))

    def test_no_goals_nothing_is_said(self):
        self.step("bee hive winter insulation")
        self.assertEqual(Matters(self.home, Model(), now=lambda: self.t).of()["goals"], [])


if __name__ == "__main__":
    unittest.main()
