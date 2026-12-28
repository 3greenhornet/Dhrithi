"""The replay lab holds (`scripts/replay_lab.py`, `fixtures/replay_lab/`).

The gold-standard set of the two outside reviews, replayed: every law must hold
after every classifier or prompt change, so the lab is a test, not a report.
What is only hoped for (a topic switch inside one chat seen without the model)
is measured and never failed — the day it becomes true, its hope line moves to
`gold` and starts failing when it breaks.
"""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _lab():
    spec = importlib.util.spec_from_file_location("replay_lab", ROOT / "scripts" / "replay_lab.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@unittest.skipIf(shutil.which("git") is None, "git is not here; the lab's git scenarios need it")
class TheGoldStandardHolds(unittest.TestCase):
    def test_every_law_holds_and_the_honest_gaps_are_said(self):
        m = _lab()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = m.run_all(as_json=True)
        got = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(got["laws_failed"], 0)
        # the set itself is pinned: a deleted scenario is a broken benchmark
        self.assertGreaterEqual(len(got["scenarios"]), 11)
        checks = [c for s in got["scenarios"] for c in s["checks"]]
        self.assertGreaterEqual(len(checks), 30)
        # the measured hope is there and named, not hidden
        hopes = [h for s in got["scenarios"] for h in s["hopes"]]
        self.assertTrue(hopes, "the known gap (a chat's topic switch) must stay visible")

    def test_the_scenarios_are_the_reviews_ten(self):
        names = {p.stem for p in (ROOT / "fixtures" / "replay_lab").glob("*.json")}
        for wanted in ("d_two_worlds", "font_for_the_menu", "sql_question_vs_practice",
                       "chat_switches_subject", "agent_and_person", "three_days_later",
                       "the_person_said_no", "private_stays_home",
                       # the reasoning controller's rules and the case file, with their own exams
                       "resolver_word_is_not_asked_again", "the_stronger_story_wins",
                       "a_costume_is_refused", "the_case_file"):
            self.assertIn(wanted, names, f"the benchmark lost {wanted}")

    def test_recordings_are_preferred_when_they_exist(self):
        m = _lab()
        scn = json.loads((m.FIXTURES / "unbacked_story.json").read_text(encoding="utf-8"))
        scn["model_answer"] = {"stories": [], "ruled_out": []}
        self.assertEqual(m._model_answer_for(scn), {"stories": [], "ruled_out": []})
        with_open = dict(scn, name="unbacked_story")
        m.RECORDINGS.mkdir(parents=True, exist_ok=True)
        rec = m.RECORDINGS / "unbacked_story.json"
        was = rec.read_text(encoding="utf-8") if rec.exists() else None
        rec.write_text(json.dumps({"stories": [{"project": "X"}], "ruled_out": []}), encoding="utf-8")
        try:
            self.assertEqual(m._model_answer_for(with_open)["stories"][0]["project"], "X")
        finally:
            if was is None:
                rec.unlink(missing_ok=True)
            else:
                rec.write_text(was, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
