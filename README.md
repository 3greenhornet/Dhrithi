# DHRITI

**A local observer that notices what leads to what, keeps what you said you wanted next to what you did, and holds only the promises you tied yourself.**
A personal experiment, in its testing stage. It runs on one Windows laptop. Not a therapist, not a cheerful coach, not a parent.

> Dhriti (Sanskrit धृति: to hold, to bear, to sustain): what holds the line when an impulse tries to break it.

## How far each part is

Five words, used strictly: **planned** (only written down) · **partly** (some of it runs) · **works** (runs and is used) · **tested**
(works, and automatic tests or a labelled exam guard it) · **proven** (weeks of ordinary use without a correction). Nothing here is proven yet.

| Part | State | What it does, and where it stops |
|---|---|---|
| Observer (`/noticed`) | tested | Which search, video, page or question came out of which. Starts empty. 90% of 119 unseen, labelled steps right; the best simple rule gets 85%. Links that only knowledge of the world gives (a film, then the car in it): 11 of 30 unseen, made-up pairs, from an offline encyclopedia (optional, `scripts/build_knowledge.py`). For each line a guess at what it is about, with its reasons (online model, optional; new, not yet judged on real days) |
| Trail (`/trail`) and the pill | works | The older tree of topics; will read from the observer |
| AI chats as lines of thought (`/chats`) | tested | Which question belongs to which line, with every earlier reading |
| The reading of a line, rival readings (`/thoughts`) | works | Two or three readings per line; each new step speaks for, against or for neither; the strongest with "not sure" and the runner-up. On invented people the next step out of ten: 16 of 39 with them, 8 without |
| Your day (`/day`) | tested | Time as audience, asking, handing work to an AI, or in an editor, exercise or document. It cannot see whether something came out of it |
| Convictions and promises (`/word`) | tested | Convictions block nothing. A promise closes only the sites the person named, for the time they named |
| Full record (`/record`) | tested | For teaching only, **off unless switched on**. Everything goes at once with "Finish the teaching"; `tests/test_deletion.py` searches every file for what was in it |
| Blocking: own list, image search, explicit pages | works | Right now in testing mode on the author's laptop: marks instead of blocks ([why, and how to turn it back on](docs/SWITCHES.md)) |
| What it is doing (`/now`, also in the popup) | tested | Each part that works in the background: when it last ran, what came of it, and why when it failed. What you did a moment ago and how it was read |
| Search over everything kept (`/find`) | tested | Plain words over searches, chats, lines, trail, parked thoughts, goals and videos. Private and listed things are only counted. No search by meaning |
| What became of the guesses (helped.py) | works | One line on `/thoughts`: sentences kept, not it or in the person's own words; questions answered or passed over; marks right or wrong |
| Saved videos (`/vidura`) | works | Rows per goal; brings saved things back |
| Contracts, sessions, day window, hash chain | tested | The first version of Dhriti (v0.3 to v0.7), still in the core |
| Suggestions | planned | On purpose the last thing to be built |
| Phones, several computers, other people | planned | |

`docs/IDEAS.md` has every idea with a verdict, `docs/PLAN.md` the order of work, `docs/WORK_LEFT.md` everything still open, `docs/UNDERSTANDING.md` how it follows a line of thought.

## What stays on the laptop

Everything is stored under `~/.dhriti`. Meaning is compared by a model that runs locally. Two switches, off unless switched on or given a key, may ask an
online model: the names and links of ordinary searches and AI questions, and unsure checks against a goal. Never sent: private windows, titles of
videos, answers of an AI, anything a block rule touched. A new installation keeps no texts, chats or browser history until the switches for that are set on the tester page; subjects and times are kept from the start.

## Start

```bash
python -m dhriti.cli init                  # makes ~/.dhriti (DHRITI_HOME overrides)
python -m dhriti.native_host --install     # lets the extension start Dhriti by itself (Windows)
python -m dhriti.app                       # daemon, local model and window
```

Load `extension/` unpacked in Brave, Chrome or Edge (`extension/INSTALL.md`). The switches are at `http://127.0.0.1:7311/tester`: every feature can be
off, watching, or on. The core has no dependencies; the local model needs `pip install -e .[guard]`. On Windows also `pip install tzdata`.

## Rules it keeps

- **A guess never blocks for good.** What a model blocked can be opened on the spot; only the person's own list and promises hold.
- **It says how it knows:** clicked, clear, maybe, or corrected by the person. Something without a visible cause is simply new, and reasons are asked, never claimed.
- **No praise, no shame, no invented numbers** (`docs/DESIGN_LAWS.md`, checked by `scripts/lint_surfaces.py`).
- **Not tamper-proof.** Whoever owns the machine can switch anything off (`docs/FAILURE_MODES.md`).
- **Nothing recorded does not mean nothing done.** A book, a lecture or a walk leaves no trace here.

## Tests

```bash
python scripts/run_tests.py                # everything; needs: pip install pytest pillow
python scripts/lint_surfaces.py
python scripts/check_knowledge.py          # thirty links that need knowledge of the world
```

## Map

```
dhriti/        the core in plain Python, and classifier_sidecar/ (the local model)
extension/     the browser part (Manifest V3)
dashboard/     the pages
integrations/  Windows part, adapters
scripts/       tests, exams, tools
docs/          plan, ideas, design, laws, decisions
analysis/ formal/ experiments/ source-material/     from the first, research-like version
```

Version history: `CHANGELOG.md`.
