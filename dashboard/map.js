/* What you come back to, as a map over the weeks (dhriti/interests.py, observer.web). Drawn with Cytoscape.js. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, post, say } = window.Dhriti, many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
  const STAGE = { deepening: "You go further in", shelf: "You go back to it", followed: "Followed", asleep: "Quiet for longer than usual", "awake again": "Back after a long pause" };
  let d = null, priv = false, cy = null, ints = [], at = "";
  const name = (i) => (i.hidden ? "Not shown" : i.name.slice(0, 3).join(", ").replace(/^\p{L}/u, (c) => c.toUpperCase())), css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const facts = (i) => `${STAGE[i.stage] || "Followed"}. ${many(i.steps, "step")} on ${many(i.days, "day")}` + (i.quiet > 1 ? `, last ${i.quiet} days ago.` : i.quiet === 1 ? ", last yesterday." : ", also today."), dots = (i) => el("div", { className: "dots", role: "img", aria: { label: `Seen on ${many(i.on.length, "day")} of the last 28` } }, ...Array.from({ length: 28 }, (_, n) => el("i", { className: i.on.includes(27 - n) ? "on" : "" })));
  function side() {
    const i = ints.find((x) => x.id === at), box = $("side"); if (!i) { box.replaceChildren(el("p", { className: "hint", textContent: "Choose an interest from the graph or the list to see when you were there and what it hangs together with." })); return; }
    const near = d.web.filter((e) => e.a === at || e.b === at).map((e) => ({ ...e, o: ints.find((x) => x.id === (e.a === at ? e.b : e.a)) })).filter((e) => e.o).sort((a, b) => b.n + b.maybe - a.n - a.maybe);
    box.replaceChildren(el("h2", { textContent: name(i) }), el("p", { textContent: facts(i) }), dots(i), el("p", { className: "w", textContent: "The last four weeks, day by day." }), near.length ? el("h3", { textContent: "Hangs together with" }) : "", ...near.slice(0, 8).map((e) => el("p", {}, el("button", { type: "button", className: "link", textContent: name(e.o), onclick: () => pick(e.o.id) }), el("span", { className: "w", textContent: "  " + (e.n ? `one led to the other ${e.n === 1 ? "once" : e.n + " times"}` : "perhaps") }))), !i.hidden ? el("div", { className: "acts" }, el("a", { className: "chip", href: "/find", textContent: "Everything about it", onclick: () => { try { sessionStorage.setItem("dhriti_find", i.name[0] || ""); } catch (_) { /* no storage */ } } })) : "");
  }
  function pick(id) { at = id; ints.forEach((i) => { const b = $("interest-" + i.id); if (b) b.setAttribute("aria-pressed", String(i.id === at)); }); side(); if (!cy) return; cy.elements().removeClass("at near far"); const n = cy.getElementById(id); if (n.length) { cy.elements().addClass("far"); n.closedNeighborhood().removeClass("far").addClass("near"); n.addClass("at"); } }
  function draw() {
    ints = d.interests.filter((i) => i.stage !== "everyday"); const some = ints.length > 0;
    $("chips").replaceChildren(some ? el("button", { type: "button", className: "chip", textContent: "Show all of it", onclick: () => { pick(""); cy && cy.animate({ fit: { padding: 50 } }, { duration: 300 }); } }) : "", el("button", { type: "button", className: "link", textContent: priv ? "Show ordinary windows" : "Show private windows", onclick: () => { priv = !priv; at = ""; load(); } }));
    const again = ints.filter((i) => i.days >= 3).length, since = new Date(d.born * 1000).toLocaleDateString(undefined, { day: "numeric", month: "long" });
    const offNote = () => {
      if (d.observer_on === false && d.record_on === false) return ["This map stays blank because ", el("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " and ", el("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " are switched off."];
      if (d.observer_on === true && d.record_on === false) return ["This map stays blank because ", el("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " is switched off — the observer needs it to watch what you do."];
      return ["This map stays blank because ", el("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " is switched off."];
    };
    $("sum").replaceChildren(...(
      !d.on
        ? offNote()
        : some
          ? [`${many(ints.length, "thing")} you came to more than once since ${since}.` + (again ? ` ${again} of them on three days or more.` : " Nothing yet on three different days.")]
          : [`Nothing has come back yet. Dhriti has been watching since ${since}; this map needs a few days of repeated topics. `, el("a", { className: "link", href: "/guide#how-to", textContent: "How it works" })]
    ));
    $("stage").hidden = $("listsec").hidden = !some; if (cy) { cy.destroy(); cy = null; } if (!some) return;
    $("list").replaceChildren(...ints.slice(0, 60).map((i) => el("div", { className: "int" }, el("button", { type: "button", id: "interest-" + i.id, className: "int-pick", aria: { pressed: i.id === at }, onclick: () => pick(i.id) }, el("span", { className: "int-name", textContent: name(i) }), el("span", { className: "w", textContent: facts(i) })), dots(i))));
    const ids = new Set(ints.map((i) => i.id)), still = matchMedia("(prefers-reduced-motion: reduce)").matches, big = Math.max(...ints.map((i) => i.steps));
    cy = window.cytoscape({ container: $("cy"), minZoom: 0.25, maxZoom: 2.5, wheelSensitivity: 0.25,
      elements: [...ints.map((i) => ({ data: { id: i.id, label: name(i), size: 16 + 46 * Math.sqrt(i.steps / big), tone: i.quiet <= 2 ? css("--acc") : i.quiet <= 10 ? css("--rail") : css("--deep"), dim: i.quiet > 10 ? 0.65 : 1 } })), ...d.web.filter((e) => ids.has(e.a) && ids.has(e.b)).map((e, n) => ({ data: { id: "e" + n, source: e.a, target: e.b, w: 1 + Math.min(5, Math.log2(1 + e.n + e.maybe)), kind: e.n ? "solid" : "dashed" } }))],
      style: [{ selector: "node", style: { width: "data(size)", height: "data(size)", "background-color": "data(tone)", "border-width": 1.5, "border-color": css("--acc"), opacity: "data(dim)", label: "data(label)", color: css("--ink"), "font-family": "Lora", "font-size": 16, "line-height": 1.25, "text-valign": "bottom", "text-margin-y": 7, "text-wrap": "wrap", "text-max-width": 130, "text-outline-width": 3, "text-outline-color": css("--deep"), "min-zoomed-font-size": 8 } }, { selector: "edge", style: { width: "data(w)", "line-color": css("--rail"), "line-style": "data(kind)", "curve-style": "bezier", opacity: 0.75 } },
        { selector: ".far", style: { opacity: 0.18 } }, { selector: ".near", style: { opacity: 1 } }, { selector: "edge.near", style: { "line-color": css("--acc") } }, { selector: ".at", style: { "border-width": 4, "border-color": css("--ink") } }],
      layout: { name: "cose", animate: !still, animationDuration: 500, randomize: true, padding: 50, nodeOverlap: 30, idealEdgeLength: () => 130, nodeRepulsion: () => 160000, componentSpacing: 110, gravity: 0.5, numIter: 1400 } });
    cy.on("tap", (e) => pick(e.target === cy ? "" : e.target.isNode() ? e.target.id() : at)); if (!ids.has(at)) at = ""; if (at) pick(at); else side();
  }
  async function load() { try { d = await post("/api/observer/view", { private: priv, week: true }); $("msg").textContent = ""; await document.fonts.load("15px Lora"); draw(); note(); patterns(); } catch (e) { $("msg").textContent = say(e); } }
  function note() {                              // the week in plain words (dhriti/week_note.py)
    const w = d.week || {}, rows = [];
    const line = (word, list, how) => list.length ? el("p", {}, el("b", { textContent: word + " " }), list.map((e, i) => [i ? ", " : "", e.name ? el("span", { textContent: `${e.name} (${how(e)})` }) : "one without a name"]).flat()) : "";
    if (w.grew) rows.push(line("Grew:", w.grew, (e) => `${e.new} steps, ${e.hours} h, ${e.said}`));
    if (w.came_back) rows.push(line("Came back:", w.came_back, (e) => `after ${e.gap} quiet days`));
    if (w.put_off) rows.push(line("Quiet while half-done:", w.put_off, (e) => `no step for ${e.quiet} days, was ${e.said}`));
    if (w.sure !== null && w.sure !== undefined) rows.push(el("p", {}, el("b", { textContent: "How sure: " }), `${Math.round(w.sure * 100)} of a hundred on ${w.sure_of} line${w.sure_of === 1 ? "" : "s"} that have a reading.`));
    $("weeksec").hidden = !rows.length;
    if (rows.length) $("weeknote").replaceChildren(...rows);
    drift();
  }
  function drift() {                              // where the thread was lost (dhriti/drift_note.py)
    const list = d.drift || [];
    $("driftsec").hidden = !list.length;
    if (!list.length) return;
    $("driftnote").replaceChildren(...list.map((e) => el("p", {}, el("b", { textContent: e.name + ": " }),
      `${e.count === 1 ? "once" : `${e.count} times`}, ${e.mins < 60 ? e.mins + " min" : `${Math.floor(e.mins / 60)} h${e.mins % 60 ? " " + e.mins % 60 + " min" : ""}`} in all, around ${e.hours.map((h) => String(h).padStart(2, "0") + ":00").join(", ")}. ` +
      `Goal work came back after ${e.back} of ${e.count}. `, el("a", { className: "link", href: "/day#" + e.day, textContent: "The day" }))));
  }
  async function patterns() {
    let r; try { r = await post("/api/patterns", {}); } catch (_) { return; }
    const list = (r && r.patterns) || [];
    $("patsec").hidden = !list.length;
    if (!list.length) return;
    $("patlist").replaceChildren(...list.map((p) => el("p", {},
      el("b", { textContent: `${p.kind}: ` }),
      `${p.reading || p.words.join(", ")} (${p.times}x${p.may_be_chance ? ", it may be chance" : ""}). `,
      el("button", { type: "button", className: "chip", textContent: "Strike", onclick: async () => {
        try { await post("/api/patterns", { strike: p.id }); patterns(); } catch (e) { $("msg").textContent = say(e); }
      } }))));
  }
  load();
})();
