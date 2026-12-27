/* The timer. The end time is kept, so it goes on while other pages are open (nav.js shows it and rings). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, store } = window.Dhriti, A = () => window.DhritiAudio;
  const LENS = [[25, 5], [50, 15], [100, 30]], BELLS = { singing_bowl: "Singing bowl", wind_chimes: "Wind chimes", temple_bell: "Temple bell", bicycle_bell: "Bicycle bell", digital_beep: "Beep", drum_crash: "Drum", silent: "No sound" }, NOISE = { "": "None", brown: "Deep", pink: "Soft", white: "Bright" };
  const sync = (t) => { fetch("/api/timer/state", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ set: true, end: t.end || 0, left: t.left || 0, phase: t.phase || "focus", lens: t.lens || [50, 15] }) }).catch(() => {}); };
  const get = () => ({ lens: [50, 15], phase: "focus", end: 0, left: 0, ...(store("dhriti_timer") || {}) }), put = (x) => { const next = { ...get(), ...x }; store("dhriti_timer", next); sync(next); draw(); };
  const whole = (t) => t.lens[t.phase === "break" ? 1 : 0] * 60;
  let noise = store("dhriti_noise") || "";
  function draw() {
    const t = get(), left = t.end ? Math.max(0, Math.ceil((t.end - Date.now()) / 1000)) : t.left || whole(t);
    $("clock").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`; $("phase").textContent = t.phase === "break" ? "Break" : "Work";
    $("arc").style.strokeDashoffset = 1000 * (1 - left / whole(t)); $("go").textContent = t.end ? "Pause" : t.left ? "Go on" : t.phase === "break" ? "Start the break" : "Start"; $("reset").hidden = !t.end && !t.left && t.phase === "focus";
    document.title = t.end ? `${$("clock").textContent} · ${t.phase === "break" ? "break" : "work"}` : "Dhriti · timer";
  }
  const lens = () => { const t = get(); $("lens").replaceChildren(...LENS.map((l) => el("button", { type: "button", className: "chip", aria: { pressed: String(l + "" === t.lens + "") }, textContent: `${l[0]} and ${l[1]}`, onclick: () => { put({ lens: l, end: 0, left: 0 }); lens(); } }))); $("f").value = t.lens[0]; $("b").value = t.lens[1]; };
  const bells = () => $("bells").replaceChildren(...Object.entries(BELLS).map(([k, n]) => el("button", { type: "button", className: "chip", aria: { pressed: String((store("dhriti_bell") || "singing_bowl") === k) }, textContent: n, onclick: () => { store("dhriti_bell", k); bells(); if (k !== "silent" && A()) A().playProceduralAlarm(k); } })));
  const hum = () => { $("noise").replaceChildren(...Object.entries(NOISE).map(([k, n]) => el("button", { type: "button", className: "chip", aria: { pressed: String(noise === k) }, textContent: n, onclick: () => { noise = k; store("dhriti_noise", k); if (A()) { if (k) A().startNoise(k, $("vol").value / 100); else A().stopNoise(); } hum(); } }))); $("volbox").hidden = !noise; };
  function start() { const t = get(), next = t.end ? { end: 0, left: Math.max(1, Math.ceil((t.end - Date.now()) / 1000)) } : { end: Date.now() + (t.left || whole(t)) * 1000, left: 0 }; put(next); if (A()) { if (next.end && noise) A().startNoise(noise, $("vol").value / 100); else if (!next.end) A().stopNoise(); } }
  $("go").onclick = start; $("reset").onclick = () => { put({ phase: "focus", end: 0, left: 0 }); if (A()) A().stopNoise(); };
  $("own").onsubmit = (e) => { e.preventDefault(); const n = (id, d) => Math.max(1, Math.min(240, parseInt($(id).value, 10) || d)); put({ lens: [n("f", 50), n("b", 15)], end: 0, left: 0 }); lens(); };
  $("vol").value = store("dhriti_noise_vol") ?? 30; $("vol").oninput = () => { store("dhriti_noise_vol", +$("vol").value); if (A()) A().setNoiseVolume($("vol").value / 100); };
  document.addEventListener("keydown", (e) => { if (e.code === "Space" && !e.repeat && !/^(INPUT|BUTTON|SELECT|TEXTAREA|A)$/.test(e.target.tagName) && !document.querySelector("dialog[open]")) { e.preventDefault(); start(); } });
  window.addEventListener("dhriti-timer", draw);
  lens(); bells(); hum(); draw(); setInterval(draw, 500);
  if (noise && get().end && A()) A().startNoise(noise, $("vol").value / 100);
  if (location.hash === "#go") { history.replaceState(null, "", "/timer"); if (!get().end) start(); }
})();
