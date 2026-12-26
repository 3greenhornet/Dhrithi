"""What is coming, and what it asks before it arrives (dhriti/commitments.py).
The interview story: one larger matter, its areas, the days left, the laters counted —
and nothing invented, nothing marked done but by the person's word."""
import datetime as _dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase

from dhriti.commitments import Commitments

TODAY = "2026-12-21"          # a Monday
FRIDAY = "2026-12-25"         # the interview


class CommitmentCase(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.c = Commitments(self.home, today=lambda: TODAY)

    def interview(self, authority="promised"):
        return self.c.add(
            "the technical interview", FRIDAY,
            [("review the job description", ["job description", "role"], "high"),
             ("aptitude practice", ["aptitude"], "normal"),
             ("sql concepts and queries", ["sql", "joins", "grouping"], "high"),
             ("core java revision", ["java", "collections", "exceptions"], "high"),
             ("programming problems", ["programming", "coding problems"], "normal"),
             ("know your own projects", ["project", "resume"], "high")],
            source="you said it last week", authority=authority)["id"]

    def area(self, cid, label):
        c = next(x for x in self.c.load()["commitments"] if x["id"] == cid)
        return next(r for r in c["requirements"] if r["label"] == label)

    # ------------------------------------------------------------ urgency is counting
    def test_four_days_and_six_open_areas_is_serious(self):
        cid = self.interview()
        c = next(x for x in self.c.load()["commitments"] if x["id"] == cid)
        u = self.c.urgency(c, TODAY)
        self.assertEqual((u["days"], u["level"]), (4, "serious"))
        self.assertEqual(len(u["outstanding"]), 6)

    def test_one_day_left_is_critical_and_three_weeks_are_quiet(self):
        cid = self.interview()
        c = next(x for x in self.c.load()["commitments"] if x["id"] == cid)
        self.assertEqual(self.c.urgency(c, "2026-12-24")["level"], "critical")
        self.assertEqual(self.c.urgency(c, "2026-12-03")["level"], "quiet")   # 22 days, 6 areas
        self.assertEqual(self.c.urgency(c, FRIDAY)["level"], "critical")

    # ------------------------------------------------------------ activity is not accomplishment
    def test_hours_count_only_where_the_words_match_the_area(self):
        cid = self.interview()
        counted = self.c.counted(cid, "watched a video about collections and exceptions", 120, TODAY)
        self.assertEqual(counted, ["core java revision"])
        r = self.area(cid, "core java revision")
        self.assertEqual(r["minutes"][TODAY], 120)
        self.assertIsNone(r["done_on"])                    # time, never accomplishment

    def test_two_hours_of_wrong_java_do_not_count(self):
        cid = self.interview()
        counted = self.c.counted(cid, "browsed java memes and cinema news", 120, TODAY)
        self.assertEqual(counted, [])
        self.assertEqual(self.area(cid, "core java revision")["minutes"], {})

    def test_done_is_only_the_persons_word(self):
        cid = self.interview()
        self.c.counted(cid, "sql joins grouping subqueries", 300, TODAY)
        self.assertTrue(self.area(cid, "sql concepts and queries")["minutes"])
        rid = self.area(cid, "sql concepts and queries")["id"]
        self.c.done(cid, rid, TODAY)
        self.assertEqual(self.area(cid, "sql concepts and queries")["done_on"], TODAY)
        self.assertNotIn("sql concepts and queries",
                         [r["label"] for r in self.c.urgency(next(x for x in self.c.load()["commitments"] if x["id"] == cid), TODAY)["outstanding"]])

    # ------------------------------------------------------------ the proposal: one or two, not the list
    def test_today_proposes_at_most_two_and_names_the_rest_kept(self):
        cid = self.interview()
        p = self.c.propose(cid)
        self.assertEqual(len(p["pick"]), 2)
        self.assertEqual(p["pick"][0], "review the job description")   # high importance first
        self.assertEqual(len(p["kept_for_tomorrow"]), 4)

    def test_the_most_postponed_area_comes_first(self):
        cid = self.interview()
        self.c.answer(cid, ["sql concepts and queries"], "2026-12-15")   # everything else heard later
        self.c.answer(cid, ["sql concepts and queries"], "2026-12-16")
        p = self.c.propose(cid)
        self.assertEqual(p["pick"][0], "core java revision")             # 2 laters, high, before jd (0 laters)

    def test_choosing_today_counts_the_rest_as_another_later(self):
        cid = self.interview()
        p = self.c.propose(cid)
        self.c.answer(cid, p["pick"], TODAY)
        self.assertEqual(len(self.area(cid, "core java revision")["later_on"]), 1)
        self.assertTrue(self.area(cid, "review the job description")["chosen"].get(TODAY))

    # ------------------------------------------------------------ the notice: once a day, only promised, never quiet
    def test_a_serious_day_gets_one_notice_and_only_one(self):
        self.interview()
        n = self.c.notice(TODAY)
        self.assertEqual(len(n), 1)
        self.assertEqual(n[0]["level"], "serious")
        self.assertEqual(self.c.notice(TODAY), [])                       # the second look of the day is silent

    def test_a_roomy_day_says_nothing(self):
        self.interview()
        self.assertEqual(self.c.notice("2026-12-03"), [])

    def test_a_mere_proposal_is_never_spoken_of(self):
        cid = self.interview(authority="suggested")
        self.assertEqual(self.c.notice(TODAY), [])
        self.c.keep(cid)                                                  # the person's yes changes it
        self.assertEqual(len(self.c.notice(TODAY)), 1)
        self.assertEqual(next(x for x in self.c.load()["commitments"] if x["id"] == cid)["authority"], "promised")

    def test_an_already_decided_area_leaves_the_notice(self):
        cid = self.interview()
        rid = self.area(cid, "review the job description")["id"]
        self.c.done(cid, rid, TODAY)
        n = self.c.notice(TODAY)
        self.assertEqual(len(n), 1)
        self.assertEqual(len(n[0]["outstanding"]), 5)
        self.assertEqual(n[0]["later"], 0)

    # ------------------------------------------------------------ proposals from the person's own words
    def test_it_proposes_from_their_own_sentence_with_the_day(self):
        out = self.c.found([("i have my interview on friday, must prepare", "2026-12-15", "a chat")], TODAY)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["day"], FRIDAY)
        self.assertEqual(out[0]["what"], "interview")
        self.assertIn("where", out[0])

    def test_no_day_named_no_proposal(self):
        self.assertEqual(self.c.found([("i have an interview coming up", "2026-12-15", "a chat")], TODAY), [])

    def test_a_passed_day_is_not_proposed(self):
        self.assertEqual(self.c.found([("my test was on friday", "2026-12-15", "a chat")], TODAY), [])

    # ------------------------------------------------------------ the card
    def test_the_card_says_the_whole_matter(self):
        cid = self.interview()
        self.c.counted(cid, "sql joins practice", 90, TODAY)
        r = self.c.report(cid)
        self.assertEqual(r["days"], 4)
        self.assertEqual(len(r["areas"]), 6)
        sql = next(a for a in r["areas"] if a["label"] == "sql concepts and queries")
        self.assertEqual(sql["minutes"], 90)
        self.assertFalse(sql["done"])
        self.assertEqual(r["authority"], "promised")

    def test_it_never_doubles_or_keeps_a_lifted_one(self):
        cid = self.interview()
        with self.assertRaises(ValueError):
            self.interview()
        self.c.lift(cid)
        self.assertEqual(self.c.open_(), [])
        with self.assertRaises(ValueError):
            self.c.lift(cid)

    def test_short_topic_words_do_not_match_inside_other_words(self):
        cid = self.c.add("go backend", FRIDAY, [("go language", ["go"], "high")])
        self.assertEqual(self.c.counted(cid, "going to the store", 30, TODAY), [])
        self.assertEqual(self.c.counted(cid, "go goroutines", 30, TODAY), ["go language"])

    def test_iso_and_relative_days_and_cancelled_events(self):
        got = self.c.found([
            ("my interview is on 2026-12-29", "2026-12-21", "a chat"),
            ("viva in 3 days", "2026-12-21", "a chat"),
            ("my exam is cancelled tomorrow", "2026-12-21", "a chat"),
        ], TODAY)
        self.assertEqual([(g["what"], g["day"]) for g in got], [("interview", "2026-12-29"), ("viva", "2026-12-24")])

    def test_dateparser_handles_natural_phrases(self):
        got = self.c.found([("my interview is in two weeks", "2026-12-21", "a chat")], TODAY)
        self.assertEqual([(g["what"], g["day"]) for g in got], [("interview", "2027-01-04")])


if __name__ == "__main__":
    unittest.main()
