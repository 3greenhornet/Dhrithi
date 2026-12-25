"""The living hypothesis: rival readings of a line, and what each new step says about them (readings.py).

No model runs here: meanings are made by hand (test_observer.vec) and the sentence is given, not asked.
The rules under test come from docs/FROM_ICE_AND_HARI.md, section 2.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from dhriti import observer as ob
from dhriti import thought as th
from dhriti.readings import Readings
from test_observer import T0, st, vec

BEE, TRAIN = "how bees get through winter", "steam trains in winter"


class TestReadings(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.t = T0 + 3000
        self.o = ob.Observer(d.name, lambda: self.t)
        ob._mind.pop(str(self.o.path), None)
        th.LEFT.clear()
        self.go(st(0, "bee hive in winter"), st(1, "how much honey does a hive give"))
        self.r = Readings(self.o)
        self.r.taken("s0", [(BEE, "groq"), (TRAIN, "groq")],
                      vec={BEE: vec("bee hive honey"), TRAIN: vec("steam locomotive station")})

    def go(self, *ss):
        for s in ss:
            self.o._read(self.o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})

    def of(self, line="s0"):
        return {x["text"]: x for x in Readings(self.o).of(line)}

    def test_a_sentence_is_no_evidence_for_itself(self):
        """Readings are born with no witnesses: what Groq said is never counted as a step."""
        got = self.of()
        self.assertEqual((got[BEE]["for_i"], got[BEE]["against"], got[BEE]["sure"]), (0, 0, 0.0))
        self.assertEqual([x["text"] for x in Readings(self.o).of("s0")][0], BEE)     # the main one first

    def test_a_fitting_step_speaks_for_and_the_same_words_are_one_witness(self):
        self.go(st(2, "honey from the bee hive in winter"))
        self.assertEqual((self.of()[BEE]["for_i"], round(self.of()[BEE]["sure"], 3)), (1, 0.333))     # (1-0)/(1+0+2)
        self.go(st(3, "honey from the bee hive in winter", at=600))            # the same search again: one voice
        self.assertEqual(self.of()[BEE]["for_i"], 1)

    def test_a_step_that_fits_neither_lowers_nothing(self):
        self.go(st(2, "chess gambit opening endgame", kind="video", led="s0"))     # a click into the line, about nothing read
        self.assertEqual((self.of()[BEE]["for_i"], self.of()[TRAIN]["for_i"]), (0, 0))

    def test_against_is_rare_and_needs_a_clear_rival(self):
        self.go(st(2, "honey from the bee hive in winter"), st(3, "the old steam locomotive", kind="video", led="s0"))
        got = self.of()
        self.assertEqual((got[BEE]["for_i"], got[BEE]["against"]), (1, 1))          # what came speaks for the rival, not for this one
        self.assertEqual((got[TRAIN]["for_i"], got[BEE]["sure"]), (1, 0.0))        # and it sinks the other
        self.assertLess(got[BEE]["lead"], 0.25)                                    # close readings are "not sure"

    def test_things_picked_from_one_list_are_one_witness(self):
        self.go(st(2, "steam locomotive for children", kind="video", led="s0"),       # found from the line's search
                st(3, "the oldest railway station", kind="video", led="s2"),        # picked from the list s2 offered
                st(4, "night trains of the world", kind="video", led="s2"))
        self.assertEqual(self.of()[TRAIN]["for_i"], 2)                              # the click, then the whole list: one voice

    def test_no_reading_overrides_a_click_or_a_correction(self):
        self.go(st(2, "the old steam locomotive", kind="video", led="s0"))
        self.assertEqual(self.o.run("SELECT sure FROM step WHERE id='s2'"), [{"sure": "fact"}])   # spoke against the reading; the click stayed
        self.o.correct("s2", "")
        self.assertEqual(self.o.run("SELECT parent, sure FROM step WHERE id='s2'"), [{"parent": "", "sure": "you"}])
        self.assertEqual(self.of()["how bees get through winter"]["for_i"], 0)       # re-read steps give no new witness

    def test_a_fallen_reading_keeps_its_place(self):
        self.go(st(2, "honey from the bee hive in winter"))
        self.r.taken("s0", [(BEE, "groq")], vec={BEE: vec("bee hive honey")})      # a new sentence without the rival
        got = self.of()
        self.assertEqual((got[TRAIN]["fell"] is not None, got[BEE]["fell"] is None), (True, True))
        self.assertEqual(got[BEE]["for_i"], 1)                                      # its counts stay with it
        self.assertEqual([x["text"] for x in Readings(self.o).of("s0")][-1], TRAIN)

    def test_the_persons_own_words_stand_above_and_never_fall(self):
        self.r.add("s0", "a present for my aunt", "you")
        self.assertEqual([x["by"] for x in Readings(self.o).of("s0")][0], "you")    # theirs is shown first
        self.r.taken("s0", [(BEE, "groq")], vec={BEE: vec("bee hive honey")})
        self.assertIsNone(self.of()["a present for my aunt"]["fell"])               # a new sentence does not fell it

    def test_not_it_fells_them_all_and_keeps_their_place(self):
        self.r.not_it("s0")
        self.assertTrue(all(x["fell"] is not None for x in Readings(self.o).of("s0")))
        self.assertEqual(len(Readings(self.o).of("s0")), 2)

    def test_private_lines_have_no_readings(self):
        self.go(st(5, "bee hive in winter", private=True), st(6, "honey from the hive", private=True))
        self.assertEqual(Readings(self.o).of("s5"), [])

    def test_gone_with_the_steps_and_the_record(self):
        self.o.forget(sid="s0")
        self.assertEqual(Readings(self.o).of("s0"), [])
        self.go(st(0, "bee hive in winter"), st(1, "how much honey does a hive give"))
        self.r.taken("s0", [(BEE, "groq")], vec={BEE: vec("bee hive honey")})
        self.o.forget(all_=True)
        self.assertEqual(self.o.run("SELECT * FROM reading"), [])

    def test_the_sentence_births_the_readings(self):
        """thought.py hands its readings over: what a sentence and its others become."""
        self.o.run("DELETE FROM reading")
        answer = {"items": [{"line": 1, "rests_on": [1, 2], "seems": "Finding out how bees winter", "sure": "high", "others": ["starting a hive"]}]}
        th.Thoughts(self.o).think(lambda p: answer, lambda t: False)
        self.assertEqual({x["text"] for x in Readings(self.o).of("s0")}, {"Finding out how bees winter", "starting a hive"})
        th.Thoughts(self.o).say("s0", "")
        self.assertTrue(all(x["fell"] is not None for x in Readings(self.o).of("s0")))

    def test_the_page_shows_the_strongest_and_the_runner_up(self):
        """What /thoughts is told: the leading reading, its sureness, the runner-up, and nothing listed."""
        import datetime
        import urllib.request
        from dhriti.bridge import BridgeServer, BridgeState
        from dhriti.db import Database
        from dhriti.ledger import Ledger
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home, True)
        t = T0 + 3000
        o = ob.Observer(home, lambda: t)
        ob._mind.pop(str(o.path), None)
        for s in (st(0, "bee hive in winter"), st(1, "how much honey does a hive give")):
            o._read(o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})
        Readings(o).taken("s0", [(BEE, "groq"), (TRAIN, "groq")],
                  vec={BEE: vec("bee hive honey"), TRAIN: vec("steam locomotive station")})
        for s in (st(2, "honey from the bee hive in winter"), st(3, "the old steam locomotive", kind="video", led="s0"), st(4, "queen of the bee hive", at=400)):
            o._read(o.mind(), {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})
        db = Database(home / "dhriti.sqlite3")
        srv = BridgeServer("127.0.0.1", 0, "t" * 20, BridgeState(), ledger=Ledger(db), home=home)
        srv.start()
        try:
            url = f"http://127.0.0.1:{srv.port_bound}"
            body = json.dumps({"day": datetime.date.fromtimestamp(t).isoformat()}).encode()
            ask = lambda: json.loads(urllib.request.urlopen(urllib.request.Request(url + "/api/observer/view", body, {"Content-Type": "application/json"})).read().decode())
            r = [x for x in ask()["lines"] if x["id"] == "s0"][0]["readings"]
            self.assertEqual([x["text"] for x in r], [BEE, TRAIN])                     # the strongest first
            self.assertEqual((r[0]["for"], r[0]["lead"], r[0]["not_sure"], r[0]["runner"]), (2, 0.2, True, TRAIN))
            (home / "blocklist.txt").write_text("[words]\nsteam\n", encoding="utf-8")
            r = [x for x in ask()["lines"] if x["id"] == "s0"][0]["readings"]
            self.assertEqual([(x["text"], x["runner"], x["not_sure"]) for x in r], [(BEE, "", True)])      # the listed one is left out
        finally:
            srv.stop()
            db.close()


if __name__ == "__main__":
    unittest.main()
