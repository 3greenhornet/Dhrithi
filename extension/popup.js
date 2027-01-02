/* popup.js: on or paused, what it is doing right now, doors to every page, where you are (the trail),
 * park a thought, today's goals, the sites that ask for time, and one line that
 * says whether everything works. Switches live in Settings. Absence is shown, never made up (L-12). */
(() => {
  "use strict";
  const BASE = "http://127.0.0.1:7311";
  const $ = (id) => document.getElementById(id);
  if (!(self.chrome && chrome.runtime && chrome.runtime.id)) { $("health").textContent = "This works from the Dhriti icon in the browser."; return; }
  // Sync popup brand mark with the chosen logo & color
  try {
    chrome.storage.local.get("dhriti_icon", (res) => {
      const c = res && res.dhriti_icon;
      const logos = ["bird-d", "wing-d", "monogram-d", "ribbon-d"];
      const colors = ["lavender", "ivory", "mint"];
      if (c && logos.includes(c.logo) && colors.includes(c.color) && $("brand-icon")) {
        $("brand-icon").src = `icons/${c.logo}-${c.color}-mark.png`;
      }
    });
  } catch (_) { /* ignore */ }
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
  const why = (e) => (e.message === "unknown endpoint" ? "Dhriti was updated and is restarting itself, about two minutes." : e.name === "TypeError" ? "Dhriti's background program is not running." : e.message);
  const say = (id, text, ok) => { $(id).textContent = text; $(id).classList.toggle("ok", !!ok); };
  async function showButlerDelivery() {
    const target = $("butler-delivery-state"), list = $("butler-delivery-log"); if (!target) return;
    const labels = {
      carried_goal: "Carried-forward goal", no_goal_invitation: "No-goal invitation",
      scheduled_goal_review: "Scheduled postponed-goal review", workday_ending_soon: "Workday ending soon",
      workday_end_review: "Workday end review", parked_thought_review: "Parked-thought reminder",
      topic_change_question: "Topic-change question", audience_nudge: "Audience reminder",
      notification_self_test: "Notification self-test", delivery_check: "Butler delivery check",
      parked_thought_check: "Parked-thought check", topic_change_check: "Topic-change check"
    };
    try {
      const { dhriti_butler_delivery_log: log = [] } = await chrome.storage.local.get("dhriti_butler_delivery_log");
      const latest = log[log.length - 1];
      target.textContent = latest
        ? `Last Butler notification: ${latest.state === "accepted" ? "accepted by browser" : "failed"} · ${new Date(latest.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · ${latest.detail || ""}`
        : "No Butler notification attempts recorded yet.";
      if (list) list.replaceChildren(...log.slice(-10).reverse().map((entry) => {
        const time = new Date(entry.at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
        const state = entry.state === "accepted" ? "Browser accepted" : "Failed";
        return mk("li", {}, mk("span", { textContent: labels[entry.kind] || String(entry.kind || "Butler event").replaceAll("_", " ") }),
          mk("span", { className: "sub", textContent: time + " · " + state + (entry.detail ? " · " + entry.detail : "") }));
      }));
    } catch (_) {
      target.textContent = "Butler delivery history is unavailable.";
      if (list) list.replaceChildren(mk("li", { className: "sub", textContent: "Could not read the extension's local delivery log." }));
    }
  }
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && changes.dhriti_butler_delivery_log) showButlerDelivery();
  });
  const show = (url) => { chrome.tabs.create({ url }); window.close(); };

  // ------------------------------------------------------------- on / paused
  let marks = false, isPaused = false;
  function power(paused) {
    isPaused = paused;
    $("power").textContent = paused ? "Dhriti is paused" : "Dhriti is on";
    $("power-note").textContent = marks ? "Focus reminders are off. Watching and marking go on." : "Your locked list (sites and words) and image search stay blocked. Blur, page checks and focus limits are off. Watching goes on.";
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
    const long = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
    $("goals").replaceChildren(...(d.goals.length ? d.goals.map((g) => mk("li", {}, mk("span", {}, g.text, g.days > 1 ? mk("span", { className: "sub", textContent: ` day ${g.days}` }) : null),
      mk("button", { type: "button", className: "small", textContent: "Done", "aria-label": "Done: " + g.text, onclick: async () => {
        try {
          const r = await api("/api/focus/done", { id: g.id, source: "popup" }), x = r.goal, t = x.try + x.read; await goals(r);
          say("goal-msg", `Finished: ${x.text}. ${t >= 60 ? long(t) : "No time was recorded for it"}${x.days > 1 ? `, over ${x.days} days` : ""}. The page Plan and goals keeps it.` + (r.waiting.length ? ` Parked meanwhile: ${r.waiting.map((w) => w.title || w.name).join("; ")}` : ""), true);
        } catch (e) { say("goal-msg", why(e)); } } }),
      mk("button", { type: "button", className: "x", textContent: "✕", title: "Not doing this", "aria-label": "Not doing this: " + g.text,
        onclick: async () => { try { goals(await api("/api/focus/remove", { id: g.id, source: "popup" })); } catch (e) { say("goal-msg", why(e)); } } })))
      : [mk("li", { className: "sub", textContent: "No goal today, so searches and videos are not checked." })]));
  }
  $("goal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = $("goal").value.trim(); if (!text) return;
    try { await goals(await api("/api/focus/add", { text, source: "popup" })); $("goal").value = ""; } catch (err) { say("goal-msg", "Not added. " + why(err)); }
  });
  // the same places and pages as the menu of dashboard/nav.js
  const PLACES = [
    ["Today", [["/day", "Today"], ["/time", "Where the time went"], ["/timer", "Timer"]]],
    ["Thoughts", [["/thoughts", "What you were on"], ["/map", "Map of weeks"], ["/noticed", "Step by step"], ["/chats", "AI chats"], ["/trail", "Trail"]]],
    ["Library", [["/vidura", "Videos"], ["/library", "Everything saved"], ["/parked", "Parked"]]],
    ["Goals", [["/goals", "Plan and goals"], ["/word", "Your word"]]],
    ["Settings", [["/tester", "Settings"], ["/now", "At work now"], ["/record", "Record"], ["/guide", "Guide & FAQ"]]],
  ];
  const door = (path, name, cls) => mk("button", { type: "button", className: cls || "", textContent: name, onclick: () => show(BASE + path) });
  $("places").replaceChildren(...PLACES.map(([name, pages]) => door(pages[0][0], name)));
  $("all-pages").replaceChildren(...PLACES.map(([name, pages]) => mk("p", {}, mk("span", { className: "sub", textContent: name }), ...pages.map(([to, n]) => door(to, n, "link")))), mk("p", {}, mk("span", { className: "sub", textContent: "Quiet" }), door("/dashboard", "The painting", "link"), door("/poem", "A poem", "link")));
  for (const [id, path] of [["go-now", "/now"], ["go-find", "/find"], ["go-tree", "/thoughts"], ["go-data", "/data"]]) $(id).addEventListener("click", () => show(BASE + path));

  // ------------------------------------------------------------- what it is doing (dhriti/works.py), as long as the popup is open
  async function doing() {
    let d; try { d = await api("/api/now"); } catch (e) { $("doing-say").className = "gone"; $("doing-now").textContent = why(e); return $("doing-last").replaceChildren(); }
    const busy = d.jobs.filter((j) => j.state === "busy"), bad = d.jobs.filter((j) => j.state === "trouble");
    const ago = (at) => { const s = d.now - at; return s < 8 ? "now" : s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.round(s / 3600)} h`; };
    $("doing-say").className = bad.length ? "bad" : busy.length ? "busy" : "on";
    $("doing-now").textContent = bad.length ? bad.map((j) => `${j.name}: ${j.failed || "not heard of for a while"}`).join(". ") : busy.length ? `Working on it: ${busy.map((j) => j.name.toLowerCase()).join(", ")}` : "Ready, waiting for the next thing";
    const said = (x) => x.kind === "job" ? `${x.job}: ${x.said}` : x.private ? "Something in a private window was kept" : x.hidden ? "Something was kept, its words not shown" : `${x.verb.replace(/^You /, "").replace(/^./, (c) => c.toUpperCase())}: ${x.text}`;
    const then = (x) => { const s = (x.read || []).find((r) => r.what === "subject"); return s && s.said !== "Other topic" ? `read as ${s.said}` : (x.read || []).length ? "read" : ""; };
    const { dhriti_typed: q = [] } = await chrome.storage.local.get("dhriti_typed");
    if (q.length > 5) $("doing-now").textContent += `. ${q.length} things wait in the browser to be handed over`;
    $("doing-last").replaceChildren(...d.feed.slice(0, 3).map((x) => mk("li", {}, mk("span", {}, said(x).slice(0, 90), then(x) ? mk("span", { className: "sub", textContent: " " + then(x) }) : null), mk("span", { className: "sub at", textContent: ago(x.at) }))));
  }
  (async function go() { await doing(); setTimeout(go, 3000); })();

  // testing mode: one button puts every block back. Undo only right here; later the switch is in Settings.
  function testing(on, undo) {
    marks = on; power(isPaused);
    $("testing").hidden = !on && !undo;
    $("testing-say").textContent = on ? "Testing: Dhriti marks pages and blocks nothing." : "Blocking is on, with the settings you had before.";
    $("testing-btn").textContent = on ? "Turn blocking on" : "Undo";
    $("testing-btn").onclick = async () => {
      const r = await ask({ type: "TESTER_SET", id: "mark_only", level: on ? "off" : "on" });
      say("testing-msg", r.ok ? "" : "Not changed: Dhriti's background program is not running.");
      if (r.ok) testing(!on, on);
    };
  }

  // ------------------------------------------------- the two that only watch
  async function watching() {
    await showButlerDelivery();
    let st; try { st = await api("/api/tester/state"); } catch (e) { return say("sw-msg", why(e)); }
    testing(st.settings.features.mark_only === "on", false);
    $("rec").hidden = st.settings.features.full_record !== "on";
    for (const id of ["springboard", "screen_time"]) {
      const box = $("sw-" + id); box.checked = st.settings.features[id] === "on";
      box.onchange = async () => { const r = await ask({ type: "TESTER_SET", id, level: box.checked ? "on" : "off" }); say("sw-msg", r.ok ? "" : "Not saved: Dhriti's background program is not running."); if (!r.ok) box.checked = !box.checked; trail(); };
    }
    const long = (s) => { const m = Math.round(s / 60); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h ${m % 60} min`; };
    try {
      const d = await api("/api/screen/day", {}), m = Math.round(d.secs / 60);
      if (d.on && m) $("screen-now").textContent = `today ${m < 60 ? m + " min" : `${Math.floor(m / 60)} h ${m % 60} min`}` + `, ${long(d.parts.make)} in editors and documents, ${long(d.parts.watch)} as audience`;
    } catch (_) {}
  }

  // -------------------------------------------------------- where you are
  const MARK = { on: ["✓", "fits a goal"], off: ["✕", "not about your goals"], unsure: ["?", "not clear if it fits"] };
  async function trail() {
    let s; try { s = await api("/api/focus/trail", { private: chrome.extension.inIncognitoContext }); } catch (e) { return $("trail").replaceChildren(why(e)); }
    if (!s.recent.length) return $("trail").replaceChildren(mk("span", { className: "sub", textContent: "No searches, AI chats or videos in the last three hours." }));
    const out = [];
    s.recent.forEach((e, i) => {
      if (i) out.push(mk("span", { className: "arrow " + e.step, textContent: e.step === "jump" ? "⇢" : "→", title: e.step === "jump" ? "a jump" : e.step === "start" ? "after a break" : e.step === "unclear" ? "distance not clear" : e.step === "back" ? "went back" : "close" }));
      const m = MARK[e.mark];
      out.push(mk("span", { className: "topic" + (i === s.recent.length - 1 ? " now" : "") }, e.name || e.topic, m ? mk("b", { className: e.mark, textContent: " " + m[0], title: m[1] }) : null));
    });
    const h = s.here;
    if (h && (h.guess || h.path.length > 1)) out.push(mk("span", { className: "sub branch", textContent: h.guess || `Started with ${h.path[0].name}.` }));
    $("trail").replaceChildren(...out);
  }

  // ------------------------------------------------------- park a thought
  async function parked() {
    const { items = [] } = await api("/parking/timeline");
    const open = items.filter((x) => !x.disposition);
    $("parked").replaceChildren(...open.slice(0, 3).map((x) => mk("li", {}, mk("span", { textContent: x.text }),
      mk("button", { type: "button", className: "x", textContent: "✕", title: "Remove", "aria-label": "Remove " + x.text, onclick: async () => { try { await api("/parking/delete", { id: x.id }); await parked(); } catch (e) { say("park-msg", why(e)); } } }))),
      ...(open.length > 3 ? [mk("li", { className: "sub" }, mk("span", { textContent: `and ${open.length - 3} more on the page Parked` }))] : []));
  }
  $("park-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = $("park").value.trim(); if (!text) return;
    try { await api("/api/focus/park", { text, source: "popup" }); $("park").value = ""; say("park-msg", ""); await parked(); } catch (err) { say("park-msg", "Not parked. " + why(err)); }
  });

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

  // ------------------------------------------------------------- pictures
  async function pictures() {
    let st; try { st = await api("/api/tester/state"); } catch (e) { return $("pics").replaceChildren(); }
    const p = st.pictures, off = st.settings.features.image_blur === "off";
    if (!p) return $("pics").replaceChildren();
    const some = p.checked + p.failed > 0;
    $("pics").replaceChildren(off ? "The picture check is off in Settings." : !some ? "No pictures checked yet today." : `Pictures today: ${p.checked} checked, ${p.blurred} blurred.`,
      p.failed ? mk("span", { className: "sub branch", textContent: `${p.failed} could not be checked: ${p.why.join(", ")}.` }) : "");
    $("pic-wrong").hidden = off;
  }
  $("pic-wrong").addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    chrome.tabs.sendMessage(tab.id, { type: "IMG_PICK" }, { frameId: 0 }, (r) => {
      if (chrome.runtime.lastError || !r) return say("more-msg", "Pictures are not checked on this page.");
      if (r.ok) window.close(); else say("more-msg", "Not possible: " + r.error + ".");
    });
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
          : `${host} is on your list, but nothing blocks it yet: the Site blocking switch in Settings is on "${lv}".`, true);
      } catch (e) { say("more-msg", "Not added. " + why(e)); }
    };
    $("note-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = $("note").value.trim(); if (!text) return;
      try { await api("/api/tester/notes", { text, kind: "bug", feature: "general", url: host, source: "popup" }); $("note").value = ""; say("more-msg", "Saved on the Settings page, under notes.", true); } catch (err) { say("more-msg", "Not saved. " + why(err)); }
    });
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
    if (repair) { goals(); loadSites(); trail(); parked().catch(() => {}); }
    if (st.sidecar === false) return health("The local model is not running, so searches and videos are not checked.", "Repair", () => check(true));
    if (!await new Promise((r) => chrome.extension.isAllowedIncognitoAccess(r))) {
      return health("Private windows are not covered.", "Open the setting", () => show("chrome://extensions/?id=" + chrome.runtime.id));
    }
    try {
      const g = (await api("/api/tester/images_policy")).guard || {};
      if (g.installed && !g.running) return health("The Windows lock has stopped updating.", "Repair", release);
    } catch (_) {}
    try {
      const c = await api("/api/tester/self_check");
      if (c.tell.length) return health(c.tell.map((x) => `${x.name}: ${x.say}.`).join(" "), "Check again", async () => { const r = await ask({ type: "SELF_CHECK_ASK" }); health(r.ok ? "Checking, about a minute." : "Not started: " + r.error + "."); });
      if (c.on && c.at) {
        const d = new Date(c.at * 1000), n = c.results.filter((x) => x.state === "ok").length, first = c.results.some((x) => x.state === "bad");
        return health(`${first ? "Something is being checked again" : "Everything is working"} (${n} things tested ${d.toDateString() === new Date().toDateString() ? "today" : "on " + d.toLocaleDateString()})`, "Check again", () => check(true));
      }
    } catch (_) {}
    health("Everything is working", "Check again", () => check(true));
  }

  // ------------------------------------------------------------- stop it all
  // True kill switch: removes ALL Chrome blocking rules (including locked word/site
  // lists), stops observation/polling, and stops the Python daemon cleanly.
  function showStoppedUI(extraMsg) {
    $("power").textContent = "Dhriti is stopped";
    $("power-note").textContent = "All browser blocking rules are lifted and the background program is stopped. Safe for exams and saving battery.";
    $("power-note").hidden = false;
    $("power-btn").textContent = "Turn on Dhriti";
    $("power-btn").classList.add("go");
    $("power-btn").hidden = false;
    $("stop-btn").hidden = true;
    const wRow = $("win-guard-row");
    if (wRow) wRow.hidden = false;
    health(extraMsg || "Stopped. All blocking rules lifted. Click 'Turn on Dhriti' (or run Dhriti.bat) to resume.");
  }
  chrome.storage.local.get("dhriti_stopped", (res) => {
    if (res && res.dhriti_stopped === true) showStoppedUI();
  });
  const _origPowerBtn = $("power-btn");
  _origPowerBtn.addEventListener("click", async (ev) => {
    const st = await chrome.storage.local.get("dhriti_stopped");
    if (st && st.dhriti_stopped === true) {
      ev.stopImmediatePropagation();
      _origPowerBtn.disabled = true;
      await ask({ type: "RESUME_ALL" });
      $("stop-btn").hidden = false;
      $("stop-btn").disabled = false;
      _origPowerBtn.disabled = false;
      health("Dhriti is back on. If the daemon is stopped, run Dhriti.bat.");
      window.location.reload();
    }
  }, true);

  let stopArmed = null;
  const gOff = $("guard-off-btn"), gOn = $("guard-on-btn");
  if (gOff) gOff.addEventListener("click", async () => {
    try {
      const r = await api("/api/guard/policy", { action: "off" });
      health(r.message || "Click Yes on the Windows prompt to lift Brave's URLBlocklist.");
    } catch (e) { health(why(e)); }
  });
  if (gOn) gOn.addEventListener("click", async () => {
    try {
      const r = await api("/api/guard/policy", { action: "on" });
      health(r.message || "Click Yes on the Windows prompt to restore Brave's URLBlocklist.");
    } catch (e) { health(why(e)); }
  });
  $("stop-btn").addEventListener("click", async () => {
    const b = $("stop-btn");
    if (stopArmed) {
      clearTimeout(stopArmed); stopArmed = null; b.textContent = "Stop Dhriti"; b.disabled = true;
      const res = await ask({ type: "STOP_ALL" });
      const n = (res && typeof res.cleared === "number") ? res.cleared : 0;
      showStoppedUI(`Stopped. Lifted ${n} browser blocking rule${n === 1 ? "" : "s"} and stopped the daemon.`);
      return;
    }
    b.textContent = "Press again to stop";
    stopArmed = setTimeout(() => { stopArmed = null; b.textContent = "Stop Dhriti"; }, 4000);
  });

  // --------------------------------------------- before an exam (assessment mode)
  let examArmed = null;
  $("exam-btn").addEventListener("click", async () => {
    const b = $("exam-btn");
    if (examArmed) {
      clearTimeout(examArmed); examArmed = null; b.textContent = "Before an exam"; b.disabled = true;
      let lock = false;
      try { lock = ((await api("/api/tester/images_policy")).guard || {}).installed || false; } catch (_) {}
      await ask({ type: "STOP_ALL" });
      chrome.tabs.create({ url: "chrome://extensions/?id=" + chrome.runtime.id });
      showStoppedUI(lock
        ? "All browser rules lifted and daemon stopped. Windows lock is installed: run Exam-Mode.bat too. After the exam: Exam-Over.bat."
        : "Assessment mode: all browser rules lifted and daemon stopped. You can also flip the switch off on the tab that opened. After the exam: Exam-Over.bat or click 'Turn on Dhriti'.");
      return;
    }
    b.textContent = "Press again for the exam";
    examArmed = setTimeout(() => { examArmed = null; b.textContent = "Before an exam"; }, 4000);
  });

  async function quickControls() {
    const pSw = $("sw-pill"), pSub = $("pill-now");
    if (pSw) {
      try {
        const st = await chrome.storage.local.get("dhriti_pill_hide_until");
        const until = Number((st && st.dhriti_pill_hide_until) || 0);
        const tempHidden = Date.now() < until;
        let overlayOff = false;
        try {
          const ts = await api("/api/tester/state");
          overlayOff = !!(ts && ts.features && ts.features.checklist_overlay === "off");
        } catch (_) {}
        pSw.checked = !tempHidden && !overlayOff;
        if (pSub) pSub.textContent = overlayOff
          ? "turned off in Settings (checklist_overlay)"
          : tempHidden
          ? `hidden until ${new Date(until).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false })}`
          : "checking this tab…";
        if (!overlayOff && !tempHidden && pSub) {
          const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
          if (active && active.id && /^https?:/.test(active.url || "")) {
            chrome.tabs.sendMessage(active.id, { type: "PILL_PING" }, (r) => {
              if (chrome.runtime.lastError) pSub.textContent = "not loaded on this tab — toggle off/on or reload extension";
              else if (r && r.visible) pSub.textContent = "visible on this tab";
              else if (r && r.reason === "hide_tab") pSub.textContent = "hidden on this tab (Hide tab) — toggle on to restore";
              else if (r && r.reason === "stopped") pSub.textContent = "Dhriti is stopped";
              else if (r && r.suppressed) pSub.textContent = "hidden on this tab (" + (r.reason || "suppressed") + ")";
              else pSub.textContent = "loaded, waiting to mount";
            });
          } else {
            pSub.textContent = "visible on web tabs";
          }
        }
      } catch (_) {}
      pSw.onchange = async () => {
        try {
          if (pSw.checked) {
            await chrome.storage.local.set({ dhriti_pill_hide_until: 0 });
            try { await api("/api/tester/feature", { id: "checklist_overlay", level: "on", source: "popup" }); } catch (_) {}
            if (pSub) pSub.textContent = "visible on every tab";
            const tabs = await chrome.tabs.query({ url: ["http://*/*", "https://*/*"] });
            const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
            let activeReinjected = false, activeFailed = false;
            for (const t of tabs) {
              if (!t.id || t.discarded) continue;
              const isAct = active && t.id === active.id;
              await new Promise((resolve) => {
                chrome.tabs.sendMessage(t.id, { type: "PILL_SHOW" }, async () => {
                  if (chrome.runtime.lastError && isAct) {
                    try {
                      await chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: false }, files: ["features.js", "focus_bar.js"] });
                      chrome.tabs.sendMessage(t.id, { type: "PILL_SHOW" }, () => { void chrome.runtime.lastError; activeReinjected = true; resolve(); });
                    } catch (_) {
                      activeFailed = true;
                      resolve();
                    }
                  } else {
                    resolve();
                  }
                });
              });
            }
            if (activeFailed) {
              say("sw-msg", "Saved ON — reload this tab once to show the pill.", true);
            } else if (activeReinjected) {
              say("sw-msg", "Floating pill restored on this tab.", true);
            } else {
              say("sw-msg", "Floating pill shown across open tabs.", true);
            }
          } else {
            const until = Date.now() + 3600000;
            await chrome.storage.local.set({ dhriti_pill_hide_until: until });
            if (pSub) pSub.textContent = `hidden until ${new Date(until).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false })}`;
            say("sw-msg", "Floating pill hidden for 1 hour across all tabs.", true);
            const tabs = await chrome.tabs.query({ url: ["http://*/*", "https://*/*"] });
            for (const t of tabs) {
              if (t.id && !t.discarded) chrome.tabs.sendMessage(t.id, { type: "PILL_HIDE" }, () => void chrome.runtime.lastError);
            }
          }
        } catch (e) { say("sw-msg", why(e)); }
      };
    }
    const bSw = $("sw-butler"), bSub = $("butler-now"), sbSw = $("sw-antispring");
    if (bSw) {
      try {
        const d = await api("/api/now/butler", {});
        bSw.checked = d.enabled !== false;
        if (bSub) bSub.textContent = d.enabled !== false ? `on duty (${d.form || "sir"})` : "paused — quiet mode";
      } catch (_) {}
      bSw.onchange = async () => {
        try {
          const r = await api("/api/now/butler", { enabled: bSw.checked });
          if (bSub) bSub.textContent = r.enabled ? "on duty" : "paused — quiet mode";
          say("sw-msg", r.greeting || (r.enabled ? "Butler is on duty." : "Butler paused."), true);
        } catch (e) { bSw.checked = !bSw.checked; say("sw-msg", why(e)); }
      };
      const bNow = $("btn-butler-now");
      if (bNow) bNow.onclick = () => show(BASE + "/butler");
      const bTest = $("btn-butler-test");
      if (bTest) bTest.onclick = async () => {
        bTest.disabled = true;
        say("butler-test-msg", "Sending a test notification…");
        try {
          const result = await ask({ type: "TEST_BUTLER_NOTIFICATION" });
          if (!result.ok) throw new Error(result.error || "The extension could not create the notification.");
          say("butler-test-msg", "The browser accepted the notification request. Check Windows notifications if no toast appeared; Focus Assist may hide it.", true);
        } catch (e) {
          say("butler-test-msg", "Not delivered: " + why(e));
        } finally { bTest.disabled = false; }
      };
    }
    if (sbSw) {
      try {
        const st = await api("/api/tester/state");
        const f = (st && st.features) || {};
        sbSw.checked = f.springboard === "on" && f.chat_guard !== "off" && f.checklist_overlay !== "off";
      } catch (_) {}
      sbSw.onchange = async () => {
        try {
          await api("/api/tester/recipe", { id: sbSw.checked ? "springboard_only" : "silent" });
          say("sw-msg", sbSw.checked ? "Anti-springboarding ON (no hard site blocking)." : "Switched back to quiet observation.", true);
        } catch (e) { sbSw.checked = !sbSw.checked; say("sw-msg", why(e)); }
      };
    }
  }

  loadPower().then(watching); quickControls(); trail(); parked().catch((e) => say("park-msg", why(e))); goals(); loadSites(); more().catch(() => {}); pictures(); check(false);
  setInterval(loadSites, 15000);
})();
