"""Agent sessions as evidence (dhriti/agent_evidence.py).

The second native adapter, held to the git adapter's own laws:
- off unless the event file exists — no file, no rows, nothing changes;
- a session is the agent at work because the tool's own record says so, and
  a green run is the runner's own word;
- only the named fields of a line are ever read: a command, an argument, an
  output or a path that slipped into the file cannot reach the evidence.
"""
import datetime as _dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhriti.agent_evidence import (day_sessions, day_test_runs, events_file,
                                    record_test_run)

RECEIVER = Path(__file__).resolve().parents[1] / "integrations" / "hooks" / "dhriti_hook_receiver.py"
DAY = "2026-12-28"


def _line(home: Path, **kw):
    """One event line, the receiver's own shape."""
    row = {"at": kw.pop("at"), "product": "claude-code", "kind": "tool",
           "session": "", "workspace": "", "tool": "", "task": "", "model": ""}
    row.update(kw)
    with events_file(home).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _run_receiver(home: Path, payload: str, args=()):
    env = {**os.environ, "DHRITI_HOME": str(home)}
    return subprocess.run([sys.executable, str(RECEIVER), *args],
                          input=payload, capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=60)


class OffUnlessNamed(unittest.TestCase):
    def test_absent_file_means_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(day_sessions(home, DAY), [])
            self.assertEqual(day_test_runs(home, DAY), [])

    def test_a_bad_day_is_not_a_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            _line(home, at=f"{DAY}T10:00:00", kind="session_start")
            self.assertEqual(day_sessions(home, "not-a-day"), [])


class DaySessions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)

    def test_one_session_is_one_row_with_its_span_and_tools(self):
        _line(self.home, at=f"{DAY}T10:00:00", kind="session_start", session="s1",
              workspace="Dhrithi", tool="")
        _line(self.home, at=f"{DAY}T10:02:00", kind="prompt", session="s1",
              task="implement the agents own record adapter, the tests too")
        _line(self.home, at=f"{DAY}T10:20:00", kind="tool", session="s1", tool="Edit")
        _line(self.home, at=f"{DAY}T10:25:00", kind="tool", session="s1", tool="Edit")
        _line(self.home, at=f"{DAY}T10:40:00", kind="tool", session="s1", tool="Bash")
        _line(self.home, at=f"{DAY}T11:00:00", kind="session_end", session="s1")
        rows = day_sessions(self.home, DAY)
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["product"], "claude-code")
        self.assertEqual(r["workspace"], "Dhrithi")
        self.assertEqual(r["time"], "10:00-11:00")
        self.assertEqual(r["mins"], 60)
        self.assertEqual(r["tools"], "Edit, Bash")     # most used first
        self.assertEqual(r["task"], "implement the agents own record adapter, the tests too")

    def test_two_sessions_two_rows_oldest_first(self):
        _line(self.home, at=f"{DAY}T14:00:00", kind="session_start", session="late")
        _line(self.home, at=f"{DAY}T09:00:00", kind="session_start", session="early")
        rows = day_sessions(self.home, DAY)
        self.assertEqual([r["time"] for r in rows], ["09:00", "14:00"])

    def test_another_days_sessions_are_not_this_days(self):
        _line(self.home, at="2026-12-27T09:00:00", kind="session_start", session="y")
        _line(self.home, at=f"{DAY}T09:00:00", kind="session_start", session="t")
        self.assertEqual(len(day_sessions(self.home, DAY)), 1)

    def test_malformed_lines_are_skipped_not_fatal(self):
        events_file(self.home).write_text(
            "{not json\n"
            + json.dumps({"at": f"{DAY}T09:00:00", "kind": "session_start",
                          "session": "good", "workspace": "Dhrithi"}) + "\n"
            + "[1, 2, 3]\n",
            encoding="utf-8")
        rows = day_sessions(self.home, DAY)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["workspace"], "Dhrithi")

    def test_only_the_named_fields_reach_the_evidence(self):
        # defense in depth: a command, an argument and an output that somehow
        # landed in the file are never read, so they cannot be kept
        row = {"at": f"{DAY}T09:00:00", "product": "claude-code", "kind": "tool",
               "session": "s", "workspace": "Dhrithi", "tool": "Bash",
               "task": "", "model": "",
               "args": "curl https://x/y?token=SECRETVALUE",
               "command": "export AWS_KEY=SECRETVALUE",
               "output": "SECRETVALUE"}
        events_file(self.home).write_text(json.dumps(row) + "\n", encoding="utf-8")
        blob = str(day_sessions(self.home, DAY))
        self.assertNotIn("SECRETVALUE", blob)
        self.assertNotIn("args", blob)

    def test_a_path_is_reduced_to_its_own_name(self):
        _line(self.home, at=f"{DAY}T09:00:00", kind="session_start", session="s",
              workspace="C:\\Users\\op\\Dhrithi")
        rows = day_sessions(self.home, DAY)
        self.assertEqual(rows[0]["workspace"], "Dhrithi")
        self.assertNotIn("Users", str(rows))

    def test_at_most_eight_sessions(self):
        for n in range(11):
            _line(self.home, at=f"{DAY}T0{n % 10}:00:00", kind="session_start", session=f"s{n}")
        self.assertEqual(len(day_sessions(self.home, DAY)), 8)

    def test_the_task_keeps_only_the_first_words(self):
        _line(self.home, at=f"{DAY}T09:00:00", kind="prompt", session="s",
              task="word " * 100)
        rows = day_sessions(self.home, DAY)
        self.assertLessEqual(len(rows[0]["task"]), 120)


class DayTestRuns(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)

    def test_green_is_the_runners_own_word(self):
        row = {"at": f"{DAY}T15:02:00", "product": "dhriti", "kind": "test_run",
               "session": "", "workspace": "Dhrithi", "tool": "", "task": "",
               "model": "", "tests": 1233, "green": True}
        events_file(self.home).write_text(json.dumps(row) + "\n", encoding="utf-8")
        runs = day_test_runs(self.home, DAY)
        self.assertEqual(runs, [{"workspace": "Dhrithi", "time": "15:02",
                                 "tests": 1233, "green": True}])

    def test_a_run_that_did_not_pass_is_said_as_that(self):
        row = {"at": f"{DAY}T15:02:00", "product": "dhriti", "kind": "test_run",
               "session": "", "workspace": "Dhrithi", "tool": "", "task": "",
               "model": "", "tests": 100, "green": False}
        events_file(self.home).write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.assertFalse(day_test_runs(self.home, DAY)[0]["green"])

    def test_recording_needs_no_file_to_exist_first(self):
        class FixtureDateTime(_dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 28, 15, 2)

        # The helper writes its own timestamp; freeze it to this file's fixture
        # date so the test is repeatable on every calendar day and CI timezone.
        with mock.patch("dhriti.agent_evidence._dt.datetime", FixtureDateTime):
            record_test_run(self.home, 42, True, "Dhrithi")
            runs = day_test_runs(self.home, DAY)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["tests"], 42)
        self.assertTrue(runs[0]["green"])

    def test_recording_is_best_effort_never_fatal(self):
        # an unwritable home does not raise
        record_test_run(Path("/no/such/home"), 42, True, "Dhrithi")


class TheReceiver(unittest.TestCase):
    """The one door the hooks knock on — its own laws, tested end to end."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)

    def _run(self, payload: str, args=()):
        return _run_receiver(self.home, payload, args)

    def _lines(self):
        f = self.home / "agent_events.jsonl"
        return [json.loads(l) for l in
                f.read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_a_claude_code_prompt_is_kept_at_its_first_words(self):
        p = self._run(json.dumps({
            "hook_event_name": "UserPromptSubmit", "session_id": "cc-1",
            "cwd": "C:\\Users\\op\\Dhrithi", "prompt": "fix the timer " + "and more " * 60}))
        self.assertEqual(p.returncode, 0)
        rows = self._lines()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "prompt")
        self.assertEqual(rows[0]["product"], "claude-code")
        self.assertEqual(rows[0]["session"], "cc-1")
        self.assertEqual(rows[0]["workspace"], "Dhrithi")
        self.assertEqual(rows[0]["task"], " ".join(("fix the timer " + "and more " * 60).split())[:160])

    def test_a_command_argument_and_output_are_never_kept(self):
        p = self._run(json.dumps({
            "hook_event_name": "PreToolUse", "session_id": "cc-2",
            "cwd": "/home/op/Dhrithi", "tool_name": "Bash",
            "tool_input": {"command": "curl https://x/y?token=SECRETVALUE"},
            "tool_output": "SECRETVALUE"}))
        self.assertEqual(p.returncode, 0)
        rows = self._lines()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["tool"], "Bash")
        blob = json.dumps(rows)
        self.assertNotIn("SECRETVALUE", blob)
        self.assertNotIn("command", blob)

    def test_an_antigravity_tool_call_keeps_the_name_not_the_args(self):
        p = self._run(json.dumps({
            "conversationId": "ag-9", "workspacePaths": ["/home/op/menu-design"],
            "toolCall": {"name": "Edit", "args": {"file": "secret path"}},
            "modelName": "gemini-3-pro"}), args=("antigravity", "tool"))
        self.assertEqual(p.returncode, 0)
        rows = self._lines()
        self.assertEqual(rows[0]["product"], "antigravity")
        self.assertEqual(rows[0]["workspace"], "menu-design")
        self.assertEqual(rows[0]["tool"], "Edit")
        self.assertEqual(rows[0]["model"], "gemini-3-pro")
        self.assertNotIn("secret", json.dumps(rows))

    def test_malformed_input_exits_quietly_and_writes_nothing(self):
        for bad in ("", "not json at all", "[1,2,3]", '"a string"'):
            p = self._run(bad)
            self.assertEqual(p.returncode, 0)          # a hook never disturbs the work
            self.assertEqual(p.stdout, "")
        self.assertFalse((self.home / "agent_events.jsonl").exists())

    def test_an_unknown_event_writes_nothing(self):
        p = self._run(json.dumps({
            "hook_event_name": "Notification", "message": "waiting"}))
        self.assertEqual(p.returncode, 0)
        self.assertFalse((self.home / "agent_events.jsonl").exists())

    def test_a_hook_never_blocks(self):
        # a PreToolUse that would deny nothing: the receiver answers nothing at
        # all — no JSON decision, exit 0, whatever the payload says
        p = self._run(json.dumps({
            "hook_event_name": "PreToolUse", "session_id": "x",
            "tool_name": "Bash"}))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.strip(), "")


class InTheDaysEvidence(unittest.TestCase):
    """The adapter feeds the stories the same way git evidence does."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)

    def _evidence(self):
        from dhriti.projects import ProjectStories
        return ProjectStories(self.home).gather_day_evidence(DAY)

    def test_sessions_and_runs_ride_with_the_evidence(self):
        row = {"at": f"{DAY}T09:00:00", "product": "antigravity", "kind": "session_start",
               "session": "ag-1", "workspace": "menu-design", "tool": "", "task": "", "model": ""}
        events_file(self.home).write_text(json.dumps(row) + "\n", encoding="utf-8")
        ev = self._evidence()
        self.assertEqual(len(ev["agent_sessions"]), 1)
        self.assertEqual(ev["agent_sessions"][0]["workspace"], "menu-design")
        self.assertIn("agent_sessions", json.dumps(ev))

    def test_without_the_file_nothing_changes_anywhere(self):
        ev = self._evidence()
        self.assertEqual(ev["agent_sessions"], [])
        self.assertEqual(ev["test_runs"], [])


if __name__ == "__main__":
    unittest.main()
