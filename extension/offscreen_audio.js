/* offscreen_audio.js — the player of the extension's own sound page.
 *
 * It is dumb on purpose: it plays what it is told (DH_AUDIO_PLAY from the
 * background worker) and answers what it holds. Every decision — the mute, the
 * bell choice, whether a command may play at all — is made by the worker, so
 * there is exactly one door and one law. The synth is the same file the
 * dashboard serves (audio_synth.js, held identical by a test). */
(() => {
  "use strict";
  const A = () => window.DhritiAudio;
  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (!msg || msg.type !== "DH_AUDIO_PLAY") return false;
    const a = A();
    if (!a) { if (reply) reply({ ok: false, why: "no synth" }); return false; }
    let ok = false;
    try {
      if (msg.cmd === "noise" && msg.value) { a.startNoise(msg.value, typeof msg.vol === "number" ? msg.vol : 0.3); ok = true; }
      else if (msg.cmd === "stop") { a.stopNoise(); ok = true; }
      else if (msg.cmd === "bell" && msg.value) { a.playProceduralAlarm(msg.value); ok = true; }
      else if (msg.cmd === "vol") { a.setNoiseVolume(typeof msg.vol === "number" ? msg.vol : 0.3); ok = true; }
    } catch (_) { ok = false; }
    if (reply) reply({ ok });
    return false;
  });
})();
