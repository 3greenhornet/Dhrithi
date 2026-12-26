# What Dhriti takes from ICE and Hari, and how it is changed to fit

Written 2026-12-25. ICE and Hari are the operator's own earlier projects. ICE investigates a software project over weeks: evidence, rival
explanations, doubts, questions. Hari is the idea of a mind with drives, rest and lasting interests. Dhriti follows a person's day.
**Built in Dhriti since the evening of 2026-12-25: the rival readings (`dhriti/readings.py`), the exam of section 2 (`scripts/check_readings.py`), the outcome ledger
(`dhriti/helped.py`), the rest after a question and the drop of a stale one (`trail.py`), and the never-again of a rejected pair (`trail.py`); the states are in the tables.**
Order of work: `PLAN.md`, stage 2b first.

Read in their code and plans for this file: `drives.py`, `consolidation_laws.py`, `hypothesis.py`, `falsification.py`, `predictions.py`, and the plans in the
[ICE repository](https://github.com/3greenhornet/ICE-Investigation-Continuity-Engine/tree/main/docs/plan) (`ECOSYSTEM_VISION.md`, `COLLABORATIVE_INTELLIGENCE_PLAN.md`).

## 1. Three things to know first

1. **Ideas are taken, not code.** ICE needs a database server and many model calls. Dhriti's core has no dependencies and shares about 100 free requests a day with ordinary use.
2. **ICE has not proven that these ideas help.** In its own comparison full ICE did not beat the model alone on five cases, which were too easy to show a difference; on three harder ones ICE alone was no better either. So each idea has to win a test here, or it goes.
3. **A project is not a person.** ICE may say "this goal contradicts that one" about software. Dhriti never says why somebody does something, and never gives a trait. Everything below is about *what a line of searches is about*, not about the person.

## 2. The living hypothesis: rival readings of a line (stage 2b)

The operator's idea of 2026-12-23: say in a sentence what the exploration seems to be about, compare each next step with it, rewrite it when it no longer fits.
Today the sentence exists (`thought.py`) and nothing uses it.

**How it would work, with an invented evening:**

| Step | Reading A: how Romans built | Reading B: choosing a floor for a kitchen | Shown |
|---|---|---|---|
| "roman roads layers" | for | neither | A, "maybe" |
| "roman concrete volcanic ash" | for | neither | A |
| "polished concrete floor cost" | neither | for | "not sure: A or B" |
| "polished concrete kitchen pros cons" | neither | for | B, grown out of A |
| "biryani recipe" | neither | neither | unchanged; the recipe waits or starts its own line |

**The rules, each with where it comes from:**

| Rule | From | Changed for Dhriti |
|---|---|---|
| Two or three rival readings, never one | ICE, competing hypotheses | At most three. The other readings `thought.py` already stores are the start |
| A step speaks for, against or for neither | ICE, supporting and contradicting evidence | "Against" is rare: a new search seldom disproves an old one. "Neither" is the normal answer and lowers nothing |
| One source is one witness | ICE, `lineage_capped_score` | The same search repeated, a page reloaded, five videos from one suggestion list: one voice. Without this a long evening of clicking proves anything |
| Thin evidence is pulled towards "not sure" | ICE and Hari, shrinking towards a prior | `sureness = (for - against) / (for + against + 2)`. One witness gives 0.33, four give 0.67. The 2 is a starting value, to be set on tuning days |
| Close readings are shown as "not sure" | Dhriti's own rule | Needs a clear lead, as `links.py` already does with `LEAD` |
| A reading that falls keeps its place in the history | ICE, versions never overwritten | In Dhriti now for sentences (versions) and links (table `was`) |
| A reading must be able to lose | ICE, falsification | Each reading names what would come next if it were right. If other things come instead, it sinks |
| Say beforehand, count afterwards | ICE, predictions with a Brier score | Kept inside, as an exam. Never shown as "you will" |
| A machine's guess is no evidence for itself | ICE, contribution contract | A sentence from Groq is never counted as a step. Clicks and the person's corrections stand above every reading |

**Where:** `dhriti/readings.py` between `links.py` and `thought.py` (2026-12-25). The laptop compares steps with readings (local model, no
request). Groq is asked only to *word* new readings, inside the 12 requests a day `thought.py` already has. Private windows: local comparison only, no sentence.

**Test:** `IDEAS.md` 7.2, run on invented people (`scripts/check_readings.py`): the real next step picked out of ten, 8 of 39 without the
readings, 16 of 39 with them (the weight between 0.2 and 1.0 makes little difference; 6 of the 39 were turns where no reading pointed).
**It won on invented people, so the strongest reading is shown on `/thoughts`, with "not sure" and the runner-up. It has to win on held-back
real days too before the pill is allowed to read from it; if it does not, this section is marked "tried, no use" and the showing goes.**

## 3. The other ideas

| Idea | What it does there | In Dhriti now | Version for Dhriti | Stage |
|---|---|---|---|---|
| Time of rest after speaking | ICE's background loop waits after acting | **built 2026-12-25** (`trail.py`, table `ask`): after one question about a stretch, none about it until something new happened | also for the readings' questions when they come | 2b |
| Rest as a real state | Hari: when nothing presses, say so and invent no work | partly: silence is the rule | `/now` says "nothing to work out" instead of looking idle or broken | 3 |
| Quiet round | Hari: consolidation while nothing else happens | no | once a day, idle and on mains power: waiting steps again, interests in two pieces, open readings | 4 |
| Similar things become a pattern | Hari: three similar memories make a pattern | partly: `interests.py` | three *independent* evenings, not three searches of one evening | 4 |
| Questions become an interest | Hari: five open curiosities over three sessions | partly: "followed", "deepening" | the number is a guess from another project; judged by whether the person recognises 8 of 10 interests | 4 |
| Leads that stay open | ICE: investigation threads with an age | parked thoughts only | a line that ended without an answer may be offered once when the subject returns. It is never called unfinished: many things are simply over | 4 |
| Questions that go stale are dropped | ICE: a question open for 14 days is closed | **built 2026-12-25**: a question never answered is read as passed over after two days; what it asked about keeps "not sure" | — | done |
| Never ask again what was answered | ICE: originality gate | **built 2026-12-25**: "Not it" is kept, and a rejected pair is never proposed again, not even after a restart, not in other words (`trail.py`, table `no`) | — | done |
| Curiosity where it's improving | Hari: gain times learning progress | no | which kind of unclear link is worth a Groq request: the kinds where earlier answers were confirmed. Not shown | 4 |
| Care | Hari: weight from the person's own goals, less when they dismiss what is raised | partly: `lesson()` | a kind of notice that is sent away three times retires (`VOICE.md`, rule 8) | 5 |
| Noticing what nobody asked | ICE: observer with changing viewpoints | no | one observation a day at most, only from numbers and links, for example "this came up on four evenings". No advice | 5 |
| Found, unsure, needs you | ICE: the briefing | partly: `/now`, `/noticed` | the evening page in these three parts, short | 3 |
| One ledger of what helped | ICE: outcome ledger | **built 2026-12-25** (`dhriti/helped.py`): sentences kept, not it or in the person's own words; questions answered or passed over; marks right or wrong — one line on `/thoughts` | — | done |
| One queue, one budget for models | ICE: ledger of model calls | proposed in `PLAN.md`, not yet agreed | as proposed there | before 2b |

## 4. What is not taken, and why

| Idea | Why not |
|---|---|
| Emotions, affect, a personality of its own (Hari) | Dhriti has a way of speaking, not an inner life. It must not claim one |
| A model of who the person is, or of the relationship (Hari) | No motives, no traits (`IDEAS.md` 2.4, 2.8) |
| A mind that never stops, with its own loop of thought (ICE runtime) | Costs battery and requests on a laptop. The quiet round once a day is the small version |
| Seven generators of questions | A project can take many questions. A person at work cannot: one a day at most |
| Debate between several models | The free allowance does not carry it, and three guesses are not evidence |
| PostgreSQL, vector index | `IDEAS.md` section 5: when it moves is written there |
| ICE as a program Dhriti depends on | Dhriti must work when nothing else runs |

## 4a. The hypothesis engine: rival explanations of a situation (built 2026-12-26)

The operator pointed twice at `ice/case_engine/induction.py`; the second
time the point was taken. What that file does is not "ask a model for an
explanation": it runs a **deterministic pipeline** — generate several
structured candidates, keep different directions alive with a
quality-diversity archive, critique them, order them — and new
explanations start at **low confidence (0.3)** because a story earns
belief through its predictions coming true, not through being plausible.

Dhriti's version is `dhriti/hypotheses.py`. The situation is the one a
detector tells one story about: **activity moved away from an open goal**.
Six candidate classes are always instantiated, from the operator's own
table, held apart:

| Class | What it says | relation x mechanism (its archive cell) |
|---|---|---|
| task_continuity | the activity IS the work under another name | on_task x deliberate_search |
| related_exploration | a deliberately chosen relevant side-line | adjacent x deliberate_search |
| intentional_leisure | a deliberate break, taken on purpose | intentional_alternative x deliberate_choice |
| recommendation_driven | a chain of offered links displaced the work | unrelated x recommendation_chain |
| context_interruption | interrupted; the person means to return | uncertain x interruption |
| observation_error | **Dhriti may be misreading this** (the contrarian: no intervention is warranted) | uncertain x measurement |

What is kept from ICE, and what changed:

| From ICE | Changed for Dhriti |
|---|---|
| The full candidate shape: statement, mechanism, supporting, contradicting, predictions, discriminating test, falsification, assumptions, provenance, descriptors | kept as-is; the grounding vocabulary (which words support which class) is small and written in the open, not inside a prompt |
| MAP-Elites-lite archive: best per (causal level x mechanism) cell | the cells are (relation to the stated intention x interaction mechanism); the contrarian keeps its own cell, so a confident story can never crowd out "I may be wrong" |
| Deterministic critique (unsupported assumptions, unexplained observations) | kept; recorded on the candidate, never acted on |
| Deterministic tournament ordering (coverage, support, testability) | kept, with the factor breakdown recorded (silent scoring is forbidden) |
| Low birth confidence, capped predictions | kept (0.3 at birth, one confirmed prediction +0.1, capped at 0.9, a falsification floors at 0.15 and marks the story) |
| LLM generation and LLM critique paths | **not taken**: the engine is fully deterministic and local — no model calls at all. An LLM path can come later behind the caching layer, on real evidence it earns its keep |
| Persisted hypotheses per case | one situation per (goal, day) in `hypotheses.json`, the same file convention as `patterns.json`; one source is one witness, so the same words from the same witness count once |
| Evidence grounded by local embeddings with token-overlap fallback | token overlap only — cheaper, inspectable, and the calibration lesson (generic support must not inflate confidence) is kept by refusing low-overlap links |

How it is wired today (all reasoning, no acting):

- The focus judge writes an observation whenever it records an off-focus
  verdict (`focus.py judge`): `off-focus: <title> (<kind>)` under the
  closest goal. Every judge call is one witness line; deduplicated.
- `POST /api/hypotheses` is the manual door; `GET /api/hypotheses` shows
  every situation with its leading story, its counts and the contrarian.
- **Nothing here blocks, hides or nags.** The engine supplies provisional
  explanations to a future decision mechanism that acts only inside the
  operator's authorised boundaries. This is the "several live stories,
  never one" answer to the false-positive disease of section 1's pass.
- Tests: `tests/test_hypotheses.py` — six rival stories always present,
  the contrarian never crowded out, support attaches to the right story,
  confidence born low and grown only by predictions, falsification floors
  and marks, scores never silent, two goals two situations.

## 5. Order, small steps

1. ~~One ledger of what helped~~ (built, `dhriti/helped.py`; the shared budget for models waits for the operator's yes).
2. ~~The exam: next step out of ten, without readings~~ (8 of 39 on invented people; `scripts/check_readings.py`).
3. ~~Readings on the laptop, compared only~~ (`dhriti/readings.py`; each new step speaks for, against or for neither).
4. ~~Exam again~~ (16 of 39 — better, so the strongest reading is shown on `/thoughts`, with "not sure" and the runner-up). On held-back real days it has to win again before the pill reads from it.
5. After a week of real days: the pill (`WORK_LEFT.md`, section 2; points 1 and 2 done 2026-12-25).
6. The quiet round, open leads and the rest with stages 4 and 5.
