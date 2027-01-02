/**
 * Dhriti Wall — MV3 service worker.
 *
 * Behaviour (Wall Principle — PDF section 2.4):
 *   - Fetches the policy from the local daemon bridge on an alarm.
 *   - Applies declarativeNetRequest redirect rules for blocked domains.
 *   - Redirected navigations land on blocked.html, which shows ONLY the
 *     user's own contract line. No reasons, no copy, no engagement.
 *   - Posts navigation events to the daemon (observation, not judgement).
 *   - No badge text, no notifications, no sounds, nothing to argue with.
 *
 * Fail-safe design:
 *   - No cached policy -> dormant (fail-open outside enforcement).
 *   - Cached policy not expired + enforce=true -> keep enforcing even
 *     if the daemon is unreachable (fail-closed during the window).
 *   - Cached policy EXPIRED -> stop enforcing (a dead daemon can never
 *     lock the browser forever). The TTL is chosen by the daemon.
 *   - Queued events are capped; a dead daemon must not eat memory.
 */

importScripts("config.js");
importScripts("chatguard_background.js");
importScripts("background-images.js");

const RULE_OFFSET = 10000;      // our dynamic rule ids start here
const MAX_RULES = 500;          // DNR dynamic rule cap safety
const QUEUE_KEY = "eventQueue";
const MAX_QUEUE = 200;
const POLICY_KEY = "cachedPolicy";

let currentRuleIds = [];

// ---------------------------------------------------------------------------
// Beta tester kit (dhriti/tester.py): per-feature levels off|watch|on|always.
// Synced from the daemon, cached so behaviour is stable while it is down.
// ---------------------------------------------------------------------------
const TESTER_KEY = "dhriti_tester";
const TESTER_DEFAULTS = {
  site_blocking: "watch", images_exile: "on", adult_query_filter: "watch",
  surface_suppression: "watch", search_escape: "watch", checklist_overlay: "on",
  close_blocked_tabs: "off", incognito_close: "off", chat_guard: "watch", image_search_block: "on", adult_intent: "watch", block_list: "on", page_check: "on", image_blur: "on", youtube_rabbit_hole: "watch", focus_search: "watch", llm_judge: "on", trail_links: "off", self_check: "on", evening_summary: "on", parked_return: "on", springboard: "on", guidance: "on", chat_record: "off", full_record: "off", record_private: "off", record_history: "off", observer: "on", mark_only: "off", screen_time: "on", pack_curious: "on", goal_return: "on", daily_new: "on", library_sort: "off", online_analysis: "off",
};
// Watching, not blocking: a pause leaves these running (dhriti/tester.py THROUGH_PAUSE).
const THROUGH_PAUSE = ["checklist_overlay", "trail_links", "evening_summary", "parked_return", "springboard", "guidance", "chat_record", "full_record", "record_private", "observer", "screen_time", "pack_curious", "goal_return", "daily_new", "library_sort"];
const NEVER_BLOCK_FALLBACK = ["chatgpt.com", "chat.openai.com", "claude.ai",
  "gemini.google.com", "chat.deepseek.com", "127.0.0.1", "localhost"];

// Testing mode (mark_only): nothing stops, hides, closes or covers anything. Same three lists in features.js.
const MARKED = ["adult_intent", "page_check"];        // run as usual, wallTab() marks
const SEEN = ["site_blocking", "image_blur", "incognito_close", "close_blocked_tabs", "adult_query_filter"];      // watch only, also while paused
const CALM = ["images_exile", "surface_suppression", "search_escape", "youtube_rabbit_hole", "focus_search", "chat_guard"];     // watch only, off while paused
async function getTester() {
  const stored = await chrome.storage.local.get([TESTER_KEY, "dhriti_paused"]);
  const t = stored[TESTER_KEY] || {};
  const features = Object.assign({}, TESTER_DEFAULTS, t.features || {}), mark = features.mark_only === "on";
  return {
    mark,       // testing mode: the checks run, also while paused, and wallTab() marks instead of walling
    paused: !mark && (!!stored.dhriti_paused || t.master === "paused"),
    resting: !!stored.dhriti_paused || t.master === "paused",
    features,
    blocklist: Array.isArray(t.effective_blocklist) ? t.effective_blocklist : [],
    never: Array.isArray(t.never) ? t.never : NEVER_BLOCK_FALLBACK,
  };
}

function levelOf(t, id) {
  if (t.mark && (MARKED.includes(id) || SEEN.includes(id))) return t.features[id] === "off" ? "off" : MARKED.includes(id) ? "on" : "watch";
  if ((t.resting || t.paused) && !THROUGH_PAUSE.includes(id)) return "off";
  if (t.mark && CALM.includes(id) && t.features[id] !== "off") return "watch";
  return t.features[id] || TESTER_DEFAULTS[id] || "off";
}

// The locked switches (image search, your block list) ignore the pause: only the
// typing lock on the tester page turns them off.
const lockedOn = (t, id) => (t.features[id] || TESTER_DEFAULTS[id]) === "on";
const stops = (t, id) => lockedOn(t, id) && !t.mark;       // for the browser's own rules, which cannot mark

function hostIn(host, list) {
  host = (host || "").toLowerCase().replace(/^www\./, "");
  return list.some((d) => host === d || host.endsWith("." + d));
}

async function refreshTester() {
  const cfg = self.DHRITI_CONFIG || {};
  const base = cfg.bridgeUrl || "http://127.0.0.1:7311";
  try {
    const res = await fetch(base + "/api/tester/state", { cache: "no-store" });
    if (!res.ok) throw new Error("status " + res.status);
    const st = await res.json();
    await chrome.storage.local.set({ [TESTER_KEY]: {
      master: st.settings.master,
      features: st.settings.features,
      effective_blocklist: st.effective_blocklist,
      never: st.settings.blocklist.never,
      synced_at: new Date().toISOString(),
    }, dhriti_paused: st.settings.master === "paused" });   // daemon reachable: it is the one truth for pause
  } catch (_) { /* daemon down: keep the cached switches */ }
  try {
    const incognito = await new Promise((r) => chrome.extension.isAllowedIncognitoAccess(r));
    const { dhriti_paused } = await chrome.storage.local.get("dhriti_paused");
    await fetch(base + "/api/tester/ext_status", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version: chrome.runtime.getManifest().version,
        incognito_allowed: !!incognito, synced_at: new Date().toISOString(),
        browser: navigator.userAgent.includes("Brave") ? "brave" : "chromium",
        paused_locally: !!dhriti_paused }),
    });
  } catch (_) { /* best effort */ }
}

// A picture as the browser itself loads it, made small: for sites that refuse Dhriti's own download.
async function pictureData(url) {
  try {
    const r = await fetch(url, { credentials: "include", cache: "force-cache", signal: AbortSignal.timeout(8000) });
    if (!r.ok) return "";
    const b = await r.blob();
    if (/svg/.test(b.type)) return "data:image/svg+xml,";      // a drawing: counted as skipped
    const bmp = await createImageBitmap(b), k = Math.min(1, 448 / Math.max(bmp.width, bmp.height));
    const c = new OffscreenCanvas(Math.max(1, Math.round(bmp.width * k)), Math.max(1, Math.round(bmp.height * k)));
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height); bmp.close();
    const bytes = new Uint8Array(await (await c.convertToBlob({ type: "image/jpeg", quality: 0.85 })).arrayBuffer());
    let s = ""; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192));
    return "data:image/jpeg;base64," + btoa(s);
  } catch (_) { return ""; }
}

// Watch-mode observations: batched, deduped, posted to the tester log.
let watchQueue = [];
let watchTimer = null;
const watchSeen = new Map();   // key -> last ts (ms)
function queueWatch(feature, what, url) {
  const key = feature + "|" + what + "|" + (url || "").slice(0, 120);
  const now = Date.now();
  if (watchSeen.has(key) && now - watchSeen.get(key) < 60000) return;
  watchSeen.set(key, now);
  watchQueue.push({ feature, what, url });
  if (watchTimer) return;
  watchTimer = setTimeout(async () => {
    const rows = watchQueue.splice(0, 100);
    watchTimer = null;
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    try {
      await fetch(base + "/api/tester/watch", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ rows }) });
    } catch (_) { /* daemon down: watch rows are best effort */ }
  }, 1500);
}

async function showWatchToast(tabId, text) {
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      func: (t) => {
        const tag = document.createElement("div");
        tag.style.cssText = "position:fixed;left:12px;bottom:64px;z-index:2147483646;" +
          "background:#1d1405;color:#f3c77a;border:1px dashed #e6a23c;border-radius:8px;" +
          "padding:6px 10px;font:12px/1.4 system-ui,sans-serif;pointer-events:none;" +
          "box-shadow:0 4px 14px rgba(0,0,0,.35);transition:opacity .4s";
        tag.textContent = "Dhriti watch · " + t;
        (document.body || document.documentElement).appendChild(tag);
        setTimeout(() => { tag.style.opacity = "0"; }, 6000);
        setTimeout(() => tag.remove(), 6600);
      },
      args: [text],
    });
  } catch (_) { /* chrome:// pages and the like refuse scripts */ }
}

async function getActivePolicy() {
  const stored = await chrome.storage.local.get(POLICY_KEY);
  return stored[POLICY_KEY] || null;
}

/** Domains the wall should block right now, given the switches. */
async function domainsToBlock(policy) {
  const t = await getTester();
  const lvl = levelOf(t, "site_blocking");
  let domains = [];
  const contract = (policy && policy.enforce && Array.isArray(policy.blocked_domains))
    ? policy.blocked_domains : [];
  if (lvl === "on") domains = policy && policy.enforce ? contract.concat(t.blocklist) : [];
  else if (lvl === "always") domains = contract.concat(t.blocklist);
  domains = [...new Set(domains)].filter((d) => !hostIn(d, t.never));
  return { level: lvl, domains, tester: t, contract };
}

async function getEffectiveToken() {
  const cfg = self.DHRITI_CONFIG || {};
  try {
    const stored = await chrome.storage.local.get("token");
    if (stored && stored.token) return stored.token;
  } catch (e) { }
  return (cfg.bridgeToken && cfg.bridgeToken !== "PASTE_BRIDGE_TOKEN_HERE") ? cfg.bridgeToken : "";
}

async function fetchPolicy() {
  try {
    const { dhriti_paused } = await chrome.storage.local.get("dhriti_paused");
    if (dhriti_paused) {
      return { enforce: false, reason: "paused by operator", mode: "dormant" };
    }
  } catch (_) {}
  const cfg = self.DHRITI_CONFIG;
  const token = await getEffectiveToken();
  try {
    const resp = await fetch(cfg.bridgeUrl + "/policy", {
      headers: { "X-Dhriti-Token": token },
      cache: "no-store",
    });
    if (!resp.ok) throw new Error("status " + resp.status);
    const policy = await resp.json();
    await chrome.storage.local.set({ [POLICY_KEY]: policy });
    return policy;
  } catch (err) {
    // Bridge unreachable: fall back to the cached policy if still valid.
    const stored = await chrome.storage.local.get(POLICY_KEY);
    const cached = stored[POLICY_KEY];
    if (cached && cached.expires_at && new Date(cached.expires_at) > new Date()) {
      return cached; // fail-closed inside the TTL window
    }
    return { enforce: false, reason: "bridge unreachable and cache expired" };
  }
}

function ruleFor(domain, idx) {
  // Redirect main-frame navigations to the wall page. Sub-resources are
  // blocked outright so the page cannot half-load around the wall.
  const escaped = domain.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return [
    {
      id: RULE_OFFSET + idx * 2,
      priority: 1,
      action: {
        type: "redirect",
        // \0 = the whole matched URL, so the wall can name what it blocked
        redirect: { regexSubstitution: chrome.runtime.getURL("blocked.html") + "?f=site_blocking&src=sealed_plan&r=" + encodeURIComponent("active plan · this domain is included in its site restriction") + "&u=\\0" },
      },
      condition: {
        regexFilter: "^https?://([a-z0-9-]+\\.)*" + escaped + "(:[0-9]+)?([/?#].*)?$",
        resourceTypes: ["main_frame"],
      },
    },
    {
      id: RULE_OFFSET + idx * 2 + 1,
      priority: 1,
      action: { type: "block" },
      condition: {
        urlFilter: "||" + domain + "^",
        resourceTypes: [
          "sub_frame", "script", "image", "stylesheet", "media",
          "xmlhttprequest", "other",
        ],
      },
    },
  ];
}

async function applyPolicy(policy) {
  const wanted = [];
  const { domains } = await domainsToBlock(policy);
  // Honor the active research pass: temporarily allowed sources are
  // excluded from blocking (bounded allowance, dossier 6.4).
  const researchSources = (policy && policy.research_sources) || [];
  const isResearchSource = (domain) =>
    researchSources.some((s) => domain === s || domain.endsWith("." + s));
  for (const domain of domains.slice(0, MAX_RULES)) {
    if (isResearchSource(domain)) continue;
    wanted.push(...ruleFor(domain, wanted.length / 2 | 0));
  }
  // Dynamic DNR rules PERSIST across service-worker restarts and browser
  // restarts, but `currentRuleIds` is in-memory and resets to [] every time
  // MV3 recycles the worker. Removing only `currentRuleIds` left stale
  // redirect rules alive after "off" (the white wall on chat sites).
  // Always remove every rule we actually own, as read from Chrome itself.
  let owned = [];
  try {
    const existing = await chrome.declarativeNetRequest.getDynamicRules();
    owned = existing.map((r) => r.id)
      .filter((id) => id >= RULE_OFFSET && id < RULE_OFFSET + MAX_RULES * 2 + 2);
  } catch (_) {
    owned = currentRuleIds;
  }
  const options = { removeRuleIds: owned, addRules: wanted };
  await chrome.declarativeNetRequest.updateDynamicRules(options);
  currentRuleIds = wanted.map((r) => r.id);
}

async function postEvent(url, title, tabId, meta) {
  const cfg = self.DHRITI_CONFIG;
  const stored = await chrome.storage.local.get(QUEUE_KEY);
  const queue = stored[QUEUE_KEY] || [];
  const eid = (typeof crypto !== "undefined" && crypto.randomUUID)
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  queue.push({
    event_id: eid,
    url, title, tabId, ts: new Date().toISOString(),
    ext_version: chrome.runtime.getManifest().version,
    ...(meta && typeof meta === "object" ? meta : {}),
  });
  // cap the queue: a dead daemon must not grow memory forever
  const trimmed = queue.slice(-MAX_QUEUE);
  const token = await getEffectiveToken();
  try {
    const resp = await fetch(cfg.bridgeUrl + "/events", {
      method: "POST",
      headers: {
        "X-Dhriti-Token": token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ events: trimmed }),
    });
    if (!resp.ok) throw new Error("status " + resp.status);
    let data = null;
    try { data = await resp.json(); } catch (_) { data = null; }
    if (data && Array.isArray(data.acked) && data.acked.length > 0) {
      const ackSet = new Set(data.acked.map(String));
      const remaining = trimmed.filter((e) => !e.event_id || !ackSet.has(String(e.event_id)));
      await chrome.storage.local.set({ [QUEUE_KEY]: remaining });
    } else if (data && Array.isArray(data.acked) && trimmed.length > 0) {
      // Server explicitly returned an empty ack list — keep events queued so nothing is lost
      await chrome.storage.local.set({ [QUEUE_KEY]: trimmed });
    } else {
      await chrome.storage.local.set({ [QUEUE_KEY]: [] });
    }
  } catch (err) {
    await chrome.storage.local.set({ [QUEUE_KEY]: trimmed });
  }
}

async function postTypedEvent(event) {
  /** Typed events keep their type: surface_suppressed reaches the
   * ledger as itself (D-024), not as a generic navigation. */
  const cfg = self.DHRITI_CONFIG;
  const token = await getEffectiveToken();
  try {
    await fetch(cfg.bridgeUrl + "/events", {
      method: "POST",
      headers: {
        "X-Dhriti-Token": token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        events: [{
          type: event.type,
          url: "https://" + (event.site || "") + "/",
          title: "",
          tabId: -1,
          ts: event.ts || new Date().toISOString(),
          ext_version: chrome.runtime.getManifest().version,
          rule: event.rule || "",
        }],
      }),
    });
  } catch (err) {
    /* typed events are best-effort; the queue is for navigation */
  }
}

let lastEnforce = null;

async function notifyContentScripts(enforce) {
  /** Tell loaded pages the wall flipped (arming or release) so
   * suppression follows the window without a page reload. */
  if (lastEnforce === enforce) return;
  lastEnforce = enforce;
  try {
    const tabs = await chrome.tabs.query({});
    for (const tab of tabs) {
      chrome.tabs.sendMessage(tab.id, {
        type: "enforcement_changed", enforce,
      }, () => void chrome.runtime.lastError);
    }
  } catch (e) { /* no tabs to tell */ }
}

async function closeBlockedTabs(policy) {
  /** Plan Part 4 §1.6 ARMING check 5 (open blocked tabs): when the wall
   * arms, tabs already sitting on blocked domains are closed — the
   * backend can, so it does. Counted, not hidden. */
  const t = await getTester();
  const lvl = levelOf(t, "close_blocked_tabs");
  if (lvl === "off") return;
  const { domains } = await domainsToBlock(policy);
  if (!domains.length) return;
  if (lvl === "watch") {
    for (const domain of domains.slice(0, 100)) {
      try {
        const tabs = await chrome.tabs.query({ url: [`*://*.${domain}/*`, `*://${domain}/*`] });
        for (const tab of tabs) queueWatch("close_blocked_tabs", "would close this tab", tab.url);
      } catch (_) { /* skip */ }
    }
    return;
  }
  let closed = 0;
  for (const domain of domains.slice(0, 100)) {
    try {
      const tabs = await chrome.tabs.query({
        url: [`*://*.${domain}/*`, `*://${domain}/*`],
      });
      for (const tab of tabs) {
        await chrome.tabs.remove(tab.id);
        closed += 1;
      }
    } catch (e) { /* pattern or permission trouble: skip this domain */ }
  }
  if (closed > 0) {
    await postTypedEvent({
      type: "blocked_tabs_closed", site: "arming", rule: String(closed),
    });
  }
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg && msg.type === "DAEMON_CALL" && (["/api/youtube/hop", "/api/intent/label", "/api/timer/state", "/api/butler/pulse", "/api/goals/rollover_action"].includes(msg.path) || /^\/api\/(focus\/[a-z_]+|screen\/resumed?)$/.test(msg.path || ""))) {
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      try {
        const came_from = msg.path === "/api/focus/trail_add" && sender.tab ? clickedFrom(sender.tab.url) : "";
        const body = { ...(msg.body || {}), ...(came_from ? { came_from } : {}), ...(msg.path === "/api/focus/trail_add" && sender.tab ? { url: sender.tab.url } : {}), private: !!(sender.tab && sender.tab.incognito) };   // private windows leave no stored trail
        const r = await fetch(base + msg.path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        const d = await r.json().catch(() => ({}));
        if (msg.path === "/api/focus/trail_add" && d.entry && sender.tab) { setTabEntry(sender.tab.id, d.entry.id); await rememberPlace(d.entry.id, sender.tab.url); }
        sendResponse(r.ok ? d : { ok: false, error: daemonError(d.error, r.status) });
      } catch (_) { sendResponse({ ok: false, error: "daemon unreachable" }); }
    })();
    return true;
  }
  if (msg && msg.type === "RECORD_SEEN" && sender.tab) {        // the full record (dhriti/record.py): this laptop only
    focusPost("/api/record/seen", { ...(msg.body || {}), private: !!sender.tab.incognito }).then(sendResponse);
    return true;
  }
  if (msg && msg.type === "RECORD_PAGE" && sender.tab) {        // what the page says about itself, kept with the step that opened it
    const u = String(msg.url || ""), bare = (x) => String(x || "").replace(/#.*$/, "");
    moveLock = moveLock.then(async () => {
      const { dhriti_where: where = {} } = await chrome.storage.session.get("dhriti_where"), now = where[sender.tab.id] || {}, w = [now, now.before].find((x) => x && x.id && bare(x.url) === bare(u));      // a page left quickly speaks after the next one has opened
      if (w && await recording(!!sender.tab.incognito)) await keepTyped({ move: true, id: w.id, url: w.url, title: msg.stay ? "" : String(msg.title || ""), detail: msg.detail, private: !!sender.tab.incognito, browser: BROWSER });
    }).catch(() => {});
    sendResponse({ ok: true });
    return false;
  }
  if (msg && msg.type === "RECORD_TYPED" && sender.tab) {       // the raw log: never dropped, it waits here until the daemon has it
    if (msg.body && msg.body.move) {
      if (/^https?:/.test(sender.tab.url || "")) step(sender.tab.id, () => ({ how: msg.body.how === "copied" ? "copied" : "clicked", at: msg.body.at, label: msg.body.label, detail: msg.body.detail, url: msg.body.url || "", came: sender.tab.url }));
      sendResponse({ ok: true });
      return false;
    }
    keepTyped({ ...(msg.body || {}), ...(msg.body && msg.body.text && !/^https?:/.test(msg.body.url || "") ? { url: sender.tab.url || "" } : {}), private: !!sender.tab.incognito, browser: BROWSER }).then(() => sendResponse({ ok: true }));
    return true;
  }
  if (msg && (msg.type === "CHAT_CHECK" || msg.type === "CHAT_LABEL")) {
    if (sender.tab && sender.tab.incognito) { sendResponse({ ok: false, error: "private window" }); return false; }      // no log of it
    // chat watcher: page -> daemon (loopback). Never blocks anything.
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      const path = msg.type === "CHAT_CHECK" ? "/api/chat/check" : "/api/chat/label";
      try {
        const r = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(msg.body || {}) });
        const d = await r.json().catch(() => ({}));
        sendResponse(r.ok ? d : { ok: false, error: d.error || `HTTP ${r.status}` });
      } catch (e) { sendResponse({ ok: false, error: "daemon unreachable" }); }
    })();
    return true;
  }
  if (msg && msg.type === "TESTER_SYNC_NOW") {
    syncAndApply().then(() => sendResponse({ ok: true })).catch(() => sendResponse({ ok: false }));
    return true;
  }
  if (msg && msg.type === "SET_ICON") {
    applyDhritiIcon(msg.logo, msg.color).then((ok) => sendResponse({ ok })).catch(() => sendResponse({ ok: false }));
    return true;
  }
  if (msg && msg.type === "STOP_ALL") {
    (async () => {
      try {
        const r = await stopAllExtensionBlocking();
        try { chrome.alarms.clear("dhriti_audio_bell"); } catch (_) {}
        try { await audioPlay("stop"); } catch (_) {}
        sendResponse(r);
      } catch (e) { sendResponse({ ok: false, error: String(e) }); }
    })();
    return true;
  }
  if (msg && msg.type === "DH_AUDIO") {
    (async () => {
      try {
        if (msg.cmd === "noise") {
          if (msg.value) {
            await audioPlay("noise", msg.value, msg.vol);
            if (msg.end) chrome.alarms.create("dhriti_audio_bell", { when: msg.end });
            else chrome.alarms.clear("dhriti_audio_bell");
          } else {
            chrome.alarms.clear("dhriti_audio_bell");
            await audioPlay("stop");
          }
          sendResponse({ ok: true });
        } else if (msg.cmd === "bell") {
          if (msg.value) { try { await chrome.storage.local.set({ [AUDIO_BELL_KEY]: msg.value }); } catch (_) {} }
          sendResponse(await audioPlay("bell", msg.value || "singing_bowl", undefined, msg.why || "test"));
        } else if (msg.cmd === "vol") {
          sendResponse(await audioPlay("vol", null, msg.vol));
        } else if (msg.cmd === "stop") {
          chrome.alarms.clear("dhriti_audio_bell");
          sendResponse(await audioPlay("stop"));
        } else {
          sendResponse({ ok: false });
        }
      } catch (e) { sendResponse({ ok: false, error: e.message }); }
    })();
    return true;
  }
  if (msg && msg.type === "DH_AUDIO_MUTE") {
    (async () => {
      try {
        await chrome.storage.local.set({ [AUDIO_MUTE_KEY]: !!msg.on });
        if (msg.on) { lastEndBell = 0; await audioPlay("stop"); }
      } catch (_) {}
      sendResponse({ ok: true, on: !!msg.on });
    })();
    return true;
  }
  if (msg && msg.type === "DH_AUDIO_STATE") {
    (async () => { sendResponse({ ok: true, mute: await audioMuted() }); })();
    return true;
  }
  if (msg && msg.type === "RESUME_ALL") {
    resumeDhritiBlocking().then((r) => sendResponse(r)).catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true;
  }
  if (msg && msg.type === "tester_watch") {
    const priv = !!(sender.tab && sender.tab.incognito);     // a private window's sites go into no log
    queueWatch(msg.feature || "general", priv ? "in a private window" : msg.what || "", priv ? "" : msg.url || (sender.tab && sender.tab.url) || "");
    sendResponse({ ok: true });
    return false;
  }
  if (msg && msg.type === "IMG_CHECK" && sender.tab) {
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      try {
        const host = sender.tab.incognito ? "" : msg.host || "";
        const post = async (path, body) => (await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();
        const d = await post("/api/intent/images", { urls: msg.urls || [], host, level: msg.level || "", last: !!msg.last });
        // a site that refuses Dhriti's own download: use the copy the browser may load
        if (d.ok && (d.again || []).length) {
          const own = await Promise.all(d.again.map((i) => pictureData(msg.urls[i])));
          const have = d.again.map((i, k) => ({ i, data: own[k] })).filter((x) => x.data);
          if (have.length < d.again.length) await post("/api/intent/image_failed", { n: d.again.length - have.length });
          for (let k = 0; k < have.length; k += 4) {
            const part = have.slice(k, k + 4), e = await post("/api/intent/images", { urls: part.map((x) => x.data), host, level: msg.level || "", second: true, last: true });
            for (const x of e.results || []) { const at = d.results.find((y) => y.i === part[x.i].i); if (at) at.score = x.score; }
          }
        }
        if (d.ok && msg.level === "watch" && (d.results || []).some((x) => (x.score || 0) >= d.blur_at))
          queueWatch("image_blur", host ? `would blur explicit images on ${host}` : "would blur explicit images", host);
        sendResponse(d);
      } catch (_) { sendResponse({ ok: false }); }
    })();
    return true;
  }
  if (msg && msg.type === "IMG_MARK" && sender.tab) {
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      try {
        const r = await fetch(base + "/api/intent/image_mark", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: msg.url, bad: !!msg.bad, data: await pictureData(msg.url) }) });
        const d = await r.json();
        sendResponse(r.ok ? d : { ok: false, error: daemonError(d.error, r.status) });
      } catch (_) { sendResponse({ ok: false, error: "Dhriti's background program is not running" }); }
    })();
    return true;
  }
  if (msg && msg.type === "IMG_PAGE_BAD" && sender.tab) {
    (async () => {
      let h = "";
      try { h = new URL(msg.url).hostname.replace(/^www\./, ""); } catch (_) {}
      if ((await getTester()).mark) { markTab(sender.tab.id, h, `image check · ${msg.count} explicit images on this page`, { o: msg.url }); return sendResponse({ ok: true }); }
      if (msg.level !== "on") { queueWatch("image_blur", `would wall ${h} (${msg.count} explicit images)`, h); return sendResponse({ ok: true }); }
      const { dhriti_ok_sites: fine = [] } = await chrome.storage.local.get("dhriti_ok_sites");   // opened from the wall before
      if (h && !GENERAL_SITES.test(h) && !hostIn(h, fine)) { await rememberBadSite(h); wallTab(sender.tab.id, h, `image check · ${msg.count} explicit images on this page`, { f: "image_blur", src: "model", o: msg.url }); }
      sendResponse({ ok: true });
    })();
    return true;
  }
  if (msg && msg.type === "WALL_REPORT") {
    // "Wrong block" on the wall (beta): remember it as fine and say where to go on to.
    // Opening never depends on the daemon; the note and the lesson are best effort.
    // Listed words and sites are not guesses, so those only leave a note.
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      const post = (p, b) => fetch(base + p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b), signal: AbortSignal.timeout(5000) }).then((r) => r.json()).catch(() => ({ ok: false }));
      const open = msg.src === "model" && /^https?:/.test(msg.open || "") ? msg.open : "";
      if (open) {
        if (msg.q) { okQueries.add(msg.q); blockedQueries.delete(msg.q); }
        else if (msg.f === "page_check" || msg.f === "image_blur") {
          let h = ""; try { h = new URL(open).hostname.replace(/^www\./, ""); } catch (_) {}
          const { dhriti_bad_sites: bad = [], dhriti_ok_sites: ok = [] } = await chrome.storage.local.get(["dhriti_bad_sites", "dhriti_ok_sites"]);
          await chrome.storage.local.set({ dhriti_bad_sites: bad.filter((d) => h !== d && !h.endsWith("." + d)), dhriti_ok_sites: [...new Set([...ok, h])].slice(-400) });
          await applyBadSiteRules();
        }
      }
      const taught = msg.cid && open ? !!(await post("/api/intent/label", { check_id: msg.cid, label: "ok" })).ok : false;
      const n = await post("/api/tester/notes", { text: "Wrong block (from the wall): " + msg.why, kind: "bug", feature: msg.f || "general",
        source: "wall", context: { reason: msg.r || "", taught, opened: !!open } });
      sendResponse({ ok: !!(n && n.ok), open });
    })();
    return true;
  }
  if (msg && msg.type === "GOOGLE_AI_CHECK" && sender.tab) {
    (async () => {
      const t = await getTester();
      const lvl = levelOf(t, "adult_intent");
      if (/prompt/.test(msg.kind || "") || (msg.q && msg.q !== (askedIn.get(sender.tab.id) || {}).q)) askedIn.set(sender.tab.id, { q: String(msg.q || msg.text || ""), at: Date.now() });
      if (t.paused && /prompt/.test(msg.kind || "")) {
        const hit = await listedHit(t, { text: String(msg.text || "") });
        if (hit) wallTab(sender.tab.id, "google ai", "Google AI check · " + hit, { f: "adult_intent", o: sender.tab.url || "", src: srcOf(hit) });
      }
      if (lvl === "off" || (!t.mark && await effectivePaused())) return sendResponse({ ok: false });
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      let res;
      try {
        const r = await fetch(base + "/api/intent/check", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: String(msg.text || ""), engine: String(msg.kind || "google-ai"), private: !!sender.tab.incognito, url: sender.tab.url || "" }) });
        res = await r.json();
        if (!r.ok) return sendResponse({ ok: false });
      } catch (_) { return sendResponse({ ok: false }); }
      if (res.verdict === "block") {
        if (lvl === "on") wallTab(sender.tab.id, "google ai", `Google AI check (${msg.kind || "ai"}) · ${res.reason}`,
          { f: "adult_intent", cid: res.check_id || "", o: sender.tab.url || "", src: srcOf(res.reason) });
        else queueWatch("adult_intent", "would wall google ai: " + res.reason, "google ai");
      }
      sendResponse({ ok: true, verdict: res.verdict });
    })();
    return true;
  }
  if (msg && msg.type === "PAGE_CHECK" && sender.tab) {
    pageCheck(sender.tab, msg).then(async (r) => sendResponse({ ...r, mark: (await getTester()).mark }), () => sendResponse({ ok: false }));
    return true;
  }
  if (msg && msg.type === "TESTER_SET" && (msg.id === "image_search_block" || msg.id === "block_list") && msg.level !== "on") {
    sendResponse({ ok: false, error: "locked: turn it off on the tester page (typing challenge)" });
    return false;
  }
  if (msg && msg.type === "TESTER_SET") {
    // popup -> daemon; the cache is updated at once so pages react even if the daemon is slow
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      const stored = await chrome.storage.local.get(TESTER_KEY);
      const cache = stored[TESTER_KEY] || { features: {} };
      if (msg.id === "master") cache.master = msg.level;
      else cache.features = Object.assign({}, cache.features, { [msg.id]: msg.level });
      await chrome.storage.local.set({ [TESTER_KEY]: cache });
      let ok = true;
      try {
        const path = msg.id === "master" ? "/api/tester/master" : "/api/tester/feature";
        const body = msg.id === "master" ? { master: msg.level, source: "popup" }
          : { id: msg.id, level: msg.level, source: "popup" };
        const r = await fetch(base + path, { method: "POST",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        ok = r.ok;
      } catch (_) { ok = false; }
      await syncAndApply().catch(() => {});
      sendResponse({ ok, savedToDaemon: ok });
    })();
    return true;
  }
  if (msg && msg.type === "tester_note") {
    (async () => {
      const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      const note = { text: msg.text, kind: msg.kind, feature: msg.feature, url: msg.url,
        context: msg.context || {}, source: "popup" };
      const { tester_note_queue = [] } = await chrome.storage.local.get("tester_note_queue");
      const pending = tester_note_queue.concat([note]);
      const left = [];
      for (const n of pending) {
        try {
          const r = await fetch(base + "/api/tester/notes", { method: "POST",
            headers: { "Content-Type": "application/json" }, body: JSON.stringify(n) });
          if (!r.ok) left.push(n);
        } catch (_) { left.push(n); }
      }
      await chrome.storage.local.set({ tester_note_queue: left });
      sendResponse({ ok: true, queued: left.length });
    })();
    return true;
  }
  if (msg && msg.type === "BRIDGE_REQ") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const url = (cfg.bridgeUrl || "http://127.0.0.1:7311") + (msg.endpoint || "");
      const stored = await chrome.storage.local.get("token");
      const tok = (stored && stored.token) || ((cfg.bridgeToken && cfg.bridgeToken !== "PASTE_BRIDGE_TOKEN_HERE") ? cfg.bridgeToken : "");
      try {
        const resp = await fetch(url, {
          method: msg.method || "GET",
          headers: {
            "Content-Type": "application/json",
            "X-Dhriti-Token": tok,
          },
          body: msg.body ? JSON.stringify(msg.body) : undefined,
        });
        if (!resp.ok) {
          sendResponse(null);
          return;
        }
        const data = await resp.json();
        sendResponse(data);
      } catch (e) {
        sendResponse(null);
      }
    })();
    return true; // async
  }
  if (msg && msg.type === "is_enforcing") {
    chrome.storage.local.get(POLICY_KEY).then((stored) => {
      const cached = stored[POLICY_KEY];
      sendResponse({ enforce: !!(cached && cached.enforce) });
    });
    return true; // async response
  }
  if (msg && msg.type === "TOGGLE_PAUSE") {
    (async () => {
      const next = !(await effectivePaused());
      await chrome.storage.local.set({ dhriti_paused: next });
      try {   // keep the cached tester copy in step so every surface agrees at once
        const s2 = await chrome.storage.local.get(TESTER_KEY);
        if (s2[TESTER_KEY]) await chrome.storage.local.set({ [TESTER_KEY]: { ...s2[TESTER_KEY], master: next ? "paused" : "on" } });
      } catch (_) {}
      try {
        const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
        fetch(base + "/api/tester/master", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ master: next ? "paused" : "on", source: "popup" }) }).catch(() => {});
      } catch (_) { /* the local pause already took effect */ }
      if (next) {
        try {
          const rules = await chrome.declarativeNetRequest.getDynamicRules();
          // the locked ones (image search, your list, its words) are never taken out, not even for a moment
          const ruleIds = rules.map(r => r.id).filter((id) => !(id >= 9000 && id < 9100) && !(id >= 9500 && id < 9900) && id < 20000);
          if (ruleIds.length) await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: ruleIds });
        } catch (_) {}
        applyImageRules().catch(() => {});   // the image block survives a pause
        applyListRules().catch(() => {});    // so does your block list (locked switch)
        // Do NOT broadcast guard_dormant on Pause: THROUGH_PAUSE features (pill, springboard, watching) stay alive.
        // guard_dormant is reserved for STOP_ALL / UNSEAL_ALL.
      } else {
        fetchPolicy().then(applyPolicy).catch(() => {});
        applyListRules().catch(() => {});
        applyBadSiteRules().catch(() => {});   // the pause took these out
      }
      sendResponse({ paused: next });
    })();
    return true;
  }
  if (msg && msg.type === "GET_PAUSE_STATE") {
    effectivePaused().then((paused) => sendResponse({ paused }));
    return true;
  }
  if (msg && msg.type === "UNSEAL_ALL") {
    chrome.tabs.query({}, (tabs) => {
      (tabs || []).forEach(t => {
        if (t.id) chrome.tabs.sendMessage(t.id, { type: "guard_dormant" }, () => void chrome.runtime.lastError);
      });
    });
    sendResponse({ ok: true });
    return false;
  }
  if (msg && msg.type === "KILL_DAEMON") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const url = (cfg.bridgeUrl || "http://127.0.0.1:7311") + "/api/daemon/stop";
      try {
        await fetch(url, { method: "POST" });
        sendResponse({ ok: true });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg && (msg.type === "surface_suppressed"
    || msg.type === "surface_rule_stale")) {
    postTypedEvent(msg);
    sendResponse({ ok: true });
    return false;
  }
  if (msg && msg.type === "vidura_search") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      const q = encodeURIComponent(msg.query || "");
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/api/vidura/search?q=${q}&limit=5&strong=1`, {
          headers: { "X-Dhriti-Token": token }
        });
        if (resp.ok) {
          const data = await resp.json();
          sendResponse({ items: data.items || [] });
        } else {
          sendResponse({ items: [] });
        }
      } catch (err) {
        sendResponse({ items: [] });
      }
    })();
    return true; // async response
  }
  if (msg && msg.type === "check_query") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/api/check_query`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Dhriti-Token": token
          },
          body: JSON.stringify({ query: msg.query || "", url: msg.url || "" })
        });
        const activePol = await getActivePolicy();
        const isEnforcing = !!(activePol && activePol.enforce);
        if (resp.ok) {
          const data = await resp.json();
          sendResponse({ ...data, enforcing: isEnforcing });
        } else {
          // Graceful fail-open on transient network error for safe browsing
          sendResponse({ allowed: true, is_adult: false, suppress_image_grid: false, max_thumbnails: isEnforcing ? 16 : 999, enforcing: isEnforcing });
        }
      } catch (err) {
        const activePol = await getActivePolicy().catch(() => null);
        const isEnforcing = !!(activePol && activePol.enforce);
        sendResponse({ allowed: true, is_adult: false, suppress_image_grid: false, max_thumbnails: isEnforcing ? 16 : 999, enforcing: isEnforcing });
      }
    })();
    return true; // async response
  }
  if (msg && msg.type === "classify_image") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/api/vision/classify`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Dhriti-Token": token
          },
          body: JSON.stringify({
            image_b64: msg.image_b64 || "",
            host: msg.host || "",
            metadata: msg.metadata || {}
          })
        });
        if (resp.ok) {
          const data = await resp.json();
          sendResponse(data);
        } else {
          sendResponse({ action: "allow", is_safe: true, is_explicit: false });
        }
      } catch (err) {
        sendResponse({ action: "allow", is_safe: true, is_explicit: false });
      }
    })();
    return true; // async response
  }
  if (msg && msg.type === "get_targets") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/targets`, {
          headers: { "X-Dhriti-Token": token }
        });
        if (resp.ok) {
          const data = await resp.json();
          sendResponse(data);
        } else {
          sendResponse({ ok: false, targets: [] });
        }
      } catch (e) {
        sendResponse({ ok: false, targets: [] });
      }
    })();
    return true;
  }
  if (msg && msg.type === "quick_park") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/guard/park`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Dhriti-Token": token },
          body: JSON.stringify({
            text: msg.text || "",
            site: msg.site || "browser_overlay",
            thread_id: "sticky_note",
            prompt_hash: "overlay_" + Date.now()
          })
        });
        sendResponse({ ok: resp.ok });
      } catch (e) {
        sendResponse({ ok: false });
      }
    })();
    return true;
  }
  if (msg && msg.type === "claim_target") {
    (async () => {
      const cfg = self.DHRITI_CONFIG || {};
      const token = await getEffectiveToken();
      try {
        const resp = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/targets/claim`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Dhriti-Token": token },
          body: JSON.stringify({ target_id: msg.target_id, label: msg.label })
        });
        sendResponse({ ok: resp.ok });
      } catch (e) {
        sendResponse({ ok: false });
      }
    })();
    return true;
  }
  return false;
});

// --- Private Window Auto-Closure (Requirement 5 & D2) ---
if (chrome.windows && chrome.windows.onCreated) {
  chrome.windows.onCreated.addListener(async (win) => {
    if (win.incognito) {
      const t = await getTester();
      const lvl = levelOf(t, "incognito_close");
      if (lvl === "off") return;
      const pol = await getActivePolicy().catch(() => null);
      if (lvl === "on" && (!pol || !pol.enforce)) return;   // fail-open when dormant
      if (lvl === "watch") { queueWatch("incognito_close", "would close a private window", ""); return; }
      try {
        await chrome.windows.remove(win.id);
        postTypedEvent({ type: "private_window_closed", site: "browser", rule: "incognito" });
      } catch (e) {
        console.warn("Private window auto-closed notice:", e);
      }
    }
  });
}

// --- Omnibox Keyword 'v' (Vidura Personal Search D-100) ---
if (chrome.omnibox) {
  chrome.omnibox.onInputChanged.addListener(async (text, suggest) => {
    const query = (text || "").trim();
    if (!query) return;
    const cfg = self.DHRITI_CONFIG || {};
    const token = await getEffectiveToken();
    try {
      const res = await fetch(`${cfg.bridgeUrl || 'http://127.0.0.1:7311'}/api/vidura/search?q=${encodeURIComponent(query)}&limit=6`, {
        headers: { "X-Dhriti-Token": token }
      });
      if (res.ok) {
        const data = await res.json();
        const suggestions = (data.items || []).map(item => {
          const cleanTitle = (item.title || "").replace(/[<>&]/g, "");
          const domain = item.facet_domain || "general";
          const form = item.facet_form || item.kind || "video";
          return {
            content: item.url,
            description: `<match>${cleanTitle}</match> <dim>(${form} | ${domain})</dim>`
          };
        });
        suggest(suggestions);
      }
    } catch (e) { }
  });

  chrome.omnibox.onInputEntered.addListener((text, disposition) => {
    let targetUrl = (text || "").trim();
    if (!targetUrl.startsWith("http://") && !targetUrl.startsWith("https://")) {
      // the words are handed to the page itself: what is searched for never stands in an address
      const cfg = self.DHRITI_CONFIG || {}, words = targetUrl, url = `${cfg.bridgeUrl || "http://127.0.0.1:7311"}/find`;
      const hand = (tab) => {
        const seen = (id, info) => {
          if (id !== tab.id || info.status !== "complete") return;
          chrome.tabs.onUpdated.removeListener(seen);
          chrome.scripting.executeScript({ target: { tabId: id }, args: [words], func: (w) => { sessionStorage.setItem("dhriti_find", w); location.reload(); } }).catch(() => {});
        };
        chrome.tabs.onUpdated.addListener(seen);
      };
      if (disposition === "currentTab") chrome.tabs.update({ url }, hand); else chrome.tabs.create({ url }, hand);
      return;
    }
    if (disposition === "currentTab") {
      chrome.tabs.update({ url: targetUrl });
    } else {
      chrome.tabs.create({ url: targetUrl });
    }
  });
}

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if ((changeInfo.url || changeInfo.title) && !tab.incognito) {      // private windows go into no log
    // the log never holds what was searched: a search page's title repeats it, its address carries it
    const search = !!searchQueryOf(tab.url || "") || /[?&](q|query|search|search_query|text|p)=/.test(tab.url || "");
    postEvent((changeInfo.url || "").replace(/#.*$/, "").replace(/\?(.*)$/, (_, q) => { const v = new URLSearchParams(q).get("v"); return v ? "?v=" + v : ""; }), search ? "" : changeInfo.title || "", tabId);
  }
});

// Watch mode for the wall: say what WOULD have been blocked, block nothing.
chrome.tabs.onUpdated.addListener(async (tabId, changeInfo) => {
  if (!changeInfo.url || !/^https?:/.test(changeInfo.url)) return;
  const t = await getTester();
  if (levelOf(t, "site_blocking") !== "watch") return;
  const policy = await getActivePolicy();
  const contract = (policy && policy.enforce && Array.isArray(policy.blocked_domains)) ? policy.blocked_domains : [];
  const candidates = contract.concat(t.blocklist).filter((d) => !hostIn(d, t.never));
  let host = "";
  try { host = new URL(changeInfo.url).hostname; } catch (_) { return; }
  if (!hostIn(host, candidates)) return;
  if (t.mark) return markTab(tabId, host.replace(/^www\./, ""), "today's plan · this site is on its list", { o: changeInfo.url });
  queueWatch("site_blocking", "would block " + host.replace(/^www\./, ""), changeInfo.url);
  showWatchToast(tabId, "site blocking would send " + host.replace(/^www\./, "") + " to the wall");
});

chrome.runtime.onInstalled.addListener(() => { ensureConnected("install").then(syncAndApply); reinjectOpenTabs(); });

// Paused if either the popup toggle or the tester page's "pause everything" says so.
async function effectivePaused() {
  const st = await chrome.storage.local.get([TESTER_KEY, "dhriti_paused"]);
  return !!st.dhriti_paused || ((st[TESTER_KEY] || {}).master === "paused");
}

// ---- Auto-connect: the extension starts and repairs Dhriti itself ------
// If the daemon or the sidecar is down, the native host (com.dhriti.host,
// registered by `python -m dhriti.native_host --install`) starts them and
// hands back the bridge token. Runs at browser start, every minute, and on
// the popup's "Connect / repair" button. Status goes to storage for the popup.
let connecting = null;
async function ensureConnected(reason) {
  if (connecting) return connecting;
  connecting = (async () => {
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    const up1 = async () => { try { return (await fetch(base + "/healthz", { cache: "no-store", signal: AbortSignal.timeout(4000) })).ok; } catch (_) { return false; } };
    const up = async () => (await up1()) || (await new Promise((r) => setTimeout(r, 800)), await up1());
    const st = { at: Date.now(), reason, daemon: await up(), host: null, sidecar: null, error: null, started: [] };
    const { token } = await chrome.storage.local.get("token");
    // a stored token can be stale (daemon regenerated it): test it, refetch on 401
    let tokenOk = false;
    if (st.daemon && token) {
      try { tokenOk = (await fetch(base + "/status", { headers: { "X-Dhriti-Token": token }, cache: "no-store", signal: AbortSignal.timeout(4000) })).status !== 401; } catch (_) {}
    }
    st.token = tokenOk ? "ok" : "refreshing";
    // the local model can die alone: then its part is in trouble at the daemon, and the host starts it again
    let modelDown = false;
    if (st.daemon) try { modelDown = (await (await fetch(base + "/api/now/pulse", { cache: "no-store", signal: AbortSignal.timeout(4000) })).json()).trouble.some((t) => t.id === "model"); } catch (_) {}
    const needHost = !st.daemon || !tokenOk || modelDown || reason === "button";
    if (needHost) {
      try {
        const r = await chrome.runtime.sendNativeMessage("com.dhriti.host", { cmd: "start" });
        st.host = !!(r && r.ok);
        if (r && r.token) await chrome.storage.local.set({ token: r.token });
        st.sidecar = r ? !!r.sidecar : null;
        st.started = (r && r.started) || [];
        if (r && !r.ok) st.error = r.error;
      } catch (e) {
        st.host = false;
        st.error = "launcher not registered: double-click Dhriti.bat in the repository folder to repair it (" + (e.message || e) + ")";
      }
      st.daemon = await up();
    }
    await chrome.storage.local.set({ dhriti_conn: st });
    if (st.daemon && st.started.length) { try { await syncAndApply(); } catch (_) {} }
    return st;
  })();
  try { return await connecting; } finally { connecting = null; }
}
chrome.runtime.onStartup.addListener(() => ensureConnected("browser start"));
chrome.alarms.create("dhriti-connect", { periodInMinutes: 1 });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "dhriti-connect") ensureConnected("check").then(updateDaemon).then(selfUpdate).then(renewOldPages).then(selfCheck); });

// ---- Daily self-check (dhriti/self_check.py): do the blocks really block? ----
// The daemon says when it is due. Site names are never sent, only counts.
let selfChecking = false;
async function selfCheck() {
  if (selfChecking || chrome.extension.inIncognitoContext) return;      // the normal window's worker does it
  selfChecking = true;
  const url = ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/api/tester/self_check";
  try {
    const st = await (await fetch(url, { cache: "no-store" })).json();
    if (!st.due) return;
    if (st.repair) { await ensureConnected("button"); await syncAndApply(); }     // broken last time: repair first, then look again
    await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ browser: await browserCheck() }) });
  } catch (_) { /* daemon away: ensureConnected deals with it */ } finally { selfChecking = false; }
}
async function browserCheck() {
  const t = await getTester(), out = [], put = (id, state, say) => out.push({ id, state, say });
  const stopped = async (u) => ((await chrome.declarativeNetRequest.testMatchOutcome({ url: u, type: "main_frame" })).matchedRules || []).length > 0;
  const can = !!chrome.declarativeNetRequest.testMatchOutcome;
  const { dhriti_list_sites: sites = [] } = await chrome.storage.local.get("dhriti_list_sites");
  if (!stops(t, "block_list")) put("list", "skip", t.mark ? "testing mode: marked, not blocked" : "switched off");
  else if (!sites.length) put("list", "skip", "no sites on your list");
  else if (!can) put("list", "skip", "this browser cannot test it");
  else {
    let open = 0; for (const s of sites) if (!await stopped("https://" + s + "/")) open++;
    put("list", open ? "bad" : "ok", open ? `${open} of ${sites.length} listed sites are not blocked` : `${sites.length} of ${sites.length} sites are blocked`);
  }
  const { dhriti_word_tests: tests = [], dhriti_harmless: fine = [], dhriti_word_state: { refused = 0 } = {} } = await chrome.storage.local.get(["dhriti_word_tests", "dhriti_harmless", "dhriti_word_state"]);
  if (!stops(t, "block_list")) put("address", "skip", t.mark ? "testing mode: marked, not blocked" : "switched off");
  else if (!can) put("address", "skip", "this browser cannot test it");
  else {
    let open = 0, wrong = 0;
    for (const u of tests) if (!await stopped(u)) open++;
    for (const u of fine) if (((await chrome.declarativeNetRequest.testMatchOutcome({ url: u, type: "main_frame" })).matchedRules || []).some((r) => r.ruleId >= WORD_RULE_BASE && r.ruleId < WORD_RULE_BASE + WORD_RULE_MAX)) wrong++;     // a day plan may block YouTube: not a fault
    put("address", open || wrong || refused || !tests.length ? "bad" : "ok", !tests.length ? "the word rules are not loaded" : open ? `${open} of ${tests.length} test addresses are let through` : refused ? `the browser refused ${refused} of the word rules` : wrong ? `${wrong} harmless test addresses are blocked` : `${tests.length} of ${tests.length} test addresses are blocked, harmless ones pass`);
  }
  if (!stops(t, "image_search_block")) put("images", "skip", t.mark ? "testing mode: marked, not blocked" : "switched off");
  else if (!can) put("images", "skip", "this browser cannot test it");
  else { const ok = await stopped("https://www.google.com/search?q=test&udm=2"); put("images", ok ? "ok" : "bad", ok ? "a test address is blocked" : "Google Images is not blocked"); }
  const priv = await new Promise((r) => chrome.extension.isAllowedIncognitoAccess(r));
  put("private", priv ? "ok" : "bad", priv ? "covered" : "Dhriti is not allowed in private windows, so nothing is blocked there");
  return out;
}
chrome.runtime.onMessage.addListener((msg, _s, reply) => {      // "Check again" in the pill and the popup
  if (!msg || msg.type !== "SELF_CHECK_ASK") return false;
  const url = ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/api/tester/self_check";
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"ask": true}' })
    .then((r) => { if (!r.ok) throw new Error("Dhriti did not answer"); reply({ ok: true }); return selfCheck(); })
    .catch(() => reply({ ok: false, error: "Dhriti's background program is not running" }));
  return true;
});
chrome.runtime.onMessage.addListener((msg) => { if (msg && msg.type === "TESTER_SYNC_NOW") selfCheck(); return false; });
// Newer code was committed: restart the background program, so nobody has to press Kill Daemon.
// Never while a session runs, never without a launcher that can start it again, at most every 10 minutes.
async function updateDaemon() {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  const post = (p) => fetch(base + p, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}", signal: AbortSignal.timeout(5000) });
  try {
    const r = await post("/api/tester/version"), old = r.status === 404;      // 404: started before it could answer this
    const v = old ? {} : await r.json();
    if (!old && (!v.stale || v.busy)) return;
    const { dhriti_restarted_at: last = 0 } = await chrome.storage.local.get("dhriti_restarted_at");
    if (Date.now() - last < 600000) return;
    const host = await chrome.runtime.sendNativeMessage("com.dhriti.host", { cmd: "status" });
    if (!host || !host.ok) return;
    await chrome.storage.local.set({ dhriti_restarted_at: Date.now() });
    await post(old ? "/api/daemon/stop" : "/api/tester/restart");
    await new Promise((res) => setTimeout(res, 6000));
    await ensureConnected("update");
  } catch (_) {}
}

// Self-update: the daemon fingerprints the extension folder; when the files
// change, the extension reloads itself (and re-injects open tabs on install),
// so an update never needs a manual reload in brave://extensions.
async function selfUpdate() {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  try {
    const r = await fetch(base + "/api/tester/ext_version", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const v = (await r.json()).version;
    if (!v) return;
    const { dhriti_ext_version: mine } = await chrome.storage.local.get("dhriti_ext_version");
    if (!mine) { await chrome.storage.local.set({ dhriti_ext_version: v }); return; }
    if (mine !== v) {
      await chrome.storage.local.set({ dhriti_ext_version: v, dhriti_self_updated_at: Date.now() });
      chrome.runtime.reload();
    }
  } catch (_) {}
}
chrome.runtime.onStartup.addListener(() => selfUpdate());
chrome.runtime.onMessage.addListener((msg, _s, reply) => {
  if (msg && msg.type === "CONNECT_NOW") { ensureConnected("button").then(reply); return true; }
  return false;
});

// Dhriti's own pages from before 2026-12-25 cannot renew themselves (nav.js does it since): an old tab kept showing the old dashboard.
async function renewOldPages() {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  try {
    if (!(await fetch(base + "/nav.js", { cache: "no-store", signal: AbortSignal.timeout(5000) }).then((r) => r.text())).includes("onChange")) return;       // the program is not the new one yet
    for (const t of await chrome.tabs.query({ url: new URL(base).origin.replace(/:\d+$/, "") + "/*" })) {
      if (!t.id || t.discarded || !String(t.url).startsWith(base + "/")) continue;
      await chrome.scripting.executeScript({ target: { tabId: t.id }, world: "MAIN", func: () => {
        const a = document.activeElement, typing = a && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.value;
        if (document.querySelector('script[src*="nav.js"], script[src*="app.js"]') && !(window.Dhriti && window.Dhriti.onChange) && !typing) location.reload();
      } }).catch(() => {});
    }
  } catch (_) { /* daemon away */ }
}

// Tabs opened before an install/reload keep the OLD content scripts, cut
// off from this worker ("daemon off"). Inject the current ones into every
// open tab so a reload takes effect everywhere at once.
async function reinjectOpenTabs() {
  const groups = (chrome.runtime.getManifest().content_scripts || []);
  for (const cs of groups) {
    let tabs = [];
    try { tabs = await chrome.tabs.query({ url: cs.matches }); } catch (_) { continue; }
    for (const t of tabs) {
      if (!t.id || t.discarded) continue;
      try { await chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: !!cs.all_frames }, files: cs.js }); } catch (_) { /* chrome:// etc. */ }
    }
  }
}
chrome.runtime.onStartup.addListener(() => syncAndApply());

// ---- Image search hard block (tester switch image_search_block) --------
// Network-level: the browser refuses the page before it loads, in every
// window that runs the extension (private ones too when allowed). Separate
// from images_exile, which only tidies image strips on normal results.
const IMG_RULE_BASE = 9000;
const IMG_PATTERNS = [
  String.raw`^https?://([a-z0-9-]+\.)*google\.[a-z.]+/[^#]*[?&](udm=2|tbm=isch)([&#].*)?$`,
  String.raw`^https?://([a-z0-9-]+\.)*google\.[a-z.]+/(imghp|imgres)([/?#].*)?$`,
  String.raw`^https?://(images|lens)\.google\.[a-z.]+(/.*)?$`,
  String.raw`^https?://(www\.)?bing\.com/images(/.*)?$`,
  String.raw`^https?://([a-z]+\.)?duckduckgo\.com/[^#]*[?&](ia|iax)=images.*$`,
  String.raw`^https?://search\.brave\.com/images.*$`,
  String.raw`^https?://images\.search\.yahoo\.com(/.*)?$`,
  String.raw`^https?://([a-z]+\.)?yandex\.[a-z.]+/images(/.*)?$`,
];
const IMAGE_WHY = "image search block · image search is switched off on this laptop";
async function applyImageRules() {
  if (await isDhritiStopped()) { await clearAllDynamicRules(); return; }
  const t = await getTester();
  // deliberately ignores "pause everything": this block is lifted only by the typing lock
  const lvl = ((t && t.features) || {}).image_search_block || TESTER_DEFAULTS.image_search_block;
  const add = [];
  if (lvl === "on" && !t.mark) {
    IMG_PATTERNS.forEach((re, i) => {
      add.push({ id: IMG_RULE_BASE + i * 2, priority: 3,
        action: { type: "redirect", redirect: { regexSubstitution: chrome.runtime.getURL("blocked.html") + "?r=" + encodeURIComponent(IMAGE_WHY) + String.raw`&u=\0` } },
        condition: { regexFilter: re, resourceTypes: ["main_frame"] } });
      add.push({ id: IMG_RULE_BASE + i * 2 + 1, priority: 3, action: { type: "block" },
        condition: { regexFilter: re, resourceTypes: ["sub_frame", "xmlhttprequest"] } });
    });
  }
  let owned = [];
  try {
    owned = (await chrome.declarativeNetRequest.getDynamicRules()).map((r) => r.id)
      .filter((id) => id >= IMG_RULE_BASE && id < IMG_RULE_BASE + 100);
  } catch (_) {}
  try { await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: owned, addRules: add }); }
  catch (e) { console.warn("image rules", e); }
}
self.__dhritiImagePatterns = IMG_PATTERNS;

async function syncAndApply() {
  if (await isDhritiStopped()) {
    await clearAllDynamicRules();
    try { await chrome.action.setBadgeText({ text: "OFF" }); } catch (_) {}
    return;
  }
  await refreshTester();
  await applyImageRules().catch(() => {});
  await applyBadSiteRules().catch(() => {});
  await applyListRules().catch(() => {});
  const policy = await fetchPolicy();
  await applyPolicy(policy);
  // A tiny action badge shows ONLY whether the wall is up (state, not
  // judgement). No counts, no streaks, no shame colors.
  try {
    await chrome.action.setBadgeText({
      text: (await getTester()).paused ? "II" : (policy.enforce ? "D" : ""),
    });
  } catch (e) {
    /* action API optional */
  }
  await closeBlockedTabs(policy);
  await notifyContentScripts(!!policy.enforce);
}

chrome.alarms.create("dhriti-sync", {
  periodInMinutes: Math.max(0.5, (self.DHRITI_CONFIG.pollSeconds || 30) / 60),
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "dhriti-sync") syncAndApply();
});

// ---- Search intent check (tester switch adult_intent) -------------------
// The query of every search page is sent to the daemon, which compares it
// with explicit-content intents and the operator's own distraction topics
// using the local embedding model. Works in private windows when allowed.
function searchQueryOf(url) {
  let u;
  try { u = new URL(url); } catch (_) { return null; }
  const h = u.hostname;
  const q = (k) => (u.searchParams.get(k) || "").trim();
  if (/(^|\.)google\.[a-z.]+$/.test(h) && u.pathname === "/search") return { engine: "google", q: q("q") };
  if (/(^|\.)bing\.com$/.test(h) && /^\/(search|images|videos)/.test(u.pathname)) return { engine: "bing", q: q("q") };
  if (/(^|\.)duckduckgo\.com$/.test(h)) return { engine: "duckduckgo", q: q("q") };
  if (h === "search.brave.com") return { engine: "brave", q: q("q") };
  if (/(^|\.)youtube\.com$/.test(h) && u.pathname === "/results") return { engine: "youtube", q: q("search_query") };
  return null;
}
const okQueries = new Set();           // searches the operator called a wrong block, this session
const srcOf = (reason) => (/your block list|a risky word on your list/.test(reason || "") ? "list" : "model");
const blockedQueries = new Map();      // query -> { cid, src }       // queries already judged bad this session

// Testing mode (switch mark_only): the page stays, with a frame, the reason and two buttons. Never names the word.
const lastMark = new Map();
async function markTab(tabId, label, reason, extra) {
  let tab; try { tab = await chrome.tabs.get(tabId); } catch (_) { return; }
  const url = (extra && extra.o) || tab.pendingUrl || tab.url || "", key = url.replace(/#.*$/, "");
  const m = lastMark.get(tabId);
  if (m && m.key === key && Date.now() - m.at < 60000) return;      // several checks see the same page: one mark
  lastMark.set(tabId, { key, at: Date.now() });
  const q = (extra && extra.q) || (label === "google ai" && (askedIn.get(tabId) || {}).q) || (searchQueryOf(url) || {}).q || "";
  let id = "";
  focusPost("/api/record/seen", { wall: reason || "blocked", mark: true, url, q, label, private: !!tab.incognito }).then((r) => { id = r.id || "-"; });
  const show = () => chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, args: [reason || "", id, key], func: (why, id, key) => {
    if (location.href.replace(/#.*$/, "") !== key) return;
    const there = document.getElementById("dhriti-mark");
    if (there) { if (id) there.dataset.id = id; return; }
    const host = document.createElement("div"), at = location.href; host.id = "dhriti-mark"; host.dataset.id = id;
    host.style.cssText = "position:fixed;inset:0;z-index:2147483647;pointer-events:none;border:4px solid #d9822b;box-sizing:border-box";
    const root = host.attachShadow({ mode: "closed" }), bar = document.createElement("div");
    bar.style.cssText = "position:absolute;left:50%;top:0;transform:translateX(-50%);max-width:min(92vw,720px);box-sizing:border-box;background:#1d1a16;color:#f6efe6;font:14px/1.45 system-ui,sans-serif;padding:8px 12px;border-radius:0 0 8px 8px;display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;pointer-events:auto";
    const text = document.createElement("span"); text.textContent = "Dhriti would have blocked this. " + why; text.style.cssText = "flex:1 1 260px"; bar.append(text);
    const button = (t, f) => { const b = document.createElement("button"); b.textContent = t; b.style.cssText = "font:inherit;color:inherit;background:#3a332b;border:1px solid #7a6a58;border-radius:6px;padding:4px 10px;min-height:30px;cursor:pointer"; b.onclick = f; bar.append(b); };
    for (const [t, v] of [["Right", "right"], ["Wrong", "wrong"]]) button(t, () => chrome.runtime.sendMessage({ type: "MARK_SAY", id: host.dataset.id, verdict: v }, (a) => { void chrome.runtime.lastError; text.textContent = a && a.ok ? "Saved: " + t.toLowerCase() + "." : "Not saved, Dhriti did not answer."; }));
    button("Hide", () => { host.style.display = "none"; });
    root.append(bar); (document.body || document.documentElement).append(host);
    const iv = setInterval(() => { if (location.href !== at || !host.isConnected) { clearInterval(iv); host.remove(); } }, 500);
  } }).then(() => true, () => false);
  // at once, and again while the page builds itself (some replace everything) and until the record's number is known
  for (let i = 0; i < 14; i++) { await show(); if (i > 6 && id) break; await new Promise((ok) => setTimeout(ok, i < 6 ? 400 : 1000)); }
}
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || msg.type !== "MARK_SAY" || !sender.tab) return;
  focusPost("/api/record/say", { id: msg.id, verdict: msg.verdict }).then(reply);
  return true;
});
chrome.tabs.onRemoved.addListener((tabId) => lastMark.delete(tabId));
chrome.webNavigation.onBeforeNavigate.addListener((d) => { if (d.frameId === 0) lastMark.delete(d.tabId); });
// What the browser's own rules stop otherwise is looked at here once the page is there.
chrome.webNavigation.onCompleted.addListener(async (d) => {
  if (d.frameId !== 0 || !/^https?:/.test(d.url)) return;
  const t = await getTester();
  if (!t.mark) return;
  const { dhriti_list_sites: list = [], dhriti_sink_sites: sinks = [], dhriti_bad_sites: bad = [] } = await chrome.storage.local.get(["dhriti_list_sites", "dhriti_sink_sites", "dhriti_bad_sites"]);
  const host = new URL(d.url).hostname;
  if (lockedOn(t, "image_search_block") && IMG_PATTERNS.some((re) => new RegExp(re, "i").test(d.url))) return markTab(d.tabId, host, IMAGE_WHY, { o: d.url });
  if (lockedOn(t, "block_list") && hostIn(host, sinks)) return markTab(d.tabId, host, SINK_WHY, { o: d.url });
  if (lockedOn(t, "block_list") && hostIn(host, list)) return markTab(d.tabId, "list", LIST_WHY, { o: d.url });
  const timed = await timedGet(), ask = timed.sites.find((s) => inSite(d.url, s.site));
  if (ask && !timed.off.includes(ask.site) && !ask.waiting) return markTab(d.tabId, host, "timed site · the question for the minutes", { o: d.url });
  if (levelOf(t, "page_check") === "on" && hostIn(host, bad)) return markTab(d.tabId, host, "remembered site · an earlier page check found it explicit", { o: d.url });
});

// Send a tab to the wall REPLACING the current history entry, so Back goes
// to the page before the bad one instead of reopening it.
// reason: one plain line shown on the wall (which check, what it concluded). Never the query itself.
async function wallTab(tabId, label, reason, extra) {
  if (await isDhritiStopped()) return;
  if ((await getTester()).mark && (extra || {}).f !== "promise") return markTab(tabId, label, reason, extra);      // a promise is the operator's own knot
  const qs = new URLSearchParams({ u: label || "", r: reason || "", at: String(Date.now()), ...(extra || {}) });
  const url = chrome.runtime.getURL("blocked.html") + "?" + qs.toString();
  // at once: without injectImmediately this waits until the page has finished loading, and a heavy
  // video page stayed open that way (2026-12-24). Not gone after a moment: send the tab there directly.
  chrome.scripting.executeScript({ target: { tabId }, injectImmediately: true, func: (u) => { window.stop(); location.replace(u); }, args: [url] }).catch(() => {});
  await new Promise((r) => setTimeout(r, 700));
  try {
    const t = await chrome.tabs.get(tabId), at = t.pendingUrl || t.url || "";
    if (!at.startsWith(chrome.runtime.getURL("blocked.html"))) await chrome.tabs.update(tabId, { url });
  } catch (_) {}
}
// Your block list's words, exactly as listed: no model, and also while paused.
async function listedHit(t, body) {
  if (await isDhritiStopped()) return "";
  if (!lockedOn(t, "block_list")) return "";
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  try {
    const r = await fetch(base + "/api/intent/listed", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    return !r.ok ? null : j.verdict === "block" ? j.reason : "";
  } catch (_) { return null; }
}
// A listed word in a site's name: walled as soon as the page starts to load.
const cleanHosts = new Map();   // host -> time it was found clean
chrome.webNavigation.onCommitted.addListener(async (d) => {
  if (d.frameId !== 0 || !/^https?:/.test(d.url)) return;
  if (await isDhritiStopped()) return;
  const host = new URL(d.url).hostname.replace(/^www\./, "");
  if (GENERAL_SITES.test(host) || !host.includes(".") || /^[\d.]+$/.test(host) || Date.now() - (cleanHosts.get(host) || 0) < 600000) return;
  const { dhriti_ok_sites: fine = [] } = await chrome.storage.local.get("dhriti_ok_sites");
  if (hostIn(host, fine)) return;
  const hit = await listedHit(await getTester(), { host });
  if (hit === null) return;             // nobody answered: not the same as clean
  if (hit) return wallTab(d.tabId, "list", WORD_WHY, { f: "word" });
  if (cleanHosts.size > 2000) cleanHosts.clear();
  cleanHosts.set(host, Date.now());
});
// A browser rule sends the tab to the wall without saying where it was going: remembered here, for the record only.
const goingTo = new Map(), askedIn = new Map();      // askedIn: the last message in a Google AI chat, whose address names the first one only
chrome.webNavigation.onBeforeNavigate.addListener((d) => { if (d.frameId === 0 && /^https?:/.test(d.url)) goingTo.set(d.tabId, { url: d.url, at: Date.now() }); });
chrome.tabs.onRemoved.addListener((tabId) => { goingTo.delete(tabId); askedIn.delete(tabId); });
// For the full record: every wall that was shown, whichever rule did it. Its words stay out of every page.
chrome.webNavigation.onCommitted.addListener(async (d) => {
  if (d.frameId !== 0 || !d.url.startsWith(chrome.runtime.getURL("blocked.html"))) return;
  try {
    const p = new URL(d.url).searchParams, t = await chrome.tabs.get(d.tabId), g = goingTo.get(d.tabId), url = p.get("o") || (g && Date.now() - g.at < 15000 ? g.url : "");
    const m = p.get("u") === "google ai" ? askedIn.get(d.tabId) : null;
    focusPost("/api/record/seen", { q: (m && Date.now() - m.at < 120000 && m.q) || ((url && searchQueryOf(url)) || {}).q || "", wall: String(p.get("r") || p.get("f") || "blocked").slice(0, 300), url, label: String(p.get("u") || "").slice(0, 200), private: !!t.incognito });
  } catch (_) { /* the tab is gone */ }
});
const lastIntentQuery = new Map();   // tabId -> query (avoid rechecking on every update)
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  const url = info.url || (info.status === "loading" ? tab.url : null);
  if (!url || url.startsWith(chrome.runtime.getURL(""))) return;
  const sq = searchQueryOf(url);
  if (!sq || !sq.q) return;
  if (okQueries.has(sq.q)) return;
  const t = await getTester();
  if (t.paused) {   // your listed words still hold; Dhriti's guesses do not
    const hit = await listedHit(t, { text: sq.q });
    if (hit) wallTab(tabId, sq.engine + " search", "search check · " + hit, { f: "adult_intent", q: sq.q, o: url, src: srcOf(hit) });
    return;
  }
  // an AI chat keeps its first question in the address: once it has gone on, each message is judged by itself, never by the first
  const said = /[?&]udm=50(&|$)/.test(url) && (askedIn.get(tabId) || {}).q;
  if (said && said.replace(/\s+/g, " ").trim() !== sq.q.replace(/\s+/g, " ").trim()) return;
  if (blockedQueries.has(sq.q)) { wallTab(tabId, sq.engine + " search", "search check · this exact search was blocked earlier in this browser session", { f: "adult_intent", q: sq.q, o: url, ...blockedQueries.get(sq.q) }); return; }   // known-bad: no second look
  if (lastIntentQuery.get(tabId) === sq.q) return;
  lastIntentQuery.set(tabId, sq.q);
  const lvl = levelOf(t, "adult_intent");
  if (lvl === "off") return;
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  let res;
  try {
    const r = await fetch(base + "/api/intent/check", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: sq.q, engine: sq.engine, private: !!tab.incognito, url }) });
    res = await r.json();
    if (!r.ok) throw new Error(res.error || r.status);
  } catch (e) {
    await chrome.storage.local.set({ dhriti_last_intent: { at: Date.now(), error: String(e.message || e), engine: sq.engine, incognito: !!tab.incognito } });
    const hit = lvl === "on" ? await listedHit(t, { text: sq.q }) : "";   // the model is down: your listed words need none
    if (hit) wallTab(tabId, sq.engine + " search", "search check · " + hit, { f: "adult_intent", q: sq.q, o: url, src: srcOf(hit) });
    else lastIntentQuery.delete(tabId);   // not judged yet: look again next time
    return;
  }
  const blocked = res.verdict === "block" && lvl === "on";
  await chrome.storage.local.set({ dhriti_last_intent: { at: Date.now(), engine: sq.engine, query: sq.q,
    incognito: !!tab.incognito, level: lvl, blocked, ...res } });
  if (res.verdict !== "block") return;
  if (lvl === "watch") { queueWatch("adult_intent", `would block a ${sq.engine} search (${res.reason}, margin ${res.adult_margin})`, ""); return; }
  blockedQueries.set(sq.q, { cid: res.check_id || "", src: srcOf(res.reason) });
  wallTab(tabId, sq.engine + " search", `search check (switch: adult search intent) · ${res.reason}`,
    { f: "adult_intent", cid: res.check_id || "", q: sq.q, o: url, src: srcOf(res.reason) });
});
chrome.tabs.onRemoved.addListener((tabId) => lastIntentQuery.delete(tabId));

// ---- The trail (dhriti/trail.py): two-word topics, shown by the pill ------
const trailNow = new Map();   // tabId -> what the pill there was last told
function tellPill(tabId, st) {
  trailNow.set(tabId, { ...st, at: Date.now() });
  chrome.tabs.sendMessage(tabId, { type: "TRAIL", st: trailNow.get(tabId) }, () => void chrome.runtime.lastError);
}
// The extension updates itself, the running daemon does not: say so instead of "unknown endpoint".
const daemonError = (e, status) => (e === "unknown endpoint" ? "Dhriti was updated and is restarting itself, about two minutes" : e || "HTTP " + status);
// What you typed and sent. Two separate things: writing it into the browser's storage, at once, and handing it to the
// daemon. While the daemon is down one attempt takes seconds, and a worker that waited for it lost what came after (2026-12-24).
let typedLock = Promise.resolve(), typedBusy = false;
function typedStore(change) {
  typedLock = typedLock.then(async () => {
    const { dhriti_typed: q = [] } = await chrome.storage.local.get("dhriti_typed"), n = change(q);
    // the browser gives this storage 10 MB: in a long queue the older pages lose their body text, never what was typed or clicked
    const keep = n.slice(-3000).map((x, i, all) => (i < all.length - 40 && x.detail && x.detail.text ? { ...x, detail: { ...x.detail, text: "", offered: [] } } : x));
    await chrome.storage.local.set({ dhriti_typed: keep });
  }).catch(() => {});
  return typedLock;
}
async function sendTyped() {
  if (typedBusy) return;
  typedBusy = true;
  try {
    for (let more = true; more;) {
      const { dhriti_typed: q = [] } = await chrome.storage.local.get("dhriti_typed"), done = new Set();
      for (const x of q.slice(0, 50)) {
        const r = await focusPost("/api/record/typed", x);
        if (r.ok) done.add(x.no); else if (/not running/.test(r.error || "")) break;       // one bad entry does not hold up the others
      }
      if (done.size) await typedStore((now) => now.filter((x) => !done.has(x.no)));
      more = done.size > 0;
    }
  } finally { typedBusy = false; }
}
const keepTyped = async (entry) => { if (entry) await typedStore((q) => [...q, { ...entry, no: crypto.randomUUID() }]); sendTyped(); };
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "dhriti-connect") keepTyped(null); });
// The way between pages (record.py, table "moves"): how each page was opened and from where. Nothing is judged here.
const HOW_OPENED = { link: "link", typed: "address bar", generated: "search in the address bar", auto_bookmark: "bookmark", form_submit: "form", reload: "reload", start_page: "start page", keyword: "search in the address bar" };
let moveLock = Promise.resolve();
async function recording(priv) {
  const t = await getTester();
  return levelOf(t, "full_record") === "on" && (!priv || levelOf(t, "record_private") === "on");
}
const moveId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 9);
function step(tabId, make) {      // one after the other: each needs to know where the tab stood before
  const at = Date.now() / 1000;
  moveLock = moveLock.then(async () => {
    const tab = tabId === null ? null : await chrome.tabs.get(tabId).catch(() => null), priv = tab ? !!tab.incognito : chrome.extension.inIncognitoContext;
    if (!await recording(priv)) return;
    const { dhriti_where: where = {} } = await chrome.storage.session.get("dhriti_where");
    const e = make(where, tab);
    if (!e) return;
    await chrome.storage.session.set({ dhriti_where: Object.fromEntries(Object.entries(where).slice(-300)) });
    await keepTyped({ move: true, id: moveId(), at, tab: tabId === null ? "" : String(tabId), ...e, private: priv, browser: BROWSER });
  }).catch(() => {});
  return moveLock;
}
function opened(d, inPage) {
  if (d.frameId !== 0) return;
  const wall = d.url.startsWith(chrome.runtime.getURL("blocked.html")), g = goingTo.get(d.tabId);
  if (!wall && !/^https?:/.test(d.url)) return;
  const url = wall ? new URL(d.url).searchParams.get("o") || (g || {}).url || "" : d.url, q = d.transitionQualifiers || [];
  if (/^https?:\/\/(127\.0\.0\.1|localhost)[:/]/.test(url)) return;
  step(d.tabId, (where) => {
    const was = where[d.tabId] || {}, id = moveId();
    if (inPage && (was.url || "").replace(/#.*$/, "") === url.replace(/#.*$/, "")) return null;       // only a mark inside the page changed
    const place = (u) => u.replace(/[?#].*$/, "");
    if (inPage && was.id && place(was.url || "") === place(url) && !/[?&](q|query|search|search_query|tags?|v|page)=/.test(url) && Date.now() - (was.t || 0) < 60000) { was.url = url; was.t = Date.now(); return null; }      // a picture viewer changes the address many times on one page
    where[d.tabId] = { url, id, t: Date.now(), before: was.id ? { url: was.url, id: was.id } : null };
    const isRedir = q.includes("client_redirect") || q.includes("server_redirect");
    const how = wall ? "stopped by Dhriti" : q.includes("forward_back") ? "back or forward" : was.opener ? "new tab from a link" : isRedir && d.transitionType === "link" ? "redirect" : inPage ? "inside the site" : HOW_OPENED[d.transitionType] || d.transitionType || "";
    return { id, how, url, came: was.url || was.opener || "", auto_redirect: isRedir, from_opener: !!was.opener };
  });
}
chrome.webNavigation.onCommitted.addListener((d) => opened(d, false));
chrome.webNavigation.onHistoryStateUpdated.addListener((d) => opened(d, true));
chrome.webNavigation.onCreatedNavigationTarget.addListener((d) => {
  moveLock = moveLock.then(async () => {
    const from = await chrome.tabs.get(d.sourceTabId).catch(() => null), { dhriti_where: where = {} } = await chrome.storage.session.get("dhriti_where");
    if (from && !(where[d.tabId] || {}).url) { where[d.tabId] = { opener: from.url || "" }; await chrome.storage.session.set({ dhriti_where: where }); }
  }).catch(() => {});
});
chrome.tabs.onUpdated.addListener((tabId, info, tab) => {       // the title comes later than the page
  if (!info.title || !/^https?:/.test(tab.url || "")) return;
  moveLock = moveLock.then(async () => {
    const { dhriti_where: where = {} } = await chrome.storage.session.get("dhriti_where"), w = where[tabId];
    if (w && w.id && w.url === tab.url && w.title !== info.title && (w.n = (w.n || 0) + 1) < 6) {
      w.title = info.title; await chrome.storage.session.set({ dhriti_where: where });
      await keepTyped({ move: true, id: w.id, url: w.url, title: info.title, private: !!tab.incognito, browser: BROWSER });
    }
  }).catch(() => {});
});
chrome.tabs.onActivated.addListener((d) => step(d.tabId, (where, tab) => (tab && /^https?:/.test(tab.url || "") && (where[d.tabId] || {}).url ? { how: "switched to this tab", url: tab.url, title: tab.title || "" } : null)));
chrome.tabs.onRemoved.addListener((tabId) => step(null, (where) => { const w = where[tabId]; delete where[tabId]; return w && w.url ? { how: "closed the tab", url: w.url, title: w.title || "", tab: String(tabId) } : null; }));
let awayTimer = 0, away = false;
chrome.windows.onFocusChanged.addListener((id) => {       // a moment without a window in front happens on every switch
  clearTimeout(awayTimer);
  awayTimer = setTimeout(async () => {
    const out = id === chrome.windows.WINDOW_ID_NONE;
    if (out === away) return;
    const [tab] = out ? [] : await chrome.tabs.query({ active: true, windowId: id });
    if (!out && !tab) return;
    away = out;
    step(out ? null : tab.id, () => ({ how: out ? "left the browser" : "came back to the browser", url: tab && /^https?:/.test(tab.url || "") ? tab.url : "", title: (tab && tab.title) || "" }));
  }, 700);
});
async function focusPost(path, body) {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  let r;
  try { r = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch (_) { return { ok: false, error: "Dhriti's background program is not running" }; }
  const j = await r.json().catch(() => ({}));
  return r.ok ? j : { ok: false, error: daemonError(j.error, r.status) };
}
// Screen time (dhriti/screen_time.py): the daemon sees which window is in front, only the browser knows the tab.
// A private window says no more than that it is private. In split mode it has a worker of its own.
const BROWSER = ((navigator.userAgentData || {}).brands || []).map((b) => b.brand).join().replace(/.*(Brave|Edge|Google Chrome).*/, "$1");
let tabTimer = 0;
function reportTab() {
  clearTimeout(tabTimer);
  tabTimer = setTimeout(async () => {
    try {
      if (levelOf(await getTester(), "screen_time") !== "on") return;
      const win = await chrome.windows.getLastFocused(), [tab] = win.focused ? await chrome.tabs.query({ active: true, windowId: win.id }) : [];
      if (!tab) return;
      await tabEntryReady;
      const u = new URL(tab.url || "about:blank"), base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
      focusPost("/api/screen/tab", tab.incognito ? { private: true } : { browser: { Brave: "brave", Edge: "msedge", "Google Chrome": "chrome" }[BROWSER] || "", title: tab.title || "", sound: !!tab.audible,
        site: u.origin === base ? "Dhriti" : /^https?:$/.test(u.protocol) ? u.hostname.replace(/^www\./, "") : "", entry: tabEntry.get(tab.id) || "" });
    } catch (_) { /* the window closed meanwhile */ }
  }, 250);
}
chrome.tabs.onActivated.addListener(reportTab);
chrome.windows.onFocusChanged.addListener((id) => { if (id !== chrome.windows.WINDOW_ID_NONE) reportTab(); });
chrome.tabs.onUpdated.addListener((id, c, tab) => { if (tab.active && (c.title || c.url || c.audible !== undefined)) reportTab(); });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "dhriti-connect") reportTab(); });      // the daemon may have restarted
// "Back to ..." needs the address: kept in memory by the browser, gone when it closes, never sent to the daemon.
async function rememberPlace(id, url) {
  const { trail_urls: u = {} } = await chrome.storage.session.get("trail_urls");
  u[id] = url;
  for (const k of Object.keys(u).slice(0, -40)) delete u[k];
  await chrome.storage.session.set({ trail_urls: u });
}
// Which entry each tab is on: a search or chat, and the pages opened from it until an address is
// typed there. The pill sends the seconds a page was really in front; they count for that entry.
const tabEntry = new Map();
const tabEntryReady = chrome.storage.session.get("trail_tabs").then(({ trail_tabs: t = {} }) => { for (const [k, v] of Object.entries(t)) if (!tabEntry.has(+k)) tabEntry.set(+k, v); }).catch(() => {});
function setTabEntry(tabId, id) {
  if (id) tabEntry.set(tabId, id); else tabEntry.delete(tabId);
  chrome.storage.session.set({ trail_tabs: Object.fromEntries(tabEntry) }).catch(() => {});
  reportTab();
}
chrome.webNavigation.onCreatedNavigationTarget.addListener(async (d) => { await tabEntryReady; if (tabEntry.has(d.sourceTabId) && !tabEntry.has(d.tabId)) setTabEntry(d.tabId, tabEntry.get(d.sourceTabId)); });
chrome.webNavigation.onCommitted.addListener((d) => {
  if (d.frameId === 0 && /^(typed|auto_bookmark|start_page|keyword)$/.test(d.transitionType) && !searchQueryOf(d.url) && !/forward_back/.test((d.transitionQualifiers || []).join())) setTabEntry(d.tabId, "");
});
chrome.tabs.onRemoved.addListener((tabId) => setTabEntry(tabId, ""));
// A click on a link to a search or a video is evidence: no model has to guess what led there.
const trailClicks = [];
const targetOf = (url) => {
  try { const u = new URL(url); if (/(^|\.)youtube\.com$/.test(u.hostname) && u.searchParams.get("v")) return "v:" + u.searchParams.get("v"); } catch (_) { return ""; }
  const sq = searchQueryOf(url);
  return sq && sq.q ? "q:" + sq.q : "";
};
function clickedFrom(url) {
  const t = targetOf(url), c = t && trailClicks.find((x) => x.t === t && Date.now() - x.at < 90000);   // a video is entered only after it played a while
  return c ? c.from : "";
}
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || !sender.tab || (msg.type !== "TRAIL_CLICK" && msg.type !== "TRAIL_TIME")) return false;
  tabEntryReady.then(() => {
    const id = tabEntry.get(sender.tab.id);
    if (!id) return;
    if (msg.type === "TRAIL_TIME") return focusPost("/api/focus/trail_time", { id, s: msg.s, private: !!sender.tab.incognito });
    const t = targetOf(msg.href);
    if (t.startsWith("v:") && !/^\/(results|watch)/.test(new URL(sender.tab.url).pathname)) return;   // YouTube's own front page led there, not the last search
    if (t && t !== targetOf(sender.tab.url)) { trailClicks.unshift({ t, from: id, at: Date.now() }); trailClicks.length = Math.min(trailClicks.length, 20); }
  });
  return false;
});
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg && msg.type === "TRAIL_PULL") { reply((sender.tab && trailNow.get(sender.tab.id)) || {}); return false; }
  if (!msg || msg.type !== "TRAIL_GO") return false;
  (async () => {
    if (msg.page === "day") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/day" + (/^\d{4}-\d\d-\d\d$/.test(msg.day || "") ? "#" + msg.day : "") }); return reply({ ok: true }); }
    if (msg.page === "trail") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/trail" + (/^\d{4}-\d\d-\d\d$/.test(msg.day || "") ? "#" + msg.day : "") }); return reply({ ok: true }); }
    if (msg.page === "record") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/record" }); return reply({ ok: true }); }
    if (msg.page === "word") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/word" }); return reply({ ok: true }); }
    if (msg.page === "chats") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/chats" + (/^[0-9a-f]{16}$/.test(msg.conv || "") ? "#" + msg.conv : "") }); return reply({ ok: true }); }
    if (msg.page === "parked") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/parked" }); return reply({ ok: true }); }
    if (msg.page === "data") { await chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/data" }); return reply({ ok: true }); }
    if (msg.page === "search") {     // a parked thought: look it up with the search engine this tab uses
      const at = { bing: "https://www.bing.com/search?q=", duckduckgo: "https://duckduckgo.com/?q=", brave: "https://search.brave.com/search?q=" }[(searchQueryOf((sender.tab || {}).url || "") || {}).engine] || "https://www.google.com/search?q=";
      await chrome.tabs.create({ url: at + encodeURIComponent(String(msg.text || "").slice(0, 200)) }); return reply({ ok: true });
    }
    const { trail_urls: u = {} } = await chrome.storage.session.get("trail_urls");
    if (!u[msg.id] || !sender.tab) return reply({ ok: false });
    await chrome.tabs.update(sender.tab.id, { url: u[msg.id] });
    reply({ ok: true });
  })();
  return true;
});

// ---- Search drift against today's focus (tester switch focus_search) ----
// Google AI Mode (udm=50) follow-ups change the URL's q, so they are
// judged here too, as a chat thread keyed by the tab.
const ENGINE = { google: "Google", bing: "Bing", duckduckgo: "DuckDuckGo", brave: "Brave", youtube: "YouTube" };
const lastFocusQuery = new Map();
let goalPresence = { at: 0, has: false };
// An active goal automatically upgrades default watch-only search checks to gentle
// prompting. Explicitly switching that surface off remains an opt-out.
async function hasActiveFocusGoal() {
  if (Date.now() - goalPresence.at < 10000) return goalPresence.has;
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  try {
    const r = await fetch(base + "/api/focus", { cache: "no-store" });
    if (r.ok) {
      const d = await r.json();
      goalPresence = { at: Date.now(), has: Array.isArray(d.goals) && d.goals.length > 0 };
      return goalPresence.has;
    }
  } catch (_) { /* no live snapshot: do not invent a goal */ }
  return goalPresence.has && Date.now() - goalPresence.at < 60000;
}
// Tab numbers start again with the browser: without the session's own mark two days' Google AI threads became one chat.
async function tabKey(tabId) {
  let { session_mark: m } = await chrome.storage.session.get("session_mark");
  if (!m) { m = crypto.randomUUID().slice(0, 8); await chrome.storage.session.set({ session_mark: m }); }
  return "tab" + tabId + "." + m;
}
chrome.tabs.onUpdated.addListener((tabId, info, tab) => {
  const url = info.url || (info.status === "loading" ? tab.url : null);
  if (!url || url.startsWith(chrome.runtime.getURL(""))) return;
  const sq = searchQueryOf(url);
  if (!sq || !sq.q || lastFocusQuery.get(tabId) === sq.q || lastTurnAt.get(tabId) === sq.q) return;
  lastTurnAt.delete(tabId);
  followSearch(tabId, url, tab, sq);
});
// A follow-up in Google AI Mode: the address keeps the first question (google_ai_watch.js reads the page).
const lastTurnAt = new Map();      // tab -> the first question, so that it is not read as new when the address changes in some other part
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || msg.type !== "AI_TURN" || !sender.tab) return;
  const at = searchQueryOf(sender.tab.url || msg.url), q = String(msg.q || "").trim();
  if (q.length < 2) return;
  if (at && at.q) lastTurnAt.set(sender.tab.id, at.q);
  followSearch(sender.tab.id, msg.url, sender.tab, { engine: "google", q });
});
async function followSearch(tabId, url, tab, sq) {
  lastFocusQuery.set(tabId, sq.q);
  const t = await getTester();
  const aiMode = sq.engine === "google" && /[?&]udm=50(&|$)/.test(url);
  const configured = levelOf(t, aiMode ? "chat_guard" : "focus_search");
  const activeGoal = await hasActiveFocusGoal();
  const goalAutoPrompt = activeGoal && configured === "watch";
  const lvl = goalAutoPrompt ? "on" : configured;
  const pill = levelOf(t, "checklist_overlay") !== "off" && levelOf(t, "springboard") !== "off";
  if (lvl === "off" && !pill) return;
  const surface = aiMode ? "chat" : "search", key = await tabKey(tabId), priv = !!tab.incognito;
  const st = { place: aiMode ? "Google AI" : ENGINE[sq.engine] + " search", query: sq.q };
  const tell = (x) => { if (pill && lastFocusQuery.get(tabId) === sq.q) tellPill(tabId, { ...st, ...x }); };
  let id = "";
  if (pill) {   // first the topic (local, quick), then the slower comparison with the goals
    tell({ phase: "reading" });
    const a = await focusPost("/api/focus/trail_add", { text: sq.q, surface, key, place: st.place, private: priv, url, came_from: clickedFrom(url) });
    if (a.entry) { id = a.entry.id; setTabEntry(tabId, id); await rememberPlace(id, url); }
    tell(!a.ok ? { phase: "done", error: a.error } : a.hidden ? { phase: "done", hidden: true } : { phase: "checking", trail: a });
  }
  if (lvl === "off") { if (id) tell({ phase: "done", trail: await focusPost("/api/focus/trail_none", { id, private: priv }) }); return; }
  const j = await focusPost("/api/focus/judge", { text: sq.q, kind: surface, surface, key, trail_id: id, private: priv });
  if (id) {
    if (j.ok) tell({ phase: "done", trail: j.trail, quiet: j.action === "remind" || j.granted });
    else tell({ phase: "done", error: j.error, trail: await focusPost("/api/focus/trail_none", { id, private: priv }) });
  }
  if (j.ok) await chrome.storage.local.set({ dhriti_last_focus_search: { at: Date.now(), engine: aiMode ? "google-ai" : sq.engine, query: sq.q, ...j } });
  if (!j.ok || j.action !== "remind") return;
  const title = aiMode ? `${j.tracker.off_in_a_row} Google AI questions in a row, not about your goals`
    : `${j.tracker.off_in_a_row} searches in a row, not about your goals`;
  if (lvl === "watch") { queueWatch(aiMode ? "chat_guard" : "focus_search", "would prompt: " + title, ""); return; }
  const show = () => chrome.tabs.sendMessage(tabId, { type: "FOCUS_PROMPT", opts: {
    mode: aiMode || goalAutoPrompt ? "banner" : "cover", surface: aiMode ? "chat" : "search", title,
    why: `Today: ${(j.trail_goals || []).join(", ") || "your goals"}.${/^far from/.test(j.why || "") ? "" : " This one: " + j.why + "."}`, suggest: sq.q, onFocusHash: j.text_sha256, grantMinutes: 10,
    backLabel: aiMode || goalAutoPrompt ? "Dismiss" : "Back" } }, () => void chrome.runtime.lastError);
  setTimeout(show, 1200);   // the page's content scripts load first
}
chrome.tabs.onRemoved.addListener((tabId) => { lastFocusQuery.delete(tabId); lastTurnAt.delete(tabId); trailNow.delete(tabId); });

syncAndApply();


// ---- Page check after you land (tester switch page_check) --------------
// Content script page_check.js sends what the page says about itself; the
// daemon's intent model judges it. On "on": wall the tab (history replaced)
// and remember the site as a DNR redirect (ids 9100+), unless it is a big
// general site, where only that page is walled.
const PAGE_RULE_BASE = 9100;
const GENERAL_SITES = /(^|\.)(google\.[a-z.]+|youtube\.com|reddit\.com|x\.com|twitter\.com|facebook\.com|instagram\.com|wikipedia\.org|bing\.com|duckduckgo\.com|yahoo\.com|github\.com|medium\.com|pinterest\.[a-z.]+)$/;
async function pageCheck(tab, msg) {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  const t = await getTester();
  // your listed words alone: while paused, and when the model does not answer
  const byList = async (otherwise) => {
    let h = ""; try { h = new URL(msg.url).hostname.replace(/^www\./, ""); } catch (_) { return { ok: false }; }
    const { dhriti_ok_sites: fine = [] } = await chrome.storage.local.get("dhriti_ok_sites");
    if (GENERAL_SITES.test(h) || hostIn(h, fine)) return { ok: true, verdict: "allow", reason: "general or allowed site" };
    const hit = await listedHit(t, { text: msg.text });
    if (!hit) return otherwise;
    wallTab(tab.id, h, "page check · " + hit, { f: "page_check", o: msg.url, src: "model" });
    return { ok: true, verdict: "block", reason: hit };
  };
  if (t.paused) return byList({ ok: true, verdict: "allow", reason: "paused" });
  let res;
  try {
    const r = await fetch(base + "/api/intent/check", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: msg.text, engine: "page", private: !!tab.incognito, url: msg.url }) });
    res = await r.json();
    if (!r.ok) throw new Error(res.error || r.status);
  } catch (_) { return msg.level === "on" ? byList({ ok: false }) : { ok: false }; }
  if (res.verdict !== "block") return res;
  let hostName = "";
  try { hostName = new URL(msg.url).hostname.replace(/^www\./, ""); } catch (_) {}
  // big general sites (YouTube, Google, Reddit...) mix good and bad links on one page:
  // never wall the whole site from page text; search/chain/image checks cover them
  if (!hostName || GENERAL_SITES.test(hostName)) return { ok: true, verdict: "allow", reason: "general site" };
  const { dhriti_ok_sites: fine = [] } = await chrome.storage.local.get("dhriti_ok_sites");
  if (hostIn(hostName, fine)) return { ok: true, verdict: "allow", reason: "you called this site a wrong block" };
  if (msg.level === "watch") { queueWatch("page_check", `would wall ${hostName} (${res.reason}, margin ${res.adult_margin})`, hostName); return res; }
  if (hostName && !GENERAL_SITES.test(hostName)) await rememberBadSite(hostName);
  wallTab(tab.id, hostName || "page", `page check after landing · ${res.reason}`,
    { f: "page_check", cid: res.check_id || "", o: msg.url, src: "model" });
  return res;
}
async function rememberBadSite(h) {
  const { dhriti_bad_sites: list = [] } = await chrome.storage.local.get("dhriti_bad_sites");
  if (!list.includes(h)) list.push(h);
  if ((await getTester()).mark) return;       // a site met while testing is not remembered as bad
  await chrome.storage.local.set({ dhriti_bad_sites: list.slice(-400) });
  await applyBadSiteRules();
}
async function applyBadSiteRules() {
  if (await isDhritiStopped()) { await clearAllDynamicRules(); return; }
  const { dhriti_bad_sites: list = [] } = await chrome.storage.local.get("dhriti_bad_sites");
  const t = await getTester();
  const on = levelOf(t, "page_check") === "on" && !t.mark;
  const add = on ? list.filter((h) => !GENERAL_SITES.test(h)).slice(0, 400).map((h, i) => ({ id: PAGE_RULE_BASE + i, priority: 2,
    action: { type: "redirect", redirect: { regexSubstitution: chrome.runtime.getURL("blocked.html") + "?f=page_check&src=model&r=" + encodeURIComponent("remembered site · an earlier page check found it explicit") + String.raw`&u=\0` } },
    condition: { regexFilter: "^https?://.*", requestDomains: [h], resourceTypes: ["main_frame"] } })) : [];
  let owned = [];
  try { owned = (await chrome.declarativeNetRequest.getDynamicRules()).map((r) => r.id).filter((id) => id >= PAGE_RULE_BASE && id < PAGE_RULE_BASE + 400); } catch (_) {}
  try { await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: owned, addRules: add }); } catch (e) { console.warn("bad-site rules", e); }
}
chrome.runtime.onStartup.addListener(() => applyBadSiteRules());

// ---- The operator's block list (tester switch block_list) ----------------
// Sites from <home>/blocklist.txt, fetched from the daemon and cached, so a
// dead daemon keeps blocking. The wall never names the site. Locked: the
// pause does not lift it; turning it off needs the typing lock.
const LIST_RULE_BASE = 9500, LIST_RULE_MAX = 400;
const WORD_RULE_BASE = 20000, WORD_RULE_MAX = 900;       // listed words anywhere in an address (dhriti/word_rules.py)
const WORD_WHY = "your locked list · a word on it is in this address";
const LIST_WHY = "your locked list · this site is on it";
const SINK_WHY = "your locked list · you listed this site as a time sink";
// Dhriti Guard's Windows rules act before the extension's, and the browser then shows
// its own page ("Your organization doesn't allow..."), which explains nothing. Put
// Dhriti's explained page there instead. With the extension off, only the browser's page is left.
async function explainPolicyBlock(tabId, url) {
  const { dhriti_list_sites: list = [], dhriti_sink_sites: sinks = [] } = await chrome.storage.local.get(["dhriti_list_sites", "dhriti_sink_sites"]);
  let host = ""; try { host = new URL(url).hostname; } catch (_) { return; }
  const t = await getTester(), listOn = lockedOn(t, "block_list");
  const timed = (await timedGet()).sites.some((s) => inSite(url, s.site));
  if (t.mark) {        // the browser itself refuses it: there is no page to put a frame on
    focusPost("/api/record/seen", { wall: "Windows part: this address is refused by the browser", mark: true, url, q: (searchQueryOf(url) || {}).q || "", private: !!(await chrome.tabs.get(tabId).catch(() => ({}))).incognito });
    const stay = TIMED_GATE + "?held=1&test=1&u=" + url;
    for (let i = 0; i < 4; i++) {        // the browser's own page still comes in and can win the race
      await new Promise((ok) => setTimeout(ok, 400));
      const now = await chrome.tabs.get(tabId).catch(() => null);
      if (!now || (now.url || "").startsWith(TIMED_GATE)) return;
      await chrome.tabs.update(tabId, { url: stay }).catch(() => {});
    }
    return;
  }
  if (lockedOn(t, "image_search_block") && IMG_PATTERNS.some((re) => new RegExp(re, "i").test(url))) return wallTab(tabId, host, IMAGE_WHY, { f: "image_search_block" });
  if (!timed && listOn && hostIn(host, sinks)) return wallTab(tabId, host, SINK_WHY, { f: "sink" });
  if (!timed && listOn && hostIn(host, list)) return wallTab(tabId, "list", LIST_WHY, { f: "block_list" });
  // Dhriti does not block this now, but the browser refuses it: it keeps its copy of the
  // Windows rules for up to 15 minutes. timegate.html says so and opens the site once it can.
  const gate = TIMED_GATE + "?held=1&u=" + url;
  chrome.scripting.executeScript({ target: { tabId }, func: (u) => location.replace(u), args: [gate] }).catch(() => chrome.tabs.update(tabId, { url: gate }).catch(() => {}));
}
chrome.webNavigation.onErrorOccurred.addListener((d) => {
  if (d.frameId === 0 && /ERR_BLOCKED_BY_ADMINISTRATOR/.test(d.error || "")) explainPolicyBlock(d.tabId, d.url);
});
// A tab refused before this worker was awake (first moments of a private window, or
// before an extension update) still shows the bare page: explain it now. Only the
// browser's own error page has no document a script can run in.
(async () => {
  for (const tab of await chrome.tabs.query({ url: ["http://*/*", "https://*/*"] })) {
    try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => 1 }); }
    catch (_) { explainPolicyBlock(tab.id, tab.url); }
  }
})();
async function applyListRules() {
  if (await isDhritiStopped()) { await clearAllDynamicRules(); return; }
  await applyTimedRules();
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  try {
    const r = await fetch(base + "/api/intent/blocklist_sites", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    if (r.ok) {
      const j = await r.json();
      await chrome.storage.local.set({ dhriti_list_sites: [...(j.sites || []), ...(j.distraction_sites || [])], dhriti_sink_sites: j.distraction_sites || [],
        ...(j.word_rules ? { dhriti_word_rules: j.word_rules, dhriti_word_full: j.word_full || [], dhriti_word_tests: j.word_tests || [], dhriti_harmless: j.harmless || [] } : {}) });
    }
  } catch (_) {}
  const { dhriti_list_sites: list = [], dhriti_sink_sites: sinks = [] } = await chrome.storage.local.get(["dhriti_list_sites", "dhriti_sink_sites"]);
  const t = await getTester();
  // locked like the image block: pause does not lift it; off only via the typing lock on the tester page
  const on = stops(t, "block_list");
  const wall = { type: "redirect", redirect: { extensionPath: "/blocked.html?r=" + encodeURIComponent(LIST_WHY) + "&u=list" } };
  const wallNamed = { type: "redirect", redirect: { regexSubstitution: chrome.runtime.getURL("blocked.html") + "?f=sink&r=" + encodeURIComponent(SINK_WHY) + String.raw`&u=\0` } };
  const conds = list.map((h) => (sinks.includes(h) ? { regexFilter: "^https?://.*", requestDomains: [h], resourceTypes: ["main_frame"] }
    : { requestDomains: [h], resourceTypes: ["main_frame", "sub_frame"] }));
  const add = on ? conds.slice(0, LIST_RULE_MAX).map((condition, i) => ({ id: LIST_RULE_BASE + i, priority: 3, action: condition.regexFilter ? wallNamed : wall, condition })) : [];
  let owned = [];
  try { owned = (await chrome.declarativeNetRequest.getDynamicRules()).map((r) => r.id).filter((id) => id >= LIST_RULE_BASE && id < LIST_RULE_BASE + LIST_RULE_MAX); } catch (_) {}
  try { await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: owned, addRules: add }); } catch (e) { console.warn("list rules", e); }
  await applyWordRules(t, on);
}
// The browser itself stops these before anything loads: no page, no waiting, no program needed.
async function applyWordRules(t, on) {
  if (await isDhritiStopped()) { await clearAllDynamicRules(); return; }
  const { dhriti_word_rules: words = [] } = await chrome.storage.local.get("dhriti_word_rules");
  const skip = [...new Set([...t.never, ...NEVER_BLOCK_FALLBACK])].filter((h) => /^[a-z0-9.-]+$/.test(h));      // AI chats are never walled
  const wall = { type: "redirect", redirect: { extensionPath: "/blocked.html?f=word&r=" + encodeURIComponent(WORD_WHY) + "&u=list" } };
  const sig = JSON.stringify([on, skip.sort(), words]);
  const now = (await chrome.declarativeNetRequest.getDynamicRules()).map((r) => r.id).filter((id) => id >= WORD_RULE_BASE && id < WORD_RULE_BASE + WORD_RULE_MAX);
  const { dhriti_word_state: was = {} } = await chrome.storage.local.get("dhriti_word_state");
  if (was.sig === sig && was.count === now.length) return;        // several hundred rules: only touched when something changed
  const add = [];
  let refused = Math.max(0, words.length - WORD_RULE_MAX);
  for (const re of on ? words.slice(0, WORD_RULE_MAX) : []) {
    if (!(await chrome.declarativeNetRequest.isRegexSupported({ regex: re, isCaseSensitive: false })).isSupported) { refused++; continue; }
    add.push({ id: WORD_RULE_BASE + add.length, priority: 4, action: wall,
      condition: { regexFilter: re, isUrlFilterCaseSensitive: false, resourceTypes: ["main_frame"], excludedRequestDomains: skip } });
  }
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: now, addRules: add });
  await chrome.storage.local.set({ dhriti_word_state: { sig, count: add.length, refused } });     // the self-check tells what was refused
}
// What the browser's rules cannot see: letters written as %68, pages that change their address without
// loading (YouTube, Reddit, X), and disguised spellings in any site's own search box.
async function addressCheck(d) {
  if (d.frameId !== 0 || !/^https?:/.test(d.url)) return;
  if (await isDhritiStopped()) return;
  const t = await getTester(), u = new URL(d.url);
  if (!lockedOn(t, "block_list") || hostIn(u.hostname, t.never.concat(NEVER_BLOCK_FALLBACK))) return;
  let plain = d.url; for (let i = 0; i < 2; i++) { try { plain = decodeURIComponent(plain.replace(/\+/g, " ")); } catch (_) { break; } }
  const { dhriti_word_rules: words = [], dhriti_word_full: full = [] } = await chrome.storage.local.get(["dhriti_word_rules", "dhriti_word_full"]);
  if (words.concat(full).some((re) => new RegExp(re, "i").test(plain))) return wallTab(d.tabId, "list", WORD_WHY, { f: "word" });
  if (searchQueryOf(d.url)) return;     // checked with the model already
  for (const k of ["q", "query", "search", "search_query", "keyword", "keywords", "k", "text", "p", "wd", "s", "term"]) {
    const v = (u.searchParams.get(k) || "").trim();
    if (v.length > 2 && v.length < 200 && await listedHit(t, { text: v })) return wallTab(d.tabId, "list", WORD_WHY, { f: "word" });
  }
}
chrome.webNavigation.onCommitted.addListener((d) => addressCheck(d).catch(() => {}));
chrome.webNavigation.onHistoryStateUpdated.addListener((d) => addressCheck(d).catch(() => {}));
// On the big sites a video's or a post's address says nothing: there a listed word in the title counts. No daemon needed.
const TITLE_SITES = /(^|\.)(youtube\.com|reddit\.com|x\.com|twitter\.com|facebook\.com|instagram\.com|tumblr\.com|pinterest\.[a-z.]+)$/;
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (!info.title || !/^https?:/.test(tab.url || "") || !TITLE_SITES.test(new URL(tab.url).hostname)) return;
  if (await isDhritiStopped()) return;
  if (!lockedOn(await getTester(), "block_list")) return;
  const { dhriti_word_rules: words = [], dhriti_word_full: full = [] } = await chrome.storage.local.get(["dhriti_word_rules", "dhriti_word_full"]);
  const line = " " + info.title.normalize("NFKD").replace(/[\u0300-\u036f]/g, "") + " ";
  if (words.concat(full).some((re) => new RegExp(re, "i").test(line))) wallTab(tabId, "list", WORD_WHY, { f: "word" });
});
// ---- Timed sites ([timed_sites] in blocklist.txt) -------------------------
// Visiting one shows timegate.html, which asks how many minutes. Open times and
// the per-site off switch are kept here, so a stopped daemon never traps anyone.
// Not part of the locked list: pause and the off switch lift it at once.
const TIMED_RULE_BASE = 9900, TIMED_RULE_MAX = 50;
const TIMED_GATE = chrome.runtime.getURL("timegate.html");
const inSite = (url, site) => { try { const u = new URL(url); return /^https?:$/.test(u.protocol) && (u.hostname === site || u.hostname.endsWith("." + site)); } catch (_) { return false; } };
const timedGet = async () => { const { dhriti_timed2: t = {} } = await chrome.storage.local.get("dhriti_timed2"); return { sites: [], log: [], off: [], ...t }; };
const timedSet = (t) => chrome.storage.local.set({ dhriti_timed2: t });
const timedOpenNow = (t, site) => t.log.find((o) => o.site === site && o.until > Date.now());
let timedChain = Promise.resolve();   // one change at a time
function timedDo(fn) { const p = timedChain.then(fn); timedChain = p.catch((e) => console.warn("timed sites", e)); return p; }
const applyTimedRules = () => timedDo(applyTimedNow).catch(() => {});
async function timedDaemon(path, body) {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  const r = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}), signal: AbortSignal.timeout(5000) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || "HTTP " + r.status);
  return j;
}
async function applyTimedNow(fresh) {
  if (!fresh) { try { fresh = await timedDaemon("/api/intent/timed"); } catch (_) {} }
  const t = await timedGet();
  if (fresh && fresh.sites) t.sites = fresh.sites;
  t.log = t.log.filter((o) => o.until > Date.now() - 2 * 86400000);
  await timedSet(t);
  const paused = await effectivePaused() || (await getTester()).mark;
  const asking = paused ? [] : t.sites.filter((s) => !s.waiting && !t.off.includes(s.site) && !timedOpenNow(t, s.site));
  const add = asking.slice(0, TIMED_RULE_MAX).map((s, i) => ({ id: TIMED_RULE_BASE + i, priority: 3,
    action: { type: "redirect", redirect: { regexSubstitution: TIMED_GATE + String.raw`?u=\0` } },
    condition: { regexFilter: String.raw`^https?://([a-z0-9-]+\.)*` + s.site.replace(/\./g, String.raw`\.`) + "([:/?#].*)?$", resourceTypes: ["main_frame"] } }));
  const owned = (await chrome.declarativeNetRequest.getDynamicRules()).map((r) => r.id).filter((id) => id >= TIMED_RULE_BASE && id < TIMED_RULE_BASE + TIMED_RULE_MAX);
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: owned, addRules: add });
  for (const s of asking) {   // pages still open when the minutes end
    const last = t.log.filter((o) => o.site === s.site).pop();
    const over = last && Date.now() - last.until < 90000 ? `over=${Math.max(1, Math.round((last.until - last.at) / 60000))}&` : "";
    for (const tab of await chrome.tabs.query({ url: `*://*.${s.site}/*` })) {
      const url = TIMED_GATE + "?" + over + "u=" + tab.url;
      try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: (u) => location.replace(u), args: [url] }); }
      catch (_) { chrome.tabs.update(tab.id, { url }).catch(() => {}); }
    }
  }
  for (const s of t.sites) {
    const o = asking.includes(s) || paused || t.off.includes(s.site) ? null : timedOpenNow(t, s.site);
    const end = "dhriti-timed-end|" + s.site, soon = "dhriti-timed-soon|" + s.site;
    if (o) chrome.alarms.create(end, { when: o.until + 500 }); else chrome.alarms.clear(end);
    if (o && o.until - Date.now() > 125000) chrome.alarms.create(soon, { when: o.until - 120000 }); else chrome.alarms.clear(soon);
  }
}
async function timedView(hereUrl) {
  const t = await timedGet(), paused = await effectivePaused() || (await getTester()).mark, now = Date.now(), day = new Date().setHours(0, 0, 0, 0);
  const sites = t.sites.map((s) => {
    const today = t.log.filter((o) => o.site === s.site && Math.min(o.until, now) > day);
    const o = timedOpenNow(t, s.site), off = t.off.includes(s.site);
    return { ...s, off, paused, until: o ? o.until : 0, asking: !paused && !off && !o && !s.waiting, times_today: today.length,
      minutes_today: Math.round(today.reduce((n, x) => n + Math.min(x.until, now) - Math.max(x.at, day), 0) / 60000) };
  });
  const here = sites.find((s) => inSite(hereUrl || "", s.site));
  return { ok: true, sites, here: here ? here.site : "" };
}
async function recheckTimedTab(tabId, url) {
  if (!tabId || !url || !/^https?:/.test(url)) return;
  try {
    const t = await timedGet();
    const paused = await effectivePaused() || (await getTester()).mark;
    if (paused) return;
    const hit = t.sites.find((s) => !s.waiting && !t.off.includes(s.site) && !timedOpenNow(t, s.site) && inSite(url, s.site));
    if (!hit) return;
    const gate = TIMED_GATE + "?u=" + encodeURIComponent(url);
    try { await chrome.scripting.executeScript({ target: { tabId }, func: (u) => location.replace(u), args: [gate] }); }
    catch (_) { chrome.tabs.update(tabId, { url: gate }).catch(() => {}); }
  } catch (_) {}
}
async function ensurePillOnTab(tabId, url) {
  if (!tabId || !/^https?:/.test(url || "")) return;
  try {
    if (await isDhritiStopped()) return;
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    const dp = await fetch(base + "/api/pill/desktop", { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"action":"status"}' }).then((r) => r.json()).catch(() => null);
    if (dp && dp.running) {
      chrome.tabs.sendMessage(tabId, { type: "PILL_HIDE" }, () => void chrome.runtime.lastError);
      return;
    }
    chrome.tabs.sendMessage(tabId, { type: "PILL_PING" }, async (r) => {
      if (chrome.runtime.lastError) {
        try {
          await chrome.scripting.executeScript({ target: { tabId, allFrames: false }, files: ["features.js", "focus_bar.js"] });
          chrome.tabs.sendMessage(tabId, { type: "PILL_SHOW" }, () => void chrome.runtime.lastError);
        } catch (_) { /* chrome:// or restricted page */ }
      } else if (r && !r.visible && !r.suppressed) {
        chrome.tabs.sendMessage(tabId, { type: "PILL_SHOW" }, () => void chrome.runtime.lastError);
      }
    });
  } catch (_) {}
}
function reportPillPrivacy(isPrivate) {
  try {
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    fetch(base + "/api/pill/desktop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "status", private: !!isPrivate }),
    }).catch(() => {});
  } catch (_) {}
}
chrome.tabs.onActivated.addListener(({ tabId }) => {
  chrome.tabs.get(tabId, (tab) => {
    void chrome.runtime.lastError;
    if (tab) reportPillPrivacy(!!tab.incognito);
    if (tab && tab.url) {
      recheckTimedTab(tabId, tab.url);
      ensurePillOnTab(tabId, tab.url);
    }
  });
});
chrome.windows.onFocusChanged.addListener((winId) => {
  if (winId === chrome.windows.WINDOW_ID_NONE) return;
  chrome.windows.get(winId, { populate: false }, (w) => {
    void chrome.runtime.lastError;
    if (w) reportPillPrivacy(!!w.incognito);
  });
});
chrome.webNavigation.onCommitted.addListener((d) => {
  if (d.frameId === 0 && d.url && (d.transitionQualifiers || []).includes("forward_back")) recheckTimedTab(d.tabId, d.url);
});
chrome.alarms.onAlarm.addListener(async (a) => {
  const [kind, site] = a.name.split("|");
  if (kind === "dhriti-grant-end") {
    try {
      const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
      if (tab && tab.id && /^https?:/.test(tab.url || "")) {
        chrome.tabs.sendMessage(tab.id, {
          type: "FOCUS_PROMPT",
          opts: {
            mode: "banner",
            surface: site || "search",
            title: "Your allowed time is up",
            reason: "The extra minutes you asked for have ended. Return to your goal, or take another bounded allowance.",
            grantMinutes: 10,
            backLabel: "Back",
          },
        }, () => void chrome.runtime.lastError);
      }
    } catch (_) {}
    return;
  }
  if (kind === "dhriti-timed-end") applyTimedRules();
  if (kind !== "dhriti-timed-soon") return;
  for (const t of await chrome.tabs.query({ url: `*://*.${site}/*` })) {
    chrome.scripting.executeScript({ target: { tabId: t.id }, args: [site], func: (name) => {
      const d = document.createElement("div");
      d.setAttribute("role", "status");
      // Unified Dhriti · Steward parchment aesthetic (matches timegate.html & Butler toast).
      d.style.cssText = "all:initial;box-sizing:border-box;position:fixed;right:18px;bottom:18px;z-index:2147483646;display:flex;gap:12px;align-items:center;background:#f4f0e6;color:#21392f;border:1px solid #cbbd9f;border-left:4px solid #a47b3f;border-radius:5px;padding:12px 15px;box-shadow:0 14px 36px rgba(20,34,27,.24);font:14px/1.45 Georgia,serif;zoom:1;";
      const say = document.createElement("span"); say.textContent = `A moment, Sir — ${name}: 2 minutes left.`;
      const more = document.createElement("button"); more.textContent = "+10 min";
      more.style.cssText = "font:600 11px/1.3 system-ui,sans-serif;color:#f8f4e9;background:#244b3d;border:1px solid #244b3d;border-radius:4px;padding:6px 10px;cursor:pointer;";
      more.onclick = () => chrome.runtime.sendMessage({ type: "TIMED_OPEN", site: name, minutes: 10 }, (r) => { void chrome.runtime.lastError; say.textContent = r && r.ok ? "10 minutes added." : "Not added. Reload the page."; more.remove(); setTimeout(() => d.remove(), 3000); });
      d.append(say, more); document.documentElement.append(d); setTimeout(() => d.remove(), 110000);
    } }).catch(() => {});
  }
});
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg && msg.type === "GRANT_ALARM") {
    const surface = String(msg.surface || "search").slice(0, 20);
    const mins = Math.max(1, Math.min(60, Number(msg.minutes) || 10));
    chrome.alarms.create("dhriti-grant-end|" + surface, { delayInMinutes: mins });
    sendResponse({ ok: true });
    return;
  }
  if (!msg || !/^TIMED_(STATE|OPEN|CLOSE|ASK|ADD|REMOVE)$/.test(msg.type)) return;
  (async () => {
    try {
      if (msg.type === "TIMED_STATE") { await applyTimedRules(); return sendResponse(await timedView(msg.url)); }
      await timedDo(async () => {
        if (msg.type === "TIMED_ADD" || msg.type === "TIMED_REMOVE") {
          let j;
          try { j = await timedDaemon(msg.type === "TIMED_ADD" ? "/api/intent/timed_add" : "/api/intent/timed_remove", { site: msg.site }); }
          catch (e) { throw new Error(e.name === "TypeError" || e.name === "TimeoutError" ? "Dhriti's background program is not running; use Connect / repair" : e.message); }
          return applyTimedNow(j);
        }
        const t = await timedGet();
        if (!t.sites.some((s) => s.site === msg.site)) throw new Error("not on the timed list");
        const now = Date.now(), o = timedOpenNow(t, msg.site);
        if (msg.type === "TIMED_OPEN") {
          const m = Math.round(Number(msg.minutes));
          if (!(m >= 1 && m <= 600)) throw new Error("minutes must be 1 to 600");
          if (o) o.until += m * 60000; else t.log.push({ site: msg.site, at: now, until: now + m * 60000 });
        } else if (msg.type === "TIMED_CLOSE") { if (o) o.until = now; }
        else { t.off = t.off.filter((x) => x !== msg.site); if (!msg.ask) t.off.push(msg.site); }
        await timedSet(t);
        await applyTimedNow({ sites: t.sites });
      });
      // other tabs already waiting on the question move on by themselves
      if (msg.type !== "TIMED_CLOSE") for (const g of await chrome.tabs.query({})) {
        if ((g.url || "").startsWith(TIMED_GATE) && !(sender.tab && sender.tab.id === g.id)) chrome.tabs.reload(g.id).catch(() => {});
      }
      sendResponse(await timedView());
    } catch (e) { sendResponse({ ok: false, error: e.message || String(e) }); }
  })();
  return true;
});

chrome.runtime.onStartup.addListener(() => applyListRules());
chrome.runtime.onInstalled.addListener(() => applyListRules());
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "dhriti-connect") applyListRules(); });
chrome.tabs.onUpdated.addListener(async (_id, info) => {
  if (!info.url) return;
  const t = await getTester();
  if (levelOf(t, "block_list") !== "watch") return;
  let h = ""; try { h = new URL(info.url).hostname.replace(/^www\./, ""); } catch (_) { return; }
  const { dhriti_list_sites: list = [] } = await chrome.storage.local.get("dhriti_list_sites");
  if (list.some((d) => h === d || h.endsWith("." + d))) queueWatch("block_list", "would wall a listed site", "list");
});

// ------------------------------------------------------------ promises (the mast)
// Tied by the operator on /word (dhriti/promises.py). The rules carry the operator's own list and end by the
// stored time, so they hold and end also when the daemon is down, and a pause does not lift them.
const PROMISE_RULE_BASE = 40000, PROMISE_RULE_MAX = 40;
const promisesHeld = (ps) => (ps || []).filter((p) => p.on && p.until * 1000 > Date.now() && !(p.open * 1000 > Date.now()));
let promiseWork = Promise.resolve();
const applyPromises = (fresh) => (promiseWork = promiseWork.then(() => applyPromisesNow(fresh)).catch(() => {}));
async function wordPost(path, body) {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  const r = await fetch(base + "/api/word/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}), signal: AbortSignal.timeout(20000) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Dhriti did not answer");
  return j;
}
async function applyPromisesNow(fresh) {
  if (await isDhritiStopped()) { await clearAllDynamicRules(); return; }
  if (!fresh) { try { fresh = (await wordPost("promises")).promises; } catch (_) {} }
  if (fresh) await chrome.storage.local.set({ dhriti_promises: fresh });
  const { dhriti_promises: ps = [] } = await chrome.storage.local.get("dhriti_promises"), held = promisesHeld(ps).slice(0, PROMISE_RULE_MAX);
  const add = held.map((p, i) => ({ id: PROMISE_RULE_BASE + i, priority: 50,
    action: { type: "redirect", redirect: { regexSubstitution: chrome.runtime.getURL("blocked.html") + `?f=promise&pid=${p.id}` + String.raw`&u=\0` } },
    condition: { regexFilter: "^https?://.*", requestDomains: p.sites, resourceTypes: ["main_frame"] } }));
  const now = (await chrome.declarativeNetRequest.getDynamicRules()).filter((r) => r.id >= PROMISE_RULE_BASE && r.id < PROMISE_RULE_BASE + PROMISE_RULE_MAX);
  const same = JSON.stringify(now.map((r) => [r.id, r.action.redirect.regexSubstitution, r.condition.requestDomains])) === JSON.stringify(add.map((r) => [r.id, r.action.redirect.regexSubstitution, r.condition.requestDomains]));
  if (!same) await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: now.map((r) => r.id), addRules: add });
  for (const p of held) for (const t of await chrome.tabs.query({ url: p.sites.flatMap((s) => [`*://${s}/*`, `*://*.${s}/*`]) })) wallTab(t.id, t.url, "", { f: "promise", pid: p.id });
  const next = Math.min(...ps.flatMap((p) => [p.until, p.open, p.opens_at]).filter((t) => t * 1000 > Date.now()));
  if (Number.isFinite(next)) chrome.alarms.create("dhriti-promise", { when: next * 1000 + 800 });
}
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "dhriti-connect" || a.name === "dhriti-promise") applyPromises(); });
chrome.runtime.onStartup.addListener(() => applyPromises());
chrome.runtime.onInstalled.addListener(() => applyPromises());
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || !/^PROMISE_(GET|ASK|SYNC)$/.test(msg.type)) return false;
  (async () => {
    if (msg.type === "PROMISE_SYNC") { await applyPromises(); return reply({ ok: true }); }
    if (msg.type === "PROMISE_ASK") {
      try { const r = await wordPost("ask", { id: msg.id, why: msg.why }); await applyPromises(r.promises); return reply({ ok: true, promise: r.promise }); }
      catch (e) { return reply({ ok: false, error: e.message }); }
    }
    const { dhriti_promises: ps = [] } = await chrome.storage.local.get("dhriti_promises");
    reply({ ok: true, promise: ps.find((p) => p.id === msg.id) || null });
  })();
  return true;
});

// ------------------------------------------------------------ Butler notices and delivery checks
// The extension polls the local daemon; notification copy is kept short and never
// describes an absent goal as a violation. OS acceptance is not proof the person saw it.
async function butlerApi(path, body) {
  const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
  const options = body === null
    ? { cache: "no-store", signal: AbortSignal.timeout(10000) }
    : { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}), cache: "no-store", signal: AbortSignal.timeout(10000) };
  const r = await fetch(base + path, options);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "Dhriti did not answer");
  return data;
}
function createButlerNotification(id, details) {
  return new Promise((resolve) => {
    chrome.notifications.create(id, details, (created) => {
      const failure = chrome.runtime.lastError;
      resolve(failure ? { ok: false, error: failure.message || "The browser refused the notification." }
        : { ok: true, id: created || id });
    });
  });
}
async function recordButlerDelivery(kind, result, detail) {
  try {
    const { dhriti_butler_delivery_log: old = [] } = await chrome.storage.local.get("dhriti_butler_delivery_log");
    const log = [...old, { kind, at: Date.now(), state: result.ok ? "accepted" : "failed",
      detail: String(result.ok ? detail || "Browser accepted notification request." : result.error || "Unknown delivery error").slice(0, 240) }].slice(-100);
    await chrome.storage.local.set({ dhriti_butler_delivery_log: log });
  } catch (_) { /* notification still reports its actual result */ }
}
function localWorkDate(tz) {
  const d = new Date();
  if (tz) {
    try {
      const parts = new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(d);
      const get = (t) => (parts.find((p) => p.type === t) || {}).value || "";
      const y = get("year"), m = get("month"), day = get("day");
      if (y && m && day) return `${y}-${m}-${day}`;
    } catch (_) { /* fall through to browser local clock */ }
  }
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-");
}
async function butlerDailyNotices(tester) {
  const focus = await butlerApi("/api/focus", null);
  const today = focus.date || localWorkDate(focus.timezone || "");
  const carry = (focus.carry_notice || []).filter((g) => g && g.id && g.text);
  const state = await chrome.storage.local.get(["dhriti_butler_carry_ids", "dhriti_butler_no_goal_day"]);
  const known = new Set(state.dhriti_butler_carry_ids || []);
  const pending = carry.filter((g) => !known.has(g.id));
  if (pending.length) {
    const names = pending.slice(0, 3).map((g) => "“" + String(g.text).slice(0, 90) + "”").join("; ");
    const more = pending.length > 3 ? ` and ${pending.length - 3} more` : "";
    const result = await createButlerNotification("butler-carried|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "A goal has been carried forward",
      message: `I brought ${pending.length} unfinished goal(s) from an earlier day into today: ${names}${more}. Please review what should remain active.`,
      buttons: [{ title: "Review today's goals" }]
    });
    await recordButlerDelivery("carried_goal", result, "Carried-forward goal notice");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_carry_ids: [...known, ...pending.map((g) => g.id)].slice(-500) });
  }
  const noGoal = !(focus.goals || []).length && levelOf(tester, "springboard") === "on";
  if (noGoal && state.dhriti_butler_no_goal_day !== today) {
    const result = await createButlerNotification("butler-no-goal|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "Shall we set a goal?",
      message: "There is no active goal for today. Nothing is being blocked or judged. Would you like to set one, or work freely today?",
      buttons: [{ title: "Set a goal" }, { title: "Work freely" }]
    });
    await recordButlerDelivery("no_goal_invitation", result, "No-goal invitation");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_no_goal_day: today });
  }

  // A scheduled postponed goal is a reminder, never an automatic promotion into today's goals.
  const due = (focus.postponed || []).filter((g) => g && g.id && g.text && g.resume_on && g.resume_on <= today);
  const dueState = await chrome.storage.local.get("dhriti_butler_due_notice_day");
  if (due.length && dueState.dhriti_butler_due_notice_day !== today) {
    const names = due.slice(0, 3).map((g) => "“" + String(g.text).slice(0, 90) + "”").join("; ");
    const result = await createButlerNotification("butler-due|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "A postponed goal is due for review",
      message: `${due.length} postponed goal(s) have a planned date of today or earlier: ${names}. They remain postponed until you choose to bring one back.`,
      buttons: [{ title: "Review postponed work" }]
    });
    await recordButlerDelivery("scheduled_goal_review", result, "Scheduled postponed goal review");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_due_notice_day: today });
  }

  const windowInfo = focus.workday || {}, windowState = (focus.workday_status || {}).state;
  let nearEnd = false;
  if (windowInfo.end && windowState === "active") {
    const bits = String(windowInfo.end).split(":").map(Number);
    if (bits.length === 2 && bits.every(Number.isFinite)) {
      const now = new Date(), remaining = bits[0] * 60 + bits[1] - (now.getHours() * 60 + now.getMinutes());
      nearEnd = remaining > 0 && remaining <= 15;
    }
  }
  const noticeState = await chrome.storage.local.get(["dhriti_butler_workday_soon_day", "dhriti_butler_workday_end_day", "dhriti_butler_parked_review_day", "dhriti_butler_parked_checked_day"]);
  if (nearEnd && noticeState.dhriti_butler_workday_soon_day !== today) {
    const result = await createButlerNotification("butler-workday-soon|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "Your work window is nearly over",
      message: `Your configured workday ends at ${windowInfo.end}. You have ${(focus.goals || []).length} active goal(s); nothing will be deleted when the window ends.`,
      buttons: [{ title: "Review today's goals" }]
    });
    await recordButlerDelivery("workday_ending_soon", result, "Workday ending soon");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_workday_soon_day: today });
  }

  const isDayEnd = windowState === "ended" || windowState === "closed";
  let parkedItems = [];
  const shouldCheckParked = noticeState.dhriti_butler_parked_checked_day !== today ||
    (isDayEnd && noticeState.dhriti_butler_workday_end_day !== today);
  if (shouldCheckParked) {
    try {
      const parked = await butlerApi("/api/parked", null);
      parkedItems = (parked.items || []).filter((item) => item && item.text);
      await chrome.storage.local.set({ dhriti_butler_parked_checked_day: today });
    } catch (error) {
      await recordButlerDelivery("parked_thought_check", { ok: false, error: error && error.message || "Parked thought check failed" });
    }
  }
  const hasOlderThought = parkedItems.some((item) => {
    const at = Date.parse(item.at || "");
    return Number.isFinite(at) && Date.now() - at >= 24 * 60 * 60 * 1000;
  });
  if (isDayEnd && noticeState.dhriti_butler_workday_end_day !== today) {
    const unfinished = (focus.goals || []).length;
    const message = `Your configured work window has ended. ${unfinished} unfinished goal(s) remain safe and will carry forward. ${parkedItems.length ? `You also have ${parkedItems.length} parked thought(s) ready for review.` : "Postponed work remains separate."}`;
    const buttons = [{ title: "Review goals" }];
    if (parkedItems.length) buttons.push({ title: "Review parked thoughts" });
    const result = await createButlerNotification("butler-workday-end|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "Your work window has ended",
      message, buttons
    });
    await recordButlerDelivery("workday_end_review", result, "Workday end review");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_workday_end_day: today });
  } else if (hasOlderThought && noticeState.dhriti_butler_parked_review_day !== today) {
    const names = parkedItems.filter((item) => {
      const at = Date.parse(item.at || "");
      return Number.isFinite(at) && Date.now() - at >= 24 * 60 * 60 * 1000;
    }).slice(0, 2).map((item) => "“" + String(item.text).slice(0, 90) + "”").join("; ");
    const result = await createButlerNotification("butler-parked|" + today, {
      type: "basic", iconUrl: chrome.runtime.getURL("notice.png"),
      title: "A parked thought is waiting",
      message: `These thoughts are still safely parked: ${names}. They have not been made into goals or discarded.`,
      buttons: [{ title: "Review parked thoughts" }]
    });
    await recordButlerDelivery("parked_thought_review", result, "Older parked thought review");
    if (result.ok) await chrome.storage.local.set({ dhriti_butler_parked_review_day: today });
  }
}

// ------------------------------------------------------------ topic-change check
// This is a question, not a relevance verdict: the evidence is only the visible tab title/host change.
function topicLabel(tab) {
  try {
    const u = new URL(tab.url || "");
    if (!/^https?:$/.test(u.protocol)) return "";
    const host = u.hostname.replace(/^www\./, "");
    const title = String(tab.title || "").replace(/\s+/g, " ").trim().slice(0, 100);
    return { host, title, label: title || host };
  } catch (_) { return ""; }
}
let topicSwitchBusy = false;
chrome.tabs.onActivated.addListener(async (active) => {
  if (topicSwitchBusy) return;
  topicSwitchBusy = true;
  try {
    const tab = await chrome.tabs.get(active.tabId);
    if (!tab || tab.incognito) return;
    const current = topicLabel(tab);
    if (!current) return;
    const [{ dhriti_butler_foreground_topic: previous }, { dhriti_butler_topic_notice: lastNotice }] =
      await Promise.all([
        chrome.storage.session.get("dhriti_butler_foreground_topic"),
        chrome.storage.local.get("dhriti_butler_topic_notice")
      ]);
    await chrome.storage.session.set({ dhriti_butler_foreground_topic: { ...current, at: Date.now() } });
    // Intentionally silent on raw tab switches: a tab-title change alone has no goal/time/drift evidence.
    // Real drift and substitution reminders come from nudge.py and springboard where Dhriti actually has context.
    if (!previous || !previous.label || previous.label === current.label) return;
    if (Date.now() - Number(previous.at || 0) < 1500) return;
    return;
  } catch (error) {
    await recordButlerDelivery("topic_change_check", { ok: false, error: error && error.message || "Topic change check failed" });
  } finally {
    topicSwitchBusy = false;
  }
});

// ------------------------------------------------------------ explicit goal-session heartbeat
// The session timer is not allowed to count unattended time. The browser's idle API
// distinguishes an active device from idle/locked; missing heartbeats expire server-side.
async function maintainGoalSession() {
  const focus = await butlerApi("/api/focus", null);
  const running = (focus.goals || []).find((goal) => goal && goal.session_running && goal.id);
  if (!running) return;
  if (await isDhritiStopped()) {
    await butlerApi("/api/focus/session/pause", { id: running.id, reason: "dhriti_stopped" });
    return;
  }
  const state = await new Promise((resolve) => {
    try {
      chrome.idle.queryState(300, (value) => {
        const failure = chrome.runtime.lastError;
        resolve(failure ? "unknown" : (value || "unknown"));
      });
    } catch (_) { resolve("unknown"); }
  });
  if (state === "active") {
    await butlerApi("/api/focus/session/heartbeat", { id: running.id });
  } else {
    await butlerApi("/api/focus/session/pause", {
      id: running.id,
      reason: state === "locked" ? "device_locked" : state === "idle" ? "device_idle" : "activity_check_unavailable"
    });
  }
}

// ------------------------------------------------------------ notices from the operator's own words
// dhriti/nudge.py decides; here only where it is shown: the pill in the tab in front, or a Windows
// notification when that tab is full screen or cannot show the pill.
async function guide() {
  if (await isDhritiStopped()) return;
  const tester = await getTester();
  const duty = await butlerApi("/api/now/butler", { status: true });
  if (!duty.enabled) return;
  // Event notices are Butler's own duty. The separate guidance switch only controls audience nudges.
  await butlerDailyNotices(tester);
  if (levelOf(tester, "guidance") === "off") return;
  const has = (await wordPost("nudge")).nudge; if (!has) return;
  // every open browser asks: the one in front shows it, and only when none is in front (a film player) any one may
  const front = await chrome.windows.getLastFocused().then((w) => w.focused, () => false);
  if (!front && /^(Brave|Chrome|Edge|Firefox)$/.test(has.app)) return;
  const [tab] = front ? await chrome.tabs.query({ active: true, lastFocusedWindow: true }) : [];
  if (tab && tab.incognito) return;
  const { nudge } = await wordPost("nudge", { take: true }); if (!nudge) return;
  const seen = tab && await chrome.tabs.sendMessage(tab.id, { type: "NUDGE", nudge }).catch(() => null);
  if (seen && seen.ok) return;
  const h = (s) => { const m = Math.round(s / 60); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  const result = await createButlerNotification("nudge|" + nudge.id, { type: "basic", iconUrl: chrome.runtime.getURL("notice.png"), title: `${h(nudge.secs)} as audience, ${nudge.made >= 60 ? h(nudge.made) : "nothing"} made`,
    message: [nudge.words ? (nudge.from === "goal" ? "Today's goal: " : "Your words: ") + nudge.words : "", nudge.step].filter(Boolean).join("\n") || "Since " + new Date(nudge.since * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    buttons: [{ title: "On purpose" }, { title: "Not today" }] });
  await recordButlerDelivery("audience_nudge", result, "Long-audience reminder");
}
chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === "dhriti-connect") {
    maintainGoalSession().catch(() => {});
    guide().catch((error) =>
      recordButlerDelivery("delivery_check", { ok: false, error: error && error.message || "Delivery check failed" }));
  }
});
chrome.notifications.onButtonClicked.addListener((id, i) => { if (id.startsWith("nudge|")) { wordPost("nudged", { id: id.slice(6), got: i ? "today" : "purpose" }).catch(() => {}); chrome.notifications.clear(id); } });
chrome.notifications.onButtonClicked.addListener((id, index) => {
  if (id.startsWith("butler-topic|") && index === 0) {
    chrome.storage.local.set({ dhriti_butler_topic_intentional_at: Date.now() });
    chrome.notifications.clear(id);
  } else if (id.startsWith("butler-topic|") && index === 1) {
    chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/goals" });
    chrome.notifications.clear(id);
  } else if (id.startsWith("butler-parked|") || (id.startsWith("butler-workday-end|") && index === 1)) {
    chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/parked" });
  } else if (id.startsWith("butler-carried|") || id.startsWith("butler-due|") ||
             id.startsWith("butler-workday-soon|") || id.startsWith("butler-workday-end|") ||
             (id.startsWith("butler-no-goal|") && index === 0)) {
    chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/goals" });
  } else if (id.startsWith("butler-no-goal|") && index === 1) {
    chrome.storage.local.set({ dhriti_butler_no_goal_choice: { day: id.slice("butler-no-goal|".length), choice: "work_freely" } });
  }
  if (id.startsWith("butler-carried|") || id.startsWith("butler-no-goal|") || id.startsWith("butler-due|") ||
      id.startsWith("butler-workday-soon|") || id.startsWith("butler-workday-end|") || id.startsWith("butler-parked|")) chrome.notifications.clear(id);
});
chrome.notifications.onClicked.addListener((id) => {
  if (id.startsWith("nudge|")) { chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/day" }); chrome.notifications.clear(id); }
  else if (id.startsWith("butler-parked|")) {
    chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/parked" }); chrome.notifications.clear(id);
  } else if (id.startsWith("butler-topic|") || id.startsWith("butler-carried|") || id.startsWith("butler-no-goal|") || id.startsWith("butler-due|") ||
             id.startsWith("butler-workday-soon|") || id.startsWith("butler-workday-end|")) {
    chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/goals" });
    chrome.notifications.clear(id);
  }
});

// ------------------------------------------------ Dynamic Logo / Toolbar Icon
const DHRITI_ICON_LOGOS = ["bird-d", "wing-d", "monogram-d", "ribbon-d"];
const DHRITI_ICON_COLORS = ["lavender", "ivory", "mint"];

async function applyDhritiIcon(logo, color) {
  const l = DHRITI_ICON_LOGOS.includes(logo) ? logo : "bird-d";
  const c = DHRITI_ICON_COLORS.includes(color) ? color : "lavender";
  await chrome.storage.local.set({ dhriti_icon: { logo: l, color: c } });
  await chrome.action.setIcon({
    path: {
      16: `icons/${l}-${c}-16.png`,
      32: `icons/${l}-${c}-32.png`,
      48: `icons/${l}-${c}-48.png`,
      128: `icons/${l}-${c}-128.png`,
    },
  });
  return true;
}

async function restoreDhritiIcon() {
  try {
    const { dhriti_icon } = await chrome.storage.local.get("dhriti_icon");
    if (dhriti_icon && dhriti_icon.logo && dhriti_icon.color) {
      await applyDhritiIcon(dhriti_icon.logo, dhriti_icon.color);
    }
  } catch (_) { /* keep manifest default */ }
}

chrome.runtime.onStartup.addListener(() => { restoreDhritiIcon(); });
chrome.runtime.onInstalled.addListener(() => { restoreDhritiIcon(); });
restoreDhritiIcon();

// ------------------------------------------------ Offscreen Ambient Audio
const AUDIO_MUTE_KEY = "dhriti_audio_mute";
const AUDIO_BELL_KEY = "dhriti_bell_choice";
let lastEndBell = 0;
async function audioMuted() {
  try { const s = await chrome.storage.local.get(AUDIO_MUTE_KEY); return !!s[AUDIO_MUTE_KEY]; } catch (_) { return false; }
}
async function ensureAudioOffscreen() {
  try {
    const had = await (chrome.runtime.getContexts
      ? chrome.runtime.getContexts({ contextTypes: ["OFFSCREEN_DOCUMENT"] })
      : Promise.resolve([]));
    if (had && had.length) return true;
    await chrome.offscreen.createDocument({
      url: "offscreen_audio.html",
      reasons: ["AUDIO_PLAYBACK"],
      justification: "Dhriti's timer: the focus noise and the bell go on while the timer page is closed",
    });
    return true;
  } catch (e) {
    if (/single offscreen document/i.test(String(e && e.message || e))) return true;
    return false;
  }
}
async function audioPlay(cmd, value, vol, why) {
  if (cmd !== "stop" && await audioMuted()) return { ok: false, why: "muted" };
  if (!(await ensureAudioOffscreen())) return { ok: false };
  // A test ring is deliberately immediate; an end-bell is debounced (45 s).
  if (cmd === "bell" && why === "end") {
    if (Date.now() - lastEndBell < 45000) return { ok: true, held: true };
    lastEndBell = Date.now();
  }
  return new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage({ type: "DH_AUDIO_PLAY", cmd, value, vol }, (r) => {
        void chrome.runtime.lastError;
        resolve(r && typeof r === "object" ? r : { ok: false });
      });
    } catch (_) { resolve({ ok: false }); }
  });
}
chrome.alarms.onAlarm.addListener((a) => {
  if (a.name !== "dhriti_audio_bell") return;
  (async () => {
    try {
      const s = await chrome.storage.local.get(AUDIO_BELL_KEY);
      await audioPlay("bell", s[AUDIO_BELL_KEY] || "singing_bowl", undefined, "end");
      await audioPlay("stop");
    } catch (_) {}
  })();
});

// ------------------------------------------------ True Kill Switch (Stop / Resume)
async function isDhritiStopped() {
  try {
    const { dhriti_stopped } = await chrome.storage.local.get("dhriti_stopped");
    return dhriti_stopped === true;
  } catch (_) {
    return false;
  }
}

async function clearAllDynamicRules() {
  try {
    const rules = await chrome.declarativeNetRequest.getDynamicRules();
    const ids = rules.map((r) => r.id);
    if (ids.length) {
      await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: ids, addRules: [] });
    }
    await chrome.storage.local.remove("dhriti_word_state");
    return ids.length;
  } catch (e) {
    console.warn("clearAllDynamicRules", e);
    return 0;
  }
}

async function stopAllExtensionBlocking() {
  await chrome.storage.local.set({ dhriti_stopped: true });
  const cleared = await clearAllDynamicRules();
  try { await chrome.action.setBadgeText({ text: "OFF" }); } catch (_) {}
  try {
    chrome.tabs.query({}, (tabs) => {
      (tabs || []).forEach((t) => {
        if (t.id) chrome.tabs.sendMessage(t.id, { type: "guard_dormant" }, () => void chrome.runtime.lastError);
      });
    });
  } catch (_) {}
  let daemonStopped = false, desktopPillStopped = false;
  try {
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    await fetch(base + "/api/pill/desktop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "off" }),
    });
    desktopPillStopped = true;
  } catch (_) { /* daemon may already be stopped */ }
  try {
    const base = (self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311";
    await fetch(base + "/api/daemon/stop", { method: "POST" });
    daemonStopped = true;
  } catch (_) { /* daemon may already be stopped */ }
  return { ok: true, cleared, desktopPillStopped, daemonStopped };
}

async function resumeDhritiBlocking() {
  await chrome.storage.local.set({ dhriti_stopped: false });
  await chrome.storage.local.remove("dhriti_word_state");
  await syncAndApply();
  await applyPromises().catch(() => {});
  return { ok: true };
}


// ----------------------------------------------------------- Butler delivery self-test
// This tests the extension -> browser/OS notification path. It does not claim
// that a person saw the toast, or that a goal/focus event was evaluated.
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || msg.type !== "TEST_BUTLER_NOTIFICATION") return false;
  const ownExtension = sender.url && sender.url.startsWith(chrome.runtime.getURL(""));
  if (!ownExtension || !sender.url.endsWith("/popup.html")) {
    reply({ ok: false, error: "Open the Dhriti extension popup to run this test." });
    return false;
  }
  if (chrome.extension.inIncognitoContext) {
    reply({ ok: false, error: "Notification self-test is unavailable in a private window." });
    return false;
  }
  const id = "butler-test|" + Date.now();
  createButlerNotification(id, {
    type: "basic",
    iconUrl: chrome.runtime.getURL("notice.png"),
    title: "A word from Butler",
    message: "This is a delivery test. The browser accepted a Dhriti notification request. No goal or focus judgement was made."
  }).then(async (result) => {
    await recordButlerDelivery("notification_self_test", result, "Popup-triggered notification self-test");
    reply(result.ok ? { ok: true, id: result.id } : { ok: false, error: result.error });
  });
  return true;
});
chrome.notifications.onClicked.addListener((id) => {
  if (!id.startsWith("butler-test|")) return;
  chrome.tabs.create({ url: ((self.DHRITI_CONFIG || {}).bridgeUrl || "http://127.0.0.1:7311") + "/butler" });
  chrome.notifications.clear(id);
});
