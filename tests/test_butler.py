"""The butler's draft (dhriti/butler.py). No model, no request: it only words what the days already said."""
import unittest

from test_plumbing import DhritiTestCase

from dhriti.butler import Butler


class ButlerCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.b = Butler(self.home)

    def note(self):
        return {"grew": [{"name": "Winter bees", "hours": 2.5, "new": 6}], "came_back": [{"name": "Chess openings", "gap": 4}],
                "put_off": [{"name": "Leaking tap", "quiet": 9}], "sure": 0.62, "sure_of": 4}

    def test_it_knows_the_situation_and_words_it_in_three_ways(self):
        d = self.b.drafts(self.note())
        self.assertEqual(len(d["wordings"]), 3)
        self.assertIn("Winter bees", d["wordings"][0]["text"])
        self.assertIn("Leaking tap", d["wordings"][1]["text"])
        self.assertEqual(d["form"], "you")                      # never guessed, this is only the start

    def test_nothing_to_say_is_said_as_that(self):
        d = self.b.drafts({"grew": [], "came_back": [], "put_off": [], "sure": None, "sure_of": 0})
        self.assertIn("nothing yet", d["wordings"][0]["text"])
        self.assertIn("not sure enough", d["wordings"][0]["text"])

    def test_a_struck_wording_is_never_kept_and_never_said(self):
        self.assertTrue(self.b.verdict(0, keep=False))
        d = self.b.drafts(self.note())
        self.assertTrue(d["wordings"][0]["struck"])
        self.b.verdict(0, keep=True)                            # keeping takes a strike back
        self.assertFalse(self.b.drafts(self.note())["wordings"][0]["struck"])

    def test_the_form_of_address_is_the_persons_own(self):
        was = self.b.choose("sir")
        self.assertEqual((was, self.b.form_of()), ("you", "sir"))
        self.b.choose("the name they gave", own="Captain")
        self.assertEqual(self.b.form_of(), "Captain")
        self.b.choose("nonsense")                              # an unknown form falls back, never guessed loudly
        self.assertEqual(self.b.form_of(), "you")


if __name__ == "__main__":
    unittest.main()
