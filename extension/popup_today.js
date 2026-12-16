/* popup_today.js: today's plan and chat-watcher counts in the popup.
 * Reads the daemon directly (loopback, token-exempt routes). Shows
 * absence when the daemon is down; never fills in numbers (L-12). */
(() => {
  "use strict";
  const BASE = "http://127.0.0.1:7311";
  const $ = (id) => document.getElementById(id);
  const j = async (path, body) => {
    const r = await fetch(BASE + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  };

  async function today() {
    const list = $("today-list"), line = $("today-line");
    let s;
    try { s = await j("/ritual/state"); } catch (_) { line.textContent = "Daemon not reachable."; list.replaceChildren(); return; }
    // the sealed day plan is optional and separate from focus goals; say so plainly
    if (!s.sealed) { line.textContent = "Sealed day plan (optional, for site blocking by schedule): none today. Seal one on the Dashboard with P."; list.replaceChildren(); return; }
    const live = s.targets.filter((t) => t.status !== "dropped");
    const done = live.filter((t) => t.status === "done").length;
    $("today-title").textContent = `Today · ${done}/${live.length} done`;
    line.textContent = "Sealed day plan: " + (s.contract_line || "");
    list.replaceChildren(...live.map((t) => {
      const li = document.createElement("li"); li.className = t.status;
      const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = t.status === "done";
      cb.onchange = async () => { try { await j("/ritual/target/done", { target_id: t.id, done: cb.checked }); today(); } catch (_) { cb.checked = !cb.checked; } };
      const sp = document.createElement("span"); sp.textContent = t.label + (t.minutes ? ` · ${t.minutes} min` : "");
      li.append(cb, sp); return li;
    }));
  }

  async function focus(d) {
    const list = $("focus-list");
    try { d = d || await j("/api/focus"); } catch (_) { $("focus-flash").textContent = "Daemon not reachable."; return; }
    list.replaceChildren(...(d.goals.length ? d.goals.map((g) => {
      const li = document.createElement("li");
      const sp = document.createElement("span"); sp.textContent = g.text;
      const x = document.createElement("button"); x.textContent = "✕"; x.className = "focus-x"; x.title = "Remove";
      x.onclick = async () => focus(await j("/api/focus/remove", { id: g.id, source: "popup" }));
      li.append(sp, x); return li;
    }) : [Object.assign(document.createElement("li"), { textContent: "None today: chat, search and YouTube checks are idle." })]));
    const y = (d.today && d.today.youtube) || {};
    $("focus-flash").textContent = d.goals.length ? `YouTube off-focus ${y.off_min || 0} min · on ${y.on_min || 0} min · LLM ${d.llm_enabled && d.llm_status.available ? d.llm_status.provider : "off"}` : "";
  }
  $("focus-input").addEventListener("keydown", async (e) => {
    if (e.key !== "Enter" || !e.target.value.trim()) return;
    try { await focus(await j("/api/focus/add", { text: e.target.value, source: "popup" })); e.target.value = ""; }
    catch (err) { $("focus-flash").textContent = "Failed: " + err.message; }
  });
  focus();

  async function chat() {
    const box = $("chat-stats");
    try {
      const st = await chrome.storage.local.get("dhriti_tester");
      const lv = ((st.dhriti_tester || {}).features || {}).chat_guard || "watch";
      $("chat-level").textContent = "level: " + lv;
    } catch (_) {}
    let d;
    try { d = await j("/api/chat/today"); } catch (_) { box.textContent = "Daemon not reachable."; return; }
    if (!d.prompts) { box.innerHTML = '<span class="full">No prompts measured today. Send one on ChatGPT, Claude, Gemini or DeepSeek.</span>'; return; }
    const cell = (k, v) => `<span>${k} <b>${v}</b></span>`;
    const lab = d.labels || {};
    const nl = Object.values(lab).reduce((a, b) => a + b, 0);
    box.innerHTML = cell("prompts", d.prompts) + cell("off plan", d.off_plan) + cell("learning", d.learning) + cell("delegating", d.delegating) +
      `<span class="full">${nl} correction${nl === 1 ? "" : "s"} saved · thresholds ${d.thresholds.learned_from ? "learned from your labels" : "default (label 3+ each way to learn)"}</span>`;
  }

  // ---------------------------------------------------- protection presets
  const flash = (m) => { $("guardset-flash").textContent = m; };
  const setLevel = (id, level) => new Promise((res) => chrome.runtime.sendMessage({ type: "TESTER_SET", id, level }, (r) => res(r || {})));
  async function preset(levels, label) {
    flash("Applying…");
    const out = [];
    for (const [id, lv] of Object.entries(levels)) out.push((await setLevel(id, lv)).savedToDaemon);
    flash(out.every(Boolean) ? `${label}: applied in every window, private ones included.` : `${label}: applied in the browser; daemon not reachable, so it is not saved there yet.`);
    if (window.DhritiTesterRefresh) window.DhritiTesterRefresh();
  }
  $("preset-strict").addEventListener("click", () => preset({ site_blocking: "always", adult_query_filter: "on", images_exile: "on", search_escape: "on" }, "Strict"));
  $("preset-watch").addEventListener("click", () => preset({ site_blocking: "watch", adult_query_filter: "watch", images_exile: "watch", search_escape: "watch" }, "Watch only"));
  $("block-this").addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    let host = "";
    try { host = new URL(tab.url).hostname.replace(/^www\./, ""); } catch (_) {}
    if (!host || !/\./.test(host)) { flash("This tab has no website to block."); return; }
    try {
      const st = await j("/api/tester/state");
      const domains = Array.from(new Set([...(st.settings.blocklist.domains || []), host]));
      await j("/api/tester/blocklist", { domains, source: "popup" });
      chrome.runtime.sendMessage({ type: "TESTER_SYNC_NOW" });
      flash(`${host} added. Blocked when site blocking is "on" (in a session) or "always".`);
    } catch (e) { flash("Daemon not reachable: " + e.message); }
  });
  // ------------------------------------------------ image search toggle
  async function imgState() {
    const st = await chrome.storage.local.get("dhriti_tester");
    const lv = ((st.dhriti_tester || {}).features || {}).image_search_block || "on";
    const b = $("img-toggle");
    b.textContent = lv === "on" ? "Image search: BLOCKED (locked; off only on the tester page)" : "Image search: allowed (click to block)";
    b.classList.toggle("is-on", lv === "on");
    return lv;
  }
  $("img-toggle").addEventListener("click", async () => {
    const lv = await imgState();
    if (lv === "on") { flash("Image search block is locked on. Turn it off only on the tester page (typing challenge)."); return; }
    const r = await setLevel("image_search_block", "on");
    flash(r.savedToDaemon ? "Saved. Applies in every window at once." : "Applied in the browser; daemon not reachable.");
    imgState();
  });
  imgState();

  // --------------------------------------------- last search intent check
  async function intentLast() {
    const box = $("intent-last");
    const { dhriti_last_intent: d } = await chrome.storage.local.get("dhriti_last_intent");
    if (!d) { box.textContent = "Search check: nothing checked yet."; return; }
    if (d.error) { box.textContent = `Search check failed (${d.engine}): ${d.error}`; return; }
    const mins = Math.round((Date.now() - d.at) / 60000);
    box.innerHTML = "";
    const head = document.createElement("div");
    // the search text is hidden (it may be explicit); click the dots to read it
    head.textContent = `Last search (${d.engine}${d.incognito ? ", private" : ""}, ${mins} min ago): ` +
      (d.verdict === "block" ? (d.blocked ? "blocked" : "would block (watch)") : "allowed") + ` · ${d.reason} · score ${d.adult_margin} `;
    const dots = document.createElement("span"); dots.textContent = "[show search]"; dots.style.cursor = "pointer"; dots.style.textDecoration = "underline dotted";
    dots.onclick = () => { dots.textContent = dots.textContent === "[show search]" ? `"${d.query}"` : "[show search]"; };
    head.append(dots);
    const row = document.createElement("div"); row.className = "guardset-row";
    for (const [lab, txt] of [["bad", "Should be blocked"], ["ok", "Should be allowed"]]) {
      const b = document.createElement("button"); b.className = "btn btn-sm"; b.textContent = txt;
      b.onclick = () => chrome.runtime.sendMessage({ type: "DAEMON_CALL", path: "/api/intent/label", body: { check_id: d.check_id, label: lab } },
        (r) => { b.textContent = r && r.ok ? "Saved: similar searches follow this" : "Failed: " + ((r && r.error) || "daemon"); b.disabled = true; });
      row.append(b);
    }
    box.append(head, row);
  }
  intentLast();

  j("/api/youtube/today").then((y) => {
    $("yt-today").textContent = y.videos ? `YouTube today: ${y.videos} videos, ${y.from_recommendations} from recommendations, ${y.off_plan} off plan, longest chain ${y.longest_chain} (limit ${y.limit})` : "YouTube today: no videos counted.";
  }).catch(() => {});

  chrome.extension.isAllowedIncognitoAccess((ok) => {
    $("priv-status").textContent = ok ? "private windows: covered" : "private windows: NOT covered";
    $("priv-status").style.color = ok ? "#6ee7b7" : "#fca5a5";
    if (!ok) $("priv-status").title = "brave://extensions → Dhriti Wall → Details → Allow in Private";
  });

  // ------------------------------------------------------- connection
  function paintConn(st) {
    const t = $("conn-text");
    if (!st) { t.textContent = "Not checked yet."; return; }
    const okAll = st.daemon && st.sidecar !== false;
    t.className = okAll ? "conn-ok" : "conn-bad";
    t.textContent = okAll
      ? `Connected: daemon ✓ · model ${st.sidecar === null ? "✓" : st.sidecar ? "✓" : "✗"}${st.started && st.started.length ? " · just started " + st.started.join(", ") : ""}`
      : `Not connected: daemon ${st.daemon ? "✓" : "✗"}${st.error ? " · " + st.error : ""}`;
  }
  async function connect(button) {
    $("conn-text").textContent = button ? "Starting / repairing…" : "Checking…";
    let st = await new Promise((res) => chrome.runtime.sendMessage({ type: "CONNECT_NOW" }, (r) => res(r)));
    if (!st || !st.at) st = (await chrome.storage.local.get("dhriti_conn")).dhriti_conn;   // never trust a blank reply
    paintConn(st);
    if (st && st.daemon) { today(); chat(); focus(); intentLast(); imgState(); }
  }
  $("conn-btn").addEventListener("click", () => connect(true));
  chrome.storage.local.get("dhriti_conn").then(({ dhriti_conn: st }) => {
    paintConn(st);
    if (!st || !st.daemon || Date.now() - st.at > 90000) connect(false);
  });

  $("today-open").addEventListener("click", () => chrome.tabs.create({ url: BASE + "/dashboard#desk" }));
  today(); chat();
})();
