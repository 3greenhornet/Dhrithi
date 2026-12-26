/* chats.js: how Dhriti read each AI chat (dhriti/chats.py): lines of thought, every exchange with the reason, and corrections. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const when = (t) => { const d = new Date(t * 1000), h = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }); return d.toDateString() === new Date().toDateString() ? "today " + h : d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) + " " + h; };
  const WHO = { groq: "Read by Groq from your questions", groq2: "Read by Groq's smaller model from your questions", laptop: "Read on this laptop", you: "Corrected by you", "": "First sorting on this laptop, not read as a whole yet" };
  const many = (n, a, b) => `${n} ${n === 1 ? a : b}`;
  const spans = (ns) => { const o = []; for (const n of ns) { const l = o[o.length - 1]; if (l && n === l[1] + 1) l[1] = n; else o.push([n, n]); } return o.map(([a, b]) => (a === b ? a : `${a} to ${b}`)).join(", "); };
  let list = null, chat = null, last = "", id = /^[0-9a-f]{16}$/.test(location.hash.slice(1)) ? location.hash.slice(1) : "";
  const open = new Set();

  async function load(quiet) {
    try {
      list = await api("/api/chats/list");
      if (!list.chats.some((c) => c.id === id)) id = (list.chats[0] || {}).id || "";
      const v = id ? (await api("/api/chats/view", { conv: id })).chat : null, s = JSON.stringify([list, v]);
      $("msg").textContent = "";
      if (quiet && (s === last || (document.activeElement && /INPUT|SELECT/.test(document.activeElement.tagName)))) return;
      chat = v; last = s; draw();
    } catch (e) { fail(e); }
  }
  const act = async (path, body, busy) => { const t = busy && busy.textContent; if (busy) { busy.disabled = true; busy.textContent = "Reading"; } try { const r = await api(path, body); if (r.wait) $("msg").textContent = `Groq's limit is reached, this laptop's reading is shown. Tried again in ${r.wait} s.`; const m = $("msg").textContent; await load(); if (r.wait) $("msg").textContent = m; } catch (e) { fail(e); } if (busy) { busy.disabled = false; busy.textContent = t; } };
  const quietly = (text, fn) => mk("button", { type: "button", className: "link", textContent: text, onclick: fn });

  function draw() {
    const n = list.chats.length, s = list.score, seen = s.right + s.wrong;
    $("sum").replaceChildren(...(!n
      ? !list.on
        ? ["Keeping chats is switched off, so new exchanges aren't saved here. Use the button below to turn it on, or read ", mk("a", { className: "link", href: "/guide#privacy-modes", textContent: "Privacy & Modes" }), "."]
        : list.waiting ? [`${many(list.waiting, "message is", "messages are")} waiting; the chat is put together within two minutes.`] : ["No chat recorded yet."]
      : seen ? [`You checked ${many(seen, "exchange", "exchanges")}: ${s.right} read right, ${s.wrong} read wrong.`] : ["Check how each exchange was read. Right, or move it to where it belongs."]));
    const g = (list.left || [])[0]; if (g) $("sum").append(mk("small", { textContent: ` Groq answers ${g.of} requests a day on your key, ${g.left} were left ${when(g.at)}.` }));
    $("list").replaceChildren(...list.chats.map((c) => mk("button", { type: "button", aria: { current: String(c.id === id) }, onclick: () => { id = c.id; history.replaceState(null, "", "#" + id); load(); scrollTo(0, 0); } },
      mk("b", { textContent: c.lines[0] || "Not read yet" }), mk("span", { className: "w", textContent: `${c.private ? "Private window, " : ""}${c.place}, ${many(c.count, "exchange", "exchanges")}${c.lines.length > 1 ? `, ${c.lines.length} subjects` : ""}, ${when(c.last)}` }))));
    $("power").textContent = list.on ? "Stop keeping the words of chats" : "Keep chats for checking";
    $("power").onclick = () => act("/api/tester/feature", { id: "chat_record", level: list.on ? "off" : "on" });
    $("wipe").hidden = !n; $("wipe").onclick = () => confirm("Delete every kept chat and how it was read? The daily copy keeps it for up to 7 days.") && act("/api/chats/forget", { all: true });
    if (!chat) { $("one").replaceChildren(mk("p", { className: "none", textContent: "Ask something in ChatGPT, Claude or Gemini and it appears here. For a chat you already had: open it, open Dhriti's pill at the bottom right, and press \"Read this whole chat\"." })); return; }
    one();
  }

  function one() {
    const L = chat.lines, col = Object.fromEntries(L.map((l, i) => [l.line, "l" + Math.min(i, 6)])), by = Object.fromEntries(L.map((l) => [l.line, l]));
    const head = mk("section", { className: "now" }, mk("h2", { textContent: L.length > 1 ? `${L.length} lines of thought` : "One line of thought" }),
      mk("div", { className: "bar", aria: { hidden: "true" } }, ...chat.units.map((u) => mk("a", { className: u.hidden ? "no" : col[u.line] || "no", href: "#u" + u.n, title: `${u.n}. ${u.about || ""}`, tabIndex: -1, onclick: (e) => { e.preventDefault(); $("u" + u.n).scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); } }))),
      ...L.map((l) => {
        const h = mk("h3", { textContent: l.name + " " }), box = mk("div", { className: "ln " + col[l.line] }, h);
        box.append(quietly("rename", (e) => { const i = mk("input", { value: l.name, maxLength: 60, aria: { label: "Name of this line" } }); i.onkeydown = (k) => { if (k.key === "Enter") { i.blur(); act("/api/chats/rename", { conv: id, line: l.line, name: i.value }); } else if (k.key === "Escape") one(); }; h.replaceWith(i); e.target.remove(); i.focus(); }));
        if (l.aim) box.append(mk("p", { textContent: "Seems to want: " + l.aim }));
        if (l.changed) box.append(mk("p", { textContent: "How it moved: " + l.changed }));
        box.append(mk("span", { className: "w", textContent: `${many(l.messages.length, "exchange", "exchanges")} (${spans(l.messages)})${by[l.up] ? `, grew out of ${by[l.up].name}` : ""}${l.hand ? ", named by you" : { high: "", medium: ", fairly sure", low: ", unsure" }[l.sure]}` }));
        return box;
      }),
      mk("p", { className: "because" }, `${WHO[chat.reader] || ""}. `, chat.private ? "Private: read on this laptop only, never sent." : quietly("Read again", (e) => act("/api/chats/read", { conv: id }, e.target)), " ", quietly("Delete this chat", () => confirm("Delete this chat and how it was read? The chat in " + chat.place + " itself stays.") && act("/api/chats/forget", { conv: id }))));
    if (chat.said) head.append(mk("p", { textContent: chat.said }));
    const kin = ((list.chats.find((c) => c.id === id) || {}).kin || []).map((k) => list.chats.find((c) => c.id === k)).filter(Boolean);
    if (kin.length) head.append(mk("p", {}, "The same matter in other chats: ", ...kin.flatMap((c, i) => [i ? ", " : "", quietly(`${c.lines[0] || c.place} (${when(c.last)})`, () => { id = c.id; history.replaceState(null, "", "#" + id); load(); scrollTo(0, 0); })])));
    let before = 0;
    const xs = chat.units.map((u) => {
      if (u.hidden) return mk("section", { className: "x", id: "u" + u.n }, mk("p", { className: "because", textContent: `${u.n}. Words not shown: it holds a listed word or explicit text.${by[u.line] && L.length > 1 ? ` It belongs to ${by[u.line].name}.` : ""}` }));
      const l = by[u.line], turn = before && before !== u.line; before = u.line;
      const q = mk("blockquote", { className: open.has(u.id) ? "" : "cut", textContent: u.q || "The words were not kept." });
      const sel = mk("select", { aria: { label: `Exchange ${u.n} belongs to` }, onchange: (e) => { const v = e.target.value; e.target.blur(); if (v) act("/api/chats/move", { id: u.id, line: v === "new" ? 0 : +v }); } }, mk("option", { value: "", textContent: "Wrong, it belongs to" }),
        ...L.filter((x) => x.line !== u.line).map((x) => mk("option", { value: x.line, textContent: x.name })), mk("option", { value: "new", textContent: "a line of its own" }));
      const facts = [u.reader === "you" ? u.said : WHO[u.reader], u.seen.length ? `seen together with ${u.seen.length > 1 ? "messages" : "message"} ${spans(u.seen)}` : "", u.score ? `${Math.round(u.score * 100)} of 100 close to its nearest exchange` : ""].filter(Boolean).join(", ");
      return mk("section", { className: `x ${col[u.line] || ""}${turn ? " turn" : ""}`, id: "u" + u.n },
        mk("header", {}, mk("h3", { textContent: `${u.n}${u.about ? ". " + u.about : ""}` }), l ? mk("span", { className: "to", textContent: l.name }) : null, mk("span", { className: "w", textContent: u.at ? when(u.at) : "before Dhriti watched" })),
        q, u.q.length > 330 ? quietly(open.has(u.id) ? "Show less" : "Show all", () => { open.has(u.id) ? open.delete(u.id) : open.add(u.id); one(); }) : null,
        u.a ? mk("details", {}, mk("summary", { textContent: "The answer" }), mk("p", { textContent: u.a }), u.verdict && u.verdict.said ? mk("p", { className: "w", textContent: `Against the question: ${u.verdict.said}.` }) : null) : null,
        mk("p", { className: "because" }, mk("b", { textContent: "Why here: " + (u.why || "not read yet") + ". " }), facts ? facts[0].toUpperCase() + facts.slice(1) + "." : ""),
        mk("div", { className: "fix" }, mk("button", { type: "button", className: "chip", textContent: u.said === "right" ? "You said: right" : "Right", disabled: u.said === "right", onclick: () => act("/api/chats/move", { id: u.id, line: u.line }) }), sel));
    });
    const H = [...chat.history].reverse(), hist = H.length < 2 ? null : mk("section", { className: "hist" }, mk("h2", { textContent: "How the reading changed" }), mk("ol", {}, ...H.map((r) => mk("li", {}, mk("span", { className: "w", textContent: `After message ${r.upto}, ${(WHO[r.reader] || "").replace(/^\w/, (c) => c.toLowerCase())}` }),
      ...r.lines.map((l) => mk("p", { textContent: `${l.name} (${spans(l.messages)})${l.aim ? ": " + l.aim : ""}` }))))));
    $("one").replaceChildren(...[head, ...xs, hist].filter(Boolean));
  }
  load();
  setInterval(() => { if (!document.hidden) load(true); }, 15000);
})();
