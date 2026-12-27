# Observer Linking — Real-Data Ablation & Time-Warp Notes

Recorded **2026-12-27** against a 3-day live desktop capture (`895` navigation rows, `168` typed rows → `150` distilled steps; `128` steps stored with embeddings in `observer.sqlite3`). No personal URLs, queries, or identifiers are stored here.

## 1. Bugs Found by Running Real Data (That Toy Tests Missed)

`tests/test_observer.py` previously used clean synthetic URLs (no share/UI query params, no Google Lens, no overnight tabs). Real-data testing immediately exposed four distinct defects:

1. **Share/tracking query params stripped from `Referer` (`1eafe8d`):** e.g., a Google Form opened with `?usp=send_form` linked to a PDF with `came=.../viewform` (stripped). Exact `at_url` matching missed it; a 71-minute gap then pushed the PDF below `none`, isolating it completely.
2. **UI/locale query params & Google Lens (`837f005`):** `?hl=en-IN`, `?authuser`, `?pli`, `?uact`, etc. broke referrer matching, and `read()` dropped Google Lens URLs (`lns_surface` / `source=lns.`) because they lack `q=`.
3. **Cross-day tab referrers (`837f005`):** `steps(rec, day)` rebuilt `at_url` per calendar day, breaking links opened from a tab left open overnight. Fixed by passing 7-day `prior_urls` (strictly isolated by `private`).
4. **`KeyError: 'last'` on overnight `AGAIN` reloads (`cf68189`):** Caught immediately by the real-data ablation script on the very next run after `837f005` — switching back to an overnight tab looked up a lightweight `{"id": pid}` stub inside `AGAIN`. Fixed with `allow_prior=False` for `AGAIN`/`clicked`.

### `steps.py` progression across the 3 real days (`150` steps)

| Stage | Fact `led` links | Share |
| :--- | :---: | :---: |
| Before fixes (exact URL, same-day only) | `37 / 150` | `24.7%` |
| + `_clean_url()` + `prior_urls` + Lens + `chat`/`ask` `led` | `39 / 150` | `26.0%` |
| + `uact` + `search` `led` + typed-URL indexing (non-root) | **`42 / 150`** | **`28.0%`** |

### Remaining unmatched `came` URLs (intentional limits)

- **`12` root-homepage referrers** (`https://site/`): `read()` intentionally ignores bare homepages.
- **`12` `by="typed: ..."` transitions**: e.g., ChatGPT temporary `local-chatgpt:` IDs rewriting to a UUID and Google Search mode switches (`All → Images → Lens`). `steps.py` suppresses `led` when the user typed fresh text so unrelated queries aren't forced into false `fact` chains; `links.py` connects them via `chat` affinity, `seen`, and embeddings.
- **`1` history-shelf launch** (`youtube.com/feed/history`): intentionally not attributed to a prior video.

## 2. `links.py` Signal Ablation (`128` real steps with stored vectors)

| Configuration | `fact` | `clear` | `maybe` | `orphan` | `jump` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Baseline (all signals on) | 31 | 80 | 7 | 10 | 24 |
| **NO embeddings (`vec=None`)** | 31 | 69 | 5 | **23** | **52** |
| **NO chat affinity** | 31 | 63 | 13 | **21** | **35** |
| NO seen-words (`saw=off`) | 31 | 77 | 6 | 14 | 20 |
| NO name overlap (`name=0`) | 31 | 78 | 7 | 12 | 25 |
| NO time decay (`minutes=0`) | 31 | 85 | 10 | 2 | 29 |
| HEAVY time decay (`minutes=-2.0`) | 31 | 77 | 5 | 15 | 22 |
| LOW `none` prior (`0.0`) | 31 | 93 | 2 | 2 | 33 |
| HIGH `none` prior (`5.0`) | 31 | 66 | 6 | 25 | 14 |
| **NO `led` + NO `vec` (pure lexical)** | 0 | 79 | 10 | **39** | 33 |
| **MIN (`led` only)** | 31 | 7 | 3 | **87** | 21 |

**Key takeaway:** Embeddings and `chat` affinity are the two load-bearing non-click signals. Without embeddings, false jumps more than double (`24 → 52`). Without `chat` affinity, orphans more than double (`10 → 21`).

## 3. Time-Warp Stress Test (fast-forwarding gap per step)

| Gap added per step | WITH `fact` (`orphan` / `clear`) | WITHOUT `fact` (`orphan` / `clear`) |
| :--- | :---: | :---: |
| `+0 min` (real clock) | 10 / 80 | 11 / 107 |
| `+15 min` per step | 22 / 71 | **26** / 95 |
| `+60 min` per step | 26 / 68 | **37** / 86 |
| `+3 hours` per step | 27 / 68 | **40** / 83 |
| `+24 hours` per step | 29 / 61 | **48** / 73 |
| `+7 days` per step | 31 / 63 | — |

**Known limit:** Once a `fact` click (`led`) is missing, time decay creates a sharp cliff: even `+15 min` per step more than doubles orphans (`11 → 26`). Deterministic referrer capture in `steps.py` is therefore the highest-leverage defense; LLM assistance should be reserved for genuinely referrer-less transitions (typed/direct/root-homepage jumps).

## 4. Multi-Month Cross-Service Takeout Findings (`Sep / Nov / early Dec 2026`)

Tested offline (no embeddings, no browser `came` IDs) on three distinct 3-day windows spanning different months (`868` events total). Qualitative patterns exposed:

- **What works cleanly without an LLM:** exact query follow-ups, typo-correction chains across Search → AI Mode, and same-franchise video sequences when titles share a core word.
- **Junk/redirect noise fixed in `steps.py`:** `_JUNK_TITLE` + expanded `EMPTY` now drop `Redirect`, `Redirecting...`, `Loading your content.`, `Just a moment...`, `1 notification`, and bare URL titles so a single bad ad-redirect loop cannot pollute a sitting. Real pages (forms, articles, videos) remain untouched.
- **Open limits that genuinely need embeddings or an LLM pass:**
  - **Entity/alias & domain jumps:** e.g. `SpreadPy` ↔ *spreading activation*, character/evolution names, extension ↔ database names (`pgvector` ↔ *PostgreSQL*), and `LLMs` ↔ *AI*.
  - **Generic title collisions:** unrelated movie teasers or theater formats linking on boilerplate words like `"Official Teaser"` or format tags.
  - **Long-gap cross-surface echoes:** e.g. watching soundtracks late at night and searching for similar vibes `15+` hours later.
  - **Mid-task form sub-lookups:** e.g. checking photo dimensions or a college PIN code while completing an exam application, with no shared keyword.

