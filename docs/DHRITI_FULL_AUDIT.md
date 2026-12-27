# Dhriti — Complete Self-Contained Functional Audit

> **How to use this document:** Every numbered block (`1.1`, `1.2`, ..., `8.1`) is **100% self-contained**. You can copy any single block as a whole and paste it directly into another AI/research session without needing to scroll elsewhere for its gains, compromises, or ideal target.

---

## 1.1 Browser Page & Navigation Recorder
- **Files:** [record_page.js](file:///c:/claude.env/dhriti-repo/extension/record_page.js), [record_typed.js](file:///c:/claude.env/dhriti-repo/extension/record_typed.js), [google_ai_watch.js](file:///c:/claude.env/dhriti-repo/extension/google_ai_watch.js), [record.py](file:///c:/claude.env/dhriti-repo/dhriti/record.py), [browser_history.py](file:///c:/claude.env/dhriti-repo/dhriti/browser_history.py)
- **Goal & Intention:** Know what you searched, asked AI, clicked, opened, and watched — *with exact provenance* (what page or search led to the next click/tab).
- **What we have / done today:** DOM listeners capture up to 12,000 chars of main text + up to 200 offered links when `full_record` is on; `record_typed.js` watches text fields/textareas/contenteditable across sites (excluding passwords and a domain denylist). Writes to `record.sqlite3` (`item`, `step`, `typed`, `moves`, `history`, `idea`).
- **What we gained:** Rich retrospective evidence — exact prompts, exact search queries, and navigation URLs that now power `/trail` provenance (`35 / 43` live entries) and `ActivityClassifier` context packets.
- **What we had to compromise / compensate:** Private windows are intentionally excluded from content storage; arbitrary non-denylisted site inputs are guarded only by heuristics to avoid missing real search/chat inputs.
- **Failures, edge cases & limitations:** Over-captures text on general websites (privacy surface); auto-mutating ads/widgets (e.g., *Online notepad*) can be misread as typed searches; fast SPA/AJAX/Google AI Mode transitions sometimes drop `entry` links.
- **The true ideal:** Capture typed text *only* on search engines, AI chats, and explicit opt-in sites; require real Enter/submit provenance (ignore DOM mutations); capture only title + main heading + selected/interacted context + per-page privacy toggle.

---

## 1.2 Windows Foreground Screen-Time Sampler
- **Files:** [screen_time.py](file:///c:/claude.env/dhriti-repo/dhriti/screen_time.py), `screen.sqlite3`
- **Goal & Intention:** Track active foreground app, browser site, subject/topic, and duration (excluding idle time) so you can see honestly where your hours went.
- **What we have / done today:** Polls foreground Windows app/title; matches Brave/Chrome/Edge tab titles against extension pings (`title_ok` prefix/contains OR `recent_ok < 15s`); writes `span` rows (`id, start, end, app, site, topic, entry, kind`). `Patterns` now labels its exact multi-day range (`first_day`–`last_day`) and `/time` shows real daily totals (`11 h 27 min`, etc.) plus **Today in detail**.
- **What we gained:** Works across desktop apps (VS Code, Antigravity IDE, File Explorer, Claude app) AND browser tabs; idle time excluded; honest separation of `"Private window"` duration from unattributed browser time.
- **What we had to compromise / compensate:** Outside the browser, Windows only exposes app name + window title + duration — no semantic view of *what* you did inside the IDE or PDF. Polling lags slightly behind instant tab switches.
- **Failures, edge cases & limitations:** Tab switches before an extension ping (or new tabs / PDFs / extensionless pages) leave `site` blank, creating large generic `"Brave"` blobs (`125 min` today); `Patterns` still compares app names (`Claude app`) alongside topics (`Git and GitHub`).
- **The true ideal:** Extension pushes immediate `tabs.onActivated` / `window.focus` host events so blank-site browser blobs drop near zero; optional IDE plugin signals active editing vs passive reading; every metric separates **App/Tool** from **Subject/Topic** strictly.

---

## 1.3 Privacy & Content Filtering
- **Files:** [blocklist.py](file:///c:/claude.env/dhriti-repo/dhriti/blocklist.py), [word_rules.py](file:///c:/claude.env/dhriti-repo/dhriti/word_rules.py), [image_blur.py](file:///c:/claude.env/dhriti-repo/extension/image_blur.js), [e2_images_block.py](file:///c:/claude.env/dhriti-repo/dhriti/e2_images_block.py), [images_exile.js](file:///c:/claude.env/dhriti-repo/extension/images_exile.js), [retention.py](file:///c:/claude.env/dhriti-repo/dhriti/retention.py), [backup.py](file:///c:/claude.env/dhriti-repo/dhriti/backup.py)
- **Goal & Intention:** Keep explicit, blocked, and private content out of logs, LLM calls, backups, and your sight.
- **What we have / done today:** Domain denylist, word rules, hash-based in-memory hushing (`_hushed`), local image classifier blurring/exiling thumbnails, `private=0` & `hidden=0` gates on both `/trail` provenance and `ActivityClassifier` LLM calls.
- **What we gained:** Verified `0` private/hidden leaks in live `/trail` provenance and `ActivityClassifier`; automatic thumbnail blurring in the browser (`1174` blurred today).
- **What we had to compromise / compensate:** Privacy strictly overrides context richness — private windows leave intentional gaps in timelines and continuity.
- **Failures, edge cases & limitations:** Domain denylists cannot detect private documents hosted on general platforms (Google Drive, Notion); backups do not run synchronous cross-DB deletion across all 12 SQLite files; strict CORS blocks inspection on a small fraction of images.
- **The true ideal:** Per-page/per-document privacy toggle in the extension popup, one unified `forget(item_or_day)` cascade across all DBs + backups, and zero-raw-text default retention on non-AI/non-search sites.

---

## 2.1 Observer Graph & Cross-Site Continuity
- **Files:** [steps.py](file:///c:/claude.env/dhriti-repo/dhriti/steps.py), [links.py](file:///c:/claude.env/dhriti-repo/dhriti/links.py), [observer.py](file:///c:/claude.env/dhriti-repo/dhriti/observer.py), [pieces.py](file:///c:/claude.env/dhriti-repo/dhriti/pieces.py), [ideas.py](file:///c:/claude.env/dhriti-repo/dhriti/ideas.py), [knowledge.py](file:///c:/claude.env/dhriti-repo/dhriti/knowledge.py)
- **Goal & Intention:** Reconstruct the **true cross-site, cross-day story** of what led to what (e.g., *Asraya → Google Form → 71m gap → Google Drive JD PDF*), clustering related work into named `pieces`.
- **What we have / done today:** `steps.py` cleans URLs (`_clean_url()`) and keeps 7-day `prior_urls` (isolated by `private`); `links.py` links by exact URL, navigation click (`fact`), boilerplate-filtered title overlap (`_TITLE_NOISE`), and embeddings; `observer.py` runs guarded `tiebreak()` LLM calls on ambiguous pairs; `pieces.py` groups linked steps into named clusters (`19 lines · 57 steps · 13 fact-linked` today).
- **What we gained:** Fixed orphan chains across long gaps (`Asraya → JD PDF`); filtered junk titles (`Redirect`, `Loading...`); stopped `"Official Teaser"`/`"GitHub"` false collisions; surfaced cross-site clusters on `/time` via `spine.py`.
- **What we had to compromise / compensate:** `observer.sqlite3` runs separately from `trail.sqlite3` to avoid a risky live DB migration; `ideas.py` uses normalized substring overlap locally for speed.
- **Failures, edge cases & limitations:** Substring overlap in `ideas.py` confuses coincidental page exposure with causation; `tiebreak()` only sees short step text (not full surrounding context); `/day` and `/trail` still read `trail.sqlite3` directly instead of `observer.sqlite3`.
- **The true ideal:** One single append-only causal event graph serving `/thoughts`, `/trail`, `/day`, `/time`, and `pipeline.py` — where every edge carries explicit provenance (`click_fact`, `url_match`, `chat_reply`, `llm_inferred`, `weak_lexical`) and confidence.

---

## 2.2 The Trail Tree & Topic Naming
- **Files:** [trail.py](file:///c:/claude.env/dhriti-repo/dhriti/trail.py), [trail_links.py](file:///c:/claude.env/dhriti-repo/dhriti/trail_links.py), [trail_topics.py](file:///c:/claude.env/dhriti-repo/dhriti/trail_topics.py), [chats.py](file:///c:/claude.env/dhriti-repo/dhriti/chats.py), [chat_context.py](file:///c:/claude.env/dhriti-repo/dhriti/chat_context.py), [trail.js](file:///c:/claude.env/dhriti-repo/dashboard/trail.js)
- **Goal & Intention:** Show searches, AI chats, and videos as readable branches on `/trail`, detecting topic jumps / springboarding and powering the floating pill.
- **What we have / done today:** `trail_topics.py` embeds 84 fixed topic descriptions locally (below `0.55` becomes `"Other topic"`). `trail.py` links via `came_from` (`fact`), same `chat` ID (`clear`), local cosine similarity (`maybe`, with compiler-search guard), and optional Groq `trail_links.py`. `/trail` now attaches read-only `detail` + `url` provenance from `record.sqlite3`/`chats.sqlite3` (`35 / 43` live entries).
- **What we gained:** Clean centered timeline rail, no false welding of unrelated AI chats to quick compiler lookups, no 0-second root blamed for 53 minutes of child chats, and exact quoted prompt/search provenance right under each node.
- **What we had to compromise / compensate:** Raw text is never stored inside `trail.sqlite3` (looked up read-only on display); video titles are clipped to 5 words (`short_title()`) in `trail.sqlite3` for privacy/compactness.
- **Failures, edge cases & limitations:** The 84 static topics fail on niche/new subjects (`Montserrat and Lora`, `Pinterest`, `GPT Ada Opus 5.6 cancer` → `"Subject not recognised"`); separate from `observer.sqlite3` so counts can diverge (`43` trail entries vs `57` observer steps today).
- **The true ideal:** Assign free-form 2–5 word subjects + intent via cached `ActivityClassifier` whenever local similarity falls below threshold (using full safe context + YouTube metadata) and merge `trail` into the unified `observer`/`spine` graph.

---

## 2.3 Shadow Intelligence Pipeline & Hypotheses
- **Files:** [pipeline.py](file:///c:/claude.env/dhriti-repo/dhriti/pipeline.py), [lanes.py](file:///c:/claude.env/dhriti-repo/dhriti/lanes.py), [trail_decay.py](file:///c:/claude.env/dhriti-repo/dhriti/trail_decay.py), [drift_sprt.py](file:///c:/claude.env/dhriti-repo/dhriti/drift_sprt.py), [breakpoint.py](file:///c:/claude.env/dhriti-repo/dhriti/breakpoint.py), [calibrate.py](file:///c:/claude.env/dhriti-repo/dhriti/calibrate.py), [entry_focus.py](file:///c:/claude.env/dhriti-repo/dhriti/entry_focus.py), [hypotheses.py](file:///c:/claude.env/dhriti-repo/dhriti/hypotheses.py), [evidence_layer.py](file:///c:/claude.env/dhriti-repo/dhriti/evidence_layer.py)
- **Goal & Intention:** Separate concurrent activity lanes, detect drifting/spiralling vs settling (`drift_sprt`), pick non-annoying interruption moments (`breakpoint`), maintain competing explanations (`hypotheses`), and calibrate thresholds from user feedback.
- **What we have / done today:** Pure stdlib math/state machines running **read-only in shadow mode**. Includes `is_swipe_feed()` guard isolating YouTube Shorts, Reels, TikTok, and Reddit home feed so random algorithm swipes never count as springboarding.
- **What we gained:** Deterministic, zero-cost, easily testable architecture separating observation from interpretation (`evidence_layer.py`); immune to algorithmic swipe-feed pollution.
- **What we had to compromise / compensate:** Kept read-only (shadow mode) until its input similarity signals (`local_sim`, `goal_sim`) are trustworthy; `hypotheses.py` uses 6 fixed templates rather than LLM-generated hypotheses to keep latency low.
- **Failures, edge cases & limitations:** Prediction confirmation in `hypotheses.py` relies on token overlap (heuristic confidence, not true probability); `local_sim`/`goal_sim` degrade whenever topics are `"Other topic"`; not yet driving live Butler interventions.
- **The true ideal:** Feed `pipeline.py` from `ActivityClassifier` + unified `spine` events; replace token-overlap checks with verifiable behavioral events (e.g., *"returned to goal tab within 15 min"*); promote from shadow to live gradually with feedback calibration (`calibrate.py`).

---

## 3.1 Role & Competency Classifier (Performer vs Meta vs Delegated vs Audience)
- **Files:** [classifier.py](file:///c:/claude.env/dhriti-repo/dhriti/classifier.py), [my_day.py](file:///c:/claude.env/dhriti-repo/dhriti/my_day.py), [doing.py](file:///c:/claude.env/dhriti-repo/dhriti/doing.py), [stage_ratio.py](file:///c:/claude.env/dhriti-repo/dhriti/stage_ratio.py), [balance_target.py](file:///c:/claude.env/dhriti-repo/dhriti/balance_target.py)
- **Goal & Intention:** Honestly separate **Building competency** (active study/practice aligned with goals), **Project meta & design** (auditing/designing Dhriti/portfolio — active thinking, not studying), **Delegated to AI** (Antigravity, Cursor, Claude Code), **Asking & talking**, and **Curiosity & Audience** (passive watching, news, feeds).
- **What we have / done today:** Context-aware, permanently cached **`ActivityClassifier`** using `llm.call_multi_json()` (Groq → Gemini → OpenRouter). Precedence: **manual override** → **explicit goal match** → **cached LLM `ActivityClassifier`** (reads real snippets, YouTube metadata from `vidura.sqlite3`, active goals, and past user corrections as few-shot examples) → offline regex/embedding fallback (`doing.py` / `my_day.py`).
- **What we gained:** Verified live on **11 / 11** real threads today (`GPT Ada Opus 5.6 cancer` → `AI news / curiosity`, `What’s new or changed recently?` → `Dhriti feature review / meta`, `Pinterest` → `curiosity`, etc.) with a visible 1-line `reason` on every `/day` thread card — **no more daily regex whack-a-mole**.
- **What we had to compromise / compensate:** Runs at the thread level (cached permanently in SQLite, capped at 8 fresh online calls per render) rather than calling an LLM on every keystroke; keeps deterministic regexes as an offline fallback.
- **Failures, edge cases & limitations:** First load of brand-new threads takes ~1s/thread before caching; videos **not** yet saved in `vidura.sqlite3` don't have full description/tags until `video_facts.py` is wired in; desktop IDE time (`Antigravity IDE`) still cannot distinguish reviewing vs passively accepting agent edits.
- **The true ideal:** Enrich every new YouTube/web event via `video_facts.py` before calling `ActivityClassifier`; classify at **ingest time** in a background worker (0 ms UI load); use actual skill-proof signals (git commits, compiler runs, quiz recall) alongside time classification.

---

## 3.2 Multi-Turn Prompt Stance & Avoidance Detection
- **Files:** [prompt_stance.py](file:///c:/claude.env/dhriti-repo/dhriti/prompt_stance.py), [chat_guard.py](file:///c:/claude.env/dhriti-repo/dhriti/chat_guard.py), [chatguard_content.js](file:///c:/claude.env/dhriti-repo/extension/chatguard_content.js)
- **Goal & Intention:** Detect *how* you are using an AI chat across turns — studying/quizzing (`participant_study`) vs building vs meta-recursion/procrastination/validation-seeking/grandiose escapism — and show an inline Butler nudge inside ChatGPT/Gemini.
- **What we have / done today:** 6 regex pattern banks + `MetaStreakTracker` wired into `/api/focus/judge` → `extension/chatguard_content.js` inline banner (prefixed with `Sir —` / `Mr Bharath —`). Caught `21 / 22` on your saved 82-page avoidance PDF with `0` false `participant_study`.
- **What we gained:** Catches avoidance loops *right inside ChatGPT/Gemini* where they actually happen, instead of only in a post-hoc report.
- **What we had to compromise / compensate:** Uses local regexes for zero-latency inline feedback during typing/sending rather than blocking chat submission on an LLM round-trip.
- **Failures, edge cases & limitations:** Subtle new phrasings of avoidance bypass regexes; technical words overlapping English (`having`, `pattern`, `focus`) require negative guards.
- **The true ideal:** Use regexes only as a fast hint, and run a cached `call_multi_json()` stance check asynchronously every 2–3 turns using the last 4 turns of the chat to push a sharp, honest inline nudge only when avoidance is genuinely recurring.

---

## 4.1 Goals & Performer/Audience Balance Target
- **Files:** [focus.py](file:///c:/claude.env/dhriti-repo/dhriti/focus.py), [balance_target.py](file:///c:/claude.env/dhriti-repo/dhriti/balance_target.py), [matters.py](file:///c:/claude.env/dhriti-repo/dhriti/matters.py), [rituals.py](file:///c:/claude.env/dhriti-repo/dhriti/rituals.py), [day_plan.py](file:///c:/claude.env/dhriti-repo/dhriti/day_plan.py), [contract.py](file:///c:/claude.env/dhriti-repo/dhriti/contract.py), [day_window.py](file:///c:/claude.env/dhriti-repo/dhriti/day_window.py)
- **Goal & Intention:** Let you set daily/weekly goals and a Performer % target (`day` > `week` > `default`), avoid nagging in the first 10 minutes, and nudge after 3 hours if no goal is set (with a `"No goal today"` option that offers anti-springboarding).
- **What we have / done today:** `FocusStore` (`focus.json`), `balance_target.py` (fixed so read-only calls never mutate settings; humanized `recovery_min > 360`), sealed plan checkboxes (`rituals.py`), visual Performer ↔ Audience balance scale bar on `/day`.
- **What we gained:** Active goals directly anchor `ActivityClassifier`'s `goal_match` and `bucket` decisions; clear visual progress bar instead of raw text only.
- **What we had to compromise / compensate:** Live ratios fluctuate heavily early in the day (mitigated with warmup delay, not completely eliminated).
- **Failures, edge cases & limitations:** Empty goals degrade competency classification; goal nudges only surface prominently if you visit `/day` (not yet pushed everywhere as a gentle OS/browser notification).
- **The true ideal:** Zero-friction morning confirmation (*"Continuing SQL interview prep today?"*) inferred automatically from recent arcs + commitments, with event-driven Butler milestone/recovery nudges respected once dismissed.

---

## 4.2 Beliefs, Values, Wants, Promises & Commitments
- **Files:** [beliefs.py](file:///c:/claude.env/dhriti-repo/dhriti/beliefs.py), [values.py](file:///c:/claude.env/dhriti-repo/dhriti/values.py), [wants.py](file:///c:/claude.env/dhriti-repo/dhriti/wants.py), [promises.py](file:///c:/claude.env/dhriti-repo/dhriti/promises.py), [commitments.py](file:///c:/claude.env/dhriti-repo/dhriti/commitments.py), [stands.py](file:///c:/claude.env/dhriti-repo/dhriti/stands.py), [task_balancer.py](file:///c:/claude.env/dhriti-repo/dhriti/task_balancer.py), [life_bubbles.py](file:///c:/claude.env/dhriti-repo/dhriti/life_bubbles.py), [life_mirror.py](file:///c:/claude.env/dhriti-repo/dhriti/life_mirror.py)
- **Goal & Intention:** Remember non-screen life responsibilities, future commitments, and personal beliefs — resurfacing neglected responsibilities without turning every chat into a to-do list.
- **What we have / done today:** Manual *Away from the screen* CRUD (including `Remove`) plus rule/regex extractors (`commitments.py`: 7 regexes, `wants.py`: 7 regexes, etc.).
- **What we gained:** Captures offline context and commitments alongside digital focus goals.
- **What we had to compromise / compensate:** Regex extractors avoid LLM calls for speed and zero cost, which limits nuance.
- **Failures, edge cases & limitations:** Regexes trigger false positives on hypotheticals (*"I'll do that later"*) and miss indirect commitments; several modules remain loosely coupled and barely visible on `/day`.
- **The true ideal:** One lightweight LLM commitment extractor running on explicit user declarations/end-of-day chat summaries (never random side remarks), surfaced calmly in `/goals` and Butler briefings when genuinely overdue.

---

## 5.1 Butler Persona & Dynamic Speech
- **Files:** [butler.py](file:///c:/claude.env/dhriti-repo/dhriti/butler.py), [nudge.py](file:///c:/claude.env/dhriti-repo/dhriti/nudge.py), [drift_note.py](file:///c:/claude.env/dhriti-repo/dhriti/drift_note.py), [docs/VOICE.md](file:///c:/claude.env/dhriti-repo/docs/VOICE.md)
- **Goal & Intention:** A classy English butler (`Sir` / `Mr Bharath`, expandable to Telugu later) giving calm, varied, context-aware remarks on `/day`, `/now`, inline in AI chats, and via notifications — with an On/Off master switch and shift-start greeting.
- **What we have / done today:** Dynamic LLM phrasing grounded in verified `SO FAR TODAY` facts (no more hallucinating `"yesterday"`), On/Off master switch + anti-springboarding toggle in both `/tester` and `extension/popup.html`, shift-start greeting on enable/save, unified onto `llm.call_multi_json()` (Groq → Gemini → OpenRouter).
- **What we gained:** Varied, non-robotic voice grounded in today's real stats, resilient across multiple API providers, with one-click mute/enable.
- **What we had to compromise / compensate:** Falls back to static English templates when offline/rate-limited; Telugu dialogue mode awaits your custom lines.
- **Failures, edge cases & limitations:** Quiet if you stay away from `/day` and AI chats (desktop/browser toast delivery isn't unified across every trigger yet).
- **The true ideal:** Single `llm.call_multi_json()` backend + trust-calibrated delivery (`breakpoint.py` + `helped.py`) that speaks *only* when genuinely useful, stays silent when you're in flow, and supports instant persona switching (English Butler / Telugu mode).

---

## 5.2 Focus Timer, Floating Pill & Ambient Sound
- **Files:** [timer.js](file:///c:/claude.env/dhriti-repo/dashboard/timer.js), [focus_bar.js](file:///c:/claude.env/dhriti-repo/extension/focus_bar.js), [nav.js](file:///c:/claude.env/dhriti-repo/dashboard/nav.js), [background.js](file:///c:/claude.env/dhriti-repo/extension/background.js)
- **Goal & Intention:** Live work/break countdown visible inside the floating pill on **every website** (no need to keep Dhriti open), with ambient sound that survives page navigation.
- **What we have / done today:** `/api/timer/state` (`timer_state.json`) synced between `/timer` and `focus_bar.js` through `extension/background.js` `DAEMON_CALL` allowlist; `dhriti_noise` persisted in `localStorage`.
- **What we gained:** Constant subtle awareness of remaining work/break time across tabs without context-switching back to the dashboard.
- **What we had to compromise / compensate:** Relies on polling `/api/timer/state` through the extension background script; browser autoplay policies restrict starting fresh audio without user interaction.
- **Failures, edge cases & limitations:** Needs a one-time extension reload in `brave://extensions` after script changes.
- **The true ideal:** Zero-latency `chrome.storage` + WebSocket/SSE sync across all tabs, seamless break transition chime, and one-click timer start/pause directly from the floating pill.

---

## 5.3 Blocking, Friction, Timed Sites & Break-Glass
- **Files:** [blocked.js](file:///c:/claude.env/dhriti-repo/extension/blocked.js), [timegate.js](file:///c:/claude.env/dhriti-repo/extension/timegate.js), [timed_sites.py](file:///c:/claude.env/dhriti-repo/dhriti/timed_sites.py), [search_escape.py](file:///c:/claude.env/dhriti-repo/dhriti/search_escape.py), [break_glass.py](file:///c:/claude.env/dhriti-repo/dhriti/break_glass.py), [break_glass_friction.py](file:///c:/claude.env/dhriti-repo/dhriti/break_glass_friction.py), [interstitial.js](file:///c:/claude.env/dhriti-repo/extension/interstitial.js), [decompression.py](file:///c:/claude.env/dhriti-repo/dhriti/decompression.py), [pivot.py](file:///c:/claude.env/dhriti-repo/dhriti/pivot.py), [topic_lock.py](file:///c:/claude.env/dhriti-repo/dhriti/topic_lock.py), [topic_gate.py](file:///c:/claude.env/dhriti-repo/dhriti/topic_gate.py), [youtube_chain.js](file:///c:/claude.env/dhriti-repo/extension/youtube_chain.js), [checklist_overlay.js](file:///c:/claude.env/dhriti-repo/extension/checklist_overlay.js), [suppress.js](file:///c:/claude.env/dhriti-repo/extension/suppress.js)
- **Goal & Intention:** Graduated resistance when you drift — timed allowances (`reddit.com`, `pinterest.com`), anti-springboarding prompts, exam lockouts, deliberate pivots, and break-glass friction.
- **What we have / done today:** Extension content/background scripts backed by `/api/focus/judge` and policy rules, plus quick `Anti-springboarding` toggle inside `extension/popup.html`.
- **What we gained:** Configurable resistance without forcing all-or-nothing blocking.
- **What we had to compromise / compensate:** Conservative defaults (watch/nudge before hard block) to avoid frustrating false positives before classification accuracy is rock solid.
- **Failures, edge cases & limitations:** Advanced controls (`Before an exam / Stop Dhriti`) are still tucked inside `/tester` instead of surfaced inline where you need them; hard blocks depend on accurate goal/activity classification.
- **The true ideal:** Single graduated policy ladder (`observe → capture → gentle reminder → question → warning → temp hold → authorised block`) driven by calibrated confidence, with exam-lock and emergency pause right inside the popup.

---

## 5.4 Learning Proof, Review & Spaced Repetition
- **Files:** [review.py](file:///c:/claude.env/dhriti-repo/dhriti/review.py), [fsrs.py](file:///c:/claude.env/dhriti-repo/dhriti/fsrs.py), [learning_proof.py](file:///c:/claude.env/dhriti-repo/dhriti/learning_proof.py), [anchor_proof.py](file:///c:/claude.env/dhriti-repo/dhriti/anchor_proof.py), [oa_simulator.py](file:///c:/claude.env/dhriti-repo/dhriti/oa_simulator.py), [project_defense.py](file:///c:/claude.env/dhriti-repo/dhriti/project_defense.py), [bootcamp.py](file:///c:/claude.env/dhriti-repo/dhriti/bootcamp.py), [capability.py](file:///c:/claude.env/dhriti-repo/dhriti/capability.py), [reflection_bank.py](file:///c:/claude.env/dhriti-repo/dhriti/reflection_bank.py), [parked_return.py](file:///c:/claude.env/dhriti-repo/dhriti/parked_return.py), [resurface.py](file:///c:/claude.env/dhriti-repo/dhriti/resurface.py), [aftermath.py](file:///c:/claude.env/dhriti-repo/dhriti/aftermath.py)
- **Goal & Intention:** Prove *actual competency* (not just hours logged) using FSRS spaced repetition, recall checks, OA simulations, project defense prompts, parked-thought resurfacing, and end-of-day aftermath summaries.
- **What we have / done today:** Complete FSRS scheduler, parked thought tables, recall checks, and simulator endpoints already built in the backend.
- **What we gained:** Solid foundation to separate *studying* from *demonstrated mastery*.
- **What we had to compromise / compensate:** Deferred deep UI integration while fixing core observation, trail, and classification correctness first.
- **Failures, edge cases & limitations:** Fragmented across separate endpoints and rarely triggered organically inside `/day` or `/goals`.
- **The true ideal:** After a goal or study block finishes, Butler calmly schedules one 60-second recall / project-defense question via FSRS — turning verified recall directly into your competency score.

---

## 6.1 Vidura Ingestion, Multi-Collection Sync & Sorting
- **Files:** [vidura.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura.py), [vidura_corpus.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_corpus.py), [vidura_facets.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_facets.py), [video_sort.py](file:///c:/claude.env/dhriti-repo/dhriti/video_sort.py), [video_facts.py](file:///c:/claude.env/dhriti-repo/dhriti/video_facts.py), [sync_playlist.py](file:///c:/claude.env/dhriti-repo/sync_playlist.py)
- **Goal & Intention:** Remember **everything you saved** across Liked videos, Watch Later, and named playlists without overwriting memberships, and organize them into learned interests.
- **What we have / done today:** `collection` + `item_collection` preserve multi-playlist memberships; `content_item.source` retains first import origin; `video_sort.py` sorted `2,305 / 2,499` videos into shelves/subjects; `ActivityClassifier` reuses `vidura.sqlite3` metadata for YouTube classification.
- **What we gained:** Real personal video library independent of YouTube's algorithmic feed; shared metadata enrichment with Dhriti's classifier.
- **What we had to compromise / compensate:** Relies on local YouTube cookies + `--channel @handle` when auto-detection fails.
- **Failures, edge cases & limitations:** No automatic reconciliation removing stale memberships when you remove a video from a YouTube playlist; `video_facts.py` isn't yet called live for **unsaved** videos you watch during the day.
- **The true ideal:** Incremental playlist reconciliation + live `video_facts.py` metadata fetch for *any* watched YouTube video so Dhriti always sees channel description, tags, and summary before judging.

---

## 6.2 Vidura Hybrid Retrieval, Mixed Home Feed & Rotation
- **Files:** [vidura_semantic.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_semantic.py), [vidura_home.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_home.py), [vidura_feed.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_feed.py), [vidura_surface.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_surface.py), [vidura_watcher.py](file:///c:/claude.env/dhriti-repo/dhriti/vidura_watcher.py)
- **Goal & Intention:** *"I remember what you saved — tell me roughly what you're looking for, and I'll find it."* Plus a calm, shuffled mixed home feed drawn **only** from your saved playlists/liked items (no external Shorts/clickbait).
- **What we have / done today:** `vidura_semantic.py` implements FTS5 lexical + BM25 structured + embedding semantic + RRF fusion + MMR diversity, **already wired** to `/api/vidura/semantic/search` in [bridge.py](file:///c:/claude.env/dhriti-repo/dhriti/bridge.py#L465). `vidura_home.py` provides interest sections and `saved_at` oldest-item rotation; `/day` surfaces one oldest forgotten gem.
- **What we gained:** Strong false-positive protection on auto-banners; hybrid RRF retrieval active on the live API; broad multi-branch recall without drowning saved items in recommendations.
- **What we had to compromise / compensate:** Interest sections default to 6 shelves (≥ 3 videos each) to keep the UI calm rather than rendering dozens of tiny rows.
- **Failures, edge cases & limitations:** Needs a true **all-tags shuffled mixed home feed** toggle on `/vidura` (currently grouped by shelves).
- **The true ideal:** One clear **Saved / Related / External** separation everywhere and a YouTube-style **Shuffle All Saved** calm home feed drawing purely from your library.

---

## 7.1 Dashboard Pages & Navigation Guidance
- **Files:** `dashboard/*.html`, `dashboard/*.js`, `dashboard/*.css`
- **Goal & Intention:** Calm, honest, self-explanatory pages where links guide you smoothly to the exact setting/control instead of dumping you into generic Settings.
- **What we have / done today:** Inline Settings deep links (e.g. Private windows on `/noticed`), visual balance scale + LLM thread reasons on `/day`, quoted provenance + `Open ↗` links on `/trail`, **Today in detail** + honest **Patterns** & **The week** totals on `/time`, highlighted active goals on `/goals`, popup quick toggles for Butler & Anti-springboarding.
- **What we gained:** Every major page now explains *why* something is shown or missing instead of leaving cryptic states.
- **What we had to compromise / compensate:** `/tester` still holds dozens of legacy switches until each is progressively paired with inline pulsing deep-links.
- **Failures, edge cases & limitations:** `/thoughts` (`observer.sqlite3`), `/trail` (`trail.sqlite3`), and `/chats` (`chats.sqlite3`) still render slightly different counts because writes are not yet unified.
- **The true ideal:** One shared `spine` data model driving every page, pulsing highlight deep-links for every setting across the app, and zero conflicting numbers between pages.

---

## 8.1 Infrastructure, LLM Router, Caching & Verification
- **Files:** [llm.py](file:///c:/claude.env/dhriti-repo/dhriti/llm.py), [caching.py](file:///c:/claude.env/dhriti-repo/dhriti/caching.py), [spine.py](file:///c:/claude.env/dhriti-repo/dhriti/spine.py), [bridge.py](file:///c:/claude.env/dhriti-repo/dhriti/bridge.py), [daemon.py](file:///c:/claude.env/dhriti-repo/dhriti/daemon.py), [cli.py](file:///c:/claude.env/dhriti-repo/dhriti/cli.py), [self_check.py](file:///c:/claude.env/dhriti-repo/dhriti/self_check.py), [health.py](file:///c:/claude.env/dhriti-repo/dhriti/health.py), [works.py](file:///c:/claude.env/dhriti-repo/dhriti/works.py), [tester.py](file:///c:/claude.env/dhriti-repo/dhriti/tester.py)
- **Goal & Intention:** Fast, resilient, low-cost local daemon using your multi-provider API keys responsibly, with checks that measure **semantic accuracy** rather than only `HTTP 200`s.
- **What we have / done today:** Zero-dependency `call_multi_json()` router in `llm.py` rotating **Groq (`gpt-oss-20b` → `gpt-oss-120b`) → Gemini (`gemini-2.5-flash`) → OpenRouter (`gemini-2.0-flash-001`)** with 429 cooldowns, `Requests` quota tracking, and permanent provider-agnostic `AnswerCache`. `spine.py` exposes `/api/spine/day` with explicit cross-store `divergence` warnings.
- **What we gained:** All configured API keys in `~/.dhriti/.env` are accessible through one clean switchboard instead of being locked to Groq-only; instant cache hits after first classification.
- **What we had to compromise / compensate:** Stdlib-only router (no `litellm` dependency bloat); `bridge.py` remains a 203 KB monolith kept intact to avoid unnecessary churn while wiring features cleanly.
- **Failures, edge cases & limitations:** Automated checks (`self_check.py`, `works.py`) still focus heavily on *liveness* (`HTTP 200`, DB exists, job ran) rather than semantic accuracy regression.
- **The true ideal:** Every LLM caller (`classifier.py`, `butler.py`, `observer.py`, `trail_links.py`) goes through one unified router + cache + privacy gate, backed by a real semantic regression suite built from anonymized Takeout + edge-case arcs.
