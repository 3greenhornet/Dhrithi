/* popup_tester.js: beta switches and quick notes in the extension popup.
 * Writes go through the service worker (TESTER_SET / tester_note), which
 * updates the local cache at once and forwards to the daemon, queueing
 * notes while the daemon is down. */
(() => {
  "use strict";
  const BRIDGE = (self.DHRITI_CONFIG && self.DHRITI_CONFIG.bridgeUrl) || "http://127.0.0.1:7311";
  const $ = (id) => document.getElementById(id);
  if (!$("tester-card") || !(self.chrome && chrome.runtime && chrome.runtime.id)) {
    const card = $("tester-card");
    if (card) card.hidden = true;          // opened as a plain web page: no extension APIs
    return;
  }

  // Offline fallback registry (names + supported levels). The live one comes from the daemon.
  const FALLBACK = [
    ["site_blocking", "Site blocking", ["off", "watch", "on", "always"]],
    ["images_exile", "Google Images exile", ["off", "watch", "on"]],
    ["adult_query_filter", "Adult query filter (word list)", ["off", "watch", "on"]],
    ["surface_suppression", "Feed & recommendation hiding", ["off", "watch", "on", "always"]],
    ["search_escape", "Search escape", ["off", "watch", "on"]],
    ["checklist_overlay", "Checklist overlay", ["off", "on"]],
    ["close_blocked_tabs", "Close open blocked tabs", ["off", "watch", "on"]],
    ["incognito_close", "Close private windows", ["off", "watch", "on", "always"]],
    ["chat_guard", "AI-chat watcher", ["off", "watch", "on"]],
    ["adult_intent", "Search intent check (model)", ["off", "watch", "on"]],
    ["block_list", "Your block list (sites)", ["off", "watch", "on"]],
    ["page_check", "Page check after you land", ["off", "watch", "on"]],
    ["image_blur", "Explicit image blur", ["off", "watch", "on"]],
    ["youtube_rabbit_hole", "YouTube rabbit-hole counter", ["off", "watch", "on"]],
    ["focus_search", "Search drift (focus)", ["off", "watch", "on"]],
    ["llm_judge", "LLM second opinion", ["off", "on"]],
  ].map(([id, name, levels]) => ({ id, name, levels }));
  const DEFAULTS = { site_blocking: "watch", images_exile: "on", adult_query_filter: "watch",
    surface_suppression: "watch", search_escape: "watch", checklist_overlay: "on",
    close_blocked_tabs: "off", incognito_close: "off", chat_guard: "watch", image_search_block: "on", adult_intent: "watch", block_list: "on", page_check: "on", image_blur: "on", youtube_rabbit_hole: "watch", focus_search: "watch", llm_judge: "on" };
  const LEVELS = ["off", "watch", "on", "always"];

  let registry = FALLBACK;
  let features = Object.assign({}, DEFAULTS);
  let tabUrl = "";
  let tabHost = "";

  function relevantFor(host) {
    if (/(^|\.)google\.[a-z.]+$/.test(host)) return ["images_exile", "adult_query_filter", "search_escape", "surface_suppression"];
    if (/(^|\.)youtube\.com$/.test(host)) return ["surface_suppression", "search_escape", "site_blocking"];
    if (/(chatgpt\.com|openai\.com|claude\.ai|gemini\.google\.com|deepseek\.com)$/.test(host)) return ["chat_guard", "surface_suppression", "site_blocking"];
    if (/(reddit\.com|x\.com|twitter\.com)$/.test(host)) return ["surface_suppression", "site_blocking"];
    return ["site_blocking", "checklist_overlay"];
  }

  function row(f) {
    const r = document.createElement("div");
    r.className = "tester-row";
    const name = document.createElement("span");
    name.className = "tname";
    name.textContent = f.name;
    name.title = f.what || f.name;
    const seg = document.createElement("div");
    seg.className = "tseg";
    seg.setAttribute("role", "radiogroup");
    seg.setAttribute("aria-label", f.name);
    for (const lv of LEVELS) {
      const supported = f.levels.includes(lv);
      if (!supported && lv === "always") continue;
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = lv;
      b.dataset.level = lv;
      b.setAttribute("role", "radio");
      b.setAttribute("aria-checked", String(features[f.id] === lv));
      b.disabled = !supported || f.available === false;
      if (f.level_help && f.level_help[lv]) b.title = f.level_help[lv];
      b.addEventListener("click", () => setLevel(f.id, lv));
      seg.appendChild(b);
    }
    r.append(name, seg);
    return r;
  }

  function render() {
    const here = relevantFor(tabHost);
    const ctx = $("tester-context");
    ctx.textContent = tabHost ? "On " + tabHost + ":" : "This page:";
    const hereBox = $("tester-switches-here");
    hereBox.replaceChildren(...registry.filter((f) => here.includes(f.id)).map(row));
    $("tester-switches-all").replaceChildren(...registry.filter((f) => !here.includes(f.id)).map(row));
    const sel = $("tester-note-feature");
    const keep = sel.value;
    sel.replaceChildren(...[{ id: "general", name: "general" }, { id: "popup", name: "this popup" }]
      .concat(registry).map((f) => {
        const o = document.createElement("option");
        o.value = f.id; o.textContent = "about: " + f.name;
        return o;
      }));
    sel.value = keep || here[0] || "general";
  }

  function flash(text) {
    $("tester-note-flash").textContent = text;
    setTimeout(() => { $("tester-note-flash").textContent = ""; }, 3500);
  }

  function setLevel(id, level) {
    features[id] = level;
    render();
    chrome.runtime.sendMessage({ type: "TESTER_SET", id, level }, (res) => {
      if (chrome.runtime.lastError) return;
      if (res && !res.savedToDaemon) flash("Applied here; daemon offline, it will not persist until the daemon is running.");
    });
  }

  function saveNote() {
    const text = $("tester-note-text").value.trim();
    if (!text) { $("tester-note-text").focus(); return; }
    chrome.runtime.sendMessage({
      type: "tester_note", text, kind: $("tester-note-kind").value,
      feature: $("tester-note-feature").value, url: tabUrl,
      context: { switches_here: Object.fromEntries(relevantFor(tabHost).map((id) => [id, features[id]])) },
    }, (res) => {
      if (chrome.runtime.lastError) { flash("Not saved: extension error."); return; }
      $("tester-note-text").value = "";
      flash(res && res.queued ? "Saved locally; sent when the daemon is back." : "Note saved.");
    });
  }

  async function load() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      tabUrl = (tab && tab.url) || "";
      tabHost = new URL(tabUrl).hostname.replace(/^www\./, "");
    } catch (_) { tabHost = ""; }
    const stored = await chrome.storage.local.get(["dhriti_tester", "dhriti_tester_registry"]);
    if (stored.dhriti_tester && stored.dhriti_tester.features) Object.assign(features, stored.dhriti_tester.features);
    if (Array.isArray(stored.dhriti_tester_registry)) registry = stored.dhriti_tester_registry;
    render();
    try {
      const res = await fetch(BRIDGE + "/api/tester/state", { cache: "no-store" });
      if (res.ok) {
        const st = await res.json();
        registry = st.registry;
        features = Object.assign({}, DEFAULTS, st.settings.features);
        chrome.storage.local.set({ dhriti_tester_registry: st.registry });
        render();
      }
    } catch (_) { $("tester-context").textContent += " (daemon offline: showing cached switches)"; }
  }

  $("tester-open").addEventListener("click", () => chrome.tabs.create({ url: BRIDGE + "/tester" }));
  $("tester-note-save").addEventListener("click", saveNote);
  $("tester-note-text").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.ctrlKey) saveNote(); });
  load();
})();
