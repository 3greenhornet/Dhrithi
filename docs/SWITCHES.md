# What is switched off, why, and how to turn it back on

State: 2026-12-25, on the operator's laptop. Nothing was removed: every part below is still in the code and tested.
See the real state with `python -m dhriti.cli tester status`; this file may be older than it.

## Blocking (the big one)

| | |
|---|---|
| **State** | Testing mode is on (`mark_only`). Dhriti marks a page with a frame and the reason, and blocks nothing |
| **Asked for by** | the operator, 2026-12-24 |
| **Why** | Too many wrong blocks, and one that is walled off cannot be judged. Marks show what would have been blocked, and Right / Wrong on the mark collects the answers |
| **What it lifts** | Everything that blocks, blurs, folds or closes: the locked list, image search, explicit pages, the day plan, timed sites, and the Windows part. A promise the operator tied on `/word` still holds |
| **What stays** | Each part keeps its own setting behind it, so nothing has to be set up again |

**Turn blocking back on, any one of these:**
1. The Dhriti icon in the browser, "Turn blocking on".
2. Settings (`http://127.0.0.1:7311/tester`), "Testing: mark, do not block", Off.
3. `python -m dhriti.cli tester set mark_only off`

The browser follows at once or within a minute, the Windows part within about two minutes, and a browser that was already
open may need up to 15 minutes more for the Windows part. `mark_only on` goes back to marks.

**When:** stage 6 of `PLAN.md`, after the marks were read together. The operator decides. An AI does not switch it, in either direction, on its own.

## Pause is something else

The Pause button lifts Dhriti's guesses for a while, never the operator's own list (outside testing mode). `THROUGH_PAUSE` in `tester.py` lists what goes on while paused.

## Off for a new installation, on for the operator

| Switch | What | Why off at first |
|---|---|---|
| `full_record`, `record_private`, `record_history`, `chat_record` | keep the exact words typed, read and asked | Very private. For the teaching only; "Finish the teaching" on `/record` deletes it all and switches all four off |
| `trail_links` | sends ordinary searches and AI questions to Groq | Nothing goes online before somebody agrees |

## Never built, or taken out on purpose

| What | Why |
|---|---|
| Private windows sent online | Never. The operator's rule |
| Waits, required reasons, typing locks that nobody asked for | The operator objected to them. Do not add any |
| Suggestions from what was noticed | Last stage. First the understanding has to be right on real days |
| Notifications with praise or shame | Design laws L-2 and L-7 |
| LiteLLM | Its published package carried key-stealing code twice in 2026 (March, October), and only a small part of it is needed. A small switchboard of our own is planned |
| A language model on this laptop | Measured: 15 to 29 s for a question. Numbers in `PLAN.md`, stage 2 |

## Adding to this file

Whoever switches something off, or decides against something, writes here: what, who asked for it, why, and how to turn it back on.
