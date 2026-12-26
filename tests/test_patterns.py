"""The pattern notebook (dhriti/patterns.py): observation, interpretation and authority kept apart;
new behaviour on its own page; the detective's common thread; the leaving-soon-after-it-began
sequence counted, never explained."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase

from dhriti.patterns import Patterns


class PatternCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.p = Patterns(self.home, now=lambda: "2026-12-21")


class NoteBookCase(PatternCase):
    def test_the_first_sighting_opens_its_own_page(self):
        out = self.p.see("topic", "searched sql joins again", "search", words=["sql", "joins"])
        self.assertEqual(out["times"], 1)
        self.assertTrue(out["may_be_chance"])                    # the law: one time is no pattern

    def test_the_same_kind_and_words_join_one_page(self):
        self.p.see("topic", "sql joins", "search", words=["sql", "joins"])
        out = self.p.see("topic", "more joins practice", "chat", words=["sql", "joins"])
        self.assertEqual(out["times"], 2)
        self.assertEqual(len(self.p.page()), 1)
        self.assertEqual(out["evidence"][-1]["where"], "chat")

    def test_new_behaviour_gets_its_own_page_never_forced_into_an_old_one(self):
        self.p.see("topic", "sql joins", "search", words=["sql", "joins"])
        out = self.p.see("topic", "van gogh's night paintings", "youtube", words=["paintings", "van gogh"])
        self.assertEqual(out["id"] != self.p.page()[0]["id"] or len(self.p.page()) == 2, True)
        self.assertEqual(len(self.p.page()), 2)

    def test_a_reading_is_a_maybe_and_can_be_struck(self):
        out = self.p.see("unfinished", "the tap project again, nothing done", "day record", words=["tap"])
        r = self.p.read(out["id"], "returns to the tap project without finishing it")
        self.assertIn("tap", r["reading"])
        self.assertTrue(r["may_be_chance"])
        s = self.p.strike(out["id"])
        self.assertEqual(s["state"], "struck")
        self.assertEqual(self.p.page(), [])                     # never said again, observations kept on disk

    def test_the_page_shows_provenance_on_demand(self):
        for n in range(3):
            self.p.see("topic", f"chess openings, day {n}", "search", day=f"2026-12-1{n}", words=["chess"])
        page = self.p.page()[0]
        self.assertEqual(len(page["evidence"]), 3)
        self.assertFalse(page["may_be_chance"])                 # three times: the chance line is gone


class AuthorityCase(PatternCase):
    def test_nothing_repeats_itself_into_permission(self):
        out = self.p.see("conflict", "a quiet hour, then youtube", "day record", words=["youtube"])
        a = self.p.authority_for(out["id"], [])
        self.assertFalse(a["may_do"])
        self.assertIn("nothing was granted", a["said_as"])

    def test_only_the_persons_own_grant_binds(self):
        out = self.p.see("conflict", "a quiet hour, then youtube", "day record", words=["youtube"])
        a = self.p.authority_for(out["id"], [{"text": "no youtube in the evenings", "kind": "promise"}])
        self.assertTrue(a["may_do"])
        self.assertEqual(a["under"], "no youtube in the evenings")
        self.assertIn("you tied this yourself", a["said_as"])


class DetectiveCase(PatternCase):
    def test_what_do_these_have_in_common(self):
        obs = [{"words": ["sql", "joins", "practice"]}, {"words": ["joins", "sql", "interview"]},
               {"words": ["sql", "queries", "joins"]}]
        c = self.p.common(obs)
        self.assertEqual(sorted(c["shared"]), ["joins", "sql"])
        self.assertEqual(c["reading"], "returns to sql, joins")
        self.assertFalse(c["may_be_chance"])

    def test_too_few_times_stay_a_maybe(self):
        c = self.p.common([{"words": ["sql"]}, {"words": ["sql"]}])
        self.assertTrue(c["may_be_chance"])
        self.assertNotIn("returns", c["reading"])

    def test_nothing_shared_is_said_as_that(self):
        c = self.p.common([{"words": ["sql"]}, {"words": ["chess"]}])
        self.assertEqual(c["shared"], [])
        self.assertEqual(c["reading"], "nothing shared")


class LeavingSoonCase(PatternCase):
    # named gone_days: the base class sets self.days to a DayService, and an instance
    # attribute shadows a method of the same name — the shadowing was the failure
    def gone_days(self, n, left="youtube"):
        return [{"day": f"2026-12-1{i}", "goal_words": ["sql", "joins"], "begun": True,
                 "left_for": left, "minutes_before_leaving": 6, "came_back": False} for i in range(n)]

    def test_begun_then_left_twice_is_a_sequence_counted_not_explained(self):
        out = self.p.avoidance(self.gone_days(2))
        self.assertIsNotNone(out)
        self.assertEqual(out["kind"], "sequence")
        self.assertIn("begun, then left", out["reading"])
        self.assertIn("counting", out["reading"])               # the why is never guessed
        self.assertTrue(out["may_be_chance"])                   # two times only

    def test_once_is_not_a_pattern(self):
        self.assertIsNone(self.p.avoidance(self.gone_days(1)))

    def test_coming_back_or_leaving_late_breaks_the_signal(self):
        days = self.gone_days(2)
        days[0]["came_back"] = True
        days[1]["minutes_before_leaving"] = 90
        self.assertIsNone(self.p.avoidance(days))

    def test_an_ordinary_place_is_not_a_leaving_place(self):
        self.assertIsNone(self.p.avoidance(self.gone_days(2, left="stackoverflow.com")))

    def test_three_times_lose_the_chance_line(self):
        out = self.p.avoidance(self.gone_days(3))
        self.assertFalse(out["may_be_chance"])

    def test_leaving_matches_domains_and_deduplicates_days(self):
        days = self.gone_days(2, left="www.youtube.com")
        first = self.p.avoidance(days)
        second = self.p.avoidance(days)
        self.assertIsNotNone(first)
        self.assertEqual(second["times"], first["times"])

    def test_promise_sites_extend_leaving_places_dynamically(self):
        import time as _time
        from dhriti.promises import Promises
        Promises(self.home).tie("no news until exam", [], ["customnews.example"], _time.time() + 86400, "reason")
        out = self.p.avoidance(self.gone_days(2, left="customnews.example"))
        self.assertIsNotNone(out)
        self.assertEqual(out["kind"], "sequence")

    def test_prefixspan_mines_general_sequences(self):
        seqs = [
            ["sql", "docs", "youtube", "reddit"],
            ["java", "sql", "docs", "youtube"],
            ["sql", "docs", "youtube"],
        ]
        found = self.p.mine_sequences(seqs, min_support=2, min_len=2)
        # BIDE closed=True returns only the maximal sequence, not redundant sub-patterns
        self.assertEqual([f["steps"] for f in found], [["sql", "docs", "youtube"]])
        self.assertEqual((found[0]["times"], found[0]["may_be_chance"]), (3, False))

    def test_ruptures_detects_local_topic_shift(self):
        vecs = [[1.0, 0.0], [0.99, 0.05], [0.98, 0.02], [0.0, 1.0], [0.02, 0.99], [0.04, 0.98]]
        shifts = self.p.topic_shifts(vecs, pen=0.5)
        self.assertEqual(shifts, [3])

    def test_discovery_cards_structure_exceptions_and_gaps(self):
        sessions = [
            {"day": "2026-12-20", "steps": ["sql", "docs", "youtube"], "minutes": 25},
            {"day": "2026-12-21", "steps": ["sql", "docs", "youtube"], "minutes": 15},
            {"day": "2026-12-22", "steps": ["sql", "vscode"]},  # broke sequence -> exception
        ]
        cards = self.p.discovery_cards(sessions, min_support=2, min_len=2)
        self.assertEqual(len(cards), 1)
        c = cards[0]
        self.assertEqual(c["trigger"], "sql")
        self.assertEqual(c["handoffs"], ["sql -> docs", "docs -> youtube"])
        self.assertEqual((c["times"], c["active_minutes"], c["exceptions"]), (2, 40.0, 1))
        self.assertTrue(any("may be chance" in g for g in c["evidence_gaps"]))
        self.assertTrue(any("return-to-goal" in g for g in c["evidence_gaps"]))


if __name__ == "__main__":
    unittest.main()
