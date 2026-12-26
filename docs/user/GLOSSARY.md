# Glossary: What Is What

Plain-English explanations of the words you see across Dhriti. No code names or internal details—just what each thing means for you while using it.

---

## The Three Running Parts

**Background program (Daemon)**
The main part of Dhriti that runs quietly on your laptop (`127.0.0.1:7311`). It keeps your record, serves these dashboard pages, and answers the browser extension. When a page says *"Dhriti does not answer"*, this is the part that is stopped.

**Local model**
A small helper running on your laptop (`127.0.0.1:8765`) that helps match meaning locally—for example, comparing a search or video title against your goals and saved library—without sending your private browsing elsewhere.

**Browser extension**
The Dhriti icon in the top-right corner of Brave, Chrome, or Edge (sometimes tucked behind the **puzzle-piece icon** until you pin it). It holds the popup controls (**Pause**, **Repair**, **Check again**, **Stop Dhriti**, **Before an exam**), runs the live pill while you browse, and enforces your rules in the browser.

**Dhriti Guard (Windows task)**
An optional small Windows task that keeps your blocked site list and image-search blocking active in Brave, Chrome, and Edge even when the browser extension is turned off. Because browsers enforce this through policy, the browser displays *"managed by your organization"*—that is Dhriti Guard.

---

## Modes & Holds

**Testing mode (`Only watch` / `mark_only`)**
Instead of blocking, blurring, or closing pages, Dhriti draws a frame around what it *would* have acted on, tells you why, and gives you **Right / Wrong** buttons so you can judge its accuracy. Every mark is collected in **Settings → Testing → What it would have done**.

**The four switch positions** (in **Settings**)
- **Off**: Does nothing at all.
- **Only watch**: Does not stop anything; highlights what it would have done and records it for review.
- **On**: Acts normally.
- **Always**: Acts even on a day without a sealed plan.

**Pause**
A quick temporary pause from the browser popup or top of Settings. It quiets Dhriti's guesses and prompts for a while. It does **not** remove sites from your own locked list when blocking is turned on.

**Hold**
A time-limited exception—such as pausing guesses, granting extra video minutes, or opening a sealed day for 30 minutes. Every hold expires automatically so you don't accidentally forget to turn protection back on.

**Sealed day**
A day plan you committed to and locked in. On a sealed day, rules marked **On** hold the line. If you genuinely need access anyway, **Settings → Help → Open a sealed day for 30 minutes** lets you open it with a short written reason.

**Before an exam (Assessment mode)**
The exam-safe state for online tests and proctored assessments where popups, extensions, or background readers could get you flagged. Available from the bottom of the browser popup or by double-clicking `Exam-Mode.bat` in the project folder (`Exam-Over.bat` restores everything).

**Stop Dhriti**
Shuts down the background program, local model, and dashboard completely—useful when you are traveling on battery and don't want anything running. Nothing is deleted. Start everything back up with `Dhriti.bat`.

**Repair**
The button at the bottom of the browser popup when something is unhealthy. It reconnects the extension and restarts the background program automatically if it stopped.

---

## Thinking, Goals & Memory

**Today's goals**
What you intend to work on today (managed on **Plan and goals** or added directly on **Videos**). Dhriti uses these to decide whether a search, chat, or video looks connected to what you chose to do.

**Commitments**
Promises or deadlines with a date or clear topic that you add on **Plan and goals** (`/goals`). They help Dhriti distinguish an urgent responsibility from a random detour. You can **Add**, mark **Done**, **Keep**, or **Lift** (remove) them.

**Your word**
Promises and personal convictions you intentionally wrote down on **Your word** (`/word`). Unlike guesses, your own word takes priority.

**Parked**
A thought, topic, or link you put aside on purpose for later (**Library → Parked**) so you can finish what you are doing without losing the curiosity.

**Trail**
The instant, step-by-step record of how your attention moved between searches, chats, and videos in your browser.

**Live pill (Hybrid pill)**
The small draggable bar in the browser showing your current thread. It keeps the instant Trail controls for speed, and—when opened—shows a second read-only line summarizing what Dhriti's deeper reading thinks about the current step.

**Rival explanations**
When your browsing jumps to something unexpected, Dhriti tries not to assume only one motive. On **Settings → At work now**, **Rival explanations** shows competing interpretations (for example: useful side-exploration vs. planned break vs. accidental detour) as tentative possibilities rather than verdicts.

**Vidura (Videos & Everything saved)**
Your personal library of saved YouTube videos (Watch Later, Liked videos, and named playlists when synced) and saved items. You can search it by meaning, filter by length or Shorts, and group videos around today's goals.

**Strong match vs. weak match**
In Vidura search, a **strong match** means your search word appeared in a video's title, channel, or topic label. A **weak match** means the word only showed up buried inside the description body (for example, a teacher writing *"hello students"*). Automatic banners only use strong matches so random words don't interrupt you.

**Strike / Map of weeks**
The pattern view on **Thoughts → Map of weeks** showing recurring habits and where your attention tends to leave what you were doing.

---

## Controls & Recovery

**`Dhriti.bat`**
The silent launcher in the project folder. Double-click it to start Dhriti cleanly without leaving a black console window open.

**`Kill-Dhriti.bat`**
The emergency stop script in the project folder if the browser is closed or unresponsive. It force-stops Dhriti and frees its local ports without deleting any of your data.

**`Exam-Mode.bat` / `Exam-Over.bat`**
Folder shortcuts to turn everything off cleanly before an online exam and bring it all back afterward.
