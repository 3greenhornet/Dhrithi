# Dhriti operator overhaul: design, precautions, and build order

Status: proposal and working spec, written 2026-12-09 after a full read of the repo.
Audience: the operator (Dhriti's only user) and any agent session that implements it.
Rule for agents: read this file before changing the dashboard, the popup, the extension's enforcement, or the guard. Do not start Phase N+1 before Phase N's acceptance checks pass.

---

## 0. The one-paragraph diagnosis

The backend is real: contracts, the hash-chained ledger, the day window, break-glass, Vidura, the guard sidecar, springboard math. The product around it is not usable. The extension enforces at full strength or not at all. When it fails, it fails as a blank white page, and the "off" switch did not reliably turn it off (fixed 2026-12-09, see §3.1). The dashboard's Settings page only controls wallpaper and theme. Several features ship with text the operator never typed. Most "smart" features are keyword lists with a smart-sounding name. The operator stopped using it. A commitment device you don't run enforces nothing. **Priority 1 is making Dhriti safe and pleasant to run every day at a chosen strength. Priority 2 is making the detection genuinely smart.**

---

## 1. Stance: what stays, what changes

### 1.1 Kept on purpose (these are good)

- The **append-only hash chain** (`ledger.py`) and `dhriti verify`. Every change, including every settings change introduced below, goes on the chain.
- **Cold-state rituals**: the contract is written before the window, and the review happens after. Not every decision belongs in an instant dashboard button. Loosening must stay slower than tightening (§4.3).
- **Quotes and poems** (`dashboard/poems.json`, quote rotation), the aesthetic shell, and the Vidura parking-and-resurfacing loop.
- **Fail-open safety**: a dead daemon never locks you out forever (`docs/ARCHITECTURE.md`, "Extension fail-safe").
- **Shame-safety** (L-2/L-7). No praise or scolding copy, only facts.
- **Pure-stdlib core** (`dependencies = []`). The intelligence lives in the optional sidecar.

### 1.2 Changed on purpose (decisions taken in this document)

| # | Decision | Replaces | Why |
|---|---|---|---|
| OD-1 | Every enforcing feature has a **level**: `off → watch → nudge → enforce` | One implicit level, "on = full block" | Lets you feel the strictness before you commit to it. Security tooling has worked this way for decades (§7.1). |
| OD-2 | **Global experimental mode, on by default.** Settings apply instantly and are recorded on the chain. | L-3 "no hot reload; changes only at next daemon start" | L-3 assumed a finished product. In an experiment, a setting you can't change is a setting you uninstall. Every change is still recorded, so nothing is silent. |
| OD-3 | **Ratchet**: tightening is always instant. Loosening can be given a delay, a typed reason, or a cold-state-only rule per feature, and that loosening policy is itself a setting. | Nothing (all or nothing) | Covers "later I want to fix it at my strict level and remove the buttons" without a rewrite. This is L-6's asymmetric consent, made configurable. |
| OD-4 | The block page **says which rule fired and links to that rule's settings** while experimental mode is on. Full Wall Silence (blank page, reveal-dot only) becomes the `enforce` presentation, chosen per feature. | L-1 total silence, always | A blank white page you can't explain is what made DeepSeek feel broken. You should always be able to tell why something was blocked. |
| OD-5 | **No content the operator didn't type** ever ships as a default value (§3.3). Empty states say "nothing yet" and offer an action. | Pre-filled targets, identity statements, sample backlog | L-12 already forbids synthetic operator data; the code violates it. |
| OD-6 | **Keyword lists can only add evidence.** A word list may suggest a concern; it may never decide "allowed" by itself. | `SOVEREIGN_STUDY_TOKENS` auto-pass, `FORBIDDEN_PIVOT_WORDS` hard-deny | Word lists both miss things (character names) and over-allow (any prompt containing "google" or "data" passes). |

`docs/DESIGN_LAWS.md`, `tests/test_design_laws.py` and `scripts/lint_surfaces.py` must be updated in the same change that implements OD-2 and OD-4. Don't weaken the tests silently.

---

## 2. Precautions: safety invariants for every phase

These are hard requirements. A change that breaks one of them is rejected, however good its feature is.

1. **The kill switch is always reachable within 2 clicks.** That means the popup master toggle, a dashboard header button, and `Kill-Dhriti.bat`. All three must remove **every** dynamic DNR rule the extension owns (read from `chrome.declarativeNetRequest.getDynamicRules()`, never from memory), stop the content-script effects, and record `operator_disabled` on the chain.
2. **Nothing blocks a page without saying why**, unless that feature is at `enforce` with silent presentation and the operator chose that.
3. **Chat sites are never fully blocked by the guard.** The guard may hold a send, collapse a response, or park a prompt. It may not redirect chatgpt.com, claude.ai, chat.deepseek.com or gemini.google.com to the wall. You must always be able to continue an existing chat, because its context can't be rebuilt. (The `ai_chat` category in `blocked_categories` is changed accordingly; see §3.1.)
4. **Settings persist** in the daemon's config store (`<home>/config.json`, with a `settings_history` table on the chain). They are not kept in `localStorage`. They survive browser restarts, extension reloads and reboots. The extension caches the last known settings so it behaves the same while the daemon is down.
5. **Reset exists at three levels**: per control ("↺" next to the value), per section ("Reset section"), and global ("Factory reset settings", with a typed confirmation, recorded on the chain, ledger untouched). A reset always shows what will change before it applies.
6. **Any enforcement that must work in private windows is enforced below the extension** (browser policy, hosts file, or DNS). Chrome does not let even an administrator force an extension into Incognito ([Google admin docs](https://support.google.com/chrome/a/answer/13130396?hl=en), [Chromium extensions group](https://groups.google.com/a/chromium.org/g/chromium-extensions/c/4fkZd0PWEX8)). Each feature card states which windows it covers. The dashboard health panel reads `chrome.extension.isAllowedIncognitoAccess()` and shows the gap.
7. **Fail-open stays.** Daemon dead plus expired policy means no blocking. Watch mode records events locally and never blocks.
8. **No feature reaches enforce without at least one day in watch.** The dashboard shows "X days observed in watch" on each card and warns before enforce if that is 0. This is a nudge, not a lock.
9. **Every agent change runs** `python -m unittest discover -s tests` and `python scripts/lint_surfaces.py`, and is tested in a real browser before it is called done.

---

## 3. Audit findings (as of 2026-12-09)

### 3.1 Fixed today

- **Stale blocking rules after "off".** `extension/background.js` `applyPolicy()` removed only `currentRuleIds`, an in-memory array. MV3 recycles service workers after about 30 s idle, so the array went back to `[]` while Chrome kept the persisted dynamic rules. The `ai_chat` category (`dhriti/constants.py:111`) redirected DeepSeek to `blocked.html`, which is blank white by design, and the rule outlived "off". Fix: remove every rule ID in Dhriti's range, as read from `getDynamicRules()`.
- **Google Images was not blocked anywhere on this machine.** There were no policies and no hosts entries, and the extension's DNR ruleset (`extension/images-block-rules.json`) is not referenced from `manifest.json`. New: `integrations/windows/images-block.ps1` (§5.1).

Still to do for safety invariant 3: remove `ai_chat` from the default `blocked_categories`, or make the daemon never emit chat hosts into `blocked_domains`. Add a test.

### 3.2 Controls that are missing or half-wired

| Surface | What exists | What's missing |
|---|---|---|
| Dashboard → Settings (`dashboard/index.html#view-settings`) | brightness, blur, opacity, theme, quotes | everything about enforcement: categories, domains, guard, images, YouTube, time budgets, window hours, break-glass ladder, sidecar, Vidura |
| Popup (`extension/popup.html`) | master toggle, unseal chats, kill daemon, session timer, park/leisure/research drawers, budget bars | per-feature levels, "why was this blocked", "configure this →" deep links, "check this search", springboard chain view, incognito coverage indicator |
| Guard view (`#view-guard`) | a test textarea | thresholds, anchors, allow-and-learn history, per-site toggles, preview of what a hold/collapse looks like |
| Every card | mostly static | collapse/expand that is remembered, disable, help "?" and glossary links, empty states |

### 3.3 Content the operator never typed (violates L-12, fixed by OD-5)

- `dhriti/bridge.py:633–639`: `/ritual/seal` fills in an identity statement ("I am a sovereign engineer…"), a belief, and a metric ("DSA problems solved & interview readiness") when the payload omits them. These get **sealed into the contract** as if you wrote them.
- `dashboard/app.js:3972–3974`: the ritual modal pre-adds three targets (LeetCode binary trees, a specific Java lecture, probability aptitude).
- `dashboard/app.js:~80–95`: sample life alternatives and a sample backlog (the backlog is commented out, but its shape is still used).
- `dhriti/bridge.py:971`: drill defaults to `palindrome`.

Rule from now on: if the operator didn't type it, it isn't stored. Suggestions may be shown as greyed **suggestion chips** the operator must click to adopt.

### 3.4 Heuristics posing as intelligence

| File | Heuristic | Failure it causes |
|---|---|---|
| `dhriti/topic_gate.py` `SOVEREIGN_STUDY_TOKENS` | any prompt containing words such as "google", "data", "string", "problem", "amazon" always passes | "google images of …", "data on anime ratings" are waved through |
| `extension/images-wall.js` `LOCAL_ADULT_RX` | fixed explicit-word regex | character names, artist names, misspellings ("hen*AAi") pass; this is the exact bypass the operator described |
| `dhriti/classifier_sidecar/vision_axis.py` `ADULT_EXPLICIT_TOKENS` | same pattern, in the sidecar | same |
| `dhriti/pivot.py` `FORBIDDEN_PIVOT_WORDS` | "anime", "movie", "series" can never be declared | a legitimate pivot (e.g. a film-studies assignment) is refused; a disguised one passes |
| `dhriti/topic_lock.py` markers | "so", "and", "ok", "more" count as continuation | almost any prompt reads as continuation |
| `springboard_math.classify_taxonomy_node` | keyword taxonomy | sibling hops inside one theme are invisible (§6.2) |
| DSA/drill flow | one chosen mode forces the day | "some days chatgpt for DSA, then core Java later" is impossible |

The math in `springboard_math.py` (centroid drift, marginal divergence, dual-anchor margin) is sound. What's wrong is the **inputs** (hashing embeddings when fastembed is missing, keyword taxonomies) and the **outputs**: verdicts go straight to enforcement with no watch period and no operator labels to learn from.

### 3.5 Repo hygiene that slows every agent

- Untracked duplicate trees (`dhriti/dhriti/`, `tests/tests/`, `docs/docs/`, …): delete them after confirming they are identical.
- Personal data at the repo root (`liked_videos.json`, `watch_later.json`, `bookmarks_corpus.json`, `www.youtube.com_cookies.txt`, a 2.3 MB repomix dump). The JSON exports are already gitignored. The cookies file is untracked but **not** gitignored, so one `git add .` would commit it, and a browser cookies export can hold a live login session. Move all of these to `<DHRITI_HOME>/imports/` and add `*cookies*.txt` to `.gitignore`.
- 10 test modules need `pytest` while CI runs with no install step. Either make them pure `unittest` or add `pip install pytest` to CI.
- `test_v070_part4.test_quarter_document_generated` has a mis-encoded em dash.

---

## 4. The control model (Phase 1 core)

### 4.1 Levels

| Level | What happens | Window coverage | Typical use |
|---|---|---|---|
| `off` | nothing; no observation | n/a | feature not wanted |
| `watch` | records what it **would** have done, with a "would-block" badge in the popup; never interferes | wherever the sensor runs | first days of any feature; tuning thresholds |
| `nudge` | interferes reversibly: a 10 s delay with a one-click "continue" and a one-click "park to Vidura", or a collapsed section with an expand toll | same | default daily strength |
| `enforce` | blocks; the way back is the configured unlock path (break-glass, delay, cold state) | same | after watch data says it's right |

The one-sec field study is the evidence for `nudge`. Of its components, a short delay plus an easy **dismiss** option did the work, and the persuasive message did nothing. Opens of target apps fell 57% over six weeks ([PNAS 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC9974409)). A 1,039-user follow-up found people take breaks and **rebound quickly** when they return ([CHI 2024](https://www.medien.ifi.lmu.de/pubdb/publications/pub/haliburton2024chi/haliburton2024chi.pdf)). So: build nudge first, make "park it" the one-click dismiss, don't spend effort on clever wording, and record the breaks so the rebound is visible.

### 4.2 Setting schema (one source of truth)

```jsonc
// <home>/config.json → "features"
"images_exile": {
  "level": "enforce",                 // off | watch | nudge | enforce
  "presentation": "explain",          // explain | silent   (OD-4)
  "loosen_policy": "instant",         // instant | delay_10m | reason | cold_only   (OD-3)
  "params": { "engines": ["google","brave","bing","ddg","yandex","yahoo"], "thumbnail_cdn": false },
  "schedule": "always"                // always | window | custom ranges
}
```

- The bridge exposes `GET /api/settings`, `POST /api/settings/{feature}` (validated against a schema in `dhriti/settings_schema.py`), `POST /api/settings/{feature}/reset`, and `GET /api/settings/history`.
- Every write emits a `setting_changed` ledger event: `{feature, path, old, new, source: dashboard|popup|cli}`. With `loosen_policy ≠ instant`, a loosening write becomes a **pending change** with a visible countdown, and it can be cancelled.
- The extension reads settings in the same `/policy` poll and caches them with the policy TTL.
- CLI parity: `dhriti set images_exile.level watch`, `dhriti settings show`, `dhriti settings reset images_exile`.

### 4.3 How "fixed at my strict level, buttons removed" works later

Don't delete buttons; let a ratchet lock them. When a feature's `loosen_policy` is `cold_only`, its controls in the dashboard render disabled outside the cold window, with the reason shown. Moving a feature to `cold_only` is instant (it's a tightening); moving it back is cold-only. This needs no new code per feature, and the hash chain shows the full history.

---

## 5. Problem areas: mechanism, technology, and what to reuse

### 5.1 Google Images and image-search springboarding (must-have)

**The exploit.** Search for something innocent → open the Images vertical → "similar images" walks through visually adjacent thumbnails (Bleach → One Piece → Naruto) → you land on a reader site whose domain contains none of the blocked keywords, or you read the pages straight from the thumbnail grid without opening any site. Keyword URL blocking (Cold Turkey `*comic*`) can't see any of this. **Blocking the vertical itself, whatever the query, is the only content-blind defense.**

**Layers, strongest first:**

| Layer | Mechanism | Private windows | Status |
|---|---|---|---|
| L0 policy | Chromium `URLBlocklist`. Query tokens match **in any order** ([Chromium filter format](https://www.chromium.org/administrators/url-blocklist-filter-format/), [Google admin docs](https://support.google.com/chrome/a/answer/9942583)), so `google.com/search?udm=2` catches every Images URL; plus `tbm=isch`, `/imghp`, `/imgres`, Lens, and Brave/Bing/DDG/Yandex/Yahoo image tabs | **yes**, policies cover every window | `integrations/windows/images-block.ps1` (written 2026-12-09; operator runs it elevated) |
| L0b strict | same script `-Level Strict`: thumbnail CDN `encrypted-tbn0..3.gstatic.com` (empties the inline image strips on normal results), private windows off, Secure DNS off, Brave Tor off | yes | same script |
| L1 hosts/DNS | `images.google.com`, `lens.google.com` → `0.0.0.0`. **Forced SafeSearch**: map `www.google.com` (and regional domains) to the `forcesafesearch.google.com` VIP, which Google itself documents as a lock that can't be switched off ([Google support](https://support.google.com/websearch/answer/186669?hl=en)) | yes (OS level), provided Secure DNS is off | `dhriti/e2_images_block.py` exists; add forced SafeSearch as an option |
| L2 extension DNR | static ruleset `images-block-rules.json` | only if "Allow in Private" is on | **not wired**: add `declarative_net_request.rule_resources` to `manifest.json`, toggled with `updateEnabledRulesets` from settings |
| L3 content script | `images-wall.js` removes the "Images" chip and image carousels, intercepts clicks | same as L2 | exists, but drifted into a keyword gate. Restore the content-blind behavior when `images_exile.level ≥ nudge` |
| Phone | NextDNS + Foqos already in use. NextDNS can't see `udm=2` (DNS can't see URLs), but it can enforce SafeSearch and block `images.google.com` | n/a | operator's existing stack; document it in the guide |

Dashboard card "Image search": level, engines checklist, thumbnail-CDN switch, forced SafeSearch switch, coverage matrix (normal / private / other browsers / phone, each green or red, read from `policy_health.py` and the hosts check), and a **live preview** showing a Google results page mock-up with what disappears at each level.

Because L0 needs administrator rights, the dashboard can't apply it silently. Its button runs the script through a UAC prompt (`Start-Process -Verb RunAs`) so the operator approves each change, then re-checks the status.

### 5.2 "Check what I just searched" (adult and intent check)

What the operator asked for: after typing a search, click a button in the popup and get a plain-language reading of what the search is going for, with an option to show it uncensored.

- **Input**: the current tab's query (`q` parameter, or the YouTube `search_query`), plus the previous 10 queries from the session chain (§5.3). Context matters: "bleach characters" is clearer when the previous search was "best 2000s anime".
- **Engine, in order of availability:**
  1. The sidecar running a **local instruction-following model** through Ollama (`vision_axis.py` already points at `127.0.0.1:11434`). Prompt it for a structured verdict, `{intent, adult_risk 0–1, entity_type: character|artist|title|generic, likely_destination, reasoning}`. A small local LLM recognizes character and artist names as entities, which no word list will.
  2. The sidecar embedding margin against operator-labeled anchors, as a fallback.
  3. Chrome's on-device Prompt API (Gemini Nano) is an option **in Chrome only**. It needs about 22 GB free disk and either a GPU with more than 4 GB VRAM or 16 GB RAM ([Chrome docs](https://developer.chrome.com/docs/extensions/ai/prompt-api)), and Brave doesn't provide it (verify before relying on it). Don't make it the primary path.
- **Output**: the reading in the popup, with a censored/uncensored toggle (a setting). Buttons: **"That's right → apply image exile to this tab"**, **"Wrong → label as fine"**, **"Park to Vidura"**. Each label is stored and becomes an anchor (active learning). After about 50 labels the embedding fallback becomes meaningfully personal.
- **Watch-mode auto-check**: with `adult_intent.level = watch`, every query on search hosts is checked in the background and the popup badge shows a count of flags. Nothing is blocked until the level is raised.
- **Images as a second axis (optional, later)**: on-device NSFW image classifiers exist as browser-side libraries (NSFWJS/TensorFlow.js, NudeNet ports). Several shipping extensions run them fully locally ([NSFWJS](https://github.com/mtrezza/nsfwjs), [Gaze Guard write-up](https://dev.to/txlabs/gaze-guard-how-on-device-ai-is-revolutionizing-content-moderation-in-your-browser-584i)). With L0 in place this is low priority; it matters for sites other than Google.

### 5.3 YouTube springboarding: make the chain visible, then let it be limited

The operator's own example of a chain from one evening:

`Narasimha (saved list) → "rajinikanth scenes" → Robo → an interview → [search suggestion] Chiranjeevi → "gharana mogodu scenes" → [suggested] Mutta Mestri full movie`

Every hop is a reasonable next step from the one before; the drift only shows up across the whole chain. The fix is to show the whole chain and measure it.

- **Sensor**: a content script on `youtube.com` records `{ts, kind: search|watch|suggestion_click|playlist, query_or_title, channel, source: typed|suggested|playlist|subscription}`. "Source" is the key field: typed searches are intent; clicks on suggestions are the springboard.
- **Chain model**: a new chain starts when you arrive from outside YouTube or after 20 idle minutes. Each event gets an embedding (sidecar) and three distances: from the **chain origin**, from the **previous hop**, and from the **day's declared goals** (contract targets plus Vidura topics). These come from `springboard_math.calculate_drift_metrics`, which already exists.
- **Popup view**: the chain as a breadcrumb, with each hop coloured by distance from the goal, plus counts such as "6 hops · 4 off-goal · 3 from suggestions · 52 min". Clicking a hop shows why it counted as off-goal.
- **Limits (settings)**: maximum hops per chain, maximum off-goal hops per day, and maximum suggestion-originated hops. At `nudge`, reaching a limit gives a 10 s pause with "continue" and "park this chain to Vidura". At `enforce`, the YouTube tab falls back to your playlists and subscriptions only, and search and suggestion clicks are held until the window ends or you break glass.
- **Goal relevance without hardcoding**: "related to my goal" means embedding similarity to the goal text plus your labels. One click on a hop ("this was on-goal" / "this was drift") trains it. There are no keyword lists.
- Works with Unhook and thumbnail replacement; doesn't duplicate them.

### 5.4 AI-chat divergence (the guard), redesigned around continuity

The requirements, from the operator:

- Never block the chat or the site, because the chat's context can't be rebuilt.
- Stop divergence: either hold the prompt before it's sent, or hide the answer within 2–4 s of it finishing, before it can be read.
- Starting a new chat for a new topic is fine, but that chat must stick to its topic too.
- Privacy is not a constraint for this operator; reading whole prompts is allowed.
- It has to be smart, not keyword-based.

**Pipeline (per send):**

1. **Thread anchor.** The thread's first 1–3 prompts, as embeddings plus a one-line LLM summary, become the thread's topic. The operator can edit it from the popup ("this thread is about: Java collections internals"). Day goals are a second anchor.
2. **Pre-send check** (content script intercepts Enter and the send button; the hold-to-send code already exists). The sidecar returns `{drift_from_thread, drift_from_goal, function_label, confidence}` in under 300 ms with fastembed. If the result is uncertain, it escalates to the local LLM.
3. **Decision by level:**
   - `watch`: send normally; the popup records "would have held".
   - `nudge`: hold with three one-click options: **send anyway** (logged), **park to Vidura** (the prompt text is saved for the evening), **open a scoped new thread** (copies the prompt into a new chat; the new thread gets its own anchor).
   - `enforce`: only park or a declared pivot (`/pivot/declare`) can release it.
4. **Post-generation hide**, the fallback when the pre-send check can't run (sidecar down, unknown site): the response stays collapsed until the stream completes plus a 600 ms debounce, then it is classified; drift stays collapsed behind an expand toll. Collapse **from the first token, not after reading**. The operator was explicit that half-reading then losing it is worse than not seeing it.
5. **Function labels** (the "do-ing" axis, `function_axis.py`): `build`, `debug`, `learn_concept`, `practice`, `recap_inventory`, `validation_seeking`, `tool_shopping`, `meta_planning`, `aspirational`, `curiosity_tangent`. §6.1 explains why these matter more than topic distance.

Why not a single LLM judge? Research on zero-shot topic-shift detection by prompting LLMs is mixed: one 2026 study probes it directly ([arXiv 2605.09268](https://arxiv.org/pdf/2605.09268)), while an earlier knowledge-graph study found GPT-3.5/4 poor at zero-shot shift detection ([MP2D](https://arxiv.org/pdf/2403.05814)). Predicting a shift without seeing the response is the hardest setting ([arXiv 2305.01195](https://arxiv.org/pdf/2305.01195)). So: embeddings for speed, an LLM for the uncertain cases, and **operator labels as the ground truth that tunes thresholds**. Watch mode generates those labels at no cost.

Precedent: the "AI bouncer" pattern (type a reason; an LLM judges it against recent attempts and can ask a follow-up; access is granted for a time) is implemented in [moritzWa/smart-blocker](https://github.com/moritzWa/smart-blocker). Dhriti's version keeps the model local and judges prompts, not just site visits.

### 5.5 Customer mode versus builder mode (projects, agents, and study time)

The operator's own observation: hours spent prompting agents about Dhriti look like work but build no skill. Some project time is legitimate (the resume needs shipped projects). The plan was "2–4 h of projects, then DSA and aptitude basics". Nothing measures this today.

This doesn't need a hardcoded heuristic, because four signals already exist or are cheap to add:

| Signal | Source | What it reveals |
|---|---|---|
| Category time | ActivityWatch window titles plus browser events, classified by the sidecar into the **operator's own** categories (`project`, `study_dsa`, `study_aptitude`, `study_java`, `leisure`, …), corrected by one-click relabels | how the day was actually spent |
| Prompt function mix | §5.4 labels over AI-chat **and** agent prompts (Claude Code, ChatGPT, Gemini) | `meta_planning` + `validation_seeking` + `tool_shopping` share = customer mode; `practice` + `learn_concept` with self-written answers = builder mode |
| Authorship | git: lines committed vs. lines pasted from AI; `capability.py` unaided drills (L-13 already defines "authorship-honest") | whether you produced it or commissioned it |
| Explain-back | before an agent edits a file, Vidura asks one recall question about that file ("what does `applyPolicy` do?"); the answer is graded by recall, not judged | whether you understand the code you own |

**Budget mechanism**: the contract declares `budgets: {project: 180, study: 240}` in minutes, with `project` allowed only after a study block, or in any order the operator chooses at the ritual. When the project budget runs out, project-category prompts and windows go through the normal level ladder (watch → nudge → enforce). The ritual offers the budget split as an **empty field with suggestion chips**, never pre-filled (OD-5).

**Multiple topics per day** (fixes "DSA mode forces me"): the contract holds a set of targets. The active topic follows what you're doing (the classifier proposes it and you confirm in one click). Switching between declared targets is free. Only undeclared topics are drift. `pivot.py` stays, but for new topics only, and without its forbidden-word list (OD-6).

### 5.6 Vidura parking: the release valve

Every hold, nudge and limit in this document offers **"park to Vidura"** as a one-click dismiss. It is the component the one-sec study found most effective. Parked items come back in the evening (existing recall-before-reveal). The dashboard parking view gets filters by source (chat, YouTube, search, image) so the evening review shows *what kind* of springboard you parked most.

---

## 6. Pattern analysis of the operator's own chat (the pasted transcript)

### 6.1 Divergence patterns observed

The transcript has exits that weren't taken. Each AI answer **ended with a question or offer** (a next-interaction affordance), matching Specimen 001's finding that 100% of AI turns end with one. The operator kept picking it up.

| # | Pattern | Example from the transcript | Topic distance | Detectable by |
|---|---|---|---|---|
| P-a | **Missed exit**: a natural conclusion, then continuing | after the 26-character AppLock password solved the problem, moved on to deviantart/pixiv, then Reddit | low (same theme) | the AI's closing affordance + a new sub-goal opened |
| P-b | **Sibling hops inside one theme** | Cold Turkey → AppLock → Reddit feed → Old Reddit in Brave → thumbnails → phone filters → NextDNS/Foqos | **low throughout**: every hop is about distraction blocking | **function labels** and sub-goal count, *not* topic distance |
| P-c | **Validation seeking** | "now all this improves productivity right?", "i am back to 2000s eh?" | low | function label `validation_seeking` (no information need) |
| P-d | **Completeness policing / inventory recap** | "you forgot cold turkey and custom scripts…" (twice); pasting the full filter list for review | low | `recap_inventory` |
| P-e | **Aspirational talk instead of the act** | "now all i got to do, get a job… prove myself" | medium | `aspirational`; ends with no artifact |
| P-f | **Meta-escalation / tool shopping** | the AI-distraction problem → "are there extensions like these in nov 2026?" | medium | `tool_shopping`, `meta_planning` |
| P-g | **Curiosity tangent** (named but not taken here) | nuclear missiles, cats meowing, Ex Machina | high | embedding drift; the existing topic lock handles it |

**The central finding: the most expensive drift in this transcript scores as on-topic.** A topic-similarity guard (everything in the repo today) would have passed P-a through P-f, which make up nearly the whole conversation. That is why §5.4 adds the function axis, and why §5.5 measures artifacts and authorship rather than topics. This conversation (asking an agent for features) has the same shape. The document is honest about that, and the budget mechanism in §5.5 exists for it.

### 6.2 Detection rule that follows from this

`drift = f(topic_distance, function_label, new_subgoal_count, artifact_produced_since_last_turn)`, with weights fitted from operator labels during watch mode. Starting weights: a turn with `validation_seeking`, `recap_inventory`, `tool_shopping` or `aspirational`, or one that opens a third sub-goal in a thread, counts as drift **even when topic distance is low**.

---

## 7. Lessons from other fields

### 7.1 Borrowed directly

| Field | Practice | Dhriti use |
|---|---|---|
| Security (WAF detection mode, CSP report-only, SELinux permissive) | run rules in report-only mode before enforcing | the `watch` level (OD-1) |
| Release engineering (feature flags, kill switches, staged rollout) | per-feature flags, instant global kill, gradual ramp-up | the settings schema, the master kill switch, watch → nudge → enforce |
| Behavioral science (one sec, PNAS 2023) | short delay + easy dismiss; persuasive messages add nothing | `nudge` = delay + "park" one click; no coaching copy (already L-2) |
| Self-control research (implementation intentions) | if-then plans: d ≈ 0.65 on goal attainment in Gollwitzer & Sheeran's 2006 meta-analysis; smaller in later domain-specific reviews ([review](https://pmc.ncbi.nlm.nih.gov/articles/PMC8149892)) | the contract's IF-THEN obstacle plan is backed; show it on the hold card ("you said: IF I want to look something up THEN I park it") |
| Existing blockers (LeechBlock NG) | delay pages, lockdown, overrides limited per hour/day/week, options page behind a password or random code ([listing](https://addons.mozilla.org/en-US/firefox/addon/leechblock-ng)) | override quotas for break-glass and nudges; "random code to open settings" as a `loosen_policy` |
| Recommender systems | session-based recommendation models intent drift within a session | invert it: measure the drift in the YouTube chain and AI threads (`springboard_math.py` already does) |
| Control systems (hysteresis, anti-windup) | already used for taper (D-078/D-079) | reuse for levels: auto-suggest raising a level after N watch days over threshold; never auto-raise without a click |
| UX: "live preview" (Word's border dialog, OS theme pickers) | show the effect before committing | every enforcing card gets an inline preview pane (§8.2) |

### 7.2 Dimensions not yet accounted for

1. **Reversibility cost**: a hold on a chat costs context; a hold on YouTube costs nothing. Default levels should differ per surface (chat: nudge; Images: enforce).
2. **Time of day and fatigue**: drift is worse late in the day. Use the existing window plus a per-feature schedule.
3. **Cross-device**: the phone is covered by NextDNS/Foqos. Dhriti can't see it, so the dashboard should say "phone: not observed" rather than imply coverage.
4. **Other browsers**: policies cover Brave, Chrome and Edge. Firefox needs its own `policies.json`. The coverage matrix shows the gap.
5. **Rebound after breaks** (CHI 2024): the dashboard shows a "first day back" marker after any multi-day `off` period.
6. **Label fatigue**: ask for labels only on uncertain verdicts, at most 5 per day.
7. **Model cold start**: until there are about 50 labels, verdicts default to `watch` behavior even at `nudge`, and the card shows "calibrating (n/50)".
8. **False-positive cost asymmetry**: a wrong hold on legitimate study erodes trust more than a missed drift costs. Start thresholds high and lower them using labels.

---

## 8. Dashboard and popup design (Phase 1 user interface)

### 8.1 Information architecture

Left navigation (existing shell). The new **Control Center** replaces the current Settings page. Cosmetics move to a "Look & feel" subsection.

```
Control Center
├── Overview            master switch · experimental mode · coverage matrix · health · pending changes
├── Day & window        window hours · day close · bootcamp · budgets per category
├── Sites & categories  blocked categories (with per-category level) · domains · research-pass sources
├── Image search        §5.1
├── Search intent check §5.2
├── YouTube chains      §5.3
├── AI-chat guard       §5.4 · per-site toggles · thread anchors · thresholds · label history
├── Builder budget      §5.5
├── Break-glass         friction ladder · emergency path · override quotas
├── Vidura & parking    resurfacing time · sources · filters
├── Sidecar & models    backend status · Ollama model · fastembed · calibration n/50
├── Look & feel         theme · wallpaper dials · quotes · poems
├── Guide               first-day walkthrough · "why was I blocked" · troubleshooting
├── Glossary            contract, seal, window, wall, park, pivot, break-glass, watch/nudge/enforce, Vidura, anchor, drift, springboard…
└── Change history      every setting change from the ledger, with one-click revert (subject to loosen_policy)
```

### 8.2 Feature card pattern (applies to every enforcing feature)

```
┌ Image search ─────────────────────────────── [?] [↺ section] [▾] ┐
│ Level  ( off | watch | nudge | ENFORCE )   presentation: explain ▾ │
│ Loosening: instant ▾          Schedule: always ▾                   │
│ ─ Options ──────────────────────────────┬─ Live preview ───────── │
│ ☑ Google  ☑ Brave  ☑ Bing  ☑ DDG …       │  [mock Google results  │
│ ☐ Thumbnail CDN (strict)            ↺    │   page, Images chip     │
│ ☑ Force SafeSearch                   ↺    │   struck out, carousel  │
│                                          │   removed, as it will   │
│                                          │   look at this level]   │
│ ─ Coverage ─  normal ✔  private ✔  Firefox ✖  phone: not observed │
│ ─ Watch log ─ 14 would-blocks in 3 days · last: 18:42 "…"          │
└────────────────────────────────────────────────────────────────────┘
```

Rules:
- The preview updates **as you change controls**, with no save-then-look. Changes apply instantly (OD-2), and a 10-second undo toast appears after each change.
- Each card's collapsed/expanded state is remembered. Every value has its own "↺" reset. "?" opens the relevant Guide entry beside the card, not in a new page.
- No dead buttons: anything not yet built renders as "planned (Phase N)", disabled, with a link to this document. Never as an empty placeholder.
- Empty states say what is missing and offer the one action that fills it.
- Accessibility basics: keyboard reachable, visible focus, labels on controls, minimum contrast 4.5:1, honors `prefers-reduced-motion` (the shell has chimes and physics animations, which get an off switch in Look & feel).

### 8.3 Popup

- **Top**: master switch, current active level summary ("3 enforce · 2 nudge · 1 watch"), and a coverage warning if this window is private and the extension isn't allowed there.
- **Contextual block**: shows what Dhriti is doing **on this tab**: Images exile state on Google; chain breadcrumb on YouTube; thread anchor and last verdict on chat sites; "Check this search" button on search pages.
- Every block has **"configure →"**, which opens the dashboard at that card (`http://127.0.0.1:7311/dashboard#control/images`).
- **Bottom**: park, leisure, research (existing), and "Open dashboard".

### 8.4 Block page (`blocked.html`) under OD-4

With `presentation: explain`, the page shows the rule that fired (feature, level, matched domain or verdict), the time it ends, and three actions: **Park this**, **Configure this rule**, and **Break glass**. With `silent`, the current Wall Silence Protocol applies unchanged. `lint_surfaces.py` gets a mode-aware check.

---

## 9. Build order with acceptance checks

**Beta tester kit (done 2026-12-09, a first slice of Phases 0 and 1)**: `dhriti/tester.py` + `/tester` page + popup panel + `dhriti tester` CLI.
It covers per-feature off/watch/on/always, a blocklist editor with never-block, the watch log, notes with export for AI, the images policy status with UAC apply/remove, a block page that names the rule, and the Alt+Shift+D popup shortcut. `nudge` and the loosening ratchet (OD-3) are not built yet. Operator notes exported from the tester page are the input for the next phases.

**Day plan, Vidura library, type system (done 2026-12-09)**
- The plan is a side drawer (`dashboard/plan.js`), opened by request, the `P` key, or optionally on the first visit of the day. It starts empty (OD-5).
  - Target kinds are free text, suggested from your own history (`DayPlanService.kind_history`).
  - Yesterday's unfinished targets are offered, never inserted.
  - Targets can be pulled from the Vidura library.
- `/ritual/seal` no longer invents an identity, belief or metric. Without them the contract is `form: "quick"`, which `contract.validate` accepts; the D-030 belief group stays all-or-nothing.
- After the seal (OD-3 ratchet, `dhriti/day_plan.py`, table `day_plan_change`):
  - add: instant
  - done: a manual mark, labelled "marked by you"
  - drop: needs a typed reason, which the review shows
  - The sealed row is never rewritten. `/targets` and `/ritual/state` serve the merged list.
- Vidura has its own page (`dashboard/vidura_library.js`):
  - search that includes channel names
  - facet filters with counts
  - unopened / in progress / done / archived status
  - "Add to today"
  - category correction stored as `assigned_by='operator'`, which is training data for the classifier in §5.6
- Data repair: the YouTube import dropped channel names, and an old sync labelled 2,058 Liked videos as Watch Later. Fixed by `ViduraCorpus.backfill_from_playlist_json`, which now runs on every sync. Backup: `~/.dhriti/vidura.sqlite3.bak-2026-12-09`.
- Invented numbers removed from the dashboard (L-12):
  - donut legend "88% (3h 40m)"
  - "Session Active: 42m"
  - topic bars "github.com 2.3h"
  - ChatGuard "15m / 15m"
  - the three pre-filled contract targets, one of which named a channel that appears nowhere in the operator's data
- Fonts: the bridge never served the dashboard's font files (401, wrong folder), so the operator's chosen fonts never loaded. Static files under `dashboard/` are now served. Arvo and Poiret One are stored locally. `dashboard/workbench.css` sets the type roles: Poiret One for display, Aqua for labels, Arvo for reading and inputs. `font-synthesis: none` stops the browser faking a bold or italic Poiret.

Next, from the operator's notes. Likely candidates:
- a real classifier trained on the operator's own labels, replacing `vidura_facets` keyword rules
- an end-of-day review that reads the drop reasons
- the art view tiles showing live values on their front faces

**Phase 0: safety (partly done)**
- [x] Stale DNR rule removal (`background.js`).
- [x] `images-block.ps1` with Apply/Remove/Status.
- [x] Chat sites are never redirected: the extension filters every rule against the never-block list (default: the chat hosts), with a test.
- [ ] Master toggle verified end to end in Brave, normal and private: off → DeepSeek, YouTube and Google all load within 2 s.
- [ ] Move personal data files out of the repo; gitignore the cookies file.

**Phase 1: control center** (§4, §8). Accept when:
- Every feature in §8.1 exists as a card with level, reset and help, persisted across a reboot.
- Settings changes appear in the ledger, and `dhriti verify` passes.
- Factory reset works and leaves the ledger untouched.
- The popup's "configure →" links land on the right card.
- No text the operator didn't type is ever stored (a test scans for the old defaults).
- Guide and Glossary each have at least the entries listed in §8.1.

**Phase 2: image search** (§5.1). Accept when Images is unreachable from normal and private Brave windows via the chip, the URL, Lens, "similar images" and the other engines. The coverage matrix matches reality, and Remove restores everything.

**Phase 3: search intent check** (§5.2). Accept when, on 20 operator-written test queries (character names, artists, misspellings), the reading identifies the intent in at least 18 cases, and labels persist and change later verdicts.

**Phase 4: YouTube chains** (§5.3). Accept when replaying the Narasimha → Mutta Mestri evening produces a 6-hop chain with suggestion-sourced hops marked, and limits act at each level as specified.

**Phase 5: AI-chat guard v2** (§5.4, §6). Accept when, on the pasted transcript, at least 80% of P-a…P-f turns are flagged in watch mode with topic distance alone unable to flag them (proves the function axis works), no chat site is ever redirected, and the post-generation hide collapses from the first token.

**Phase 6: builder budget** (§5.5). Accept when a day's report shows minutes per operator category, the prompt function mix, and authored-vs-generated lines; and when an exhausted budget triggers the level ladder.

---

## 10. Open questions for the operator

1. Default level per surface: chat = nudge, Images = enforce, YouTube = watch for the first week. Accept?
2. Block-page presentation default: `explain` during the experiment?
3. Local LLM for §5.2/§5.4: is Ollama acceptable, and how much RAM/VRAM can go to it? (A 3–4 B model is enough for classification.)
4. Firefox: is it used at all? If yes, it needs a `policies.json` layer.
5. Should the project budget come before or after study by default, or be chosen at each morning ritual?

---

## Sources

- Chromium: [URL Blocklist filter format](https://www.chromium.org/administrators/url-blocklist-filter-format/) · Google admin: [URL blocklist filter format](https://support.google.com/chrome/a/answer/9942583)
- Google: [Lock SafeSearch for devices and networks](https://support.google.com/websearch/answer/186669?hl=en)
- Google admin: [extensions in Incognito can't be forced](https://support.google.com/chrome/a/answer/13130396?hl=en) · [Chromium extensions group thread](https://groups.google.com/a/chromium.org/g/chromium-extensions/c/4fkZd0PWEX8)
- Grüning et al., PNAS 2023, [one sec field study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9974409) · Haliburton et al., CHI 2024, [longitudinal design frictions](https://www.medien.ifi.lmu.de/pubdb/publications/pub/haliburton2024chi/haliburton2024chi.pdf)
- Chrome: [Prompt API for extensions](https://developer.chrome.com/docs/extensions/ai/prompt-api)
- [NSFWJS](https://github.com/mtrezza/nsfwjs) · [Gaze Guard](https://dev.to/txlabs/gaze-guard-how-on-device-ai-is-revolutionizing-content-moderation-in-your-browser-584i)
- [moritzWa/smart-blocker (Focus Shield)](https://github.com/moritzWa/smart-blocker)
- [LeechBlock NG](https://addons.mozilla.org/en-US/firefox/addon/leechblock-ng)
- Topic shift: [Beyond Continuity (2026)](https://arxiv.org/pdf/2605.09268) · [Topic shift detection, response-unknown setting](https://arxiv.org/pdf/2305.01195) · [MP2D](https://arxiv.org/pdf/2403.05814) · [TIAGE](https://ar5iv.labs.arxiv.org/html/2109.04562)
- Implementation intentions: [review with meta-analytic estimates](https://pmc.ncbi.nlm.nih.gov/articles/PMC8149892)
