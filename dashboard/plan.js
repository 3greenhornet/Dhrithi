/* plan.js: today's plan as a side drawer.
 *
 * - Opens when you ask (button, "P" key, or optionally on the first visit
 *   of the day). It never blocks the page.
 * - Starts empty. Nothing is pre-filled except what you choose to carry
 *   over or reuse from your own earlier plans (OD-5).
 * - After sealing, the sealed contract stays immutable. Adding a target is
 *   instant, ticking one off is a manual mark, and dropping one asks for a
 *   reason that the review shows (OD-3 ratchet).
 */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat()) if (c != null) n.append(c);
    return n;
  };
  const toast = (msg, kind = "info") => {
    const T = window.DhritiToast;
    if (T && T[kind]) T[kind](msg); else console.log(msg);
  };

  let STATE = null;

  async function api(path, body) {
    const res = await fetch(path, body === undefined ? { cache: "no-store" } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* empty */ }
    if (!res.ok || data.ok === false) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  // ------------------------------------------------------------ drawer
  function open() {
    $("plan-drawer").classList.add("open");
    $("plan-drawer").setAttribute("aria-hidden", "false");
    $("plan-scrim").hidden = false;
    refresh().then(() => {
      const first = STATE && STATE.sealed ? $("plan-live-add") : $("plan-line");
      if (first) first.focus();
    });
  }
  function close() {
    $("plan-drawer").classList.remove("open");
    $("plan-drawer").setAttribute("aria-hidden", "true");
    $("plan-scrim").hidden = true;
  }
  const isOpen = () => $("plan-drawer").classList.contains("open");

  // ----------------------------------------------------------- compose
  function addRow(t = {}) {
    const row = el("div", { class: "plan-row" });
    const label = el("input", { type: "text", class: "form-input plan-row-label", placeholder: "What will be done", value: t.label || "", maxlength: 300 });
    const kind = el("input", { type: "text", class: "form-input plan-kind-input", list: "plan-kinds", placeholder: "kind", value: t.kind || "", maxlength: 40 });
    const mins = el("input", { type: "number", class: "form-input plan-mins", placeholder: "min", min: 1, max: 1440, value: t.minutes || "" });
    const rm = el("button", { type: "button", class: "icon-btn plan-row-rm", title: "Remove", text: "✕", onclick: () => row.remove() });
    row.dataset.url = t.url || "";
    row.dataset.source = t.source || "";
    const link = t.url ? el("a", { class: "plan-row-link", href: t.url, target: "_blank", rel: "noopener", text: "link" }) : null;
    row.append(label, kind, mins, rm);
    if (link) row.append(link);
    label.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); addRow().querySelector(".plan-row-label").focus(); }
    });
    $("plan-rows").append(row);
    return row;
  }

  function rowsPayload() {
    return [...document.querySelectorAll("#plan-rows .plan-row")].map((r) => {
      const label = r.querySelector(".plan-row-label").value.trim();
      if (!label) return null;
      const t = { label, kind: r.querySelector(".plan-kind-input").value.trim().toLowerCase() };
      const m = parseInt(r.querySelector(".plan-mins").value, 10);
      if (m > 0) t.minutes = m;
      if (r.dataset.url) t.url = r.dataset.url;
      if (r.dataset.source) t.source = r.dataset.source;
      return t;
    }).filter(Boolean);
  }

  function renderCompose() {
    $("plan-compose").hidden = false;
    $("plan-live").hidden = true;
    if (!$("plan-rows").children.length) addRow();
    // yesterday's unfinished targets: offered, never inserted
    const y = STATE.yesterday;
    const open = y && Array.isArray(y.targets) ? y.targets.filter((t) => t.status !== "done" && t.status !== "dropped" && !t.claimed) : [];
    $("plan-yesterday").hidden = !open.length;
    if (open.length) {
      $("plan-yesterday-summary").textContent = `Carry over from yesterday (${open.length} not done)`;
      $("plan-yesterday-list").replaceChildren(...open.map((t) => el("div", { class: "plan-carry" },
        el("span", { text: t.label }),
        el("button", { type: "button", class: "btn-ghost", text: "Carry over", onclick: (e) => {
          addRow({ label: t.label, kind: t.kind, minutes: t.minutes, url: t.url, source: "yesterday" });
          e.target.disabled = true; e.target.textContent = "Added";
        } }))));
    }
    $("plan-reuse").hidden = !STATE.reusable || !Object.keys(STATE.reusable).length;
  }

  function reuseLast() {
    const r = STATE.reusable || {};
    const set = (id, v) => { if (v && !$(id).value) $(id).value = Array.isArray(v) ? v.join(", ") : v; };
    set("plan-identity", r.identity_statement);
    set("plan-belief", r.main_belief && r.main_belief.label);
    set("plan-metric", r.main_belief_metric);
    set("plan-current", r.main_belief_current_state);
    set("plan-budget", r.substitute_budget);
    set("plan-substitutes", r.substitute_activities);
    set("plan-obstacle", r.expected_obstacle);
    set("plan-response", r.if_then_response);
    set("plan-return", r.return_condition);
  }

  async function seal() {
    const line = $("plan-line").value.trim();
    if (!line) { $("plan-line").focus(); toast("Write the one line first.", "warn"); return; }
    const v = (id) => $(id).value.trim();
    const body = {
      contract_line: line, targets: rowsPayload(),
      identity_statement: v("plan-identity"), main_belief_label: v("plan-belief"),
      main_belief_metric: v("plan-metric"), main_belief_current_state: v("plan-current"),
      substitute_budget: v("plan-budget"), substitute_activities: v("plan-substitutes"),
      expected_obstacle: v("plan-obstacle"), if_then_response: v("plan-response"), return_condition: v("plan-return"),
    };
    const btn = $("plan-seal");
    btn.disabled = true; btn.textContent = "Sealing…";
    try {
      await api("/ritual/seal", body);
      toast("Plan sealed.", "success");
      $("plan-rows").replaceChildren();
      await refresh();
    } catch (e) {
      // the server explains exactly which field is incomplete
      toast("Not sealed: " + e.message.replace(/^invalid contract: /, ""), "warn");
    } finally {
      btn.disabled = false; btn.textContent = "Seal plan";
    }
  }

  // -------------------------------------------------------------- live
  function targetItem(t, { compact = false } = {}) {
    const done = t.status === "done" || t.claimed;
    const dropped = t.status === "dropped";
    const li = el("li", { class: "plan-item" + (done ? " is-done" : "") + (dropped ? " is-dropped" : "") });
    const box = el("input", { type: "checkbox", "aria-label": "Done: " + t.label, disabled: dropped || t.claimed });
    box.checked = !!done;
    box.addEventListener("change", async () => {
      try { await api("/ritual/target/done", { target_id: t.id, done: box.checked }); await refresh(); }
      catch (e) { box.checked = !box.checked; toast(e.message, "warn"); }
    });
    const text = el("div", { class: "plan-item-text" },
      el("span", { class: "plan-item-label", text: t.label }),
      el("span", { class: "plan-item-meta" },
        t.kind ? el("span", { class: "chip", text: t.kind }) : null,
        t.minutes ? el("span", { class: "chip", text: `${t.minutes} min` }) : null,
        t.added_after_seal ? el("span", { class: "chip chip-added", text: "added later" }) : null,
        t.claimed ? el("span", { class: "chip chip-proof", text: "proof" }) : (t.status === "done" ? el("span", { class: "chip", text: "marked by you" }) : null),
        t.url ? el("a", { href: t.url, target: "_blank", rel: "noopener", class: "chip chip-link", text: "open" }) : null),
      dropped ? el("span", { class: "plan-drop-reason", text: "dropped: " + (t.drop_reason || "") }) : null);
    li.append(box, text);
    if (!compact && !dropped && !done) {
      const dropBtn = el("button", { type: "button", class: "btn-ghost plan-drop-btn", text: "Drop…" });
      dropBtn.addEventListener("click", () => {
        if (li.querySelector(".plan-drop-form")) return;
        const reason = el("input", { type: "text", class: "form-input", placeholder: "Why? (shown in the review)" });
        const ok = el("button", { type: "button", class: "btn-sec btn-sm", text: "Drop it" });
        const cancel = el("button", { type: "button", class: "btn-ghost", text: "Keep", onclick: () => form.remove() });
        const form = el("div", { class: "plan-drop-form" }, reason, ok, cancel);
        ok.addEventListener("click", async () => {
          try { await api("/ritual/target/drop", { target_id: t.id, reason: reason.value }); await refresh(); }
          catch (e) { toast(e.message, "warn"); reason.focus(); }
        });
        reason.addEventListener("keydown", (e) => { if (e.key === "Enter") ok.click(); if (e.key === "Escape") form.remove(); });
        li.append(form);
        reason.focus();
      });
      li.append(dropBtn);
    }
    return li;
  }

  function renderLive() {
    $("plan-compose").hidden = true;
    $("plan-live").hidden = false;
    $("plan-live-line").textContent = STATE.contract_line;
    const ts = STATE.targets || [];
    const doneN = ts.filter((t) => t.status === "done" || t.claimed).length;
    const dropN = ts.filter((t) => t.status === "dropped").length;
    $("plan-live-meta").textContent = `${doneN} of ${ts.length - dropN} done` + (dropN ? ` · ${dropN} dropped` : "") +
      (STATE.form === "quick" ? " · quick plan" : "");
    $("plan-live-list").replaceChildren(...ts.map((t) => targetItem(t)));
    const it = STATE.if_then || {};
    const box = $("plan-live-ifthen");
    box.hidden = !it.expected_obstacle;
    if (it.expected_obstacle) {
      box.replaceChildren(el("div", { class: "plan-label", text: "You said" }),
        el("p", { text: `IF ${it.expected_obstacle} THEN ${it.if_then_response}. Back to work when ${it.return_condition}.` }));
    }
  }

  async function addLive() {
    const label = $("plan-live-add").value.trim();
    if (!label) return;
    try {
      await api("/ritual/target/add", { label, kind: $("plan-live-kind").value.trim().toLowerCase() });
      $("plan-live-add").value = "";
      await refresh();
      $("plan-live-add").focus();
    } catch (e) { toast(e.message, "warn"); }
  }

  // -------------------------------------------------------- desk card
  function renderDeskCard() {
    const badge = $("desk-contract-status-badge");
    const line = $("desk-anchor-next");
    const list = $("desk-plan-list");
    const btn = $("btn-open-plan");
    const hint = $("desk-plan-hint");
    const tileLine = $("tile-anchor-next");
    if (!STATE || !STATE.sealed) {
      if (badge) { badge.textContent = "No plan yet"; badge.className = "card-badge info"; }
      if (line) line.textContent = "No plan sealed today.";
      if (list) list.replaceChildren();
      if (btn) btn.textContent = "Plan today";
      if (hint) hint.textContent = "Write it when you are ready. Nothing is blocked until you seal one.";
      if (tileLine) tileLine.textContent = "No plan sealed today";
      return;
    }
    const ts = STATE.targets || [];
    const live = ts.filter((t) => t.status !== "dropped");
    const doneN = live.filter((t) => t.status === "done" || t.claimed).length;
    if (badge) { badge.textContent = `${doneN} / ${live.length} done`; badge.className = "card-badge " + (doneN === live.length && live.length ? "success" : "info"); }
    if (line) line.textContent = STATE.contract_line;
    if (tileLine) tileLine.textContent = STATE.contract_line;
    if (list) list.replaceChildren(...ts.slice(0, 8).map((t) => targetItem(t, { compact: true })));
    if (btn) btn.textContent = "Open plan";
    if (hint) hint.textContent = "Tick targets here or in the plan panel. Add or drop from the panel.";
  }

  // -------------------------------------------- add from Vidura library
  let vTimer = 0;
  async function searchVidura() {
    const q = $("plan-vidura-q").value.trim();
    const box = $("plan-vidura-results");
    if (q.length < 2) { box.replaceChildren(); return; }
    try {
      const d = await api(`/api/vidura/browse?q=${encodeURIComponent(q)}&limit=8&sort=relevance`);
      box.replaceChildren(...(d.items.length ? d.items.map((it) => el("button", {
        type: "button", class: "plan-vidura-hit",
        onclick: (e) => {
          addRow({ label: it.title, url: it.url, source: "vidura", minutes: it.duration_s ? Math.max(1, Math.round(it.duration_s / 60)) : "" });
          e.currentTarget.disabled = true;
        },
      }, el("span", { class: "hit-title", text: it.title }),
         el("span", { class: "hit-meta", text: [it.facet_form, it.duration_s ? Math.round(it.duration_s / 60) + " min" : "", it.source.replace(/_/g, " ")].filter(Boolean).join(" · ") }))) :
        [el("div", { class: "plan-sub", text: "Nothing saved matches that." })]));
    } catch (e) { box.replaceChildren(el("div", { class: "plan-sub", text: "Library unavailable: " + e.message })); }
  }

  // ------------------------------------------------------------ state
  async function refresh() {
    try {
      STATE = await api("/ritual/state");
    } catch (e) {
      return;
    }
    $("plan-date").textContent = STATE.date || "today";
    $("plan-kinds").replaceChildren(...(STATE.kind_suggestions || []).map((k) => el("option", { value: k })));
    if (STATE.sealed) renderLive(); else renderCompose();
    renderDeskCard();
  }

  function wire() {
    if (!$("plan-drawer")) return;
    for (const id of ["btn-open-plan", "btn-open-plan-top"]) { const b = $(id); if (b) b.addEventListener("click", open); }
    $("btn-close-plan").addEventListener("click", close);
    $("plan-scrim").addEventListener("click", close);
    $("plan-add-row").addEventListener("click", () => addRow().querySelector(".plan-row-label").focus());
    $("plan-seal").addEventListener("click", seal);
    $("plan-reuse").addEventListener("click", reuseLast);
    $("plan-live-add-btn").addEventListener("click", addLive);
    $("plan-live-add").addEventListener("keydown", (e) => { if (e.key === "Enter") addLive(); });
    $("plan-vidura-q").addEventListener("input", () => { clearTimeout(vTimer); vTimer = setTimeout(searchVidura, 220); });
    $("plan-from-vidura").addEventListener("toggle", () => { if ($("plan-from-vidura").open) $("plan-vidura-q").focus(); });
    $("plan-line").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); const f = document.querySelector("#plan-rows .plan-row-label"); if (f) f.focus(); } });
    const auto = $("plan-autoopen");
    auto.checked = localStorage.getItem("dhriti_plan_autoopen") === "1";
    auto.addEventListener("change", () => localStorage.setItem("dhriti_plan_autoopen", auto.checked ? "1" : "0"));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && isOpen()) { close(); e.stopPropagation(); return; }
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || "") || (e.target && e.target.isContentEditable);
      if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey && (e.key === "p" || e.key === "P") && !isOpen()) { e.preventDefault(); open(); }
    }, true);
    // art-view tile for the contract opens the plan too
    document.querySelectorAll('[data-tile-id="1"]').forEach((t) => t.addEventListener("dblclick", open));

    refresh().then(() => {
      const today = STATE && STATE.date;
      if (STATE && !STATE.sealed && auto.checked && localStorage.getItem("dhriti_plan_autoopened") !== today) {
        localStorage.setItem("dhriti_plan_autoopened", today);
        open();
      }
    });
    setInterval(() => { if (!isOpen()) refresh(); }, 30000);
  }

  window.DhritiPlan = { open, close, refresh };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire); else wire();
})();
