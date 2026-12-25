"""What belongs together (dhriti/pieces.py), on invented days. No model: its answers are written here."""
import unittest

from test_observer import Model, vec
from test_plumbing import DhritiTestCase

from dhriti import observer as ob
from dhriti.pieces import Pieces

NO = lambda t: False


class PieceCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.t = 1_798_000_000.0
        self.o = ob.Observer(self.home, now=lambda: self.t, client=Model())
        self.p, self.n, self.asked = Pieces(self.o), 0, []

    def step(self, text, kind="search", chat="", parent="", private=False, url="", sure=""):
        self.t += 60; self.n += 1
        sid = f"s{self.n}"
        self.o._read(self.o.mind(), {"id": sid, "at": self.t, "last": self.t, "private": private, "kind": kind, "surface": "x.example", "text": text, "vec": vec(text), "chat": chat, "saw": [], "url": url})
        if parent:
            self.o.run("UPDATE step SET parent=?, sure=?, move='on', bridge='found' WHERE id=?", (parent, sure or "fact", sid))
        return sid

    def model(self, *answers):
        left = list(answers)
        def go(p):
            self.asked.append(p)
            return left.pop(0)
        return go

    def at(self):
        return {r["step"]: r["piece"] for r in self.o.run("SELECT * FROM placed")}

    def bees(self):
        a, b, c = self.step("bee hive in winter"), self.step("price of a honey jar"), self.step("sicilian opening gambit")
        self.t += 700
        got = {"pieces": [{"id": "N1", "name": "Keeping bees", "what": "Getting a hive through winter"}], "items": [{"n": 1, "piece": "N1", "label": "hive in winter"}, {"n": 2, "piece": "N1", "label": "honey price"}, {"n": 3, "piece": "loose", "label": "opening"}]}
        self.assertEqual(self.p.ask(self.model(got), NO), 3)
        return a, b, c


class TestSorting(PieceCase):
    def test_one_request_sorts_and_nothing_is_sent_twice(self):
        a, b, c = self.bees()
        self.assertEqual(self.at(), {a: "p" + a, b: "p" + a, c: ""})
        self.t += 3600
        self.assertEqual(self.p.ask(self.model(), NO), 0)            # nothing new: not asked
        d = self.step("second hive for spring")
        self.t += 700
        self.p.ask(self.model({"pieces": [{"id": "P1", "what": "Winter is planned, a second hive next"}], "items": [{"n": 1, "piece": "P1", "label": "second hive"}]}), NO)
        self.assertEqual(self.at()[d], "p" + a)
        self.assertNotIn("honey jar", self.asked[-1])                   # the old ones are one line about their piece
        self.assertIn("P1: Keeping bees", self.asked[-1])
        self.assertEqual(self.p.all()[0]["what"], "Winter is planned, a second hive next")

    def test_few_new_ones_wait_until_it_is_quiet(self):
        self.step("bee hive in winter")
        self.assertEqual((self.p.ask(self.model(), NO), self.asked), (0, []))

    def test_pages_are_never_sent_and_follow_what_opened_them(self):
        a = self.step("bee hive in winter")
        page = self.step("Secret page title", kind="page", parent=a, url="https://x.example/1")
        self.t += 700
        self.p.follow()
        self.assertEqual(self.at(), {})                                 # it waits for the search it came from
        self.p.ask(self.model({"pieces": [{"id": "N1", "name": "Keeping bees", "what": ""}], "items": [{"n": 1, "piece": "N1", "label": "hive"}]}), NO)
        self.p.follow()
        self.assertEqual(self.at()[page], "p" + a)
        self.assertNotIn("Secret", "".join(self.asked))

    def test_private_and_listed_words_stay_here(self):
        x, y = self.step("quibblewort jar"), self.step("bee hive in winter", private=True)
        self.step("train to the coast")
        self.t += 700
        self.p.ask(self.model({"pieces": [], "items": [{"n": 1, "piece": "loose", "label": "train"}]}), lambda t: "quibblewort" in t)
        self.assertNotIn("quibblewort", self.asked[0]); self.assertNotIn("hive", self.asked[0])
        self.assertEqual(self.at()[x], "")
        self.assertNotIn(y, self.at())
        self.p.follow(True, alone=True)
        self.assertEqual([p["id"] for p in self.p.all(True)], ["p" + y])
        self.assertNotIn("p" + y, [p["id"] for p in self.p.all()])

    def test_nonsense_is_not_taken(self):
        a, b = self.step("bee hive in winter"), self.step("honey price")
        self.t += 700
        self.p.ask(self.model({"pieces": "none", "items": [{"n": 1, "piece": "P9"}, {"n": True, "piece": "loose"}, {"n": 7, "piece": "loose"}, "x", {"n": 2, "piece": "loose", "label": 5}]}), NO)
        self.assertEqual(self.at(), {b: ""})
        self.assertEqual([s["id"] for s in self.p.waiting()], [a])


class TestTheWord(PieceCase):
    def test_a_move_a_name_and_a_join_stay_and_can_be_taken_back(self):
        a, b, c = self.bees()
        was = self.p.move(c, "", "Chess on Sunday")
        self.assertEqual(was, "")
        chess = self.at()[c]
        self.p._put(c, "p" + a, "groq")
        self.assertEqual(self.at()[c], chess)
        self.assertEqual(self.p.call("p" + a, "My bees"), "Keeping bees")
        got = self.p.join(chess, "p" + a)
        self.assertEqual((got, set(self.at().values())), ([c], {"p" + a}))
        self.p.back(chess, got)
        self.assertEqual(self.at()[c], chess)
        with self.assertRaises(ValueError):
            self.p.move(c, "nowhere")

    def test_what_was_moved_is_shown_as_an_example(self):
        a, _, c = self.bees()
        self.p.move(c, "p" + a)
        self.step("train to the coast"); self.t += 700
        self.p.ask(self.model({"items": []}), NO)
        self.assertIn('"sicilian opening gambit" -> Keeping bees', self.asked[-1])

    def test_a_day_is_shown_with_short_names(self):
        a, b, c = self.bees()
        long = self.step("COMPLETE bee course in one shot | everything a keeper needs to know | 2026 edition with notes", kind="video")
        d = self.p.day([s for x in self.o.lines(ob._dt.date.fromtimestamp(self.t).isoformat()) for s in x["steps"]])
        self.assertEqual([(p["name"], p["steps"]) for p in d["pieces"]], [("Keeping bees", [a, b])])
        self.assertEqual((d["loose"], d["waiting"]), ([c], 1))
        self.assertLessEqual(len(d["label"][long]), 32)

    def test_forgetting_takes_the_names_along(self):
        self.bees()
        self.o.forget(all_=True)
        self.assertEqual((self.o.run("SELECT * FROM piece"), self.at()), ([], {}))


if __name__ == "__main__":
    unittest.main()
