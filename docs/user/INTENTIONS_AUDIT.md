# Intentions → Reality Audit

A living checklist for you as the owner/developer, so you never have to wonder whether an idea you asked for is actually finished, half-built, sitting in the backend, held back on purpose, or still waiting.

---

## Legend
- **Done** — built, wired into the app/extension, and working today.
- **Partial / Hybrid** — working, with a clear piece still evolving or missing.
- **Drafts / Waiting on you** — code exists, waiting on your real-world input or choice before going live.
- **Held back on purpose** — intentionally off or in watch mode until accuracy is proven.
- **Not built yet** — remembered here so it doesn't get lost.

---

## 1. Control, Safety & Recovery

| Intention | State | Honest reality |
|---|---|---|
| One-click Start / Stop / Repair without terminal | **Done** | `Dhriti.bat`, `Kill-Dhriti.bat`, popup **Repair** / **Check again**, two-press **Stop Dhriti** in popup & Settings (`/tester`). |
| Exam-safe mode for proctored assessments | **Partial / Needs dry run** | Popup **Before an exam**, `Exam-Mode.bat`, `Exam-Over.bat`, and automated tests are done. Extension self-disable cannot happen from a page (manual toggle in `brave://extensions`). Needs one real dry run. |
| Testing mode (`Only watch`) with Right/Wrong marks | **Done** | Master `mark_only` switch holds back all blocking/blurring/folding/closing. |
| Privacy & deletion guarantees | **Done** | Private windows never go online; non-promised commitments, `hypotheses.json`, and `patterns.json` excluded from backups/teaching deletion. |
| One bookmarkable in-app Guide & FAQ | **Done** | `/guide` right inside the app with categories, instant search, user guides, AND surviving project plans. |

---

## 2. Attention, Thinking & Understanding Ambiguity

| Intention | State | Honest reality |
|---|---|---|
| Instant Trail + live browser pill | **Done** | Drives `focus_bar.js` with instant branch updates. |
| Replacing Trail with Observer in the live pill | **Partial / Hybrid** | Deliberately hybrid right now: Trail keeps instant controls, and the opened pill shows a read-only shadow line from Observer + Readings + Hypotheses. Full replacement waits on a messy week of real data. |
| Rival explanations (learning vs. detour vs. break) | **Done (read-only)** | `hypotheses.py` live on **At work now (`/now`)**, with polarity check and strong provenance weighting. Does not block anything. |
| Observer & topic-shift calibration on real history | **Waiting on real data** | `readings.py` (`FIT = 0.58`) and `ruptures` (`SHIFT_PEN = 1.0`) are wired and tested on samples; local DB still has limited days and 0 readings, so calibration waits for a week of real use. |
| Commitments & deadlines wired into focus + UI | **Done** | Wired into focus/observer and `/goals` UI with **Add / Done / Keep / Edit / Lift**. |
| Patterns / Strike (recurring leaving moments) | **Done** | Wired with BIDE sequence mining, domain parsing, discovery cards, and `/map` UI. |
| Butler notifications | **Drafts only / Waiting on you** | Generates draft wordings shown as drafts. Does **not** send notifications anywhere yet—waiting on your `VOICE.md` wording pass. |
| Automatic suggestions from noticed habits | **Held back on purpose** | Waits until understanding proves accurate on real days. |

---

## 3. Vidura (Library & Videos)

| Intention | State | Honest reality |
|---|---|---|
| Strong-match gate & honest collection labels | **Done** | Fixed "hello" false positives, description leakage, and Watch Later relabelling; supports multiple collections per video. |
| Hybrid meaning + structured BM25 search | **Done** | Wired in `vidura_semantic.py` with RRF + MMR. |
| Named YouTube playlist sync | **Needs live check** | `sync_playlist.py` exists; still needs a real run with live YouTube cookies. |
| Shadow pipeline (4-lane router, Hawkes decay, SPRT break/spiral, AI stance) | **Live (shadow mode)** | `pipeline.py` + `prompt_stance.py` (with stateful `ThreadStanceTracker` inheritance) live read-only on `/now` and `GET /api/pipeline/shadow`, with one-click **Unrelated — started fresh** (`POST /api/pipeline/shadow/reject`). |
| One-click Recipes with Undo | **Done** | Live on `/guide#recipes` and `Ctrl K` Quick Recipes; never bypasses `LOCKED_OFF`. |
| Vidura Shuffle / Reload & FSRS resurfacing helper | **Done** | **Shuffle** (off by default) + **Reload / Reshuffle** on `/vidura`, plus `resurface_order()` helper backed by `resurface.py`. |

---

## 4. Infrastructure, Research & Cross-App Memory

| Intention | State | Honest reality |
|---|---|---|
| Centralized Groq-only LLM switchboard | **Done** | `dhriti/llm.py` handles IPv4, 429 cooldown rotation, caching, and diary tracking. |
| Chronicle external-history ingest adapter | **Done (backend)** | `dhriti/adapters/chronicle.py` + token-protected `POST /api/ingest/chronicle` tested. No dedicated UI panel yet. |
| ActivityWatch heartbeat merge & Screenpipe discovery cards | **Done** | Synthesized into `timeutil.py` and `patterns.py` (`discovery_cards()`). |
| Local NLI / zero-shot GLiNER entity extraction | **Held back** | `gliner[onnx]` requires `torch>=2.0.0` (2+ GB wheel); not installed. Deterministic ACH polarity check adapted from ICE instead. |
| Mobile app / cloud sync across laptops | **Not built (out of scope)** | Single person, single Windows laptop, Chromium desktop browsers only. |

---

## 5. Older Code Still Without a Page (Decision Pending)

Found during repository consolidation (documented in `What Is Off & Why`):
- Thought bubbles (`life_bubbles.py`)
- Task balancer / pick your poison (`task_balancer.py`)
- Winding down / decompression (`decompression.py`)
- Practice drills without AI (`capability.py`)
- Interview questions from your own project (`project_defense.py`)
