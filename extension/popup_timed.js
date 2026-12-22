/* popup_timed.js: open a timed site for some minutes, with what it is for.
 * The background worker does the work (rules, end alarm, waiting tabs). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids); return e; };
  const ask = (m) => new Promise((res) => chrome.runtime.sendMessage(m, (r) => { void chrome.runtime.lastError; res(r || { ok: false, error: "no answer from the extension" }); }));
  const clock = (s) => new Date(s * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const day = (s) => new Date(s * 1000).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
  let picked = null;

  async function act(m) {
    const r = await ask(m);
    if (r.error) { $("timed-flash").textContent = "Not changed: " + r.error + "."; return; }
    picked = null; $("timed-flash").textContent = ""; paint(r);
  }
  function row(s, minutes) {
    const open = s.until * 1000 > Date.now();
    const used = s.times_today ? ` · today ${s.times_today}×, ${s.minutes_today} min` : "";
    const li = mk("li", { className: "timed-row" });
    const head = mk("div", { className: "timed-head" }, mk("b", { textContent: s.site }));
    li.append(head);
    if (s.waiting) {
      head.append(mk("span", { textContent: s.opens_at ? `locked until ${day(s.opens_at)} ${clock(s.opens_at)}` : "on the locked list" }));
      return li;
    }
    head.append(mk("span", { textContent: (open ? `open until ${clock(s.until)}` : "closed") + used }));
    if (open) {
      head.append(mk("button", { type: "button", className: "btn btn-sm", textContent: "Close now", onclick: () => act({ type: "TIMED_CLOSE", site: s.site }) }));
      li.append(mk("div", { className: "timed-why", textContent: "for: " + s.why }));
      return li;
    }
    if (picked !== s.site) {
      head.append(mk("button", { type: "button", className: "btn btn-sm", textContent: "Open…", onclick: () => { picked = s.site; paint(); } }));
      return li;
    }
    const why = mk("input", { type: "text", className: "focus-input", maxLength: 200, placeholder: "What do you need it for?", ariaLabel: "What do you need " + s.site + " for?" });
    const btns = minutes.map((m) => mk("button", { type: "button", className: "btn btn-sm", disabled: true, textContent: `${m} min`,
      onclick: () => { btns.forEach((b) => { b.disabled = true; }); act({ type: "TIMED_OPEN", site: s.site, minutes: m, why: why.value }).then(() => { btns.forEach((b) => { b.disabled = false; }); }); } }));
    why.addEventListener("input", () => btns.forEach((b) => { b.disabled = why.value.trim().length < 3; }));
    li.append(why, mk("div", { className: "guardset-row" }, ...btns));
    setTimeout(() => why.focus(), 0);
    return li;
  }
  let last = { sites: [] };
  function paint(st) {
    if (st) last = st;
    $("timed-card").hidden = !(last.sites || []).length;
    $("timed-list").replaceChildren(...(last.sites || []).map((s) => row(s, last.minutes || [10, 20, 30])));
  }
  ask({ type: "TIMED_STATE" }).then((st) => {
    const h = (st.sites || []).find((s) => s.site === st.here);
    if (h && !h.waiting && h.until * 1000 <= Date.now()) picked = h.site;   // on its wall: the question is already open
    paint(st);
  });
})();
