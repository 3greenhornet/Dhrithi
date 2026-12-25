// blocked.js — renders the user's own contract line on the wall page.
// Reads the cached policy from local storage. If the daemon has not
// been seen yet, shows a neutral placeholder. No messages, no tips.
//
// Wall Silence Protocol (v0.7.0 §4.12): the line is hidden until the
// small dot in the corner is clicked. The count line (§3.9) is a
// single line of fact when the mirror is enabled — not a link, not a
// button, not a form (L-1), a plain number, not a nudge (L-2/L-7).

(function () {
  // Beta explain panel: which check stopped this, why, when; one report action.
  const NAMES = { adult_intent: "Adult search intent", page_check: "Page check after you land", image_blur: "Explicit image blur",
    block_list: "Your block list (sites)", word: "Your block list (words)", sink: "Your block list (sites)", image_search_block: "Image search: hard block", site_blocking: "Site blocking (today's plan)" };
  // How each block is lifted: a fact about the switch, not a suggestion.
  const CHANGE = {
    image_search_block: "Locked. Switched off only on the Settings page, by typing the random text. Pause does not lift it.",
    block_list: "Locked. Switched off only on the Settings page, by typing the random text. Pause does not lift it.",
    word: "Locked. The words are in blocklist.txt; the switch is on the Settings page, by typing the random text. Pause does not lift it.",
    sink: "Locked site. Typing its name under the Dhriti icon, in 'Sites that ask for time', makes it ask for minutes instead.",
    site_blocking: "Lifts when today's plan window ends, when the plan changes, or while Dhriti is paused.",
  };
  function explain(q, what, r) {
    const ex = document.getElementById("explain");
    const parts = r.split(" · ");
    const check = (parts[0] || "site blocking (today's plan)").replace(/\s*\(switch:[^)]*\)/, "");
    const why = parts.slice(1).join(" · ") || (what ? "this site is on today's blocked list" : "");
    const f = q.get("f") || (r.indexOf("locked list") >= 0 ? "block_list" : r.indexOf("image search") >= 0 ? "image_search_block" : "site_blocking");
    document.getElementById("ex-title").textContent = what ? what + " is blocked" : "This site is blocked";
    const whatEl = document.getElementById("ex-what");
    const typed = q.get("q");
    whatEl.textContent = typed ? "your search (hidden; select the dots to read it) " : (what || (f === "word" ? "an address with a listed word in it (hidden)" : "a site on your locked list (name hidden)"));
    if (typed) {
      const hid = document.createElement("span");
      hid.textContent = "••••••"; hid.className = "secret"; hid.title = "select to read";
      hid.addEventListener("click", () => { hid.textContent = hid.textContent === typed ? "••••••" : typed; });
      whatEl.append(hid);
    }
    document.getElementById("ex-check").textContent = check + " — switch: " + (NAMES[f] || f);
    document.getElementById("ex-why").textContent = why || "no detail recorded";
    const at = Number(q.get("at")) || Date.now();
    document.getElementById("ex-when").textContent = new Date(at).toLocaleString();
    const src = q.get("src") || "";
    document.getElementById("ex-change").textContent = CHANGE[f] || (src === "model"
      ? "This was a guess and can be wrong. The box below opens it."
      : "Comes from a word on your own list. The list is in blocklist.txt; the switch is on the Settings page.");
    const openable = src === "model" ? (q.get("o") || (/^https?:/.test(q.get("u") || "") ? q.get("u") : "")) : "";
    const text = document.getElementById("ex-text"), send = document.getElementById("ex-send"), out = document.getElementById("ex-result");
    send.textContent = openable ? "Wrong block: open it" : "Report wrong block";
    text.addEventListener("input", () => { send.disabled = text.value.trim().length < 10; });
    send.addEventListener("click", () => {
      send.disabled = true;
      chrome.runtime.sendMessage({ type: "WALL_REPORT", why: text.value.trim().slice(0, 600), f, r, cid: q.get("cid") || "", src, q: typed || "", open: openable }, (res) => {
        if (res && res.open) { location.replace(res.open); return; }
        if (!res || !res.ok) { out.textContent = "Not saved: Dhriti's background program did not answer. Use Connect / repair in the popup."; send.disabled = false; return; }
        out.textContent = src === "list" || f === "block_list" || f === "sink" || f === "word"
          ? "Saved as a note. Your locked list is changed only in blocklist.txt, not from here."
          : "Saved as a note for review on the Settings page.";
        text.disabled = true;
      });
    });
    ex.hidden = false;
  }

  /** A promise the operator tied (dhriti/promises.py): their own words, since when, until when, and the way out they chose. */
  function promise(q, what) {
    const set = (id, t) => { document.getElementById(id).textContent = t; };
    const when = (t) => new Date(t * 1000).toLocaleString(undefined, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
    const text = document.getElementById("ex-text"), send = document.getElementById("ex-send"), out = document.getElementById("ex-result"), box = document.getElementById("ex-report");
    const show = (p) => {
      if (!p || !p.on || p.until * 1000 < Date.now() || p.open * 1000 > Date.now()) { if (/^https?:/.test(q.get("u") || "")) location.replace(q.get("u")); return; }
      set("ex-title", "You said: " + p.text);
      set("ex-what", what); set("ex-check", "A promise you tied"); set("ex-who", "You. Dhriti only holds it."); set("ex-why", (p.group_names.length ? p.group_names.join(", ") : "Sites") + " are part of it");
      set("ex-when", `Tied ${when(p.at)}. Holds until ${when(p.until)}.`);
      set("ex-change", p.knot === "hold" ? "You tied it without a way out. It ends by itself." : p.opens_at ? `Asked to open. Opens at ${new Date(p.opens_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} for 30 minutes.`
        : p.knot === "wait" ? "Opens for 30 minutes, 20 minutes after you ask below." : "Opens for 30 minutes when you write why below.");
      box.hidden = p.knot === "hold" || !!p.opens_at;
      box.querySelector("label").textContent = "Why now?";
      send.textContent = p.knot === "wait" ? "Ask to open" : "Open for 30 minutes";
      document.getElementById("explain").hidden = false;
      const next = Math.min(p.until, p.opens_at || Infinity) * 1000 - Date.now();
      if (next < 6 * 3600000) setTimeout(() => chrome.runtime.sendMessage({ type: "PROMISE_SYNC" }, () => chrome.runtime.sendMessage({ type: "PROMISE_GET", id: q.get("pid") }, (r) => show(r && r.promise))), next + 1500);
    };
    text.addEventListener("input", () => { send.disabled = text.value.trim().length < 10; });
    send.addEventListener("click", () => { send.disabled = true; chrome.runtime.sendMessage({ type: "PROMISE_ASK", id: q.get("pid"), why: text.value.trim() }, (r) => { if (r && r.ok) show(r.promise); else { out.textContent = "Not opened: " + ((r && r.error) || "Dhriti did not answer") + "."; send.disabled = false; } }); });
    chrome.runtime.sendMessage({ type: "PROMISE_GET", id: q.get("pid") }, (r) => show(r && r.promise));
  }

  chrome.storage.local.get("cachedPolicy", (stored) => {
    const policy = stored.cachedPolicy || {};
    const line = document.getElementById("line");
    const count = document.getElementById("count");

    // the line content (revealed only via the dot)
    if (policy.contract_line) {
      line.textContent = policy.contract_line; // the user's own words
    } else if (policy.enforce) {
      line.textContent = "The window is open.";
    } else {
      line.textContent = "No day plan is running.";
    }

    // the count line: shown when the mirror is enabled and the count
    // is a fact. Not clickable. Not styled like a notification.
    if (policy.mirror_unopened_count !== null &&
        policy.mirror_unopened_count !== undefined) {
      count.textContent = policy.mirror_unopened_count +
        " saved item(s) are unopened.";
      count.hidden = false;
    }

    // §3.13: the emergency contacts (declared cold), small text,
    // only when a break is initiated during an active session.
    // A fact on the wall, not a notification.
    const contacts = document.getElementById("contacts");
    if (Array.isArray(policy.emergency_contacts) &&
        policy.emergency_contacts.length > 0) {
      contacts.textContent = "while you sit with this: " +
        policy.emergency_contacts
          .map((c) => c.label + " (" + c.contact + ")")
          .join(", ");
      contacts.hidden = false;
    }

    // Beta tester kit (OD-4): name the rule and the host. A fact, not a
    // link: the switch lives in the extension popup and on the Settings page.
    try {
      // Network rules put the page address last and unencoded: its own ?at= or &q= are not ours.
      const raw = location.search.startsWith("?u=") ? -1 : location.search.indexOf("&u=");
      const q = new URLSearchParams(raw < 0 ? location.search : location.search.slice(0, raw));
      if (raw >= 0) q.set("u", location.search.slice(raw + 3));
      const u = q.get("u") || "", r = q.get("r") || "";
      let what = u;
      try { what = new URL(u).hostname.replace(/^www\./, ""); } catch (_) {}
      if (u === "list") what = "";
      if (q.get("f") === "promise") promise(q, what); else explain(q, what, r);
    } catch (_) { /* no original URL: stay silent */ }

    // reveal on the dot click; clicking again hides it again
    const dot = document.getElementById("reveal-dot");
    dot.addEventListener("click", () => {
      line.hidden = !line.hidden;
    });
  });
})();
