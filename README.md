# DHRITI

**A local observer that notices what leads to what, holds what you said you wanted next to what you actually did, and enforces only the promises you tied yourself.**

Runs locally on one Windows laptop. Not a therapist, not a cheerful coach, not a parent.

> *Dhriti* (Sanskrit धृति: to hold, to bear, to sustain): what holds the line when an impulse tries to break it.

---

## Architecture at a Glance

```mermaid
flowchart LR
  B["Browser Extension (MV3)<br/>searches, pages, chats, videos"] --> D["Local Daemon<br/>bridge.py (:7311)"]
  D --> O["Observer<br/>observer.py + links.py + readings.py"]
  D --> F["Focus & Safety<br/>focus.py + intent.py"]
  D --> V["Vidura Library<br/>multi-collection + RRF (FTS5 / BM25 / vectors)"]
  O --> C["Commitments & Patterns<br/>dateparser · tldextract · PrefixSpan BIDE"]
  F --> H["Rival Hypotheses<br/>hypotheses.py (6 stories, contrarian kept)"]
  O & F --> G["Speaking Gate<br/>values.py + nudge.py cooldowns → butler.py (drafts)"]
  F & O & V -. "optional, Groq-only" .-> L["LLM Switchboard<br/>llm.py + caching.py (disk cache & diary)"]
```

---

## Screenshots (21-Day Simulated Showcase)

*Captured from an isolated, fictional 3-week simulation (`scripts/capture_showcase.py`) — zero personal data.*

### Today — Daily Briefing Card & Honest Role Ribbon
![Today page with honest daily briefing card and oldest saved gem](docs/screenshots/day-briefing.png)

### Your Word — Framed *Ulysses and the Sirens* ("The Mast")
![Your word page with framed Ulysses and the Sirens painting](docs/screenshots/word-mast.png)

### Poem on Chimes — Straight Vertical Chains & Varied Stanza Gaps
![Poem on chimes with Spring Quiet and interactive cloth](docs/screenshots/poem-chimes.png)

### What You Were On — Day Tree, Branching & Provenance
![What You Were On day tree](docs/screenshots/thoughts-tree.png)

### At Work Now — Rival Explanations & Read-Only Shadow Pipeline
![At Work Now showing Rival Explanations and Shadow Pipeline](docs/screenshots/now-shadow-hypotheses.png)

### Map of Weeks — Multi-Week Topic Web (Cytoscape)
![Map of Weeks topic web](docs/screenshots/map-weeks.png)

### In-App Guide & FAQ — One-Click Recipes with Undo
![Guide & FAQ One-Click Recipes](docs/screenshots/guide-recipes.png)

### In-App Guide & FAQ — Intentions → Reality Audit
![Guide & FAQ Intentions Audit](docs/screenshots/guide-intentions.png)

---

## How Far Each Part Is

Five words, used strictly: **planned** (written down) · **partly** (some runs) · **works** (runs and is used) · **tested** (automated tests or a labelled exam guard it) · **proven** (weeks of ordinary use without correction). *Nothing here is proven yet.*

| Part | State | What it does, and where it stops |
|---|---|---|
| **Observer** (`/noticed`) | tested | Tracks which search, video, page, or question came from which. Starts empty. **90% of 119** unseen labelled steps right (best simple rule: 85%). World-knowledge links: **11 of 30** unseen pairs via optional offline Simple English Wikipedia (`scripts/build_knowledge.py`). |
| **Living Hypothesis** (`/thoughts`) | tested | 2–3 rival readings per line; each step speaks for, against, or neither; one source = one witness; thin evidence pulled toward "not sure". Exam (`scripts/check_readings.py`): **17 of 39** with readings (`FIT = 0.58`) vs **8 of 39** without. |
| **Common Evidence Layer** (`evidence_layer.py`) | tested | Strict **Observation ≠ Interpretation** contract (`EvidenceRecord`), `sensor_quality` (`captured`/`partial`/`inferred`/`missed`/`excluded`/`unknown`), `attention_level` (`available`/`visible`/`engaged`/`understood`), 8-stage `graduated_policy()` with explicit abstention, and measurable `TrustLedger` (`trust.json`, `/api/evidence/recent`, `/api/evidence/feedback`). |
| **Unified Attention Pipeline** (`pipeline.py`) | tested | Conducts `entry_focus`, 4-lane routing (`lanes.py`), multi-parent Hawkes links (`trail_decay.py`), per-lane Wald SPRT (`drift_sprt.py`), `breakpoint.py`, `calibrate.py`, and **algorithmic `swipe_feed` isolation** (Shorts / Reels / TikTok / Reddit home feeds never pollute lanes or springboarding). Read-only shadow mode with independent `local_sim` vs `goal_sim`, real embeddings, and persistent `<home>/shadow_state.json`. |
| **Rival Off-Focus Stories** (`/api/hypotheses`) | tested | Six deterministic explanations (including the contrarian *Dhriti may be misreading this*), **date-scoped (`YYYY-MM-DD::goal`)**, using **typed behavioral verification** (`provenance`, `returned_to_goal`, `goal_sim`, `local_sim`, `dwell_s`, `stance`, `mark_wrong`) with strict token-overlap fallback only when `meta` is absent. Exposes `predictions`, `assumptions`, `discriminating_test`, and `falsification`. |
| **AI Stance & Honest Time** (`prompt_stance.py`, `doing.py`) | tested | Multi-turn stance inheritance across `"next?"`/`"ok"`/quiz replies. Separates **`Doing & studying`** (editors, online compilers, webpage-title compiler detection without storing raw titles, AI study sessions), **`Delegated to AI`** (`Antigravity`, `Claude Code`, `Cursor`, `Windsurf`, `chat.z.ai`), **`Asking & talking`** (general chats, `meta_validation`, Dhriti itself), and **`Audience`**. Skips `#shorts` / `Movie Explain` entertainment noise. |
| **AI Chats** (`/chats`) | tested | Groups exchanges into lines of thought, keeping every earlier reading. Private chats stay local only and use **`ruptures`** (`Pelt` RBF change-point detection) over local embeddings to catch mid-chat subject shifts with zero LLM call. |
| **Commitments** (`/goals`, `/api/commitments`) | tested | Multi-area upcoming matters (e.g., an interview and its prep areas). Primary date parsing via **`dateparser`** (`languages=["en"]`, `1.88 ms/call`); minutes accumulate automatically from non-private `Observer` steps; `done` is only the person's word. |
| **Patterns** (`/map`, `/api/patterns`) | tested | Keeps observation, interpretation ("it may be chance" under 3×), and authority separate. Uses cached offline **`tldextract`** (plus user-tied `promises.py` sites) and **`PrefixSpan` + BIDE (`closed=True`)** to mine maximal recurring sequences without redundant sub-patterns. Strikeable on `/map`. |
| **Saved Library** (`/vidura`, `/library`) | tested | Multi-collection model (`Liked`, `Watch Later`, and named playlists via `sync_playlist.py` + `yt-dlp` with **safe stale-membership pruning** `reconcile_collection()`). **`/api/vidura/semantic/search`** serves **hybrid RRF (`lex,sem,struct`)** live. Daily cached MMR `interest_sections()`, true **`saved_at`** oldest-item rotation, and a unified **`All saved`** home feed with optional `Shuffle` / `Reshuffle` (off by default). |
| **False-Positive Hardening** | tested | Search banner fires only on strong-field matches (never description-only words or stop-word queries); greetings skip seed anchors and the online referee; ChatGPT's chat-history sidebar is never hidden (`tests/test_false_positives.py`). |
| **Groq-Only LLM Switchboard** (`llm.py`) | tested | One zero-dependency router enforcing **Groq-only** (no silent OpenRouter/OpenAI fallback for user text), IPv4-first HTTPS, 429 cooldown rotation (`gpt-oss-120b` / `gpt-oss-20b`), fingerprint disk caching (`answers.sqlite3`), and persistent request diary (`requests.sqlite3`). |
| **Speaking Gate & Butler** (`/now`, `/tester`) | works | `values.py` + `nudge.py` cooldowns + `butler.py` (English manners kept, `sir` + `Mr Bharath` balanced, `lang="te"` slot ready, multi-provider / optional LiteLLM `Butler.speak()` grounded strictly in verified facts with instant drafted fallback). Butler settings live in `/tester#speaks`. |
| **Guided Settings Spotlight** (`/thoughts`, `/map`, `/noticed`, `/now`) | works | Truthful `observer_on` vs `record_on` status with inline underlined switch links opening `/tester#feat-<id>` with a pulsing border spotlight beam. |
| **Selective Capture** (`record_typed.js`, `record_page.js`) | tested | Drops `email`/`tel` inputs and scopes typed capture to search engines, AI chats, and coding/reference sites; trims DOM captures (`12k → 3k` chars, `200 → 40` links/tags). |
| **Convictions & Promises** (`/word`) | tested | Convictions block nothing. Framed *Ulysses and the Sirens* explains "The mast". A promise closes only the sites the person named, for the time they named. |
| **Full Record & Deletion** (`/record`) | tested | Off unless switched on. *"Finish the teaching"* wipes raw DBs, `answers.sqlite3`, `hypotheses.json`, `patterns.json`, and unkept `commitments.json` proposals from `~/.dhriti` and backups (`tests/test_deletion.py`). |
| **Your Day & Time** (`/day`, `/time`) | tested | Daily Briefing card (`/api/day/briefing`: honest ratio + oldest saved Watch Later gem + Butler remark), proactive `"What is this?"` chips on `/time` for *Not clear* items `>= 5 min`, and a deeper low-pass `174 Hz` zen bell on *Open today*. |

---

## Privacy & What Stays on the Laptop

Everything lives under `~/.dhriti`. Meaning comparison runs locally (`classifier_sidecar/`).

- **Never sent online:** private windows, video titles (except saved videos sorted when `library_sort` is enabled), AI answers, and blocked text.
- **Groq-only policy:** `dhriti/llm.py` enforces Groq-only for user text (no silent fallback to OpenRouter/OpenAI).
- **Clean deletion:** `hypotheses.json`, `patterns.json`, `answers.sqlite3`, and unkept `commitments.json` proposals are excluded from daily backups and wiped by *"Finish the teaching"*.

---

## Start

**Windows quick start:** after the repository and Python environment are set up,
double-click `Dhriti.bat` in the repository root. It refreshes the native-host
registration and starts the local app. If the browser popup later reports that
the daemon is unavailable, choose **Repair** in the Dhriti extension popup.
You do not need to remember the commands below for ordinary launches.

Manual / development route:

```bash
python -m dhriti.cli init                  # creates ~/.dhriti (DHRITI_HOME overrides)
python -m dhriti.native_host --install     # lets the extension start Dhriti (Windows)
python -m dhriti.app                       # daemon (:7311), local model (:8765), window
```

Load `extension/` unpacked in Brave, Chrome, or Edge (`extension/INSTALL.md`). Feature switches live at `http://127.0.0.1:7311/tester`.

### Dependencies
- **Core:** plain Python 3.11+ (stdlib).
- **Local model & tests:** `pip install -e .[guard]` plus `pytest pillow` (and `tzdata` on Windows).
- **Enhanced local NLP & mining** (all permissively licensed, with graceful fallbacks): `dateparser`, `tldextract`, `rapidfuzz`, `prefixspan`, `ruptures`, `rank-bm25`.

---

## Rules It Keeps

- **A guess never blocks for good.** Model blocks can be overridden on the spot; only your own list and tied promises hold.
- **Earn the right to interrupt.** Silence is the default; unknown means "new, or I don't see the link," never an invented accusation.
- **It says how it knows:** clicked, clear, maybe, or corrected by you.
- **No praise, no shame, no invented numbers** (`docs/DESIGN_LAWS.md`, enforced by `scripts/lint_surfaces.py`).
- **Not tamper-proof.** Whoever owns the machine can turn anything off (`docs/FAILURE_MODES.md`).
- **Nothing recorded does not mean nothing done.** A book, lecture, or walk leaves no trace here.

---

## Verification

```bash
python scripts/run_tests.py                # 1,007 unittest + 53 pytest tests (all green)
python scripts/lint_surfaces.py
python scripts/check_readings.py           # 17/39 with readings (FIT=0.58) vs 8/39 without
python scripts/check_knowledge.py          # 30 links requiring world knowledge
```

---

## Repository Map

```
dhriti/            core Python modules & classifier_sidecar/ (local embeddings)
extension/         browser extension (Manifest V3)
dashboard/         local web pages (:7311)
integrations/      Windows guard & adapters
scripts/           test runner, exams, linters, tools
docs/              PLAN.md, WORK_LEFT.md, IDEAS.md, SWITCHES.md,
                   FROM_ICE_AND_HARI.md, FALSE_POSITIVES.md,
                   ENGINEERING_NOTES_2026_12_26.md
sync_playlist.py   YouTube Liked / Watch Later / named playlist importer
```

Product completion contract: [docs/PRODUCT_COMPLETION_BLUEPRINT.md](docs/PRODUCT_COMPLETION_BLUEPRINT.md) · Initial source audit: [docs/PRODUCT_COMPLETION_AUDIT.md](docs/PRODUCT_COMPLETION_AUDIT.md) · Version history: [CHANGELOG.md](CHANGELOG.md) · Engineering log & benchmarks: [docs/ENGINEERING_NOTES_2026_12_26.md](docs/ENGINEERING_NOTES_2026_12_26.md).
