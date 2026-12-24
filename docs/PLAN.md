# Plan: from recording to understanding

Read this first in a new session, then `CLAUDE.md` for the part you touch. State: 2026-12-24.
This file is public: nothing from anybody's record belongs in it.

## What Dhriti is for

It watches how a person moves from one thing to the next, helps them see it, and holds them to what
they chose. It is meant to understand, not to shame, praise or guess loudly. The operator tests it as
a customer and does not code: plain words, no menus of technical choices.

## Where it stands

| Part | State |
|---|---|
| Raw record: typed texts, clicks, pages, answers, time, scrolling, copied words, suggestions and titles on the screen | works, private windows included |
| Where an idea came from (`ideas.py`) | works; address bar suggestions of the browser cannot be seen |
| Paths by what is carried along (`paths.py`) | works; tried on one tested day and four ordinary days of history |
| Reasons | asked on `/record`, learned in `lessons.json`, one lesson so far |
| The observer (`steps.py`, `links.py`, `interests.py`, `observer.py`, page `/noticed`) | first version, started empty on 2026-12-24. On 119 unseen labelled steps: 89% right, 93% where it commits (best simple method 84%). Does not feed the trail or the pill yet |
| Testing mode (`mark_only`) | on: blocks are marks only |
| Trail, chats, goals, screen time | work; the trail still uses fixed subjects and its own links. Next: it reads from the observer (stage 3) |

## Rules that were learned the hard way

1. Read the real record first, without Dhriti's readings, and write an own reading. Ask where it is unclear. Then compare, name the kind of mistake, plan, fix.
2. Fix kinds of mistakes, not the example that showed one. Judge on varied samples and on days it has not seen.
3. A link between two steps needs evidence: a click, a word that stood on the screen, a shared name, a shared quality. Two things that merely fit a theory are not linked. A shared actor or composer is an ordinary bridge.
4. A reason is asked, never claimed.
5. Being bored, scrolling and clicking the next thing is normal. Not every step means something.
6. No locks, waits or required steps that were not asked for.
7. The record is temporary. No copies left behind, nothing of it in the repository, tests or commit messages, nothing private online.
8. Build in a git worktree, run the suite, merge, check that the running version is the new one.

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

**1. Repairs.** Small and certain.
  - automatic tests on GitHub green: install pytest there, then read what is still red
  - asking an AI to make something is asking; an open editor is "open"; add "handed over to an AI" and "unknown"
  - the old table with search text goes, and "Finish" is proven with a marked word in every file and copy
  - recording off for new installations; nothing changes for the operator
  - a table of what each source sees and does not see; README as it is today
Done when: tests green on Windows and Linux, the marked word is found nowhere, and a made-up day of asking without doing shows no "made".

**2. The running thought.** The operator's idea and the largest gap: 1 of 30 links that need knowledge.
  - the local model picks three possible origins (the right one is among them 29 of 30 times); clear cases stop there
  - only an open question goes to a reasoner, with those three and the sentence of their line. It proposes; code checks
  - reasoners compared on the same pairs: a local one of about 2.5 GB, and the online one within the present agreement. Private windows: local or none
  - each line has a sentence, the steps it rests on, up to two other explanations, and its versions
  - what fits nowhere waits and is looked at again; what an answer or page brought up counts only once the person takes it up
  - every call is noted: why, how long, whether it changed anything
Done when: on 30 new pairs at least 20 are found and at most 2 invented; the ordinary exam is not worse than 89%; the sentence helps to foretell the next step (`IDEAS.md` 7.2); no page waits for it.

**3. One mind, one tree.** Trail, pill and paths read from the observer; the old link logic is removed after a week side by side.
  The tree: five or six branches, each opens into its own, with time spent, "also from", what Dhriti thought before, and merge, split, correct.
Done when: a normal week without two parts saying different things, and the operator finds a branch from yesterday without help.

**4. Weeks.** Join interests kept in two pieces; repeated sequences; own rhythm; thinking at rest.
Done when: the person recognises 8 of their 10 largest interests, and none twice.

**5. The guide, last.** Silence, show, ask (one a day at most), suggest. One kind at a time, with a time of rest after each. Promises stay the only thing that holds.
Done when: over two weeks the person finds most of them worth it. If not: back to silence.

**6. Blocking again.** After going through the marks: which were right, which were not. Done when: a normal day has no wrong block and every block says why.

**7. The end of the teaching.** The operator presses "Finish the teaching" on `/record`. Remind them of the browsers' own history and of old AI conversations, which Dhriti cannot delete.

**8. Another person, from empty.** Before that: consent, store rules, a second look at everything that goes online.

Meanwhile the operator uses it normally. Blind reading stays the rule for every change: real days first, own reading, then compare.

## Known gaps

- Links that only knowledge of the world gives are not seen by the observer: 1 of 30 (`scripts/check_knowledge.py`), stage 2.
- Asking an AI to make something counts as making; so does an open editor or terminal (stage 1).
- What an address bar suggests, and what other programs than the browser show, is not seen.
- Pictures are known only by their words and tags.
- ChatGPT answers that take minutes and YouTube descriptions were fixed on 2026-12-24 and not yet seen on a real day.
- Long pages keep the last 200 titles that passed in one list and the earlier ones in another ("shown before", at most 400 in all).
- Ten test modules need `pytest`; `test_v070_part4` fails on a dash in its expected text.
