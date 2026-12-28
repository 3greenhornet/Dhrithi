# The agents' own record — installing the hooks

This is the whole installation. An agent can do it in one edit; the operator
only decides to. Nothing here needs an API key, a password, or Dhrithi running.

## What it does, in plain words

When Antigravity or Claude Code starts a session, receives your task, uses a
tool, or ends, it can run a small command. That command is Dhriti's receiver
(`dhriti_hook_receiver.py`, beside this file). It keeps the least of each
event — the kind, the time, the session id, the workspace folder's own name,
the tool's name, the first words of your task, the model's name — and appends
one line to `~/.dhriti/agent_events.jsonl` (or `%USERPROFILE%\.dhriti\
agent_events.jsonl` on Windows).

From that file the day's stories learn what no window title shows: that the
agent worked in this workspace, on this task, for this long — and, from
`scripts/run_tests.py`, whether a test run was green. A session is the
*agent's* work, the tool's own record of it; your reviewing and directing stay
a different, human contribution.

**What is never kept, by law:** full shell commands, environment variables,
tool arguments, tool outputs, transcript paths, file contents. The receiver
does not read them from the event at all. A command can carry credentials; it
never reaches the disk. The adapter (`dhriti/agent_evidence.py`) reads only
the named fields of a line, so nothing else in a line can reach the day's
evidence even if it got there.

**The switch is the file.** No `agent_events.jsonl`, no rows, nothing changes
anywhere. Delete the file and the whole thing is off. Nothing is sent online
by any of this: the rows feed the day's story evidence, which goes to a
provider only under the operator's own switch (`online_analysis`).

## Installing for Claude Code

One edit in `~/.claude/settings.json` (create the `hooks` key if it is not
there; add to it, never replace what exists). Replace the path with where the
Dhrithi folder lives on this machine:

```json
{
  "hooks": {
    "SessionStart":     [{ "hooks": [{ "type": "command", "command": "python \"C:/dhriti/integrations/hooks/dhriti_hook_receiver.py\" claude-code session_start" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "python \"C:/dhriti/integrations/hooks/dhriti_hook_receiver.py\" claude-code prompt" }] }],
    "PostToolUse":      [{ "matcher": "", "hooks": [{ "type": "command", "command": "python \"C:/dhriti/integrations/hooks/dhriti_hook_receiver.py\" claude-code tool" }] }],
    "SessionEnd":       [{ "hooks": [{ "type": "command", "command": "python \"C:/dhriti/integrations/hooks/dhriti_hook_receiver.py\" claude-code session_end" }] }]
  }
}
```

`PostToolUse` only, deliberately: what the agent actually did, not what it was
about to do twice. Verify with `/hooks` inside Claude Code, then work one
session and look at the file (below).

## Installing for Antigravity

The same receiver, in the hooks config: workspace level (`.agents/hooks.json`
in the repository folder) or global (`~/.gemini/config/hooks.json`). Give the
command the product and the kind; the payload arrives on stdin and the
receiver reads the rest from it:

```
python "C:/dhriti/integrations/hooks/dhriti_hook_receiver.py" antigravity session_start
python "C:/dhriti/integrations/hooks/dhriti_hook_receiver.py" antigravity prompt
python "C:/dhriti/integrations/hooks/dhriti_hook_receiver.py" antigravity tool
python "C:/dhriti/integrations/hooks/dhriti_hook_receiver.py" antigravity session_end
```

The exact keys of the hooks config differ by version — take them from the
docs page (Hooks, at `antigravity.google/docs/hooks`); the four commands
above are the ones to wire, one per lifecycle event, `tool` on the
after-tool-call event.

## Checking it works

After one session with either agent:

```
type %USERPROFILE%\.dhriti\agent_events.jsonl      (Windows)
cat ~/.dhriti/agent_events.jsonl                   (macOS, Linux)
```

Each line should be small and readable — kind, time, session, workspace,
tool, the first words of your task. If a line ever shows a command, an
argument or an output, that is a bug: report it, and delete the file to turn
everything off at once.

## Turning it off

Delete the `hooks` entries from the settings, or delete
`agent_events.jsonl`. Both stop everything; nothing was ever sent anywhere,
and the day's stories simply lose this one kind of evidence.
