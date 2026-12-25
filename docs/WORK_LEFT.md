# Everything that is left

State: 2026-12-25. One list, so that nobody has to collect it from ten files. The reasons and the order are in `PLAN.md`; when the two differ, `PLAN.md` wins.
`[ ]` open · `[~]` partly there · `[?]` the operator decides first.

## 1. Which file to read (also for an AI that only sees GitHub)

| File | What it is |
|---|---|
| `PLAN.md` | where things stand, stages, rules, what is easily misread. **First** |
| `WORK_LEFT.md` | this list |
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

1. [ ] **It says "Not connected to ..." when it only does not know.** `focus_bar.js`, `sentence()`: a jump without a link becomes a statement. A film and then the car from that film gets exactly this sentence. It should say "New, or I do not see the link."
2. [ ] **A guess and a click look the same.** Both get the same solid arrow; only one word below differs ("Maybe came from", "Opened from"). Proposal: solid for a click or a correction, dotted for a guess, no arrow when unknown.
3. [ ] **It uses the older of two minds.** The pill reads the trail: 90 fixed subjects and one closeness number. Two searches can be joined only because they fall under the same subject. The observer (90% on its exam) is not connected to the pill.
4. [ ] **It gives no reason.** "Maybe came from X" without why. The observer knows why (a click, a shared name, near in meaning, the encyclopedia) and can say it in a few words.
5. [ ] **Correcting is hidden.** "... did not come from there" stands only in the opened pill, and one cannot choose the right origin there.
6. [ ] **Subject names are often too general** ("Other topic"), which makes a right link look wrong.
7. [ ] **The opened pill is a pile**: a switch, a branch, four buttons, goals, parking, two links, all of the same weight. The switch is the loudest thing and the least needed.
8. [?] **Its look**: only the colours were carried over from the redesign. Rounder detail, a small drawing of the branch, one card in Lora for messages. After 1 to 4: a prettier pill with wrong links would only be more convincingly wrong.

Points 1 and 2 are small and need no new understanding. Points 3 and 4 belong to stage 3, after the readings of stage 2b.

## 3. Understanding (stages 2, 2b, 3, 4)

- [?] One switchboard and one daily budget for all model requests; Groq only for the person's texts
- [ ] One ledger of what helped, was wrong or was ignored
- [ ] Rival readings of a line, compared with each new step (`FROM_ICE_AND_HARI.md`, section 2)
- [ ] The exam "next step out of ten": first without readings, then with
- [~] Links that need knowledge of the world: 11 of 30, goal 20 of 30
- [~] The sentence for a line: works on invented lines, not judged on real days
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
- [ ] A goal put off several times: asked about once
- [ ] A parked thought comes back when the goal it interrupted is done
- [ ] Covering one answer, video or page under a promise the person tied

## 5. Blocking again (stage 6)

- [ ] Go through the marks together: which were right, which wrong
- [ ] Fix the kinds of wrong marks, count missed ones as well
- [?] End testing mode
- [ ] The Windows part: run `install-guard.ps1` again after changes, then test in a browser that was already open
- [ ] The master switch checked from end to end in Brave, normal and private windows (`OPERATOR_OVERHAUL.md`)
- [ ] The endless home feeds of some sites (later)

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
- [?] A button that stops Dhriti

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

Not "nothing left to add". These five, in ordinary use:

1. A normal week without two parts saying different things.
2. The person finds a branch from yesterday without help.
3. They recognise 8 of their 10 largest interests, and none twice.
4. Over two weeks they find most messages worth it. If not, Dhriti stays silent, and that is a good result too.
5. A normal day has no wrong block, and every block says why.

Some of this cannot be hurried by building faster: one week side by side and two weeks of messages are days that have to be lived.
