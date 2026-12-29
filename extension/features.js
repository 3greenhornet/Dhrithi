/*
 * features.js: beta tester switches for content scripts.
 *
 * Loaded before every Dhriti content script (same isolated world), so
 * each script can ask `await self.__dhriti.level("images_exile")` before
 * acting. Levels: off | watch | on | always (see dhriti/tester.py).
 *
 * Settings come from the daemon via the service worker, cached in
 * chrome.storage.local["dhriti_tester"]. If the daemon has never been
 * reached, the DEFAULTS below apply (keep in sync with dhriti/tester.py;
 * tests/test_tester_kit.py checks it). A local pause (popup switch) or a
 * paused master turns every feature off, except the ones that only watch.
 */
(() => {
  "use strict";
  if (self.__dhriti) return;

  const DEFAULTS = {
    site_blocking: "watch",
    images_exile: "on",
    adult_query_filter: "watch",
    surface_suppression: "watch",
    search_escape: "watch",
    checklist_overlay: "on",
    close_blocked_tabs: "off",
    incognito_close: "off",
    chat_guard: "watch",
    image_search_block: "on",
    adult_intent: "watch",
    block_list: "on",
    page_check: "on",
    image_blur: "on",
    youtube_rabbit_hole: "watch",
    focus_search: "watch",
    llm_judge: "on",
    trail_links: "off",
    self_check: "on",
    evening_summary: "on",
    parked_return: "on",
    springboard: "on",
    guidance: "on",
    chat_record: "off",
    full_record: "off",
    record_private: "off",
    record_history: "off", observer: "on",
    mark_only: "off",
    screen_time: "on",
    pack_curious: "on",
    goal_return: "on",
    daily_new: "on",
    library_sort: "off",
    online_analysis: "off",
  };

  // Watching, not blocking: a pause leaves these running (dhriti/tester.py THROUGH_PAUSE).
  const THROUGH_PAUSE = ["checklist_overlay", "trail_links", "evening_summary", "parked_return", "springboard", "guidance", "chat_record", "full_record", "record_private", "observer", "screen_time", "pack_curious", "goal_return", "daily_new", "library_sort"];

  const MARKED = ["adult_intent", "page_check"];
  const SEEN = ["site_blocking", "image_blur", "incognito_close", "close_blocked_tabs", "adult_query_filter"];
  const CALM = ["images_exile", "surface_suppression", "search_escape", "youtube_rabbit_hole", "focus_search", "chat_guard"];

  let snapshot = null;
  const listeners = new Set();
  const watchedOnce = new Set();

  function compute(stored) {
    const t = stored.dhriti_tester || {};
    const stopped = stored.dhriti_stopped === true;
    const paused = !!stored.dhriti_paused || t.master === "paused";
    const features = Object.assign({}, DEFAULTS, t.features || {});
    return { stopped, paused, features };
  }

  function removeAllDhritiPopups() {
    for (const id of ["dhriti-focus-bar", "dhriti-overlay-host", "dhriti-watch-tags", "dhriti-butler-toast"]) {
      try { const el = document.getElementById(id); if (el) el.remove(); } catch (_) {}
    }
  }

  async function load() {
    try {
      const stored = await chrome.storage.local.get(["dhriti_tester", "dhriti_paused", "dhriti_stopped"]);
      snapshot = compute(stored);
      if (snapshot.stopped) removeAllDhritiPopups();
    } catch (_) {
      snapshot = { stopped: false, paused: false, features: Object.assign({}, DEFAULTS) };
    }
    return snapshot;
  }

  try {
    chrome.storage.onChanged.addListener((changes, area) => {
      if (area !== "local" || !(changes.dhriti_tester || changes.dhriti_paused || changes.dhriti_stopped)) return;
      const before = snapshot;
      load().then((now) => {
        if (now.stopped) removeAllDhritiPopups();
        for (const cb of listeners) {
          try { cb(now, before); } catch (_) { /* one listener failing must not stop others */ }
        }
      });
    });
  } catch (_) { /* storage API missing: defaults only */ }

  // Small, unobtrusive notice for watch mode. Deduped per page and message.
  function showWatchTag(text) {
    try {
      let box = document.getElementById("dhriti-watch-tags");
      if (!box) {
        box = document.createElement("div");
        box.id = "dhriti-watch-tags";
        box.style.cssText = "position:fixed;left:12px;bottom:64px;z-index:2147483646;" +
          "display:flex;flex-direction:column;gap:6px;max-width:360px;pointer-events:none;" +
          "font:12px/1.4 system-ui,sans-serif";
        (document.body || document.documentElement).appendChild(box);
      }
      const tag = document.createElement("div");
      tag.style.cssText = "background:#1d1405;color:#f3c77a;border:1px dashed #e6a23c;" +
        "border-radius:8px;padding:6px 10px;box-shadow:0 4px 14px rgba(0,0,0,.35);" +
        "transition:opacity .4s";
      tag.textContent = "Dhriti watch · " + text;
      box.appendChild(tag);
      setTimeout(() => { tag.style.opacity = "0"; }, 6000);
      setTimeout(() => { tag.remove(); }, 6600);
    } catch (_) { /* page refused DOM changes */ }
  }

  self.__dhriti = {
    DEFAULTS,
    WATCH_OUTLINE: "outline:2px dashed #e6a23c !important;outline-offset:2px !important;",

    /** Effective level of one feature for this page right now. */
    async level(id) {
      const s = snapshot || await load();
      if (s.stopped) return "off";
      const mark = s.features.mark_only === "on" && s.features[id] !== "off";       // testing mode: same lists in background.js
      if (mark && MARKED.includes(id)) return "on";
      if (mark && SEEN.includes(id)) return "watch";
      if (s.paused && !THROUGH_PAUSE.includes(id)) return "off";
      if (mark && CALM.includes(id)) return "watch";
      return s.features[id] || DEFAULTS[id] || "off";
    },

    /** Is Dhriti completely stopped? */
    async stopped() { return !!(snapshot || await load()).stopped; },

    /** Is Dhriti paused? The operator's own list still holds then; guesses do not. */
    async paused() { const s = snapshot || await load(); return s.paused || s.stopped; },

    /** cb(newSnapshot, oldSnapshot) whenever the switches change. */
    onChange(cb) { listeners.add(cb); },

    /** Record (once per page) what a watch-mode feature would have done. */
    watch(feature, what, opts = {}) {
      if (snapshot && snapshot.stopped) return;
      const key = feature + "|" + what;
      if (watchedOnce.has(key)) return;
      watchedOnce.add(key);
      if (opts.tag !== false) showWatchTag(what);
      try {
        chrome.runtime.sendMessage({ type: "tester_watch", feature, what, url: location.href },
          () => void chrome.runtime.lastError);
      } catch (_) { /* extension reloaded; nothing to report to */ }
    },
  };
  load();
})();
