# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Dhriti is a local-first commitment-enforcement tool (v0.7.0 + "Guard Kit v1.1"). It has a Python core (`dhriti/`) that runs a daemon and a loopback HTTP bridge, an MV3 Chrome extension (`extension/`) that does the actual blocking, a static dashboard (`dashboard/`) served by the bridge, and an optional ML classifier sidecar. Decisions are tracked as `D-0xx` IDs (`D_DECISIONS.md`, `docs/DECISIONS_PROPOSED.md`, `source-material/DHRITI_DECISION_REGISTER.csv`), and code comments and tests cite them often.

## Commands

The tests use `unittest`, not pytest. Run from the repo root; there is no install step for the core.

```bash
python -m unittest discover -s tests                 # full suite (~450 tests, ~4 min)
python -m unittest discover -s tests -p "test_ledger.py"   # one module
python -m unittest discover -s tests -p "test_ledger.py" -k TestName   # filter
python scripts/lint_surfaces.py                      # design-law lint on shipped surfaces (CI runs it)
python examples/demo/run_demo.py --home <tmpdir>     # simulated full day (also the golden-day test)
python -m dhriti.cli <cmd> [--home <dir>]            # CLI; DHRITI_HOME overrides ~/.dhriti
python -m dhriti.app                                 # desktop app: starts daemon + sidecar, opens Chromium --app window
python -m dhriti.cli tester [status|set <feature> <level>|pause|resume|note "..."|export]   # beta switches + notes
```

**Beta tester kit** (`dhriti/tester.py`): every enforcing feature has a level `off|watch|on|always`, stored in `<home>/tester.json`. It is served at `http://127.0.0.1:7311/tester` (`dashboard/tester.*`, `/api/tester/*`, loopback-only and token-exempt). The extension reads the levels through `extension/features.js`, which loads first in every content script, and through `background.js` (`getTester`/`levelOf`). To add a feature: register it in `FEATURES` and copy its default into `features.js` and `background.js` `TESTER_DEFAULTS`; `tests/test_tester_kit.py` checks that the copies match. Then gate the script with `await self.__dhriti.level("<id>")`, with watch drawing an outline or a notice instead of acting.

- `python -m unittest tests.test_ledger` does **not** work. Test modules import siblings (`from test_plumbing import DhritiTestCase`), so use `discover -s tests -p ...`.
- Some test modules (`test_capability`, `test_fsrs6_scheduler`, `test_vision_axis`, `test_vidura_watcher`, and others) `import pytest`, so they error unless the dev extras are installed: `pip install -e .[dev]`. The guard/sidecar stack needs `.[guard]` or `requirements.txt`. The sidecar downloads a fastembed model on first use.
- On Windows, `pip install tzdata` so `Asia/Kolkata` resolves. Without it the core falls back to a fixed offset.
- `scripts/dev.sh {test|demo|cli|smoke}` and `scripts/pre-commit` (suite + surface lint) are bash helpers.
- CI (`.github/workflows/tests.yml`) runs the suite and `lint_surfaces.py` on 3 OSes × Python 3.11/3.12 with no install step.
- Ports: bridge/daemon `7311` (`DHRITI_PORT`), classifier sidecar `8765` (`DHRITI_SIDECAR_PORT`). `Kill-Dhriti.bat` kills every process whose command line contains "dhriti".

## Architecture

**Core rule: zero dependencies.** `pyproject.toml` declares `dependencies = []`, and the enforcement path (CLI, daemon, ledger, state machine, bridge) must stay pure stdlib. Optional packages (fastembed, sqlite-vec, numpy, pillow, watchdog, yt-dlp) are only imported lazily inside the sidecar, vision, or mirror code and must degrade gracefully. D-014 says no AI in the enforcement path: the sidecar is a separate process that can only escalate.

**Context wiring (`dhriti/cli.py`).** Every CLI command has the form `cmd_x(args, ctx)`. `Context` builds one bundle per command: home, config (`constants.load_config`), `Database` (SQLite at `<home>/dhriti.sqlite3`), `Clock`, `Ledger`, and every service (`ContractService`, `DayService`, `SessionService`, `EvidenceService`, `BreakGlassService`, `AftermathService`, `ViduraService`, `PolicyEngine`, …). Services take `(db, [config], clock, [ledger])` through their constructors. New features should follow the same pattern: a service class plus a `cmd_` function plus a subparser in `build_parser()`.

**Time is injected.** Use `timeutil.Clock`, never `datetime.now()`: `RealClock` in production, `SimulatedClock` in tests. `tests/test_plumbing.py` provides `DhritiTestCase` and `make_config()`, with a fixed clock at Monday 2026-11-02 10:00 Asia/Kolkata (exactly the window start) and a temp home. New tests should subclass it.

**Lifecycle.** `models.py` and `state_machine.py` are the only authorities on state transitions. Sessions go `DRAFT → SEALED → ARMING → ACTIVE`, or `ARMING_FAILED` if any required adapter fails to arm. A session ends in exactly one way: success, incomplete, or break-glass. When the daemon boots, it moves leftover ARMING/ACTIVE sessions to INTERRUPTED and past-window OPEN days to RECOVERED. Contracts are sealed "cold" (before the day window) and are immutable once sealed.

**Ledger (`ledger.py`).** The event log is append-only SQLite with a SHA-256 hash chain and periodic anchors; `dhriti verify` checks it. Raw chat or prompt text must never enter the chain (D-075). It lives only in the sidecar TTL/content store, and the ledger keeps hashes, verdicts, and counts. Schema changes go through `migrations.py`, which is lazy, additive, and backs up first.

**Adapters (`dhriti/adapters/`).** `base.py` defines `probe → arm → status`. Enforcement adapters: `extension_bridge` (E1, live) and `hosts_file` (E2). Observation adapter: `activitywatch`. External blockers use the audit-gated `ExternalCommandAdapter` placeholder.

**Bridge (`bridge.py` + `bridge_additions.py`).** Any file under `dashboard/` with a static extension (js, css, fonts, images) is served token-free via `_dashboard_static`; add new dashboard assets as files, not routes. This is a stdlib `http.server` on 127.0.0.1 that checks the `X-Dhriti-Token` header (token at `<home>/bridge_token`). It serves the extension's policy and events, the `dashboard/` static files, and many `/api/*` routes. Routes are dispatched by long `if path == ...` chains in `do_GET`/`do_POST`, and the auth-exempt list is near the top of the handler. Guard routes (`/guard/*`) are in `GuardRoutes` in `bridge_additions.py`. The extension stays fail-safe: a fresh policy with a dead daemon keeps enforcing, an expired policy unlocks, and no policy means dormant.

**Classifier sidecar (`dhriti/classifier_sidecar/`).** A separate loopback process (`dhriti sidecar`). It fuses an embedding axis (fastembed/BGE, dual-anchor margin), a function axis (dialogue acts mapped to P-codes), and `springboard_math`. It feeds ChatGuard (`extension/chatguard_*.js`) on AI-chat sites.

**Day plan.** `/ritual/seal` stores only what the operator typed (`form: "quick"` when the belief group is absent). Changes after the seal go through `dhriti/day_plan.py` (add instant, drop needs a reason, done is a manual mark) and never rewrite the sealed row. The dashboard drawer is `dashboard/plan.js`; the Vidura page is `dashboard/vidura_library.js`; type roles live in `dashboard/workbench.css`.

**Model checks (sidecar embeddings, `bge-base`).** The daemon reaches the sidecar's `/embed` through `dhriti/semantic.py` (`SidecarClient`; treat `SidecarUnavailable` as "no signal"). `vidura_semantic.py` is the library meaning index (`item_vec` in vidura.sqlite3) with search, plan picks and label suggestions. `chat_watch.py` measures AI-chat prompts (extension `chatguard_content.js`, never blocks). `intent.py` handles the search-intent check (background.js `searchQueryOf`), the YouTube chain (`extension/youtube_chain.js`) and the library categories. Thresholds were evaluated on sample text and are noted in code; operator labels override seeds. The image-search hard block is a set of DNR rules (ids 9000+) in background.js `applyImageRules`. When editing JS regexes through Bash heredocs, backslashes can be lost: use the Edit tool or `String.raw`.

**Today's focus (`dhriti/focus.py`).** Focus goals live in `<home>/focus.json` (instant add/remove, `/api/focus/*`, loopback-only). `FocusJudge.judge()` is the one relevance check for chat replies, searches and YouTube watch time: local embeddings first, an LLM (Groq `openai/gpt-oss-20b`, then OpenRouter, then OpenAI, keys read from the env file named on the tester page) only in the unsure band, operator corrections first of all. `track()` turns verdicts into actions only after several in a row (chat, search) or minutes (YouTube); the extension shows prompts through `focus_bar.js` (`window.__dhritiFocus.prompt`). Python's default SSL context fails on this machine (bad cert in the Windows store); `focus._ssl_ctx()` works around it.

**Page and image checks.** `extension/page_check.js` sends a page's title/description/headings/alt text to `/api/intent/check`; `extension/image_blur.js` sends in-view image URLs to `/api/intent/images`, which proxies to the sidecar's `/image_check` (`classifier_sidecar/image_axis.py`, two models that must agree: zero-shot CLIP via fastembed picks suspects, Marqo's NSFW ONNX in `<home>/models/` (pinned by checksum) decides; score = the lower one, blur at 0.5; judge changes on a labelled picture set, not on single pictures; results are matched by index, so never drop entries from the list). Bad sites are remembered as DNR redirects (ids 9100+, `applyBadSiteRules`); `wallTab()` walls with `location.replace` so Back skips the bad page. Turning `image_search_block` off needs the typing challenge (`tester.new_challenge`, `/api/tester/challenge`); the extension refuses it.

**Picture counts and corrections.** `dhriti/image_stats.py` counts checked / blurred / skipped (icons, drawings, dots) / could not be checked, per day, no sites or addresses; shown in the popup and on the tester page. A failure must never be silent: `image_blur.js` retries a batch when the model does not answer, and `background.js` `pictureData()` sends the browser's own small copy when a site refuses the daemon's download (`second: true`). "Mark a wrong picture" (`IMG_PICK` -> `/api/intent/image_mark` -> `image_axis.learn`) keeps a 256-bit brightness fingerprint in `<home>/image_labels.json`; do not use CLIP vectors for "same picture" (two sizes 0.91, two different portraits 0.93).

**Updates apply themselves.** `dhriti/version.py`: the last commit is the version. Every minute the extension's `updateDaemon()` asks `/api/tester/version` and restarts the daemon and sidecar when a newer commit is on disk (not during a session, not without the native host); `ext_version` is fixed at daemon start, so the extension reloads only after that. Uncommitted edits reach nobody: still, build in a git worktree and merge when done, because a restart for another reason loads whatever is in the folder.

**Block list.** The operator's one list is `<home>/blocklist.txt` (`dhriti/blocklist.py`, sections sites / distraction_sites / words / risky / ideas), outside the repo. Words block as whole words after `intent.clean_query` undoes disguises; risky words send the query to the online model (`intent.ask_safety_llm`); ideas join the explicit seeds; sites become DNR rules 9500+ (`applyListRules`, feature `block_list`). Never render its entries on any page, reason string or ledger row: counts only.

**Pause.** `levelOf()` answers "off" while paused, so the locked switches (`block_list`, `image_search_block`) must be read with `lockedOn()`. A pause lifts Dhriti's guesses (blur, page judging, focus, timed sites), never the operator's list: `/api/intent/listed` (`IntentService.listed`, no model) checks listed words in searches, page text and site names (`site_name_hit`, 6+ letters at the edge of a name part). It is also the fallback when the model does not answer.

**Timed sites.** `[timed_sites]` in `blocklist.txt` (`dhriti/timed_sites.py` only edits/serves the list). Visiting one redirects (DNR 9900+, `applyTimedNow`) to `extension/timegate.html`, which asks for minutes; open times and the per-site off switch live in extension storage (`dhriti_timed2`), so it works with the daemon down. Pause lifts it. `[sites]` entries can never be made timed. The 24 h cooling-off applies to `[sites]` and `[words]` only: never add waits, required reasons or locks the operator did not ask for.

**Wrong blocks.** On the wall, a block made by a model (`src=model`) can be opened with a typed reason (`WALL_REPORT`): the search goes to `okQueries`, the site to `dhriti_ok_sites` and out of `dhriti_bad_sites`. Listed words/sites only leave a note. Any new check must pass `src` and the original address (`o`) to `wallTab`.

**Popup.** `extension/popup.*`: on/paused, doors to the four pages, where you are (the trail), park a thought, focus goals, sites that ask for time, one health line, and a closed "More for this page" (block site, last-search correction, problem note). Switches belong on the tester page. The old Start Session / Quick Research buttons only changed numbers in the popup; do not bring them back without a real session behind them.

**Trail.** `dhriti/trail.py` + `trail_topics.py`: every search, AI-chat message and YouTube video becomes a two-word topic, its distance from the entry before (`start|same|close|jump|unclear|back`) and a goal mark, in `<home>/trail.sqlite3`. Never store the full text (tests check the files). The local model names topics (43 of 50 sample searches right); the online answer renames only unsure ones, and only when `FocusJudge` asked online anyway. Blocked or explicit text is hushed (`Trail.hush`), private windows are memory-only (`private` is set by the worker, not by pages). Flow: `/api/focus/trail_add` (quick, local) then `/api/focus/judge` with `trail_id`. The pill is `extension/focus_bar.js` (`live({phase: reading|answer|checking|done})`); its gear may turn only while a request is outstanding. Three jumps in a row not on a goal make it ask (`run()["ask"]`), also with no goals. Page: `/trail` (`dashboard/trail.*`). Topic vectors are cached in `<home>/trail_topics.json` because computing them takes ~10 s on a busy laptop.

**Trail links (the tree).** Each trail entry has a `parent` (what led to it), `link` (how), `sure` (`fact` = clicked, `clear`, `maybe`, `you` = corrected by hand), `move` (`deeper|away`), a short `label` and a one-sentence `guess` about the whole line. Evidence order: a real click (`TRAIL_CLICK` from focus_bar.js, `clickedFrom` in background.js), the same subject by the local model, then Groq (`trail_links.py`, `openai/gpt-oss-120b`: 24 of 25 sample links right, the 20b model 8 of 12). The operator agreed on 2026-12-23 that ordinary searches and AI questions go to **Groq only** (switch `trail_links`): never video titles, AI answers, private windows or blocked text, and never another provider. Labels and guesses are stored, the full text is not. `/api/focus/trail_link` does the asking inside that request (the pill's gear turns meanwhile), all waiting entries at once; on Groq's limit they wait. The model proposes, `Trail._take` decides; never let it overwrite `fact` or `you`. Do not put an example in the prompt that is also a test case. Marks on a branch (`flag` purpose/parked, `said`) live on its first entry; `worth` answers shift the reminder (`lesson()`). Seconds count only while a page is in front (`TRAIL_TIME`).

**Explained blocks.** Every block lands on `blocked.html` with What / Check / Why / Who / When / To change (`CHANGE` in blocked.js). Dhriti Guard's browser policy acts before the extension's rules and shows the browser's bare "Your organization" page; `webNavigation.onErrorOccurred` (`ERR_BLOCKED_BY_ADMINISTRATOR`, background.js) replaces it. The manifest's `"incognito": "split"` must stay: without it no extension page (wall, time question) opens in private windows. `[distraction_sites]` are named on the wall, `[sites]` never are.

**Vidura feed.** `/vidura` (`dashboard/vidura.*`, `vidura_home.*`, `dhriti/vidura_home.py`, routes `/api/vidura/home*`) is a page of its own: saved videos in rows per focus goal and open plan target, filtered by length in the page. `goal_groups()` takes 70 embedding candidates, the online model drops look-alikes and names sub-topics (kept in `goal_pick` for 14 days or until the library changes; embeddings alone are the fallback). Titles with listed words are left out. Playing here must follow the same rules as YouTube: `may_play` honours a plan that blocks YouTube, and videos not opened from a goal count through `/api/focus/judge`.

**Dhriti Guard (Windows, extension off).** `integrations/windows/dhriti-guard.ps1` runs every 2 minutes as SYSTEM from `C:\Program Files\Dhriti Guard` and writes the block list's sites and the image rules to the browsers' `URLBlocklist` policy (HKLM). It reads only `blocklist.txt` and `tester.json` as data, keeps its own 24 h cooling-off for `[sites]`, and preserves other policy entries. After changing the script, re-run `install-guard.ps1` (admin) to update the installed copy; keep `Get-Sites` in step with `blocklist.parse` and `Get-ImageRules` with `IMG_PATTERNS`. Tests: `tests/test_windows_guard.py` (scratch HKCU key, no admin). Status on the tester page is counts only.

**Stale browser policy.** A running browser rereads `URLBlocklist` only about every 15 minutes, or on "Reload policies" at `chrome://policy`; `gpupdate` did not trigger it and an extension cannot. So anything released from the Windows layer is still refused in an open browser for a while. `explainPolicyBlock` sends every such refusal that Dhriti no longer wants to `timegate.html?held=1`, which probes with a hidden frame and moves on once the browser allows the site. Test policy changes against a browser that was already open before the change: a fresh one hides this.

**Auto-connect.** `dhriti/native_host.py` is a native messaging host (`com.dhriti.host`, registered under HKCU for Brave/Chrome/Edge by `python -m dhriti.native_host --install`, which finds the unpacked extension's ID in the browser profiles). The extension's `ensureConnected()` (background.js) calls it at browser start, every minute and from the popup's Connect / repair button: it starts the daemon and sidecar (breaking away from the browser's job object) and stores the bridge token. Re-run `--install` if the extension is loaded from a different folder (its ID changes). Run it from a normal terminal: from inside the Claude desktop app, HKCU writes land in a private copy that the browser cannot see.

**Other subsystems.** Vidura and the mirror cover spaced review and saved-content resurfacing (`vidura*.py`, `mirror/`). `review.py` holds the parking lot and the cold-review questions. `aftermath.py` writes MD/HTML reports to `<home>/reports/`. `analysis/` contains offline sequence and process mining. `formal/DhritiLifecycle.tla` is a TLA+ model, and its counterexamples are replayed in `tests/test_counterexamples.py`.

## Current direction: read before UI or enforcement work

`docs/OPERATOR_OVERHAUL.md` is the active spec for usability and enforcement. It defines per-feature levels (off/watch/nudge/enforce), persisted settings, the Control Center, the safety invariants (kill switch, chat sites never redirected, coverage in private windows), and the phased build order with acceptance checks. Its decisions OD-1…OD-6 deliberately revise some laws below (L-1, L-3), so update the laws and their tests in the same change that implements those decisions.

## Design laws are enforced by tests

`docs/DESIGN_LAWS.md` (L-1 … L-13) is checked by `tests/test_design_laws.py` and `scripts/lint_surfaces.py`. The ones most likely to break a change:
- **L-1 Wall Principle.** The block page (`extension/blocked.html`/`.js`) has no links, forms, or buttons, apart from the single `id="reveal-dot"` button. It contains no explanatory or coaching copy.
- **L-2/L-7.** No praise, shame, or softening phrases anywhere user-facing (for example "great job", "don't worry", "keep going"). The full lists are in `lint_surfaces.py`. Output states facts only.
- **L-3.** No hot config reload. Config changes take effect at the next daemon start, and drift on disk is recorded.
- **L-12.** Never fabricate operator data or metrics. Show absence rather than synthetic numbers.
- Version pin: `extension/manifest.json` `"version"` must equal `dhriti.__version__`.

## Repo hygiene notes

- The untracked nested directories (`dhriti/dhriti/`, `tests/tests/`, `docs/docs/`, `extension/extension/`, etc.) are stray duplicate copies of the tracked trees. Edit the top-level tracked paths, not these.
- The large JSON files at the root (`liked_videos.json`, `watch_later.json`, `bookmarks_corpus.json`), `www.youtube.com_cookies.txt`, and `dhrithi-repomix.md` are personal data or generated dumps, not source. Don't read them wholesale and don't commit changes to them.
- Known baseline failure: `test_v070_part4.TestArchive.test_quarter_document_generated` has a mis-encoded em-dash in its expected string.
- The README's test counts and status lines are out of date. `CHANGELOG.md` and `START_HERE.md` hold the per-version history.
