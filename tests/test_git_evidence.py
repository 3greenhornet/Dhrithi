"""Commits as evidence (dhriti/git_evidence.py).

The first native adapter, held to its own laws:
- off unless named — no git_repos.txt, no rows, nothing changes;
- a co-author is read because the commit itself says so, and no address or
  author name is ever kept;
- a repository that cannot be read is skipped, the day's other evidence goes on.
"""
import datetime as _dt
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.git_evidence import day_commits, named_repos
from dhriti.projects import ProjectStories


def _git(home_repo: Path, *args: str, env_extra=None, check=True):
    env = {**os.environ,
           "GIT_AUTHOR_NAME": "The Operator",
           "GIT_AUTHOR_EMAIL": "op@example.test",
           "GIT_COMMITTER_NAME": "The Operator",
           "GIT_COMMITTER_EMAIL": "op@example.test",
           **(env_extra or {})}
    return subprocess.run(["git", "-C", str(home_repo), *args],
                          capture_output=True, text=True, env=env, check=check)


def _repo(tmp: Path, name: str) -> Path:
    r = tmp / name
    r.mkdir()
    _git(r, "init", "-q")
    _git(r, "config", "user.name", "The Operator")
    _git(r, "config", "user.email", "op@example.test")
    return r


def _commit(r: Path, when: _dt.datetime, subject: str, body: str = "", files: int = 1):
    for n in range(files):
        (r / f"f{n}.txt").write_text(f"v{n}\n{subject}", encoding="utf-8")
        _git(r, "add", "-A")
    env = {
        "GIT_AUTHOR_DATE": when.strftime("%Y-%m-%dT%H:%M:%S"),
        "GIT_COMMITTER_DATE": when.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    _git(r, "commit", "-q", "--allow-empty", "-m", subject, "-m", body, env_extra=env)


class NamedRepos(unittest.TestCase):
    def test_absent_file_means_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(named_repos(home), [])
            self.assertEqual(day_commits(home, "2026-12-20"), [])

    def test_comments_and_missing_paths_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "git_repos.txt").write_text(
                "# the one real repo\n" + str(home / "work") + "\n/no/such/dir\n",
                encoding="utf-8")
            (home / "work").mkdir()
            self.assertEqual(named_repos(home), [home / "work"])


class DayCommits(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.repo = _repo(self.home, "menu-design")
        (self.home / "git_repos.txt").write_text(str(self.repo), encoding="utf-8")
        self.day = "2026-12-20"

    def test_a_co_author_line_is_read_because_the_commit_says_so(self):
        noon = _dt.datetime(2026, 12, 20, 12, 5)
        _commit(self.repo, noon, "menu screen: the first layout",
                "Co-Authored-By: Claude <noreply@anthropic.com>")
        rows = day_commits(self.home, self.day)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["subject"], "menu screen: the first layout")
        self.assertEqual(rows[0]["with"], ["Claude"])
        self.assertEqual(rows[0]["repo"], "menu-design")
        self.assertEqual(rows[0]["time"], "12:05")
        self.assertNotIn("@", str(rows[0]))          # no address is ever kept
        self.assertNotIn("The Operator", str(rows[0]))   # the author's own name is not needed either

    def test_a_commit_without_a_trailer_names_no_one(self):
        _commit(self.repo, _dt.datetime(2026, 12, 20, 9, 0), "typo fix")
        rows = day_commits(self.home, self.day)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["subject"], "typo fix")
        self.assertEqual(rows[0]["with"], [])
        self.assertIn("1 file", rows[0]["change"])   # the size of the change is kept too

    def test_another_days_commits_are_not_this_days(self):
        _commit(self.repo, _dt.datetime(2026, 12, 19, 23, 0), "yesterday's work")
        _commit(self.repo, _dt.datetime(2026, 12, 20, 10, 0), "today's work")
        _commit(self.repo, _dt.datetime(2026, 12, 21, 1, 0), "tomorrow's work")
        rows = day_commits(self.home, self.day)
        self.assertEqual([r["subject"] for r in rows], ["today's work"])

    def test_an_unreadable_repo_is_skipped_not_fatal(self):
        (self.home / "git_repos.txt").write_text(
            str(self.repo) + "\n" + str(self.home / "not-a-repo"), encoding="utf-8")
        (self.home / "not-a-repo").mkdir()
        _commit(self.repo, _dt.datetime(2026, 12, 20, 10, 0), "today's work")
        rows = day_commits(self.home, self.day)
        self.assertEqual([r["subject"] for r in rows], ["today's work"])

    def test_the_size_of_the_change_is_kept_compactly(self):
        _commit(self.repo, _dt.datetime(2026, 12, 20, 10, 0), "three files", files=3)
        rows = day_commits(self.home, self.day)
        self.assertIn("3 files", rows[0]["change"])


class TheEvidenceIsWired(unittest.TestCase):
    def test_the_story_evidence_carries_the_day_s_commits(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            repo = _repo(home, "menu-design")
            _commit(repo, _dt.datetime(2026, 12, 27, 11, 0), "menu screen: the first layout",
                    "Co-Authored-By: Claude <noreply@anthropic.com>")
            (home / "git_repos.txt").write_text(str(repo), encoding="utf-8")
            d0 = _dt.datetime(2026, 12, 27, 9, 0).timestamp()
            import sqlite3
            c = sqlite3.connect(home / "record.sqlite3")
            c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                      ("i0", d0, "chat", "ChatGPT", "why does my menu look crowded", "", "", 0, 0))
            c.commit(); c.close()
            ev = ProjectStories(home).gather_day_evidence("2026-12-27")
            self.assertEqual(len(ev["commits"]), 1)
            self.assertEqual(ev["commits"][0]["with"], ["Claude"])

    def test_without_the_file_the_evidence_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            ev = ProjectStories(home).gather_day_evidence("2026-12-27")
            self.assertEqual(ev["day"], "2026-12-27")
            self.assertEqual(ev["commits"], [])

    def test_the_prompt_names_actor_evidence_when_commits_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            repo = _repo(home, "menu-design")
            _commit(repo, _dt.datetime(2026, 12, 27, 11, 0), "menu screen: the first layout",
                    "Co-Authored-By: Claude <noreply@anthropic.com>")
            (home / "git_repos.txt").write_text(str(repo), encoding="utf-8")
            d0 = _dt.datetime(2026, 12, 27, 9, 0).timestamp()
            import sqlite3
            c = sqlite3.connect(home / "record.sqlite3")
            c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
            c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                      ("i0", d0, "chat", "ChatGPT", "why does my menu look crowded", "", "", 0, 0))
            c.commit(); c.close()
            (home / "tester.json").write_text(
                '{"master": "on", "features": {"online_analysis": "on"}}', encoding="utf-8")
            asked = {}
            def fake_call(env_file="", prompt="", **kw):
                asked["prompt"] = prompt
                return ({"stories": [{"project": "Menu design", "summary": "s", "role_note": "n",
                                       "chapters": [{"title": "t", "event_ids": ["e1"], "why": "w"}],
                                       "linked_apps": []}], "ruled_out": []},
                        "groq:test", 10, 1, False)
            with mock.patch("dhriti.projects.call_multi_json", fake_call):
                out = ProjectStories(home).analyze_day("2026-12-27", allow_online=True)
            self.assertTrue(out["ok"])
            self.assertIn("actor evidence, not a guess", asked["prompt"])
            self.assertIn('"with": ["Claude"]', asked["prompt"])   # the co-author the commit names travels with the evidence


if __name__ == "__main__":
    unittest.main()
