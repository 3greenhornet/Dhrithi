"""The five questions before any word is said (dhriti/values.py): relevance, urgency, continuity,
consequence, availability — and which of the butler's six answers a thing earns. Silence first."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase

from dhriti.values import weigh, situation_of, today_proposal


class WeighCase(DhritiTestCase):
    def w(self, event, context):
        return weigh(event, context)

    def test_free_time_stays_free(self):
        v = self.w({"relevance": 0.2, "continuity": 0.1}, {"rest": True, "what": "a video about bridges"})
        self.assertEqual(v["what"], "let")
        self.assertIn("free time stays free", v["why"])

    def test_what_the_person_tied_is_held_explaining_itself(self):
        v = self.w({"promised_site": True, "promise": "no films until my test on friday"},
                   {"what": "netflix", "rest": True})
        self.assertEqual(v["what"], "protect")
        self.assertEqual(v["manner"], "decisive and explanatory")
        self.assertIn("you tied this yourself", v["why"])

    def test_a_near_day_warns_against_the_unrelated(self):
        v = self.w({"relevance": 0.2, "continuity": 0.1}, {"urgency": 0.9, "what": "cricket highlights"})
        self.assertEqual(v["what"], "warn")
        self.assertEqual(v["manner"], "serious and attentive")

    def test_what_serves_today_needs_no_word(self):
        v = self.w({"relevance": 0.8}, {"what": "sql joins practice"})
        self.assertEqual(v["what"], "let")

    def test_a_grown_wandering_chain_gets_the_carnival_line(self):
        v = self.w({"relevance": 0.2, "continuity": 0.1, "hops": 5}, {"what": "one more video"})
        self.assertEqual(v["what"], "park")
        self.assertEqual(v["manner"], "the carnival")
        self.assertIn("carnival", v["why"])
        v4 = self.w({"relevance": 0.2, "continuity": 0.1, "hops": 4}, {"what": "one more"})
        self.assertEqual(v4["what"], "park")                     # the stop begins at four
        v3 = self.w({"relevance": 0.2, "continuity": 0.1, "hops": 3}, {"what": "one more"})
        self.assertNotEqual(v3["what"], "park")                   # three is not a carnival yet

    def test_an_old_matter_returning_is_offered_back_not_forced(self):
        v = self.w({"relevance": 0.5, "continuity": 0.1, "unfinished": True}, {"what": "the tap project"})
        self.assertEqual(v["what"], "return")
        self.assertEqual(v["manner"], "consultative")

    def test_low_urgency_unrelated_page_stays_silent(self):
        v = self.w({"relevance": 0.1, "continuity": 0.0, "unfinished": False},
                   {"what": "the movie whose trailer passed by", "urgency": 0.1})
        self.assertEqual(v["what"], "let")
        self.assertIn("not every step", v["why"])

    def test_moderate_urgency_related_enough_can_be_parked(self):
        v = self.w({"relevance": 0.3, "continuity": 0.0, "unfinished": False},
                   {"what": "an article related to the interview", "urgency": 0.45})
        self.assertEqual(v["what"], "park")
        self.assertIn("written down", v["why"])

    def test_may_speak_honors_nudge_cooldown(self):
        import time as _time
        from dhriti.values import may_speak
        from dhriti.nudge import Nudges
        now = _time.time()
        n = Nudges(self.home, now=lambda: now)
        n.say({"kind": "stretch", "secs": 3600})
        v = may_speak(self.home, {"relevance": 0.2, "continuity": 0.1}, {"urgency": 0.9, "what": "cricket"}, now=now + 60)
        self.assertEqual(v["what"], "let")
        self.assertEqual(v["suppressed"], "warn")
        # promises always pass cooldown
        vp = may_speak(self.home, {"promised_site": True}, {"what": "netflix"}, now=now + 60)
        self.assertEqual(vp["what"], "protect")

    def test_the_unclear_is_asked_once(self):
        v = self.w({"relevance": 0.45, "continuity": 0.2}, {"what": "something half-related"})
        self.assertEqual(v["what"], "question")
        self.assertEqual(v["manner"], "consultative")

    def test_nothing_standing_out_is_silence(self):
        v = self.w({"relevance": 0.1, "continuity": 0.05}, {"what": "an idle page"})
        self.assertEqual(v["what"], "let")
        self.assertIn("not every step", v["why"])

    def test_the_five_answers_come_back_with_every_verdict(self):
        v = self.w({"relevance": 0.5, "continuity": 0.3, "unfinished": True},
                   {"urgency": 0.2, "thread_minutes": 25, "what": "x"})
        for k in ("relevance", "urgency", "continuity", "consequence", "availability", "what", "why", "manner"):
            self.assertIn(k, v)
        self.assertGreaterEqual(v["consequence"], 0.5)            # a grown unfinished thread costs


class SituationCase(DhritiTestCase):
    """A commitment notice becomes the situation the butler words — counting, not feeling."""
    def notice(self, level, later=0):
        return {"title": "the technical interview", "day": "2026-12-25", "days": 4, "level": level,
                "outstanding": ["sql", "core java"], "high": ["sql"], "later": later}

    def test_a_critical_day_is_worded_seriously(self):
        s = situation_of(self.notice("critical"))
        self.assertEqual(s["kind"], "deadline")

    def test_two_laters_on_a_serious_day_firm_up(self):
        self.assertEqual(situation_of(self.notice("serious", later=2))["kind"], "postponed")
        self.assertEqual(situation_of(self.notice("serious", later=0))["kind"], "deadline")

    def test_three_laters_alone_firm_up(self):
        self.assertEqual(situation_of(self.notice("attentive", later=3))["kind"], "postponed")
        self.assertEqual(situation_of(self.notice("attentive", later=1))["kind"], "reminder")

    def test_two_picks_become_a_consultative_question(self):
        s = today_proposal({"commitment": "the interview", "pick": ["core java", "sql"], "kept_for_tomorrow": []}, [])
        self.assertEqual(s["kind"], "unclear")
        self.assertEqual((s["facts"]["a"], s["facts"]["b"]), ("core java", "sql"))


if __name__ == "__main__":
    unittest.main()
