/*
 * focus_bar.js: today's focus on every page, and the "off focus" prompt.
 *
 * - A small chip (bottom right) shows today's focus goals; click to open,
 *   add a goal in place, remove one. With no goals it says so, because
 *   every focus check does nothing until there is at least one goal.
 * - window.__dhritiFocus.prompt({...}) is used by the chat, search and
 *   YouTube checks. mode "cover" (search/YouTube at level on) covers the
 *   page until a choice; mode "banner" (chat) never covers the chat.
 *   Choices: add as a goal, take N minutes (logged), go back / dismiss.
 */
(() => {
  "use strict";
  if (window.top !== window || window.__dhritiFocus) return;
  const call = (path, body) => new Promise((res) => {
    try { chrome.runtime.sendMessage({ type: "DAEMON_CALL", path, body: body || {} }, (r) => res(r || { ok: false, error: "no reply" })); }
    catch (e) { res({ ok: false, error: String(e) }); }
  });

  let host, root, day = null, open = false;
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function ensure() {
    if (host && document.documentElement.contains(host)) return;
    // copies left by an older version of the extension (cut off after an update) go first
    document.querySelectorAll("#dhriti-focus-bar, #dhriti-chatwatch").forEach((n) => n.remove());
    host = document.createElement("div");
    host.id = "dhriti-focus-bar";
    root = host.attachShadow({ mode: "open" });
    root.innerHTML = `<style>
      :host{all:initial}
      .chip{position:fixed;right:14px;bottom:14px;z-index:2147483000;font:12px/1.35 system-ui,sans-serif;color:#e6e8f2;
        background:rgba(14,16,28,.92);border:1px solid rgba(139,120,246,.5);border-radius:14px;max-width:320px;box-shadow:0 6px 20px rgba(0,0,0,.35)}
      .head{padding:6px 12px;cursor:pointer;display:flex;gap:8px;align-items:center}
      .dot{width:8px;height:8px;border-radius:50%;background:#fcd34d;flex:none}.dot.ok{background:#6ee7b7}
      .body{padding:0 12px 10px;display:none}.open .body{display:block}
      ul{list-style:none;margin:4px 0;padding:0}li{display:flex;gap:6px;justify-content:space-between;padding:2px 0}
      li button{background:none;border:0;color:#9aa0b8;cursor:pointer}
      input{width:100%;box-sizing:border-box;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.15);color:#fff;border-radius:8px;padding:6px 8px;font:inherit}
      .sub{color:#9aa0b8;font-size:11px;margin-top:4px}
      .last{border-top:1px solid rgba(255,255,255,.1);margin-top:8px;padding-top:6px;display:none}.last.has{display:block}
      .last .v-on{color:#6ee7b7}.last .v-off{color:#fca5a5}.last .v-unsure{color:#fcd34d}
      .last .why{color:#b9bdd3;margin:2px 0 4px}
      .last button{font:inherit;font-size:11px;background:rgba(255,255,255,.06);color:#cfd3e6;border:1px solid rgba(255,255,255,.15);border-radius:999px;padding:2px 9px;cursor:pointer;margin-right:4px}
      .last button:disabled{opacity:.45;cursor:default}
      .head .grip{margin-left:auto;opacity:.45;cursor:grab;padding-left:6px}
      .state{color:#9aa0b8;font-size:11px}
      .cover{position:fixed;inset:0;z-index:2147483001;background:rgba(8,9,16,.95);display:flex;align-items:center;justify-content:center;font:15px/1.5 system-ui,sans-serif;color:#e6e8f2}
      .banner{position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:2147483001;max-width:640px;width:calc(100% - 40px);
        background:rgba(14,16,28,.96);border:1px solid rgba(252,165,165,.55);border-radius:12px;padding:10px 14px;font:13px/1.45 system-ui,sans-serif;color:#e6e8f2}
      .card{max-width:520px;padding:10px}.t{font-size:19px;margin-bottom:6px}.why{opacity:.75;margin-bottom:12px}
      .row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
      .row button{font:inherit;font-size:13px;padding:7px 12px;border-radius:9px;border:1px solid #8b78f6;background:transparent;color:inherit;cursor:pointer}
      .row button.main{background:rgba(139,120,246,.25)}
    </style><div class="chip"><div class="head"><span class="dot"></span><span class="lbl">Focus: …</span><span class="state"></span><span class="grip" title="Drag to move">⠿</span></div>
      <div class="body"><ul></ul><input placeholder="Add a goal for today, Enter" maxlength="200"><div class="sub"></div>
      <div class="last"><div class="lt"></div><div class="why"></div><div class="lb"></div></div></div></div>`;
    // click the head to open/close; drag it (anywhere on the head) to move; position is remembered
    const chip = root.querySelector(".chip"), head = root.querySelector(".head");
    chrome.storage.local.get("dhriti_dock_pos", (st) => {
      const p = st && st.dhriti_dock_pos;
      if (p) { chip.style.right = p.right + "px"; chip.style.bottom = p.bottom + "px"; }
    });
    let drag = null;
    head.addEventListener("pointerdown", (e) => {
      const r = chip.getBoundingClientRect();
      drag = { x: e.clientX, y: e.clientY, right: innerWidth - r.right, bottom: innerHeight - r.bottom, moved: false };
      head.setPointerCapture(e.pointerId);
    });
    head.addEventListener("pointermove", (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      if (!drag.moved) return;
      const right = Math.max(0, Math.min(innerWidth - 80, drag.right - dx)), bottom = Math.max(0, Math.min(innerHeight - 30, drag.bottom - dy));
      chip.style.right = right + "px"; chip.style.bottom = bottom + "px";
    });
    head.addEventListener("pointerup", () => {
      if (!drag) return;
      if (drag.moved) {
        const right = parseFloat(chip.style.right) || 14, bottom = parseFloat(chip.style.bottom) || 14;
        try { chrome.storage.local.set({ dhriti_dock_pos: { right, bottom } }); } catch (_) {}
      } else { open = !open; chip.classList.toggle("open", open); }
      drag = null;
    });
    root.querySelector("input").addEventListener("keydown", async (e) => {
      if (e.key !== "Enter" || !e.target.value.trim()) return;
      const r = await call("/api/focus/add", { text: e.target.value, source: "focus_bar" });
      if (r.ok) { e.target.value = ""; day = r; render(); }
    });
    document.documentElement.appendChild(host);
  }

  function render() {
    ensure();
    const goals = (day && day.goals) || [];
    const lbl = root.querySelector(".lbl"), dot = root.querySelector(".dot");
    if (!day || !day.ok) { lbl.textContent = "Focus: not loaded (" + ((day && day.error) || "no reply") + "), retrying"; dot.classList.remove("ok"); }
    else if (!goals.length && !(day.anchors || []).length) { lbl.textContent = "No focus set: checks are idle. Click to add."; dot.classList.remove("ok"); }
    else { lbl.textContent = "Focus: " + (goals[0] ? goals[0].text : day.anchors[0]) + (goals.length > 1 ? `  +${goals.length - 1}` : ""); dot.classList.add("ok"); }
    root.querySelector("ul").innerHTML = goals.map((g) => `<li><span>${esc(g.text)}</span><button data-id="${g.id}" title="Remove">✕</button></li>`).join("");
    root.querySelectorAll("li button").forEach((b) => b.onclick = async () => { const r = await call("/api/focus/remove", { id: b.dataset.id, source: "focus_bar" }); if (r.ok) { day = r; render(); } });
    const t = (day && day.today) || {};
    const yt = t.youtube || {};
    root.querySelector(".sub").textContent = day && day.ok
      ? `Today: YouTube off-focus ${yt.off_min || 0} min / on ${yt.on_min || 0} min · chat off-focus replies ${t.chat_off_replies || 0} · LLM ${day.llm_enabled && day.llm_status.available ? day.llm_status.provider : "off"}`
      : "";
  }

  async function refresh() {
    const lv = self.__dhriti ? await self.__dhriti.level("checklist_overlay") : "on";
    if (lv === "off") { if (host) host.remove(); host = null; return; }
    if (!(chrome.runtime && chrome.runtime.id)) { if (host) host.remove(); host = null; return; }  // orphaned after an extension reload
    day = await call("/api/focus/get", {});
    if (!day || !day.ok) { await new Promise((r) => setTimeout(r, 2500)); day = await call("/api/focus/get", {}); }
    render();
  }

  // ------------------------------------------------------------- prompts
  let shown = null;
  function prompt(o) {
    ensure();
    if (shown) shown.remove();
    const el = document.createElement("div");
    el.className = o.mode === "banner" ? "banner" : "cover";
    const suggest = o.suggest || "";
    el.innerHTML = `<div class="card"><div class="t">${esc(o.title)}</div><div class="why">${esc(o.why || "")}</div>
      <div>Today's focus: ${esc(((day && day.goals) || []).map((g) => g.text).join(" · ") || "none")}</div>
      <div class="row" style="margin-top:12px"><input class="add" value="${esc(suggest)}" placeholder="Name it as a goal"></div>
      <div class="row">
        <button class="main add-btn">Add as today's goal</button>
        <button class="grant">${o.grantMinutes || 10} more minutes (logged)</button>
        ${o.onFocusHash ? '<button class="isfocus">This is on focus (teach it)</button>' : ""}
        <button class="back">${esc(o.backLabel || "Back")}</button>
      </div></div>`;
    const done = (why) => { el.remove(); shown = null; if (o.onClose) o.onClose(why); };
    el.querySelector(".add-btn").onclick = async () => {
      const v = el.querySelector(".add").value.trim();
      if (!v) return;
      const r = await call("/api/focus/add", { text: v, source: "prompt:" + (o.surface || "") });
      if (r.ok) { day = r; render(); done("added"); }
    };
    el.querySelector(".grant").onclick = async (ev) => {
      const r = await call("/api/focus/grant", { surface: o.surface, minutes: o.grantMinutes || 10, source: "prompt" });
      if (r && r.ok) return done("granted");
      ev.target.disabled = true; ev.target.textContent = (r && r.error) || "No more minutes today";
    };
    const isf = el.querySelector(".isfocus");
    if (isf) isf.onclick = async () => { await call("/api/focus/correct", { text_sha256: o.onFocusHash, on_focus: true, source: "prompt" }); done("corrected"); };
    el.querySelector(".back").onclick = () => done("back");
    root.appendChild(el);
    shown = el;
  }

  // One place for every check's result on this page (chat replies, etc.): a line in the
  // chip head and a "last check" section with on/off-focus corrections.
  function report(o) {
    ensure();
    const box = root.querySelector(".last");
    const cls = o.verdict === "on" ? "v-on" : o.verdict === "off" ? "v-off" : "v-unsure";
    root.querySelector(".state").textContent = o.short ? "· " + o.short : "";
    const lt = box.querySelector(".lt"); lt.textContent = o.title || ""; lt.className = "lt " + cls;
    box.querySelector(".why").textContent = o.why || "";
    const lb = box.querySelector(".lb"); lb.replaceChildren();
    if (o.hash) for (const [on, txt] of [[true, "It was on focus"], [false, "It was off focus"]]) {
      const b = document.createElement("button"); b.textContent = txt;
      b.onclick = async () => {
        const r = await call("/api/focus/correct", { text_sha256: o.hash, on_focus: on, source: o.surface || "chip" });
        lb.querySelectorAll("button").forEach((x) => (x.disabled = true));
        b.textContent = r && r.ok ? "Saved: similar ones follow this" : "Not saved: " + ((r && r.error) || "no reply");
      };
      lb.append(b);
    }
    box.classList.add("has");
  }

  window.__dhritiFocus = { prompt, refresh, call, report, get day() { return day; } };
  chrome.runtime.onMessage.addListener((msg) => {
    if (msg && msg.type === "FOCUS_PROMPT") {
      const o = msg.opts || {};
      if (o.backLabel === "Back") o.onClose = (why) => { if (why === "back") history.back(); };
      prompt(o);
    }
  });
  refresh();
  // keep the chip honest: recheck every 30 s while it shows an error, every 2 min otherwise,
  // and whenever the tab comes back into view (goals added elsewhere appear here too)
  setInterval(() => { if (!document.hidden && (!day || !day.ok)) refresh(); }, 30000);
  setInterval(() => { if (!document.hidden) refresh(); }, 120000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  setInterval(refresh, 60000);
  if (self.__dhriti && self.__dhriti.onChange) self.__dhriti.onChange(refresh);
})();
