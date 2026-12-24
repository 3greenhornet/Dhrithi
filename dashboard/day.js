/* day.js: screen time by subject for one day (dhriti/screen_time.py) and what two weeks show.
 * Only what was recorded; a pattern carries the numbers it rests on. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error === "unknown endpoint" ? "Dhriti was updated and is restarting itself, about two minutes." : j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const iso = (d) => new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const long = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  const clock = (at) => new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const times = (n) => (n === 1 ? "once" : n === 2 ? "twice" : n + " times");
  const today = iso(new Date());
  let day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : today, d = null, last = "", lit = null, all = false;

  async function load(quiet) {
    try {
      const n = await api("/api/screen/day", { day }), s = JSON.stringify(n);
      $("msg").textContent = "";
      if (quiet && s === last) return;
      d = n; last = s; draw();
    } catch (e) { fail(e); }
  }
  const doing = (path, body, ask) => async () => { if (ask && !confirm(ask)) return; try { await api(path, { day, ...body }); await load(); } catch (e) { fail(e); } };
  const isLit = (b) => lit && (b.name === lit || b.places.includes(lit));

  function ribbon() {
    const B = d.blocks; $("ribbon").hidden = !B.length; if (!B.length) return;
    const h = (t, up) => { const x = new Date(t * 1000); if (up && (x.getMinutes() || x.getSeconds())) x.setHours(x.getHours() + 1); x.setMinutes(0, 0, 0); return x / 1000; };
    const a = h(B[0].at), z = Math.max(h(B[B.length - 1].end, true), a + 3600), pc = (t) => ((t - a) / (z - a)) * 100 + "%", every = Math.ceil((z - a) / 3600 / 8), marks = [];
    for (let t = a + every * 3600; t < z; t += every * 3600) { const s = mk("span", { textContent: clock(t) }); s.style.left = pc(t); marks.push(s); }
    const strip = mk("div", { className: "strip" }, ...B.map((b) => { const i = mk("i", { className: isLit(b) ? "lit" : "", title: `${clock(b.at)} ${b.name}, ${long(b.secs)}` }); i.style.left = pc(b.at); i.style.width = ((b.end - b.at) / (z - a)) * 100 + "%"; return i; }));
    const n = B.filter(isLit);
    $("ribbon").replaceChildren(lit ? mk("p", { className: "lit-name" }, mk("b", { textContent: lit }), n.length ? `: ${times(n.length)}, ${long(n.reduce((s, b) => s + b.secs, 0))}` : ": less than a minute at a time") : "", strip, mk("div", { className: "hours" }, ...marks));
  }
  function list(id, rows, none, skip) {
    const max = rows.length ? rows[0].secs : 1;
    $(id).replaceChildren(...(rows.length ? rows.map((r) => {
      const fill = mk("i"); fill.style.width = (r.secs / max) * 100 + "%";
      return mk("div", { className: "item" }, mk("button", { type: "button", aria: { pressed: String(lit === r.name) }, title: "Show it in the strip above", onclick: () => { lit = r.name; draw(); } },
        mk("span", { className: "t" }, mk("span", { textContent: r.name }), mk("span", { className: "w", textContent: long(r.secs) })), mk("span", { className: "rl", style: "display:block" }, fill)),
        skip ? mk("button", { type: "button", className: "link not", textContent: "Do not record", onclick: doing("/api/screen/skip", { what: r.name, on: true }, `Do not record ${r.name} any more, and delete what is stored about it?`) }) : null);
    }) : [mk("p", { className: "w", textContent: none })]));
  }
  function patterns() {
    const p = d.patterns, out = [], fact = (t, s) => out.push(mk("p", { className: "fact" }, t, s ? mk("small", { textContent: s }) : null));
    if (p.days < p.need) return $("patterns").replaceChildren(mk("p", { className: "w", textContent: `Shown once ${p.need} days with half an hour or more are recorded. So far: ${p.days}.` }));
    fact(`The longest time on one subject is usually ${long(p.longest)}.`, `The middle value of ${p.days} days.`);
    if (p.to.length) fact(`After ten minutes or more on a subject, you left it most for ${p.to.map((x) => `${x.name} (${times(x.times)})`).join(", ")}.`, p.to.map((x) => `${x.name}: back within half an hour ${x.back} of ${x.times}`).join(". ") + ".");
    if (p.wait) fact(`When you came back to the subject, it was after ${long(p.wait)}.`, `The middle value of ${p.returned} returns; you left ${p.left} times.`);
    if (p.hour) fact(`Between ${p.hour.hour}:00 and ${p.hour.hour + 1}:00 the subject changes most: ${p.hour.rate} times an hour.`, `Over all hours: ${p.hour.usual}.`);
    $("patterns").replaceChildren(...out);
  }
  function draw() {
    const i = d.days.indexOf(day), past = d.days.filter((x) => x < day), later = d.days.filter((x) => x > day).concat(day < today ? [today] : []);
    $("day").textContent = day === today ? "Today" : new Date(day + "T12:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
    $("prev").disabled = !past.length; $("next").disabled = !later.length;
    $("prev").onclick = () => go(past[0]); $("next").onclick = () => go(later.sort()[0]);
    const some = d.secs >= 60;
    $("sum").textContent = !some ? (d.on ? (day === today ? "Nothing recorded yet today. It starts by itself while you use the laptop." : "Nothing recorded on this day.") : "Screen time is switched off.")
      : `${long(d.secs)} at the laptop. ` + (d.changes ? `The subject changed ${times(d.changes)}` + (d.longest ? `, the longest time on one was ${long(d.longest.secs)} (${d.longest.name}, from ${clock(d.longest.at)}).` : ".") : "");
    if (some && !lit) lit = (d.topics[0] || d.places[0] || {}).name || null;
    ribbon();
    $("lists").hidden = !some;
    const rest = d.secs - d.named;
    list("topics", d.topics, "No subject recognised yet.");
    if (rest >= 60 && d.topics.length) $("topics").append(mk("p", { className: "w", textContent: `${long(rest)} without a clear subject.` }));
    list("places", d.places, "None for a minute or more.", true);
    patterns();
    const B = [...d.blocks].reverse(), show = all ? B : B.slice(0, 12);
    $("line").hidden = !B.length;
    $("blocks").replaceChildren(...show.map((b) => mk("div", { className: "b" }, mk("span", { className: "at", textContent: clock(b.at) }),
      mk("div", {}, mk("b", { textContent: b.name }), mk("p", { textContent: [b.places.join(", "), b.from ? "opened from " + b.from : ""].filter(Boolean).join(" · ") })), mk("span", { className: "w", textContent: long(b.secs) }))));
    $("more").hidden = B.length <= 12; $("more").textContent = all ? "Show the last 12" : `Show all ${B.length}`;
    $("skipped").replaceChildren(...(d.skip.length ? ["Not recorded at your wish: ", ...d.skip.flatMap((x, n) => [n ? ", " : "", x + " ", mk("button", { type: "button", className: "link", textContent: "record again", onclick: doing("/api/screen/skip", { what: x, on: false }) })])] : []));
    $("power").textContent = d.on ? "Switch screen time off" : "Switch screen time on";
    $("power").onclick = async () => { try { await api("/api/tester/feature", { id: "screen_time", level: d.on ? "off" : "on", source: "day_page" }); await load(); } catch (e) { fail(e); } };
    $("clear").hidden = i < 0; $("clear").onclick = doing("/api/screen/clear", {}, "Delete the screen time of this day? The daily copy of your data keeps it for up to 7 days.");
  }
  function go(x) { day = x; lit = null; all = false; history.replaceState(null, "", x === today ? "/day" : "#" + x); load(); }
  $("more").onclick = () => { all = !all; draw(); };
  load();
  setInterval(() => { if (!document.hidden) load(true); }, 20000);
})();
