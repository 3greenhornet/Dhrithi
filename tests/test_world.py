"""Links that need knowledge of the world, and steps that wait until a later one explains them. A made-up small encyclopedia."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from build_knowledge import make  # noqa: E402

from dhriti import knowledge, observer as ob  # noqa: E402
from dhriti.links import Links  # noqa: E402
from test_observer import T0, st, vec  # noqa: E402

ARTICLES = [("Silver Falcon (movie)", "A spy movie. The spy drives a Morven Coupe through Port Ellis."), ("Morven Coupe", "A fast car made by Morven from 1961."),
            ("Morven", "A maker of cars."), ("Port Ellis", "A town by the sea with an old lighthouse."), ("Café Lindqvist", "A coffee house in Port Ellis.")]
ARTICLES += [(f"Village {n}", f"Village {n} is a small place with a school and a movie house and a car park.") for n in range(6000)]
_dir = None


def setUpModule():
    global _dir, KNOW
    _dir = tempfile.TemporaryDirectory()
    make(ARTICLES, Path(_dir.name) / knowledge.FILE)
    KNOW = knowledge.Knowledge(Path(_dir.name) / knowledge.FILE)


def tearDownModule():
    KNOW.db.close()
    _dir.cleanup()


class TestKnowledge(unittest.TestCase):
    def test_a_name_in_the_article_about_the_other(self):
        w, name, article = KNOW.tie("silver falcon ending explained", "morven coupe top speed")
        self.assertGreaterEqual(w, knowledge.SURE)
        self.assertEqual((name, article), ("morven coupe", "Silver Falcon (movie)"))

    def test_words_that_are_everywhere_join_nothing(self):
        self.assertLess(KNOW.tie("small village school", "movie house car park")[0], knowledge.CUT)
        self.assertEqual(KNOW.tie("", "x")[0], 0)
        self.assertEqual(KNOW.tie('"; DROP', "NEAR( OR *")[0], 0)

    def test_typed_without_accents(self):
        self.assertGreater(KNOW.tie("cafe lindqvist menu", "port ellis lighthouse")[0], knowledge.CUT)

    def test_not_in_the_daily_copy(self):
        from dhriti.daily_copy import SKIP
        self.assertIn(knowledge.FILE, SKIP)         # 160 MB that can be made again, seven times

    def test_no_file_no_knowledge(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(knowledge.load(d))


class TestInTheLinks(unittest.TestCase):
    def walk(self, *ss, know=True):
        k = Links(know=KNOW if know else None)
        return k, [k.read(s) for s in ss]

    def test_a_film_then_the_car_in_it(self):
        ss = {**st(0, "silver falcon ending explained"), "vec": vec("chess")}, {**st(1, "morven coupe top speed", at=1500), "vec": vec("train")}       # no meaning in common
        self.assertEqual(self.walk(*ss, know=False)[1][1]["parent"], "")
        got = self.walk(*ss)[1][1]
        self.assertEqual((got["parent"], got["bridge"], got["sure"], got["words"]), ("s0", "known", "clear", ["morven coupe", "Silver Falcon (movie)"]))
        self.assertEqual(got["move"], "on")             # one thought, not two

    def test_nothing_is_invented_for_something_unrelated(self):
        self.assertEqual(self.walk(st(0, "silver falcon ending explained"), st(1, "sicilian opening gambit", at=1500))[1][1]["parent"], "")

    def test_a_click_and_the_person_stand_above_it(self):
        got = self.walk(st(0, "silver falcon ending explained"), st(1, "sourdough oven"), st(2, "morven coupe top speed", hand=""))[1][2]
        self.assertEqual((got["parent"], got["sure"]), ("", "you"))

    def test_private_and_ordinary_never_meet(self):
        self.assertEqual(self.walk(st(0, "silver falcon ending explained", private=True), st(1, "morven coupe top speed", at=1500))[1][1]["parent"], "")


class TestWaiting(unittest.TestCase):
    """Port Ellis after a film fits nowhere at first (its article was not found, say). What comes next decides."""
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.o = ob.Observer(self.d.name, lambda: T0 + 90000)
        ob._mind.pop(str(self.o.path), None)
        self.m = self.o.mind()

    def go(self, *ss):
        for s in ss:
            self.o._read(self.m, {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})
        return {r["id"]: r for r in self.o.run("SELECT * FROM step")}

    BEES, ODD = st(0, "bee hive in winter"), st(1, "karjakin interview", at=2400)

    def test_a_it_joins_the_line_it_belonged_to(self):
        self.assertEqual(self.go(self.BEES, self.ODD)["s1"]["parent"], "")
        got = self.go(st(2, "karjakin keeps a bee hive in winter", at=2500))
        self.assertEqual((got["s1"]["parent"], got["s1"]["bridge"], got["s1"]["sure"]), ("s0", "later", "maybe"))
        self.assertEqual({r["line"] for r in got.values()}, {"s0"})
        import datetime as dt
        steps = [s for x in self.o.lines(dt.date.fromtimestamp(T0).isoformat()) for s in x["steps"]]
        was = next(s["was"] for s in steps if s["id"] == "s1")
        self.assertEqual(was, [{"from": "", "by": "karjakin keeps a bee hive in winter"}])           # what was thought before is kept

    def test_b_it_starts_a_line_of_its_own(self):
        got = self.go(self.BEES, self.ODD, st(2, "karjakin caruana game", at=2500))
        self.assertEqual((got["s1"]["parent"], got["s2"]["parent"], got["s2"]["line"]), ("", "s1", "s1"))

    def test_c_it_stays_a_detour(self):
        got = self.go(self.BEES, self.ODD, st(2, "honey from the bee hive in winter", at=2500))
        self.assertEqual((got["s1"]["parent"], got["s1"]["line"], got["s2"]["line"]), ("", "s1", "s0"))

    def test_what_the_person_called_new_is_not_moved(self):
        got = self.go(self.BEES, {**self.ODD, "hand": ""}, st(2, "karjakin keeps a bee hive in winter", at=2500))
        self.assertEqual((got["s1"]["parent"], got["s1"]["sure"]), ("", "you"))

    def test_the_same_after_a_restart(self):
        before = self.go(self.BEES, self.ODD, st(2, "karjakin keeps a bee hive in winter", at=2500))
        ob._mind.pop(str(self.o.path))
        self.assertEqual({i: s["line"] for i, s in self.o.mind()["links"].steps.items()}, {i: r["line"] for i, r in before.items()})

    def test_a_correction_keeps_what_was_thought(self):
        self.go(self.BEES, st(1, "honey from the bee hive", at=100))
        self.o.correct("s1", "")
        self.assertEqual([(r["parent"], r["by"]) for r in self.o.run("SELECT * FROM was WHERE step='s1'")], [("s0", "you")])
        self.o.forget(all_=True)
        self.assertEqual(self.o.run("SELECT * FROM was"), [])


if __name__ == "__main__":
    unittest.main()
