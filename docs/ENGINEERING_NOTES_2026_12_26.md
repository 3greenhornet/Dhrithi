# Engineering Notes — 2026-12-26 (Merge, Architecture Audit & Upgrades)

A plain-facts record of the problems found, trade-offs made, bugs caught, and measurable wins from merging patches `0001`–`0011` and refactoring Dhriti's core architecture.

## 1. Problems Found & How They Were Solved

| Problem | Root Cause | Fix & Commit |
|---|---|---|
| **Spurious chmod noise in patch `0003`** | Another agent's Linux/WSL environment flipped `100644 → 100755` on **461 untouched files** (`.jpg`, `.md`, `.png`, `.json`, etc.). | Stripped mode-only hunks and normalized modes to `100644` before applying via `git am --3way` in an isolated worktree. Verified **0 content diffs** against both the folder and `Dhrithi.zip`. |
| **Privacy & deletion leak (`PLAN.md` Rule 7)** | `focus.py` wrote 200-char raw excerpts into `hypotheses.json` with no private-window check; `daily_copy.py` backed up every `.json` file not in `SKIP`; `record.py` (`finish()`) never wiped `hypotheses.json`, `patterns.json`, or unkept `commitments.json` suggestions. | Added `hypotheses.json`/`patterns.json` to `SKIP` and `NOTED`; stripped non-`promised` entries from `commitments.json` on backup and `finish()`; skipped `Hypotheses.observe()` when `extra.private` is true; added regression tests in `tests/test_deletion.py` (`8fdddb4`). |
| **Infinite test-suite hang on Windows** | `TestKael.test_ritual_quick_uses_yesterday` (`tests/test_v070_part3b.py`) called `cmd_ritual --quick`, which hit `input()` on non-TTY stdin and blocked forever. | Fed `io.StringIO("y\n")` in the test. Full `scripts/run_tests.py` now finishes end-to-end in **~6 min** (`test_v070_part3b.py`: 43/43 in 70 s) (`8fdddb4`). |
| **4 separate online LLM callers with silent fallback** | `focus.py`, `intent.py`, `trail_links.py`, and `video_sort.py` each built their own HTTP requests, JSON parsers, and header counters; `focus.py` and `intent.py` could silently fall back to OpenRouter/OpenAI for user text. | Created one zero-dependency Groq-only switchboard (`dhriti/llm.py`) with IPv4-first HTTPS, shared JSON extraction, per-model 429 cooldown rotation (`gpt-oss-120b` / `gpt-oss-20b`), `AnswerCache` lookup/store, and `Requests` diary persistence (`68f49ca`, `71b654b`). |
| **Disconnected modules ("island bloat")** | Repo had grown to 125 Python modules, 12 SQLite DBs, and 26+ JSON files. `Commitments`, `Patterns`, `Values`, and `Hypotheses` provenance were not wired into `FocusJudge`, `Observer`, `Nudge`, or the dashboard. | Wired `Commitments` → `FocusJudge.anchors()` + `Observer._read()` + `/api/commitments` (`/goals`); wired `Values` + `Nudge` cooldown via `may_speak()`; wired `Promises` sites into `Patterns` + `/api/patterns` (`/map` with **Strike**); coordinated `parked_return.py` with `review.py`'s `window` and `returned_at` (`68f49ca`). |
| **XSS & brittle substring heuristics** | `search_escape.js` interpolated `title`/`url`/`collections` into `innerHTML`. `hypotheses.py` used substring matching (`"interest"` matched `"rest"`, `"shortcut"` matched `"short"`) and confirmed predictions on 1-word overlap. `commitments.py` used substring topic matching (`"go"` matched `"going"`). `patterns.py` required exact string match on `LEAVING` (missed `www.youtube.com`) and duplicated days on repeat calls. `values.py` parked every unrelated page whenever any deadline existed (`urg > 0`). | Added HTML escaping in `search_escape.js`; word-boundary matching + `>= 2` shared tokens in `hypotheses.py` (`9e9999a`); word-boundary matching & cancelled/postponed filtering in `commitments.py` (`c8e20cf`); `tldextract` (offline) + day deduplication in `patterns.py` (`0fb037c`, `903b691`, `c264bec`); fixed `values.py` `urg >= 0.4 and rel >= 0.25` (`68f49ca`). |
| **Test pollution into live `~/.dhriti/`** | During refactoring, a 429 test temporarily wrote `(0, 100)` into `~/.dhriti/requests.sqlite3`, which caused `test_readings.py` to think the daily budget was exhausted. | Guarded `llm._record_headers()` so temp-home calls never mutate process-global `llm.LEFT`, updated `trail_links.ask_whole()` to respect patched `_diary().home`, and deleted the stray row from `~/.dhriti/requests.sqlite3`. |

## 2. Measured Performance & Library Decisions

- **`dateparser` (`BSD-3`) in `commitments.py`:**
  - Measured `65.41 ms/call` with default 200-locale scanning vs. **`1.88 ms/call` with `languages=["en"]`** (**35× faster**). Made primary (`c264bec`), with lightweight regexes only if `dateparser` is absent.
- **`tldextract` (`BSD-3`) in `patterns.py`:**
  - Configured with `suffix_list_urls=()` (100% offline, zero unexpected network call). Caching `TLDExtract` at module level gives **`0.0056 ms/call`** (~180k calls/s) (`c264bec`).
- **`PrefixSpan-py` (`MIT`) + BIDE (`closed=True`) in `patterns.py`:**
  - Without `closed=True`, `['sql','docs','youtube','reddit']`, `['java','sql','docs','youtube']`, `['sql','docs','youtube']` produced 4 redundant patterns. With **`closed=True`**, it returns **only the single maximal sequence** `['sql', 'docs', 'youtube']` (`1045690`).
- **`ruptures` (`BSD-2`) in `patterns.py`:**
  - Added `Patterns.topic_shifts(vectors, pen=1.0)` using `Pelt(model="rbf")` for 100% local change-point detection over message embeddings (ready to calibrate `pen` on real private-chat embeddings).
- **`rank-bm25` (`Apache-2.0`) in `vidura_semantic.py`:**
  - Avoided double-counting FTS5 (which already runs BM25 over `title + description`). Instead upgraded `_structured_ranking` (shelf, subjects, second shelf, `facet_domain`) from flat `sum(t in hay)` to **`BM25Okapi`** so rare subjects outweigh ubiquitous shelves like `"study"` or `"coding"` (`d7b2360`).
- **`compares.py` (`Before.of()`):**
  - Added normalized per-piece centroids (`CENTROID_SCREEN = 0.45`) before exact pairwise dot products, plus optional `vec_sim` in `against(q, a)` for synonym answers (`68f49ca`).

## 3. Verification Summary

- **`python scripts/run_tests.py`:** ran end-to-end (**6 min 3 s**); **1,007 / 1,007 `unittest` tests green** (after updating `test_trail.py::TestOnline` to check `llm.call_json` + Groq-only policy in `llm.py`).
- **`pytest` (12 previously skipped files after installing `pytest 9.2.0`):** **53 / 53 passed** in `17.78 s`.
- **`node --check`:** passed on all modified JS files (`focus_bar.js`, `background.js`, `search_escape.js`, `suppress.js`, `thoughts.js`, `chats.js`, `goals.js`, `map.js`, `now.js`, `parked.js`, `vidura_home.js`, `library.js`).
- **`scripts/check_readings.py`:** `8 of 39` without readings → **`16 of 39` with readings** (weight `0.3`–`1.0`).

## 4. Still Open (Real-World Data, Not Shortcuts)

- **`readings.py` `FIT` sweep (2026-12-26):** `0.30`→`14/39` (w=1.0), `0.40`→`15/39`, `0.50`→`15/39` (w=1.0, `17/39` at 0.3–0.5), **`0.55–0.60`→`17/39` across 0.3–1.0**, `0.65`→`16/39`, `0.70`→`16/39`. Updated default to **`0.58`** (maps to `dot >= 0.74`, matching `compares.py` `NEAR`). Local `observer.sqlite3` has 72 steps / **0 readings** so real-day calibration waits on accumulated readings.
- **`ruptures` in `chats.py` (2026-12-26):** wired `Patterns.topic_shifts()` (`SHIFT_PEN = 1.0`, `SHIFT_HOLD = 0.72`) directly into `Chats.here()` for local private-chat regime-shift detection (zero LLM call). `test_chats.py` **15/15 OK**.
- **ICE ACH polarity & strong/weak evidence in `hypotheses.py` (2026-12-26):** adapted `_match_polarity()` (3-word negation window flips negated support matches like `"not a deliberate break"` to `contradicting`) and `strong_support` / `strong_conflict` weighting (`2×` weak keyword hits) from `intel-ice-workspace/ice/case_engine/causal.py` — zero heavy NLI model needed. `test_hypotheses.py` **10/10 OK**.
- **Chronicle JSON-LD HTTP adapter (2026-12-26):** synthesized `dhriti/adapters/chronicle.py` + token-protected `POST /api/ingest/chronicle` from `chronicle-app/chronicle`'s `Base`/`Action`/`Entity` schema (`v0.4.0`), so any Chronicle local plugin (`chrome`, `youtube`, `shell`, `claude-code`, `obsidian`, `github`) can stream straight into Dhriti's `Record` store with deterministic idempotent IDs and `http(s)` URL validation. `test_chronicle_adapter.py` **2/2 OK**.
- **ActivityWatch heartbeat merging & AFK intersection (`dhriti/timeutil.py`, 2026-12-26):** added `merge_heartbeats(events, pulsetime=120)` and `intersect_active(spans, active_windows)` so consecutive identical beats collapse into duration spans and an idle open editor counts `0` active seconds (`test_active_spans.py` **2/2 OK**).
- **Screenpipe-inspired discovery cards (`dhriti/patterns.py`, 2026-12-26):** added `Patterns.discovery_cards()` on top of `PrefixSpan` BIDE `closed=True`, outputting `trigger`, `handoffs`, `steps`, `times`, `active_minutes`, `exceptions`, and explicit `evidence_gaps` (`test_patterns.py` **20/20 OK**).
- **`gliner[onnx]` check (2026-12-26):** `pip install --dry-run "gliner[onnx]"` confirmed it pulls `torch>=2.0.0` (2+ GB wheel) even with `[onnx]`; skipped installing silently until explicitly wanted.
- Verify `sync_playlist.py` named-playlist auto-discovery with live YouTube cookies.
- Complete the operator's `VOICE.md` wording pass before letting `butler.py` speak outside drafts.


## 2026-12-26 (Evening): Real-Data Behavioral Synthesis & In-App Handbook

- **In-app `/guide` handbook (`c5143a4`, `4a5af1e`, `a541606`, `f13a1d0`, `b4f7c22`, `4f0159c`):**
  - 17 searchable markdown docs (User Guide, Glossary, Recipes, How to Use, Privacy & Modes, Troubleshooting, FAQ, What Works & Switch Effects, Switches, False Positives, Intentions → Reality Audit, plus surviving Project & Plans docs).
  - **One-Click Recipes with Undo** (`GET /api/tester/recipes`, `POST /api/tester/recipe` saving `recipe_undo.json`, respecting `LOCKED_OFF`), plus `Ctrl K` Quick Recipes in `dashboard/nav.js`.
- **Vidura & Live Bar Polish (`1a88da3`, `19147f4`, `a0bf161`, `7661fd5`):**
  - Optional **Shuffle (off by default) + Reload / Reshuffle** on `/vidura` (`dashboard/vidura_home.js`), plus `resurface_order()` helper backed by `dhriti/resurface.py`.
  - Fixed real live bug in `dhriti/bridge.py`: `/api/focus/judge` was dropping `in_vidura`, `origin`, and `private` when calling `FocusJudge.judge(...)`.
  - Upgraded blank states across `map.js`, `now.js`, `goals.js`, `chats.js`, and `record.js` with reasons + direct fix/recipe links.
  - Added `action: "edit"` on Commitments (`/goals`).
  - Squarer live bar (`10px` corners, old `18px` kept commented), **`Hide tab` / `Hide 1 hr`** buttons for screen sharing, and clearer `"You may be branching away —"` phrasing.
- **8 Pure-Stdlib Behavioral Modules + Unified Conductor (`ba11f73`, `2acb6a7`, `e023888`, `221887b`, `7c1ce37`, `3c37b43`, `db417a0`, `e58d6b9`, `874aee6`):**
  - `trail_decay.py`: Multi-parent Hawkes normalization, `no`-table zeroing, `sure="you"` pinning, split click vs. idle-tab-reuse provenance, hub/tie-guarded TransPhylo echo bridge.
  - `drift_sprt.py`: Asymmetric Wald SPRT (`settled_rest` / `unclear` / `spiral`) with creep curvature, OS warmup-adjusted yield, polymer tube-axis exemption, step floor (`>= 3` steps & `180 s`), and `< 5 s` transit-hop filter calibrated from 90-day Brave dwell data (`median = 5.5 s`).
  - `lanes.py`: Bounded 4-lane interleaved router (`tracking` / `searching` / `closed`), soft `tab_id` prior, depth × recency eviction, frozen centroids (`confirmed` vs. `pending`), and pinball detection.
  - `entry_focus.py`: Long-paste quote/live-ask splitter (with TextTiling-lite valley detection + brace/code fallback guard) and corpus-driven short-query Rocchio/RM3-lite expansion with abstention.
  - `calibrate.py`: Configurable Learn-then-Test sparse threshold calibration (one-sided Wilson UCB, asymmetric `3×` FP loss, deadband, directional hysteresis, cross-inhibition).
  - `resurface.py`: Configurable FSRS power-law retrievability (`R=0.90` at `t=S`), desert seed-bank batch stagger, shelf Beta-Bernoulli Thompson sampling + fallow cooldown + MMR.
  - `breakpoint.py`: Token-bucket pacing (`1 / 25 min`), 1-slot pending tray (`10 min` TTL), sterile-cockpit veto, natural motor seams, and `FrozenPrompt` raw-score snapshots.
  - `prompt_stance.py`: Separates `participant_study` (even with zero IDE open!), `building_concrete`, `meta_validation` (praise/auditing/multi-AI ping-pong), and `neutral_lookup`, with stateful `ThreadStanceTracker` inheritance (+403 real study turns recovered across 4,035 Gemini/AI Mode prompts!).
  - `pipeline.py`: Single forward pass + feedback fan-out wired live in read-only **shadow mode** (`GET /api/pipeline/shadow`, `POST /api/pipeline/shadow/reject`, and the **Shadow pipeline** panel on `/now`).
- **Private Real-Data Validation (gitignored `scratch/replay/` & `takeout-*/`):**
  - 90-day Brave history (`22,226` visits) + 6-year Google Takeout (`14,186` cleaned events after dropping `342` pre-roll Google Ads and `889` boilerplate UI rows).
