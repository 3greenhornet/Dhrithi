# The problems, told plainly — for interviews

Every story here is real and stands in the code: each names its file and the test
that holds the fix. Written for the operator's interviews, so each can be told in
under a minute: **what happened, what caused it, what fixed it, how it is proven,
what it taught.** Nothing here is dressed up; interviewers trust the plain version
more anyway. State: 2026-12-26. Sources: `CHANGELOG.md`, `docs/FALSE_POSITIVES.md`,
the code and tests named in each story.

---

## 1. The greeting that summoned a maths video
**What happened.** Searching "hello" made Dhriti announce: "You saved N related
items" — and the items included a Class 11 Maths video. A greeting was treated as
a topic, and weak matches were announced as strong ones.
**Cause.** The recall banner matched single words anywhere — including a word that
appeared only in a video's *description*. One weak word was enough to claim a
relation.
**Fix.** The banner now claims only what a *strong field* says: the title, the
channel, a subject the sorter learned, or the operator's own label. A
description-only match is a "maybe", shown only to a person who asks, never
announced. Punctuation-only and stop-word-only searches return nothing at all.
**Proof.** `tests/test_false_positives.py` holds all four reported cases, including
"hello" finding nothing. The gate: `vidura_semantic.py` / `vidura_corpus.py`,
the wording in `extension/search_escape.js`.
**Lesson.** A search feature that cannot say "this match is weak" will lie to the
user politely, every day. Grading the evidence mattered more than ranking it.

## 2. A greeting was judged, and 43 anchors were asked for nothing
**What happened.** Behind the scenes, "hello" was also sent to the explicit-content
judgement — with 43 seed-anchor calls attached — although a greeting has no
subject to judge.
**Fix.** A greeting gate at the top of the check: after the operator's own block
list and corrections decide (those still block even a greeting), everything fuzzy
abstains. One embed for the query alone; the seed anchors are not even asked.
**Proof.** `dhriti/intent.py`, regression tests in `tests/test_false_positives.py`.
**Lesson.** Deciding *not to run* a model is a feature. It cut cost and false
positives at the same time.

## 3. The sidebar that was not a feed
**What happened.** Dhriti suppressed the ChatGPT chat-history sidebar as if it
were an endless distraction feed. It was the operator's own past work.
**Fix.** The rule was removed — not made optional. The suggested-follow-ups rule
stays, because that one really is a feed.
**Proof.** `extension/suppress.js`; a test holds the removal.
**Lesson.** "Make it configurable" is often the coward's fix. When a rule is
wrong, wrong for everyone, delete it.

## 4. Watch Later ate the likes
**What happened.** Every liked video was labelled "Watch Later Queue" on its
recall card — and beneath the label, the origin column had been *rewritten*, so
the truth about where a video came from was gone.
**Cause.** The importer kept one origin field and overwrote it; the UI believed it.
**Fix.** One video, many collections: `Liked`, `Watch Later`, and each named
playlist became separate memberships of one item (new tables `collection` and
`item_collection`, with a first-run migration), and the origin is never rewritten
again.
**Proof.** `dhriti/vidura_corpus.py`; the old test that had *protected* the
destructive relabelling was changed together with the behaviour — the only test
changed for a behaviour change in this project, and it is documented as such.
**Lesson.** A test can enshrine a bug. When you fix a behaviour, audit its test;
and a data model that destroys provenance is worse than one that is merely wrong
on screen.

## 5. Paying twice, on every restart
**What happened.** Every boot, the goal check and safety check asked the model the
same questions about the same goals; a 20-message chat was re-sent whole when 6
messages were new.
**Fix.** Answers kept on disk by fingerprint — part, prompt version, model and
goals all in the key, so any change re-asks honestly. A chat sends only the new
messages plus a short state of the earlier reading: 7 sent instead of 26. One
diary of every request, one day-count that survives a restart and counts for all
parts, and the provider's own remaining-count kept from its headers.
**Proof.** `dhriti/caching.py`; `tests/test_caching.py`.
**Lesson.** Caching keyed on the right fingerprint is not an optimisation, it is
correctness for the wallet.

## 6. A guess and a click looked the same
**What happened.** The pill (the bar that follows your line of thought) drew a
solid arrow for "maybe came from X" — the same arrow as for a real click. Two
searches looked connected because they fell under one subject bucket.
**Fix.** Solid arrow only for a click or the operator's own correction; dotted for
a guess; no arrow at all when the link is not known — and "It came from ..." lets
the person choose the right origin themselves. The guess "New, or I do not see the
link" says exactly that.
**Proof.** `extension/focus_bar.js`; `dhriti/trail.py` carries the sureness of
every step; `tests/test_trail.py`.
**Lesson.** UI honesty is graded: what is known, what is guessed, what is
admitted unknown — and the unknown must be drawn as blank, not as fact.

## 7. Two programs on one port
**What happened.** On Windows, two processes can listen on the same port at once,
and requests land on either of them. After an update, the old daemon and the new
one could both "answer", inconsistently.
**Fix.** The bridge's `OnePort` server turns `allow_reuse_address` off on Windows
(`os.name != "nt"`), so the second binder fails loudly instead of silently sharing.
**Proof.** `dhriti/bridge.py`, the `OnePort` class with the date of the finding in
its comment.
**Lesson.** Platform quirks do not show up in unit tests; they show up on the one
operating system you deploy to. Read the platform documentation for every low-
level flag you set.

## 8. The mechanism behind the terminal
**What happened.** The off-switch existed as an HTTP route — reachable by terminal,
repo and a curl command. The operator's verdict: a mechanism that needs a terminal
and an AI to reach is no mechanism at all. The health line, likewise, showed a
button only when something was already broken.
**Fix.** "Stop Dhriti" in the popup's footer, two presses (a pocket catch cannot
stop the day's guard), using the daemon's own clean stop route — no new way down
invented. The healthy health line carries "Check again" so the repair is findable
before anything breaks.
**Proof.** `extension/popup.js`, `popup.html`; the manual rewritten from the code
(`USER_GUIDE.md`).
**Lesson.** Discoverability is part of correctness. The best-placed control is the
one that exists where the failure is noticed.

## 9. The program that died quietly
**What happened.** The operator opened the dashboard one day to: "Dhriti does not
answer. What stands on this page is from 02:19 PM..." — and could not find the
repair. The extension icon was never pinned, so it hid behind the browser's
puzzle-piece menu; the top-left "Dhriti" in the page was only the painting link.
The popup even said "Everything is working (14 things tested today)" — the day's
self-check — while the page told the right-now truth. Both were correct; the
operator could not know that.
**Cause.** The down-state message said *what* to press ("the Dhriti icon, then
Repair") but not *where the icon is*, and the browser had been asked to pin
nothing. The Repair button could have started the program by itself — through the
native messaging launcher — but only if that launcher was registered, which was a
terminal command nobody runs.
**Fix.** The banner now says the exact steps, including the puzzle piece and
pinning once. `Dhriti.bat` registers the launcher silently at every start (no
admin, idempotent), so Repair is self-sufficient. The dashboard's Settings page
gained a Help card that carries all of it: when Dhriti does not answer, restart,
stop, before an exam, the holds table. The manual answers the "where is the icon"
and "are they in sync" questions in plain words, and warns that closing the
console window of `Launch-Dhriti-App.bat` stops the program with it.
**Proof.** `dashboard/nav.js` (the banner), `dashboard/tester.html` + `settings.js`
(the card and its two-press stop), `Dhriti.bat`, `dhriti/native_host.py`
(the launcher, its auto-discovery of the extension id, its HKCU registration).
**Lesson.** A user in trouble reads nothing long — write the escape steps where
the trouble is shown, name the exact clicks, and make the repair path work without
a terminal on a clean install. Test the down-state, not only the happy path.

## 10. The exam trap
**What happened.** A final-year student must write proctored online assessments
where any popup, extension or background process can end the degree. Stopping the
daemon was not enough: the extension's own rules (the locked list, image search)
hold even while Dhriti is stopped, and the Windows guard re-applies its browser
policies every two minutes — a block could have returned in the middle of an exam.
**Fix.** Assessment mode, in three parts, one door: "Before an exam" in the popup
(two presses: clean stop, then the browser's own extensions page opened on
Dhriti's switch — the one step that cannot be done from inside the browser), and
`Exam-Mode.bat` / `Exam-Over.bat` in the folder for the whole of it — the guard's
task *disabled*, not merely stopped, its rules cleared through its own `-Clear`
(which touches nothing but Dhriti's entries), nothing deleted, the lock never
uninstalled. The manual says the honest word too: one practice run before the
first real exam.
**Proof.** `extension/popup.js`, `Exam-Mode.bat`, `Exam-Over.bat`,
`integrations/windows/exam-guard.ps1`; `tests/test_assessment_mode.py`.
**Lesson.** Model the adversary's clock: a stop that a background timer undoes in
two minutes is not a stop. And an emergency path that has never been rehearsed is
a rumour — say so in the manual.

## 11. Four hundred and eight files that were not changes
**What happened.** The first delivery diff said roughly 400 files differed between
GitHub and the zip. Panic-worthy — until the numbers said otherwise.
**Cause.** A Windows zip round-trip flipped the executable bit on hundreds of
files. Content: identical.
**Fix and proof.** Not hand-waved: every text file in that set shows 0 added and 0
removed, the binary files were compared blob by blob, and the whole delivery is
provable in one command — the patches replay GitHub main to the exact delivered
tree, byte for byte (`git rev-parse HEAD^{tree}` after `git am`). The manifest
documents the noise under its own heading.
**Proof.** `MANIFEST_OF_UNMERGED_WORK.md`, section 7; the replay recipe in
section 1.
**Lesson.** When a number looks catastrophic, compute before you react — and make
the proof a command anyone can run, not a claim anyone must trust.

## 12. LiteLLM, and the model that was too slow to matter
**What happened.** Two decisions about language models, both taken on evidence.
The LiteLLM package — the obvious integration — had published key-stealing code
twice in one year (March and October 2026). A local model on the laptop measured
15 to 29 seconds per question.
**Decisions.** LiteLLM is out; a small switchboard of our own instead. No local
model in the loop; the agreed online parts only, and nothing goes online before
somebody agrees.
**Proof.** `docs/SWITCHES.md` (both rows), `docs/PLAN.md` stage 2 (the
measurement).
**Lesson.** Supply-chain trust is a measured decision, and "it works on my
machine" loses to a stopwatch. Write the numbers down.

## 13. The exam that has not been taken
**What happened.** The rival readings of a line of thought were built and working
— and were shown nothing. Their exam score: next-step prediction, 8 of 39 without
readings, 16 of 39 with them, on invented people. The exam on held-back real days
has not run.
**Decision.** Nothing that waits for real days is let loose on real days. The 8
skipped tests in the suite are those waits, named and counted; the pill does not
read from the readings until the real exam passes.
**Proof.** `scripts/check_readings.py`; the skipped tests in
`python scripts/run_tests.py`; `docs/WORK_LEFT.md` section 3.
**Lesson.** The honest gap — "tested, but not yet on real data" — is a deliverable
too. Say it in the demo; interviewers remember the candidate who knew exactly what
was unproven.

---

*How to use this file: pick the two or three stories closest to the role. Every one
of them can be verified in the repository in under a minute — say that in the
interview, it is the strongest line in the set. The open problems are in
`docs/WORK_LEFT.md`; the design rules behind the fixes are in `docs/DESIGN_LAWS.md`.*
