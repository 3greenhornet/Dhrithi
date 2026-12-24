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
| Trail, chats, goals, screen time | work; the trail still uses fixed subjects and its own links. Next: it reads from the observer (`UNDERSTANDING.md` 6, G) |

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

Stages 2 to 4 in detail, with formulas, measures and order of work: `docs/UNDERSTANDING.md`. The aim is how people
move between ideas, for any person, not a profile of one.
Dhriti itself starts empty, like a new butler, and learns by noticing. Reading histories is for designing and testing only.

**1. Stable (now).** No new features. The operator uses it normally for two or three days.
Done when: the self-check is clean, `missed()` stays at 0, and a reading of one full day finds no kind of thing that was on the screen and is not in the record.

**2. Blind reading.** On the operator's word: read those days with `scripts/read_record.py --words --ideas`, without `--readings` and without `paths`. Write down the paths, what is carried, and what is only passing time. Then compare with `/record` > Paths.
Done when: there is a table of the two readings and the operator has corrected both.

**3. Correct the method.** Group the differences into kinds. Known candidates:
  - a quality that only the person knows (no page says it): let the answer to a path add it to the thing
  - names that link two things through a third (actor, composer, maker): use `facts`
  - boredom: many short looks without a shared name or quality should be called that, not a path
  - words of `QUALITIES` in other languages
Done when: the measures in `UNDERSTANDING.md` section 5 are met on days not used for tuning (200 steps, not 10), replayed from empty, and wrong reasons are never stated as facts.

**4. Put it to use.** The trail and the pill speak of paths instead of subjects: at most one short question a day, only for a path that is clear. Goals are compared with what is carried, not with the subject alone.
Done when: a week passes in which the operator finds the questions worth answering.

**5. Blocking again.** Turn the testing mode off, after going through the marks: which were right, which were not. Explicit checks use the local model in private windows.
Done when: a normal day has no wrong block and every block says why.

**6. The end of the teaching.** The operator presses "Finish the teaching" on `/record`. The raw record, chats and trail go, the lessons stay. Remind them of the browsers' own history and of old AI conversations, which Dhriti cannot delete.

## Known gaps

- The copied browser history often lacks where a video was opened from: `opener_visit` is not read (step A).
- What an address bar suggests, and what other programs than the browser show, is not seen.
- Pictures are known only by their words and tags.
- ChatGPT answers that take minutes and YouTube descriptions were fixed on 2026-12-24 and not yet seen on a real day.
- Long pages keep the last 200 titles that passed in one list and the earlier ones in another ("shown before", at most 400 in all).
- Ten test modules need `pytest`; `test_v070_part4` fails on a dash in its expected text.
