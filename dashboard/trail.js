/* trail.js: one day of searches, AI chats and videos as branches: what led to
 * what (dhriti/trail.py). "In order" is the same day by the clock. Counts only
 * what is stored; time is counted only while a page was really in front. */
(() => {
  "use strict";
  const nm = (x) => (x === "Other topic" ? "Subject not recognised" : x);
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
  const SHOW = { tree: "Branches", all: "In order", on: "On a goal", off: "Not on a goal", jump: "Jumps" };
  let day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : today, show = "tree", data = null, last = "", editing = "";
  const open = new Map();       // what the operator opened or closed, kept over refreshes

  async function load(quiet) {
    try {
      const d = await api("trail_day", { day }), s = JSON.stringify(d);
      $("msg").textContent = "";
      // a refresh must not pull a menu or a half-typed line away
      if (quiet && (s === last || /^(SELECT|INPUT)$/.test((document.activeElement || {}).tagName))) return;
      data = d; last = s; draw();
    } catch (e) { fail(e); }
  }
  const act = (t, fn) => mk("button", { type: "button", className: "link", textContent: t, onclick: async () => { try { await fn(); await load(); } catch (x) { fail(x); } } });
  const took = (s) => (s >= 90 ? Math.round(s / 60) + " min" : s >= 30 ? "1 min" : "");
  const clock = (at) => new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const facts = (...x) => x.filter(Boolean).join(" · ");

  // ------------------------------------------------------------ branches
  function how(n) {
    const plain = { "same subject": "same subject", "clicked from there": "opened from there", "linked by you": "linked by you" }[n.link];
    const t = !n.link ? "" : plain || n.link;
    return facts(t ? (n.sure === "maybe" ? "maybe: " : "") + t : "", n.also ? "also touches " + n.also : "", n.times > 1 ? `opened ${n.times} times` : "");
  }
  function mover(n) {       // change what an entry came from
    const inside = new Set(), walk = (x) => { inside.add(x.id); x.children.forEach(walk); }; walk(n);
    const sel = mk("select", { className: "mv" }, mk("option", { value: "?", textContent: "Came from…" }), mk("option", { value: "", textContent: "Nothing, it is its own start" }));
    sel.setAttribute("aria-label", `What led to ${n.name}`);
    const add = (x) => { if (!inside.has(x.id)) sel.append(mk("option", { value: x.id, textContent: `${clock(x.at)}  ${x.name}` })); x.children.forEach(add); };
    data.branches.forEach((b) => add(b.top));
    sel.onchange = async () => { if (sel.value === "?") return; try { await api("trail_relink", { id: n.id, parent: sel.value }); sel.blur(); await load(); } catch (e) { fail(e); } };
    return sel;
  }
  function prov(n) {
    const txt = (n.detail || "").trim(), url = /^https?:\/\//.test(n.url || "") ? n.url : "";
    if (!txt && !url) return null;
    const shown = txt.length > 140 ? txt.slice(0, 140).trimEnd() + "…" : txt;
    return mk("p", { className: "prov", title: txt || url },
      shown ? mk("span", { textContent: "“" + shown + "”" }) : null,
      shown && url ? " · " : "",
      url ? mk("a", { className: "prov-url", href: url, target: "_blank", rel: "noopener noreferrer", textContent: "Open ↗" }) : null);
  }
  const mark = (n) => (n.mark === "on" ? mk("span", { className: "on", textContent: "✓", title: `fits "${n.goal || "a goal"}"` }) : n.mark === "off" ? mk("span", { className: "off", textContent: "✕", title: "not on a goal" }) : null);
  function node(n) {
    const hideBtn = mk("button", { type: "button", className: "link", textContent: n.redacted ? "Restore" : "Hide (keep time)",
      onclick: async () => { try { await fetch("/api/entry/redact", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: n.id, action: n.redacted ? "restore" : "redact" }) }); await load(); } catch (x) { fail(x); } } });
    const metaBadges = [];
    if (n.project && !n.redacted) metaBadges.push(mk("span", { className: "chip-mini prj", textContent: n.project, title: "Discovered project / arc" }));
    if (n.domain && !n.redacted) metaBadges.push(mk("span", { className: "chip-mini dom", textContent: n.domain, title: "Coarse domain" }));
    const line = mk("div", { className: "node" + (editing === n.id ? " edit" : "") }, mk("div", { className: "nm" }, mk("b", { textContent: n.name, style: n.redacted ? "font-style:italic;color:var(--mut)" : "" }), mark(n), ...metaBadges, mk("span", { className: "w", textContent: facts(clock(n.at), n.place || n.surface, took(n.secs)) }),
        mk("button", { type: "button", className: "link ed", textContent: "Edit", title: "Change what led here, hide for showcase, or delete", onclick: () => { editing = editing === n.id ? "" : n.id; draw(); } })),
      n.redacted ? mk("p", { className: "prov", textContent: "Hidden by you — timestamp, app and duration are kept honest." }) : prov(n),
      how(n) ? mk("p", { textContent: how(n) }) : null, n.points.length && !n.redacted ? mk("p", { textContent: "The answer covers: " + n.points.join(", ") }) : null,
      mk("div", { className: "acts" }, mover(n), hideBtn, act("Delete", () => api("trail_drop", { id: n.id }))));
    const box = mk("div", { id: "n-" + n.id, className: "leg " + (n.sure === "maybe" ? "maybe" : n.move === "away" ? "away" : "") }, line);
    n.children.forEach((c) => box.append(node(c)));
    return box;
  }
  function sayer(b) {       // the sentence is Dhriti's guess until the operator writes a better one
    const p = mk("p", { className: "guess" }, b.guess ? mk("span", { textContent: (b.said ? "" : "Dhriti's guess: ") + b.guess }) : null);
    const edit = mk("button", { type: "button", className: "link", textContent: b.guess ? "Correct it" : "Describe it", onclick: () => {
      const i = mk("input", { value: b.guess, maxLength: 160 }); i.setAttribute("aria-label", "What this branch is about");
      let done = false;
      const save = async (ok) => { if (done) return; done = true; i.remove(); try { if (ok && i.value.trim() !== b.guess) await api("trail_branch", { id: b.id, said: i.value }); await load(); if (!ok) draw(); } catch (e) { fail(e); } };
      i.onkeydown = (e) => { if (e.key === "Enter") save(true); if (e.key === "Escape") save(false); }; i.onblur = () => save(true);
      p.replaceChildren(i); i.focus(); } });
    p.append(edit); return p;
  }
  function branch(b, i) {
    const kids = b.top.children.map((c) => c.name), box = mk("details", { className: "branch", open: open.has(b.id) ? open.get(b.id) : i === 0 });
    box.ontoggle = () => open.set(b.id, box.open);
    const set = (what) => () => api("trail_branch", { id: b.id, ...what });
    box.append(mk("summary", {}, mk("h2", { textContent: b.title || nm(b.name) }),
      mk("span", { className: "w", textContent: facts(clock(b.start), count(b.count, "entry", "entries"), took(b.secs), b.steps ? count(b.steps, "change") + " of subject" : "", b.flag === "purpose" ? "on purpose" : b.flag === "parked" ? "parked" : "") }),
      mk("span", { className: "kids", textContent: "→ " + kids.slice(0, 3).join(", ") + (kids.length > 3 ? ` and ${kids.length - 3} more` : "") })), sayer(b));
    if (b.top.from) box.append(mk("p", { className: "guess" }, `Continues "${b.top.from.name}" of `, mk("button", { type: "button", className: "link", textContent: b.top.from.day, onclick: () => go(b.top.from.day) })));
    const top = node(b.top); top.classList.add("root"); box.append(top);
    const foot = mk("div", { className: "foot" });
    if (!b.goal && (b.worth || b.count >= 3 || b.secs >= 300)) {
      const w = b.worth, ask = (v, t) => { const x = act(t, set({ worth: w === v ? "" : v })); x.className = "chip"; x.setAttribute("aria-pressed", String(w === v)); return x; };
      foot.append(mk("span", { textContent: took(b.secs) ? `Worth ${took(b.secs)}?` : "Worth the time?" }), ask("yes", "Yes"), ask("no", "No"));
    }
    foot.append(act(b.flag === "parked" ? "Unpark" : "Park this branch", set({ flag: b.flag === "parked" ? "" : "parked" })),
      act(b.flag === "purpose" ? "Not on purpose" : "Exploring on purpose", set({ flag: b.flag === "purpose" ? "" : "purpose" })));
    box.append(foot); return box;
  }
  function drawTree() {
    const many = data.branches.filter((b) => b.count > 1), one = data.branches.filter((b) => b.count === 1);
    const out = many.map(branch);
    if (one.length) {
      const box = mk("details", { className: "branch quiet", open: open.has("one") ? open.get("one") : !many.length }); box.ontoggle = () => open.set("one", box.open);
      box.append(mk("summary", {}, mk("h2", { textContent: "On their own" }), mk("span", { className: "w", textContent: `${count(one.length, "entry", "entries")} not connected to anything` })), ...one.map((b) => { const n = node(b.top); n.classList.add("root"); return n; }));
      out.push(box);
    }
    $("list").replaceChildren(...out);
  }
  const long = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  function drawShort() {       // where the measured time went (trail.py _short)
    const s = data.short, box = $("short"); box.hidden = !s; if (!s) return;
    const bar = (b) => { const f = mk("i"); f.style.width = Math.max(2, Math.round((100 * b.secs) / s.top[0].secs)) + "%"; return mk("div", { className: "bar" }, mk("span", { textContent: b.name }), mk("span", { className: "rl" }, f), mk("span", { className: "w", textContent: long(b.secs) })); };
    const hour = mk("select", { className: "mv", onchange: async () => { try { await api("trail_evening", { hour: +hour.value }); hour.blur(); } catch (e) { fail(e); } } });
    for (let h = 15; h < 24; h++) hour.append(mk("option", { value: h, textContent: h + ":00", selected: h === data.hour }));
    hour.setAttribute("aria-label", "Hour the pill shows this");
    const see = s.away && mk("button", { type: "button", className: "link", textContent: "Show it", onclick: () => {
      const b = data.branches.find((x) => { const has = (n) => n.id === s.away.id || n.children.some(has); return has(x.top); });
      if (b) { show = "tree"; open.set(b.count > 1 ? b.id : "one", true); draw(); const n = document.getElementById("n-" + s.away.id); if (n) { n.scrollIntoView({ block: "center" }); n.classList.add("hit"); } } } });
    box.replaceChildren(mk("h2", { textContent: "Where the time went" }), mk("p", { className: "w", textContent: facts(long(s.secs) + " with these pages in front", s.goals ? (s.on >= 30 ? long(s.on) : "none") + " on a goal" : "") }), ...s.top.map(bar),
      s.more ? mk("p", { className: "w", textContent: `and ${count(s.more, "smaller branch", "smaller branches")}` }) : null || "",
      s.away ? mk("p", { className: "awayp" }, `The change of subject that took the most: ${s.away.from} → ${s.away.to} at ${clock(s.away.at)}, ${long(s.away.secs)}. `, see) : "",
      day === today ? mk("p", { className: "w" }, "The pill shows this once in the evening, from ", hour) : "");
  }
  function drawParked() {
    const p = data.parked; $("parked").hidden = !p.length;
    $("parked").replaceChildren(mk("h2", { textContent: "Parked branches" }), ...p.map((b) => {
      const d = iso(new Date(b.start * 1000));
      return mk("div", { className: "pk" }, mk("div", {}, mk("b", { textContent: b.title || nm(b.name) + (b.last !== b.name ? " → " + nm(b.last) : "") }), mk("p", { textContent: facts(b.guess, count(b.count, "entry", "entries"), took(b.secs)) })),
        d !== day ? mk("button", { type: "button", className: "link", textContent: "Open " + d, onclick: () => { open.set(b.id, true); go(d); } }) : null, act("Unpark", () => api("trail_branch", { id: b.id, flag: "" })));
    }));
  }

  // ------------------------------------------------------------- the page
  function draw() {
    const all = data.entries, n = (f) => all.filter(f).length;
    const goalDay = all.some((e) => /^(on|off|unsure)$/.test(e.mark));
    $("day").textContent = day === today ? "Today" : new Date(day + "T12:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
    const earlier = data.days.filter((d) => d < day), later = data.days.filter((d) => d > day);
    if (day !== today && !later.includes(today)) later.unshift(today);
    $("prev").disabled = !earlier.length; $("next").disabled = day === today || !later.length;
    $("prev").onclick = () => go(earlier[0]); $("next").onclick = () => go(later[later.length - 1]);
    const kinds = [["search", "search", "searches"], ["chat", "chat message"], ["youtube", "video"]].map(([s, a, b]) => [n((e) => e.surface === s), a, b]).filter((k) => k[0]).map((k) => count(...k));
    $("sum").textContent = !all.length ? "" : `${kinds.join(", ")}. ${goalDay ? `${n((e) => e.mark === "on")} on a goal, ${n((e) => e.mark === "off")} not${n((e) => e.mark === "unsure") ? `, ${n((e) => e.mark === "unsure")} not clear` : ""}. ` : ""}${count(data.branches.filter((b) => b.count > 1).length, "branch", "branches")}.`;
    drawShort(); drawParked();
    $("show").hidden = !all.length; $("clear").hidden = !all.length;
    $("show").replaceChildren(...Object.entries(SHOW).filter(([k]) => goalDay || /^(tree|all|jump)$/.test(k)).map(([k, t]) => {
      const b = mk("button", { type: "button", className: "chip", textContent: t, onclick: () => { show = k; draw(); } }); b.setAttribute("aria-pressed", String(show === k)); return b; }));
    if (show === "tree" && all.length) return drawTree();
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
      row.append(mk("div", { className: "at", textContent: d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }) }), mk("div", { className: "rail" }),
        mk("div", { className: "what" }, mk("b", { textContent: e.label || nm(e.topic) }), prov(e), mk("p", {}, e.place || e.surface, fits ? " · " : "", fits), e.points.length ? mk("p", { textContent: "The answer covers: " + e.points.join(", ") }) : null),
        mk("div", { className: "acts" }, e.h && /^(on|off|unsure)$/.test(e.mark) ? act(e.mark === "on" ? "Not on a goal" : "It fits", () => api("correct", { text_sha256: e.h, on_focus: e.mark !== "on", trail_id: e.id, source: "trail" })) : null,
          act("Delete", () => api("trail_drop", { id: e.id }))));
      out.push(row);
      if (linked && i < rows.length - 1 && brk(e)) out.push(mk("p", { className: "gap " + e.step, textContent: e.step === "jump" ? `jumped from ${rows[i + 1].label || nm(rows[i + 1].topic)}` : e.step === "start" ? "a break" : "distance not clear" }));
    });
    $("list").replaceChildren(...out);
  }
  function go(d) { day = d; show = "tree"; history.replaceState(null, "", "#" + d); load(); }
  $("clear").onclick = async () => {
    if (!confirm(`Delete all ${data.entries.length} entries of this day? This cannot be undone.`)) return;
    try { await api("trail_clear", { day }); await load(); } catch (e) { fail(e); }
  };
  let discoveryLoaded = false;
  async function loadDiscovery() {
    if (discoveryLoaded) return;
    const box = $("discovery"), list = $("discovery-list");
    if (!box || !list) return;
    discoveryLoaded = true;
    try {
      const r = await fetch("/api/discovery/graph?days=14");
      if (!r.ok) return;
      const g = await r.json();
      const edges = g.inferred_edges || [], concepts = g.concepts || [];
      if (!edges.length && !concepts.length) return;
      box.hidden = false;
      const items = [];
      if (g.story) items.push(mk("p", { className: "prov", textContent: g.story }));
      if (concepts.length) {
        items.push(mk("h3", { textContent: "Emergent clusters" }));
        items.push(...concepts.slice(0, 6).map((c) => mk("p", { className: "prov", textContent: `${c.name} — ${(c.members || []).slice(0, 4).join(", ")} (${(c.sessions || []).length} day(s))` })));
      }
      if (edges.length) {
        items.push(mk("h3", { textContent: `Inferred links (${edges.length})` }));
        items.push(...edges.slice(0, 10).map((e) => mk("p", { className: "prov", textContent: `${e.src_label} ↔ ${e.dst_label} · ${e.provenance}` })));
      }
      list.replaceChildren(...items);
    } catch (_) { /* optional panel */ }
  }
  // entries that waited for Groq's limit are linked when the page opens
  load().then(() => { loadDiscovery(); return api("trail_link"); }).then((r) => { if (r && r.linked) load(true); }).catch(() => {});
  setInterval(() => { if (!document.hidden && day === today) load(true); }, 20000);
})();
