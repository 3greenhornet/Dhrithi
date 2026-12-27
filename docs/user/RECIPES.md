# Recipes: "If You Want This, Do That"

Ready-made combinations of switches and buttons for everyday situations—so you don't have to guess which levers go together.

---

## "Just observe my day silently—zero blocking, zero popups getting in my way"
- **Settings (`/tester`):**
  - **Testing: mark, do not block (`mark_only`)** → **On**
  - **The observer (`observer`)** → **On**
  - **Screen time by subject (`screen_time`)** → **On**
  - **Close already-open blocked tabs** → **Off**
  - **Close private windows** → **Off**
- **Result:** Dhriti tracks your day and shows marks where it *would* have acted, without ever blocking, blurring, folding, or closing anything.

---

## "Block distracting sites strictly, but never touch my AI chats or learning"
- **Settings (`/tester`):**
  - **Testing: mark, do not block (`mark_only`)** → **Off** *(turns real blocking on)*
  - **Site blocking (`site_blocking`)** → **On**
  - **Your block list (`block_list`)** → **On**
  - **Never stopped** → keep `chatgpt.com`, `claude.ai`, `gemini.google.com`, `chat.deepseek.com`, `127.0.0.1`, `localhost`
  - **AI-chat watcher (`chat_guard`)** → **Only watch** *(or **Off** if you want zero pill updates inside chats)*
  - **Feed and recommendation hiding (`surface_suppression`)** → **On** *(never hides your ChatGPT chat history sidebar)*
- **Result:** Hard blocks hold on distracting sites; AI chats remain reachable and unfolded.

---

## "Deep 2-hour study sprint right now"
1. Open **Plan and goals (`/goals`)** and add today's exact goal (and any urgent deadline under **Commitments**).
2. Open **Timer (`/timer`)** and start your focus block (the countdown follows you in the top bar).
3. Keep **Focus bar (`checklist_overlay`)** → **On** so the live pill stays handy to park stray curiosities for later.
4. Keep **Search escape (`search_escape`)** → **On** so strong matches from your saved Vidura library surface when you search.

---

## "I'm taking a planned break on purpose"
- Open the **Dhriti icon** popup in the browser → press **Pause**.
- *What this does:* Quiets guesses and drift prompts immediately.
- *What to remember:* If real blocking (`mark_only` Off) is active, **Pause** does **not** unlock your own blocked site list—only guesses pause.

---

## "Keep Dhriti working in the background, but hide the floating pill"
- **One-click:** Press **`Hide floating pill`** in the recipes above (or open **`Ctrl K`** from any dashboard page and choose it).
- **Or manually in Settings (`/tester`):**
  - **Focus bar (`checklist_overlay`)** → **Off**
- **Result:** The floating pill disappears from every tab while `observer`, `screen_time`, `chat_guard`, `page_check`, and your blocking rules keep working quietly in the background. *(Full-screen videos/slides already hide the pill automatically.)*

---

## "Stop springboarding too hard — without hard blocking sites"
- **One-click:** Press **`Stop springboarding only`** in the recipes above (or via **`Ctrl K`**).
- **Or manually in Settings (`/tester`):**
  - **Testing: mark, do not block (`mark_only`)** → **On**
  - **Follow my line of thought (`springboard`)** → **On**
  - **The small bar on every page (`checklist_overlay`)** → **On**
  - **Sites that pull you away (`site_blocking`)**, **Explicit pages (`page_check`)**, **Explicit searches (`adult_intent`)** → **Off**
  - **Close open tabs of stopped sites** & **Close private windows** → **Off**
- **Result:** Dhriti stays quiet about hard blocking and lets you browse freely, while still tracking your line of thought and noticing rapid springboarding.

---

## "I have an online exam / proctored test in 5 minutes"
1. **Browser popup →** scroll to bottom → press **Before an exam** twice *(or double-click `Exam-Mode.bat` in the project folder)*.
2. Open `brave://extensions` (or Chrome/Edge extensions) and toggle **Dhriti** **Off** if the exam rules forbid active extensions.
3. **After the exam:** Toggle the extension back **On**, then double-click **`Exam-Over.bat`** *(or **`Dhriti.bat`**)*.

---

## "I'm going out on battery—stop all background drain"
- **Fastest:** Browser popup → bottom → press **Stop Dhriti** twice.
- **No browser open:** Double-click **`Kill-Dhriti.bat`**.
- **Later:** Double-click **`Dhriti.bat`** to resume. Nothing is deleted.

---

## "Dhriti keeps flagging things wrongly—I want to calibrate it safely"
1. Keep **Testing: mark, do not block (`mark_only`)** → **On**.
2. Set the noisy feature(s) (e.g. `adult_intent`, `focus_search`, `youtube_rabbit_hole`) to **Only watch**.
3. Whenever a mark appears, press **Right** or **Wrong** directly on it.
4. Review the pattern under **Settings → Testing → What it would have done**.
5. Test tricky phrases anytime with **Settings → When it speaks up → Would this count?**

---

## "Maximum privacy—keep the minimum text possible"
- **Settings (`/tester`):**
  - **Full record (`full_record`)** → **Off**
  - **Browser history in the full record (`record_history`)** → **Off**
  - **Private windows in the full record (`record_private`)** → **Off**
  - **AI chats kept for checking (`chat_record`)** → **Off**
  - **Trail: what led to what (`trail_links`)** → **Off** *(no searches/questions sent online)*
  - **LLM second opinion (`llm_judge`)** → **Off** *(local only)*
  - **Sort the saved videos (`library_sort`)** → **Off** *(no titles sent online)*
- To **delete** any raw text saved earlier: **Settings → Record → Finish the teaching**.

---

## "Something broke or says 'Dhriti does not answer'"
1. If you just updated, wait ~1 minute.
2. **Browser popup →** scroll to bottom → press **Repair**.
3. Still not back? Double-click **`Dhriti.bat`**.
4. Extension looks outdated after an update? Open `brave://extensions` → click **Reload** on Dhriti → refresh dashboard tab.

---

## "I want Performer vs Audience & AI balance messages starting today"
**Prerequisites:**
- **Settings (`/tester`):**
  - **Screen time (`screen_time`)** → **On** *(required so Dhriti knows how long you spent in each role).*
  - **Butler & notifications (`/tester#butler-settings`):** choose your form of address (**`sir`**, **`Mr Bharath`**, or your own name) and manner (**`Quiet`** or **`Familiar`**). Click **`Preview Butler remarks`** to inspect how lines read.
  - **Optional (dynamic LLM remarks):** paste your `.env` path (with `GROQ_API_KEY` or `LITELLM_BASE_URL`) under **Settings → When it speaks up → Where the keys are**. Without it, Dhriti uses its built-in rotating English butler lines automatically.
- **Plan and goals (`/goals` → Performer target):**
  1. Pick scope (**`Everyday default`**, **`This week only`**, or **`Today only`** — `Today` overrides `Week`, which overrides `Default`).
  2. Set **`Min performer %`** (e.g. `60%`) and press **`Save`**.
  3. Studying on paper? Press **`I am studying offline`** (adds directly to Performer).
  4. Taking a planned break? Press **`Intentional rest`** (keeps nudges quiet while tracking continues).
- **Where messages appear:** Inside the **Daily Briefing** card on **`/day`** and under **Performer target** on **`/goals`**, starting after the **60-minute quiet warmup** each day (never nags in the first 10 minutes).
- **Important distinction:** **`Observer`** (`/thoughts`, `/map`, `/noticed`) additionally requires **The full record (`full_record`) → On**. Click the underlined switch name on those pages to jump straight to it with the spotlight highlight.
