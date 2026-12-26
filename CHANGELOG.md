# Changelog

Every version below is reproducible: the repository carries the full
test suite, and each release line states the decision-register rows
(`docs/DECISIONS_PROPOSED.md`) it implements. Formats follow the
project's own rules — facts and dates, no spin.

## Unreleased — 2026-12-26, latest — when Dhriti does not answer, the way out is written where the trouble is

> The operator opened the dashboard to "Dhriti does not answer… from 02:19 PM" and could
> not find the repair: the extension icon was never pinned, so it hid behind the
> puzzle piece; the message never said where the icon is; and the launcher that lets
> Repair start the program itself was a terminal command nobody runs. Behind it the
> harder question: does everything have a button somewhere a person can find, or must
> he discover each gap by hand, one broken day at a time?

- **The banner says the exact steps** (`dashboard/nav.js`): the puzzle piece is named,
  pinning is named, Repair's real power is named (it starts the program by itself),
  `Dhriti.bat` is the no-browser way, and the page says it keeps asking and nothing
  is lost.
- **`Dhriti.bat` registers the launcher silently** (it now runs
  `python -m dhriti.native_host --install` before starting): no admin, idempotent,
  finds the extension id in every Brave/Chrome/Edge profile, refreshes its paths at
  every start. From a clean install, the browser's Repair button is self-sufficient.
- **The dashboard carries the controls in its own Help card** (`dashboard/tester.html`,
  `dashboard/settings.js`): When Dhriti does not answer (the steps, in order), Start it
  again, Stop Dhriti entirely (new, two presses like the popup's, with the honest note
  that this page goes with the program), and before-an-exam plus the holds, pointing
  at the manual. Nothing that matters is reachable only through the popup.
- **The manual answers the questions he actually asked** (`USER_GUIDE.md`): where the
  icon is (and the puzzle piece), what Repair really does, what the banner means, why
  the popup can say "Everything is working (14 things tested today)" while a page says
  it does not answer (the day's self-check against the right-now check — both true,
  both about the same program), the warning that closing `Launch-Dhriti-App.bat`'s
  console window stops Dhriti with it, and two new FAQ entries.
- **The problems, told plainly — for interviews** (`docs/INTERVIEW_STORIES.md`, new):
  thirteen real stories — what happened, the cause, the fix, the test that holds it,
  the lesson — from the greeting that summoned a maths video to the four hundred and
  eight files that were not changes. Each can be verified in the repository in under a
  minute, which is the strongest line in an interview.
- Tests: `tests/test_when_it_does_not_answer.py` pins the banner's steps, the Help
  card, the launcher registration, the manual's answers, and the interview document.

## Unreleased — 2026-12-26, latest — assessment mode, and every hold with its button

> The operator is a final-year student: an online assessment can demand a laptop
> with no popups, no extensions and nothing running in the background — one of
> those found running can end the degree. And behind it the harder question: if a
> hold ever lands on him wrongly, where is the button? Both answered in the open.

- **"Before an exam", in the popup's footer** (`extension/popup.js`,
  `extension/popup.html`): two presses, like Stop; the first only asks again. The
  second stops the background program the clean way (`/api/daemon/stop`, the
  existing route — no new way down invented) and opens the browser's own extensions
  page on Dhriti. That page is the point: the one step that cannot be done from
  inside the browser is the extension itself — its rules (the locked list, image
  search) hold even while Dhriti is stopped, because that is their purpose, and
  only its own switch ends them. When the Windows lock is installed, the line says
  so and names `Exam-Mode.bat`.
- **`Exam-Mode.bat` and `Exam-Over.bat`, in the project folder** (the pattern of
  `Dhriti.bat` and `Kill-Dhriti.bat`): the complete way, no browser needed.
  Exam-Mode stops the background program cleanly first, force-stops anything left,
  and pauses the Windows lock — its task is **disabled**, not merely stopped,
  because it re-applies every two minutes — and takes its rules out of the
  browsers with the guard's own `-Clear`, which touches nothing but Dhriti's
  entries. The research hosts block, when it was applied, is lifted the same way.
  Exam-Over brings everything back: the task enabled and started (its rules return
  within two minutes), then `Dhriti.bat`. Nothing is deleted by any of it — no
  data, no settings, no lists — and the lock is never uninstalled.
- **`integrations/windows/exam-guard.ps1`**: the Windows part, self-elevating the
  way `install-guard.ps1` is, and asking nothing when there is nothing to do (no
  lock installed, or already back on).
- **The table of every hold, in the manual** (`USER_GUIDE.md`): every thing that
  can hold — marks, blocking, the locked list (with the honest 24-hour tail in the
  Windows part), timed sites, the three knots of a promise, the sealed day, pause,
  the Windows lock — each with how long it holds and where its button is, so that
  a hold never needs a terminal, the repo and an AI to find its way out. Two new
  FAQ entries: the online assessment; something holds and no button is in sight.
  The honest word is in there too: exam mode has not yet been tried in a real
  proctored exam — one practice run before the first real one.
- Tests: `tests/test_assessment_mode.py` pins the surfaces (the two bats, the
  guard script's disable-not-stop, the popup's flow, the manual's sections).

## Unreleased — 2026-12-26, later — the off-switch in the open, and the operator's manual

> The operator asked where the repair button and the kill switch had gone, and said
> plainly what a thing is worth that works where nobody can find it: a mechanism that
> needs a terminal, a repo and an AI to reach is no mechanism at all. Two answers in
> the popup, one manual in the open. 1041 tests unchanged and green.

- **The health line always carries its button** (`extension/popup.js`): "Everything
  is working" said nothing more, so the repair was findable only when something was
  already broken. Now the healthy line carries **Check again** (reconnect, reload
  everything — the repair, in the open), as the broken lines carry **Repair**.
  Nothing else in the checks changed.
- **Stop Dhriti, in the popup footer** (`extension/popup.js`, `extension/popup.html`):
  two presses, so a pocket catch cannot stop the day's guard; the first press only
  asks again for four seconds. The stop is the daemon's own clean route
  (`/api/daemon/stop`, the bridge's `_handle_shutdown`, which ends the daemon and
  the sidecar together) — no new way down is invented, and `Dhriti.bat` starts it
  again. `Kill-Dhriti.bat` stays for when no browser is open.
- **The operator's manual, rewritten** (`USER_GUIDE.md`): the old guide still
  described the first version (a welcome letter, a sync button under a Settings
  gear that is not there, a memory quiz that is not there, an "encrypted" database
  that never was). It is now the whole manual of what exists today: start, stop
  and repair first; the pill's arrows and origins; the popup piece by piece; every
  page of the five places with what it is and what to do there; parking held for a
  goal and its windows; the library and the named playlists; what goes online and
  only after agreement; fifteen questions answered plainly; and the honest list of
  what is not there yet. Every fact in it was checked against the code, not the old
  guide.

## Unreleased — 2026-12-26, night — false positives put right, and the library that keeps what each list meant

> The operator hit the interrupting disease in the field: a search for
> "hello" claimed a saved Class 11 Maths video; the ChatGPT chat-history
> sidebar was outlined as something Dhriti "would have blocked"; liked
> videos were labelled "Watch Later Queue"; the operator's own named
> playlists were not imported at all. The law of this pass: Dhriti earns
> the right to interrupt before it gets more ways to interrupt. 29 new
> tests; 1041 pass in all. Full detail: `docs/FALSE_POSITIVES.md`.

- **The banner tells the truth or stays silent** (`dhriti/vidura_corpus.py`,
  `extension/search_escape.js`, `extension/background.js`): the automatic
  banner claims an item only when a meaningful query word appears in a
  strong field — the title, the channel, a subject the sorter learned, or
  the operator's own label. A word found only in a description ("hello
  students" in a Maths lecture) is a maybe, shown to a person who asks and
  marked as such, never announced. The wording became "You saved N related
  items", with the collection in brackets and a "+N more" expander.
  Punctuation-only and stop-word-only searches ("!!") return nothing —
  never "the newest saved items" again.
- **A greeting is not a subject** (`dhriti/intent.py`): after the block
  list and the operator's own earlier corrections decide, a pure greeting
  or filler ("hello", "hey there hello") returns allow with "nothing to
  judge" — one embed for the query alone; the meaning model's anchors and
  the online referee are never asked. A listed word or a correction still
  blocks a greeting if the operator says so.
- **The chat history is the operator's own work** (`extension/suppress.js`):
  the `ai-sidebar-history` rule is removed, not made optional — a
  conversation history is not a recommendation feed. The suggested
  follow-ups rule stays. A test holds the removal.
- **One video, many collections** (`dhriti/vidura_corpus.py`): liking to
  appreciate, saving to return, and placing in a named playlist are three
  different facts about one video. New `collection`/`item_collection`
  tables keep every membership; the origin column is never rewritten again
  (the relabelling that destroyed Watch Later memberships is gone); the
  first run migrates the old source column into the first membership. The
  recall card, the Library, the banner and the search all say where an
  item lives; the Library's From filter filters by collection.
- **The operator's own playlists, imported** (`sync_playlist.py`): each
  named playlist arrives as its own collection (Music, Entertainment,
  …) through the channel's playlists tab; the account's channel is
  learned from the Liked dump or taught once with `--channel @handle`;
  `--playlist`, `--playlists-only`, `--no-playlists` cover the rest.
- **The index knows what the sorter learned** (`dhriti/vidura_semantic.py`):
  subjects, shelves and the secondary shelf join the embedded text (a
  text hash re-embeds only on change); hybrid search fuses lexical,
  structured and meaning rankings by Reciprocal Rank Fusion (from the
  operator's ICE project), and works without the sidecar too; greedy MMR
  keeps the feed's picks different from each other without buying
  irrelevance. The Vidura home search and the dashboard use it.
- **The home feed is the whole person's library** (`dhriti/vidura_home.py`,
  `dashboard/vidura_home.js`): Picked from your interests — a section per
  shelf with unstarted material, art and music and entertainment, not only
  the study ones, each chosen by MMR and a stable daily rotation; and
  Worth returning to — the oldest unstarted item of each collection,
  round-robin, so the relaxation video buried under two hundred newer
  likes is found without scrolling. Every card shows its collections.
- **Rival explanations of an off-focus moment** (`dhriti/hypotheses.py`,
  from ICE's `case_engine/induction.py`; `docs/FROM_ICE_AND_HARI.md` §4a):
  six live stories about activity moving away from a goal — work under
  another name, a chosen side-line, a deliberate break, a recommendation
  chain, an interruption, and the contrarian "Dhriti may be misreading
  this", which its own archive cell keeps alive. Fully deterministic, no
  model calls; confidence born at 0.3 and earned only through predictions
  coming true; a falsification floors and marks a story. The focus judge
  writes observations; `/api/hypotheses` reads them. Nothing here blocks,
  hides or nags.
- **A latent bug found on the way** (`dhriti/vidura_home.py`,
  `dhriti/vidura_corpus.py`): the channel-line parse captured to the end
  of the line, so a channel parsed as "Sri Sir. hello students, welcome
  back" — wrong channels on cards, and description words leaking into
  the strong fields. The channel now ends at its first period.

## Unreleased — 2026-12-26, evening — what is coming, the patterns under the days, and the manners of saying it

> The rest of the butler's promises (`docs/WORK_LEFT.md` §11): a coming matter
> held as one commitment, not six reminders; the pattern notebook that keeps
> what happened, what it may mean and what may be done about it three apart;
> the five questions asked before any word is said; the manners — one for each
> situation, the familiar tone only where the person chose it; and a parked
> thought given an hour of its own waits for that hour. 57 new tests; 1012
> pass in all. Everything on this laptop, pure counting, no request — the
> weighing never asks a model anything.

- **What is coming** (`dhriti/commitments.py`): a commitment is one larger
  matter — "the technical interview on Friday" — with its day and under it
  the areas that want preparing, each with the words that count as working
  on it. It is never invented: `found` reads the person's own sentence
  ("i have my interview on friday, must prepare") and proposes, with the
  day named in it; only `keep` promises, and only promised ones are ever
  spoken about. A sentence that speaks of the matter as over ("my test was
  on friday") proposes nothing. Time counts only where the words meet the
  area with depth — two of its own subjects, or the one it was named by —
  so two hours of java memes are not core java revision; and an area is
  done only by the person's word, never by minutes crossing a line. Each
  day proposes one or two areas at most, the most important first, then
  the one that has heard "later" the longest; the rest are named as kept
  for tomorrow, not dropped. "Later" is counted, not felt: an area hears it
  when the day's choice stood above it in the person's own order, and that
  count is what firms the butler's word. Nothing is said while the days
  are roomy (one area a day is the quiet plan), a notice comes at most
  once a day, and the card says the whole matter: days left, areas, hours,
  laters, today's chosen.
- **The pattern notebook** (`dhriti/patterns.py`): what happened, what it
  may mean, and what may be done about it are three different things and
  never blur. Six kinds of repeats — topics, sequences, interruptions,
  unfinished matters, intention-conflicts, changing patterns — each its
  own page; new behaviour gets its own page, never forced into an old one.
  A reading is a maybe with its counts, never a diagnosis or a label;
  under three times it carries "it may be chance" by law; the person may
  strike a page and it is never said again, observations kept. Nothing
  repeats itself into permission: only a promise the person tied grants an
  act, and the grant is shown in their own words. The detective's question
  — what do these have in common — answers with the shared words in the
  order they were first seen. And the leaving-soon sequence (work begun,
  left for a known leaving-place within a quarter hour, not come back) is
  counted as what happened, never explained as why.
- **The five questions before any word** (`dhriti/values.py`): relevance,
  urgency, continuity, consequence, availability — each answerable without
  guessing, weighed before the butler says or does anything about an
  incoming thing. The ladder is silence-first: free time stays free; what
  the person tied is held; a near day warns against the unrelated; what
  serves or continues needs no word; a wandering chain earns the carnival
  line at four steps ("the carnival does not close; this one can be kept
  for the evening"); a half-done matter is offered back, not forced; what
  can wait without loss is written down; the unclear is asked once, not
  guessed; and nothing standing out is silence — not every step means
  something. Every verdict carries its reason in plain words and its
  manner; no motives, no shaming. The numbers come from the caller —
  this file only weighs and words.
- **The manners** (`dhriti/butler.py`): one manner for each situation —
  polite and quiet for a reminder, serious and attentive for a near day,
  firm and familiar for a thing that has heard "later" too often,
  consultative when two things could take the day, acknowledging when an
  area is settled, respectful and unobtrusive in free time, decisive and
  explanatory for a promise the person tied ("I only hold the knot you
  tied"), the carnival for the wandering chain. The familiar, almost
  cheeky tone ("Shall we postpone it yet again?") is used only where the
  person chose it, and the wording of any situation can be kept or struck
  by name — a struck one is never said again. How sure Dhriti is, is said
  in plain words: "the evidence is thin", "it may be chance", "I am
  fairly sure".
- **An hour of its own** (`dhriti/review.py`): a parked thought may be
  given the hour it belongs to — "21:00" does not come back before nine,
  "evening" waits for the calm hour, "" keeps the old behaviour and comes
  with the goal's finish. A thought given to the evening stays on the
  list, not disposed; its hour decides, not the finish alone.

## Unreleased — 2026-12-26 — the butler keeps what it stopped, and brings it back

> The parking promises of `docs/WORK_LEFT.md` §4 and §11: a thought stopped
> while a goal stands open is written down in the same moment, held for that
> goal, and comes back once, together, when the goal is finished — or in the
> evening, whichever comes first. A goal carried on the list for days is
> asked about once. The pill can say where a step came from, not only deny
> where it did not come from. And the map carries a note in plain words on
> where the thread was lost. 17 new tests; everything local, no request.

- **Held for the goal** (`dhriti/review.py`, `dhriti/my_day.py`): parking
  gains `held_for` and `returned_at`. A thought parked from the pill, the
  cover prompt or the popup while a goal is open is held for that goal
  (the first on today's list); when the goal is finished, the pill shows
  the branches packed meanwhile *and* the written-down thoughts that
  waited, each returned exactly once. They stay on the Parked page until
  the person disposes of them — returning is not deciding. The Parked
  page says what each thought waits for.
- **Written down in the same moment it is stopped**
  (`extension/focus_bar.js`): the cover on a stopped search or video gains
  "Write it down for later" next to Go back / more minutes / Make it a
  goal — the stopped thing is captured with one key, and the card says
  when it comes back.
- **A goal put off, asked about once** (`dhriti/focus.py`): a goal carried
  on the list for four days or more is offered back once — "Keep it" ends
  the asking for that goal, "Take it off" also removes it, "Not now"
  keeps it quiet for a week. The pill asks in plain words, once per page,
  never in a private window.
- **Where the thread was lost** (`dhriti/drift_note.py`, on `/map`): for
  each day of the week that had a goal, the lines that led away from it —
  where they went, how often, around which hour, and whether goal work
  came back after them. Recorded data only, every entry names its day,
  exploring on purpose is not counted, and a day without goals says
  nothing. Under "The week in plain words".
- **Choosing the right origin** (`extension/focus_bar.js`): next to "…
  did not come from there", the opened pill now offers "It came from …"
  with the last few steps as choices — the correction is no longer only a
  denial. The ask after several jumps adds the honest constancy: "None of
  it goes away tonight." (a line for the `VOICE.md` pass).

## Unreleased — 2026-12-25 — the ambitious stage, built ahead of its gates

> Section 11 of `docs/WORK_LEFT.md` — what turns Dhriti from a
> recorder into a butler and guide — built whole in code, every part
> gated so that nothing changes what the operator sees until it earns
> its place or they choose. 35 new tests across five files; 938 pass
> in all. All of it works on this laptop alone: no request, no word of
> the record leaves the machine for any of it.

- **It understands work, not only lines of thought**
  (`dhriti/stands.py`): every piece of work knows where it stands —
  idea, reading, comparing, decided, being made, tried — each state
  with the step that shows it, never a bare claim. How the idea became
  something: first seen, what fed it (the steps outside the piece it
  grew from), what came out. Going round in circles as counts only,
  never a motive: the same question again (the same words), comparing
  after deciding, one more lesson without trying. A piece with no
  step for three weeks is said to be quiet; done and left are the
  person's words — the stand can be set by hand on the card, and
  their word is never overwritten. On `/thoughts`, under each piece.
- **It compares** (`dhriti/compares.py`): a piece that starts again
  is told what came of the one like it before — its stand, the step
  that decided it, whether anything came out — matched by meaning on
  this laptop or by name, never across the private wall. And every
  AI answer is held against its question, private chats included:
  whether it merely agrees (its opening words), is shown or only
  claimed (code, steps, numbers), seems to have answered (content
  words shared with the question — a weak sign, said only as
  "seems"). On `/thoughts` ("Started before") and under each answer
  on `/chats`.
- **What the person says matters, against what the days contain, week
  by week** (`dhriti/matters.py`): each goal with the pieces near it
  in meaning, the hours each took over four weeks, and the stand the
  work reached; a goal with nothing near it is said as that. On the
  goals page, under the goals themselves.
- **A notebook for the week in plain words** (`dhriti/week_note.py`):
  what grew (steps, hours, where it stands), what came back after
  quiet days, what waits half-done, and how sure the readings are.
  On the weeks page, no judgement in it.
- **The butler, drafted** (`dhriti/butler.py`): it knows the week and
  says it in three wordings — each to keep or strike, a struck one
  never said again — and the form of address is the person's own
  choice, never guessed. Said nowhere else until a wording is kept:
  this is where `VOICE.md` gets gone through, one click each, on
  `/now`.
## Unreleased — 2026-12-25 — never paying twice, and one diary of what was asked

> The caching block of `docs/WORK_LEFT.md`, section 3, built whole:
> what was only listed as open on the morning of 2026-12-25 stands in
> the code by the evening. 12 new tests (`tests/test_caching.py`), the
> deletion test teaches the new doors; 903 pass in all.

- **Answers on disk, by fingerprint** (`dhriti/caching.py`): the goal
  check and the safety check no longer keep their answers only in
  memory. Part, prompt version, model and what the answer depends on
  (today's goals, the checked text) all make the fingerprint; change
  one and the old answer never fits. Pruned after 30 days, never in
  the daily copy, wiped by "Finish the teaching" — a reason the model
  gave can quote the words it was asked about (`tests/test_deletion.py`).
- **One diary of every request** (`dhriti/caching.py`, `Requests`): one
  row per request that leaves the laptop — which part asked (trail
  links, chat readings, sentences, grouping, goal checks, safety
  checks, video sorting), which model, how large, how long, whether it
  answered, whether it came from the cache and whether the answer
  changed the verdict. Counts only, no words of the person; it survives
  a restart, keeps 90 days, and outlives "Finish the teaching" for
  that reason. Groq's own remaining-count from its response headers is
  kept on disk too, so a restart does not forget the day's budget
  (`trail_links.left_today`; before, the first request after a restart
  had no idea what was left).
- **The page `/thoughts` says what was asked**: one line — the day's
  requests by part, how many were answered without asking again, and
  what the large model's allowance still has (`helped.asking`).
- **A longer chat sends only what is new** (`chats.py`): what arrived
  since the last online reading, the last message of the three lines
  it grew out of, and the earlier reading's lines as a short state.
  The answer may re-judge the older messages the state named, so a
  correction still holds (`tests/test_chats.py` keeps proving it). On
  a 20-message chat with 6 new ones: 7 messages sent instead of 26.
- **A sentence is weighed against the real steps now and then**
  (`thought.py`): after six hours, a line with three newer steps is
  sent again without its own earlier sentence — the steps alone must
  carry it — at most one a request and once a day a line, so a
  sentence cannot become a summary of summaries.

## Unreleased — 2026-12-25 — the living hypothesis, stage 2b

> The operator's idea of 2026-12-23, built after the plan's own order:
> the ledger first, then the exam without readings, then the readings,
> then the exam again. The numbers are from invented people; the exam
> of held-back real days still stands before the pill may read from
> any of it (`docs/FROM_ICE_AND_HARI.md`, section 5).

- **Rival readings of a line** (`dhriti/readings.py`): the sentence of
  a line and its others become two or three rival readings. Every new
  step of the line speaks for a reading, against it (rare) or for
  neither, compared on the laptop only. One source is one witness; thin
  evidence is pulled towards "not sure" (`(for - against) / (for +
  against + 2)`); a fallen reading keeps its place; the person's own
  words never fall. A reading never overrides a click or a correction,
  and a sentence from Groq is no evidence for itself.
- **The exam of the readings** (`scripts/check_readings.py`, invented
  people, nothing asked online): the real next step picked out of ten —
  8 of 39 without the readings, 16 of 39 with them. It won, so
  `/thoughts` shows the strongest reading with its sureness, "not
  sure" and the runner-up.
- **The ledger of what helped** (`dhriti/helped.py`): one line on
  `/thoughts` — sentences kept, not it or in the person's own words,
  questions answered or passed over, marks right or wrong, of the last
  week. Reads only; counts only.
- **The pill stops claiming what it does not know** (`focus_bar.js`):
  a jump now says "New, or I do not see the link." instead of "Not
  connected to …" (WORK_LEFT 2.1), and the arrows carry the evidence:
  solid for a click or the person's correction, dotted for a guess, no
  arrow when unknown (WORK_LEFT 2.2; `trail.py` sends the `sure` of
  every step in the path).
- **One question, once** (`trail.py`, table `ask`): after the pill
  asked about a stretch of wandering, none about that stretch until
  something new happened; a question never answered is read as passed
  over after two days.
- **A rejected link stays rejected** (`trail.py`, table `no`): a link
  the person took away is never proposed again, not even after a
  restart, not in other words.
- Tests: 877 → 899, all green; `scripts/lint_surfaces.py` clean.

## v0.7.0 — 2026-11-15 — the mirror, the ladder, and the rituals

> The addendum specification's Parts 3 and 4, built in full. Nothing
> from its scope is deferred: every mechanism exists, and every
> scope-widening one is off by default (the gates and shadow
> computations ARE the build). The addendum self-dated as "completes
> v0.6.0"; v0.6.0 had already shipped Parts 1+2 of the base spec, so
> this ships as v0.7.0 (D-073).

### Part 3 — everything discussed, built

- The saved-content mirror (§3.1): schema v6 (content_source,
  content_item, progress, reentry, label, search_escape, fsrs_shadow
  tables), the MirrorAdapter (third adapter role), YouTube OAuth +
  PKCE ingestion with quota accounting, keyword + optional ML-service
  classification, age-based ranking, one-per-day surfacing with
  recall-before-reveal, dismiss/abandon-with-reason/open-requires-
  re-entry/complete-at-0.9, intensity degradation and restore, aging,
  the record block in the aftermath, the curation_choice question
  (gated on surfaced items). Default OFF (D-074).
- The life mirror (§3.2): declared alternatives (declare/list/log/
  remove), the week block with the two numbers, the life_untouched
  conditional question, the digest line.
- Declared device-use bounds (§3.3): evening navigations × stated
  weight vs the declared bound — measurement, not verdict.
- The search-escape detector (§3.4): Google/Brave/DuckDuckGo/Bing/
  YouTube query extraction, joined to the unopened pile, week
  summary, `dhriti search-escape`.
- Re-save detector (§3.5), abandonment ritual with typed reasons
  (§3.6), declared re-entry with cold outcomes (§3.7),
  progress-not-opened (§3.8), the count on the wall (§3.9 — a plain
  line, absent when zero, D-078).
- The confrontation file (§3.10): generated by `dhriti digest
  --confrontation`, never sent (D-080).
- The break-glass friction ladder (§3.11, D-075): earned escalation
  baseline→text→communication→physical over 30-day windows, prose
  reasons (min 20 words, keysmash refused), long-text round trip,
  hashed single-use expiring OTP, hashed barcodes, human approval,
  the emergency path exempt; month summary + the tier line in the
  aftermath (§4.19).
- Existing stack integration (§3.12): `dhriti stack
  probe/status/integrate/import-brave`, Unhook delegation conflict
  resolution, Cold Turkey residual narrowing, NextDNS log polling
  (dns_blocked, observation not enforcement), honest unsupported-
  syntax reporting.
- Kael mechanisms (§3.13): the 30-question reflection bank (draw off
  by default, one per week deterministic), emergency contacts (max
  three, on the wall at break-glass), the 20-minute ritual shortcut
  (`--quick`: yesterday's contract, diff shown, confirmed).
- Operator toolkit completion (§3.14): `anchor --offsite` (refuses
  paths inside the home), selector-staleness aggregation in health
  (clock-based window), additive `reclassify`, `policy replay`
  (reports changed decisions, applies nothing), mirror quota/OAuth
  in health.
- Specimen 002 + conversation mining (§3.15, D-076): the P-11..P-22
  taxonomy with stage-1 rule lists, `analysis/conversation_mining.py
  --patterns` (distribution, transition network, top variants,
  user-probe named patterns), the specimen coded from the documented
  analysis with provenance stated; specimen-001 output byte-identical.
- The semantic topic-lock (§3.16): law L-9 stated (DESIGN_LAWS.md),
  hybrid similarity (lexical topic-coverage + disclosed local
  hashing embedding, D-077), pre-send hold / post-generation hide,
  park-and-continue, typed pivots, ai_prompt_diverged /
  ai_response_diverged / curiosity_topic_parked / ai_pivot_declared
  events. semantic_mode_enabled OFF (L-6 applies to the exception).
- FSRS (§3.17): the v4 equations (retrievability, difficulty,
  stability-after-recall with bounds), shadow computation from day
  30, the fsrs_shadow table + weekly event, gate 3 (6 months, 100
  items with 3+ events, correlation/top-choice-differs checks) with
  a cold `dhriti gate open fsrs` — production ranking stays off.

### Part 4 — the rituals

- Witness Protocol (§4.1) + One True Thing (§4.6): the witness
  sentence leads the digest; the single highest-signal fact follows
  the deterministic rule (unanswered passes > breaks > incomplete
  sessions > mirror drifts).
- Compost Ritual (§4.2): the quarterly letting-go over aged mirror
  items, aged parked items, unsealed contracts; letting-go notes or
  skip; counts recorded. Unknown ids count neither way.
- Absence Test (§4.3): one system-off day per month, declared cold;
  the daemon refuses sessions that day (absence_test_active).
- Physical Register (§4.4): one sentence about the body at the
  ritual; the aftermath shows it; correlations wait for the weeks.
- Broken Contract Ceremony (§4.5): the paragraph goes to
  broken_contracts.md; the ledger keeps only the date and word count.
- Meta-Commitment (§4.7): off by default; when on, config changes
  mid-bootcamp are refused and routed to the three-choice
  meta-review (correction lifts, avoidance refuses, unclear defers
  24h).
- Quiet Hour (§4.8): one hour per week, no enforcement, no
  observation, no mirror; observed marker, no log required.
- Debrief (§4.9): one optional sentence after every session finish.
- 6-Month Letter (§4.10) and Voice Archive (§4.11, typed form).
- 90-Day Archive (§4.13): the quarter's contracts, sessions, breaks,
  reviews, dispositions, mirror actions in one document.
- Confession AI (§4.14): the bounded two-turn echo before a break,
  offered when enabled, never forced; the ledger keeps the fact.
- Five Aftermath Views (§4.15): Wall / Mirror / Conversation
  Boundary / Evidence Record / Experiment, each naming its coverage
  gaps; flat order preserved behind `aftermath_views.five_views`.
- Health Honesty Boundaries (§4.16), Complexity Budget in the ritual
  and the aftermath (§4.17), Preservation as Identity Revision
  (§4.18: get_history_of_field + the over-time block).
- User-Probe Named Patterns (§4.20) in the conversation mining
  output.
- Dhriti Lite (§4.21, D-079): three fields, one session, one
  evidence, one aftermath; while a lite day is open the CLI runs
  nothing else.
- Phase 0a/0b split (§4.22): docs/ROADMAP.md restructured;
  docs/DOCUMENTATION_LOG.md opened with the Part 7 audit (8
  divergences named, each fixed or decided).

### Tests

- Suite: 195 → 346, all green (the addendum's Part 4 target was
  ~450 against a 234 base that included extension-side tests the
  rebuild never had; the honest count is recorded here, as v0.5.0
  and v0.6.0 did with theirs).
- New files: test_mirror.py (32), test_v070_part3a.py (21),
  test_v070_part3b.py (43), test_conversation_mining_patterns.py
  (15), test_v070_part4.py (38); the wall-silence and wall-count
  laws in test_design_laws.py.
- scripts/lint_surfaces.py clean; the golden-day demo runs clean.

## v0.6.0 — 2026-11-09 — the restoration and resurfacing batch

> Rebuilt this session from the v0.3.0 bundle after the sandbox
> recycle; this is the version the uploaded v0.6.0 specification
> (Parts 1 and 2) was written against, applied in full.

### Fixes (Part 1)
- Bug A: health probes the bridge over HTTP with the real token — a
  CLI process no longer reports a healthy daemon as DEGRADED
- Bug B: identity_line removed from Vidura (unsolvable card); the
  identity statement leads the day report; vidura ingest records
  vidura_identity_not_spaced; migration v4
- Bug C: --date on seal no longer silently overrides the file's date
- Bug D: evidence resolves against contract.workspace_dir (validated
  absolute at seal), else the dhriti home — never CWD
- Doc D-1, D-2: mooted honestly — the v0.5.0 rebuild wrote
  docs/VIDURA.md §3 to match the code (the pseudocode and the
  SM-2-variant note are the corrected forms); the behavior tests
  (first-review = 1 day, second review < 6 days) hold

### Restorations (Part 1)
- D-030 group: five-field main-belief validation, exchange block in
  the aftermath, the ritual asks all five
- Review questions: the base's six restored + v0.5.0's three kept +
  declared_thinking (mechanism 4) = ten fixed; leisure_honored and
  curation_choice conditionals
- Emergency threshold line in the digest (3 in 7 days)
- Heartbeat prune guard persisted across daemon restarts (§9.1)
- Config drift in health compares against the daemon's recorded
  fingerprint (§9.2) — the dead self-comparison is gone
- The demo exercises health, backup, vidura, journal, parking

### Additions (Part 2)
- Parking lot resurfacing: four kinds, sparks, evening surfacing at
  the earned-evening moment, age-based review surfacing,
  approved-to-contract (pre-seal only), flood/graveyard anti-drift,
  break-glass linkage --from-parking-lot (D-067)
- Mechanism 2: contract_revised (file-hash comparison at seal + the
  draft revise service path)
- Mechanism 4: declared_unknowns + the declared_thinking question
- Mechanism 5: research pass grace period, default 120s (D-069)
- Mechanism 10: research-to-application ratio per session, >2:1
  flagged as a fact (D-070)
- D-065..D-072 recorded in docs/DECISIONS_PROPOSED.md (D-071/D-072
  are the spec's own ambiguity rows, opened per its rule)

### Tests
- Suite: 151 -> 195, all green (target per the spec was ~284 for the
  original v0.5.0 base; the rebuild's honest count is recorded)

## v0.5.0 — 2026-11-09 — the surface rebuild + Vidura

> Rebuilt 2026-11-09 from the v0.3.0 bundle after the sandbox recycle;
> same scope as the original v0.5.0. This version is the base the
> v0.6.0 specification was written against.

### Changed — the surface rebuild
- CLI: every command now takes (args, ctx); `Context` is the one wired
  bundle (home + config + db + services), built the same way in tests
- Contract schema: identity_statement / contract_line /
  main_belief {label} / targets [{label, evidence{class,...}}];
  `seal(day, payload)`, `for_day`, `payload_of`, `validate` (raises)
- Sessions: `create(day, contract)`, `finish(id, state, targets_met)`;
  contract_id on the session row
- Break-glass: `initiate(session)` -> id, `confirm(id, reason,
  session_finish, parked_item_id)`; the service records the
  break_glass_confirmed event itself
- Research pass -> the topic-locked pass: open(session, question,
  minutes), return_pass(answer), active_sources(), hard expiry
- Parking lot: columns renamed (source / disposed_at / note)
- Ledger.record kwarg: `observed=` (the column stays observed_payload)
- Aftermath: rebuilt around `_common_blocks`; day_report/week_report
  take a date string and return {markdown, html, md}
- Day targets: a target is met by ACCEPTED evidence of its declared
  class (command/path matched when named)

### Added
- dhriti/vidura.py — the SM-2-variant spaced-review scheduler
  (docs/VIDURA.md); identity_line items ingested (the Bug B mistake,
  removed in v0.6.0)
- dhriti/migrations.py — lazy, additive, backup-first; schema v1 -> v3
- Bridge: ephemeral port support + port_bound; /status carries "day"
- Daemon: heartbeat pruning (48h, once per day, per-instance guard)
- Commands: contract write/seal, evidence file/machine/manual,
  research open/return, vidura ingest/due/review, parking list

### Tests
- Suite: 128 -> 151, all green (the v0.5.0 target in the wild was
  234; the rebuild's honest count is recorded here)

## v0.4.0 — 2026-11-09 — the stabilization and operator batch

> Rebuilt 2026-11-09 from the v0.3.0 bundle (upload/dhrithi.md) after
> the working tree was lost to a sandbox recycle. Same scope as the
> original v0.4.0: Phase 0 (the eight audit bugs) + the operator QoL
> toolkit, part one.

### Fixed — Phase 0 (the eight audit bugs)
- Bug 1: week report crashed on evidence (grouped COUNT lost
  class/kind); `_week_data` now groups in Python, renderers show counts
- Bug 2: the seven test files missing `import unittest` (and the
  sys.path bootstrap for standalone runs)
- Bug 3: `make_daemon` left stale service handles on the closed db;
  every handle is now reassigned
- Bug 4: bootcamp `evidence_summary` counted all history; filtered to
  the bootcamp's own window
- Bug 5: a second concurrent ACTIVE session was allowed; refused now
- Bug 6: suppress.js promised `surface_rule_stale` and never emitted
  it; stale selectors are now reported (60s no-match, once per load)
- Bug 7: builder clause vs allowlist — the allowlist wins, recorded as
  `builder_clause_overridden_by_allowlist` (L-6 note added)
- Bug 8: the WAL-quarantine test passed trivially; strengthened to
  require quarantine-or-removal

### Added — operator QoL toolkit (part one)
- `dhriti health` — one screen, exit code 0 only when OK
- `dhriti explain` — trace an event/id/chain to its ledger rows
- `dhriti backup [--dest]` — manifest + sha256 + chain verify before
  and after (dhriti/backup.py)
- `dhriti journal add|list|export` — separate sqlite, the ledger
  records only the fact (dhriti/journal.py)
- `dhriti config validate|show|get|set` — cold-state set refuses while
  the daemon holds the lock
- `scripts/lint_surfaces.py` — L-1 affordance lint + L-2/L-7 phrase
  lint + version-pin check on the extension surfaces
- `scripts/pre-commit` — full suite + surface lint
- `.github/workflows/tests.yml` — ubuntu/windows/macos × 3.11/3.12
- `tests/test_golden_day.py` — the demo must run clean as a subprocess

### Tests
- Suite: 116 → 128, all green (exact count at ship)

## v0.3.0 — 2026-11-03 — the behavioral-reference batch

**The question this release answers:** *"did you consider the
procrastination attempt as a behavioral reference for understanding
the user's behaviours?"* The v0.2.1 re-audit answered it honestly
(yes structurally, no behaviorally) and proposed D-046..D-052. This
release implements all seven rows — the specimen's own vocabulary,
mechanisms and laws — while keeping every scope-widening switch
default-OFF (law L-6: cold-state consent).

### Added — mechanisms (Specimen 001, in the subject's words)

- **D-046 — the stage ratio.** His own metric (the subject's own estimate), computed deterministically: audience share of
  observed navigation, whole-day, printed in the aftermath next to his
  endorsed band (20–30% audience). Counts, not minutes; no verdict —
  the reader computes the distance (law L-2). New module
  `dhriti/stage_ratio.py`; aftermath "Stage ratio" block; digest
  stage-ratio line; standalone per-day measure in `analysis/measures.py`.
- **D-047 — declared leisure.** `dhriti declare leisure --activity
  "..." --minutes 45`: one-way, typed, bounded (1..240), session-free.
  A label, never a permission — it unblocks nothing. The aftermath
  shows **declared rest** next to **drift** (undeclared consumption)
  side by side; the cold review gains a conditional seventh question
  (`leisure_honored`), asked only when a declaration exists for the
  day. New module `dhriti/leisure.py`, new `leisure_declaration`
  table, new `leisure_declared` ledger event.
- **D-048 — evening observation (default OFF).** Enforcement ends at
  `window_end` and always will; observation previously ended with it —
  the evening hole is where and when the founding specimen happened.
  With `observation_evening.enabled` (a cold-state consent under the
  `surveillance_comfort` question), category observation continues to
  `day_end` (config `observation_evening.day_end`, default 23:59):
  observation adapters keep polling, an `evening_observation_active`
  marker is recorded once per day, and the aftermath's consumption
  facts now cover the **whole local day** with a window/evening split.
  Counts only (D-014 absolute).
- **D-049 — the earned evening (default OFF).** The specimen's own
  protocol, generalized from the builder clause: "no video, no
  explanation, no philosophical question to an AI, until one practice
  problem is compiled or 25 minutes are spent coding." With
  `earned_evening.enabled`, on a closed day whose targets were NOT
  met, the configured consumption categories stay blocked after
  `window_end` **until day_end** — bounded, never indefinite (D-018).
  Days that met their targets release to an open evening: consumption
  is earned by evidence, not by the clock. The bridge serves the
  earned-evening policy (contract line only, per the Wall Principle),
  `earned_evening_applied` is logged once per day, and break-glass
  remains the honest exit.

### Added — laws (docs/DESIGN_LAWS.md, new)

- **L-2 shame-safety (D-052)** — the whole law, not the partial
  convention: no generated praise, no shame, no comparative framing
  (streaks/percentiles/ranks), errors are first-class proof, identity
  lines are the user's own words only.
- **L-3 configuration immutability (D-050)** — config/profile edits
  are cold-state acts. The daemon fingerprints what it loaded;
  a config/profile file that changes on disk **while it runs** is
  recorded as `config_drift_detected` (telemetry DEGRADED) and is
  never hot-loaded. The fingerprint ships in `daemon_started`.
- L-1 (Wall Principle), L-4 (structure-aware, content-blind),
  L-5 (bounded release), L-6 (cold-state consent for scope changes)
  are stated alongside, each naming its test.

### Added — tests (82 → 116, all green)

- `tests/test_stage_ratio.py` — classification, band math,
  whole-day window/evening split, MISSING ≠ on-stage, drift split,
  aftermath + digest blocks.
- `tests/test_leisure.py` — declaration validation and bounds,
  label-not-permission event wording, note never enters the chain,
  aftermath declared-rest-vs-drift block, conditional question.
- `tests/test_earned_evening.py` — default-off, unmet-targets
  blocking (google.com stays reachable, contract line only,
  bounded `expires_at`), once-per-day event, met-targets earn an
  open evening, day_end ceiling, evening observation markers and
  whole-day facts.
- `tests/test_design_laws.py` — the laws' teeth: every extension
  surface and generated report is linted against the forbidden
  praise/shame/comparison phrase list; the wall page may not contain
  links, buttons, or forms; no `chrome.notifications`; config drift
  recorded once, never applied.

### Changed

- `dhriti/aftermath.py` — consumption facts cover the whole local day
  (session-scoped → day-scoped query) with the where-split; two new
  blocks (stage ratio, declared rest vs drift) in MD and HTML.
- `dhriti/review.py` — `build_digest` gains `config` (timezone-correct
  day bounds) and two new sections: stage ratio + top consumption
  categories (D-051), declared rest vs drift; `REVIEW_QUESTIONS` gains
  the conditional `leisure_honored`.
- `dhriti/daemon.py` — earned-evening policy provider; evening
  observation (adapter polling + marker + disarm exception); config
  fingerprint and drift check; `evening` block in the published
  status.
- `dhriti/cli.py` — `declare leisure` subcommand; the review asks the
  seventh question only when it applies; digest passes config.
- `dhriti/constants.py` — new config groups `stage_ratio`,
  `observation_evening`, `earned_evening` (the latter two default
  OFF; enabling each is a cold-state act).
- `dhriti/db.py` — new `leisure_declaration` table + index (additive;
  existing databases migrate in place).
- `analysis/measures.py` — stage-ratio-by-day table and summary
  fields (standalone, no package import, canonical copy noted).
- `examples/demo/run_demo.py` — the simulated day now includes a
  declared rest window, one in-window rest navigation and one evening
  drift navigation, so the shipped demo exercises the new blocks.
- `dhriti/__init__.py`, `pyproject.toml`, `extension/manifest.json` —
  version 0.3.0.

### Deliberately unchanged

- D-048/D-049 stay **default OFF** — enabling either is the builder's
  cold-state act (law L-6). The session that built them does not get
  to switch them on.
- No in-session semantics, no classifier, no content reading, no
  notifications, no streaks (D-014, L-1, L-2, L-4 — unchanged and
  now law).
- The six fixed review questions are not reworded; the seventh is
  strictly conditional.

## v0.2.1 — 2026-11-03 — the procrastination attempt, re-audited

Correction batch from the full re-audit of Specimen 001 (question:
*"did you consider the procrastination attempt as a reference for
understanding the subject's behavior?"*). Nine findings; the record
corrected, two mechanisms shipped, seven decisions proposed.

### Fixed — errors of fact

- **M-01/D-044 — the platform was misidentified.** The specimen is a
  Google **AI Mode** conversation (`google.com`, `udm=50`), not a
  ChatGPT export. That surface had no suppression rule (the rules
  targeted chatgpt.com/claude.ai/gemini while the founding surface
  ran free) and can never be category-blocked (blocking google.com
  blocks search). `extension/suppress.js` now scopes AI Mode by URL
  parameter (`isAIMode()`, `activeRules()`, `AIMODE_RULES`:
  `aimode-followups`, `aimode-related-qs`), suppressing the
  springboard surfaces, never the chat itself, never the entry link.
  Selectors are honestly marked day-one candidates under the
  stale-selector convention.
- **M-09 — the second capture is a duplicate.** `transcript.txt` is
  the same conversation as `procrastination attempt1.pdf` (122,769 vs
  122,770 chars, 100% mutual anchor coverage, 612 anchors). The
  specimen findings file now records this — history preserved, errors
  named — and the coder's rule: diff captures, file as one specimen.

### Added

- **M-02/D-045 — the behavioral pattern taxonomy** the subject
  requested twice inside the specimen and never received:
  `analysis/labels/BEHAVIORAL_PATTERNS.md`, P-01..P-10 in his own
  wording, the engine (P-10 drives P-01/P-07), and the rules of use:
  named cold only, never predictive, self-application is evidence,
  one taxonomy no forks.
- `docs/DECISIONS_PROPOSED.md` — rows D-044..D-052 in the register's
  own format; D-046..D-052 proposed (implemented in v0.3.0 above).

### Files touched

`extension/suppress.js`, `analysis/labels/BEHAVIORAL_PATTERNS.md`
(new), `analysis/specimens/SPECIMEN_001/SPECIMEN_001_FINDINGS.md`
(correction section appended), `docs/DECISIONS_PROPOSED.md`. Python
suite unchanged: 82 tests, all green.

## v0.2.0 — 2026-11-03 — plan v2.0 + Specimen 001 docked

The build that docked the implementation plan v2.0 (decisions
D-001..D-031) and the raw avoidance-loop transcript (Specimen 001).
Tests 62 → 82.

### Added

- **Surface suppression D-024 (G-02/G-03/G-17)** — `extension/
  suppress.js`: YouTube feed/Shorts/related/endscreen, Reddit feed,
  X timeline/who-to-follow/trending, Google related/people-also-ask,
  AI-chat follow-up suggestions; `surface_suppressed` events; blocked
  tabs closed at arming (`blocked_tabs_closed`).
- **The mail slot D-033 (G-08)** — `dhriti park`, parking-lot table,
  cold dispositions.
- **The mirror's questions D-030/D-031/D-037 (G-05/G-06/G-07)** —
  main-belief contract group (validated as a unit), the exchange
  block in the aftermath, the six-question cold review.
- **The emergency path D-019/D-036 (G-09)** —
  `break-glass --emergency`: immediate, typed, its own event, no
  cooldown, distinct in reports.
- **The dead man's switch D-034 (G-10)** — `dhriti digest`: weekly
  facts + chain head; absence is the signal (minimal E4).
- **The builder clause D-035 (G-11)** — R-001 made mechanical,
  default OFF; `builder_clause_applied`; `avoidance_metabolized`
  failure code.
- **Correctness G-01 (R-007)** — journal mode DELETE on Windows,
  stale WAL/SHM quarantined (`*.corrupt-<ts>`), never deleted.
- Twelve new event types (four from the specimen), the specimen coder
  (`code_specimen.py`) + Specimen 001 coded with findings, process
  docs (`VERSION_PINS`, `DAY_ONE_CHECKLIST`, `FAILURE_TAXONOMY`,
  `DECISIONS_PROPOSED`), decisions D-032..D-043.

## v0.1.0 — 2026-11-02 — Lite tier baseline

First build from the dossier: contracts, day window, state machine,
sessions, evidence model (errors-as-proof), break-glass with toll and
cooldown, hash-chained ledger with anchors, bootcamp + evidence-based
taper, MV3 extension wall, adapter registry (ActivityWatch/Sysmon/
Screenpipe observation; external-blocker placeholders behind the
D-005/D-006 audit gate), research passes, launcher, TLA+ spec, N-of-1
measures, 62 tests.
