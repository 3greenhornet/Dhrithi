# Common Problems & Fixes

Real issues you are most likely to run into, in plain steps—no terminal required unless you want one.

---

## "Dhriti does not answer. What stands on this page is from..."

**What it means:** The background program is not running right now. The page keeps showing the last snapshot it received (with the timestamp) and checks again every few seconds. Nothing is lost, and the page updates itself automatically the moment Dhriti returns.

**Fix, in order:**
1. **Wait a minute if you just updated** — restarts take a short moment.
2. Click the **Dhriti icon** at the top right of your browser (if missing, look behind the **puzzle-piece icon** and pin it once), scroll to the bottom, and press **Repair**. Repair restarts the background program by itself.
3. If there is no icon or Repair says the launcher is not registered, double-click **`Dhriti.bat`** in the project folder.
4. If it stops again by itself later, press **Start it again** in **Settings → Help** and leave a note in **Settings → Testing → Your notes**.

---

## I can't find the Repair button

The **Repair** button only appears on the **last line of the browser popup** when something is actually down (daemon stopped, local model stopped, private windows not covered, or Windows lock stale).

- When **everything is healthy**, that same spot shows **"Check again"** instead of Repair.
- Clicking the word **Dhriti** in the top-left corner of the dashboard takes you back to the painting/poem page—it is *not* the Repair button.

---

## Dhriti blocked or flagged something by mistake (false positive)

Because Dhriti is still being calibrated against real days, wrong guesses can happen.

1. **On a testing mark:** Click **Wrong** right on the frame so it's recorded as a mistake.
2. **On a real block:** Use the option on the block page to open a guess on the spot with a short sentence, or pause from the **Dhriti icon** in the browser.
3. **One specific feature is annoying you:** Go to **Settings**, find that switch using the search box at the top, and set it to **Only watch** or **Off**.
4. **Still not sure why it matched?** Use **Settings → When it speaks up → Would this count?** to test any search phrase or title against today's goals.
5. For more context on how wrong guesses happen and how Dhriti handles them, read **When It Gets It Wrong** in this guide.

---

## I have an online exam / proctored test right now

Online assessments can flag popups, active extensions, or background readers.

1. Press **Before an exam** (two presses) at the bottom of the browser popup, **or** double-click **`Exam-Mode.bat`** in the project folder.
2. **Important:** An extension cannot fully uninstall or disable *itself* from inside a web page. For strict proctored exams, also toggle the Dhriti extension **Off** in `brave://extensions` (or `chrome://extensions` / `edge://extensions`) for the duration of the test.
3. After the exam, re-enable the extension (if you turned it off) and double-click **`Exam-Over.bat`** (or **`Dhriti.bat`**) to bring everything back.
4. **Do a dry run once** before a real high-stakes exam so you already know exactly what closes and what comes back.

---

## I'm going out on battery and want zero background drain

- **Quickest from the browser:** Open the **Dhriti icon** popup, scroll to the bottom, press **Stop Dhriti** twice.
- **From the dashboard:** **Settings → Help → Stop Dhriti entirely** (two presses).
- **Without the browser:** Double-click **`Kill-Dhriti.bat`** in the project folder.

Stopping does **not** delete your history, goals, or saved videos. Double-click **`Dhriti.bat`** when you are plugged back in.

---

## The browser says "Managed by your organization"

That is **Dhriti Guard**, the optional Windows task that keeps your blocked site list and image-search rules working even when the extension is switched off.

- You can see its status in **Settings → What it stops → With the extension switched off**.
- `brave://policy` shows the blocked domain names (browsers do not allow hiding them there).
- Removing it is always documented right inside that panel if you ever want it gone.

---

## A saved video or playlist isn't showing up in Vidura

- Private or deleted YouTube videos are skipped automatically so your feed isn't full of dead entries.
- Each video is stored once, even if it belongs to multiple lists (for example, both *Liked videos* and *Watch Later*).
- If a newly added named playlist doesn't show up yet, Vidura only knows about playlists that have been synced into it. Refresh/re-sync your playlists when needed.

---

## I refreshed the code or updated, and the popup looks old

Browser extensions keep running the old scripts until reloaded:
1. Open `brave://extensions` (or your browser's extensions page).
2. Click the **reload** icon on **Dhriti**.
3. Refresh any open dashboard tab (pages also reload automatically when they detect a new running version).

---

## A page I need is stuck under a sealed day

Go to **Settings → Help → Open a sealed day for 30 minutes**, type a brief reason (10+ letters), and click **Open it**. The exception closes itself automatically after 30 minutes.
