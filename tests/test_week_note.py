"""The notebook for the week (dhriti/week_note.py), on invented days. No model: readings are written here by hand."""
import unittest

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import observer as ob
from dhriti.pieces import Pieces
from dhriti.readings import Readings
from dhriti.stands import Stands
from dhriti.week_note import WeekNote


class NoteCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t, self.n = 1_798_000_000.0, 0
        self.o = ob.Observer(self.home, now=lambda: self.t, client=Model())
        Pieces(self.o)
        Stands(self.o)

    def step(self, text, mins=30):
        self.t += 60; self.n += 1
        sid = f"s{self.n}"
        at = self.t
        self.o._read(self.o.mind(), {"id": sid, "at": at, "last": at + mins * 60, "private": False, "kind": "search", "surface": "x.example",
                                     "text": text, "vec": vec(text), "chat": "", "saw": [], "url": ""})
        return sid

    def piece(self, name, steps, line=None):
        pid = "p" + steps[0]
        self.o.run("INSERT OR IGNORE INTO piece VALUES (?,?,?,?,?, 'you')", (pid, name, "", 0, self.t))
        for sid in steps:
            self.o.run("INSERT OR REPLACE INTO placed VALUES (?,?,?,?, 'you')", (sid, pid, "", self.t))
            if line:
                self.o.run("UPDATE step SET line=? WHERE id=?", (line, sid))
        return pid

    def test_what_grew_and_how_sure(self):
        a, b = self.step("bee hive winter insulation"), self.step("bee hive humidity")
        self.piece("Winter bees", [a, b], line="L1")
        Readings(self.o).taken("L1", [("Reading about bees", "groq")])
        got = WeekNote(self.o).of()
        self.assertEqual(len(got["grew"]), 1)
        self.assertEqual(got["grew"][0]["name"], "Winter bees")
        self.assertEqual(got["grew"][0]["stand"], "reading")
        self.assertEqual(got["sure"], 0.0)                     # a newborn reading has no witness yet

    def test_coming_back_after_quiet_days(self):
        a = self.step("bee hive winter insulation")
        pid = self.piece("Winter bees", [a])
        self.t += 5 * 86400
        b = self.step("bee hive winter again")
        self.o.run("INSERT OR REPLACE INTO placed VALUES (?,?,?,?, 'you')", (b, pid, "", self.t))
        got = WeekNote(self.o).of()
        self.assertEqual([e["name"] for e in got["came_back"]], ["Winter bees"])
        self.assertEqual(got["came_back"][0]["gap"], 5)
        self.assertEqual(len(got["grew"]), 1)

    def test_quiet_while_half_done_is_said_and_done_is_not(self):
        a = self.step("ordered the langstroth hive")
        pid = self.piece("Hives", [a])
        self.t += 10 * 86400
        got = WeekNote(self.o).of()
        self.assertEqual([e["name"] for e in got["put_off"]], ["Hives"])
        self.o.run("INSERT OR REPLACE INTO stand VALUES (?, 'done', 'you', ?)", (pid, self.t))
        self.assertEqual(WeekNote(self.o).of()["put_off"], [])

    def test_a_born_piece_is_not_put_off(self):
        self.step("bee hive winter insulation")
        self.assertEqual(WeekNote(self.o).of()["put_off"], [])


if __name__ == "__main__":
    unittest.main()
