# Dhrithi Product Completion Blueprint

**Status:** proposed product contract and implementation plan  
**Scope:** goal lifecycle, workday, parked thoughts, Butler delivery, Springboard, intervention receipts, dashboard/UI, accessibility, reliability, privacy, and onboarding.

This document records the intended end-to-end behaviour. It is not a claim that the features already exist. Each item must be mapped to the current implementation, classified as working/partial/missing, implemented in small reviewable changes, and verified with tests and ordinary Windows use.

## 1. Product principles

1. **The owner is in charge.** Dhrithi observes and enforces only rules the owner has chosen. There is no separate Dhrithi admin role. Windows administrator permission is an operating-system permission, not a Dhrithi authority role.
2. **No goal is not a violation.** When anti-springboarding is enabled and there is no active goal, Butler may invite the owner to set one. Dhrithi must not label activity off-focus or block it merely because no goal exists.
3. **Explain every intervention.** Every warning, fold, block, reminder, or system action must say what happened, why, which rule caused it, what evidence was used, who/what enforced it, and what the owner can do next.
4. **One decision, many surfaces.** Butler notifications, the Focus Bar, blocked pages, dashboard history, and event ledger must render the same structured decision record rather than independently inventing explanations.
5. **No silent loss.** Unfinished goals, postponed work, and parked thoughts must never disappear on a date rollover or app restart without an explicit retention/deletion rule.
6. **Honest uncertainty.** Distinguish observed facts from inference. If provenance or delivery is unknown, say so rather than attributing it to Dhrithi, the OS, or the browser without evidence.
7. **Useful by default, adjustable later.** Make Butler visibly and reliably work before tuning notification frequency or quietness.

## 2. Goal lifecycle and scheduling

### 2.1 Canonical goal states

Use a single explicit lifecycle with auditable transitions:

- `draft`: being composed; not yet active.
- `active`: selected for today's work window.
- `paused`: temporarily not accumulating active work time.
- `carried_forward`: unfinished active work moved to the next working day by the rollover rule.
- `postponed`: deliberately deferred to a chosen date or the unscheduled postponed list.
- `completed`: owner-confirmed completion.
- `dropped`: owner decided it is no longer needed.
- `archived`: historical record retained but no longer active.
- `deleted`: owner-requested deletion, subject to documented deletion semantics.

Do not conflate carried-forward with postponed: carried-forward means unfinished work continues by default; postponed means the owner deliberately removes it from today's active priorities.

### 2.2 Default rollover

At the end of a goal's time window or the configured workday:

1. Stop active-time accumulation.
2. Preserve the goal and its history.
3. If unfinished and active, carry it forward to the next workday by default.
4. Keep explicitly postponed goals in the postponed collection; do not automatically promote them into today's active list.
5. Present a concise next-day Butler notice identifying the carried-forward goal and offering **Continue today**, **Postpone**, **Drop**, and **Review details**.
6. If the owner has already chosen a different rollover rule for that goal, honour it.
7. If the app or machine was off at rollover, reconcile once on next startup using the saved timezone and workday boundary; never duplicate the transition or notification.

Rollover must be idempotent and preserve original created/start dates and transition history.

### 2.3 Workday and goal windows

Provide owner-configurable workday start/end times, timezone, working days, breaks, and optional grace period. Goals can be:

- **Time-bound:** has a planned start/end or duration.
- **All-day:** available throughout the workday without a fixed end before workday close.
- **Unscheduled:** stored in the postponed/backlog collection, not competing with active goals.

When a goal window ends, pause tracking and ask whether to continue/extend, carry forward, or postpone. At workday close, show an end-of-day review. Do not silently keep an all-day goal active overnight.

If all active goals are completed, Butler should acknowledge completion and offer a clear next step: review postponed work, add a goal, or close the workday. Do not invent a new goal or keep enforcing a completed one.

### 2.4 Postponed work

Create a persistent **Postponed** area across all dates, with:

- goal title and optional notes;
- original creation date and most recent postponement date;
- intended resume date (optional);
- reason (owner-entered or selected);
- source goal/related project;
- time already invested and postponement count;
- actions: **Add to today**, **Schedule**, **Resume**, **Edit**, **Complete**, **Drop**, **Delete**.

Selecting an item for today must confirm how it fits with current active goals and avoid silently exceeding a configured goal capacity. Postponed items do not count as today's goals until explicitly selected.

### 2.5 Similar/duplicate goal detection

When a new goal resembles an active, carried-forward, postponed, or recently completed goal, Butler may offer a comparison. It must show the matching item and why it appears similar, then offer **Resume existing**, **Create separately**, and **Compare**. Never auto-merge or prevent creation solely on similarity. Use deterministic exact/normalised matching first; semantic similarity, if used, must be clearly marked as a suggestion and have a conservative threshold. Avoid sending private goal text to an external service unless explicitly enabled.

## 3. Goal history, time tracking, and retention

Each goal should record:

- created, scheduled, first-started, resumed, completed, dropped, and archived timestamps;
- status-transition history and reason;
- active work duration (not elapsed wall-clock duration);
- pause/resume intervals;
- days carried forward and times postponed;
- linked parked thoughts and relevant work sessions;
- completion confirmation source (owner action, never inferred from activity alone).

Time tracking must pause at workday close, goal-window end, explicit pause, app shutdown, and other defined inactive states. Reconcile crash/restart gaps conservatively; never count unknown downtime as work. Let the owner correct tracked time with an audit note.

Provide a **History / Archive** checklist with filters for active, carried-forward, postponed, completed, dropped, and archived; date range; search; and project/area. Completed records may be auto-archived and deleted after a configurable retention period (proposed default: 30 days after completion), but the policy must be explained before enabling deletion. Postponed and unfinished work must not expire under the completed-item retention rule. Provide immediate delete with a clear confirmation and explain what local records/backups are affected. Deletion must be consistent across primary storage, search indexes, caches, exports, and backups according to a documented policy; if a backup cannot be purged immediately, disclose its expiry.

## 4. Parked thoughts and resurfacing

A parked thought is a captured idea or task deliberately removed from immediate attention. It has its own state:

- `parked`
- `ready_for_review`
- `promoted_to_goal`
- `postponed`
- `discarded`

Allow a thought to be linked to a goal/project, or remain unlinked. Preserve that relationship when a goal is carried forward or postponed.

Surface parked thoughts at owner-configured review moments: goal completion, planned break, end-of-day review, or a chosen reminder time. Do not interrupt every capture. Each surfaced thought offers **Make a goal**, **Keep parked**, **Schedule**, **Discard**, and **Open context**. Show when it was parked and why it is resurfacing. If no review moment occurs, retain it and show a dashboard count; never imply that it was delivered if notification delivery failed.

## 5. Butler: event detection, voice, and delivery reliability

### 5.1 Required event-to-message connections

Audit and wire each event end-to-end:

- no active goal while anti-springboarding is enabled: invite the owner to set/select a goal, without blocking;
- repeated topic drift: explain the active goal, the evidence and the threshold; respect the existing two-consecutive-apparently-unrelated-AI-replies warning design where configured;
- Springboard attempt: distinguish a deliberate branch/park action from an accidental topic switch; explain the consequence and offer return/park/continue;
- goal created, paused, resumed, completed, carried forward, postponed, dropped, or approaching its time boundary;
- workday opening, upcoming close, close review, and all-goals-complete;
- parked thoughts ready for review;
- possible duplicate goal;
- notification permission unavailable, daemon/extension disconnected, stale policy, or delivery failure.

Every event needs a stable event ID, source, timestamp, deduplication key, policy/threshold version, decision, delivery attempts, and final delivery status.

### 5.2 Delivery pipeline and visible diagnostics

Trace and test the full chain: event detected → rule evaluated → message composed → notification queued → OS/browser permission checked → notification API called → delivery result recorded → visible notification. Distinguish **generated**, **queued**, **attempted**, **delivered/accepted by platform**, **dismissed** (only if observable), and **failed/unknown**. Do not claim a notification was seen by the owner when the platform cannot confirm that.

Add a **Test Butler notification** action in Settings and a **Butler activity** screen showing recent prompts, their trigger, destination, timestamps, and delivery state. Include actionable diagnostics and one-click repair where safe. Never expose secrets/tokens in logs or UI.

### 5.3 Frequency and quiet hours

Keep frequency/cooldown controls, but first establish reliable baseline delivery. Then support quiet hours, urgency levels, per-event toggles, snooze, and a daily notification summary. Critical system/permission failures should remain discoverable in the dashboard even during quiet hours. Avoid repeated identical notifications; deduplicate and group related events.

### 5.4 Voice

Butler should be recognisably courteous, concise, composed, and helpful, not theatrical or scolding. Use the established Dhrithi voice direction and typography consistently. Each prompt should contain: observation, reason, choice, and a way to inspect/correct. Keep message templates testable and separate from policy decisions.

## 6. Intervention receipt and provenance

Every intervention uses one structured receipt with:

- **What happened** (observable event);
- **Why** (policy decision and human-readable explanation);
- **Rule** (specific setting/rule ID and version);
- **Evidence** (what signals were considered, timestamps, confidence/quality, and what was not observed);
- **Enforcer/source** (Dhrithi component, browser policy, Windows/OS, external policy, or unknown);
- **Scope** (this tab, site, app, session, goal, or time window);
- **Effect** (warned, delayed, folded, blocked, or recorded);
- **Next effect** (what happens if the owner continues);
- **Actions** (return to work, reveal/continue, correct the interpretation, temporary exception, change setting, inspect evidence).

Use the same receipt ID in Butler, Focus Bar, blocked-page explanation, dashboard history, and ledger. Never say Dhrithi blocked something if the browser or OS did. If source is unknown, label it unknown and offer diagnostics.

A reveal/continue action must explain what it reveals and whether the underlying rule remains active. Corrections must feed the relevant feedback path and preserve the original decision for audit.

## 7. Front-end and information architecture

The dashboard should make the current state and next action obvious without requiring the owner to search through pages.

### 7.1 Today / Workbench (home)

Show, in order:

1. current workday status and remaining time;
2. active goal(s), time window, progress, pause/resume and completion;
3. Butler's current message or last meaningful activity and delivery status;
4. carried-forward goals needing today's decision;
5. parked thoughts ready for review;
6. a compact postponed-work count and shortcut;
7. end-of-day review status.

Avoid empty-state dead ends. If no goal exists, show a friendly **Set a goal**, **Choose postponed work**, or **Work without a goal** path. The last option must not be treated as a violation.

### 7.2 Dedicated areas

Provide clear navigation for:

- **Today / Workbench**
- **Goals** (active, scheduled, carried forward)
- **Postponed** (all dates, searchable and filterable)
- **Parked thoughts**
- **History / Archive**
- **Butler activity**
- **Settings & diagnostics**
- existing observation, library, map, and guide areas as appropriate.

Do not create duplicate pages that show conflicting versions of the same state. Use a shared underlying model and link to the full record from summaries.

### 7.3 Goal creation flow

A compact, guided composer should support title, optional description, time-bound/all-day, date/window, priority, project/area, and optional related parked thoughts. Keep required fields minimal. Show a plain-language preview of what will happen at the end of the window. Offer existing similar goals before saving. Permit a quick title-only goal and later editing.

### 7.4 UI states and feedback

Design and test loading, empty, first-run, stale/offline, permission denied, daemon disconnected, partial data, error, success, undo, and destructive confirmation states. Every action should give a visible result. Do not rely on colour alone; show text and icons. Provide contextual explanations and "what can I do now?" links.

### 7.5 Visual system

Keep the established Dhrithi visual identity: restrained Poirot-inspired butler character, Lora for readable body text, Montserrat for controls and utility text, and Poiret One for limited display use. Maintain hierarchy and legibility; do not let decorative type reduce small-text readability. Reuse design tokens for spacing, colour, borders, focus, status, and motion.

## 8. Accessibility and usability

Audit the entire application, not just selected controls:

- complete keyboard-only navigation and visible, logical focus;
- screen-reader names, roles, states, live announcements for Butler messages and status changes;
- semantic headings, landmarks, tables, and form labels;
- focus management and restoration for dialogs, menus, drawers, and navigation;
- errors announced and associated with fields;
- contrast in every theme and state, including disabled and warning states;
- reduced-motion support and no essential information conveyed only by animation;
- text scaling/zoom and responsive layouts;
- colour-independent status labels and non-hover access to actions;
- accessible time pickers, filters, charts, timelines, and notifications;
- no unexpected focus theft or repeated live-region announcements.

Add automated accessibility checks plus manual keyboard and screen-reader test scripts. Accessibility checks should cover real rendered pages and common workflows.

## 9. Backend, data integrity, privacy, and recovery

Map every UI control to the exact API/setting/storage field and prove that it changes runtime behaviour. Audit:

- schema migrations and backward compatibility;
- atomic/idempotent rollover and duplicate event prevention;
- timezone and daylight-saving transitions;
- daemon/extension reconnect and offline queue handling;
- notification permission and platform failures;
- stale policy/cache handling and provenance;
- crash-safe time tracking and conservative gap reconciliation;
- consistent goal/thought state across dashboard, API, ledger, and extension;
- event retention, archive, deletion, indexes, caches, and backups;
- privacy controls and local-only defaults;
- export/import and recovery/backup guidance;
- validation against malformed or stale state;
- safe repair actions with preview and undo where possible.

Use local storage by default. Any external LLM/semantic matching must be optional, disclosed, and governed by the privacy setting. Never log raw private page/chat content when metadata or redacted evidence is sufficient.

## 10. Onboarding, help, and Windows operation

Provide a first-run setup that checks daemon, extension/native host, permissions, storage, notification delivery, and workday settings. Explain each check in plain language and offer safe repair steps. Include a guided first goal and a test Butler notification.

Make the supported Windows launch/update/recovery path authoritative. Reconcile older manual-install instructions with the current launcher/native-host setup. Prefer a one-click launcher and in-app **Check health / Repair connection / Open logs / Restore backup** actions. Users should not need to remember terminal commands or locate project folders for ordinary operation. When a terminal is unavoidable, show a copyable command, explain why it is needed, and provide a non-terminal route when possible.

The in-app Guide should answer task-oriented questions ("How do I postpone this?", "Why was this blocked?", "Why didn't Butler notify me?", "How do I restore yesterday's goal?") and deep-link to the relevant screen.

## 11. Testing and release gates

Do not mark a feature complete because a screen or API exists. Require:

- unit tests for lifecycle transitions, rollover, deduplication, similarity suggestions, time accounting, retention, and receipt rendering;
- API/contract tests for all goal and thought state transitions;
- integration tests for daemon, extension, notification delivery, restart and offline recovery;
- browser tests for Today, goal creation, postpone/resume, parked-thought review, history, and intervention receipts;
- accessibility automation plus manual keyboard/screen-reader checks;
- Windows install, upgrade, first-run, permission-denied, reconnect, backup and restore tests;
- migration tests with existing user data and no destructive reset;
- explicit evidence for each claim in release notes.

A notification test must verify both event creation and the actual platform delivery attempt/result. A rollover test must cover machine-off-at-boundary and repeated startup. A time-tracking test must prove overnight time is not counted as work.

## 12. Implementation sequence

1. **Audit and map:** inventory current code, routes, settings, storage, UI, docs and tests. Mark each requirement working/partial/missing and identify conflicting sources of truth.
2. **Butler reliability:** trace event-to-notification delivery, add delivery diagnostics and a test notification, fix missing wiring.
3. **Goal model:** implement lifecycle, workday, idempotent rollover, and conservative time tracking.
4. **Postponed and parked work:** implement cross-day lists, resume scheduling, similarity suggestions, resurfacing.
5. **UI:** Today workbench, goal composer, postponed, parked thoughts, history/archive, Butler activity and diagnostics.
6. **Intervention receipts:** unify provenance, evidence and actions across all surfaces.
7. **Accessibility and onboarding:** guided setup, task-based help, full keyboard/screen-reader audit and repair flows.
8. **Hardening:** privacy, migrations, retention/deletion, recovery, Windows testing and release gates.

Deliver in small PRs with tests. Do not replace or reset the owner's local working copy. Do not merge a PR while checks are queued, failing, or not run. Keep main unchanged until review and verification are complete.

## 13. Acceptance scenarios

1. No goal + anti-springboarding on → Butler invites goal setup; browsing is not blocked or labelled off-focus.
2. Two consecutive apparently unrelated AI replies with a goal → configured warning appears with evidence and correction action; no unsupported accusation.
3. Goal window ends unfinished → timer pauses; goal is carried forward once; next-day Butler prompt offers continue/postpone/drop.
4. Owner postpones a goal → it appears in the all-dates Postponed area and does not compete with today's active goals.
5. Similar goal created → Butler suggests the existing item and allows a separate goal.
6. Goal completed → owner confirmation is recorded, active tracking stops, and the workday offers a clear next action.
7. Workday closes while machine is off → next startup reconciles once without counting downtime or duplicating notifications.
8. Parked thought linked to carried-forward goal → relationship survives rollover and resurfaces at the configured review moment.
9. Butler notification permission is denied → dashboard shows a truthful failure and a repair path.
10. Block is caused by an external browser/OS policy → receipt names that source, not Dhrithi.
11. Owner deletes a completed item → deletion scope and backup retention are explained and applied consistently.
12. All major flows are keyboard accessible and screen-reader announcements are useful, not noisy.

---
**Implementation note:** This blueprint is a product contract to guide an audit and phased implementation. Existing features must be inspected before changing them; do not duplicate working mechanisms or claim that a planned behaviour is already implemented.
