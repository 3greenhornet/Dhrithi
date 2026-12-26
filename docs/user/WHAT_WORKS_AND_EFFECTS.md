# What Works Today & What Each Switch Affects

An honest snapshot so you never assume a half-built feature is finished—or flip a switch without knowing what else it touches.

*(If you want the deeper developer roadmap, architecture notes, or interview stories, those stay in the repo under `docs/` so this in-app guide stays focused on using Dhriti.)*

---

## 1. Feature Status: Done vs. Partial vs. Not Built Yet

| Feature | State | What that means in practice |
|---|---|---|
| **Start, Stop, Repair** | **Done** | `Dhriti.bat`, `Kill-Dhriti.bat`, popup **Repair** / **Check again**, and two-press **Stop Dhriti** in both the popup and Settings (`/tester`). |
| **Testing mode (`Only watch`)** | **Done** | On by default right now. Marks what would be blocked with **Right / Wrong** buttons instead of blocking, blurring, or closing. |
| **Guide & FAQ (`/guide`)** | **Done** | In-app plain-English guide, glossary, troubleshooting, FAQ, switches, and false-positive notes with search. |
| **Commitments (`/goals`)** | **Done** | Full **Add / Done / Keep / Edit / Lift** UI wired into `FocusJudge` and `Observer`. |
| **Shadow pipeline (`/now`)** | **Live (read-only)** | Shows live active lanes, Hawkes link decay, SPRT break/spiral state, AI-chat stance (`participant_study` / `building_concrete` / `meta_validation` with multi-turn inheritance), and **Unrelated — started fresh** button. |
| **One-click Recipes (`/guide#recipes` & `Ctrl K`)** | **Done** | Apply presets together with automatic **Undo** snapshot (never bypasses `LOCKED_OFF`). |
| **Live bar (Hybrid pill)** | **Done (hybrid)** | Squarer `10px` corners, **`Hide tab` / `Hide 1 hr`** for screen sharing, clearer *"You may be branching away —"* phrasing, instant Trail + Observer shadow line. |
| **Vidura Videos & Library** | **Done** | Meaning search, length / Shorts filters, optional **Shuffle** (off by default) + **Reload / Reshuffle**, goal grouping, multi-collection support, and playback progress work. Live named-playlist sync still needs a real run with your YouTube cookies. |
| **Butler notifications** | **Drafts only** | The butler can generate draft wordings for a situation (shown as drafts so you can keep, strike, or change them). It does **not** send notifications anywhere yet—waiting on your `VOICE.md` wording pass. |
| **Observer calibration** | **Needs real data** | Thresholds have been tested on small local samples, not yet over a full messy week of real browsing. |
| **Assessment mode (`Before an exam`)** | **Built — test once** | Popup button and `Exam-Mode.bat` / `Exam-Over.bat` exist and pass automated tests, but you should run one **dry run** before an actual proctored exam. |
| **Suggestions from noticed patterns** | **Held back on purpose** | Waiting until the underlying understanding proves accurate on real days. |
| **Mobile app / multi-laptop sync** | **Not planned here** | Single person, single Windows laptop, Chromium desktop browsers only. |

---

## 2. What Turning Key Switches On or Off Actually Affects

### Turning **Testing: mark, do not block** (`mark_only`) **Off**
*Changes Dhriti from "just watching" to "actively enforcing".*
- **What turns back on:** Site blocking, image-search blocking, explicit-page blocking, day-plan locks, timed sites, and the **Dhriti Guard** Windows task—all at once, using whatever individual settings you kept underneath.
- **How fast:** Browser picks it up immediately or within ~1 minute; **Dhriti Guard** within ~2 minutes (already-open browser tabs may take up to ~15 minutes for policy rules).
- **What does not change:** Your saved list, goals, and notes stay untouched. Turning it back **On** returns to marks-only without losing any rule.

### Pressing **Pause**
*A quiet button—**not** a full shutdown.*
- **What pauses:** Dhriti's active guesses, prompts, and popups stop interrupting you while paused.
- **What keeps running:**
  - Watching & recording switches that you turned on (observer, screen time, trail links, chat record, full record, private record, parked return, evening summary, library sort, etc.) **keep running** through a pause.
  - When real blocking is turned on (testing mode **Off**), **Pause** does **not** remove your own locked site list.

### Pressing **Stop Dhriti** (or running `Kill-Dhriti.bat`)
*Stops the running programs—**not** your browser extension.*
- **What stops:** The background program (`127.0.0.1:7311`), the local model (`127.0.0.1:8765`), and the dashboard.
- **What stays alive:** The **browser extension** stays installed in Brave/Chrome/Edge (and any existing Windows policy rules from **Dhriti Guard** stay until changed or exam mode runs).
- **What happens to your data:** Nothing is deleted. `Dhriti.bat` restores everything.

### Entering **Before an exam** (`Exam-Mode.bat`)
*Made for proctored tests where anything running can get you flagged.*
- Stops background processes and clears active rules/popups as far as Windows/scripts can.
- **One thing it cannot do for you:** Toggle off the browser extension itself from inside a web page—do that manually in `brave://extensions` if the exam checks installed extensions.

### Turning off recording switches (`full_record`, `record_private`, `record_history`, `chat_record`)
- Stops saving new raw text going forward.
- Turning a switch **Off** does **not** by itself delete text already saved earlier. To wipe the saved teaching record too, open **Settings → Record** and use **Finish the teaching**.

### Turning off **`library_sort`**
- Stops fetching public YouTube pages and sending saved video titles out for sorting.
- Your already-saved videos, playlists, and playback progress stay in Vidura.

### Turning off **`trail_links`**
- Stops sending ordinary searches and AI questions out to link your trail online.
- Private windows are **never** sent online regardless of this switch.
- Local trail recording still works.

### **Never stopped** allowlist
- AI chat sites (`chatgpt.com`, `chat.openai.com`, `claude.ai`, `gemini.google.com`, `chat.deepseek.com`) and localhost (`127.0.0.1`, `localhost`) stay reachable so an open conversation or Dhriti's own dashboard is never accidentally locked out.
