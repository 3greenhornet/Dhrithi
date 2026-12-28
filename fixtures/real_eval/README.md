# Real Evaluation Bundle (`fixtures/real_eval/`)

Four real, timestamped, cross-website days exported from local Dhriti logs so online agents and test harnesses can build authentic tests and simulations instead of toy fixtures.

## Days Included
| File | Items (`record`) | Screen spans (`screen`) | Trail nodes (`trail`) | Highlights |
|---|---:|---:|---:|---|
| `2026-12-24.json` | 41 | 481 | 39 | Mixed searches (12), chats (10), pages (18), YouTube (1) |
| `2026-12-25.json` | 64 | 627 | 39 | Telugu `'dha'` logo curl, Pinterest, GitHub audit, Claude app |
| `2026-12-27.json` | 82 | 1177 | 43 | Antigravity IDE, Montserrat & Lora, GitHub audit, Butler dialogue, AI news video, SQL/Java compiler |
| `2026-12-28.json` | 16 | 285 | 9 | Early-morning continuation & goal rollover |
| `bundle.json` | 203 | 2570 | 130 | All 4 days combined in one file |

## Privacy & Scrubbing Applied
- Exported **strictly** with `COALESCE(private,0)=0 AND COALESCE(hidden,0)=0`.
- Excluded all `Private window` screen-time spans.
- Scrubbed emails (`<EMAIL>`), API key/token patterns (`<TOKEN>`), Windows user paths (`C:\Users\<USER>`), and auth/tracking query parameters.
- No cookies, `blocklist.txt` entries, or raw full-page HTML are included.

## Schema (per day file)
- `items[]`: `{ id, at, time_local, surface, place, text, title, url, secs, trail_entry, verdict }`
- `screen_spans[]`: `{ start, end, time_local, secs, app, site, topic, kind, trail_entry }`
- `trail_nodes[]`: `{ id, at, time_local, surface, place, topic, label, parent, link, sure, move, mark, goal, kind, secs }`
