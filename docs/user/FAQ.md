# FAQ: Can Dhriti Do This?

Honest answers about what Dhriti can do today, what it **cannot** do yet, and the assumptions it makes about how you work.

---

## Vidura & Videos

### Can Vidura's home feed give me videos in a random / shuffled order instead of the same order every time?
**Yes (off by default).** On **Library → Videos (`/vidura`)**, click **Shuffle** in the filter bar to mix the order of the feed. While Shuffle is on, the **Reload** button changes to **Reshuffle** so you can get a fresh mix anytime. Every new visit starts with Shuffle **Off** (Watch Later first, then saved order).

### Why does a video show up under "Watch Later" even though I liked it?
A video can belong to more than one collection at once (for example, *Liked videos*, *Watch Later*, and a named playlist). Vidura stores each video once and keeps all of its memberships—you'll see the collection labels on the card.

### Does Vidura automatically delete or hide videos I already watched?
No. Opening a video saves your playback position locally so you can pick it back up, without wiping it from your saved list.

### If I jump around tags or saved videos in Vidura (with zero YouTube recommendations), does Dhriti mistake it for springboarding?
**No—and we just fixed a real bug that could have caused that.** Vidura now explicitly reports `in_vidura` / `origin: "vidura"` when judging a video, and the hypothesis engine treats that as **strong evidence *against* `recommendation_driven` (springboarding)** and **strong evidence *for* deliberate viewing**. Videos opened directly from one of today's goals on Vidura also skip off-focus reminders altogether. *(Note: off-goal Vidura watch time still counts toward your YouTube minute limit by design so Vidura can't become a loophole.)*

---

## Understanding Your Behaviour & Breaks

### If I search something unrelated, does Dhriti automatically assume I'm distracted?
No—it treats that situation as **ambiguous**. A chain like *how to build a website → how browsers work → JavaScript engines* can be legitimate learning. A jump from *interview prep → cars → racing games* could be a rabbit hole **or** a deliberate break. Dhriti uses **Rival explanations** (visible in **At work now**) precisely so it avoids jumping to one rigid verdict from incomplete information.

### What if I deliberately decided to take a break?
You don't have to fight Dhriti:
- Use **Pause** in the browser popup for a temporary quiet window.
- Use the **Timer** (`/timer`) when you want structured focus/break blocks.
- Keep **Testing mode (`Only watch`)** on while calibrating so nothing interrupts you unfairly.

### Does Dhriti judge me with streaks or productivity scores?
No. By design, Dhriti records what happened without guilt notifications, streak shaming, or "you wasted X hours" banners.

---

## Privacy & Data

### Does Dhriti send my private windows, passwords, or blocked text online?
**No.** Private windows are never sent online. Your record, goals, chats, and video progress live locally on your laptop. Any optional online helper only runs for features you explicitly switched on in **Settings**.

### Where do all my records actually live? Can I delete the raw recorded text?
Everything stays on this laptop inside your Dhriti data folder. Whenever you want to wipe raw text collected for teaching, open **Settings → Record** and use **Finish the teaching**—it deletes the raw record and switches those recording flags off.

### Does stopping Dhriti delete my data?
No. **Stop Dhriti**, **Kill-Dhriti.bat**, and **Before an exam** only stop the running processes. Your goals, commitments, saved videos, notes, and history stay untouched.

---

## Limits, Platforms & Assumptions

### Can I use Dhriti on my phone?
**No.** Dhriti is built for one person on one Windows laptop (`127.0.0.1:7311`) with a desktop browser (Brave, Chrome, or Edge). It does not have a mobile app or cloud account.

### Does Dhriti sync across two laptops?
**No.** There is no cloud server or automatic multi-device sync. Each laptop has its own local data.

### Which browsers are supported?
Chromium-based desktop browsers that support extensions—**Brave**, **Chrome**, and **Edge**. Firefox and Safari are not supported.

### Can Dhriti block native desktop apps (like games or Discord)?
Primarily, Dhriti watches and guides **browser** activity (sites, searches, videos, AI chats). Its optional Windows component (**Dhriti Guard**) enforces blocked sites and image-search policies in Brave/Chrome/Edge, not general desktop app blocking.

### What assumptions does Dhriti make?
- **One person, one laptop:** No login accounts, no team features, no cloud sync.
- **You stay in control of blocking:** When you ask for testing mode (`Only watch`), Dhriti does not silently turn real blocking back on behind your back.
- **Fuzzy guesses must earn trust:** Pattern matching and meaning checks stay advisory until they prove accurate on your actual days; your own word, explicit block list, and corrections always outrank guesses.
- **Ambiguity is normal:** A single sequence of searches or tabs rarely proves *why* you opened them, so Dhriti prefers showing possibilities over pretending to be certain.

### What can I change myself right inside the app without editing files?
Almost all day-to-day controls live in the UI now:
- Switch positions (**Off / Only watch / On / Always**), block lists, allowlists, thresholds, themes, notes, self-check, **Start it again**, **Stop Dhriti**, and **Open a sealed day** → **Settings** (`/tester`).
- Commitments (**Add / Done / Keep / Lift**) → **Plan and goals** (`/goals`).
- Quick **Pause**, **Turn blocking on/off**, **Check again / Repair**, **Stop Dhriti**, and **Before an exam** → the **browser popup**.
- **Not yet in the UI:** in-place editing of an existing Commitment (use **Lift** + **Add**), and shuffling/randomizing the Vidura home feed order.
