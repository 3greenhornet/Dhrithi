"""Agent sessions as evidence (`dhriti/agent_evidence.py`).

The second native adapter: the agents' own record, read from the event file
their hooks append to. Antigravity and Claude Code both fire hooks on the
agent's own lifecycle — a session starting, a prompt submitted, a tool used, a
session ending — and the receiver (`integrations/hooks/dhriti_hook_receiver.py`)
keeps the least of each: the event kind, the time, the session id, the workspace
folder, the tool's name, the first words of the submitted task. Never written
and never read: full shell commands, environment variables, tool outputs, file
contents — a command can carry credentials, so the receiver strips them before
anything touches the disk, and this adapter reads only the named fields of a
line, so nothing else in a line can reach the day's evidence even if it got
there.

The attribution law is git evidence's law again: a session is the *agent* at
work — actor evidence the tool itself recorded, never a guess at who typed
what. The person's own reviewing, directing and correcting are told apart, not
merged into the agent's hours.

Off unless turned on: without `<home>/agent_events.jsonl` (the file the
receiver writes, `DHRITI_HOME` or `~/.dhriti`), no line is read and nothing
changes anywhere. The operator's own act — installing the hook, which the
guide in `integrations/hooks/README.md` does in two small files — is the
switch itself.

Everything stays local: the rows feed the day's story evidence, which goes to
a provider only under the operator's own switch (`online_analysis`), exactly
like every other recorded thing. A test run is recorded the same way
(`scripts/run_tests.py`), and green is the runner's own word.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import List

_MAX_SESSIONS = 8
_MAX_RUNS = 5
_PROMPT_CHARS = 160
_KNOWN_PRODUCTS = ("antigravity", "claude-code", "agent")


def events_file(home: Path) -> Path:
    """Where the receiver writes the agents' events. Absent file: no evidence."""
    return Path(home) / "agent_events.jsonl"


def _clean(text, cap: int) -> str:
    """Whitespace-collapsed, capped text. Anything that is not text becomes ''."""
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())[:cap]


def _basename(path) -> str:
    """Only the folder's own name: `C:/Users/op/Dhrithi` is `Dhrithi`.
    Defense in depth — the receiver already keeps the least."""
    name = _clean(path, 120)
    if not name:
        return ""
    for sep in ("/", "\\", ":"):
        name = name.rsplit(sep, 1)[-1]
    return name[:40]


def _day_lines(home: Path, day: str) -> List[dict]:
    """The day's lines, parsed; malformed lines are skipped, the way a missing
    span is. Never raises: no file, an unreadable file, an empty file — all
    simply mean no evidence."""
    f = events_file(home)
    if not f.exists():
        return []
    try:
        raw = f.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    try:
        _dt.datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return []
    out: List[dict] = []
    for line in raw:
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        at = str(e.get("at") or "")
        if not at.startswith(day):
            continue
        out.append(e)
    return out


def day_sessions(home: Path, day: str) -> List[dict]:
    """The day's agent sessions, oldest first, at most eight.

    Each row: the product (antigravity / claude-code), the workspace folder,
    the span, how long, the first words of the submitted task, the tools used
    (the names only), the model. A session is the agent at work — actor
    evidence the tool itself recorded.
    """
    lines = _day_lines(home, day)
    sessions: dict = {}
    for e in lines:
        kind = _clean(e.get("kind"), 20)
        if kind == "test_run":
            continue
        sid = _clean(e.get("session"), 40) or "one"
        if sid not in sessions:
            sessions[sid] = {"tool_counts": {}, "first": "", "last": "",
                              "product": "", "workspace": "", "model": "", "task": ""}
        s = sessions[sid]
        at = str(e.get("at") or "")
        if not s["first"]:
            s["first"] = at
        s["last"] = at
        product = _clean(e.get("product"), 20)
        if product in _KNOWN_PRODUCTS:
            s["product"] = product
        elif not s["product"]:
            s["product"] = "agent"
        workspace = _basename(e.get("workspace"))
        if workspace:
            s["workspace"] = workspace
        model = _clean(e.get("model"), 30)
        if model:
            s["model"] = model
        task = _clean(e.get("task"), _PROMPT_CHARS)
        if task and not s["task"]:
            s["task"] = task
        tool = _clean(e.get("tool"), 30)
        if tool and tool not in ("-", ""):
            s["tool_counts"][tool] = s["tool_counts"].get(tool, 0) + 1
    out: List[dict] = []
    for sid in sorted(sessions, key=lambda s: sessions[s]["first"] or "9999")[:_MAX_SESSIONS]:
        s = sessions[sid]
        tools = ", ".join(t for t, _ in
                          sorted(s["tool_counts"].items(), key=lambda kv: -kv[1])[:4])
        mins = 0
        for stamp in (s["first"], s["last"]):
            try:
                mins = max(mins, _dt.datetime.fromisoformat(stamp).timestamp())
            except ValueError:
                pass
        try:
            first = _dt.datetime.fromisoformat(s["first"])
            last = _dt.datetime.fromisoformat(s["last"])
            span = first.strftime("%H:%M")
            mins = int((last - first).total_seconds() // 60)
            if mins > 0:
                span += f"-{last.strftime('%H:%M')}"
        except ValueError:
            span = ""
        out.append({
            "product": s["product"],
            "workspace": s["workspace"],
            "time": span,
            "mins": mins,
            "task": s["task"][:120],
            "tools": tools,
            "model": s["model"],
        })
    return out


def day_test_runs(home: Path, day: str) -> List[dict]:
    """The day's test runs, oldest first, at most five: the runner's own numbers
    — how many tests, and whether the run was green. Green is the runner's
    word, never a story's."""
    runs = []
    for e in _day_lines(home, day):
        if _clean(e.get("kind"), 20) != "test_run":
            continue
        try:
            when = _dt.datetime.fromisoformat(str(e.get("at") or ""))
            time = when.strftime("%H:%M")
        except ValueError:
            time = ""
        runs.append({
            "workspace": _basename(e.get("workspace")),
            "time": time,
            "tests": e.get("tests") if isinstance(e.get("tests"), int) else 0,
            "green": bool(e.get("green")),
        })
    return runs[:_MAX_RUNS]


def record_test_run(home: Path, tests: int, green: bool, workspace: str = "") -> None:
    """One test run, written as the agents' own kind of evidence — used by
    `scripts/run_tests.py` after a full run. Best effort only: a recording
    that cannot be written never fails the tests it just measured."""
    f = events_file(home)
    if not f.parent.exists():
        return
    try:
        row = {"at": _dt.datetime.now().replace(microsecond=0).isoformat(),
               "product": "dhriti", "kind": "test_run",
               "session": "", "workspace": _clean(workspace or "", 40) or "",
               "tool": "", "task": "", "model": "",
               "tests": int(tests), "green": bool(green)}
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass
