"""It compares (dhriti/compares.py), on invented days. No model: meaning is made by hand, the words of answers are written here."""
import unittest

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import observer as ob
from dhriti.compares import Before, against
from dhriti.pieces import Pieces
from dhriti.stands import Stands


class BeforeCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t, self.n = 1_798_000_000.0, 0
        self.o = ob.Observer(self.home, now=lambda: self.t, client=Model())
        Pieces(self.o)
        self.s, self.b = Stands(self.o), Before(self.o)

    def step(self, text, kind="search", private=False):
        self.t += 60; self.n += 1
        sid = f"s{self.n}"
        self.o._read(self.o.mind(), {"id": sid, "at": self.t, "last": self.t, "private": private, "kind": kind, "surface": "x.example",
                                     "text": text, "vec": vec(text), "chat": "", "saw": [], "url": ""})
        return sid

    def piece(self, name, steps, private=False):
        pid = "p" + steps[0]
        self.o.run("INSERT OR IGNORE INTO piece VALUES (?,?,?,?,?, 'you')", (pid, name, "", int(private), self.t))
        for sid in steps:
            self.o.run("INSERT OR REPLACE INTO placed VALUES (?,?,?,?, 'you')", (sid, pid, "", self.t))
        return pid

    def test_what_was_decided_before_is_said_when_it_starts_again(self):
        old = self.piece("Keeping bees", [self.step("which hive is better top bar vs langstroth"), self.step("ordered the langstroth hive")])
        self.t += 2 * 86400
        new = self.piece("Winter bees", [self.step("how do bee hive bees survive winter")])
        got = self.b.of()
        self.assertEqual([e["piece"] for e in got[new]], [old])
        self.assertEqual(got[new][0]["state"], "decided")
        self.assertIn("langstroth", got[new][0]["decided"])

    def test_another_subject_is_not_said_to_be_started_before(self):
        self.piece("Keeping bees", [self.step("bee hive winter care honey")])
        self.t += 2 * 86400
        other = self.piece("Trains", [self.step("steam locomotive boiler pressure")])
        self.assertNotIn(other, self.b.of())
        self.assertEqual(self.b.of().get(other, []), [])

    def test_the_same_name_says_it_even_when_the_words_differ(self):
        self.piece("Keeping bees", [self.step("hive inspection schedule")])
        self.t += 2 * 86400
        new = self.piece("Keeping bees", [self.step("honey harvest timing methods")])
        self.assertIn(new, self.b.of())

    def test_yesterday_is_the_same_piece_not_before(self):
        self.piece("Keeping bees", [self.step("bee hive winter")])
        self.t += 3600
        self.assertEqual(self.b.of(), {})

    def test_private_stays_apart(self):
        self.piece("Keeping bees", [self.step("bee hive winter")])
        self.t += 2 * 86400
        new = self.piece("Winter bees", [self.step("bee hive winter again", private=True)], private=True)
        self.assertNotIn(new, self.b.of(True))            # the public one is not there in private
        old = self.piece("Private bees", [self.step("hive winter private bees", private=True)], private=True)
        self.t += 2 * 86400
        new2 = self.piece("Private winter", [self.step("winter hive bees private", private=True)], private=True)
        self.assertIn(new2, self.b.of(True))
        self.assertNotIn(new2, self.b.of(False))


class AgainstCase(unittest.TestCase):
    def test_merely_agreeing_without_showing(self):
        v = against("Is a top bar hive better for beginners?", "Great question! You're absolutely right, it really depends on what you want.")
        self.assertEqual((v["agrees"], v["shown"], v["said"]), (True, False, "agrees more than it answers"))

    def test_shown_and_answered(self):
        v = against("How do I insulate a top bar hive?", "1. Wrap the hive in polystyrene\n2. Reduce the entrance to 8 cm\nThat keeps it above 5 degrees.")
        self.assertEqual((v["agrees"], v["shown"], v["answered"]), (False, True, True))
        self.assertEqual(v["said"], "seems to have answered it, and shows it")

    def test_only_claimed(self):
        v = against("How do I insulate a top bar hive?", "It is well known that insulation matters a great deal for these hives, and most keepers agree.")
        self.assertEqual((v["shown"], v["said"]), (False, "only claimed, nothing shown"))

    def test_agreeing_and_showing(self):
        v = against("Is 8 cm enough?", "You're right! Here are the numbers: `hive.set_width(8)` gives 8 cm exactly.")
        self.assertEqual(v["said"], "agrees, and shows it")

    def test_empty_answer_says_nothing(self):
        self.assertEqual(against("anything", ""), {})

    def test_short_technical_terms_count_as_answered(self):
        v = against("How does sql work?", "1. An sql table stores rows.\n2. Use `SELECT` to query.")
        self.assertTrue(v["answered"])

    def test_semantic_similarity_catches_synonym_answers(self):
        v = against("How do I speed up a query?", "1. Add an index on the foreign key column.", vec_sim=0.72)
        self.assertTrue(v["answered"])


if __name__ == "__main__":
    unittest.main()
