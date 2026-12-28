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


class MannerCase(DhritiTestCase):
    """The manners (2026-12-26): one manner for each situation, the familiar tone only where chosen,
    uncertainty said in plain words, and nothing said anywhere until a wording is kept."""

    def setUp(self):
        super().setUp()
        self.b = Butler(self.home)

    def test_every_situation_has_its_manner(self):
        for kind, manner in Butler.MANNERS.items():
            self.assertTrue(self.b.says(kind, {"what": "the interview", "days": 4, "later": 2,
                                               "outstanding": ["sql", "java"]}))   # no crash, any facts

    def test_the_form_of_address_is_never_guessed_in_a_manner(self):
        d = self.b.says("reminder", {"what": "the interview", "day": "2026-12-25", "outstanding": ["sql"]})
        self.assertNotIn("Sir", d[0]["text"])                   # "you" is the start, not "sir"
        self.b.choose("sir")
        d = self.b.says("reminder", {"what": "the interview", "day": "2026-12-25", "outstanding": ["sql"]})
        self.assertIn("sir", d[0]["text"].lower())              # said only once chosen

    def test_the_familiar_tone_comes_only_by_choice(self):
        facts = {"what": "the interview", "later": 3, "outstanding": ["sql"]}
        self.assertIn("firm", self.b.manner_of("postponed"))
        quiet = self.b.says("postponed", facts)
        self.assertIn("later", quiet[0]["text"].lower())
        self.assertNotIn("yet again", " ".join(w["text"] for w in quiet))
        self.b.choose_manner("familiar")
        familiar = self.b.says("postponed", facts)
        self.assertIn("yet again", familiar[0]["text"])         # the cheeky line, only with consent

    def test_a_struck_manner_wording_is_never_said_again(self):
        d = self.b.says("deadline", {"what": "interview", "day": "2026-12-25", "days": 4,
                                     "outstanding": ["sql", "core java"]})
        name = d[0]["name"]
        self.b.verdict(name, keep=False)
        d2 = self.b.says("deadline", {"what": "interview", "day": "2026-12-25", "days": 4,
                                       "outstanding": ["sql", "core java"]})
        self.assertTrue(d2[0]["struck"])

    def test_holding_shows_the_persons_own_words_and_no_lecture(self):
        d = self.b.says("holding", {"promise": "no films until my test on friday", "until": "friday"})
        self.assertIn("no films until my test", d[0]["text"])
        self.assertIn("you tied yourself", d[0]["text"])

    def test_the_carnival_line_names_the_chain_and_keeps_the_day(self):
        d = self.b.says("wander", {"hops": 5})
        self.assertIn("carnival", d[1]["text"])
        self.assertIn("audience", d[0]["text"])

    def test_uncertainty_is_said_in_plain_words(self):
        self.assertIn("thin", self.b.hedge(0.2))
        self.assertIn("chance", self.b.hedge(0.5))
        self.assertIn("fairly sure", self.b.hedge(0.9))
        self.assertIn("enough context", self.b.hedge(None))


class TestButlerSpeech(DhritiTestCase):
    def test_periodic_speech_stays_silent_instead_of_using_a_canned_draft(self):
        from unittest import mock

        butler = Butler(self.home)
        with mock.patch("dhriti.tester.online_ok", return_value=True):
            answer = butler.speak(
                "passive_watching",
                {"minutes": 75},
                env_file="",
                allow_llm=True,
            )
        self.assertIsNone(answer)


if __name__ == "__main__":
    unittest.main()
