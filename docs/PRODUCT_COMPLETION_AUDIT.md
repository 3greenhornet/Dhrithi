# Initial Source Audit: Goals, Butler, and Daily Work

**Reviewed ref:** `main` at the time of this audit (2026-12-29).  
**Purpose:** record what the current source appears to do before implementation. This is a focused first pass, not a complete repository audit. A finding of "not located" means it was not found in the reviewed paths, not proof that no related code exists elsewhere.

## Executive finding

Dhrithi already has meaningful pieces: day-scoped focus goals, automatic day rollover, finished-goal records, a separate parked-thought service, some resurfacing rules, Butler wording drafts, user-started Butler chat, and browser/OS notifications for a separate guidance nudge.

The user's experience gap is credible: these pieces are not yet one coherent, visible, reliable daily-work and Butler system. In particular, the current source distinguishes drafted Butler wording from live delivery, and the existing notification path is not a general event-to-Butler delivery system for all the requested events.

## Existing pieces found

| Area | Evidence in reviewed source | Initial assessment |
|---|---|---|
| Daily focus goals | `dhriti/focus.py` stores goals by date; `dashboard/goals.html` and `dashboard/goals.js` let the owner add, finish, remove and reopen goals. | Exists; lifecycle is limited. |
| Carry-forward | `Focus.day()` calls `_carry_forward(date)`; the helper copies yesterday's unfinished goals into a new day with source `carried`. The goals UI also exposes "Left from yesterday" / "Take it along" in the unsealed daily-plan flow. | Partial: automatic carry-forward exists in the focus store, but the UI and decision flow are not yet the clear owner-facing next-day review described in the blueprint. Verify when and how it is triggered in real use. |
| Finished-goal history | `finish_goal`, `reopen`, `due`, and `recalled` exist in `dhriti/focus.py`; the goals page shows a Finished section with time/day information and an "Open it again" action. | Partial: history/reopen exists; a full searchable archive, configurable retention and explicit deletion policy were not located in the reviewed UI. |
| Goal postponement | `put_off()` and `put_off_answer()` exist in `dhriti/focus.py` for a carried goal that has remained on the list. | Partial: this is not the same as a cross-day Postponed collection with scheduling, resume-to-today and reasons. |
| Parked thoughts | `dhriti/review.py` has `ParkingLotService`, held-for-goal association, return-on-goal-finish, evening/older-item surfacing, dispositions and deletion. `dashboard/parked` is registered in the bridge. | Existing subsystem; it is distinct from goal postponement and needs a clearer connection to goals and review moments. |
| Parked retention | `ParkingLotService.auto_archive_expired()` uses a default 7-day threshold for undisposed dead-letter items. | Needs explicit review against the proposed 30-day completed-goal policy. Do not silently apply a goal retention rule to parked thoughts. |
| Similar goals | `Focus.add_goal()` prevents a case-insensitive exact duplicate on the current day. | Cross-day and semantic similarity suggestions were not located in the reviewed goal path. |
| Time accounting | `MyDay` and finished-goal records calculate time from observed trail records. | Partial: this is observed/attributed time, not yet a transparent goal session timer with explicit pause/resume and workday-boundary semantics. |
| Butler wording | `dhriti/butler.py` generates and stores draft wording; `dashboard/now.js` displays the draft area. `docs/VOICE.md` explicitly says its drafted lines are not yet shown anywhere. | Draft/preview experience exists; docs and code need one accurate source of truth about what is actually live. |
| Butler conversation | `dashboard/butler.html/js` provides a user-started conversation and makes cloud-analysis consent explicit. | Exists, but user-started chat is not proactive notification delivery. |
| Proactive notification | `dhriti/nudge.py` decides when to nudge about long audience/watch stretches; `extension/background.js` displays a tab pill or Chrome/Edge/Brave notification. | A real delivery path exists for this nudge category only. It does not prove that goal prompts, carry-forward, topic changes, parked-thought reviews and end-of-day events are delivered. |
| No-goal handling | `dhriti/focus.py` returns a `no_focus` verdict when there are no goals. The nudge code can use a prior belief when no goal exists. | The no-goal case must remain an invitation/neutral state, never a block or an automatic off-focus label. Verify all consumers of `no_focus`. |
| Intervention provenance | `extension/blocked.js` includes distinctions for Windows/browser policy and explains when Dhriti detected rather than originated a refusal. | Useful existing work; should be unified with the intervention receipt contract across all surfaces. |

## Specific gaps and risks to verify next

1. **Butler delivery is fragmented.** The existing extension notification path is for `nudge.py`'s audience/watch nudge. Butler drafts and user-started chat are separate. Build an event inventory and trace each desired event through detection, policy, composition, delivery, and recorded result.
2. **Goal rollover is not a complete user journey.** A carry-forward helper exists, but the user needs a clear next-day prompt with continue/postpone/drop/review actions and visible status. Test idempotency, machine-off-at-boundary, timezone changes and notification deduplication.
3. **Goal postponement and parked thoughts are separate concepts.** Keep them separate in the data model and UI, but link thoughts to goals and preserve links through carry-forward/postponement/completion.
4. **Workday configuration was not located in the reviewed goal UI/model.** Audit settings and timer modules before designing a new one; avoid introducing a second conflicting clock or timezone source.
5. **History and retention need policy clarity.** Existing finished-goal and parked-thought paths have different behaviour. Document and test retention, archive, deletion, backup expiry and undo before changing cleanup.
6. **The UI is split across Plan and goals, commitments, parked, now, and Butler pages.** Add a coherent Today workbench and cross-links only after mapping existing routes and data so that the same state is not duplicated.
7. **Docs contradict runtime.** `docs/VOICE.md`, `dashboard/now.html/js`, `dhriti/butler.py`, and extension notification behaviour need one truthful statement of draft vs preview vs active delivery.
8. **No-goal prompts are not proven end-to-end.** The desired prompt is a Butler event; do not infer that the existence of a no-focus verdict or a nudge with no goal means this event is delivered.

## Next audit targets

- Read all of `dhriti/focus.py`, `dhriti/my_day.py`, `dhriti/review.py`, `dhriti/nudge.py`, `dhriti/butler.py`, and the full relevant `dhriti/bridge.py` route handlers.
- Map every extension alarm/message and every daemon route that can generate or deliver a notification.
- Inspect the settings schema and dashboard navigation to locate workday/quiet-hour controls, feature flags, and existing repair/health actions.
- Inventory tests for rollover, goal completion, parked-thought resurfacing, nudge delivery, and accessibility; add missing integration tests before changing behaviour.
- Confirm current local working-copy changes remain untouched; all code changes should be isolated on review branches.

## Do not implement by assumption

Do not replace the existing focus or parking systems before understanding their persistence and migration contracts. Do not turn the proposed 30-day archive policy into a blanket deletion of unfinished goals or parked thoughts. Do not claim Butler is live merely because draft text or a notification API exists. Prove delivery.
