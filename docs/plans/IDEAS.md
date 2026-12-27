# Ideas: what was proposed, and what becomes of each

Written 2026-12-24 from the operator's own proposals and a long outside review by another AI. Every idea is here so
that none has to be found again; section 8 holds what a second, full reading added. Work happens in the order of `docs/PLAN.md`. Nothing is dropped silently: "no" has a reason,
and "later" says what has to be true first. The outside review is advice, not a decision.

**Verdicts:** `have` exists and works · `part` exists in part · `do` is in the plan (stage) · `test` try and measure first ·
`later` waits for something named · `no` with the reason · `ask` the operator decides.

## 1. The operator's own ideas (these come first)

| Idea | Today | Verdict |
|---|---|---|
| Write a sentence or two about what the person seems to be exploring, compare every next step with it, and rewrite it when it no longer fits | built 2026-12-25: the sentence (`thought.py`) births rival readings (`readings.py`), every new step is weighed against them, and the sentence's own words are re-read when it no longer fits | measured on invented people: the next step out of ten 16 of 39 with them, 8 without (`scripts/check_readings.py`); real days open |
| Something truly random is simply new; later it may turn out to belong | new: yes. Later: no | `do` 2, "waiting" |
| Know that a car belongs to a film although no word is shared | almost blind: 1 of 30 (section 3) | `do` 2 |
| What an AI answer brought up is not what the person brought up | `ideas.py` knows own word / seen / new | `part`, `do` 2: brought up, taken up, followed |
| A tree, not a line: tap a subject and see five or six branches under it, with branches of their own | `/trail` has a tree, `/noticed` has threads | `do` 3 |
| Time spent on each branch | times exist per step | `do` 3 |
| Merge, split or correct a branch; see what Dhriti thought earlier | correcting the origin of a step works; chats keep earlier readings | `do` 3 |
| Compare one exploration with another over time | no | `later`, after 3 |
| Exploration formulas (UCB) turned around | in the old anti-springboard code | `later`: only for choosing which parked thought comes back. They cannot tell what belongs together |
| Take what others have built; if the big tool is too big, use a small one, so that a better one can replace it and the idea survives | the parts are tied together | `do`: section 4, replaceable parts |
| A more serious database or models, if they help | SQLite, local model | section 5 |

## 2. Decided by the operator: do not undo because a review says so

1. **Recording everything typed, private windows included, is on purpose** in the testing stage. The storage does not skip mail and message boxes; it does skip passwords, cards, codes, sign-in, bank and payment pages.
2. **Nothing is deleted early.** 90 days, and all of it at once when the operator says the teaching is over. So no "history that can never be changed": keeping what happened apart from what is thought about it is right, but both must be deletable.
3. **It starts empty.** No old history is moved into a new design. Replaying history is for tests.
4. **New is new.** No guess at a memory or a motive. A connection may be shown ("this car is in that film"); a reason may not. *2026-12-25: nor may it be offered as a button or used as a category. Their private explanations are for understanding, never app content.*
5. **Suggestions come last.** Until then no remarks such as "you watch lessons but do not practise".
6. **No invented waits, locks, forms or required answers.** A promise holds only what the person tied.
7. **Private windows, video titles, AI answers and blocked text never go online**, and no new online service without being asked. *Since 2026-12-25 one exception, theirs: title, tags and description of a video they **saved** may be read by Groq to sort the library.*
8. **How people think, not a profile of one person.**

**The look (operator, 2026-12-25).** Poiret One stays, Lora for reading, Montserrat beside it; Work Sans is out (boring). Not bold without need, italic where it means something. No transparent tiles, nothing that turns over: one click, one thing. Not crammed into small sections. It should look like one finished product. Later the same day: paintings, poems and sentences change by themselves, like a desktop that brings a new picture (built: `fresh.py`); behind the pages the painting, blurred and dimmed, instead of plain dark, which stays a choice; a change on one page shows on the others. Another AI's design advice for a different project was read as advice: taken over were measured contrast and naming the weakest points from pictures; its one colour, plain surfaces and no gradients were already so.

## 3. What was checked in the review

| Claim | Result |
|---|---|
| Asking an AI to write a program counts as making | **true** (`doing.role`). An open VS Code or terminal counts too |
| The automatic tests on GitHub fail | **true**, on every push looked at. Ten test files need pytest, which is never installed there; there may be more causes, the logs need a login |
| README out of date | **true**: 116 tests, a send gate and "active" parts that no longer match |
| One parent per step is too simple | **partly**: the observer weighs 40 candidates and "none", but keeps only the winner |
| The exploration engine is too simple | **true for knowledge**: see below |
| Everything is sent to an online model | **no**: the observer sends nothing. Only trail names and links, chat lines and unsure focus checks ask one |
| Typed text on mail sites is stored by mistake | **no**, decided (2.1) |
| "Finish the teaching" may leave the observer's file | **no**, it empties it and a test proves it |
| Fading formula breaks on day zero | **no**, the code has a floor of half a day |
| A missing model blocks the recording | **no**, recording is separate; steps wait in order, 15 minutes at most |
| *Found here, not in the review* | an old table in the main database (`query_eval_log`) can keep search text. "Finish" does not empty it and the daily copy contains it |
| *Found here* | recording is on by default for everybody who installs Dhriti, not only for this test |

**Links that need knowledge** (`scripts/check_knowledge.py`, 30 made-up pairs, no shared word, six earlier steps):

| Method | cause ranked first | in the first three | says it | invents one |
|---|---|---|---|---|
| observer | | | **1** of 30 | 0 of 30 |
| local model, best cut-off | 22 | **29** | 18 | 7 |
| small reranker (ms-marco MiniLM) | 6 | 17 | 1 | 1 |
| small multilingual model | 9 | 24 | 0 | 1 |

So the 89% of the exam is right for ordinary steps and says nothing about these. The local model finds the right three
and cannot tell a real link from a loose one. That last question is the only one that needs a model that knows the world.

## 4. Replaceable parts

Each part answers one question and has one exam. Anything that gives the same answer in the same form may replace it, if it
wins the exam on this kind of laptop. That keeps the idea alive when the tool changes.

| Question | Now | Next to try | Large version, later | Exam |
|---|---|---|---|---|
| Which earlier steps could it be? | local embeddings, rare words, clicks | larger or multilingual embeddings; full-text search (FTS5) joined by reciprocal rank fusion | vector database | is the cause in the first three |
| Is there a real link, and what is it? | nothing | the online model already allowed, for ordinary searches; a small local model (Qwen3 4B, about 2.5 GB) for private ones and as a fallback | a stronger local model | `check_knowledge.py`, and inventing none |
| What is this line about? | trail only | the same model, a sentence per line | | does it foretell the next step (section 6) |
| Which names are in it? | rare words | GLiNER, only if rare words are shown to miss names | | names found on a labelled day |
| Where is it kept? | SQLite | tables for steps, links and sentences behind one file of code | PostgreSQL, graph database | speed on a year of steps |
| How is it shown? | own drawing | Cytoscape.js, served from the laptop | | can the operator find a branch without help |
| What happens outside the browser? | own window watcher | reading an ActivityWatch the person already has | | time per program against a hand-kept hour |

## 5. Tools and methods, one by one

| Proposal | Verdict and reason |
|---|---|
| PostgreSQL, pgvector, Apache AGE, SQLAlchemy, Alembic | `later`. All of Dhriti's data is about 30 MB and one program writes it. A server that must run on every laptop adds a thing that can be down and makes nothing smarter. Move when one is true: several computers share the data, over a million steps, or a page takes over a fifth of a second after indexing |
| Neo4j, FalkorDB, LadybugDB, NetworkX | `no` for now: links with a kind fit in one ordinary table. NetworkX is the first choice if a graph calculation is ever needed that takes over a page of code |
| Graphiti | borrow the ideas (a link knows when it was true and which step proves it). `no` as a package: several model calls per step |
| Cognee, Mem0 | `no`: they keep condensed memories; here the proof matters. Same ideas in section 6 |
| Screenpipe (screenshots, reading the screen by OCR or accessibility) | `no`: pictures and text of the whole screen are more than was asked for, it is heavy, and its license changed to a commercial one |
| ActivityWatch | `have` an adapter and an own watcher; nothing gained by a second |
| Cytoscape.js | `test` 3. Mermaid: `do` for drawings in these documents |
| PM4Py | `no`: AGPL license. Repeated sequences (PrefixSpan, SPADE) are about a page of own code: `do` 4 |
| BERTopic, HDBSCAN, Leiden | `later`: need more material than the first weeks give. First a simple merge of interests in two pieces, `do` 4 |
| Qwen3-Embedding, Nomic, multilingual models | `test` 2 for mixed languages. The small multilingual one is worse on the 30 pairs |
| Cross-encoder rerankers | the small one was tested: worse. The larger multilingual one (0.6 GB): `test` 2, low hopes, since it judges whether a text answers a question, not whether two things belong together |
| Full-text search and rank fusion | `test` 2, for finding something from weeks ago |
| Wikidata | `no` as a live service: it would learn each name looked up. `have` instead: an offline copy of the Simple English Wikipedia (`dhriti/knowledge.py`). The full English one was built and measured on 2026-12-25 (2 million articles, 5.3 GB): 13 of 30 unseen pairs against 11, one invented where the small one invents none, 3 to 5 times slower: `no` |
| Training a model of our own | `no`: private text would end up inside a model |
| Fitting weights by machine | tried 2026-12-24: 79% against 80% by hand. Again when there are 1000 free labels (section 6) |
| Multiple hypothesis tracking (radar) | `do` 2 in small: keep the two or three best origins and decide when more is known |
| Change-point detection (BOCPD), semi-Markov models | `later`. A pause never ends a line here, so there is no 30-minute rule to replace. Useful for "this was one sitting" |
| Conversation disentanglement (which message answers which) | *added here*: the same problem as ours, well studied. It confirms the approach of ranking all earlier ones at once. `test` 2: its measures |
| Truth maintenance, belief revision, argumentation | `do` 2 in small: a sentence lists the steps it rests on; when one is corrected or deleted, it is written again |
| Bayesian updating | shares already work so. One source seen three times must not count three times: `do` 2 |
| W3C PROV | `do` 2, the idea: who said it (click, laptop, online, the person), from which steps, with which version. Not the format |
| Active learning: asking where methods disagree (query by committee) or an answer teaches most | `do` 5, at most one question a day |
| Contextual bandits, Thompson, LinUCB, POMDP | `later`, 5: only which suggestion, never what is true and never what is blocked |
| Trials that vary suggestions at random | `ask`: an experiment on a person needs their yes |
| Hari, ICE | read on 2026-12-24: refractory time, consolidation, evidence pulled towards a prior. Used as ideas in 2b, 4 and 5, one by one in `FROM_ICE_AND_HARI.md`. RepoIntel: fusion of searches and recomputing only what changed, 2 |

## 6. Design proposals

| Proposal | Verdict |
|---|---|
| One list of steps for all parts | `have` (`steps.py`); trail and chats still have their own: `do` 3 |
| Links with a kind: opened from, brought up by, same question, compared with, returns to | `part` (bridges). `do` 2: a click and a guess are never the same kind |
| Several origins for one step | `do` 2 inside; shown as a tree with "also from" |
| Separate things (people, films, places) and subjects as nodes | `later`: when the same names are looked up again and again |
| A sentence per line and per sitting, other explanations, what speaks against it, versions, retired ones | `do` 2 |
| Brought up / taken up / followed | `do` 2. Ten names in an answer are not ten interests |
| Waiting steps that may be joined later | `do` 2 |
| Seen / worked out / confirmed on everything said | `part` (fact, clear, maybe, you). `do` 3 everywhere |
| A model only when a question is open; several at once; never twice the same | `part`. `do` 2: a diary of every call: why, how long, did it change anything |
| Fast part now, slow part later | `have` in principle. `do` 2: heavy thinking when the laptop is idle and on mains power |
| Stop when there is no gain (compare rules, meaning, reasoner, all) | `do` 2, part of the exam |
| Strength of an interest, depth, what the person does in it, ability: four things | first two `have`; third `do` 1; ability `no`: only the person can say it |
| Watching, reading, asking, handing over to an AI, practising, making, unknown | `do` 1 |
| Who produced the result | `do` 1 as far as it shows; else unknown |
| Editor and terminal | `ask`: could count that files changed or a program ran, never the content |
| In front / touched / playing / unsure instead of "attention" | `part`: screen time knows idle and sound. `do` 1 in the wording |
| A list per source: what it sees, what it cannot see | `do` 1, one table on the Record page |
| Guide and enforcer apart; a guess never blocks | `have` as a rule. Shared knowledge: `do` 5 |
| Silence, show, ask, suggest, and only then a promise the person tied | `do` 5, in this order |
| Never aim at clicks or time spent; count useless interruptions | `do` 5 |
| Unknown setting means off; new installations record nothing until the person says so | `do` 1. The operator's own settings stay as they are |
| Names left in texts sent online | `ask`: agreed on 2026-12-23 with this known. A local reasoner would make it unnecessary |
| One place that decides what may be stored; no double events; visible failures | `part`. `do` 1 |
| Deletion proven for every file and copy | `do` 1 |
| Store rules, consent and privacy review before others install it | `later`, before the first other person |
| Whole-day tests: a day of films, an evening before an exam, a learning session, an open editor with nothing happening, a journey through six subjects, private things | `do` 1 to 5, each with the stage it belongs to |
| Second reader for labels; undecided cases stay undecided; confusion tables; sureness that means what it says | `do` 2 |
| 400 labels | `part`: 231. Free labels (section 7) first |
| README and one test runner | `do` 1 |
| Say in advance what may come next, and learn from the outcome | `do` 2 as a measure (section 7.2). Never shown as "you will" |
| Convictions, goals and promises known to the same mind as the interests | `do` 5: a conviction may colour a suggestion, only a promise holds |
| Thoughts put aside come back at a fitting moment | `have` (`parked_return.py`); reads from the observer: `do` 3 |
| One name for one thing (two spellings, two languages) | misspellings `have`; other languages `do` 2 |
| Another fading formula (exponential) beside ours | `test` 4, against what the person recognises |
| The person changes over months | `do` 4: "asleep" and "awake again" are a start; compare one month with the next |
| Views: tree, threads by time, list, all from the same data | `do` 3 |
| A sign that recording is on, and one press to stop it | `part`: the health line and the switches. `do` 1: one plain line in the popup. It asks nothing |
| Asking for consent at each site | `no` for the operator (2.1); `later` for others |
| Seeing each text before it goes online | `no` as a question every time (2.6). `do` 2: the diary of calls shows it afterwards |
| Different lifetimes for raw and worked-out things | `have`: steps 90 days, names of interests longer |
| The chained event log when several programs write at once | `have`: one program writes, behind a lock. Again if the database changes. Raw text never enters it |
| Tests of the whole way: browser restarted, daemon gone, extension updated, same event twice, network down, model asleep | `part`: `do` 1, one by one |
| Counts of what was examined, failed or missed; marking a wrong one | `have` for pictures and blocks; for links and sentences `do` 2 |
| Suggestions of the address bar | `no`: a browser does not show them to an extension |
| How to run a local reasoner (Ollama, llama.cpp) and where its files lie | `test` 2: whichever starts and stops on demand; files on the roomier drive |
| Older formulas in the code (Pixie, MMR, UCB turned around) | `do` 3: read what still uses them; what nothing uses goes |
| Phone, several computers | `later`, after 8. Several computers would be the first good reason for PostgreSQL |
| "Stop adding features" | taken as: finish and measure before the next. Not as: no new ideas |

## 7. Added here

1. **Free answers from clicks.** A recorded click says for certain where a step came from. Hide it, let the observer guess, compare. Every ordinary day becomes an exam, for anybody, without labels and without anything leaving the laptop. Clicks differ from typed steps, so it does not replace the exam.
2. **A sentence is good if it helps to foretell.** Take the real next step and nine from other days; with the sentence, is the real one picked more often than without? If not, the sentence is decoration. This also stops neat stories.
   *Measured 2026-12-25 on invented people (`scripts/check_readings.py`): 16 of 39 with the readings, 8 of 39 without. The exam has to be run on held-back real days before the pill reads from it.*
3. **Deletion with a marked word.** Send an invented word through every door (search, chat, page, private window), press "Finish", then look for it in every byte of the folder and the copies.
4. **Thinking at rest.** Once a day, idle and on mains power: join split interests, look at waiting steps again, rewrite sentences.
5. **Saying when it is no use.** If the reasoner is wrong more often than it helps for a week, it switches itself off and the health line says so.
6. **Second person early.** Some hours of a made-up person with other habits and another language run in the tests at every change, so that it does not grow to fit one person.

## 8. Found in the second reading

2026-12-24: every pasted conversation was read again from the first line to the last, also the ones from 9 December, 23 December
and this morning, which had not been listed. These were missing above. *(op)* = the operator's own.

**Understanding**

| Idea | Verdict |
|---|---|
| *(op)* Whether what someone thinks or says and what they do go together | `part`: goals and convictions against the day. `do` 5 |
| *(op)* Being audience, taking part, making: watching something excellent is still watching | `have` (`/day`); wrong cases: `do` 1 |
| Three things kept apart: what it is (watching, making), whether it was worth it, whether it fits what the person set out to do | `do` 5. The second only the person can say |
| Several things at once: following a lesson while typing along is both | `do` 1: more than one mark on a stretch of time |
| Steps of getting able: met it, understood it, recalled it, tried it, it worked, did it alone. A failed attempt is an attempt | first four `later` with the editor question; "able" is never claimed |
| Nothing recorded does not mean nothing done (a book, a lecture, thinking, rest) | `do` 3: said wherever a gap is shown |
| Reading a long page without touching the mouse is not being away | `do` 1: 3 minutes is too short for a text; scrolling and the page in front count |
| Scenario A, B, C for a waiting step: joins the old line, starts a line of its own with its followers, or stays a detour | `do` 2, all three as tests |
| Earlier lines from days ago are candidates too, not only the last 40 steps | `do` 2 |
| Not asking again what is already known: a pair of names once joined stays known | `do` 2 |
| Saying where a link comes from: seen, known from the world, worked out, corrected | `do` 2 |
| How far from the start, how many branches, how often back: numbers of one exploration | `do` 3 |
| Five or six branches are shown; how many there are is not limited | `do` 3 |
| A new subject is not a distraction; branching again and again without deciding to is worth showing | `have` as a rule |
| Three jumps before asking is a fixed number | `part` (`lesson()`), `do` 4: the person's own rhythm |
| Patterns the person has not seen: how an interest usually begins, what tends to push the plan aside, when things get made | `do` 4, with numbers, as something noticed, not a trait |
| Unsolved leads kept open over days (from ICE) | `do` 4 |
| A new model is compared with the old one before it takes over; vectors carry the model's name | `part`; `do` 2 |

**The butler** (all `do` 5 or later, because suggestions come last)

| Idea | Verdict |
|---|---|
| *(op)* Nobody has to keep a diary, explain or chat for it to understand | `have` as a rule |
| *(op)* Not a parent, not a therapist, not a cheerful friend; it may bring back the person's own words | `do` 5: exactly their words, with the date, and only then |
| *(op)* The mast: what was tied in a calm hour holds also against the later wish | `have` (`promises.py`) |
| *(op)* A conviction stays without goals, and says little on days without one | `have` (`beliefs.py`, `nudge.py`) |
| Three lengths: conviction (years), direction (weeks), goal (today) | the middle one is missing: `do` 5 |
| Convictions and goals can change; now and then ask whether one still holds; a goal put off several times: ask once | `do` 5 |
| May disagree, and says why | `do` 5 |
| A new thought finds what was explored weeks ago | `do` 4 |
| A parked thought knows its line and comes back when the goal it interrupted is gone | `part`: `do` 3 |
| Goals without a "done" ceremony: closing one keeps what happened and does not claim it was finished | `have` |
| Doing permitted jobs: putting notes in order, preparing material | `ask`, after 5 |
| A page of one's own landscape: interests, time, by day, week, month | `do` 4 |
| A wrong block costs more than a missed one | `do` 6: count both, weigh them so |
| Someone who knows is not yet someone who should speak: two separate decisions | `do` 5 |

**From the first long message (9 December), all the operator's**

| Idea | Verdict |
|---|---|
| Spending all day on building tools counts as work, though the plan was 2 to 4 hours and then study | `do` 1 to say what it was (asking an AI, steering it), `do` 5 for "the hours you gave it are used" |
| Hopping on YouTube: see how many in a row and how many had to do with the goal | `have` (chain, trail); one number in the popup: `do` 3 |
| From harmless pictures through "similar images" to something else, step by step | `have` as marks; the *path* to it as one line: `do` 3 |
| A chat keeps to its subject; a new subject belongs in a new chat; the answer is folded, the question never blocked | `have` (`chat_guard`), marks only for now |
| Curious thoughts come back at 9 or 10 in the evening | `have` |
| Settings show at once what they look like | `do` 3 for what remains; no empty buttons or dummy parts anywhere: checked by hand at each stage |
| Everything from the page or the popup, never from a file | `have` as a rule |
| Hiding the endless home feeds of Reddit and Instagram | `later`, with 6; other extensions do it well today |
| Phone: DNS lists, barcode locks, filters for the mobile browser | `later`, 8 |
| Typing a reason before an AI site opens; a program between browser and AI; asking AI only from the editor | `no`: a required step, and it breaks ordinary use |
| "Discomfort is the key" | an early sentence. What was said later holds: no lock or wait that was not asked for |
| Learn from other fields | radar, forum threads, process mining, libraries: sections 5 and 7 |

**How to work**

| Idea | Verdict |
|---|---|
| For each larger part: look at what exists, doubt it, look at how others solved it, compare, decide with a reason, test, write down | `have` as the way of working |
| Four columns for a test day: what happened, what was recorded, what was concluded, what was shown | `do` 1, the form of the whole-day tests |
| Five words for a feature: planned, partly there, works, tested, proven in daily use | `do` 1, in the README |
| Pause must work even when a page or the program hangs; each source can be paused and deleted alone | pause `have`; per source `do` 1 |
| After a break the observer goes on without doubles and in order; failures are visible | order `have`; a test with a break: `do` 1 |
| A stand-in model never counts as a result | `have` |
| Looking at Dhriti must not become the next distraction | `do` 3: pages open short, details on demand |

## 9. Third batch (2026-12-25): works, butler, structure

The operator's message and the pasted reviews are kept word for word in their home folder. Verdicts here; *(op)* = their own.

| Idea | Verdict |
|---|---|
| *(op)* What someone was on, named and grouped, instead of long lists of raw searches | `have` (`pieces.py`, "What you were on"). On four invented people, two of them held back: what it puts together belongs together in 96 to 98 of 100, and it finds 72 (held back) to 88 of 100 of what belongs together. The laptop alone finds 48 |
| *(op)* Sorting in the background or on the page? | both: found in the background, corrected on the page. Nobody should have to sort by hand |
| *(op)* The online model gets only what is new, not everything again | `have`: new searches and questions once, plus one line about each known piece |
| *(op)* The model last, if there is a safer way | `have` in this order: what was clicked, the same text again, the same chat, near in meaning, and only then Groq |
| *(op)* A butler for each situation, several versions so that it does not get boring | drafted: `docs/VOICE.md`. Not shown anywhere yet: `ask` |
| *(op)* Their own lines in their own language | private, word for word, never imitated, never in this repository |
| *(op)* Sir or madam | asked once, with "by name" and "no title"; never worked out |
| *(op)* Morning: ask for the plan at the first use after waking | `do` 5, on the opening page instead of a popup |
| *(op)* Quiet encouragement when on course | `do` 5 as a calm mark. A sentence there would interrupt what it praises |
| *(op)* Ten minutes, then firmer, then keep the subject and bring it back | `do` 5, first of all: the parts exist (timed sites, parked thoughts coming back) |
| *(op)* Cover one AI answer, video or page, never a whole chat or site | `later`, only under a promise the person tied (2.6), after testing mode |
| *(op)* Free wandering: show the way from A to C and ask | `do` 5. The way is shown already (`/thoughts`) |
| *(op)* Holding curiosity to two or three subjects is bad, endless is bad too | no limit on subjects. Shown: how many, for how long, what was come back to. The person's own ten minutes are the measure |
| Domain events, modular monolith | the rule yes, the rebuilding no: each store has one owner and one way in. First cut: `bridge.py` and `cli.py` (2400 lines each) by subject, in small steps, when one of them is touched anyway. An event store would be a second truth beside the record |
| *(op)* Boredom | lines in `VOICE.md`; noticing it is `later`: from outside it looks like looking for something |
| *(op)* Life mirror, thought bubbles | still to be decided (`SWITCHES.md`, "Without a page") |

**Where the outside review and the operator disagree.** Not built; the operator's word stands until they change it.

| Proposal | Against |
|---|---|
| "Possible avoidance" in weekly notes | 2.4: no motives, not even as a guess |
| Leaving out sensitive things by default now | 2.1: everything is recorded while testing. For other people, stage 8 |
| Scolding lines | law L-2. In the person's own words they are theirs |
| Popups for many moments | 2.5 and the limits in `nudge.py`. First two kinds, two weeks, then count |
| "The importer has no caller", "chats are stored with the switch off" | checked in the code: both wrong |
| Text typed on mail pages is recorded by mistake | on purpose (2.1) |
| ChatGPT, Claude and others are read unevenly from the page | right; the raw log is the main source, so little is lost. Still open |
