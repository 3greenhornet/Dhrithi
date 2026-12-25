# What Dhriti takes from ICE and Hari, and how it is changed to fit

Written 2026-12-25. ICE and Hari are the operator's own earlier projects. ICE investigates a software project over weeks: evidence, rival
explanations, doubts, questions. Hari is the idea of a mind with drives, rest and lasting interests. Dhriti follows a person's day.
**Nothing in this file is built in Dhriti yet, except where the column "In Dhriti now" says so.** Order of work: `PLAN.md`, stage 2b first.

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

**Where:** a new `dhriti/readings.py` between `links.py` and `thought.py`. The laptop compares steps with readings (local model, no request). Groq is asked only to
*word* new readings, inside the 12 requests a day `thought.py` already has. Private windows: local comparison only, no sentence.

**Test:** `IDEAS.md` 7.2. Take the real next step and nine from other days. Is the real one picked more often with the readings than without? On invented people first, then on held-back days.
**If it does not win, it is decoration: it stays out of the pill and this section is marked "tried, no use".**

## 3. The other ideas

| Idea | What it does there | In Dhriti now | Version for Dhriti | Stage |
|---|---|---|---|---|
| Time of rest after speaking | ICE's background loop waits after acting | yes for notices (`nudge.py`: 90 minutes, 2 hours after "On purpose") | the same for questions about links: after one question, none about that line until something new happened | 2b |
| Rest as a real state | Hari: when nothing presses, say so and invent no work | partly: silence is the rule | `/now` says "nothing to work out" instead of looking idle or broken | 3 |
| Quiet round | Hari: consolidation while nothing else happens | no | once a day, idle and on mains power: waiting steps again, interests in two pieces, open readings | 4 |
| Similar things become a pattern | Hari: three similar memories make a pattern | partly: `interests.py` | three *independent* evenings, not three searches of one evening | 4 |
| Questions become an interest | Hari: five open curiosities over three sessions | partly: "followed", "deepening" | the number is a guess from another project; judged by whether the person recognises 8 of 10 interests | 4 |
| Leads that stay open | ICE: investigation threads with an age | parked thoughts only | a line that ended without an answer may be offered once when the subject returns. It is never called unfinished: many things are simply over | 4 |
| Questions that go stale are dropped | ICE: a question open for 14 days is closed | no | an unanswered question about a link disappears after two days; Dhriti then keeps "not sure" | 2b |
| Never ask again what was answered | ICE: originality gate | partly: "Not it" is kept | also for pairs: once "these do not belong together", never proposed again in other words | 2b |
| Curiosity where it is improving | Hari: gain times learning progress | no | which kind of unclear link is worth a Groq request: the kinds where earlier answers were confirmed. Not shown | 4 |
| Care | Hari: weight from the person's own goals, less when they dismiss what is raised | partly: `lesson()` | a kind of notice that is sent away three times retires (`VOICE.md`, rule 8) | 5 |
| Noticing what nobody asked | ICE: observer with changing viewpoints | no | one observation a day at most, only from numbers and links, for example "this came up on four evenings". No advice | 5 |
| Found, unsure, needs you | ICE: the briefing | partly: `/now`, `/noticed` | the evening page in these three parts, short | 3 |
| One ledger of what helped | ICE: outcome ledger | no: each part counts for itself | one table: what was said or guessed, and what the person did with it (right, wrong, ignored) | 2b |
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

## 5. Order, small steps

1. One ledger of what helped, and the shared budget for models (once the operator agrees to the budget).
2. The exam: next step out of ten, without readings. That is the number to beat.
3. Readings on the laptop, compared only, shown nowhere.
4. Exam again. Better: show the strongest one on `/thoughts`, with "not sure" and the runner-up. Not better: stop here and say so.
5. After a week of real days: the pill (`WORK_LEFT.md`, section 2).
6. The quiet round, open leads and the rest with stages 4 and 5.
