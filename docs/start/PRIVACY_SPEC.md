# Dhriti Privacy Specification (Authoritative)

> **Status:** Authoritative current policy as of 2026-12-30.  
> Older brainstorming and research notes (including `docs/archive/*` and historical `IDEAS.md` notes) are kept for history only and **do not** override this specification.

## 1. Local-First Processing
- All databases live on the user's laptop under `~/.dhriti/` (`record.sqlite3`, `trail.sqlite3`, `observer.sqlite3`, `screen.sqlite3`, `chats.sqlite3`, `vidura.sqlite3`, `answers.sqlite3`).
- Local embedding & semantic checks run on-device via the sidecar.
- Nothing leaves the laptop unless the user enables an explicit online switch.

## 2. Private Windows & Hidden Rows
- **Default:** `record_private` is **off** by default. Private-window trail data lives in memory only and is never joined with ordinary history.
- Rows marked `private=1` or `hidden=1` in `record.sqlite3` / `chats.sqlite3` are excluded from `ActivityClassifier`, `reclassify.py`, `DiscoveryGraph`, `trail_links.py`, `thought.py`, and daily provenance previews.

## 3. Online Consent Switches
- **`trail_links`:** Sends scrubbed ordinary searches and AI questions (never blocked text, private windows, or video titles) to **Groq only** (user agreement 2026-12-23).
- **`online_analysis`:** Defaults to **`off`**. Gates multi-provider LLM enrichment (`ActivityClassifier`, `ProjectStories`). Not included in `THROUGH_PAUSE`.
- **`max_privacy` recipe** (`/settings#recipes`): Turns off `full_record`, `record_history`, `record_private`, `chat_record`, `trail_links`, `llm_judge`, `library_sort`, and `online_analysis` together.

## 4. Redaction & Deletion
- Showcase redaction (`dhriti/redact.py` → `~/.dhriti/redactions.json`) hides sensitive titles, text, URLs, `domain`, and `project` from Trail/API outputs while keeping timestamp, app, and duration honest.
- Deleting a trail day or clearing the record removes the underlying stored rows; manual user overrides (`sure="you"`, `kind` ending in `"!"`) are never overwritten by automatic reclassifiers.

## 5. Local API Security
- The bridge binds strictly to loopback (`127.0.0.1`).
- `_foreign()` rejects non-loopback `Host` and non-loopback / non-extension `Origin` headers across all `/api/`, `/events`, `/proof`, `/break-glass/`, `/pivot/`, `/ritual/`, `/targets`, `/guard/`, `/parking/`, `/life/`, `/decompression/`, `/ledger/`, and `/stats/` routes.
- Shutdown routes (`/api/daemon/stop`, `/api/system/shutdown`) are **POST-only** (`GET` returns `405`).
- `/events` uses stable `event_id`s, up to 200 events per batch, idempotent deduplication, and acked-only queue clearing.

## 6. Public Evaluation Fixtures (`fixtures/real_eval/`)
- Per explicit operator decision, `fixtures/real_eval/` contains a scrubbed 4-day cross-site evaluation bundle (emails, tokens, Windows paths, and tracking parameters stripped) intentionally retained for realistic testing instead of artificial toy data.
