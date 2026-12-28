# The third look — an audit from the one who builds here, and what it found

Written 2026-12-28, after the learning-is-real wave and the three builds of this
delivery (the sound that survives the page, commits as evidence, the replay
lab). The first two looks were outside reviews, checked in
`../evidence/AI_REVIEW_VERDICTS.md`. This one is different: it is written from
inside the code, and it is advice, not a decision — the rules of `IDEAS.md`
section 2 apply to everything here, and `PLAN.md` wins where the two differ.

Two kinds of content: findings (checked against the code as it stands, each with
its file), and designs for what is still open (each with what it costs and what
has to be true first). Nothing here was built on this look's own authority.

## 1. Findings — what a fresh reading of today's code shows

**The bell could have rung twice, and now cannot.** The moment the timer ends is
seen by two watchers: the worker's alarm (new, `dhriti_audio_bell`) and whichever
dashboard page notices first (`nav.js`, the old way). Both are right to exist —
the alarm covers "no page open", the page covers "no extension" — but together
they double the bell. The worker now holds an end-bell for 45 seconds
(`background.js` `audioPlay`), and a test ring is never held. Honest limit: a
service worker sleeps, and a sleeping worker forgets the 45 seconds; if the page
rings more than half a minute after the alarm woke it, two bells. Rare, named,
accepted.

**An exam is quiet — this was a judgement, and it is recorded here.** `STOP_ALL`
now clears the bell alarm and stops the noise with the daemon. The strict exam
promise ("nothing of Dhriti's intervenes") does not name sound; the reading taken
is the safe one: during an exam Dhriti makes no noise of its own. If the operator
wants their pomodoro to survive an exam, the mute beside the pill's countdown is
the one press that says so — mute off during an exam still rings.

**The study line knows the operator's subjects, not the world's.**
`my_day.py` `_STUDY_RE` is a hand-list — sql, java, dsa, leetcode, python,
compiler... A biology student's reading day falls to "curiosity" on the
deterministic line, and only the model (when it is allowed) would say learner.
This is honest for one person (every number here is about one person) and wrong
the day a second person arrives. The replay lab's `hope` is where this gap
belongs until the word list is learned from the person's own corrections rather
than written by hand.

**The pieces door keeps the Groq-only law by its first step.** `pieces.py`
`MODELS` begins with the trail's own model, and what it sends is the person's
searches and questions — the private path. The fallbacks after it are for the
day the first has used up its allowance; they are the same providers the trail
law already names as the separate, non-private door. Worth one look when a
second model is ever actually configured.

**The git evidence is honest about its own boundaries.** The day boundary is the
machine's timezone (git's own reading of "since midnight"); a commit pushed at
23:50 and dated 00:10 the next day belongs to the day its author wrote it, which
git records and this reads. Author names and addresses are never kept — the
commit's `Co-Authored-By` line is actor evidence because the commit itself says
so, and nothing more is inferred (`git_evidence.py`). What this cannot see: work
that never commits. A day of hard coding with no commit still shows only IDE
time — the story prompt says "what reached a finished state", and it must keep
meaning exactly that.

**The replay lab measures the local mind, and says so.** Its pieces engine uses
the invented world's fake vectors; its stories answers are fixtures (or the
operator's fresh recordings); its learning line runs offline, the deterministic
way. What it measures is what those layers actually do — placement, abstention,
validation, privacy, the learning line's answers. What it does not measure
without `--record` is the live model's judgement. This is not a hidden gap: the
lab's own README and output say which engine answered.

## 2. The two still-open designs, now with an exam to sit

The reviews' remaining two — the reasoning controller and persistent, evolving
stories — were not built in this delivery, on purpose. Both change the
detective's mind; the lab just built is the first instrument that can check a
changed mind against confirmed verdicts. Building either before the lab existed
would have been the old way: change the prompt, hope, ship. The order is now:
**design → lab scenario → then code**.

### The reasoning controller, concretely

What exists already, in pieces: deterministic placement first (same words, same
address, a page under its opener), meaning second (local vectors, a clear
margin), the model last and never twice. What is missing is the same discipline
on the *answer*: today the model returns one story, the validator drops what the
day cannot back, and that is all. The controller is the next three rules:

1. **Order of asking, written down and enforced**: placement → retrieval (the
   corpus, the encyclopedia) → the model, and the model is asked only for what
   the first two left waiting. Today the order exists in pieces; the stories
   path still asks the model about the whole day. The change is one function
   long: run the day's events through the resolver's rules first, hand the
   model only the remainder and the resolver's word (the prompt already carries
   the undertakings — the missing half is not sending what the rules already
   placed).
2. **Competing hypotheses, not one answer**: the model returns its best story
   *and the runner-up it considered*, each with the event ids it rests on. The
   validator already knows how to drop unbacked claims; a runner-up with
   stronger backing beats a favourite with weaker backing, and the day view can
   say "two stories fit this day; here is what would tell them apart" — an
   honest uncertainty shown, not hidden.
3. **Qualitative confidence only, until calibration exists**: `fact`, `strong`,
   `likely` are kept; invented percentages are refused the way incoherent pairs
   are refused today. A number without a calibration behind it is a costume.

Cost: a prompt change (needs `--record` on the marked scenarios, then the laws
re-checked), a validator extension, one lab scenario per rule. Needs first: the
operator's yes on prompt changes touching their own analysis.

### Persistent, evolving stories — the case file

Today a story is one day. The undertaking underneath it already crosses days
(pieces, with episodes). The smallest honest step is not a database rebuild — it
is to let a piece keep a *case file*: each day's story appended with its date
and its evidence count, contradictions named as contradictions ("yesterday this
was design discussion; today the commits say otherwise"), and the whole file
shown on the piece's card. The law already exists in the prompt — a story that
contradicts an undertaking needs stronger evidence — this only makes the
history visible instead of re-deciding it nightly. Cost: one table (`piece`,
`story_of` or similar), one page section, one lab scenario (the three-days-later
one, extended to check the file rather than one day's answer).

## 3. Native adapters — what the first one taught

The git adapter is the first, and its lesson is the shape: read only what the
tool itself records, keep the least that says the truth, be off unless named.
The next two in that shape:

- **Claude Code / Antigravity sessions**: the agent's own transcript files (on
  this laptop, local) read for *what was asked of the agent and what it claims
  it did*, joined to the day by time — actor evidence from the tool's own
  record, not from window titles. Needs the operator's paths, like
  `git_repos.txt`.
- **Test outcomes**: a run's own last line (`N passed, M failed`) from the
  project folder, so "verified" is a fact in the story instead of a word in a
  chat. Needs the same opt-in file.

## 4. Ambitions that fit, with their price said plainly

- **The operator's own days as gold.** The lab's scenarios are invented; the
  next gold is the operator confirming or correcting real connections (the
  pill's "It came from..." corrections already write these verdicts). Numbers
  only leave the laptop — the same rule as the observer labels. Cost: an export
  step and the operator's patience; worth it the day the lab's laws run on real
  days, not invented ones.
- **A second reader, for the exam.** The lab has one judge (the fixtures). A
  second reader — the model grading its own answers against the gold set, on
  the operator's machine, consent on — would catch the drift one judge cannot
  see. Cost: requests; worth it only after the operator has real gold to grade.
- **The study line that learns its subjects.** Not a longer hand-list: the
  corrections already teach (`read!`, `try!`), and the words of corrected
  threads can propose the subjects. Small, honest, and it removes the one
  place where "one person's tool" is written into a regex.
- **Weeks side by side with and without a part** stays where `WORK_LEFT.md` §11
  put it: only with the person's yes, and only after the parts are quiet and
  right.

## 5. What was deliberately not done

- No reasoning-controller code: the lab gates it (section 2).
- No persistent-story storage: its design walks past the operator first.
- No restyling of the pill: its open state is still a pile (`WORK_LEFT.md` §2
  point 7), and the sound chip added one small thing, not a reorganisation.
- Nothing here overrides `IDEAS.md` section 2. If the operator strikes an
  ambition above, it dies with its reason written here.

*Later the same night, the gate was walked through: both designs of section 2
are built, each behind its own lab scenario first (`resolver_word_is_not_asked_again`,
`the_stronger_story_wins`, `a_costume_is_refused`, `the_case_file` — the lab
holds 58 laws today). The order this document set is the order that was kept.
What stays open is the live-model half: `--record` on the marked scenarios, the
operator's consent and key, the fresh answers diffed against the gold.*
