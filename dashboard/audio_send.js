/* audio_send.js — one way to ask for sound: the extension first (it owns the
 * playing, so the noise and the bell survive this page closing), the page
 * itself when the extension does not answer (the old way, honestly kept).
 *
 * The relay (tester_relay.js) answers whether the extension took the command;
 * no answer within a moment means no extension, and the page plays locally. */
(() => {
  "use strict";
  const A = () => window.DhritiAudio;
  const loaded = () => new Promise((r) => {
    if (A()) return r(true);
    const s = document.createElement("script");
    s.src = "/audio_synth.js";
    s.onload = () => r(!!A());
    s.onerror = () => r(false);
    document.head.append(s);
  });
  let n = 0;
  const ask = (cmd, value, vol, end, why) => new Promise((resolve) => {
    const id = "snd" + (++n);
    const done = (ok) => { window.removeEventListener("message", on); resolve(ok); };
    const on = (e) => {
      if (e.source !== window) return;
      const d = e.data;
      if (d && d.source === "dhriti-audio-reply" && d.id === id) done(!!d.ok);
    };
    window.addEventListener("message", on);
    try {
      window.postMessage({ source: "dhriti-audio", type: "ask", id, cmd, value, vol, end, why },
                         window.location.origin);
    } catch (_) { done(false); }
    setTimeout(() => done(false), 350);
  });
  const local = {
    noise: async (kind, vol) => { if (await loaded() && A()) { if (kind) A().startNoise(kind, vol); else A().stopNoise(); } },
    bell: async (name) => { if (await loaded() && A()) A().playProceduralAlarm(name); },
    vol: async (v) => { if (A()) A().setNoiseVolume(v); },
  };
  window.DhritiSound = {
    /* the focus noise; `end` is when the timer ends, so the extension can ring
     * the bell itself even if every page is closed by then */
    async noise(kind, vol, end) { if (await ask("noise", kind, vol, end)) return; await local.noise(kind, vol); },
    async stop() { if (await ask("stop")) return; await local.noise(""); },
    /* `why`: "test" when the person is choosing a bell, "end" when the timer
     * ran out — the extension rings one end-bell, never two */
    async bell(name, why) { if (await ask("bell", name, undefined, undefined, why || "end")) return; await local.bell(name); },
    async vol(v) { if (await ask("vol", null, v)) return; await local.vol(v); },
  };
})();
