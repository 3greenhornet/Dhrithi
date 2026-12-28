# What the outside reviews said, and what was true — checked line by line

Two outside analyses of the public `main` branch were given as raw information on
2026-12-28: a deep one about learning vs. competency vs. Audience and the
continuity architecture, and a shorter one about the same day's code. The brief
was: verify, correct, repair. This file records each claim, the verdict against
the code as it stood (`674f8e7`), and what became of it. State: 2026-12-28.

Verdicts: **TRUE** (held exactly), **PARTLY** (held with nuances), **FALSE**
(did not hold), and **MISSED** (true, and the review did not say it).

---

## Critical findings

| Claim | Verdict | Where it stood | What became of it |
|---|---|---|---|
| ProjectStories sends data online by default when an LLM env is configured; private/hidden filtering is not permission | TRUE | `dhriti/projects.py` `analyze_day(allow_online=True)`; the route defaulted `allow_online` to True with no payload; the classifier and four butler wordings did the same | One switch, `online_analysis` (Settings, **off** unless turned on), stands above all of them; local fallbacks take over at once; footers and the guide say the same thing |
| Story links are not validated against the actual evidence (event ids and app names shown as received) | TRUE | `dhriti/projects.py`: the model's `parsed` went straight into the response | `_validate()` checks every id, app and ruled-out entry against the day's own records; a story with no real chapter is not told, and the count of the dropped is said |

## High findings

| Claim | Verdict | Where it stood | What became of it |
|---|---|---|---|
| The IDE workspace parser exists but is not wired into story evidence; a hard-coded `dhriti-repo` path hint stands in | TRUE | `extract_project_from_title()` unused by `gather_day_evidence()` | The parser now feeds the collector: workspaces, minutes and the active file come from the titles the screen already saw; the path hint is one input, not the truth |
| A goal linked to a thread makes it competency before the classifier is asked; the kind can be rewritten to `read` | TRUE | `dhriti/my_day.py`: `elif t["goal"]: bucket, ai_source = "competency", "goal"`, and a forced `kind = READ` | Both removed. A goal (or a belief) establishes relevance, never skill: goal-linked study is **learner**; an attempt under a chosen goal is competency; the person's corrected word stands above all |
| The classifier cache identity omits correction examples, so a new lesson can coexist with a stale cached answer | TRUE | `dhriti/classifier.py`: cache key had ids/title/path/snips/goals only | Corrections (and beliefs) are part of the question's identity; a new lesson or conviction reconsiders old cached answers |
| Model output validation is too permissive (bucket and kind checked separately; `bool("false")` reads as true) | TRUE | `dhriti/classifier.py` `_validate()` | Coherent pairs only (`competency` needs `try`/`hand`; studying is `learner`; the pair is refused whole, not half-corrected); a string `goal_match` is parsed, never bool()-trusted |
| Beliefs exist but never reach the classification | TRUE | `dhriti/beliefs.py` `active()` was called by nothing in the classification path | Active beliefs go into the packet and the cache key |
| The collector keeps the earliest 40 events, losing the evening, and reduces apps to daily totals | TRUE | `items[:40]` after `ORDER BY at ASC` | Events are ranked by project relevance, then shown in time order; apps stay as totals by design (a day's shape), but IDE time is now parsed into workspaces and sessions |
| The story collector is limited to one day; no persistent identity | TRUE | `gather_day_evidence(day)` | Still one day per story — but the stories now read what the resolver (`pieces.py`) decided, and pieces carry cross-day identity and episodes; persistent evolving stories are written down as open work |
| Actor and result evidence are missing (who changed a file, whether work was verified) | TRUE | Nothing reads Git, commits or test outcomes | Still open, deliberately: the native adapter (Antigravity/Claude Code hooks, Git, tests) is the next layer, specified in `docs/plans/WORK_LEFT.md` |

## Medium findings

| Claim | Verdict | Where it stood | What became of it |
|---|---|---|---|
| Short curiosity threads vanish from the day's view (threshold `count>=2 or secs>=120`; one sentence for the rest) | TRUE | `dashboard/day.js` `big()`; `MyDay.loose()` still favours longer know threads | Every one-off lookup now keeps its own line, its own time and its own correction. `loose()` is unchanged on purpose: packing single-step lookups would be noise, and `loose()` is about the parked list, not the view |
| Today's footer promises local-only while the classifier can go multi-provider with video metadata | TRUE | `dashboard/day.html` named Groq only, said "never video titles" while `yt_meta` existed | Both footers now say the whole truth and name the switch that owns it |
| The timer pill appends the countdown to the goal text, so it can hide behind the truncation | TRUE | `extension/focus_bar.js`: `${baseLbl} · ${tTxt}` in one ellipsised element | The countdown has its own fixed chip with tabular digits; the goal truncates alone |
| `timer.js` posts state without awaiting confirmation | PARTLY | Fire-and-forget by design (the page may close) | `keepalive: true` on the send, so the last update survives the page closing mid-send; the pill still polls every 10 s |
| Ambient sound stops when the timer page is left (Web Audio dies with the document) | TRUE | `dashboard/audio_synth.js` lives in the timer page | **Still true, and said so.** The fix is an extension-owned offscreen audio document; the design is written down in `WORK_LEFT.md` rather than half-shipped |
| The prompt rehearses one project's story (the Telugu `dha` example) | TRUE | `dhriti/projects.py` prompt | Replaced with neutral instructions for any project; the prompt also names where its evidence must come from |

## Where the reviews were wrong or imprecise

- **"Trail links ask Groq and no one else" was reported as violated by `OPENROUTER_API_KEY`
  appearing in `dhriti/llm.py`.** Wrong in the narrow reading: `trail_links.py`
  calls only the Groq-only `call_json()`; the multi-provider chain below it is a
  separate door for non-private inputs, named as such in its own docstring. The
  *intent* — the person's texts never take the OpenRouter path — held in the code.
  The test now pins the intent exactly where it lives (the trail path), not the
  whole file.
- **The reviews reported the exam and stop buttons as present and working.** They
  were present and *dead*: `popup.js` sent `STOP_ALL` and `RESUME_ALL`, and no
  handler existed anywhere — "Stopped. Lifted 0 rules" meant nothing was lifted,
  and the daemon ran on through an exam. Neither review caught it; the suite's
  own stale test pointed the wrong way. Found while verifying their claims;
  repaired and pinned end to end.
- **"The classifier can include video metadata" — true, and the footer already
  contradicted itself about it; but the metadata comes from the local Vidura
  library, not from online video pages.** The new footer says where it comes from.
- **"Pieces is only halfway there"** — true as stated, and it was promoted, not
  replaced: `pieces.py` is now the continuity model the stories consult, with
  episodes (periods of work) told apart from undertakings (the continuing thing).
  `pipeline.py` and `evidence_layer.py` are untouched, as the review advised.

## What the reviews proposed and this delivery adopted

- **Learner as a first-class role** instead of forcing everything into
  Performer/Audience: adopted, with the evidence-gated competency and the three
  honest corrections (Practised, Studied, Curiosity).
- **The three measures apart** — learning investment, practice, what the practice
  rested on: adopted on Today.
- **One continuity model** — the stories read the resolver instead of re-deciding:
  adopted (undertakings in evidence, a law about contradicting them in the prompt).
- **Episodes vs. undertakings** — a gap of quiet hours closes an episode, the
  undertaking goes on: adopted in the day view.
- **Reasoning controller / replay lab / native adapters / persistent evolving
  stories**: designed and written down in `docs/plans/WORK_LEFT.md` — deliberate
  next work, not silently skipped.

The pages and the guide were changed together with the code, so nothing below
says one thing while the code does another.
