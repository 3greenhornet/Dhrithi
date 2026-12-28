#!/usr/bin/env python3
"""The one door the agents' hooks knock on (`integrations/hooks/dhriti_hook_receiver.py`).

Antigravity and Claude Code both fire hooks on the agent's own lifecycle and
pipe the event to the command as JSON on stdin. This receiver keeps the least
of it and appends one line to Dhriti's event file — nothing else reads the
event, and the adapter (`dhriti/agent_evidence.py`) is off until the file
exists.

What is kept, per event: the kind (session_start / prompt / tool / cwd /
session_end), the time (this machine's clock), the session id, the workspace
folder's own name, the tool's name, the first words of a submitted task, the
model's name.

What is NEVER kept — the law of this adapter: full shell commands, environment
variables, tool arguments, tool outputs, transcript paths, file contents. A
command can carry credentials; an output can carry anything. They are not read
from the payload at all — not written, not stored, not passed on.

Two laws of behaviour:
- a hook must never disturb the agent's work: this script always exits 0,
  prints nothing, and never blocks anything (Claude Code blocks on exit code 2;
  Antigravity blocks on a JSON decision — both are never produced here);
- the file stays small: past a few thousand lines it is cut to the newest
  half, so a long-running machine never grows it without end.

Install (the operator or their agent does this once — see README.md beside
this file): the hook config names this script with two arguments: the product
(`antigravity` or `claude-code`) and, where the config names the event anyway,
the kind. Anything the stdin JSON carries that is more precise wins.

    python dhriti_hook_receiver.py claude-code          # kind read from the payload
    python dhriti_hook_receiver.py antigravity tool     # kind named by the config
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

MAX_LINES = 4000          # past this, the file is cut to the newest half
KEEP_LINES = 2000
TASK_CHARS = 160

# the kinds this receiver ever writes; everything else is dropped whole
_KINDS = ("session_start", "prompt", "tool", "cwd", "session_end")

# claude-code names its events in the payload itself
_CLAUDE_KINDS = {
    "SessionStart": "session_start",
    "UserPromptSubmit": "prompt",
    "PreToolUse": "tool",
    "PostToolUse": "tool",
    "CwdChanged": "cwd",
    "Stop": "session_end",
    "SessionEnd": "session_end",
}


def dhriti_home() -> Path:
    """The same home the daemon uses: `DHRITI_HOME` if set, else `~/.dhriti`."""
    return Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti"))


def _clean(text, cap: int) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())[:cap]


def _basename(path) -> str:
    name = _clean(path, 120)
    if not name:
        return ""
    for sep in ("/", "\\", ":"):
        name = name.rsplit(sep, 1)[-1]
    return name[:40]


def keep(product: str, kind_hint: str, payload: dict):
    """The one safe line, or None when the event says nothing worth keeping.

    Only the named fields below are ever read from the payload. Tool arguments,
    commands, outputs, environments and file contents are not merely ignored —
    they are never touched, so they cannot be kept by accident.
    """
    kind = _clean(kind_hint, 20)
    if payload.get("hook_event_name"):
        kind = _CLAUDE_KINDS.get(str(payload.get("hook_event_name")), kind)
    if kind not in _KINDS:
        return None

    session = _clean(payload.get("session_id") or payload.get("conversationId"), 40)
    workspace = _basename(
        payload.get("cwd")
        or (payload.get("workspacePaths") or [None])[0]
        or payload.get("new_cwd")
        or payload.get("current_dir")
    )
    tool = _clean(payload.get("tool_name")
                  or (payload.get("toolCall") or {}).get("name"), 30)
    model = _clean(payload.get("modelName") or payload.get("model"), 30)
    task = ""
    if kind == "prompt":
        # the person's own words naming the task — the same order of thing the
        # trail already keeps, capped at the first words
        task = _clean(payload.get("prompt"), TASK_CHARS)

    return {
        "at": datetime.now().replace(microsecond=0).isoformat(),
        "product": product or "agent",
        "kind": kind,
        "session": session,
        "workspace": workspace,
        "tool": tool,
        "task": task,
        "model": model,
    }


def rotate_if_needed(path: Path) -> None:
    """The file stays small: past MAX_LINES lines, keep the newest half."""
    try:
        if not path.exists() or path.stat().st_size < 200_000:
            return
        lines = [l for l in path.read_text(encoding="utf-8", errors="replace").splitlines()
                 if l.strip()]
        if len(lines) > MAX_LINES:
            path.write_text("\n".join(lines[-KEEP_LINES:]) + "\n", encoding="utf-8")
    except Exception:
        pass


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        product = _clean(sys.argv[1] if len(sys.argv) > 1 else "", 20) or (
            "claude-code" if payload.get("hook_event_name") else
            "antigravity" if payload.get("conversationId") else "agent")
        kind_hint = _clean(sys.argv[2] if len(sys.argv) > 2 else "", 20)
        row = keep(product, kind_hint, payload)
        if row:
            path = dhriti_home() / "agent_events.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            rotate_if_needed(path)
    except Exception:
        # a hook must never disturb the agent's work — whatever went wrong
        # is swallowed, and the exit is always the quiet one
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
