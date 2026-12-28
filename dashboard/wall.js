/* The opening page: the time of day, one true sentence about today, a way in, and a painting that changes by the day. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { post, el, store, note, say, art, sentences, other, onChange } = window.Dhriti;
  const now = new Date(), h = now.getHours();
  $("hello").textContent = now.toLocaleDateString(undefined, { weekday: "long" }) + (h < 5 ? " night" : h < 12 ? " morning" : h < 17 ? " afternoon" : h < 22 ? " evening" : " night");
  const long = (s) => { const m = Math.round(s / 60), a = Math.floor(m / 60), b = m % 60; return [a ? `${a} hour${a === 1 ? "" : "s"}` : "", b ? `${b} minute${b === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and "); };
  async function today() {
    try {
      const d = await post("/api/screen/day", { day: "" }), p = d.parts, made = p.make, bits = [];
      if (made >= 60) bits.push(`${long(made)} in an editor or document`); if (p.join >= 60) bits.push(`${long(p.join)} asking and talking`); if (p.watch >= 60) bits.push(`${long(p.watch)} watching and reading`);
      const open = d.goals.length, done = d.finished.length;
      $("line").textContent = [bits.length ? "Today so far: " + bits.join(", ").replace(/, ([^,]*)$/, " and $1") + "." : d.on ? "Nothing recorded yet today." : "", open ? (open === 1 ? `One goal is open: ${d.goals[0].text}.` : `${["", "", "Two", "Three", "Four", "Five"][open] || open} goals are open, first: ${d.goals[0].text}.`) : done ? `${done === 1 ? "One goal is" : done + " goals are"} finished and none is open.` : "No goal is set."].filter(Boolean).join(" ");
      const t = [...d.threads].filter((x) => x.count >= 2 && x.flag !== "gone" && x.open).sort((a, b) => b.end - a.end)[0];
      if (t) { const b = $("thread"); b.hidden = false; b.dataset.dhritiGo = t.open; b.title = t.title || t.path[t.path.length - 1] || t.name; }
    } catch (e) { $("line").textContent = "Dhriti does not answer yet. After a start it takes about a minute."; }
  }
  today(); onChange(["goals", "plan", "settings"], today); setInterval(() => { if (!document.hidden) today(); }, 60000);

  // the painting and the sentence change with the part of the day; the button changes both at once, on every page
  let seen = "", have = null;
  async function hang() {
    have = await art(); const x = have.now, q = sentences().now;
    $("saying").hidden = store("dhriti_quote_off") === true || !q; if (q) { $("saying").querySelector("blockquote").textContent = q.text; $("saying").querySelector("figcaption").textContent = q.by; }
    if (x && x.id !== seen) put(x); hall();
  }
  function put(x) {
    seen = x.id; const im = $("art"); im.classList.remove("in"); im.onload = () => im.classList.add("in"); im.onerror = () => { im.onerror = null; if (have.kept.length) im.src = have.kept[0].url; }; im.src = x.url; im.alt = [x.title, x.by].filter(Boolean).join(", ");
    $("label").replaceChildren(el("em", { textContent: x.title }), [x.by && ", " + x.by, x.year && ", " + x.year].filter(Boolean).join(""), x.where ? el("span", { className: "w where", textContent: x.where }) : "");
  }
  const choose = (x, said) => { const pick = store("dhriti_art") || {}; if (pick.keep) store("dhriti_art", { ...pick, keep: x.id }); put(x); other({ art: x.id, ...(said === undefined ? {} : { said }) }); };
  function turn(by, words) {          // the next or the one before, own pictures among them
    const p = have ? have.pool : []; if (!p.length) return;
    const i = p.findIndex((e) => e.id === seen), x = p[(i + by + p.length) % p.length], all = sentences().all, q = sentences().now; new Image().src = p[(i + 2 * by + 2 * p.length) % p.length].url;
    choose(x, words ? (all[(all.findIndex((e) => e.text === (q || {}).text) + 1) % all.length] || {}).text || "" : undefined);
  }
  function turnRandom(words) {
    const p = have ? have.pool : []; if (!p.length) return;
    const pool = p.length > 1 ? p.filter((e) => e.id !== seen) : p;
    const x = pool[Math.floor(Math.random() * pool.length)];
    const all = sentences().all, q = sentences().now;
    const nextSaid = words ? (all[(all.findIndex((e) => e.text === (q || {}).text) + 1) % all.length] || {}).text || "" : undefined;
    choose(x, nextSaid);
  }
  $("next").onclick = () => turnRandom(true); window.addEventListener("dhriti-others", () => turnRandom(true));
  document.addEventListener("keydown", (e) => { if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey && !/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && scrollY < innerHeight / 2) { e.preventDefault(); turn(e.key === "ArrowRight" ? 1 : -1); } });
  const frame = document.querySelector(".art"); let from = null, rest = 0;      // swiped with a finger or dragged, or two fingers sideways on the touchpad
  frame.addEventListener("click", (e) => { if (e.detail === 3) turnRandom(false); });
  frame.addEventListener("pointerdown", (e) => { from = e.clientX; }); addEventListener("pointerup", (e) => { if (from !== null && Math.abs(e.clientX - from) > 60) turn(e.clientX < from ? 1 : -1); from = null; }); addEventListener("pointercancel", () => { from = null; });
  frame.addEventListener("wheel", (e) => { if (Math.abs(e.deltaX) < 25 || Math.abs(e.deltaX) < 2 * Math.abs(e.deltaY)) return; e.preventDefault(); if (e.timeStamp - rest > 500) turn(e.deltaX > 0 ? 1 : -1); rest = e.timeStamp; }, { passive: false });

  // ------------------------------------------- all pictures, further down
  let shown = "";
  function hall() {
    const timed = have.timed || [];
    const s = JSON.stringify([have.own, timed, have.daily, have.kept].map((l) => l.map((x) => x.id))); if (s !== shown) { shown = s;
      $("hall").replaceChildren(...[["Your own", have.own], ["Time-of-day collection", timed], ["New in the last days", have.daily], ["Came with Dhriti", have.kept]].filter(([, l]) => l.length).flatMap(([name, l]) => [el("h3", { textContent: name }), el("div", { className: "hung" }, ...l.map((x) => { const b = el("button", { type: "button", draggable: false, onclick: () => { choose(x); scrollTo({ top: 0 }); } }, el("img", { src: x.small || x.url, alt: "", draggable: false, onload: (e) => { const r = e.target.naturalWidth / e.target.naturalHeight, w = Math.min(innerWidth - 60, 280 * r, 620); b.style.flex = `${r} 1 ${w}px`; b.style.maxWidth = `${1.35 * w}px`; } }), el("span", { textContent: [x.title, x.by].filter(Boolean).join(", ") })); b.dataset.id = x.id; return b; }))])); }
    for (const b of $("hall").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.id === seen));
  }
  async function add(files) {
    let n = 0, dup = 0; for (const f of files) if (f.type.startsWith("image/")) { try { const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(f); }); const res = await post("/api/gallery/upload", { filename: f.name, data }); if (res && res.duplicate) dup++; else n++; } catch (e) { note(say(e)); } }
    if (n) { note(n === 1 ? "The picture is added." : `${n} pictures are added.`); hang(); }
    else if (dup) note(dup === 1 ? "That picture is already in the gallery." : "Those pictures are already in the gallery.");
  }
  $("up").onchange = (e) => { add([...e.target.files]).then(() => { e.target.value = ""; }); };
  const hallway = $("pictures");
  let insideDrag = false;
  document.addEventListener("dragstart", (e) => { if (e.target && e.target.closest && e.target.closest("#pictures, .art")) insideDrag = true; });
  document.addEventListener("dragend", () => { insideDrag = false; hallway.classList.remove("drop"); });
  const isFileDrag = (e) => !insideDrag && e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files");
  hallway.addEventListener("dragover", (e) => { if (!isFileDrag(e)) return; e.preventDefault(); hallway.classList.add("drop"); });
  hallway.addEventListener("dragleave", () => hallway.classList.remove("drop"));
  hallway.addEventListener("drop", (e) => { const files = isFileDrag(e) ? [...e.dataTransfer.files] : []; e.preventDefault(); hallway.classList.remove("drop"); insideDrag = false; if (files.length) add(files); });
  window.addEventListener("dhriti-look", hang); onChange(["fresh"], hang); hang();
  // going in through any of the links; coming back with the browser's button finds the wall as it was
  const zenBell = () => { try { window.DhritiAudio?.playZenBell(174, 2.8); } catch (_) {} };
  const calm = matchMedia("(prefers-reduced-motion:reduce)"), leave = (href) => { if (href === "/day") zenBell(); if (calm.matches) { setTimeout(() => { location.href = href; }, href === "/day" ? 280 : 0); return; } document.body.classList.add("going"); setTimeout(() => { location.href = href; }, href === "/day" ? 680 : 420); };
  document.addEventListener("click", (e) => { const a = e.target.closest("a[href^='/']"); if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); leave(a.getAttribute("href")); });
  addEventListener("pageshow", () => document.body.classList.remove("going"));
  document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === document.body) leave("/day"); });
})();
