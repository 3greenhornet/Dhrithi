/* popup_timed.js: the sites that ask for time. The minutes are typed on the
 * site itself (timegate.html); here each question is switched on or off. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids); return e; };
  const ask = (m) => new Promise((res) => chrome.runtime.sendMessage(m, (r) => { void chrome.runtime.lastError; res(r || { error: "the extension did not answer" }); }));
  const clock = (ms) => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  async function act(m) {
    const r = await ask(m);
    $("timed-flash").textContent = r.error ? "Not changed: " + r.error + "." : "";
    if (!r.error) paint(r);
    return !r.error;
  }
  function row(s) {
    const used = s.times_today ? ` · ${s.minutes_today} min today` : "";
    const text = s.waiting ? "still locked in Windows" : s.off ? "opens freely" : s.paused ? "opens freely while paused"
      : s.until > Date.now() ? `open until ${clock(s.until)}` : "asks for minutes when you visit";
    const box = mk("input", { type: "checkbox", checked: !s.off, onchange: () => act({ type: "TIMED_ASK", site: s.site, ask: box.checked }) });
    const li = mk("li", { className: "timed-row" });
    const head = mk("div", { className: "timed-head" },
      mk("label", { title: "Ticked: asks how many minutes. Unticked: opens freely." }, box, mk("b", { textContent: s.site })));
    if (!s.off && !s.paused && s.until > Date.now()) head.append(mk("button", { type: "button", className: "btn btn-sm", textContent: "Close now", onclick: () => act({ type: "TIMED_CLOSE", site: s.site }) }));
    const x = mk("button", { type: "button", className: "focus-x", textContent: "✕", title: "Take off this list (opens freely)", onclick: () => act({ type: "TIMED_REMOVE", site: s.site }) });
    x.setAttribute("aria-label", "Remove " + s.site);
    head.append(x);
    li.append(head, mk("div", { className: "timed-why", textContent: text + used }));
    return li;
  }
  function paint(st) { $("timed-list").replaceChildren(...(st.sites || []).map(row)); }
  $("timed-add").addEventListener("keydown", async (e) => {
    if (e.key !== "Enter" || !e.target.value.trim()) return;
    if (await act({ type: "TIMED_ADD", site: e.target.value.trim() })) e.target.value = "";
  });
  ask({ type: "TIMED_STATE" }).then((st) => { if (st.error) $("timed-flash").textContent = st.error; else paint(st); });
})();
