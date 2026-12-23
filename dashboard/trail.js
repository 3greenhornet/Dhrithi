/* trail.js: one day of searches, AI chats and videos as two-word topics
 * (dhriti/trail.py). Counts only what is stored; nothing is estimated. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch("/api/focus/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const iso = (d) => new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const today = iso(new Date());
  const count = (n, one, many) => `${n} ${n === 1 ? one : many || one + "s"}`;
  const SHOW = { all: "Everything", on: "On a goal", off: "Not on a goal", jump: "Jumps" };
  let day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : today, show = "all", data = null;

  async function load() {
    try { data = await api("trail_day", { day }); $("msg").textContent = ""; draw(); } catch (e) { fail(e); }
  }
  function draw() {
    const all = data.entries, n = (f) => all.filter(f).length;
    const goalDay = all.some((e) => /^(on|off|unsure)$/.test(e.mark));
    $("day").textContent = day === today ? "Today" : new Date(day + "T12:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
    const earlier = data.days.filter((d) => d < day), later = data.days.filter((d) => d > day);
    if (day !== today && !later.includes(today)) later.unshift(today);
    $("prev").disabled = !earlier.length; $("next").disabled = day === today || !later.length;
    $("prev").onclick = () => go(earlier[0]); $("next").onclick = () => go(later[later.length - 1]);
    const kinds = [["search", "search", "searches"], ["chat", "chat message"], ["youtube", "video"]].map(([s, a, b]) => [n((e) => e.surface === s), a, b]).filter((k) => k[0]).map((k) => count(...k));
    $("sum").textContent = !all.length ? "" : `${kinds.join(", ")}. ${goalDay ? `${n((e) => e.mark === "on")} on a goal, ${n((e) => e.mark === "off")} not${n((e) => e.mark === "unsure") ? `, ${n((e) => e.mark === "unsure")} not clear` : ""}. ` : ""}${count(n((e) => e.step === "jump"), "jump")} between topics.`;
    $("show").hidden = !all.length; $("clear").hidden = !all.length;
    $("show").replaceChildren(...Object.entries(SHOW).filter(([k]) => goalDay || k === "all" || k === "jump").map(([k, t]) => {
      const b = mk("button", { type: "button", className: "chip", textContent: t, onclick: () => { show = k; draw(); } }); b.setAttribute("aria-pressed", String(show === k)); return b; }));
    const rows = all.filter((e) => show === "all" || e.mark === show || e.step === show).reverse();   // newest first
    if (!rows.length) {
      return $("list").replaceChildren(mk("p", { className: "empty", textContent: all.length ? "Nothing of this kind on this day." : day === today ? "Nothing yet today. Searches, AI chat messages and YouTube videos appear here as you go." : "Nothing was kept on this day." }));
    }
    const out = [];
    rows.forEach((e, i) => {
      const linked = show === "all", brk = (x) => !linked || !x || x.step === "jump" || x.step === "start" || x.step === "unclear";
      const d = new Date(e.at * 1000), row = mk("div", { className: ["row", e.mark, i === 0 || brk(rows[i - 1]) ? "first" : "", brk(e) || i === rows.length - 1 ? "last" : ""].join(" ") });
      const fits = e.mark === "on" ? mk("span", { className: "on", textContent: `✓ fits "${e.goal || "a goal"}"` }) : e.mark === "off" ? mk("span", { className: "off", textContent: "✕ not on a goal" })
        : e.mark === "unsure" ? "? not clear if it fits a goal" : goalDay ? "not checked against goals" : "";
      const act = (t, fn) => mk("button", { type: "button", className: "link", textContent: t, onclick: async () => { try { await fn(); await load(); } catch (x) { fail(x); } } });
      row.append(mk("div", { className: "at", textContent: d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }) }), mk("div", { className: "rail" }),
        mk("div", { className: "what" }, mk("b", { textContent: e.topic }), mk("p", {}, e.place || e.surface, fits ? " · " : "", fits), e.points.length ? mk("p", { textContent: "The answer covers: " + e.points.join(", ") }) : null),
        mk("div", { className: "acts" }, e.h && /^(on|off|unsure)$/.test(e.mark) ? act(e.mark === "on" ? "Not on a goal" : "It fits", () => api("correct", { text_sha256: e.h, on_focus: e.mark !== "on", trail_id: e.id, source: "trail" })) : null,
          act("Delete", () => api("trail_drop", { id: e.id }))));
      out.push(row);
      if (linked && i < rows.length - 1 && brk(e)) out.push(mk("p", { className: "gap " + e.step, textContent: e.step === "jump" ? `jumped from ${rows[i + 1].topic}` : e.step === "start" ? "a break" : "distance not clear" }));
    });
    $("list").replaceChildren(...out);
  }
  function go(d) { day = d; show = "all"; history.replaceState(null, "", "#" + d); load(); }
  $("clear").onclick = async () => {
    if (!confirm(`Delete all ${data.entries.length} entries of this day? This cannot be undone.`)) return;
    try { await api("trail_clear", { day }); await load(); } catch (e) { fail(e); }
  };
  load();
  setInterval(() => { if (!document.hidden && day === today) load(); }, 20000);
})();
