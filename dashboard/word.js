/* word.js: what the operator stands for (dhriti/beliefs.py) and what they tied (dhriti/promises.py). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch("/api/word/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message[0].toUpperCase() + e.message.slice(1) + "."; $("msg").scrollIntoView({ block: "nearest" }); };
  const long = (s) => { const m = Math.round(s / 60); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  const date = (x) => new Date(x + "T12:00").toLocaleDateString(undefined, { day: "numeric", month: "long" });
  const when = (t) => new Date(t * 1000).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const link = (text, fn) => mk("button", { type: "button", className: "link", textContent: text, onclick: fn }), chip = (text, fn) => mk("button", { type: "button", className: "chip", textContent: text, onclick: fn });
  const WHAT = { make: "in an editor, exercise or document", join: "asking and talking", watch: "as audience" };
  const TOWARD = [["make", "making and practising"], ["less", "being audience less"], ["join", "taking part"], ["", "nothing, just keep it"]];
  let d = null, found = null, last = "";
  const typing = () => document.activeElement && /INPUT|SELECT/.test(document.activeElement.tagName);

  async function load(quiet) { try { const n = await api("get"), s = JSON.stringify(n); $("msg").textContent = quiet && s !== last ? $("msg").textContent : ""; if (quiet && (s === last || typing())) return; d = n; last = s; $("msg").textContent = ""; draw(); } catch (e) { fail(e); } }
  const act = async (path, body) => { try { d = await api(path, body); last = ""; dispatchEvent(new Event("dhriti-promises")); $("msg").textContent = ""; draw(); return true; } catch (e) { fail(e); return false; } };
  const look = async () => { try { found = (await api("found")).found; suggestions(); } catch (_) { found = []; } };

  function belief(b) {
    const w = b.week, q = mk("blockquote", { textContent: b.text });
    const said = b.source === "written by you" ? `Written on ${date(b.since)}` : `${b.source[0].toUpperCase() + b.source.slice(1)}${b.said ? ` on ${date(b.said)}` : ""}`;
    const facts = !w.what ? null : d.days < 1 ? "No screen time recorded yet to put beside it." : `Last 7 days: ${long(w.secs)} ${WHAT[w.what]}${w.what !== "watch" ? `, ${long(d.week.watch)} as audience` : `, ${long(d.week.make)} in an editor, exercise or document`}.${w.before != null ? ` The 7 days before: ${long(w.before)} ${WHAT[w.what]}.` : ""}${d.days < 4 ? ` Only ${d.days} ${d.days === 1 ? "day is" : "days are"} recorded.` : ""}`;
    const sel = mk("select", { aria: { label: "Compare with" }, onchange: (e) => { const v = e.target.value; e.target.blur(); act("change", { id: b.id, toward: v }); } }, ...TOWARD.map(([v, t]) => mk("option", { value: v, textContent: "Compare with " + t, selected: v === b.toward })));
    const box = mk("div", { className: "b" + (b.state === "rest" ? " rest" : "") }, q, facts && b.state === "on" ? mk("p", { textContent: facts }) : null,
      mk("p", { className: "w", textContent: said + (b.state === "rest" ? ". Resting: not compared, not shown" : "") + (b.before.length ? `. Before: “${b.before[b.before.length - 1].text}”` : "") + "." }));
    box.append(mk("div", { className: "do" }, b.state === "on" ? sel : null, link("change the words", () => { const i = mk("input", { value: b.text, maxLength: 240, aria: { label: "Change the words" } }); i.onkeydown = (e) => { if (e.key === "Enter") { i.blur(); act("change", { id: b.id, text: i.value }); } else if (e.key === "Escape") draw(); }; q.replaceWith(i); i.focus(); }),
      link(b.state === "rest" ? "take it up again" : "let it rest", () => act("change", { id: b.id, state: b.state === "rest" ? "on" : "rest" })), link("no longer mine", () => act("change", { id: b.id, state: "gone" }))));
    return box;
  }
  function suggestions() {
    $("found").replaceChildren(...(found && found.length ? [mk("h3", { textContent: "You wrote these yourself. Keep one?" }), ...found.map((f) => mk("div", { className: "f" }, mk("p", { textContent: f.text }),
      mk("span", { className: "w", textContent: f.where[0].toUpperCase() + f.where.slice(1) + (f.day ? " on " + date(f.day) : "") + (f.times > 1 ? `, said ${f.times} times in similar words` : "") }),
      mk("div", { className: "do" }, chip("Keep it", async () => { if (await act("keep", { text: f.text, source: f.where, said: f.day, key: f.key })) look(); }), link("not a conviction", async () => { if (await act("refuse", { key: f.key })) look(); }))))] : []));
  }

  const KNOT = { reason: ["It opens when I write why", "For 30 minutes each time."], wait: ["It opens 20 minutes after I ask", "For 30 minutes. Asking can be taken back."], hold: ["It does not open", "Not before the end, whatever I say. At most 14 days."] };
  function promise(p) {
    if (!p.on) return mk("div", { className: "card over" }, mk("h3", { textContent: p.text }), mk("p", { className: "w", textContent: `${p.ended ? "Ended by you " + when(p.ended) : "Kept until " + when(p.until)}${p.log.length ? `, asked to open ${p.log.length === 1 ? "once" : p.log.length + " times"}` : ""}` }));
    const box = mk("div", { className: "card" }, mk("h3", { textContent: p.text }), mk("p", { textContent: `Holds until ${when(p.until)}. ${KNOT[p.knot][0]}.` }), mk("p", { className: "w", textContent: "Closed: " + p.sites.join(", ") }));
    if (p.log.length) box.append(mk("p", { className: "w", textContent: `Asked ${p.log.length === 1 ? "once" : p.log.length + " times"}, last: “${p.log[p.log.length - 1].why}”` }));
    if (p.open) box.append(mk("p", { textContent: `Open until ${when(p.open)}.` }), mk("div", { className: "do" }, chip("Close it again", () => act("stay", { id: p.id })), link("end this promise", () => confirm("End it for good?") && act("end", { id: p.id }))));
    else if (p.opens_at) box.append(mk("p", { textContent: `Opens ${when(p.opens_at)}.` }), mk("div", { className: "do" }, chip("Keep it closed", () => act("stay", { id: p.id }))));
    else if (p.knot !== "hold") { const i = mk("input", { placeholder: p.knot === "wait" ? "Why? Then Enter, opens in 20 minutes" : "Why? Then Enter, opens for 30 minutes", maxLength: 300, aria: { label: "Why open it" } }); i.onkeydown = async (e) => { if (e.key !== "Enter") return; try { await api("ask", { id: p.id, why: i.value }); i.blur(); load(); } catch (x) { fail(x); } }; box.append(i); }
    if (p.slip && !p.open) box.append(mk("div", { className: "do" }, link(`undo, possible for ${Math.ceil(p.slip / 60)} more min`, () => act("end", { id: p.id }))));
    return box;
  }

  function draw() {
    $("beliefs").replaceChildren(...d.beliefs.map(belief)); $("new").placeholder = d.beliefs.length ? "Another one, then Enter" : "For example: I want to build things, not only read about them";
    const on = d.promises.filter((p) => p.on), over = d.promises.filter((p) => !p.on);
    $("held").replaceChildren(...on.map(promise), ...over.slice(0, 5).map(promise));
    $("use").textContent = d.use.said ? `Notices so far: ${d.use.said}. After ${d.use.made} of them something was made within the hour.` : "";
    suggestions();
  }

  // -------------------------------------------------------------- tying
  const end = (days, h) => { const x = new Date(); x.setDate(x.getDate() + days); x.setHours(h, 0, 0, 0); return x; };
  const UNTIL = [["Tonight, midnight", () => end(1, 0)], ["Tomorrow, 18:00", () => end(1, 18)], ["In 7 days", () => end(7, new Date().getHours())], ["Another time", null]];
  const chosen = () => { const i = document.querySelector("[name=until]:checked"); if (!i) return 0; const f = UNTIL[+i.value][1]; return f ? f() / 1000 : $("at").value ? new Date($("at").value) / 1000 : 0; };
  const picked = () => [...document.querySelectorAll("#groups :checked")].map((x) => x.value), own = () => $("sites").value.split(/[\s,]+/).filter(Boolean);
  const knot = () => (document.querySelector("[name=knot]:checked") || {}).value || "";
  function sumup() {
    $("which").textContent = picked().length ? "Closes " + picked().flatMap((g) => d.groups[g].sites).join(", ") + "." : "";
    $("at").hidden = (document.querySelector("[name=until]:checked") || {}).value !== "3";
    const u = chosen(), ready = $("say").value.trim().length > 3 && (picked().length || own().length) && u && knot();
    $("go").disabled = !ready;
    $("sumup").textContent = ready ? `Closed until ${when(u)}. ${KNOT[knot()][0]}.` : "";
  }
  function build() {
    const pick = (box, name, type, rows) => $(box).replaceChildren(...rows.map(([v, t, s]) => mk("label", {}, mk("input", { type, name, value: v }), mk("span", {}, t, s ? mk("small", { textContent: s }) : null))));
    pick("groups", "group", "checkbox", Object.entries(d.groups).map(([k, g]) => [k, g.name])); pick("until", "until", "radio", UNTIL.map(([t], i) => [i, t])); pick("knot", "knot", "radio", Object.entries(KNOT).map(([k, [a, b]]) => [k, a, b]));
    $("tie").hidden = false; $("start").hidden = true; sumup(); $("say").focus();
  }
  const shut = () => { $("tie").reset(); $("tie").hidden = true; $("start").hidden = false; };
  $("start").onclick = build; $("cancel").onclick = shut; $("tie").oninput = sumup;
  $("tie").onsubmit = async (e) => { e.preventDefault(); if (knot() === "hold" && !confirm(`Closed until ${when(chosen())}, without a way out after the first 10 minutes. Tie it?`)) return; if (await act("tie", { text: $("say").value, groups: picked(), sites: own(), until: chosen(), knot: knot() })) shut(); };
  $("add").onsubmit = async (e) => { e.preventDefault(); const v = $("new").value.trim(); if (v && await act("keep", { text: v })) { $("new").value = ""; look(); } };
  load().then(look);
  setInterval(() => { if (!document.hidden) load(true); }, 15000);
})();
