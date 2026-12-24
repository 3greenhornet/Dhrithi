"""A disguise is a listed word with something put in; a score, a version number or an abbreviation is not (2026-12-24)."""
import unittest

from dhriti.intent import disguised_hit, spelling_guess
from dhriti.word_rules import in_text

WORDS = ["yak", "newt", "lemur", "zebrafish", "red panda"]


def hit(t):
    return in_text(t, WORDS) or bool(disguised_hit(t, WORDS) and not spelling_guess(t, WORDS))


class TestInnocent(unittest.TestCase):
    def test_numbers_and_abbreviations_pass(self):
        plain = [f"python {a}.{b}" for a in range(10) for b in range(15)] + [f"{a}-{b} score" for a in range(10) for b in range(10)]
        plain += ["d-day landings", "u.s.a visa", "x-ray cost", "do-it list", "d.o.b meaning", "r.o.a formula", "c.a. course", "b.a. degree", "10.5 cm", "x_y", "3*4", "y.a. novels", "a.k.a", "wi-fi slow", "n.e.w.s"]
        self.assertEqual([q for q in plain if hit(q)], [])

    def test_disguises_are_still_caught(self):
        for q in ("y*k", "y.a.k", "y-a-k", "n*wt pics", "n.e.w.t", "newt!", "n e w t", "le*ur", "zebra*ish", "z.e.b.r.a.f.i.s.h", "zebra-fish", "zebr@fish", "zebr4fish", "ze**rafish", "red pandas"):
            self.assertTrue(hit(q), q)


if __name__ == "__main__":
    unittest.main()
