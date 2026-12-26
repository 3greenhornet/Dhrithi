# What Dhriti Sees, Private Windows & Modes

Clear answers to the biggest privacy and "what is it actually doing right now?" worries.

---

## 1. Does Dhriti record my whole screen or take screenshots?

**No.** Dhriti does **not** record video of your screen, does **not** take screenshots, and does **not** log keystrokes across desktop apps.

What it actually sees comes from its **browser extension** (and optional Windows browser-policy task):
- Browser tab URLs, site domains, and page titles as you navigate.
- Searches you type on supported search engines (Google, YouTube results).
- Saved YouTube collections (Watch Later, Liked videos, and synced playlists) inside Vidura.
- AI chat prompts/answers on supported chat sites—**only** to measure focus locally (details below).

Everything stays on your laptop (`127.0.0.1:7311` and `127.0.0.1:8765`), except the specific optional online switches listed in section 4.

---

## 2. How does Dhriti read or "block" an AI response?

Dhriti **never** blocks an AI chat website, **never** redirects you away from a conversation, **never** deletes a chat, and **never** edits what you typed in the input box.

Supported AI chat sites (`chatgpt.com`, `chat.openai.com`, `claude.ai`, `gemini.google.com`, `chat.deepseek.com`, `copilot.microsoft.com`, `grok.com`, `meta.ai`, `chat.mistral.ai`, `poe.com`, `duck.ai`) are on your **Never stopped** list by default.

What **AI-chat watcher (`chat_guard`)** actually does by mode:

| Position | What happens |
|---|---|
| **Off** | Does nothing on AI chat pages. |
| **Only watch** | Reads the prompt you send and checks its topic on your **local** daemon/model. The live pill shows what the chat is about and whether it matches today's goals. **Nothing is hidden or folded.** |
| **On** *(when testing mode `mark_only` is Off)* | Same as above, plus if an answer looks off-plan, it **folds** (collapses) the answer ~2 seconds after it finishes streaming. **One click unfolds it immediately.** |

- What is stored? Normally only a **hash** of the prompt in the ledger—not the full chat text—unless you explicitly turn on **AI chats kept for checking (`chat_record`)** or **Full record (`full_record`)**.
- Your **ChatGPT conversation history sidebar** is never hidden or blocked.

---

## 3. Does Dhriti work in Private / Incognito windows?

Yes—**if** you allow the extension in private windows (`brave://extensions` → Dhriti → **Allow in Incognito**). The extension runs in split mode so private windows are handled separately.

What happens in private windows:
- **Never sent online.** Private windows are strictly forbidden from being sent to any online model—even if `trail_links` or `llm_judge` is turned On.
- **Blocking & image rules:** Follow your current switches (and while **Testing: mark, do not block** is On, nothing blocks).
- **`incognito_close` (default: Off):** Only if you intentionally turn this On will Dhriti close private windows.
- **`record_private` (default: Off):** Only if you intentionally turn this On will private windows appear in your local teaching record. Turning it Off stops future recording; **Settings → Record → Finish the teaching** deletes what was already recorded.

> If the browser popup health line says *"private windows not covered"*, open `brave://extensions` → Dhriti → turn **Allow in Incognito** on.

---

## 4. What stays strictly local vs. what can go online?

| Data | Stays local on laptop? | Can it ever go online? |
|---|---|---|
| Private / incognito windows | **Always local** | **Never** |
| Blocked text / explicit words | **Always local** | **Never** |
| Your goals, word, commitments, notes | **Always local** | **Never** |
| Raw teaching record (`full_record`, `chat_record`, `record_history`, `record_private`) | **Always local** | **Never** |
| Ordinary searches & AI questions | Local by default | Only if **`trail_links`** or **`llm_judge`** is turned On |
| Saved YouTube video titles & public pages | Local by default | Only if **`library_sort`** is turned On |

---

## 5. What the four switch positions mean (in plain English)

Every switch in **Settings** (`/tester`) follows the same four rules:

- **Off** — Completely inactive. Does not watch, outline, fold, close, or block.
- **Only watch** — Never blocks or hides anything. Draws a frame/notice showing what it *would* have done and logs it under **Settings → Testing → What it would have done**.
- **On** — Actively runs. (While the master **Testing: mark, do not block** switch is On, anything that blocks/blurs/folds/closes is still held back as a mark instead.)
- **Always** — Acts even on days without a sealed plan.

---

## 6. Quick map of all switches (what each group actually touches)

### Blocking & Filtering
- **`mark_only` (Testing: mark, do not block):** Master safety override. When **On**, every blocking/blurring/folding/closing action turns into a non-blocking mark with **Right / Wrong** buttons.
- **`site_blocking` / `block_list`:** Blocks domains on your site list.
- **`image_search_block` / `images_exile` / `image_blur`:** Controls Google Images exile, image-search blocking, and explicit-image blurring.
- **`adult_query_filter` / `adult_intent` / `page_check`:** Checks search words, search meaning (local model), and landed page content.
- **`surface_suppression`:** Hides recommendation feeds / springboards (never ChatGPT's chat history sidebar).
- **`search_escape`:** Shows a quiet banner when a search strongly matches something you already saved in Vidura.
- **`close_blocked_tabs` / `incognito_close`:** Both **Off** by default; only close tabs/private windows when you explicitly turn them on.

### Focus, AI & Video
- **`chat_guard`:** Focus watcher on AI chat sites (folds off-plan answers when On + not in testing mode).
- **`focus_search` / `youtube_rabbit_hole`:** Notices when searches or YouTube watch time drift from today's goals.
- **`checklist_overlay`:** The floating **live pill** (focus bar) in the browser.
- **`llm_judge` / `trail_links`:** Optional online second opinion and trail linking (never receives private windows).

### Memory, Tracking & Daily Rhythm
- **`observer` / `screen_time` / `evening_summary`:** Local attention tracking, time by subject, and daily summary.
- **`parked_return` / `pack_curious` / `goal_return` / `springboard` / `guidance` / `daily_new`:** Surfaces parked curiosities, returning goals, notices from your own word, and daily painting/saying.
- **`self_check`:** Runs Dhriti's daily self-test (shown at the bottom of the popup).
- **`library_sort`:** Optional sorting of saved YouTube videos (off by default on new installs).

### Private Teaching Record *(all Off by default on new installs)*
- **`full_record`**, **`record_history`**, **`record_private`**, **`chat_record`:** Save raw text locally for teaching/calibration only. Use **Settings → Record → Finish the teaching** to delete everything saved and flip all four Off at once.

---

## 7. Deep Dives: Google AI, Chat Units, Page Reading & Hiding the Pill

### Are my Google AI Mode searches & AI Overviews watched too?
**Yes.** Google keeps the first question in the URL even when you ask follow-ups in AI Mode (`udm=50`), so Dhriti includes a dedicated watcher (`google_ai_watch.js`, tied to **`adult_intent`**) that reads follow-up messages in AI Mode and answers shown under **Google AI Overview**.

### Are my prompt and the AI's response kept together as one unit?
**Yes.** When recording is on, Dhriti groups each prompt together with the assistant's response as a single **unit** inside the conversation—even when a chat app temporarily switches URLs after your first message (like ChatGPT's temporary address before assigning the permanent chat URL).

### Does Dhriti only look at what I type, or also normal webpages I land on?
**Both.** Besides search queries and URLs, **`page_check`** reads what a webpage says about itself after you land on it (locally). You do **not** need a separate recipe—keeping **`page_check`** on **Only watch** or **On** covers normal webpages alongside your typed searches.

### Can I hide the floating pill while Dhriti keeps working in the background?
- **Yes:** Open **Settings (`/tester`)** and set **Focus bar (`checklist_overlay`)** to **Off**. The floating pill disappears on every page, while background tracking, rules, and chat/page checks keep running.
- Full-screen windows (like a full-screen video or presentation) already hide the pill automatically.
- *Not built yet:* A quick *"Hide pill on this tab / for 1 hour"* button directly on the pill itself—for now it's the **Focus bar** switch in Settings.

