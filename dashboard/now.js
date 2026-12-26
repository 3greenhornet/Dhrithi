/* Now: what Dhriti is doing (dhriti/works.py). Asked every three seconds while the page is in front. Nothing is made up: a part that did nothing says so. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props || {})) if (k in e) e[k] = v; else e.setAttribute(k, v); e.append(...kids.filter((k) => k || k === 0)); return e; };
  const GEAR = "M10.3 2h3.4l.5 2.6 1.9.8 2.2-1.5 2.4 2.4-1.5 2.2.8 1.9 2.6.5v3.4l-2.6.5-.8 1.9 1.5 2.2-2.4 2.4-2.2-1.5-1.9.8-.5 2.6h-3.4l-.5-2.6-1.9-.8-2.2 1.5-2.4-2.4 1.5-2.2-.8-1.9L1.4 13.7v-3.4L4 9.8l.8-1.9-1.5-2.2 2.4-2.4 2.2 1.5 1.9-.8zM12 8.5a3.5 3.5 0 100 7 3.5 3.5 0 000-7z";
  const gear = () => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "gear"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", GEAR); p.setAttribute("fill", "currentColor"); p.setAttribute("fill-rule", "evenodd"); s.append(p); return s; };
  let filter = "all", hold = false, seen = null, lost = 0;
  const ago = (s) => (s < 8 ? "just now" : s < 60 ? `${Math.round(s)} s ago` : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`);
  const every = (s) => (s >= 86400 ? "once a day" : s >= 120 ? `every ${s / 60} minutes` : s >= 60 ? "every minute" : s ? `every ${s} seconds` : "whenever there is something");
  const WHO = { laptop: "on this laptop", groq: "by Groq", browser: "from your click", list: "by your list", you: "corrected by you" };
  const WHAT = { subject: "Subject", kind: "What for", "led here": "Came", goal: "Your goal", sentence: "Seems to be about", guess: "A guess", block: "Check" };

  function row(x, now) {
    const t = mk("span", { className: "t", textContent: ago(now - x.at), title: new Date(x.at * 1000).toLocaleTimeString() }), key = x.kind + x.at;
    const li = mk("li", { className: `${x.kind}${x.failed ? " bad" : ""}${seen && !seen.has(key) ? " fresh" : ""}` }, t);
    if (x.kind === "job") { li.append(mk("p", {}, mk("b", { textContent: x.job + ": " }), x.failed ? `did not manage it, ${x.said}` : x.said)); return li; }
    const words = x.private ? "Something in a private window was kept" : x.hidden ? "Something with a listed word or explicit text was kept, its words are not shown here" : "";
    const box = mk("div", {}, words ? mk("p", { textContent: words + "." }) : mk("p", {}, mk("span", { className: "v", textContent: x.verb + " " }), x.text || "a page without a title", x.place ? mk("span", { className: "v", textContent: ` · ${x.place}` }) : null));
    const made = x.read.map((s) => mk("span", {}, mk("i", { textContent: (WHAT[s.what] || s.what) + ": " }), s.said === "Other topic" ? "none of the fixed ones fits" : s.said, mk("i", { textContent: WHO[s.by] ? ` (${WHO[s.by]})` : "" })));
    if (x.blocked) made.push(mk("span", { textContent: "Blocked." }));
    if (x.marked) made.push(mk("span", { textContent: "Marked, not blocked: testing is on." }));
    if (x.answer) made.push(mk("span", {}, mk("i", { textContent: "The answer was kept with it." })));
    if (made.length) box.append(mk("div", { className: "made" }, ...made));
    else if (!words && now - x.at < 240) box.append(mk("p", { className: "v wait", textContent: "Not read yet. That takes up to about two minutes." }));
    li.append(box);
    return li;
  }
  function tile(j, now) {
    const s = j.state, last = j.at ? ago(now - j.at) : "";
    const line = s === "off" ? "Off." : s === "busy" ? "Working this moment." : s === "first" ? "Has not had a turn yet." : `Last turn ${last}, ${every(j.every)}.`;
    const said = s === "off" ? null : j.failed || j.late ? mk("p", { className: "s", textContent: j.failed ? `Did not manage it: ${j.failed}. It tries again by itself.` : "Has not been heard of for a while." })
      : mk("p", { className: "s", textContent: j.said ? (/^\d|made|work|brought|started/.test(j.said) ? `${j.said[0].toUpperCase()}${j.said.slice(1)}, ${ago(now - j.said_at)}.` : `${j.n.toLocaleString()} ${j.n === 1 ? j.said.replace(/^(\w+)s\b/, "$1") : j.said} today.`) : s === "first" ? "" : "Nothing new to do so far today." });
    return mk("div", { className: "jb " + s }, gear(), mk("div", {}, mk("h3", { textContent: j.name }), mk("p", { textContent: j.what[0].toUpperCase() + j.what.slice(1) + "." }), said,
      mk("p", {}, line, s === "off" ? mk("span", {}, " Switch: ", mk("a", { className: "plain", href: "/tester#feat-" + j.switch, textContent: j.off.join(", ") })) : null)));
  }
  const FIX = { browser: "Open your browser. If it is open, open the Dhriti browser extension (top-right toolbar, or puzzle icon) and press Repair if shown.", model: "It starts by itself with the browser. If it stays like this, open the Dhriti browser extension (top-right toolbar) and press Repair if shown.", check: "Open the Dhriti browser extension (top-right toolbar): its last line names it, with a button." };
  let last = null;
  function draw() {
    if (!last) return;
    const d = last, now = d.now + (Date.now() - d.got) / 1000, bad = d.jobs.filter((j) => j.state === "trouble"), busy = d.jobs.filter((j) => j.state === "busy");
    const kept = d.feed.find((x) => x.kind === "you"), at = Math.max(0, ...d.jobs.map((j) => j.at));
    $("sum").replaceChildren(lost ? "Dhriti does not answer." : d.paused ? "Dhriti is paused. It goes on watching." : bad.length ? `Dhriti is working, but ${bad.length === 1 ? "one part is" : bad.length + " parts are"} not.` : busy.length ? `Dhriti is working: ${busy.map((j) => j.name.toLowerCase()).join(", ")}.` : "Dhriti is working.",
      mk("small", { textContent: lost ? `The last answer came ${ago((Date.now() - d.got) / 1000)}. Below is what it said then. After an update it needs about a minute; otherwise open the Dhriti browser extension (top-right toolbar, or puzzle icon) — Repair appears there if something is down.`
        : `Last sign of life ${ago(now - at)}. ${kept ? `The last thing you did that it kept: ${ago(now - kept.at)}.` : d.recording ? "Nothing of yours in the last 12 hours." : "It keeps no record of what you do: that switch is off."}${d.testing ? " Testing is on: it marks and blocks nothing." : ""}` }));
    $("wrong").replaceChildren(...(lost ? [] : bad.map((j) => mk("li", {}, `${j.name}: ${j.failed || "not heard of for a while"}. ${FIX[j.id] || "It tries again by itself."}`))));
    $("jobs").replaceChildren(...[...d.jobs].sort((a, b) => (a.state === "off") - (b.state === "off")).map((j) => tile(j, now)));
    const s = d.today, some = (n, one, many) => `${n} ${n === 1 ? one : many}`;
    $("day").textContent = s.kept || s.linked || s.chats ? `Today so far: ${some(s.kept, "thing", "things")} kept, ${some(s.linked, "step", "steps")} placed in ${some(s.lines, "line of thought", "lines of thought")}, ${s.changed ? `it changed its mind ${some(s.changed, "time", "times")}, ` : ""}${some(s.chats, "AI chat", "AI chats")}.` : "";
    const g = d.groq.filter((x) => now - x.at < 86400);
    $("groq").textContent = g.length ? `Online questions left today: ${g.map((x) => `${x.left} of ${x.of}`).join(", and with the second model ")}.` : "Nothing was asked online since Dhriti started.";
    if (hold) return;
    const rows = d.feed.filter((x) => filter === "all" || x.kind === filter);
    $("feed").replaceChildren(...rows.map((x) => row(x, now)));
    seen = new Set(d.feed.map((x) => x.kind + x.at));
    $("empty").hidden = !!rows.length;
    $("empty").replaceChildren(
      ...(filter === "job"
        ? ["No background work had anything to tell yet. Check ", mk("a", { className: "link", href: "/guide#status-effects", textContent: "What Works & Switch Effects" }), "."]
        : d.recording
          ? ["Nothing yet. Search for something or open a page: it appears here within seconds."]
          : ["Nothing is kept of what you do because \"The full record\" is off. ", mk("a", { className: "link", href: "/tester#feat-full_record", textContent: "Open switch in Settings" }), " · ", mk("a", { className: "link", href: "/guide#recipes", textContent: "See recipes" }), "."])
    );
  }
  async function load() {
    try {
      const r = await fetch("/api/now", { cache: "no-store" }), d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.error || "no answer");
      last = { ...d, got: Date.now() }; lost = 0;
    } catch (_) {
      lost += 1;
      if (!last) $("sum").replaceChildren("Dhriti does not answer.", mk("small", { textContent: "It is asked again every three seconds. After an update it needs about a minute; otherwise open the Dhriti browser extension (top-right toolbar, or puzzle icon) — Repair appears there if something is down." }));
    }
    draw();
  }
  document.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => { filter = b.dataset.f; document.querySelectorAll("[data-f]").forEach((x) => x.setAttribute("aria-pressed", x === b)); const h = hold; hold = false; draw(); hold = h; }));
  $("hold").addEventListener("click", () => { hold = !hold; $("hold").setAttribute("aria-pressed", hold); $("hold").textContent = hold ? "Held, press to go on" : "Hold still"; if (!hold) draw(); });
  // the butler's drafts (dhriti/butler.py): kept wordings may be said, struck ones never again
  async function butler() {
    let d; try { const r = await fetch("/api/now/butler", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); d = await r.json(); if (!d.ok) return; } catch (_) { return; }
    $("butsec").hidden = false;
    const post = async (b) => { try { await fetch("/api/now/butler", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }); } catch (_) {} butler(); };
    $("butler").replaceChildren(...d.wordings.map((w) => mk("p", { className: w.struck ? "w" : "" }, mk("em", { textContent: w.text }), " ",
      mk("button", { type: "button", className: "chip", textContent: w.kept ? "Kept" : "Keep", disabled: w.kept || w.struck, onclick: () => post({ wording: w.n, keep: true }) }), " ",
      mk("button", { type: "button", className: "chip", textContent: w.struck ? "Struck" : "Strike", disabled: w.struck, onclick: () => post({ wording: w.n, keep: false }) }))));
    const own = d.form === d.own && d.own ? d.own : "";
    const sel = mk("select", { "aria-label": "How the butler addresses you" }, ...d.forms.map((f) => mk("option", { value: f, textContent: f === "the name they gave" ? "A name of my own" : f, selected: f === d.form || (f === "the name they gave" && !!own) })));
    const name = mk("input", { placeholder: "The name itself", value: own, maxLength: 40, hidden: !(d.form === "the name they gave" || !!own) });
    sel.onchange = () => { name.hidden = sel.value !== "the name they gave"; };
    $("butform").replaceChildren(mk("label", { className: "w", textContent: "Addresses me as: " }), sel, " ", name, " ", mk("button", { type: "button", className: "chip", textContent: "Set", onclick: () => post({ form: sel.value, own: name.value }) }));
  }
  async function hypotheses() {
    let d; try { const r = await fetch("/api/hypotheses", { cache: "no-store" }); d = await r.json(); if (!d.ok) return; } catch (_) { return; }
    const sits = d.situations || [];
    $("hypsec").hidden = !sits.length;
    if (!sits.length) return;
    $("hyplist").replaceChildren(...sits.map((s) => mk("div", { className: "ncard" },
      mk("div", {},
        mk("h3", { textContent: `${s.goal} (${s.observations} observation${s.observations === 1 ? "" : "s"})` }),
        s.leading ? mk("p", {}, mk("b", { textContent: "Leading: " }), `${s.leading.statement} (${Math.round(s.leading.confidence * 100)}% sure, +${s.leading.supporting.length} / -${s.leading.contradicting.length})`) : null,
        s.contrarian && (!s.leading || s.leading.key !== s.contrarian.key) ? mk("p", { className: "w", textContent: `Contrarian kept alive: ${s.contrarian.statement} (${Math.round(s.contrarian.confidence * 100)}%)` }) : null,
        mk("details", {},
          mk("summary", { textContent: `All ${s.candidates.length} live stories` }),
          ...s.candidates.map((c) => mk("p", { className: "w", textContent: `${c.statement} — ${Math.round(c.confidence * 100)}% (score ${c.score}, +${c.supporting.length}/-${c.contradicting.length})` })))))));
  }
  async function shadowPipe() {
    let d; try { const r = await fetch("/api/pipeline/shadow", { cache: "no-store" }); d = await r.json(); if (!d.ok) return; } catch (_) { return; }
    $("pipesec").hidden = false;
    $("pipesum").textContent = `${d.active_lanes} active lane${d.active_lanes === 1 ? "" : "s"} · ${d.count} recent event${d.count === 1 ? "" : "s"}${d.pending_prompt ? " · 1 prompt waiting for a natural seam" : ""}`;
    const rows = d.recent || [];
    if (!rows.length) {
      $("pipelist").replaceChildren(mk("p", { className: "w", textContent: "No non-private live events seen yet since the daemon started. Search or open a chat and it appears here automatically." }));
      return;
    }
    const reject = async (evId, parentId, btn) => {
      try {
        const r = await fetch("/api/pipeline/shadow/reject", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ event_id: evId, parent_id: parentId }) });
        const j = await r.json();
        if (j.ok) { btn.disabled = true; btn.textContent = "Marked unrelated"; }
      } catch (_) {}
    };
    $("pipelist").replaceChildren(...rows.slice(0, 12).map((x) => {
      const target = x.echo_id || x.parent_id;
      return mk("div", { className: "ncard" },
        mk("div", {},
          mk("p", {}, mk("b", { textContent: x.text || "(untitled)" }), " ",
            mk("span", { className: "w", textContent: `· ${x.lane} (${x.route}) · link: ${x.link}${x.echo ? " [echo]" : ""} · drift: ${x.drift} (${x.log_odds}) · stance: ${x.stance}${x.stance_inherited ? " (inherited)" : ""}${x.pinball ? " · pinball" : ""}` })),
          x.meta_prompt ? mk("p", { className: "w", textContent: `Meta mirror: ${x.meta_prompt}` }) : null,
          x.prompt ? mk("p", { className: "w", textContent: `Breakpoint mirror: ${x.prompt}` }) : null,
          target ? mk("button", { type: "button", className: "chip", textContent: "Unrelated — started fresh", onclick: (e) => reject(x.event_id, target, e.target) }) : null));
    }));
  }
  butler();
  hypotheses();
  shadowPipe();
  (async function go() { if (!document.hidden) await load(); setTimeout(go, 3000); })();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
})();
