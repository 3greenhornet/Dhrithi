# How Dhriti learns to follow a train of thought

The detailed design behind stages 2 to 4 of `PLAN.md`. Written 2026-12-24. Nothing here is built unless the
table "What exists" says so. This file is public: every example is made up, nothing comes from a record.

## 1. The aim

Given the steps a person takes (searches, videos, questions to an AI, pages), say for each step:

| Label | Question | Values |
|---|---|---|
| **Move** | is it a jump at all? | `start`, `on` (same line), `jump` (new line that came out of an old one), `return` (back to an open tab or line), `beside` (a second line running along, such as music), `new` (nothing seen led here: a line starts) |
| **Parent** | which earlier step did it come from? | a step, or none |
| **Bridge** | what carried the person across? | `question`, `name`, `quality`, `half-memory`, `see-it-done`, `offered`, `keep-near`, `next-in-line` (just the next thing) |
| **Stage** | where is this interest in its life? | `touched`, `followed`, `deepening`, `shelf`, `asleep`, `awake again`, `making` |
| **Purpose** | what is it for? | never worked out by Dhriti; only asked, or left empty |

Every label can be "not sure". Subject stays as an ordinary field and is no longer what holds a line together.

Made-up example: a video on lighthouses -> "who lived in lighthouses" (`question`) -> the name of a keeper
(`name`) -> a storm glass seen on a page (`offered`) -> "that thing with crystals that shows weather" typed two
weeks later (`half-memory`, awake again) -> how to build one (`see-it-done`, making).

**It starts empty.** Dhriti is like a new butler: it knows how people in general move from one thing to the next, and
nothing about this person. It is not given a past to read, and nobody has to teach it by going through old lists.
It notices from the first day on and builds up from there (section 4.9). Old histories were read once, by the
designers, to find out which moves exist; they are not part of the product.

**New is simply new.** Something remembered, heard somewhere or thought of has no visible cause. Dhriti does not look
for one, does not ask and does not guess "you remembered this". It marks the step `new` and follows from there.

**General and personal are kept apart.** The kinds of moves and the way they are recognised are meant for
anybody. How often a person makes each move is learned per person. What the steps were about is private and is
never part of what is taught.

## 2. What research already knows, and what it does not

| Idea | What we take from it | Caution |
|---|---|---|
| Information foraging (Pirolli, Card) | people follow cues ("scent"): what stood on the screen matters as much as what was typed | made for goal-directed looking-up |
| Berrypicking (Bates 1989) | the question itself changes along the way; comparing each step with the first one is wrong | descriptive, no formula |
| Search missions (Jones, Klinkner 2008) and cross-session tasks | a pause does not end a line; lines interleave and return | built on search logs without videos or chats |
| Four phases of interest (Hidi, Renninger 2006) | interest is triggered, maintained, emerging, well developed, and can go dormant | made for education; one study notes limited empirical support |
| Curiosity as networks (Lydon-Staley and others 2021) | steps as a graph; some people build tight graphs, some loose ones; neither is better | Wikipedia only; styles must not become labels stuck on a person |
| Memory search as foraging (Hills and others 2012) | stay in a patch, then switch | a plain random walk can look the same: always compare with a simple baseline |
| ACT-R base-level activation | one number for how alive an interest is | not shown for web interests; it is a starting formula, to be tested |
| Weighted log-odds (Monroe and others 2008) | find the quality that sets a path apart from the person's usual words | needs enough text |
| Selective prediction, conformal methods | say nothing when unsure, with a measured error rate | assumes new days resemble the labelled ones; check again when they do not |

The eight bridges are our own grouping, made from one person. They are a hypothesis, not a finding.

## 3. What exists and what is missing

| Part | Exists | Missing |
|---|---|---|
| Steps, raw | `record.py` tables `item`, `typed`, `moves`, `history` | one common list of steps; `trail.py`, `paths.py` and `chats.py` each build their own |
| Who opened what | clicks in `moves` | `browser_history.py` reads only `from_visit`; browsers often put the source in `opener_visit` |
| Seen before | `ideas.py` | used as a hint in the link score |
| Subject nearness | `semantic.py` (local embeddings) | kept, as one hint among several |
| Qualities | `paths.py`, 20 fixed word lists | open list, learned per person and language |
| Links by an online model | `trail_links.py`, ordinary searches only | its answer treated as a hint, not a verdict |
| Interests over weeks | nothing | `interests.py` |
| Measuring | samples per feature | one labelled set and one score for all of it |

**One authority.** The result of this work replaces the separate link logic in the trail and the paths; the pill,
`/trail`, `/record` and goals all read from it. A second opinion living beside the first is how things got out
of step before.

## 4. The machine, piece by piece

### 4.1 One list of steps (`dhriti/steps.py`, reads only)

`step = {id, at, private, surface, kind: search|video|question|page|offer, text, says, tab, opener, secs}`

`says` is what the page or answer said about itself. Rules: repeated loads within a day are one step; an open
tab that is looked at again is a `return`, not a new step; advertisements and automatic playback are marked and
never count as a choice; private steps never touch ordinary ones.

### 4.2 Which step led here (`dhriti/links.py`)

Facts first. A recorded click or opener settles the parent and no formula may overrule it. A correction by the
person stands above everything.

Otherwise every earlier step *i* that could be the parent of step *j* gets a score from hints that can each be shown:

```
s(i,j) = b0 + w1*seen + w2*names + w3*quality + w4*subject + w5*asks + w6*same_tab + w7*recent + w8*model

seen     1 if the words of j stood on the page or in the answer of i (ideas.py)
names    shared names, each weighted by rarity: sum of log(N / n_name)
quality  overlap of qualities, weighted the same way
subject  cosine of the local embeddings
asks     j is a question and i has the thing asked about
recent   exp(-(t_j - t_i) / tau), so it fades and never cuts off
model    the online model's proposal, 0 or 1; absent for private steps and video titles
```

`P(parent = i) = exp(s_i) / (exp(s_none) + sum over k of exp(s_k))`

"None" is always a candidate, so a step may start fresh. Candidates: the last 40 steps of the same privacy, plus
the best 5 older ones by rare name or quality, so that something from weeks ago can be found again. Only what Dhriti saw itself counts as earlier.

A link is stated only if the best is well ahead of the second. If nothing earlier fits, the step is `new`; if two fit equally, "maybe".
Starting weights are set by hand and shipped, so it works on the first day. The designers may fit them by logistic regression over the candidates (which one was the parent), with a pull towards the
hand-set values. That is a page of plain Python, needs no package, and each weight can be read and questioned.

Why not a large model alone: it cannot see clicks and openers, tells a neat story when there is none, may not
receive private steps, and has a small daily limit. Why not rules alone: they fail on wording and on other
languages. Together, each hint covers what the others miss.

### 4.3 Several lines at once

Keep all open lines, not only the last. Each step joins the line of its parent. A pause ends nothing; it only
lowers `recent`. Music that plays while other steps go on is `beside`. A run of short looks without a shared
name, quality or question is `next-in-line`: passing time, and not a path.

### 4.4 What carried it across

Decided in this order; the first with enough evidence wins, and the runner-up is kept:

1. `offered`: the clicked thing stood in a suggestion or recommendation
2. `half-memory`: three or more rewordings in one sitting, growing longer, ending in a name that was in none of them
3. `question`: the step asks something about its parent
4. `see-it-done`: same thing, from text to video, or "how to"
5. `keep-near`: wallpaper, case, ringtone, print, download of something already liked
6. `name`: a rare shared name, or two names joined by a third (maker, actor, composer)
7. `quality`: a shared quality without a shared name
8. otherwise "not sure"

An offer can also hold a name or a quality, so `offered` is stored as how it was opened and a second label may stand beside it.

### 4.5 Qualities without a fixed list

Three sources, strongest first: the person's own words ("something with the same mood as"), an answer they gave
on `/record`, and words the pages use. For the last, compare a path with everything else the person looks at:

`z(word) = (log-odds in this path - log-odds elsewhere, smoothed by overall use) / its standard deviation`

Words with `z > 2` on at least three pages of at least two sites are candidates. Similar words are grouped by the
local model. The 20 lists stay as a starting set. Dhriti offers the word; only the person confirms it as what they liked.

### 4.6 The life of an interest (`dhriti/interests.py`)

An interest is a set of linked lines across days. How alive it is:

`A = ln( sum over visits of (days since visit) ^ -0.5 )`

| Stage | First rule to test |
|---|---|
| touched | seen on one day |
| followed | two or more days, or five or more steps |
| deepening | recent visits bring rarer names than before, or go from the thing to its maker, or raise own questions |
| shelf | visited on many days, hardly any new names |
| making | code, orders, plans, exercises (`doing.role`) |
| asleep | `A` below the person's own usual level |
| awake again | a visit after being asleep |

The first day Dhriti saw something is not where the interest began; it says "since I have seen it", never "new interest".
`asleep` and `shelf` are not used before there are enough days to know the person's usual rhythm.
Stages describe an interest, never a person. A shelf is left alone: no suggestions, no remark about drifting.

### 4.7 Asking

At most one question a day. Ask where the answer teaches most:

`value = how unsure * how often this kind of case occurs * whether an answer would change anything`

Ask about the path, offer two or three possible bridges and "none of these", never a purpose as a claim. Not asked:
private steps, anything on the shelf, anything already answered. No answer is a fine answer and is not repeated.

### 4.8 What is learned, and where it lives

| Kind | Example | Kept after "Finish the teaching" |
|---|---|---|
| General | weights, thresholds, how bridges are recognised | yes, may go into the repository once it holds no text |
| Personal habit | how often each bridge occurs, usual pause length | yes, on the laptop only |
| Personal content | names of interests, words of qualities | no. Decided 2026-12-24: interests stay past the 90 days as recurring words, days and counts, never from private windows or touched by a listed word; finishing or deleting the record deletes them |
| Raw | steps, pages, answers | no |

### 4.9 Growing, from the first day on

What it may say depends on what it has seen, not on the calendar. The numbers are first values to test.

| It is | It has seen | It may |
|---|---|---|
| **new in the house** | nothing yet | note steps, link clicks, mark `new`; say nothing about the person |
| **noticing** | 3 days | show lines of a day and what carried them |
| **recognising** | the same line on 3 different days | say "this again", "deeper than last time" |
| **knowing the rhythm** | 3 weeks | tell shelf, asleep, awake again; know what is usual at which hour |
| **guiding** | lines the person has confirmed, and a wish or goal they stated | suggest and notify, see below |

One right / wrong on a line it shows is the only teaching, always optional. A wrong mark lowers the hint that
misled it, for this person only.

**Suggestions and notifications come last.** They need a line that is clear, a moment that fits and a reason the person
gave (a goal, a promise, a parked thought). Silence is the rule (`nudge.py`). Never suggested: more of a shelf, or
anything just because it resembles what was watched. That is what the sites already do.

## 5. How we know it works

**Replay from empty.** The main test: an empty Dhriti gets real days one after another, in order, as if living through
them, and is judged on what it says after day 1, 7 and 21, using only what it could have known by then. Test days
are used by the designers only and never loaded into anyone's Dhriti.

**Labelled set.** Steps from days that were not used for tuning, drawn at random across kinds and hours, lines and
returns included. The reader labels them blind, before seeing what Dhriti says. The operator is asked only
about those that are unclear or matter, about 40, not hundreds; one in five without a suggested answer, because
people tend to agree with what is already filled in. A reader's label is an opinion: results are given for all
steps and for the operator's 40 apart. It lives in `<home>`, never in the repository; tests
in the repository use invented walks.

**Split by time**: earlier days to tune, later days to judge. Never two halves of one day.

**Size.** 8 right out of 10 can mean anything from 49% to 94%. 160 of 200 means 74% to 85%. So: 200 steps to tune, 200 to judge, labelled by the reader.

| Measure | Goal | Why |
|---|---|---|
| right parent, when one is stated | 85% | a wrong link is worse than none |
| share of steps where something is stated | 60%, reported beside the first | or silence would look perfect |
| steps put into the right line (B-cubed F1) | 10 points above the best baseline | |
| bridge right, averaged over kinds | 70% | rare kinds count as much as common ones |
| purpose stated as fact | 0 | |

The goals are chosen, not derived; change them only before looking at the judging days.

**Baselines it must beat:** always the previous step; pause of 30 minutes; same word; local embeddings alone; the
online model alone; today's trail. If a simple one is as good, the simple one stays.

**Leave one out:** score again with each hint removed. A hint that adds nothing is deleted.

**Another person.** Weights from one person are called general only after they hold for others who agreed, whose
data stays on their own computer and from which only scores come back. Until then the screen says "learned from you".

### First results (2026-12-24)

Replayed from empty over months of ordinary browser history of one person. A reader named the origin of 231 typed
steps before any code existed: 112 for tuning, 119 later ones as the exam. Texts are not kept, only step numbers
(`<home>/observer_labels.json`; `scripts/replay_observer.py`).

| Exam, 119 steps | all | came from something | new |
|---|---|---|---|
| the step before | 55% | 89% | 0% |
| a pause of 30 min | 74% | 88% | 51% |
| a word in common | 76% | 91% | 51% |
| meaning alone | 84% | 81% | 89% |
| **observer** | **89%** | 88% | 91% |
| observer, when it commits (107 of 119) | **93%** | 90% | 97% |

Without the same words typed again (89 steps): observer 85%, meaning alone 79%, word 69%, pause 67%.

- **Decide the line first, then the step.** Ten papers of one line each got a small share and "new" won. Adding up the shares of a line took the tuning days from 80% to 87%.
- Weights fitted by machine (conditional logit on 462 steps, most of them clicks) did not beat hand-set ones on parts left out (79% against 80%), so they are not used.
- One reader, one person, 119 steps: 89% means somewhere between 82 and 94%. Against "meaning alone" it is 8 steps better and 2 worse: a lead, not a proof.
- Interests: 61 pairs judged blind, 47 right. What is put together belongs together in 26 of 31; it keeps one interest in two pieces more often than it mixes two. Merging pieces is the next step.
- A day of long, dense clicking became one chain of 170 steps. The page therefore begins a line at every jump, and a line no longer wins by its length. The exam has few such days: a gap in it.
- Not measured yet: bridges and stages against a reader, private windows, another person, the result after day 1, 7 and 21.
- The table is the first look at the exam. The version that went live (site names left out of a page's words; at most five steps of a line speak for it) gets 90%, and 92% where it commits (108 of 119); meaning alone 85% there. Later looks are no longer blind, so the first number counts.

Taken over from the operator's other projects: the idea of a refractory time and of pulling thin evidence towards a prior (for asking and for corrections, not built yet). Their code needs a database server and was not copied.

## 6. Order of work

| Step | Work | Go on when | If not |
|---|---|---|---|
| A | one list of steps from what Dhriti sees live; mark returns, advertisements, autoplay, `new`; repair the opener in the history copy, for test days only | a full day read by eye has no missing or doubled step | fix the record first |
| B | the replay from empty; steps labelled by the reader, the unclear ones put to the operator | 400 labelled, 40 of them by the operator | fewer, simpler questions |
| C | baselines and one scoring script | numbers for all baselines | |
| D | link score with hand-set weights, then fitted | beats every baseline on later days | read the misses by kind, or stop and keep the best baseline |
| E | bridges | 70%, and the kinds make sense to the person | merge kinds that cannot be told apart |
| F | interests over weeks, stages | the person recognises 8 of their 10 largest interests and their stages | show only "last seen" |
| G | trail, pill and paths read from it; old link logic removed | a normal week without a wrong claim that annoys | switch back; the old logic stays until this passes |
| H | suggestions and notifications, one kind at a time | the person finds most of them worth it, over two weeks | back to silence |
| I | another person, from empty | same measures hold | say plainly that it is personal |

Each step is used for real before the next begins. A to C change nothing the operator sees.

## 7. Tools

| Tool | Use | Decision |
|---|---|---|
| local embeddings (already there) | subject, grouping of quality words | yes |
| Groq, free, about 100 requests a day | unsure links of ordinary searches, many in one request | yes, as today; never private steps, video titles or AI answers |
| SQLite, plain Python | everything in 4 | yes, the core stays without packages |
| Wikidata | joining names through a maker or actor | later and only if the person agrees: a lookup tells Wikidata the name. First use what the page itself says |
| graph database, vector database, fine-tuning a model | | no: a few thousand steps do not need them, and fine-tuning would bury private text in a model |

## 8. Where this can go wrong

- **Neat stories.** The reader has linked things because they fitted. Hence facts first, "none" always possible, and blind labels.
- **Missing causes.** Memory, a talk, television, the phone. Hence `new`; it is not counted as a jump and not asked about.
- **One person's habits taken as human nature.** Hence step I.
- **Turning into a judge.** Many steps mean nothing. Dhriti describes a move and does not rate it.
- **Too many questions.** One a day at most.
- **Private data.** Everything raw goes at the end; nothing private goes online at any step.

## 9. Sources

- Bates 1989, berrypicking: https://pages.gseis.ucla.edu/faculty/bates/berrypicking.html
- Information foraging, overview: https://en.wikipedia.org/wiki/Information_foraging
- Cross-session search tasks: https://www.cs.virginia.edu/~hw5x/paper/fp067-wang.pdf ; hierarchies of tasks: https://arxiv.org/html/1706.01574
- Four phases of interest: https://www.tandfonline.com/doi/abs/10.1207/s15326985ep4102_4 ; a test of it: https://pmc.ncbi.nlm.nih.gov/articles/PMC5839644
- Hunters and busybodies: https://ideas.repec.org/a/nat/nathum/v5y2021i3d10.1038_s41562-020-00985-7.html
- Memory search as foraging: https://wrap.warwick.ac.uk/51359/
- Repeat consumption: https://archives.iw3c2.org/www2014/program/research-track-10-6
- Base-level activation, outside view: https://arxiv.org/pdf/1306.0125
- Weighted log-odds: https://languagelog.ldc.upenn.edu/myl/Monroe.pdf
- When a model should not answer: https://arxiv.org/pdf/2407.18370

Read as abstracts and summaries, not in full: check the paper before relying on a detail.
