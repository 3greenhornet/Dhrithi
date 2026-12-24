# Ideas: what was proposed, and what becomes of each

Written 2026-12-24 from the operator's own proposals and a long outside review by another AI. Every idea is here so
that none has to be found again. Work happens in the order of `docs/PLAN.md`. Nothing is dropped silently: "no" has a reason,
and "later" says what has to be true first. The outside review is advice, not a decision.

**Verdicts:** `have` exists and works · `part` exists in part · `do` is in the plan (stage) · `test` try and measure first ·
`later` waits for something named · `no` with the reason · `ask` the operator decides.

## 1. The operator's own ideas (these come first)

| Idea | Today | Verdict |
|---|---|---|
| Write a sentence or two about what the person seems to be exploring, compare every next step with it, and rewrite it when it no longer fits | the trail has one sentence per line from an online model; the observer has none | `do` 2, the heart of the next work |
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
4. **New is new.** No guess at a memory or a motive. A connection may be shown ("this car is in that film"); a reason may not.
5. **Suggestions come last.** Until then no remarks such as "you watch lessons but do not practise".
6. **No invented waits, locks, forms or required answers.** A promise holds only what the person tied.
7. **Private windows, video titles, AI answers and blocked text never go online**, and no new online service without being asked.
8. **How people think, not a profile of one person.**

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
| Wikidata | `ask`: tells an outside service each name looked up |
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
| Hari, ICE | read on 2026-12-24: refractory time, consolidation, evidence pulled towards a prior. Used as ideas in 4 and 5. RepoIntel: fusion of searches and recomputing only what changed, 2 |

## 6. Design proposals

| Proposal | Verdict |
|---|---|
| One list of steps for all parts | `have` (`steps.py`); trail, paths and chats still have their own: `do` 3 |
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
3. **Deletion with a marked word.** Send an invented word through every door (search, chat, page, private window), press "Finish", then look for it in every byte of the folder and the copies.
4. **Thinking at rest.** Once a day, idle and on mains power: join split interests, look at waiting steps again, rewrite sentences.
5. **Saying when it is no use.** If the reasoner is wrong more often than it helps for a week, it switches itself off and the health line says so.
6. **Second person early.** Some hours of a made-up person with other habits and another language run in the tests at every change, so that it does not grow to fit one person.
