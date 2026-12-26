# Everything that is left

State: 2026-12-26, latest, after the way-out-in-the-open wave (the banner's exact steps, the launcher registered by Dhriti.bat itself, the dashboard's Help card, and the interview document); before it: assessment mode (the popup's "Before an exam", `Exam-Mode.bat` / `Exam-Over.bat`, and the table of every hold in the manual); before that: the off-switch in the open and the operator's manual; before that: the false-positive hardening and the honest library (`docs/FALSE_POSITIVES.md`). One list, so that nobody has to collect it from ten files. The reasons and the order are in `PLAN.md`; when the two differ, `PLAN.md` wins.
`[ ]` open · `[~]` partly there · `[?]` the operator decides first.

## 1. Which file to read (also for an AI that only sees GitHub)

| File | What it is |
|---|---|
| `PLAN.md` | where things stand, stages, rules, what is easily misread. **First** |
| `USER_GUIDE.md` | the operator's manual: start, stop, repair; the pill and the popup; every page; parking; the library; what goes online; the FAQ |
| `INTERVIEW_STORIES.md` | the problems, told plainly for interviews: what happened, the cause, the fix, the test that holds it, the lesson — thirteen stories, each verifiable in the repository |
| `WORK_LEFT.md` | this list |
| `FALSE_POSITIVES.md` | the hardening pass of 2026-12-26: every false positive the operator hit, its cause, its fix, its test; the collections model; the hybrid retrieval; the home feed |
| `IDEAS.md` | every idea with its verdict. A memory, not a list of orders. Section 2: what the operator decided |
| `FROM_ICE_AND_HARI.md` | what is learned from the operator's other projects and how it is changed |
| `UNDERSTANDING.md` | how a train of thought is followed, with exam results |
| `SWITCHES.md` | what is off on purpose. Blocking is off because of testing, not broken |
| `VOICE.md` | a draft of how Dhriti speaks. Shown nowhere |
| `DESIGN_LAWS.md`, `ARCHITECTURE.md`, `../CLAUDE.md` | rules and how the code works |
| `OPERATOR_OVERHAUL.md` | the large design of 2026-12-09. Much is built; where it differs from `PLAN.md`, `PLAN.md` is newer |
| `ROADMAP.md`, `MINING_AUDIT.md`, `INTEGRATION_MAP.md`, `TRACEABILITY.md`, `REFINEMENT.md`, `RESOLUTIONS.md`, `../START_HERE.md` | history of the first version, November 2026. Not the plan of today |

The operator's raw conversations and records are not in this repository and will not be. What was decided in them is in `IDEAS.md`.

## 2. The pill

Looked at on 2026-12-25: its code read, and five states drawn with invented data. It is readable and calm, but plain, and it is **not yet convincing about what belongs together**. The causes, most important first:

1. [x] **It says "Not connected to ..." when it only does not know.** `focus_bar.js`, `sentence()`: a jump now says "New, or I do not see the link." (2026-12-25)
2. [x] **A guess and a click look the same.** Both got the same solid arrow; only one word below differed ("Maybe came from", "Opened from"). Now: solid for a click or a correction, dotted for a guess, no arrow when unknown (`focus_bar.js`, `line()`; `trail.py` carries the `sure` of every step in the path). (2026-12-25)
3. [ ] **It uses the older of two minds.** The pill reads the trail: 90 fixed subjects and one closeness number. Two searches can be joined only because they fall under the same subject. The observer (90% on its exam) is not connected to the pill.
4. [ ] **It gives no reason.** "Maybe came from X" without why. The observer knows why (a click, a shared name, near in meaning, the encyclopedia) and can say it in a few words.
5. [x] **Correcting is hidden.** "... did not come from there" stood only in the opened pill, and one could not choose the right origin there. Now: "It came from ..." offers the last few steps as the origin, and the correction is saved the same way (2026-12-26)
6. [ ] **Subject names are often too general** ("Other topic"), which makes a right link look wrong.
7. [ ] **The opened pill is a pile**: a switch, a branch, four buttons, goals, parking, two links, all of the same weight. The switch is the loudest thing and the least needed.
8. [?] **Its look**: only the colours were carried over from the redesign. Rounder detail, a small drawing of the branch, one card in Lora for messages. After 1 to 4: a prettier pill with wrong links would only be more convincingly wrong.

Points 1 and 2 are small and need no new understanding. Points 3 and 4 belong to stage 3, after the readings of stage 2b.

## 3. Understanding (stages 2, 2b, 3, 4)

- [?] One switchboard and one daily budget for all model requests; Groq only for the person's texts
- [x] Never pay twice for the same thing (caching). Kept on disk: meanings of steps and saved videos, sorted videos, pieces, sentences, and since 2026-12-25 also:
  - [x] answers of the goal check and the safety check are kept on disk by fingerprint — part, prompt version, model and goals all in the key, so a change of any of them asks again (`dhriti/caching.py`, `AnswerCache`); wiped by "Finish the teaching", never in a daily copy (2026-12-25)
  - [x] a longer chat is not sent again with its old messages: the new ones, the last message of the three lines it grew out of, and the earlier reading's lines as a short state that the answer may re-judge (`chats.py`, `window`/`ask_prompt`; on a 20-message chat with 6 new: 7 messages sent instead of 26) (2026-12-25)
  - [x] now and then a sentence is checked against the real steps: after six hours, a line with three newer steps is sent again without its own earlier sentence, at most one a request and once a day a line (`thought.py`, `_again`) (2026-12-25)
  - [x] the count of requests used survives a restart and is one count for all parts: one diary row per request — trail links, chat readings, sentences, grouping, goal checks, safety checks, video sorting — and Groq's own remaining-count from its headers kept on disk (`dhriti/caching.py`, `Requests`; `trail_links.left_today`) (2026-12-25)
  - [x] a diary of requests: which part, which model, how large, how long, whether it answered, whether it came from the cache and whether the answer changed the verdict (`dhriti/caching.py`); one line on `/thoughts` says the day's requests, how many were answered without asking, and what the allowance still has (`helped.asking`) (2026-12-25)
- [x] One ledger of what helped, was wrong or was ignored (`dhriti/helped.py`, one line on `/thoughts`; 2026-12-25)
- [x] Rival readings of a line, compared with each new step (`dhriti/readings.py`; each step speaks for, against or for neither, one source one witness, thin evidence pulled towards "not sure", a fallen reading keeps its place; 2026-12-25)
- [~] The exam "next step out of ten": first without readings, then with (`scripts/check_readings.py`; on invented people without 8 of 39, with 16 of 39. Still to be run on held-back real days before the pill reads from it)
- [~] Links that need knowledge of the world: 11 of 30, goal 20 of 30
- [~] The sentence for a line: works on invented lines, not judged on real days. Since 2026-12-25 it is used: the rival readings of a line are born from it (`readings.py`, shown on `/thoughts` with its sureness and the runner-up)
- [~] What someone was on (`pieces.py`): 72% of what belongs together is found; in private windows, laptop only, 48%
- [ ] Changes of subject inside a private chat: mostly missed
- [ ] Mixed languages, and one name for one thing across languages
- [ ] Brought up by an AI, taken up, followed: three different things
- [ ] Trail, pill and pages read from the observer; a week side by side; then the old link logic goes
- [ ] `/trail` and `/thoughts` become one page
- [ ] The tree: five or six branches, time spent, "also from", merge, split, correct, what was thought before
- [ ] `/find` by meaning, not only by words
- [ ] Interests kept in two pieces are joined; repeated sequences; own rhythm; one month against the next
- [ ] The quiet round once a day
- [ ] More labelled steps, and a second reader. Today: 231 steps, one reader, one person

## 4. Speaking and guiding (stage 5, on purpose late)

- [?] The operator goes through `VOICE.md`: strike, keep, change
- [?] What a message looks like and where it stands
- [ ] First two kinds only: drifting from a goal, and the ten minutes being over. Two weeks, then count
- [ ] Morning plan on the opening page
- [ ] The middle length between conviction and goal: a direction for weeks
- [x] A goal put off several times: asked about once. Day 4 on the list and later: "Keep it" ends the asking, "Take it off" also removes it, "Not now" keeps it quiet for a week (`dhriti/focus.py` `put_off`, the pill asks; 2026-12-26)
- [x] A parked thought comes back when the goal it interrupted is done. Parked while a goal stands open = held for it (`held_for`), returned once, together, on the goal's finish; the evening return stands as before — whichever comes first (`dhriti/review.py` `held_back`, `my_day.py` `finish`; 2026-12-26). Written down in the same moment it is stopped: the cover on a stopped search or video has "Write it down for later" (`extension/focus_bar.js`; 2026-12-26). And a thought may be given an hour of its own: "21:00" does not come back before nine, "evening" waits for the calm hour (`review.py` `window`; 2026-12-26)
- [~] Covering one answer, video or page under a promise the person tied. The verdict and the wording are built: the five questions hold what the person tied above everything (`dhriti/values.py` "protect"), and the butler shows their own words, no lecture (`butler.py` "holding"). The holding itself waits for blocking to return (stage 6)

## 5. Blocking again (stage 6)

- [ ] Go through the marks together: which were right, which wrong
- [ ] Fix the kinds of wrong marks, count missed ones as well
- [?] End testing mode
- [ ] The Windows part: run `install-guard.ps1` again after changes, then test in a browser that was already open
- [ ] The master switch checked from end to end in Brave, normal and private windows (`OPERATOR_OVERHAUL.md`)
- [ ] The endless home feeds of some sites (later)

## 5a. False positives and the honest library (built 2026-12-26, `docs/FALSE_POSITIVES.md`)

The operator's law for the pass: Dhriti earns the right to interrupt
before it gets more ways to interrupt. All of it is under regression
tests (`tests/test_false_positives.py`); details and causes in the doc.

- [x] "hello" no longer claims the Class 11 Maths video: the banner needs a strong field (title, channel, learned subject, the operator's own label); a description word is a maybe, shown to a person who asks, never announced (the strong gate, `vidura_corpus.py`; the wording "You saved N related items", with the source and a +N more expander, `search_escape.js`)
- [x] Punctuation-only and stop-word-only searches return nothing, never "the newest saved items" (`meaningful_tokens`)
- [x] A greeting abstains from the blocking judgement — the word list and the operator's corrections still decide, everything fuzzy stays out, and the seed anchors are not even asked (`intent.py`)
- [x] The ChatGPT chat-history sidebar is no longer a suppression surface — the rule is removed, the suggested-follow-ups rule stays, a test holds it
- [x] One video, many collections: Liked, Watch Later and each named playlist are separate memberships; the origin column is never rewritten again; the label says where a thing lives (the collections model, `vidura_corpus.py`; the From filter on the Library page)
- [x] The operator's named playlists are imported, each as its own collection, after the account's channel is taught once (`sync_playlist.py`; `--channel @handle`, `--playlist`, `--no-playlists`)
- [x] The semantic index knows what the sorter learned (subjects and shelves in the indexed text, a text hash re-embeds only on change); hybrid search fuses lexical, structured and meaning rankings by Reciprocal Rank Fusion; MMR picks different videos for the feed (`vidura_semantic.py`)
- [x] The home feed is the whole person's library: Picked from your interests (every shelf with unstarted material, chosen to differ) and Worth returning to (the oldest unstarted item of each collection, round-robin) (`vidura_home.py`, `vidura_home.js`)
- [x] The channel line no longer eats the description (the channel on cards was wrong for every import whose description ran on) — a latent bug found and fixed with the rest
- [x] Rival explanations of an off-focus moment: the hypothesis engine, six live stories, the contrarian never crowded out, confidence earned only through predictions (`dhriti/hypotheses.py`, from ICE's `induction.py`; `docs/FROM_ICE_AND_HARI.md` §4a)
- [ ] The real sync run on the operator's machine: confirm the channel is learned and the named playlists arrive (needs the operator's cookies)
- [ ] The interest sections and the rotation looked at on a real library with real shelves

## 6. Using it on real days

Built and tested on invented days, not yet judged on many real ones:

- [ ] the redesigned pages, and the paintings, poems and sentences over weeks
- [ ] whole ChatGPT answers that take minutes, YouTube descriptions
- [ ] the rows of saved videos for a goal: never measured
- [ ] sorting of saved videos: 162 of 172 right, the rest by hand
- [ ] whole-day tests: a film evening, a day before an exam, an open editor with nothing happening, six subjects in a row
- [ ] tests of a break in the middle: browser restarted, network down, laptop asleep

## 7. Decisions about parts without a page

- [?] Thought bubbles · a hard task for equal small ones · winding down after the goals. Dropped in the redesign without asking
- [?] Practice drills without AI · interview questions from one's own project. Never had a page
- [x] A button that stops Dhriti (the popup's Stop Dhriti, two presses; `Kill-Dhriti.bat` without a browser; 2026-12-26). The exam-safe state is "Before an exam" there and `Exam-Mode.bat` in the folder

## 8. Housekeeping

- [ ] `bridge.py` and `cli.py` (about 2400 lines each) are cut by subject, a piece whenever one is touched
- [ ] Old formulas nothing uses any more are taken out
- [ ] Stray duplicate folders beside the code (`dhriti/dhriti/`, `docs/docs/` and others) are looked through and removed, with the operator's yes

## 9. The end (stages 7 and 8)

- [?] "Finish the teaching": the operator presses it. Record, chats and trail go
- [ ] Remind them of the browsers' own history and of old AI conversations, which Dhriti cannot delete
- [ ] Before any second person: consent, the rules of the browser stores, a second look at everything that goes online
- [ ] A second person from empty. Until then every number here is about one person
- [ ] Phones, several computers

## 10. What "ideal" means, so that it can be reached

Not "nothing left to add". These five, in ordinary use (this is the first goal, reliable; section 11 is the second, ambitious):

1. A normal week without two parts saying different things.
2. The person finds a branch from yesterday without help.
3. They recognise 8 of their 10 largest interests, and none twice.
4. Over two weeks they find most messages worth it. If not, Dhriti stays silent, and that is a good result too.
5. A normal day has no wrong block, and every block says why.

Some of this cannot be hurried by building faster: one week side by side and two weeks of messages are days that have to be lived.

## 11. The ambitious stage

Sections 2 to 9 make what exists reliable. This is what turns it into the butler and guide. Added 2026-12-25 after reading the older designs and conversations again; most of these were in no list of open work. Nothing here overrules `IDEAS.md`, section 2: suggestions still come after the understanding.

**It understands work, not only lines of thought**

- [x] A piece of work followed over days and weeks and across chats, searches, videos and files. Same chat, same subject and same work are three different things (`dhriti/stands.py`, built 2026-12-25; files are only what the record already sees)
- [x] Where that work stands: idea, reading, comparing, decided, being made, tried, done, left. With the step that shows it (`dhriti/stands.py`; quiet after three weeks is said as quiet, done and left are the person's words, set on the card and never overwritten)
- [x] How an idea became something: where it first appeared, what fed it, what came out (`dhriti/stands.py`: first, fed by the steps outside it, out; all shown in the piece's details)
- [x] Going round in circles: the same question again, comparing after deciding, one more lesson without trying. Shown as counts, never with a motive (`dhriti/stands.py` circles)

**It compares**

- [x] What was decided before with what is being decided now (`dhriti/compares.py` `Before`: the older piece near it in meaning or by name, with its stand and the step that decided it; on the card "Started before")
- [x] What is being started with what was already tried (the same entry says whether anything came out of the older one)
- [x] An AI's answer with the question: was it answered, is it shown or only claimed, does it merely agree. Private ones on the laptop only (`dhriti/compares.py` `against`: opening words, code steps numbers, content words shared with the question — the last a weak sign, said only as "seems"; under every answer on /chats)
- [x] What the person says matters with what the days contain, over weeks (`dhriti/matters.py`: each goal with the pieces near it in meaning, hours per week, the stand reached; on the goals page)

**It remembers what is coming**

- [x] A coming matter held as one commitment, not six reminders: the interview with its day and under it the areas that want preparing (the job description's own subjects), each with the words that count as working on it (`dhriti/commitments.py`, built 2026-12-26; gated — nothing is said until a wording is kept)
- [x] Never invented: the person's own sentence proposes it and names its day, only their yes promises it, and a sentence that speaks of it as over proposes nothing (`found`, `keep`, `lift`; a lifted one is never kept again)
- [x] Activity is not accomplishment: time counts only where the words meet the area with depth — two of its own subjects, or the one it was named by — so two hours of java memes are not core java revision; done is only the person's word (`counted`, `done`)
- [x] One or two areas for a day, not the whole list: the most important first, then the one that has heard "later" the longest; the rest are named as kept for tomorrow. "Later" is counted, not felt — an area hears it when the day's choice stood above it in the person's own order, and that count is what firms the butler's word (`propose`, `answer`)
- [x] Quiet while the days are roomy (one area a day is the quiet plan), one notice a day at most, and the card says the whole matter (`urgency`, `notice`, `report`)
- [ ] The person's chats and days read for what is coming, as a proposal to keep or drop (`found` exists; nothing feeds it yet — no request is made for this)

**It understands patterns, without diagnosing**

- [x] What happened, what it may mean, and what may be done about it — three parts kept apart by law; a reading is a maybe with its counts and "it may be chance" under three times; a page struck by the person is never said again, observations kept (`dhriti/patterns.py`, built 2026-12-26; gated)
- [x] Six kinds of repeats, each its own question: topics, sequences, interruptions, unfinished matters, intention-conflicts, changing patterns. New behaviour gets its own page, never forced into an old one (`see`, `KINDS`)
- [x] Nothing repeats itself into permission: only a promise the person tied grants an act, and the grant is shown in their own words (`authority_for`)
- [x] The detective's question — what do these have in common — answered with the shared words, in the order they were first seen (`common`)
- [x] The leaving-soon sequence: work begun, left for a known leaving-place within a quarter hour, not come back — counted as what happened, never explained as why (`avoidance`)
- [ ] The day's record feeds the notebook by itself (today the caller writes the observations)
- [ ] One shared shape of how sure a thing is: told, observed, inferred, suspected (today there are three shapes: sureness in `readings.py`, hedges in `butler.py`, authority in `patterns.py` and `commitments.py`)

**It helps with starting and with getting able**

- [~] Opening the project, the file and the first small step. Only a script from the first version (`launcher/`)
- [ ] "If I get stuck on this, then I do that", written before starting and shown at that moment
- [ ] A finite set of sources for one question, in place of an endless feed
- [?] Steps of getting able: met, understood, recalled, tried, worked, did alone. Needs a look at the editor or at answers given
- [?] Hours meant for building with AI beside hours for own learning, and one question about code an AI wrote: how does it work?

**It protects, also without a goal**

- [x] Assessment mode: the exam-safe state in one place — "Before an exam" in the popup (stops the background program cleanly, opens the browser's extension switch, which is the only thing that ends the extension's own rules) and `Exam-Mode.bat` / `Exam-Over.bat` in the folder, which pause and restore the Windows lock as well (disabled, never uninstalled, nothing deleted). Not yet tried in a real proctored exam — one practice run first (`extension/popup.js`, `Exam-Mode.bat`, `Exam-Over.bat`, `integrations/windows/exam-guard.ps1`; 2026-12-26)
- [~] A quiet time the person asks for: "I have nothing planned, I just do not want to be pulled along." Today a promise only holds named sites
- [x] Putting a thought away in the same moment it is stopped, and one calm hour in which such thoughts come back together. The stop at the cover writes it down with one key; the return is grouped — all held thoughts at once, on the finished goal or in the evening (`dhriti/review.py`, `extension/focus_bar.js`; 2026-12-26). A thought given an hour of its own — "21:00", "evening" — waits for its hour, not the finish alone (`window`; 2026-12-26)
- [ ] Leaving free time empty: no suggestion only because nothing is happening

**It serves**

- [x] A butler that knows the situation, in several wordings, with the form of address chosen by the person, or in the person's own words (`dhriti/butler.py`: three wordings, each to keep or strike, a struck one never said again; the form is never guessed. On /now, said nowhere else until a wording is kept — this is where `VOICE.md` gets gone through). The manners came on 2026-12-26: one manner for each situation, the familiar almost cheeky tone only where the person chose it (`MANNERS`, `choose_manner`), a wording of any situation kept or struck by name (`says`), and how sure Dhriti is said in plain words (`hedge`)
- [x] The five questions before any word: relevance, urgency, continuity, consequence, availability — weighed without a request, silence first; the carnival line at four steps of a wandering chain, what can wait written down, the unclear asked once, nothing standing out is silence (`dhriti/values.py` `weigh`; built 2026-12-26, gated)
- [ ] Seven moments when the butler may begin itself, with judgement. Built: the day's notice on what is coming. The rest wait for the wiring and the operator's go
- [x] A notebook for the week in plain words: what grew, what was put off, what came back, how sure it is (`dhriti/week_note.py`, on the weeks page)
- [x] Notes in plain words on where the thread was lost: on days that had a goal, the lines that led away — where they went, how often, around which hour, whether the goal's work came back — each with its day for provenance (`dhriti/drift_note.py`, on `/map` under the week note; recorded data only, no request; 2026-12-26)
- [~] Bringing back what was explored weeks ago when a new thought touches it (`dhriti/compares.py` `Before` says what came of the one like it; "explored" without a decision is still weakly covered: only pieces with a stand speak)
- [?] Doing permitted jobs: putting notes in order, preparing the material for tomorrow. Each kind allowed once by the person
- [ ] Disagreeing with a reason, and asking whether an old conviction still holds

**It proves that it helps, and becomes less needed**

- [?] Weeks with and without a part, compared: begun sooner, come back sooner, more made. Only with the person's yes
- [ ] Each part that does not help over weeks goes quiet by itself
- [ ] Fewer blocks and messages after months than at the start, because they are no longer needed
