# Project Dhriti — the operator's manual

> **Dhriti** *(Sanskrit: धृति)* — *the steadfast faculty that holds the line when an impulse tries to break it.*

State of this manual: 2026-12-26, after the thirteenth wave (the off-switch in the open, this
manual, and before it the false positives and the honest library; now also assessment
mode and the table of every hold). What is open and honest: `docs/WORK_LEFT.md`.
Everything in here describes what the code does today, not what it may do someday.

---

## 1. What Dhriti is — and is not

**It is not** a to-do app, not a habit tracker that shames with streaks, not a subscription
that sends your history to a server.

**It is** an externalised will for one person on one Windows laptop: a local program that
watches what you do, keeps a plain record, holds the boundaries you asked for, and keeps
what you saved so it can be found again. It runs on your machine (the address is
`127.0.0.1:7311` — only your own browser talks to it), and it never blocks, hides or
nags about anything you did not ask it to.

Three things it is built around:

- **The record** — what you were on, step by step; what repeats; where the time went. Facts, never judgement.
- **The word of yours that holds** — goals, convictions, promises, and the thoughts you park for later.
- **Vidura, the library** — everything you saved (liked, watch later, each named playlist), findable by what it is about.

## 2. What works today — and what is held back on purpose

**Blocking is in testing mode since 2026-12-24, at your own request.** Dhriti marks a page
with a frame and the reason, and blocks nothing. Marks carry Right / Wrong buttons so the
marks can be judged before anything real blocks again. Everything that blocks, blurs, folds
or closes is held by this one switch.

**Turn blocking back on**, any one of these:

1. The Dhriti icon in the browser → "Turn blocking on".
2. Settings (`http://127.0.0.1:7311/tester`) → "Testing: mark, do not block" → Off.
3. `python -m dhriti.cli tester set mark_only off`

The browser follows at once or within a minute; the Windows part within about two minutes.
This is your decision to make — no AI makes it for you.

## 3. Start, stop, repair — the three you will need first

### Start
Double-click **`Dhriti.bat`** in the project folder. It starts the background program (the
daemon) silently and opens the app window, and it registers — quietly, no admin — the
launcher that lets the browser's Repair button start Dhriti by itself (see Repair below).
`Launch-Dhriti-App.bat` does the same in a console window, because some things must be seen
while it starts; **closing that black window stops Dhriti with it** — `Dhriti.bat` has no
window and no such trap. What runs: the daemon on port 7311, the local model on port 8765,
and the dashboard. Tip: right-click `Dhriti.bat` → Send to → Desktop, so it is one click away.

### Stop
- **In the browser**: the Dhriti icon → at the very bottom of the popup,
  **"Stop Dhriti"**. Press it twice (the first press only asks again, so a stray click
  cannot stop it). The daemon and the local model shut down cleanly; the popup then says
  *Stopped. Dhriti.bat starts it again.*
- **In the dashboard**: Settings (`/tester`) → Help → **"Stop Dhriti entirely"** — two
  presses, the same clean stop. Honest note: this page goes with the program, so the
  confirmation you are used to may not appear; that is what stopping means here.
- **Without a browser**: double-click **`Kill-Dhriti.bat`**. It force-stops every Dhriti
  process and frees ports 7311 and 8765. Nothing of yours is deleted by stopping.

### Repair
**Where the button is:** the Dhriti icon in the browser — top right, beside the address
bar. In Brave, Chrome and Edge an extension that was not pinned sits behind the
**puzzle-piece icon**; open that once and pin Dhriti, and the icon is always there
afterwards. The button is the popup's last line — the health line — after the scroll.

When everything works it says so, with a **"Check again"** button — press it any time to
reconnect and reload everything. When something is down, the same place shows the fault
and a **"Repair"** button: daemon not running, local model not running, private windows
not covered, or the Windows lock stopped updating.

**What Repair really does:** it reconnects — and when the background program itself is
stopped, it starts it again, by itself, through the launcher that `Dhriti.bat` registers.
The extension even tries this at browser start and once a minute, so a dead program
usually comes back without a click. When Repair says the launcher is not registered:
run `Dhriti.bat` once, or start Dhriti from the folder.

**"Dhriti does not answer" on a page** means the background program was not running at
that moment. The page stands on what it last heard — the time is written in the message —
renews itself within seconds of the program's return, keeps asking meanwhile, and loses
nothing. The popup's "Everything is working (14 things tested today)" is the day's
self-check, a different thing from the right-now check; both speak to the same program.

Two rules of thumb: **after an update Dhriti needs about a minute** before it answers
again — wait before repairing; and if a page stays silent after Repair and `Dhriti.bat`,
report it in Settings → Notes (or the popup's note box) so a fix can be written.

### Before an online exam (assessment mode)
An online assessment may demand a laptop with no popups, no extensions and nothing
running in the background — any of it can get you eliminated. Three things make the
laptop exam-safe, and one of them cannot be done from inside the browser: the
extension itself (its rules — your locked list, image search — hold even while Dhriti
is stopped, because that is what they are for; only the extension's own switch ends
them).

**In the browser (the short way):** the Dhriti icon → at the bottom, **"Before an
exam"** → press twice (the first press only asks again). It stops the background
program the clean way and opens the browser's extensions page on Dhriti: turn the
switch off there, close and open the browser once — done.

**From the folder (the complete way):** double-click **`Exam-Mode.bat`** in the project
folder. It does the same stop, force-stops anything left, and — if the Windows lock is
installed (a timed site says "still locked in Windows") — pauses its task and takes
its rules out of the browsers; Windows asks permission once, say Yes. Then the
extension switch, as above.

**After the exam:** double-click **`Exam-Over.bat`**. The Windows lock returns (within
two minutes) and Dhriti starts again; turn the extension back on, and everything is
exactly as it was. Nothing is deleted by any of this — no data, no settings, no lists.
One honest word: this has not yet been tried in a real proctored exam — do one practice
run before the first real one.

### When something holds you, and where the button is
Every hold in Dhriti has its button, and none is open-ended without one. The whole list:

| What holds | How long it holds | The button |
|---|---|---|
| A mark on a page (testing mode) | while the page stands | Right / Wrong, on the mark itself |
| Blocking, when it is on | until its reason is gone | the mark says what, check, why, who, when and "To change"; the popup's note box reports a wrong one |
| The locked list (your own sites and words) | until you take one off | Settings (`/tester`); after taking one off, the Windows part follows within a day — an impulse cannot talk its way out |
| Timed sites | the minutes you granted | the popup: Release, Close now, or take the site off the list |
| A promise (the mast) | until its named end, at most 14 days | by its knot: "reason" opens for 30 minutes when you write why, "wait" opens 20 minutes after asking, "hold" does not open — and "end this promise" on Your word ends any of them for good |
| A sealed day | while the day's plan stays sealed | Settings: "Open a sealed day for 30 minutes" (a reason of ten letters or more, written to the log) |
| Pause | until you turn it on again | the popup: Turn on |
| The Windows lock | follows its switches | Settings switches reach it within about two minutes; the popup's Release frees a timed site; `Exam-Mode.bat` pauses it for an exam, `uninstall-guard.ps1` removes it for good |

## 4. The browser extension — your remote control

### The pill (the small bar on pages)
It follows your line of thought while you search, read AI chats or watch videos: the topic
of the moment, how it stands to the one before (same, close, a jump), and where a jump
came from. The arrows carry their evidence: **solid = a click or your own correction,
dotted = a guess, none = not known** — a link Dhriti does not know is not drawn at all.
"It came from …" lets you choose the right origin yourself, and the correction is saved
the same way. After three jumps away from the goal it may ask once — once per stretch, and
never again until something new happens. Its gear turns only while it is actually
thinking; it never opens by itself.

### The popup (the Dhriti icon)
From top to bottom:

| Part | What it does |
|---|---|
| **Pause / Turn on** | Pause lifts Dhriti's *guesses* for a while (blur, page checks, focus limits, focus reminders) — never your own locked list, and watching goes on. |
| **Testing section** | While blocking is in testing mode: "Turn blocking on" (see section 2), and **Undo** puts every block back into testing mode — only right there, only now. |
| **Goals** | Add a goal for today (Enter), mark one Done (with what it came to), or drop one (✕). |
| **Park** | "Write it down for later, then Enter." A parked thought is kept, with a list of the open ones. |
| **Sites that ask for time** | The timed sites: Release, Close now, or take a site off the list; add one by typing it. |
| **More for this page** | "Block this site", "Mark a wrong picture", and the last search with **Should be allowed / Should be blocked** — this is how you teach it. The note box ("Something wrong here?") lands on the Settings page. |
| **Before an exam** | Two presses: stops the background program cleanly and opens the browser's extensions page on Dhriti, where the one switch stands that ends the browser's part. `Exam-Mode.bat` in the folder does all of it, Windows lock included. |
| **Footer** | The health line with **Check again / Repair** (section 3) and **Stop Dhriti**. |

### The mark and the banner
- In testing mode, a page that would have been blocked gets a frame with the reason
  (What / Check / Why / Who / When / To change) and Right / Wrong buttons on the mark.
- When you search for something you already saved, a small banner can appear:
  **"You saved N related items"** with the collection in brackets (Liked, Watch later, your
  named playlists) and a +N expander. It claims only what the title, channel, a learned
  subject or your own label says — a word found only in a description is at most a weak
  maybe, shown only when you ask. A greeting ("hello") is never treated as a subject to
  judge; punctuation-only searches return nothing.

## 5. The five places and every page

The menu has five places; under each, its pages. Ctrl+K goes anywhere on any page.

### Today
| Page | What it is, what you do |
|---|---|
| **Today** (`/day`) | The day's page: today's plan and goals (write the plan, add goals), where your thoughts went, and **Waiting for you** — parked thoughts that stand open, one click to make one a goal. |
| **Where the time went** (`/time`) | The honest hours: the week, patterns, programs and sites, subjects, one after another. Facts in plain words, no judgement in them. |
| **Timer** (`/timer`) | A plain timer: how long, what happens when it is over, a sound meanwhile. |

### Thoughts
| Page | What it is, what you do |
|---|---|
| **What you were on** (`/thoughts`) | Your lines of thought: what you were on, how it went step by step; the strongest reading of each line with its sureness and the runner-up; the ledger of what helped; the day's requests. |
| **Map of weeks** (`/map`) | Weeks side by side, the same as a list, the week in plain words (what grew, what came back, what was put off), and where the thread was lost, with its day. |
| **Step by step** (`/noticed`) | The observer's steps: how the day went, lines of thought, what you come back to, what carries you onward. |
| **AI chats** (`/chats`) | Which question belongs to which line, with every earlier reading; and each AI answer judged against its question — whether it merely agrees, is shown or only claimed, seems to have answered. Private included, laptop only. |
| **Trail** (`/trail`) | The older tree of topics, with the marks and branches. |

### Library
| Page | What it is, what you do |
|---|---|
| **Videos** (`/vidura`) | The home of your library: **Picked from your interests** (a section per shelf — art, music, entertainment, craft, and the study shelves too — chosen differently each day) and **Worth returning to** (the oldest thing waiting in each of your lists, so the relaxation video buried under two hundred newer likes is found without scrolling). Every card shows its collections. Playing respects your focus: a "may I play" check and, when time was earned, "10 more minutes". |
| **Everything saved** (`/library`) | The whole library: search (by words or by meaning), the From filter (by collection: Liked, Watch later, each named playlist), statuses (unopened / done / archived), "Do it today", and the facet corrections it learns from you. The **Sync** button imports your Liked, Watch Later and your named playlists. |
| **Parked** (`/parked`) | The parked thoughts with their state and, when given, their window (section 6). |

### Goals
| Page | What it is, what you do |
|---|---|
| **Plan and goals** (`/goals`) | Today's plan and goals, what the days held week by week, finished ones — and what you say matters: each goal with the pieces near it in meaning, the hours each took, the stand the work reached. |
| **Your word** (`/word`) | **What you stand for** (convictions — they block nothing by themselves, they are your word on record) and **The mast**: promises you tie for a named site and a named time. A promise holds even while paused; a conviction never blocks. |

### Settings
| Page | What it is, what you do |
|---|---|
| **Settings** (`/tester`) | The switches: testing mode, pause, every part's setting, the self-check, notes (what you noted from the popup lands here), how it looks, what it sees and keeps. `python -m dhriti.cli tester status` shows the same in a terminal. |
| **At work now** (`/now`) | What Dhriti is doing this minute (every self-running job reports here in plain words, also when it fails), the pulse, and **the butler, drafted**: the week's situation in several wordings — keep one, strike one (a struck one is never said again); nothing is said anywhere until a wording is kept. |
| **Record** (`/record`) | The full record, off unless switched on, for teaching only. **"Finish the teaching"** deletes everything raw at once, here and in the daily copies; nothing does this by itself. |

### The quiet pages
- `/dashboard` — **Pictures**, the opening page with the painting.
- `/find` — one box that searches what you searched, asked, saved and parked.
- `/poem` — a poem, for the moment between.
- The extension's own pages: the mark on a page, and this popup.

## 6. Parking, held for a goal, and windows

A thought parked while a goal stands open is **held for that goal**: it comes back once,
together with the goal's finish — not one by one, not as a stream. A parked thought can
carry a **window** you name: "" (with the goal's finish), "evening" (only in the calm
hour), or "HH:MM" (not before that hour of the day). A goal carried for days is asked
about once — keep or off — and never nagged about.

## 7. The library, and getting your playlists in

One video keeps **many collections** at once: Liked, Watch Later, and each named playlist
are memberships of one item, and the origin is never rewritten. (Until 2026-12-26 a liked
video was mislabelled "Watch Later Queue" on the recall card — that is fixed, with a test
holding it.)

To import: the **Sync** button on Everything saved, or
`python sync_playlist.py` in a terminal. Your named playlists (Music, Entertainment, …)
arrive through your channel's playlists tab; the channel is learned from the Liked export
where possible, or taught once with `--channel @yourhandle` (remembered). `--playlist`,
`--playlists-only`, `--no-playlists` cover the rest. Search is hybrid: words, learned
subjects and meaning fused together — "art" finds sculpture, sumi-e and oil painting;
"hello" finds nothing.

## 8. What it sees and keeps — privacy, plainly

- Everything lives in **`~/.dhriti`** (unless `DHRITI_HOME` says otherwise): SQLite
  databases, daily copies, the caches. Nothing goes to a server; the dashboard talks only
  to `127.0.0.1`.
- The local model (port 8765) does the watching. **Groq (online) is used only for the
  parts you agreed to** — linking ordinary searches and AI questions (`trail_links`), and
  sorting the public pages of saved videos (`library_sort`) — and never video titles, AI
  answers, private windows or blocked text. Nothing goes online before somebody agrees; a
  new installation starts with all of these off.
- The full record (exact words typed and opened) is **off unless you switch it on**, for
  teaching only; "Finish the teaching" deletes it all and switches it off.
- The request diary counts what was asked and how much was answered without asking —
  one line on `/thoughts`.

## 9. Frequently asked questions

**Q: How do I turn Dhriti off completely?**
The popup's last line, "Stop Dhriti", twice — or `Kill-Dhriti.bat`. After Stop, the daemon
and the local model are gone; the extension stays in the browser but nothing answers it
until you start again with `Dhriti.bat`.

**Q: An online assessment is coming, and it must find nothing running.**
"Before an exam" in the popup, twice — then the extension's own switch off, and the
browser closed and opened once. Or `Exam-Mode.bat` in the project folder, which does
all of it, the Windows lock included. After the exam: `Exam-Over.bat`. Section 3 has
the whole thing.

**Q: Something is holding me and I cannot find the button.**
The table in section 3 ("When something holds you") is the whole list: every hold,
how long it holds, and its button. The strongest one is the sealed day, which opens
for 30 minutes from Settings with a written reason.

**Q: Where is the Dhriti icon? I cannot find any Repair button.**
Top right of the browser, beside the address bar. When it is not pinned, it hides behind
the puzzle-piece icon — open that once and pin Dhriti. The Repair / Check again button is
the popup's last line, the health line, after the scroll.

**Q: The dashboard said "Dhriti does not answer", but the popup said everything works.**
Both speak to the same program on this laptop. A page stops renewing while the program is
down — the message carries the time it last heard — and renews itself within seconds once
the program is back; "Everything is working (14 things tested today)" is the day's
self-check result, not a right-now claim. The usual story: the program was down for a
while and came back (Repair starts it by itself — see section 3).

**Q: Why does nothing get blocked?**
Blocking is in testing mode (your request, 2026-12-24): pages are marked with the reason
and Right / Wrong buttons instead. See section 2 for the three ways to turn it back on.

**Q: Pause, Stop, testing mode — what is the difference?**
Pause lifts Dhriti's guesses for a while (your own locked list stays). Stop shuts the
whole program down. Testing mode turns every blocking, blurring, folding and closing off
at one switch, with marks instead. None of the three deletes anything.

**Q: The pill says "New, or I do not see the link." What does that mean?**
It means exactly that: the step is new, and Dhriti will not guess an origin it does not
know. Solid arrows are clicks or your corrections, dotted arrows are guesses, and nothing
is drawn when the link is not known.

**Q: A search showed "You saved N related items". Where are they?**
On Videos and Everything saved, in the collections named in brackets. The banner claims
only what a strong field says (title, channel, a learned subject, your own label);
matches found only in a description are weak and shown only when you ask.

**Q: My liked videos used to say "Watch Later Queue".**
Fixed on 2026-12-26: one video keeps many collections and every card says where it lives.

**Q: How do my named playlists get in?**
Sync (section 7). If your channel is not learned from the Liked export, teach it once:
`python sync_playlist.py --channel @yourhandle`.

**Q: "Dhriti does not answer" on a page.**
After an update it needs about a minute — wait first. Then the popup's Repair (Check
again). If it is truly stuck: Stop (or Kill-Dhriti.bat) and `Dhriti.bat` again.

**Q: Is it sending my data anywhere?**
No, except the agreed Groq parts (section 8) — never video titles, never AI answers, never
private windows, never blocked text. The record of exact words is off unless you switch it
on, and "Finish the teaching" wipes it.

**Q: How do I teach it a search was right or wrong?**
The popup → More for this page → the last search, "Should be allowed" / "Should be
blocked". On the mark itself: Right / Wrong.

**Q: Something looks wrong on a page.**
The popup → More for this page → the note box. It lands on the Settings page under notes.

**Q: What is "the butler, drafted" on /now?**
The week's situation in several wordings. Keep one, strike one (a struck one is never said
again). Nothing is said anywhere until a wording is kept — that pass through VOICE.md is
one of the decisions that stand open for you.

**Q: Can I trust the numbers (the exams)?**
The honest ones are printed with them: the readings' next-step exam is 16 of 39 on
invented people (8 without), and the exam on held-back real days still waits — the eight
skipped tests in the suite are those waits. Nothing that waits for real days is let loose
on real days.

**Q: Where is everything kept?**
`~/.dhriti` — databases, daily copies, caches. Copy that folder and you have your data.

**Q: Where do I read what is still open?**
`docs/WORK_LEFT.md` — one list, kept honest. The next section is its short form.

## 10. What is not there yet (the short, honest list)

- The readings exam and the sentence judgement on **held-back real days** — then the pill
  may read from them.
- The **real sync run** on your machine (channel auto-learn, named playlists) — needs your
  cookies to confirm.
- The **interest sections on a real library**; the three-item minimum is a first guess.
- The banner's relevance is word-level; a measured threshold on real days can replace it.
- **Four decisions stand open for you**: the readings exam on real days, the VOICE.md pass,
  the switchboard scope, ending testing mode.
- The pill still reads the older of two minds (90 fixed subjects); the observer is not
  wired into it yet. /trail and /thoughts are two pages still.
- The hypothesis engine (`/api/hypotheses`, six rival stories about an off-focus moment)
  reasons and never interrupts; nothing feeds from it into any word yet — deliberately.

## 11. Words used in Dhriti

**Cold state / hot state** — deciding while calm; Dhriti holds the line when the hot
state argues. **The pill** — the bar that follows your line of thought. **A line of
thought** — steps that belong together, with a reading and a stand. **The readings** —
rival readings of a line, each new step for, against or for neither; one source is one
witness. **Vidura** — the library of what you saved, named for the plain-speaking
counsellor. **Collections** — Liked, Watch Later, each named playlist: many lists, one
item. **Parked** — written down for later, held for its goal, given a window. **The mast**
— a promise tied now, held until its end. **Testing mode** — marks instead of blocks, so
the marks can be judged. **Dhriti's home** — `~/.dhriti`, where everything lives.

---

*The design laws behind all of it: `docs/DESIGN_LAWS.md`. The plan: `docs/PLAN.md`.
The open work: `docs/WORK_LEFT.md`. This manual is kept with the code; when the code
changes its wording, this file follows.*
