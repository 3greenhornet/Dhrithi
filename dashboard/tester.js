/* Dhriti tester page: switches, blocklist, policy layer, watch log, notes.
 * Talks only to the local bridge (/api/tester/*). All user text is
 * rendered with textContent, never innerHTML. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  let STATE = null;
  let selectedKind = "bug";
  let toastTimer = null;
  const OFF_TEXT = "Does nothing.";

  // ------------------------------------------------------------ helpers
  async function api(path, body) {
    const opts = body === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: "tester_page", ...body }),
    };
    const res = await fetch(path, { cache: "no-store", ...opts });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
    return data;
  }

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const c of children) if (c) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    return node;
  }

  function nudgeExtension() {
    // tester_relay.js (extension content script on this page) forwards this
    // to the service worker so the change lands within a second.
    window.postMessage({ source: "dhriti-tester", type: "sync" }, window.location.origin);
  }

  function toast(text, undo) {
    const t = $("toast");
    t.replaceChildren(el("span", { text }));
    if (undo) t.appendChild(el("button", { type: "button", text: "Undo", onclick: async () => { t.hidden = true; await undo(); } }));
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 10000);
  }

  function fmtTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    return d.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  function featureName(id) {
    const f = (STATE?.registry || []).find((x) => x.id === id);
    return f ? (PLAIN[id] || [f.name])[0] : id;
  }

  // ------------------------------------------------------------ status
  function renderStatus() {
    const s = STATE.settings;
    const ext = STATE.extension;
    const age = ext && ext.reported_at ? (Date.now() - new Date(ext.reported_at).getTime()) / 1000 : -1;
    $("status-line").replaceChildren(el("span", { class: age >= 0 && age < 120 ? "" : "warn", text: age < 0 ? "The extension has never answered. Load it in the browser." : age < 120 ? "The extension answers." : `The extension has not answered for ${Math.round(age / 60)} minutes. Is the browser open?` }),
      ...(age >= 0 && !ext.incognito_allowed ? [" ", el("span", { class: "warn", text: "It is not allowed in private windows." })] : []));
    const paused = s.master === "paused";
    const btn = $("master-btn");
    btn.setAttribute("aria-pressed", paused ? "true" : "false");
    btn.textContent = paused ? "Paused. Go on" : "Pause everything";
  }

  // ------------------------------------------------------------ features
  // every switch stands in one group (tests/test_tester_kit.py checks that none is left out)
  const GROUPS = {
    "Testing": ["mark_only"],
    "What is stopped": ["site_blocking", "block_list", "image_search_block", "images_exile", "image_blur", "page_check", "adult_intent", "adult_query_filter", "surface_suppression", "search_escape", "close_blocked_tabs", "incognito_close"],
    "Staying with today's goals": ["checklist_overlay", "chat_guard", "focus_search", "youtube_rabbit_hole", "llm_judge"],
    "Following your line of thought": ["springboard", "trail_links", "observer", "screen_time"],
    "When it speaks up": ["evening_summary", "parked_return", "goal_return", "pack_curious", "guidance"],
    "What is recorded for the teaching": ["full_record", "record_private", "record_history", "chat_record"],
    "Dhriti checks itself": ["self_check"],
    "New every day": ["daily_new"],
    "Your saved videos": ["library_sort"],
    "Privacy & AI": ["online_analysis"],
  };
  // each switch in plain words; the exact description of dhriti/tester.py stands folded under it
  const PLAIN = {
    mark_only: ["Mark, do not block", "Nothing is stopped. Where Dhriti would have stopped something, it draws a frame and says why."],
    site_blocking: ["Sites that pull you away", "Stops the sites listed below, on this page."],
    block_list: ["Your private list", "Stops the sites and words of your own list. The list is never shown."],
    image_search_block: ["Image search", "Stops the picture search of Google, Bing and others."],
    images_exile: ["Pictures in search results", "Takes the picture strips out of ordinary Google results."],
    image_blur: ["Explicit pictures", "Blurs them where they stand. Judged on this laptop."],
    page_check: ["Explicit pages", "Looks at a page as it opens and stops it when it is explicit."],
    adult_intent: ["Explicit searches", "Judges a search by its meaning, not by a list of words."],
    adult_query_filter: ["Explicit searches, the old way", "An older check with a list of words. The one above is better."],
    surface_suppression: ["Feeds and recommendations", "Hides home feeds, Shorts, side columns and the questions an AI chat proposes."],
    search_escape: ["Your own copy first", "On a search, shows what you already saved about it."],
    close_blocked_tabs: ["Close open tabs of stopped sites", "When a sealed day begins."],
    incognito_close: ["Close private windows", "As soon as they open."],
    checklist_overlay: ["The small bar on every page", "Goals, a place to park a thought, and your trail, at the lower right."],
    chat_guard: ["AI chats that drift", "Notices when several answers in a row have nothing to do with your goals. Never stops the chat."],
    focus_search: ["Searches that drift", "Notices several searches in a row away from your goals."],
    youtube_rabbit_hole: ["Videos that drift", "Counts the minutes of video that are not about your goals."],
    llm_judge: ["A second opinion from outside", "Where this laptop is unsure whether something fits a goal, Groq is asked."],
    springboard: ["Follow my line of thought", "Notes where searches, questions and videos lead, with or without a goal."],
    trail_links: ["Find what led to what", "Sends your searches and AI questions to Groq to join them. Never private windows, video titles or AI answers."],
    observer: ["Notice what comes back (Observer)", "Builds the tree of a day (/thoughts), the map of weeks (/map), and Step by step (/noticed)."],
    screen_time: ["Screen time", "Which program or site was in front, for how long and about what."],
    evening_summary: ["The day in the evening", "Shows once where today's time went."],
    parked_return: ["Parked thoughts come back", "When you reach the same subject again."],
    goal_return: ["What do you still remember?", "Asks about a finished goal after 3, 10 and 30 days."],
    pack_curious: ["Park what was only curiosity", "In the evening, or when a goal is finished, lines that wandered are parked together."],
    guidance: ["A word after a long time as audience", "The numbers, one of your own sentences and one small thing to make."],
    full_record: ["The full record", "Every text you send, every link and page, as it was. For the teaching only, then deleted."],
    record_private: ["Private windows too", "They are marked as private and never go online."],
    record_history: ["The browser's own history too", "Finds searches the record missed."],
    chat_record: ["AI chats with their answers", "So that you can check how Dhriti reads them."],
    library_sort: ["Sort the saved videos", "Reads what YouTube says about each saved video and lets Groq find its shelf. Off: this laptop guesses alone."],
    online_analysis: ["Cloud analysis of recorded activity", "When on, Dhriti may send the limited activity evidence needed for analysis to the configured online AI provider. Off by default; pausing Dhriti never turns it on."],
    daily_new: ["New every day", "A new painting, poem and sentence for the morning, the afternoon and the evening, fetched by itself."],
    self_check: ["The daily check", "Says something only when a part is broken twice in a row."],
  };
  let onlyOn = false;
  function siftFeatures() {
    const words = $("feature-find").value.trim().toLowerCase().split(/\s+/).filter(Boolean); let n = 0;
    for (const box of document.querySelectorAll(".group")) {
      let some = 0;
      for (const f of box.querySelectorAll(".feature")) { const hit = words.every((w) => f.textContent.toLowerCase().includes(w)) && (!onlyOn || f.dataset.level !== "off"); f.hidden = !hit; some += hit; }
      box.hidden = !some; n += some;
    }
    document.body.classList.toggle("sifting", !!words.length || onlyOn); $("feature-none").hidden = n > 0;
  }
  $("feature-find").addEventListener("input", siftFeatures);
  $("feature-on").addEventListener("click", (e) => { onlyOn = !onlyOn; e.target.setAttribute("aria-pressed", String(onlyOn)); siftFeatures(); });
  function goToSwitch() {                    // other pages link to one switch: /tester#feat-<id>
    const f = /^#feat-\w+$/.test(location.hash) && document.querySelector(location.hash);
    if (f) window.dispatchEvent(new CustomEvent("dhriti-part", { detail: f.closest(".part").id }));
    if (f) { f.scrollIntoView({ block: "center", behavior: "smooth" }); f.classList.remove("here"); void f.offsetWidth; f.classList.add("here"); setTimeout(() => f.classList.remove("here"), 5500); }
  }
  addEventListener("hashchange", goToSwitch);

  function renderFeatures(watchRows) {
    const counts = {};
    const today = new Date().toDateString();
    for (const r of watchRows || []) {
      if (new Date(r.ts).toDateString() === today) counts[r.feature] = (counts[r.feature] || 0) + 1;
    }
    const boxes = {}, named = Object.values(GROUPS).flat();
    for (const g of [...Object.keys(GROUPS), "Others"]) boxes[g] = el("section", { class: "group", "aria-label": g }, el("h3", { text: g }));
    for (const slot of document.querySelectorAll("[data-groups]")) slot.replaceChildren(...slot.dataset.groups.split("|").map((g) => boxes[g]));
    for (const f of [...STATE.registry].sort((a, b) => named.indexOf(a.id) - named.indexOf(b.id))) {
      const level = STATE.settings.features[f.id];
      const unavailable = f.available === false;
      const seg = el("div", { class: "seg", role: "radiogroup", "aria-label": f.name + " level" });
      for (const lv of STATE.levels) {
        const supported = f.levels.includes(lv);
        if (!supported) continue;
        seg.appendChild(el("button", {
          type: "button", role: "radio", "data-level": lv,
          "aria-checked": String(lv === level), disabled: !supported || unavailable,
          title: supported ? (f.level_help[lv] || (lv === "off" ? OFF_TEXT : "")) : "not supported by this feature",
          text: { off: "Off", watch: "Only watch", on: "On", always: "Always" }[lv] || lv,
          onclick: () => changeLevel(f.id, lv),
        }));
      }
      const effect = el("div", { class: "effect", "data-level": level, text:
        (level === "off" ? OFF_TEXT : (f.level_help[level] || "Active.")) });
      const meta = el("div", { class: "meta" },
        counts[f.id] ? el("span", { text: level === "watch" ? `would have acted ${counts[f.id]} times today` : `${counts[f.id]} in the watch log today` }) : null,
        el("button", { type: "button", text: "Write a note", onclick: () => focusNote(f.id) }),
        f.id === "image_blur" && STATE.pictures ? el("span", { text: `today: ${STATE.pictures.checked} checked, ${STATE.pictures.blurred} blurred, ${STATE.pictures.skipped} icons skipped, ${STATE.pictures.failed} could not be checked${STATE.pictures.why.length ? " (" + STATE.pictures.why.join(", ") + ")" : ""}${STATE.pictures.wrong_blur + STATE.pictures.missed ? `, ${STATE.pictures.wrong_blur + STATE.pictures.missed} corrected by you` : ""}` }) : null,
        level !== f.default ? el("button", { type: "button", text: "Back to how it came", onclick: () => changeLevel(f.id, f.default) }) : null,
      );
      boxes[Object.keys(GROUPS).find((g) => GROUPS[g].includes(f.id)) || "Others"].appendChild(el("div", { class: "feature" + (unavailable ? " unavailable" : ""), id: "feat-" + f.id, "data-level": level },
        el("div", {}, el("span", { class: "name", text: featureName(f.id) })),
        el("div", { class: "controls" }, seg, meta),
        el("div", { class: "what", text: (PLAIN[f.id] || ["", f.what])[1] }),
        el("details", { class: "exact" }, el("summary", { text: level === "off" ? "Off. More about it" : "More about it" }), effect, el("p", { text: f.what })),
      ));
    }
    siftFeatures();
  }

  const LOCKED_OFF = ["image_search_block", "block_list"];
  function typingLock(id) {
    return new Promise(async (resolve) => {
      let ch;
      try { ch = await api("/api/tester/challenge", { id }); } catch (e) { toast("Lock: " + e.message); return resolve(null); }
      const ov = document.createElement("div");
      ov.className = "lock-ov";
      ov.innerHTML = '<div class="lock-box"><h3>Random text required</h3><p class="lock-src"></p>' +
        '<textarea class="lock-in" placeholder="Type the text above exactly (pasting is off)" spellcheck="false" autocomplete="off" autocorrect="off" autocapitalize="off"></textarea>' +
        '<p class="lock-msg" role="status" aria-live="polite"></p>' +
        '<div class="lock-row"><button class="lock-cancel">Cancel</button><button class="lock-ok">Unlock and turn off</button></div></div>';
      const words = ch.text.split(" ");
      const src = ov.querySelector(".lock-src"), msg = ov.querySelector(".lock-msg");
      const ta = ov.querySelector(".lock-in");
      // First word that differs: { i, at (first wrong letter), start, end (in the box) }, or null.
      // Only the first one is marked: after a skipped word everything later would look wrong.
      const firstWrong = (final) => {
        const got = [...ta.value.matchAll(/\S+/g)];
        for (let i = 0; i < Math.max(got.length, final ? words.length : 0); i++) {
          const m = got[i], w = words[i] || "", g = m ? m[0] : "";
          const typing = !final && m && m.index + g.length === ta.value.length;   // still on this word
          if (g === w || (typing && w.startsWith(g))) continue;
          let at = 0; while (at < g.length && at < w.length && g[at] === w[at]) at++;
          const start = m ? m.index : ta.value.length;
          return { i, at, g, w, start, end: start + g.length };
        }
        return null;
      };
      const paint = (final) => {
        const bad = firstWrong(final);
        const done = bad ? bad.i : (ta.value.match(/\S+(?=\s)/g) || []).length;
        src.replaceChildren();
        words.forEach((w, i) => {
          if (i) src.append(" ");
          if (bad && i === bad.i) {
            const s = el("span", { class: "lock-bad" });
            s.append(w.slice(0, bad.at), el("b", { text: w.slice(bad.at, bad.at + 1) }), w.slice(bad.at + 1));
            src.append(s);
          } else src.append(el("span", { class: i < done ? "lock-done" : "", text: w }));
        });
        ta.classList.toggle("bad", !!bad);
        msg.textContent = !bad ? `${Math.min(done, words.length)} of ${words.length} words`
          : !bad.w ? `Extra text after the last word: "${bad.g}"`
          : !bad.g ? `Stopped at word ${bad.i + 1} of ${words.length}: "${bad.w}" is next`
          : `Word ${bad.i + 1}: typed "${bad.g}", needs "${bad.w}"`;
        return bad;
      };
      ta.addEventListener("input", () => paint(false));
      const submit = () => {
        const bad = paint(true);
        if (bad) { ta.focus(); ta.setSelectionRange(bad.start, bad.end); return; }   // box stays, text stays
        ov.remove(); resolve({ challenge_id: ch.id, typed: ta.value });
      };
      ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); submit(); } });
      paint(false);
      ["paste", "drop"].forEach((ev) => ta.addEventListener(ev, (e) => e.preventDefault()));
      ov.querySelector(".lock-src").addEventListener("copy", (e) => e.preventDefault());
      ov.querySelector(".lock-cancel").onclick = () => { ov.remove(); resolve(null); };
      ov.querySelector(".lock-ok").onclick = submit;
      document.body.appendChild(ov);
      ta.focus();
    });
  }

  async function changeLevel(id, level) {
    const prev = STATE.settings.features[id];
    if (prev === level) return;
    if (LOCKED_OFF.includes(id)) {
      if (level === "on" && !confirm(`Heads-up: once on, turning "${featureName(id)}" back off needs about 250 characters of random words typed exactly, on this page only. Pause does not stop it. Turn it on?`)) return;
      if (prev === "on" && level !== "on") {
        const ans = await typingLock(id);
        if (!ans) return;
        try { STATE = await api("/api/tester/feature", { id, level, ...ans }); renderAll(); nudgeExtension(); toast(`${featureName(id)}: ${prev} → ${level}`); }
        catch (e) { toast("Not changed: this text expired (15 minutes) or Dhriti restarted. Open the switch again for a new one."); }
        return;
      }
    }
    try {
      STATE = await api("/api/tester/feature", { id, level });
      renderAll();
      nudgeExtension();
      toast(`${featureName(id)}: ${prev} → ${level}`, async () => {
        STATE = await api("/api/tester/feature", { id, level: prev });
        renderAll(); nudgeExtension();
      });
    } catch (e) { toast("Not changed: " + e.message); }
  }

  // ------------------------------------------------------------ blocklist
  function renderBlocklist() {
    const bl = STATE.settings.blocklist;
    const cats = $("category-list");
    cats.replaceChildren();
    for (const [cat, domains] of Object.entries(STATE.categories)) {
      const id = "cat-" + cat;
      const box = el("input", { type: "checkbox", id, checked: bl.categories.includes(cat),
        onchange: (e) => saveBlocklist({ categories: e.target.checked
          ? [...bl.categories, cat] : bl.categories.filter((c) => c !== cat) }) });
      cats.appendChild(el("div", { class: "cat" },
        el("label", { for: id }, box, document.createTextNode(cat)),
        el("div", { class: "domains", text: domains.join(", ") }),
      ));
    }
    renderChipList("domain-chips", bl.domains, (d) => saveBlocklist({ domains: bl.domains.filter((x) => x !== d) }));
    renderChipList("never-chips", bl.never, (d) => saveBlocklist({ never: bl.never.filter((x) => x !== d) }));
    const sug = STATE.suggested_domains || [];
    $("suggest-wrap").hidden = sug.length === 0;
    const sc = $("suggest-chips");
    sc.replaceChildren(...sug.map((d) => el("button", { type: "button", class: "chip", text: "+ " + d,
      onclick: () => saveBlocklist({ domains: [...bl.domains, d] }) })));
    $("eff-count").textContent = STATE.effective_blocklist.length;
    $("eff-list").textContent = STATE.effective_blocklist.join("  ") || "(empty)";
  }

  function renderChipList(id, items, onRemove) {
    const box = $(id);
    box.replaceChildren(...items.map((d) => el("button", { type: "button", class: "chip", text: d,
      title: "Remove " + d, onclick: () => onRemove(d) })));
    if (!items.length) box.appendChild(el("span", { class: "muted small", text: "none" }));
  }

  async function saveBlocklist(patch) {
    try {
      STATE = await api("/api/tester/blocklist", patch);
      renderAll(); nudgeExtension();
    } catch (e) { toast("Not saved: " + e.message); }
  }

  function wireAdd(inputId, btnId, key) {
    const add = () => {
      const v = $(inputId).value.trim();
      if (!v) return;
      const cur = STATE.settings.blocklist[key];
      saveBlocklist({ [key]: [...cur, v] });
      $(inputId).value = "";
    };
    $(btnId).addEventListener("click", add);
    $(inputId).addEventListener("keydown", (e) => { if (e.key === "Enter") add(); });
  }

  // ------------------------------------------------------------ policy
  function renderGuard(g) {
    const line = $("guard-line");
    $("guard-install").hidden = !g || (g.installed && g.running);
    if (!g) { line.textContent = "Windows only."; return; }
    if (!g.installed) { line.className = "warn"; line.textContent = "Not installed: with the extension off, nothing is blocked."; return; }
    if (!g.running) { line.className = "err"; line.textContent = "Installed, but it has not run properly in the last 10 minutes. The last rules stay in force. Installing again repairs it."; return; }
    line.className = "ok";
    line.textContent = `Running${g.live ? "" : " (trial list)"}. Block list: ${g.list_on ? `${g.sites} site${g.sites === 1 ? "" : "s"}` + (g.cooling ? `, ${g.cooling} of them deleted and waiting out 24 hours` : "") : "off"}. Image search: ${g.images_on ? "blocked" : "off"}. Checked ${Math.max(0, g.age_seconds)} seconds ago.`;
  }

  async function loadCheck() {
    try {
      const c = await api("/api/tester/self_check"), word = { ok: "works", bad: "broken", skip: "not tested" };
      $("check-table").replaceChildren(...c.results.map((r) => el("tr", {}, el("td", { text: r.name }), el("td", { class: { ok: "ok", bad: "err", skip: "muted" }[r.state], text: word[r.state] }), el("td", { text: r.say }))));
      $("check-now").disabled = c.running;
      $("check-line").textContent = c.running ? "Checking, up to a minute and a half…" : c.at ? `Last check: ${new Date(c.at * 1000).toLocaleString()}.` : "Not run yet.";
      if (c.running) setTimeout(loadCheck, 3000);
      return c;
    } catch (e) { $("check-line").textContent = "Status unavailable: " + e.message; return null; }
  }
  async function checkNow() {
    const before = ((await loadCheck()) || {}).at || 0;
    try { await api("/api/tester/self_check", { ask: true }); } catch (e) { $("check-line").textContent = "Not started: " + e.message; return; }
    nudgeExtension(); $("check-now").disabled = true; $("check-line").textContent = "Checking…";
    for (let i = 0; i < 40; i++) {      // the extension picks it up within a second, or within a minute when it slept
      await new Promise((r) => setTimeout(r, 3000));
      const c = await loadCheck(); if (c && c.at > before && !c.running) return;
      if (c && !c.running) { $("check-now").disabled = true; $("check-line").textContent = i < 4 ? "Waiting for the extension…" : "Still waiting for the extension in Brave. It answers within a minute; if Brave is closed or the extension is off there, nothing can be tested."; }
    }
    $("check-now").disabled = false; $("check-line").textContent = "The extension did not answer. Is Dhriti switched on in this browser?";
  }

  async function loadPolicy() {
    const t = $("policy-table");
    try {
      const p = await api("/api/tester/images_policy");
      t.replaceChildren();
      renderGuard(p.guard);
      if (!p.available) { t.appendChild(el("tr", {}, el("td", { text: p.reason || "not available" }))); return; }
      t.appendChild(el("tr", {}, ...["Browser", "Image search", "Private windows", "Policy rules"].map((h) => el("th", { text: h }))));
      for (const [name, info] of Object.entries(p.browsers)) {
        t.appendChild(el("tr", {},
          el("td", { text: name }),
          el("td", { class: info.images_blocked ? "ok" : "warn", text: info.images_blocked ? (info.strict ? "blocked (strict)" : "blocked") : "open" }),
          el("td", { text: info.private_windows }),
          el("td", { text: String(info.rules) }),
        ));
      }
    } catch (e) { t.replaceChildren(el("tr", {}, el("td", { class: "err", text: "status unavailable: " + e.message }))); }
  }

  // ------------------------------------------------------------ watch log
  function renderWatch(rows) {
    const filter = $("watch-filter").value;
    const t = $("watch-table");
    t.replaceChildren(el("tr", {}, ...["When", "Feature", "Would have", "Where"].map((h) => el("th", { text: h }))));
    const shown = rows.filter((r) => !filter || r.feature === filter).slice(0, 150);
    if (!shown.length) { t.appendChild(el("tr", {}, el("td", { colspan: "4", class: "empty", text: "Nothing yet. Switches that only watch write here." }))); return; }
    for (const r of shown) {
      t.appendChild(el("tr", {},
        el("td", { text: fmtTime(r.ts) }), el("td", { text: featureName(r.feature) }),
        el("td", { text: r.what }), el("td", { class: "mono", text: (r.url || "").slice(0, 90) })));
    }
  }

  // ------------------------------------------------------------ notes
  function renderNoteControls() {
    const kinds = $("note-kinds");
    kinds.replaceChildren(...STATE.note_kinds.map((k) => el("button", {
      type: "button", class: "chip", role: "radio", "aria-checked": String(k === selectedKind), text: k,
      onclick: () => { selectedKind = k; renderNoteControls(); },
    })));
    const sel = $("note-feature");
    const keep = sel.value;
    sel.replaceChildren(el("option", { value: "general", text: "About: general" }),
      el("option", { value: "dashboard", text: "About: dashboard" }),
      el("option", { value: "popup", text: "About: extension popup" }),
      ...STATE.registry.map((f) => el("option", { value: f.id, text: "About: " + featureName(f.id) })));
    if (keep) sel.value = keep;
    for (const id of ["watch-filter", "notes-feature-filter"]) {
      const s = $(id); const k = s.value;
      s.replaceChildren(el("option", { value: "", text: "all features" }),
        ...STATE.registry.map((f) => el("option", { value: f.id, text: featureName(f.id) })));
      s.value = k;
    }
  }

  function focusNote(featureId) {
    window.dispatchEvent(new CustomEvent("dhriti-part", { detail: "testing" }));
    $("note-feature").value = featureId;
    $("note-text").focus();
  }

  async function saveNote() {
    const text = $("note-text").value.trim();
    if (!text) { $("note-text").focus(); return; }
    try {
      await api("/api/tester/notes", { text, kind: selectedKind, feature: $("note-feature").value, url: "" });
      $("note-text").value = "";
      $("note-flash").textContent = "Saved. It stands under Your notes.";
      setTimeout(() => { $("note-flash").textContent = ""; }, 4000);
      loadNotes();
    } catch (e) { $("note-flash").textContent = "Not saved: " + e.message; }
  }

  async function loadNotes() {
    const { notes } = await api("/api/tester/notes");
    const st = $("notes-status-filter").value;
    const ft = $("notes-feature-filter").value;
    const list = $("notes-list");
    const shown = notes.filter((n) => (st === "all" || n.status === st) && (!ft || n.feature === ft));
    list.replaceChildren();
    if (!shown.length) { list.appendChild(el("div", { class: "empty", text: "No notes here yet." })); return; }
    for (const n of shown) {
      const sel = el("select", { "aria-label": "Status", onchange: async (e) => {
        await api("/api/tester/notes/update", { id: n.id, status: e.target.value }); loadNotes(); } },
        ...STATE.note_statuses.map((s) => el("option", { value: s, text: s, selected: s === n.status })));
      list.appendChild(el("div", { class: "note" },
        el("div", { class: "text" }, el("span", { class: "kind kind-" + n.kind, text: n.kind }), document.createTextNode(n.text)),
        sel,
        el("div", { class: "meta", text: `${fmtTime(n.ts)} · ${featureName(n.feature)} · from ${n.source}` + (n.url ? " · " + n.url : "") }),
      ));
    }
  }

  async function copyForAI() {
    const res = await fetch("/api/tester/notes.md", { cache: "no-store" });
    const md = await res.text();
    try { await navigator.clipboard.writeText(md); toast("Copied. Paste it into your AI session."); }
    catch (_) { toast("Clipboard blocked. Use Export .md instead."); }
  }

  // ------------------------------------------------------------ main
  let lastWatch = [];
  let lastFingerprint = "";
  function fingerprint(st, rows) {
    const ext = (st && st.extension) || {};
    const extAge = ext.reported_at ? Math.floor((Date.now() - new Date(ext.reported_at)) / 60000) : -1;
    return JSON.stringify([st && st.settings, st && st.effective_blocklist, (rows || []).length, extAge, ext.incognito_allowed]);
  }
  function renderAll() {
    lastFingerprint = fingerprint(STATE, lastWatch);
    renderStatus();
    renderFeatures(lastWatch);
    renderBlocklist();
  }

  async function refresh() {
    try {
      const next = await api("/api/tester/state");
      const w = await api("/api/tester/watch");
      // Only re-draw when something changed: a re-draw replaces the
      // buttons, which would eat a click or steal keyboard focus.
      const changed = fingerprint(next, w.rows) !== lastFingerprint;
      STATE = next;
      lastWatch = w.rows || [];
      if (!changed) return;
      const first = !lastFingerprint;
      renderAll();
      if (first) goToSwitch();
      renderWatch(lastWatch);
    } catch (e) {
      $("status-line").replaceChildren(el("span", { class: "bad",
        text: "Dhriti does not answer. The extension keeps its last settings meanwhile." }));
    }
  }

  async function init() {
    await refresh();
    if (!STATE) { setTimeout(init, 3000); return; }
    renderNoteControls();
    loadNotes();
    loadPolicy();
    loadCheck(); $("check-now").addEventListener("click", checkNow);

    $("master-btn").addEventListener("click", async () => {
      const next = STATE.settings.master === "paused" ? "on" : "paused";
      STATE = await api("/api/tester/master", { master: next });
      renderAll(); nudgeExtension();
      toast(next === "paused" ? "Everything paused." : "Resumed.");
    });
    $("reset-all").addEventListener("click", async () => {
      if (!confirm("Reset every switch and the blocklist to the beta defaults? Notes and the ledger are kept.")) return;
      STATE = await api("/api/tester/reset", {});
      renderAll(); nudgeExtension(); toast("All settings reset to beta defaults.");
    });
    document.querySelectorAll("[data-reset]").forEach((b) => b.addEventListener("click", async () => {
      STATE = await api("/api/tester/reset", { id: b.dataset.reset });
      renderAll(); nudgeExtension(); toast("Reset done.");
    }));
    wireAdd("domain-input", "domain-add", "domains");
    wireAdd("never-input", "never-add", "never");
    $("guard-install").addEventListener("click", async () => {
      const r = await api("/api/tester/guard_install", {});
      toast(r.ok ? (r.message + " Then press Refresh status.") : ("Failed: " + r.error));
    });
    $("policy-refresh").addEventListener("click", loadPolicy);
    $("watch-filter").addEventListener("change", () => renderWatch(lastWatch));
    $("notes-status-filter").addEventListener("change", loadNotes);
    $("notes-feature-filter").addEventListener("change", loadNotes);
    $("notes-copy").addEventListener("click", copyForAI);
    $("note-save").addEventListener("click", saveNote);
    $("note-text").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.ctrlKey) saveNote(); });
    setInterval(refresh, 10000); window.Dhriti.onChange(["settings"], refresh);
  }

  // ------------------------------------------------- model checks panel
  async function wireExtra() {
    const st = await api("/api/tester/state").catch(() => null);
    if (st && st.settings) {
      $("bad-topics").value = (st.settings.bad_topics || []).join(String.fromCharCode(10));
      $("yt-limit").value = st.settings.youtube_offplan_limit || 3;
    }
    $("save-extra").addEventListener("click", async () => {
      try {
        await api("/api/tester/extra", { bad_topics: $("bad-topics").value.split(String.fromCharCode(10)), youtube_offplan_limit: Number($("yt-limit").value) || 3 });
        $("extra-flash").textContent = "Saved.";
      } catch (e) { $("extra-flash").textContent = "Failed: " + e.message; }
    });
  }

  // ------------------------------------------------------ today's focus
  function renderFocus(d) {
    if (!d || !d.ok) return;
    $("lim-chat").value = d.limits.chat_in_a_row; $("lim-search").value = d.limits.search_in_a_row;
    $("lim-yt").value = d.limits.youtube_minutes; $("lim-grant").value = d.limits.grant_minutes;
    if (document.activeElement !== $("llm-env")) $("llm-env").value = d.llm.env_file || "";
    const ls = d.llm_status;
    $("llm-out").textContent = !d.llm_enabled ? 'Switched off (the switch "A second opinion from outside").' : ls.available ? `${ls.provider}, only where this laptop is not sure.` : "No key was found, so only this laptop decides.";
    const y = (d.today && d.today.youtube) || {};
    $("focus-today").textContent = `Videos today: ${y.on_min || 0} minutes on your goals, ${y.off_min || 0} off them, ${y.unsure_min || 0} not clear.`;
  }
  async function wireFocus() {
    renderFocus(await api("/api/focus").catch(() => null));
    const test = async () => {
      const v = $("focus-test").value.trim(); if (!v) return;
      $("focus-test-out").textContent = "Checking…";
      try {
        const r = await api("/api/focus/test", { text: v, kind: "preview" });
                $("focus-test-out").textContent = r.verdict === "no_focus" ? "No goals set, so nothing is judged."
          : `${{ on: "Yes, it counts", off: "No", unsure: "Not clear" }[r.verdict] || r.verdict}. ${r.why}`;
      } catch (e) { $("focus-test-out").textContent = "Failed: " + e.message; }
    };
    $("focus-test-btn").onclick = test;
    $("focus-test").addEventListener("keydown", (e) => { if (e.key === "Enter") test(); });
    $("lim-save").onclick = async () => renderFocus(await api("/api/focus/limits", { limits: {
      chat_in_a_row: +$("lim-chat").value, search_in_a_row: +$("lim-search").value, youtube_minutes: +$("lim-yt").value, grant_minutes: +$("lim-grant").value } }));
    $("llm-save").onclick = async () => renderFocus(await api("/api/focus/llm", { env_file: $("llm-env").value }));
    setInterval(async () => renderFocus(await api("/api/focus").catch(() => null)), 15000);
  }

  // ------------------------------------------------------ butler settings
  async function wireButler() {
    const sel = $("butler-form"), own = $("butler-own"), flash = $("butler-flash");
    const qBtn = $("butler-quiet"), fBtn = $("butler-familiar"), mHint = $("butler-manner-hint");
    const onBtn = $("butler-on"), offBtn = $("butler-off"), sbBtn = $("butler-springboard-btn");
    if (!sel) return;
    const render = (d) => {
      if (!d || !d.ok) return;
      const isOn = d.enabled !== false;
      if (onBtn && offBtn) {
        onBtn.setAttribute("aria-checked", String(isOn));
        offBtn.setAttribute("aria-checked", String(!isOn));
      }
      const isCustom = !!(d.own && d.form === d.own);
      sel.value = isCustom ? "the name they gave" : (["you", "sir", "madam", "Mr Bharath"].includes(d.form) ? d.form : "you");
      own.hidden = sel.value !== "the name they gave";
      if (isCustom && document.activeElement !== own) own.value = d.own;
      const fam = d.manner === "familiar";
      qBtn.setAttribute("aria-checked", String(!fam));
      fBtn.setAttribute("aria-checked", String(fam));
      mHint.textContent = fam ? "Allows firmer, familiar nudges when something is postponed repeatedly." : "Stays polite and restrained; never cheeky.";
    };
    const load = async () => render(await api("/api/now/butler", {}).catch(() => null));
    const save = async (body, msg) => {
      try {
        const res = await api("/api/now/butler", body);
        flash.textContent = msg || "Saved.";
        setTimeout(() => { flash.textContent = ""; }, 3500);
        if (res && res.greeting) {
          if (window.Dhriti && window.Dhriti.note) window.Dhriti.note(res.greeting);
          const pBox = $("butler-preview");
          if (pBox) {
            pBox.hidden = false;
            pBox.replaceChildren(el("p", { style: "margin:6px 0;font-size:15.5px" },
              el("span", { class: "w", text: "on_shift: " }),
              el("em", { text: res.greeting })));
          }
        }
        await load();
      } catch (e) { flash.textContent = "Failed: " + e.message; }
    };
    if (onBtn) onBtn.addEventListener("click", () => save({ enabled: true }, "Butler is on duty."));
    if (offBtn) offBtn.addEventListener("click", () => save({ enabled: false }, "Butler is paused."));
    if (sbBtn) sbBtn.addEventListener("click", async () => {
      try {
        await api("/api/tester/recipe", { id: "springboard_only" });
        flash.textContent = "Anti-springboarding enabled (same chat + across sites & YouTube).";
        if (window.Dhriti && window.Dhriti.note) window.Dhriti.note("Anti-springboarding enabled (no hard blocking).");
        setTimeout(() => { flash.textContent = ""; }, 4000);
        init();
      } catch (e) { flash.textContent = "Failed: " + e.message; }
    });
    sel.addEventListener("change", () => { own.hidden = sel.value !== "the name they gave"; if (!own.hidden) own.focus(); });
    $("butler-form-save").addEventListener("click", () => save({ form: sel.value, own: own.value.trim() }, "Form of address saved."));
    qBtn.addEventListener("click", () => save({ manner: "quiet" }, "Manner set to Quiet."));
    fBtn.addEventListener("click", () => save({ manner: "familiar" }, "Manner set to Familiar."));
    const pBtn = $("butler-preview-btn"), pBox = $("butler-preview");
    if (pBtn && pBox) {
      pBtn.addEventListener("click", async () => {
        try {
          const res = await api("/api/now/butler", { preview: true });
          const list = (res && res.samples) || [];
          pBox.hidden = !list.length;
          pBox.replaceChildren(...list.map((s) => el("p", { style: "margin:6px 0;font-size:15.5px" },
            el("span", { class: "w", text: `${s.kind}: ` }),
            el("em", { text: s.text }))));
        } catch (e) { flash.textContent = "Preview failed: " + e.message; }
      });
    }
    load();
  }

  init();
  wireExtra();
  wireFocus();
  wireButler();
})();
