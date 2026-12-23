/* popup.js: four things. Dhriti on or paused, today's focus goals, the sites
 * that ask for time, and one line that says whether everything works. The rest
 * is on the tester page and the dashboard. Absence is shown, never made up (L-12). */
(() => {
  "use strict";
  const BASE = "http://127.0.0.1:7311";
  const $ = (id) => document.getElementById(id);
  if (!(self.chrome && chrome.runtime && chrome.runtime.id)) { $("health").textContent = "This works from the Dhriti icon in the browser."; return; }
  const mk = (tag, props, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) if (k in e) e[k] = v; else e.setAttribute(k, v);
    e.append(...kids.filter(Boolean)); return e;
  };
  const ask = (m) => new Promise((res) => chrome.runtime.sendMessage(m, (r) => { void chrome.runtime.lastError; res(r || { error: "the extension did not answer" }); }));
  const api = async (path, body) => {
    const r = await fetch(BASE + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer properly (" + r.status + ").");
    return j;
  };
  const why = (e) => (e.name === "TypeError" ? "Dhriti's background program is not running." : e.message);
  const say = (id, text, ok) => { $(id).textContent = text; $(id).classList.toggle("ok", !!ok); };
  const show = (url) => { chrome.tabs.create({ url }); window.close(); };

  // ------------------------------------------------------------- on / paused
  function power(paused) {
    $("power").textContent = paused ? "Dhriti is paused" : "Dhriti is on";
    $("power-note").textContent = "Your locked list (sites and words) and image search stay blocked. Blur, page checks and focus are off.";
    $("power-note").hidden = !paused;
    $("power-btn").textContent = paused ? "Turn on" : "Pause";
    $("power-btn").classList.toggle("go", paused);
    $("power-btn").hidden = false;
  }
  const loadPower = async () => { const r = await ask({ type: "GET_PAUSE_STATE" }); if (!r.error) power(!!r.paused); };
  $("power-btn").addEventListener("click", async () => {
    const r = await ask({ type: "TOGGLE_PAUSE" });
    if (r.error) say("site-msg", "Not changed: " + r.error); else { power(!!r.paused); loadSites(); }
  });

  // ------------------------------------------------------------- focus goals
  async function goals(d) {
    try { d = d || await api("/api/focus"); } catch (e) { return say("goal-msg", why(e)); }
    say("goal-msg", "");
    $("goals").replaceChildren(...(d.goals.length ? d.goals.map((g) => mk("li", {}, mk("span", { textContent: g.text }),
      mk("button", { type: "button", className: "x", textContent: "✕", "aria-label": "Remove goal " + g.text,
        onclick: async () => { try { goals(await api("/api/focus/remove", { id: g.id, source: "popup" })); } catch (e) { say("goal-msg", why(e)); } } })))
      : [mk("li", { className: "sub", textContent: "No goal today, so searches and videos are not checked." })]));
  }
  $("goal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = $("goal").value.trim(); if (!text) return;
    try { await goals(await api("/api/focus/add", { text, source: "popup" })); $("goal").value = ""; } catch (err) { say("goal-msg", "Not added. " + why(err)); }
  });
  $("videos").addEventListener("click", () => show(BASE + "/vidura"));

  // --------------------------------------------------- sites that ask for time
  const left = (until) => `open, ${Math.max(1, Math.ceil((until - Date.now()) / 60000))} min left`;
  async function site(m) {
    const r = await ask(m);
    say("site-msg", r.error ? "Not changed: " + r.error + "." : "");
    if (!r.error) sites(r);
    return !r.error;
  }
  function sites(st) {
    $("sites").replaceChildren(...((st.sites || []).length ? st.sites.map((s) => {
      const open = !s.off && !s.paused && s.until > Date.now();
      const state = s.waiting ? "still locked in Windows" : s.off ? "opens freely" : s.paused ? "opens freely while paused" : open ? left(s.until)
        : "asks how many minutes" + (s.times_today ? ` · ${s.minutes_today} min today` : "");
      const box = mk("input", { type: "checkbox", checked: !s.off, onchange: () => site({ type: "TIMED_ASK", site: s.site, ask: box.checked }) });
      return mk("li", {}, mk("label", { title: "Ticked: asks how many minutes. Unticked: opens freely." }, box, mk("span", {}, mk("b", { textContent: s.site }), mk("span", { className: "sub", textContent: state }))),
        s.waiting ? mk("button", { type: "button", className: "small", textContent: "Release", onclick: release }) : null,
        open && !s.waiting ? mk("button", { type: "button", className: "small", textContent: "Close now", onclick: () => site({ type: "TIMED_CLOSE", site: s.site }) }) : null,
        mk("button", { type: "button", className: "x", textContent: "✕", title: "Take off this list (opens freely)", "aria-label": "Remove " + s.site, onclick: () => site({ type: "TIMED_REMOVE", site: s.site }) }));
    }) : [mk("li", { className: "sub", textContent: "None." })]));
  }
  async function release() {
    try { const r = await api("/api/tester/guard_install", {}); say("site-msg", r.ok ? "Windows asks for permission now. Yes releases the site." : "Not released: " + r.error, r.ok); }
    catch (e) { say("site-msg", "Not released. " + why(e)); }
  }
  const loadSites = async () => { const st = await ask({ type: "TIMED_STATE" }); if (st.error) say("site-msg", st.error); else sites(st); };
  $("site-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = $("site").value.trim();
    if (v && await site({ type: "TIMED_ADD", site: v })) $("site").value = "";
  });

  // ------------------------------------------------------------ more: this page
  async function more() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    let host = ""; try { const u = new URL(tab.url); if (/^https?:$/.test(u.protocol)) host = u.hostname.replace(/^www\./, ""); } catch (_) {}
    if (!/\./.test(host) || /^[\d.]+$/.test(host)) $("block-this").hidden = true;
    $("block-this").textContent = "Block " + host;
    $("block-this").onclick = async () => {
      try {
        const st = await api("/api/tester/state");
        await api("/api/tester/blocklist", { domains: [...new Set([...(st.settings.blocklist.domains || []), host])], source: "popup" });
        chrome.runtime.sendMessage({ type: "TESTER_SYNC_NOW" }, () => void chrome.runtime.lastError);
        const lv = st.settings.features.site_blocking;
        say("more-msg", lv === "always" ? `${host} is blocked now.` : lv === "on" ? `${host} is blocked while today's plan runs.`
          : `${host} is on your list, but nothing blocks it yet: the Site blocking switch in All settings is on "${lv}".`, true);
      } catch (e) { say("more-msg", "Not added. " + why(e)); }
    };
    const { dhriti_last_intent: d } = await chrome.storage.local.get("dhriti_last_intent");
    if (!d || d.error || !d.check_id) return;
    const word = mk("button", { type: "button", className: "link", textContent: "show it", onclick: () => { word.textContent = word.textContent === "show it" ? `"${d.query}"` : "show it"; } });   // may be explicit: hidden until asked
    const teach = (label, text) => mk("button", { type: "button", className: "small", textContent: text, onclick: async (e) => {
      const r = await ask({ type: "DAEMON_CALL", path: "/api/intent/label", body: { check_id: d.check_id, label } });
      if (r.ok) e.target.parentNode.replaceChildren("Saved. Similar searches follow this."); else say("more-msg", "Not saved: " + (r.error || "Dhriti did not answer"));
    } });
    $("last-search").replaceChildren(`Last search was ${d.verdict === "block" ? (d.blocked ? "blocked" : "found explicit, but only noted") : "allowed"} (`, word, ").",
      mk("div", { className: "acts" }, teach("ok", "Should be allowed"), teach("bad", "Should be blocked")));
  }

  // ------------------------------------------------------------- does it work?
  function health(text, label, fix) {
    $("health").classList.toggle("bad", !!label);
    $("health").replaceChildren(text, label ? mk("button", { type: "button", className: "small", textContent: label, onclick: fix }) : "");
  }
  async function check(repair) {
    if (repair) health("Repairing…");
    let st = await ask({ type: "CONNECT_NOW" });
    if (!st.at) st = (await chrome.storage.local.get("dhriti_conn")).dhriti_conn || {};
    if (!st.daemon) return health("Dhriti's background program is not running." + (st.error ? " " + st.error : ""), "Repair", () => check(true));
    if (repair) { goals(); loadSites(); }
    if (st.sidecar === false) return health("The local model is not running, so searches and videos are not checked.", "Repair", () => check(true));
    if (!await new Promise((r) => chrome.extension.isAllowedIncognitoAccess(r))) {
      return health("Private windows are not covered.", "Open the setting", () => show("chrome://extensions/?id=" + chrome.runtime.id));
    }
    try {
      const g = (await api("/api/tester/images_policy")).guard || {};
      if (g.installed && !g.running) return health("The Windows lock has stopped updating.", "Repair", release);
    } catch (_) {}
    health("Everything is working");
  }
  $("settings").addEventListener("click", () => show(BASE + "/tester"));

  loadPower(); goals(); loadSites(); more().catch(() => {}); check(false);
  setInterval(loadSites, 15000);
})();
