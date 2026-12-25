"""Where a piece of work stands (dhriti/stands.py), on invented days. No model: the steps say it themselves."""
import unittest

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import observer as ob
from dhriti.pieces import Pieces
from dhriti.stands import Stands, clean

NO = lambda t: False


class StandCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t, self.n = 1_798_000_000.0, 0
        self.o = ob.Observer(self.home, now=lambda: self.t, client=Model())
        Pieces(self.o)                     # the tables it sorts into, as in the running thing
        self.s = Stands(self.o)

    def step(self, text, kind="search", surface="x.example", parent="", url=""):
        self.t += 60; self.n += 1
        sid = f"s{self.n}"
        self.o._read(self.o.mind(), {"id": sid, "at": self.t, "last": self.t, "private": False, "kind": kind, "surface": surface,
                                     "text": text, "vec": vec(text), "chat": "", "saw": [], "url": url})
        if parent:
            self.o.run("UPDATE step SET parent=?, sure='fact', move='on', bridge='found' WHERE id=?", (parent, sid))
        return sid

    def piece(self, name, steps):
        """steps: [(sid, parent), ...] — one piece, made by hand."""
        pid = "p" + steps[0][0]
        self.o.run("INSERT OR IGNORE INTO piece VALUES (?,?,?,?,?, 'you')", (pid, name, "", 0, self.t))
        for sid, _ in steps:
            self.o.run("INSERT OR REPLACE INTO placed VALUES (?,?,?,?, 'you')", (sid, pid, "", self.t))
        return pid

    def all(self, *steps):
        return self.piece("Keeping bees", [(s, "") for s in steps])


class TestWhatTheStepsSay(StandCase):
    def test_a_few_steps_are_reading_and_one_is_an_idea(self):
        a = self.step("how do bee hives survive winter")
        b = self.step("insulation for hives", kind="page")
        pid = self.all(a, b)
        got = self.s.of()[pid]
        self.assertEqual((got["state"], got["by"]), ("reading", "dhriti"))
        self.assertEqual(got["first"]["step"], a)

    def test_comparing_and_deciding_show_in_the_words(self):
        a = self.step("which hive is better top bar vs langstroth")
        b = self.step("langstroth hive vs top bar hive")
        c = self.step("ordered the langstroth hive with 10 frames")
        pid = self.all(a, b, c)
        got = self.s.of()[pid]
        self.assertEqual(got["state"], "decided")
        self.assertEqual([e["state"] for e in got["story"]], ["idea", "comparing", "comparing", "decided"])
        self.assertEqual(got["step"], c)

    def test_an_editor_site_says_being_made_and_a_practice_site_tried(self):
        a = self.step("ordered the langstroth hive")
        b = self.step("Langstroth plan", kind="page", surface="docs.google.com")
        c = self.step("Frame assembly", kind="page", surface="leetcode.com")
        pid = self.all(a, b, c)
        got = self.s.of()[pid]
        self.assertEqual(got["state"], "tried")
        self.assertEqual([e["state"] for e in got["out"]], ["being_made", "tried"])

    def test_telling_an_ai_to_make_it_counts_as_making(self):
        a = self.step("please write a program that logs hive temperatures", kind="ask")
        pid = self.all(a)
        self.assertEqual(self.s.of()[pid]["state"], "being_made")

    def test_reading_a_page_in_passing_does_not_change_the_stand(self):
        a = self.step("ordered the langstroth hive")
        b = self.step("Winter care", kind="page")
        pid = self.all(a, b)
        self.assertEqual(self.s.of()[pid]["state"], "decided")

    def test_what_fed_it_and_where_it_came_out(self):
        outside = self.step("gift for my mother")
        a = self.step("how much is a bee hive", parent=outside)
        b = self.step("Hive plan", kind="page", surface="docs.google.com")
        pid = self.all(a, b)
        got = self.s.of()[pid]
        self.assertEqual([f["step"] for f in got["fed"]], [outside])
        self.assertEqual(len(got["out"]), 1)


class TestCircles(StandCase):
    def test_the_same_question_again_in_the_same_words(self):
        a = self.step("how much is a bee hive")
        b = self.step("How much is a bee hive?")
        self.all(a, b)
        self.assertEqual(self.s.of()["p" + a]["circles"]["again"], 1)

    def test_a_question_in_other_words_is_not_the_same(self):
        a = self.step("how much is a bee hive")
        b = self.step("price of hive frames")
        self.all(a, b)
        self.assertEqual(self.s.of()["p" + a]["circles"]["again"], 0)

    def test_comparing_after_deciding_and_lessons_without_trying(self):
        a = self.step("which hive is better top bar or langstroth")
        b = self.step("ordered the langstroth hive")
        c = self.step("langstroth vs flow hive", )
        d = self.step("Hive tour", kind="video")
        e = self.step("More hive details", kind="page")
        pid = self.all(a, b, c, d, e)
        got = self.s.of()[pid]
        self.assertEqual((got["state"], got["circles"]["after_deciding"]), ("comparing", 1))
        self.assertEqual(got["circles"]["lessons_without_trying"], 2)

    def test_trying_after_deciding_releases_the_lessons(self):
        a = self.step("ordered the langstroth hive")
        b = self.step("Hive tour", kind="video")
        c = self.step("Frame assembly", kind="page", surface="hackerrank.com")
        pid = self.all(a, b, c)
        self.assertEqual(self.s.of()[pid]["circles"]["lessons_without_trying"], 0)


class TestQuietAndThePersonsWord(StandCase):
    def test_no_step_for_three_weeks_says_quiet(self):
        a = self.step("how do bee hives survive winter")
        pid = self.all(a)
        self.assertFalse(self.s.of()[pid]["quiet"])
        self.t += 22 * 86400
        self.assertTrue(self.s.of()[pid]["quiet"])

    def test_the_persons_word_stands_above_and_can_be_taken_back(self):
        a = self.step("how do bee hives survive winter")
        pid = self.all(a)
        self.assertEqual(self.s.set(pid, "done"), "")
        self.assertEqual((self.s.of()[pid]["state"], self.s.of()[pid]["by"]), ("done", "you"))
        self.assertEqual(self.s.set(pid, ""), "done")
        self.assertEqual(self.s.of()[pid]["by"], "dhriti")
        with self.assertRaises(ValueError):
            self.s.set(pid, "finished")
        self.o.run("DELETE FROM piece WHERE id=?", (pid,))
        clean(self.o)
        with self.assertRaises(ValueError):
            self.s.set(pid, "left")


class TestWithRealPieces(StandCase):
    def test_it_reads_what_pieces_sorted(self):
        a = self.step("bee hive in winter")
        self.t += 700
        got = {"pieces": [{"id": "N1", "name": "Keeping bees", "what": ""}], "items": [{"n": 1, "piece": "N1", "label": "hive"}]}
        self.assertEqual(Pieces(self.o).ask(lambda p: got, NO), 1)
        pid = "p" + a
        got = self.s.of()[pid]
        self.assertEqual(got["state"], "idea")
        self.assertEqual(got["story"][0]["text"], "bee hive in winter")


if __name__ == "__main__":
    unittest.main()
