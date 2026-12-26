# Plan: from recording to understanding

Read this first in a new session, then `CLAUDE.md` for the part you touch. State: 2026-12-25.
This file is public: nothing from anybody's record belongs in it.
Everything still open in one list, and which file is current: `WORK_LEFT.md`. What is learned from ICE and Hari: `FROM_ICE_AND_HARI.md`.

## What Dhriti is for

It watches how a person moves from one thing to the next, helps them see it, and holds them to what
they chose. It is meant to understand, not to shame, praise or guess loudly. The operator tests it as
a customer and does not code: plain words, no menus of technical choices.

## Where it stands

| Part | State |
|---|---|
| Raw record: typed texts, clicks, pages, answers, time, scrolling, copied words, suggestions and titles on the screen | works, private windows included |
| Where an idea came from (`ideas.py`) | works; address bar suggestions of the browser cannot be seen |
| The observer (`steps.py`, `links.py`, `interests.py`, `observer.py`, page `/noticed`) | first version, started empty on 2026-12-24. On 119 unseen labelled steps: 89% right, 93% where it commits (best simple method 84%). Does not feed the trail or the pill yet |
| What someone was on (`pieces.py`, first on `/thoughts`) | built 2026-12-25. Held-back invented people: 98% belong together, 72% of what belongs together found; private windows (laptop only) 91% and 48%. Real days: one afternoon looked at |
| Where a piece of work stands (`stands.py`), what it compares with (`compares.py`), matters over weeks (`matters.py`), the week's notebook (`week_note.py`), the butler's draft (`butler.py`) | built 2026-12-25, on this laptop alone, no request. The ambitious stage (`WORK_LEFT.md` §11) in code; gates kept: nothing new is said anywhere until the operator keeps a wording or an exam wins |
| What is coming (`commitments.py`), the pattern notebook (`patterns.py`), the five questions before any word (`values.py`), the manners and the hours of parked thoughts (`butler.py`, `review.py`) | built 2026-12-26, pure counting, no request, gated the same way: nothing is said anywhere until the operator keeps a wording. Honest holes: nothing feeds `found` or the pattern notebook yet; the four levels of how sure are three shapes, not one |
| The false-positive hardening and the honest library (`docs/FALSE_POSITIVES.md`) | built 2026-12-26: the search banner claims only strong matches and says where an item lives; punctuation-only searches return nothing; a greeting abstains from the blocking judgement (the exact paths still decide); the ChatGPT chat-history sidebar is no longer a suppression surface; one video keeps many collection memberships (Liked, Watch Later, named playlists); the named playlists are imported (`sync_playlist.py --channel` once); the semantic index knows the sorter's subjects; hybrid RRF search and MMR picks; the home feed draws from every interest shelf plus the oldest item of each collection; the hypothesis engine keeps six rival explanations of an off-focus moment (`dhriti/hypotheses.py`, from ICE's induction.py). All under `tests/test_false_positives.py` and `tests/test_hypotheses.py`. Open: the real sync run on the operator's machine |
| The reading of a line (`readings.py`, on `/thoughts`) | built 2026-12-25: two or three rival readings, each new step speaks for, against or for neither, one source one witness, thin evidence pulled towards "not sure". The exam of invented people: the next step out of ten 16 of 39 with them, 8 without. Real days: not yet judged |
| The ledger of what helped (`helped.py`, one line on `/thoughts`) | built 2026-12-25: sentences kept or not it, questions answered or passed over, marks right or wrong, of the last week |
| Testing mode (`mark_only`) | on: blocks are marks only. Why, and how to turn blocking back on: `docs/SWITCHES.md` |
| AI chats (`talks.py`, `chats.py`) | rebuilt 2026-12-25: whole chats with their answers from the raw log, private ones too; one chat holds together in the observer. Checked on 10 older chats: chats about the same matter 2 of 3 groups, none invented. Weak: the laptop alone found none of 4 changes of subject; so one inside a private chat is mostly missed, since only the laptop may read it |
| Seeing it work (`works.py`, `/now`, popup, the mark on every page) and finding (`find.py`, `/find`) | since 2026-12-25; every background job reports, failures too. Tried with invented days by two critics and by hand, not yet on many real days |
| The pages: opening painting, five places, a tree of the day, a map of weeks, settings in six parts | redesigned 2026-12-25; every page opened and clicked through on invented days, night and paper, wide and narrow. Not yet used on real days; the pill and marks on web pages only got the new colours |
| New every day (`fresh.py`): painting, poem, sentence; one change on every open page (`onChange`) | built 2026-12-25; fetched for real, read and looked at once, tested with made-up answers. How good the picks are over weeks is not known |
| Sorting the saved videos (`video_facts.py`, `video_sort.py`) | rebuilt 2026-12-25: 162 of 172 unseen videos right, before about 45 of 100. The rows for a goal are not measured |
| Trail, goals, screen time | work; the trail still uses fixed subjects and its own links. Next: it reads from the observer (stage 3) |

## Rules that were learned the hard way

1. Read the real record first, without Dhriti's readings, and write an own reading. Ask where it is unclear. Then compare, name the kind of mistake, plan, fix.
2. Fix kinds of mistakes, not the example that showed one. Judge on varied samples and on days it has not seen.
3. A link between two steps needs evidence: a click, a word that stood on the screen, a shared name. Two things that merely fit a theory are not linked. A shared actor or composer is an ordinary bridge.
4. A motive is neither claimed nor offered: no buttons with reasons, no categories of feelings. What the operator explains in confidence is for understanding only.
5. Being bored, scrolling and clicking the next thing is normal. Not every step means something.
6. No locks, waits or required steps that were not asked for.
7. The record is temporary. No copies left behind, nothing of it in the repository, tests or commit messages, nothing private online.
8. Build in a git worktree, run the suite, merge, check that the running version is the new one.

9. A thing that works where nobody can see it counts as not done: it needs a place that shows it, a receipt after a button, and a plain reason when it fails. "Saved" is said only after it is saved.

## For the next AI

You are the designer, builder and tester here, not somebody who waits for orders. The operator tells you like a customer what is wrong or wished for.

1. Read this file, `docs/SWITCHES.md` (what is off and why), `docs/IDEAS.md` section 2 (what the operator decided), then `git log -15`.
2. If something looks broken or missing, look in `SWITCHES.md` first: it may be off on purpose. Do not "repair" a decision.
3. If you think a decision is wrong, say so with your reason and ask. Do not change it silently, and do not just agree either.
4. Test like somebody who uses it, also in a browser that was already open. Say what you did not test. "Works on one example" is not a result.
5. No easy praise and no agreeing to please: the operator noticed that AIs do it and does not want it. Say what is weak, then what works.
6. Say what is not done before what is. Plain, short words. List problems you notice without being asked.
7. Record as you go: numbers in this file, decisions in `IDEAS.md`, switches in `SWITCHES.md`, how the code works in `CLAUDE.md`. Then merge and push.

### Easily misread (2026-12-25)

| It looks like | What was agreed |
|---|---|
| `IDEAS.md` is a list of work to do | It is a memory, so that nothing has to be said twice. An idea or a pasted AI review is raw material, not an order. If it conflicts with something the operator said earlier, say so before building |
| Blocking is broken | Testing mode is on, on purpose. Only the operator ends it |
| `VOICE.md` can be switched on | A draft. The operator has not decided what popups look like or which lines stay. Proposed, not agreed: begin with two kinds (drifting from a goal, the ten minutes being over) |
| The operator's own lines may be translated, imitated or toned down | Used word for word or not at all; never in this repository |
| The butler should be stern because the operator talks sternly to themselves | The butler is firm, never shaming. "You asked me to" is as far as it goes |
| Blocking an AI answer means blocking the chat | One answer, one video, one page. Never the whole chat or site, and only what the person tied beforehand |
| Many subjects are a problem to be limited | No limit on subjects. Endless wandering is not good either: show the way taken and ask, do not cut it |
| An explanation of why somebody does something is a feature request | It is for your understanding. No button, category, guess, example or test of it |
| Drifting is known from one step | A film can lead to a car, and a new subject may only be new. Say "not sure" rather than invent a link |
| Groups with odd names, or steps left loose, need a special rule | Fix kinds of mistakes and measure on held-back samples (`check_pieces.py`). Loose is better than wrongly joined |
| Names given by hand can be tidied up | What the person corrected is never overwritten |
| Groq can read all of it again to be sure | Only what is new, once. The free allowance is shared with daily use |
| The record breaks privacy and should be cut down | It is scaffolding for teaching, all of it, until the operator presses "Finish the teaching". Then all of it goes |
| A new design may drop what does not fit | List what disappears and ask. Gestures, bubbles and other parts were lost that way once |
| "Modular monolith" was accepted | Only its rule: one owner for each store. No large rebuilding |
| "Yes" to one thing covers the next | It covers that thing. Do not ask again what was answered or passed over either |

**Still open, the operator decides:** the look of messages, the parts under "Without a page" in `SWITCHES.md`, when testing mode ends.

**Next, proposed on 2026-12-25 and not yet agreed:** one small switchboard for all online requests, with one shared daily budget and no question asked twice.
Built on 2026-12-25, without waiting for the switchboard: the one count and the diary of every request that leaves the laptop
(`dhriti/caching.py`; one row per request — part, model, size, time, answer, cache hit, whether the verdict changed — and Groq's own
remaining-count kept over a restart), the goal and safety checks' answers on disk by fingerprint, the chat readings sending only what
is new with a short state of the earlier reading, and a sentence weighed again against its real steps now and then. Still open, the
operator decides: the switchboard itself (which part may ask at all), several Groq models as one budget, and unclear links settled in
the same request as the sentence. After that stage 3.

## Stages

Rewritten 2026-12-24 after an outside review and a check of its claims. Every idea and its verdict: `docs/IDEAS.md`; section 2
there lists what the operator decided, which no review overrules. Details of the machine: `docs/UNDERSTANDING.md`.
Dhriti starts empty and learns by noticing. Each stage is used for real before the next one counts as done.

```mermaid
flowchart LR
  A[What happened<br/>record] --> B[Steps<br/>one list]
  B --> C[Three likely origins<br/>on the laptop]
  C -->|a click, or clear| E[Links]
  C -->|open question| D[Reasoner<br/>knows the world]
  D -->|a proposal| F[Check<br/>is it possible, is it proven]
  F --> E
  C -->|nothing fits| W[Waiting]
  W -->|later steps explain it| E
  E --> S[A sentence for each line<br/>with its versions]
  S --> C
  E --> I[Interests over weeks]
  S --> V[Tree, threads, pill]
  I --> V
  V --> G[Suggestions, last]
```

**1. Repairs.** Done 2026-12-25.
  - tests: `scripts/run_tests.py` runs both kinds; two files had never run and one failed unseen. GitHub runs them on three systems
  - asking an AI to make something is asking or handing over; "made" means only: in an editor, exercise or document
  - "Finish the teaching" proven with a marked word in every file and copy, also with a write-ahead log; it now stops all four recording switches
  - recording off for new installations; what each source sees and does not see is on `/record`; the popup says when recording is on

**2. The running thought.** The base and the sentence work since 2026-12-25, not yet judged on real days.
  - *Tried:* a language model of 2.5 GB on this laptop: 15 to 29 s for one question, 4.4 GB of memory, wrong on the first pair. One of 0.6 GB
    ranked causes worse than comparing meanings (12 against 18 of 23). Not used.
  - *Built instead:* `dhriti/knowledge.py`, an offline copy of the Simple English Wikipedia (160 MB, 0.1 s). It is asked only where the observer
    is not clear, and it can show its reason. Inside the observer 13 of 30 and 11 of 30 unseen pairs, before 1 and 2.
  - *Built:* a step that fits nowhere waits up to 6 h; a later one can place it (scenarios A, B, C are tests). What was thought before is kept (table `was`),
    also after a correction. An unsure step names its second likeliest origin. "Runs through it" names the words that recur in a line.
  - *Built:* `dhriti/thought.py`, a sentence for each line ("Seems to be ..."), by Groq 120b, at most 12 requests a day, from the person's own ordinary searches
    and questions only. With the steps it rests on, versions, "Not it" and own words that win. On 15 invented lines (`scripts/check_thoughts.py`): spoke on 11 of 11,
    silent on 4 of 4 traps; read strictly 8 good, 3 loose (it takes curiosity about a country for a planned trip). The prompt was changed once after seeing them.
  - *Open:* private windows get no sentence. The goal was 20 of 30. Most misses have no article in the simple edition; the full English one would need about 12 GB to download and
    several GB on disk (`ask`). Lines of earlier days as candidates without a shared name.
Done when: 20 of 30 unseen pairs, at most 2 invented; the ordinary exam not worse than 89% (is 90%); the sentence helps to foretell the next step (`IDEAS.md` 7.2).

**2b. The living hypothesis (the operator's own idea of 2026-12-23). Built on 2026-12-25; the exam of real days still stands before it.**
  - *Built:* `dhriti/readings.py` — the sentence and its others become two or three rival readings of a line, born with no witnesses
    (a sentence from Groq is no evidence for itself). Each new step of the line speaks for a reading, against it or for neither, compared on
    this laptop only; one source is one witness (the same words again, a run picked from one list); sureness is `(for - against) / (for + against + 2)`;
    close readings are "not sure"; a fallen reading keeps its place with its counts; the person's own words stand above and never fall.
    Shown on `/thoughts`: the strongest with its sureness and the runner-up. `dhriti/helped.py` — the ledger of what was said or guessed
    and what became of it. `trail.py` — once a question about a stretch of wandering was asked it stands, none until something new happened,
    and a link the person took away is never proposed again, not even after a restart (`no` table).
  - *The exam* (`scripts/check_readings.py`, invented people, no request): the real next step among nine from other people — 8 of 39 without
    the readings, 16 of 39 with them (6 of the 39 were turns where no reading pointed; the leading reading fit the real step on 28 of the
    other 33). It won, so the reading is shown. **Before the pill may read from it, the same exam has to be run on held-back real days;
    if it loses there, the showing goes and this is marked "tried, no use".**

**3. One mind, one tree.** Trail, pill and paths read from the observer; the old link logic is removed after a week side by side.
  The tree: five or six branches, each opens into its own, with time spent, "also from", what Dhriti thought before, and merge, split, correct.
Done when: a normal week without two parts saying different things, and the operator finds a branch from yesterday without help.

**4. Weeks.** Join interests kept in two pieces; repeated sequences; own rhythm; thinking at rest.
Done when: the person recognises 8 of their 10 largest interests, and none twice.

**5. The guide, last.** How it speaks: the manners are built (2026-12-26) — one manner for each situation, the familiar tone only by the person's choice, a wording kept or struck by name, how sure said in plain words (`butler.py`); what the wordings say is `VOICE.md`, a draft the operator has not gone through. First two kinds only: drifting from a goal, and the ten minutes being over. Silence, show, ask (one a day at most), suggest. One kind at a time, with a time of rest after each. Promises stay the only thing that holds.
Done when: over two weeks the person finds most of them worth it. If not: back to silence.

**6. Blocking again.** After going through the marks: which were right, which were not. Done when: a normal day has no wrong block and every block says why.

**7. The end of the teaching.** The operator presses "Finish the teaching" on `/record`. Remind them of the browsers' own history and of old AI conversations, which Dhriti cannot delete.

**8. Another person, from empty.** Before that: consent, store rules, a second look at everything that goes online.

Meanwhile the operator uses it normally. Blind reading stays the rule for every change: real days first, own reading, then compare.

## Known gaps

- Two pages tell the same day in two ways: `/trail` (old fixed subjects) and `/thoughts` (the observer). They become one with stage 3.
- `/find` finds words, not meanings. Since 2026-12-25 both kinds of parked things stand on `/parked`.

- Links that only knowledge of the world gives: 11 of 30 unseen pairs (`scripts/check_knowledge.py`), stage 2. On the operator's real days they were rare; whether they help there is not shown yet.
- An open editor counts as being in an editor, not as making; whether something came out of it is not seen.
- What an address bar suggests, and what other programs than the browser show, is not seen.
- Pictures are known only by their words and tags.
- ChatGPT answers that take minutes and YouTube descriptions were fixed on 2026-12-24 and not yet seen on a real day.
- Long pages keep the last 200 titles that passed in one list and the earlier ones in another ("shown before", at most 400 in all).
