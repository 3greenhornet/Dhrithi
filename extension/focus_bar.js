/*
 * focus_bar.js: the Dhriti pill on every page.
 *
 * - Small: today's goal and the topic you are on. Drag to move, click to open.
 * - Raised: while a search, chat message or video is being worked out, and a few
 *   seconds after. Shows the branch: where it started --> what led here --> this
 *   one. The line between two says how the second was reached: solid = a click
 *   or the person's own correction, dotted = a guess, no line = not known; a
 *   broken middle = the subject itself changed. Also whether it fits a goal.
 *   The gear turns only while an answer is outstanding.
 * - After several jumps in a row it stays raised and asks (dhriti/trail.py).
 * - Also says, once each: a parked thought whose subject came up, the day in
 *   short in the evening, and what the daily self-check found broken.
 * - A goal can be finished here: what it took, one line of what stuck, and the
 *   curiosities that waited meanwhile. Days later it asks once what is left of it.
 * - A thought stopped at a cover is written down in the same moment, held for the
 *   open goal, and comes back when that goal is finished. A goal carried on the
 *   list for days is asked about once: keep it, or take it off.
 * - Open: this branch, goals, park a thought, correct the last mark, where this
 *   came from, the trail.
 * - Reports to the worker: clicks on links to searches and videos (what led to
 *   what) and the seconds this page was really in front.
 *
 * window.__dhritiFocus.live({phase, place, ...}) is the one way in for the chat
 * and YouTube checks; searches arrive from the worker as TRAIL messages.
 * window.__dhritiFocus.prompt({...}): mode "cover" (search/YouTube at level on)
 * covers the page until a choice; mode "banner" (chat) never covers the chat.
 */
(() => {
  "use strict";
  if (window.top !== window || window.__dhritiFocus) return;
  try { if (chrome.extension.inIncognitoContext) document.documentElement.dataset.dhritiPrivate = "true"; } catch (_) {}
  const send = (msg) => new Promise((res) => {
    try { chrome.runtime.sendMessage(msg, (r) => { void chrome.runtime.lastError; res(r || { ok: false, error: "no reply" }); }); }
    catch (e) { res({ ok: false, error: String(e) }); }
  });
  const call = (path, body) => send({ type: "DAEMON_CALL", path, body: body || {} });

  let isStopped = false, pillSuppressed = false, dead = false;
  let host, root, day = null, open = false, trail = null, now = null, timer = null, sticky = false, watching = true, packing = false, pos = { right: 14, bottom: 14 };
  const $ = (q) => root.querySelector(q);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const btn = (text, fn, cls) => { const b = el("button", cls, text); b.type = "button"; b.onclick = fn; return b; };
  const GEAR = '<svg class="gear" viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path fill="currentColor" d="M19.4 13a7.6 7.6 0 0 0 0-2l2.1-1.6-2-3.5-2.5 1a7.5 7.5 0 0 0-1.7-1L15 3.2h-4l-.4 2.7a7.5 7.5 0 0 0-1.7 1l-2.5-1-2 3.5L6.6 11a7.6 7.6 0 0 0 0 2l-2.2 1.6 2 3.5 2.5-1a7.5 7.5 0 0 0 1.7 1l.4 2.7h4l.4-2.7a7.5 7.5 0 0 0 1.7-1l2.5 1 2-3.5zM13 15.4a3.4 3.4 0 1 1 0-6.8 3.4 3.4 0 0 1 0 6.8z"/></svg>';
  const MARK = { on: ["✓", "fits a goal"], off: ["✕", "not about your goals"], unsure: ["?", "may or may not fit your goals"] };
  const STEP = { same: "same topic", close: "close", jump: "a jump", unclear: "distance not clear", start: "after a break", back: "went back" };
  const busy = () => !!now && /^(reading|answer|checking|linking)$/.test(now.phase) && Date.now() - now.at < 200000;

  try {
    chrome.storage.local.get("dhriti_stopped", (r) => {
      if (r && r.dhriti_stopped === true) {
        isStopped = true;
        document.querySelectorAll("#dhriti-focus-bar, #dhriti-chatwatch, #dhriti-butler-toast, #dhriti-watch-tags, #dhriti-overlay-host").forEach((n) => n.remove());
        host = null; root = null;
      }
    });
    chrome.storage.onChanged.addListener((ch, area) => {
      if (area !== "local") return;
      if (ch.dhriti_stopped) {
        isStopped = ch.dhriti_stopped.newValue === true;
        if (isStopped) {
          document.querySelectorAll("#dhriti-focus-bar, #dhriti-chatwatch, #dhriti-butler-toast, #dhriti-watch-tags, #dhriti-overlay-host").forEach((n) => n.remove());
          host = null; root = null;
        } else {
          refresh();
        }
      }
      if (ch.dhriti_pill_hide_until) {
        const until = Number(ch.dhriti_pill_hide_until.newValue || 0);
        if (Date.now() < until) {
          pillSuppressed = true;
          if (host) { host.remove(); host = null; }
          root = null;
          document.querySelectorAll("#dhriti-focus-bar").forEach((n) => n.remove());
        } else {
          pillSuppressed = false;
          refresh();
        }
      }
    });
  } catch (_) {}

  function ensure() {
    if (isStopped) return;
    if (host && document.documentElement.contains(host)) return;
    // copies left by an older version of the extension (cut off after an update) go first
    document.querySelectorAll("#dhriti-focus-bar, #dhriti-chatwatch").forEach((n) => n.remove());
    host = document.createElement("div");
    host.id = "dhriti-focus-bar";
    root = host.attachShadow({ mode: "open" });
    root.innerHTML = `<style>
      :host{all:initial!important;position:fixed!important;right:14px;bottom:14px;z-index:2147483000!important;display:block!important;visibility:visible!important;opacity:1!important;zoom:1!important;font:13px/1.45 system-ui,-apple-system,sans-serif!important}
      *{box-sizing:border-box}
      button{font:inherit;color:inherit;cursor:pointer}
      :focus-visible{outline:2px solid #c5b8f8;outline-offset:2px}.head:focus-visible{outline-offset:-3px;border-radius:10px /* was: 18px */}
      .pill{position:fixed;z-index:2147483000;display:flex;flex-direction:column;max-width:min(430px,calc(100vw - 16px));max-height:min(70vh,520px);overflow-y:auto;zoom:1;font:13px/1.45 system-ui,-apple-system,sans-serif;color:#fff;
        background:#14151d;border:1px solid #56526f;border-radius:10px /* was: 18px (capsule pill) */;box-shadow:0 8px 26px rgba(0,0,0,.38)}
      .pill.down{flex-direction:column-reverse}
      .pill.up,.pill.open{width:min(430px,calc(100vw - 16px))}
      .head{display:flex;align-items:center;gap:9px;min-height:36px;padding:0 6px 0 13px;cursor:pointer;touch-action:none;user-select:none}
      .lead{width:15px;height:15px;flex:none;display:grid;place-items:center;color:#c5b8f8}
      .dot{width:8px;height:8px;border-radius:50%;background:#ecbd80}.ok .dot{background:#8fd8b6}
      .gear{display:none;animation:turn 1.6s linear infinite}.busy .gear{display:block}.busy .dot{display:none}
      @keyframes turn{to{transform:rotate(360deg)}}
      .lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
      .tmr{flex:0 0 auto;font-variant-numeric:tabular-nums;color:#c5b8f8;font-size:12.5px}
      .snd{flex:0 0 auto;border:0;background:none;color:inherit;font:600 12px/1 system-ui,sans-serif;cursor:pointer;padding:1px 3px;opacity:.85}
      .snd.off{opacity:.45;text-decoration:line-through}
      .cur{display:flex;gap:6px;align-items:center;white-space:nowrap;color:#d3cedb;padding-left:9px;border-left:1px solid #45445a}.cur:empty{display:none}
      .up .cur{display:none}
      .grip{margin-left:auto;color:#7e86a8;cursor:grab;padding:6px 6px}
      .m{flex:none;font-weight:700;font-size:12px}.m-on{color:#8fd8b6}.m-off{color:#f3a79d}.m-unsure{color:#ecbd80}
      .m-pending{width:9px;height:9px;border-radius:50%;border:2px solid #4a4f73;border-top-color:#c5b8f8;animation:turn .8s linear infinite}
      .fold{display:grid;grid-template-rows:0fr;transition:grid-template-rows .26s cubic-bezier(.2,.8,.3,1)}
      .fold>div{overflow:hidden;min-height:0;visibility:hidden}.up .live,.open .more{grid-template-rows:1fr}.up .live>div,.open .more>div{visibility:visible}
      .pad{padding:12px 14px 11px;border-bottom:1px solid #2b3050}.down .pad{border-bottom:0;border-top:1px solid #2b3050}
      .place{color:#a8a5b8;font-size:12px;margin-bottom:9px}
      .track{display:flex;align-items:center;min-height:30px}.track:empty{display:none}.track.slide{animation:slide .38s cubic-bezier(.2,.8,.3,1)}
      @keyframes slide{from{transform:translateX(56px)}}
      .tp{display:flex;align-items:center;gap:6px;white-space:nowrap;color:#a8a5b8;font-size:12.5px;min-width:0}.tp span:first-child{overflow:hidden;text-overflow:ellipsis}
      .tp.now{color:#fff;font-size:13.5px;font-weight:600;background:#2a2c3b;border-radius:999px;padding:4px 12px;flex:none}
      .tp.wait{width:104px;height:28px;padding:0;background:linear-gradient(100deg,#20253d 30%,#3a4166 50%,#20253d 70%) 0 0/220% 100%;animation:load 1.1s linear infinite}
      @keyframes load{from{background-position:120% 0}to{background-position:-100% 0}}
      .ln{flex:none;width:30px;height:12px;margin:0 6px;color:#8d95b8}.ln.jump{color:#ffb27a}.ln.guess .way{stroke-dasharray:1.6 3.4}.ln.none{width:14px}
      .guess{color:#fff;margin-top:9px;font-size:13.5px}.guess:empty{display:none}.guess.maybe::before{content:"Maybe: ";color:#a8a5b8}
      .say{color:#d3cedb;margin-top:9px}.guess:not(:empty)+.say{margin-top:3px}.say:empty{display:none}
      .acts{display:flex;flex-wrap:wrap;gap:7px;margin-top:11px}.acts:empty{display:none}
      .b{background:#2a2c3b;border:1px solid #45445a;border-radius:7px;padding:4px 13px;font-size:12.5px}.b:hover{border-color:#c5b8f8}.b:disabled{opacity:.55;cursor:default}
      h4{font-size:12px;font-weight:400;color:#a8a5b8;margin:0 0 3px}h4:not(:first-child){margin-top:13px}
      ul{list-style:none;margin:0 0 6px;padding:0}li{display:flex;justify-content:space-between;align-items:center;gap:8px;overflow-wrap:anywhere}
      li button{background:none;border:0;color:#a8a5b8;padding:5px 7px}li span{flex:1}li small{color:#a8a5b8;font-size:12px}li button.done{background:#2a2c3b;border:1px solid #45445a;border-radius:7px;color:#fff;padding:2px 11px;font-size:12.5px}li button.done:hover{border-color:#c5b8f8}li button:hover{color:#fff}
      .pill input{width:100%;font:inherit;color:#fff;background:#1e202c;border:1px solid #45445a;border-radius:9px;padding:6px 10px}.pill input::placeholder{color:#a8a5b8}
      .msg{font-size:12px;color:#d3cedb;margin-top:4px}.msg:empty{display:none}
      .foot{display:flex;justify-content:space-between;gap:10px;margin-top:13px;color:#a8a5b8;font-size:12px}
      .link{background:none;border:0;padding:0;color:#c5b8f8;white-space:nowrap}.link:hover{text-decoration:underline}
      @media (prefers-reduced-motion:reduce){.fold{transition:none}.track.slide,.tp.wait{animation:none}.gear,.m-pending{animation-duration:4s}}
      .cover{position:fixed;inset:0;z-index:2147483001;background:rgba(12,14,25,.96);display:flex;align-items:center;justify-content:center;padding:20px;font:15px/1.5 system-ui,sans-serif;color:#fff}
      .banner{position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:2147483001;max-width:640px;width:calc(100% - 40px);
        background:#14151d;border:1px solid #56526f;border-radius:14px;padding:14px 18px;font:14px/1.45 system-ui,sans-serif;color:#fff;box-shadow:0 8px 26px rgba(0,0,0,.38)}
      .card{max-width:560px;width:100%}.pt{font-size:23px;line-height:1.3;margin-bottom:8px}.banner .pt{font-size:16px;margin-bottom:3px}.why{color:#d3cedb}
      .way{display:flex;flex-wrap:wrap;align-items:center;margin:16px 0 4px}.banner .way{display:none}
      .sw{display:flex;gap:10px;align-items:center;margin-bottom:13px;color:#d3cedb}.sw .b{flex:none}.sw .b[aria-checked=true]{background:#c5b8f8;border-color:#c5b8f8;color:#14151d}
      .row{display:flex;gap:9px;flex-wrap:wrap;margin-top:18px}.banner .row{margin-top:10px}.row+.row{border-top:1px solid #2b3050;padding-top:16px}.banner .row+.row{border:0;padding:0}
      .row button{background:#2a2c3b;border:1px solid #45445a;border-radius:7px;padding:7px 17px;font-size:14px}.row button:hover{border-color:#c5b8f8}.row button:disabled{opacity:.55}
      .row button.main{background:#fff;border-color:#fff;color:#14151d}
      .row input{flex:1;min-width:180px;font:inherit;font-size:14px;color:#fff;background:#1e202c;border:1px solid #45445a;border-radius:7px;padding:7px 16px}
    </style><div class="pill">
      <div class="fold more"><div><div class="pad">
        <div class="check"></div>
        <div class="sw"><button type="button" class="b watch" role="switch"></button><span class="swt"></span></div>
        <div class="branch"></div>
        <h4>Goals today</h4><ul></ul><input class="goal" placeholder="Add a goal, then Enter" aria-label="Add a goal for today" maxlength="200">
        <h4>Park a thought</h4><input class="park" placeholder="Write it down for later, then Enter" aria-label="Park a thought for later" maxlength="200">
        <div class="msg" role="status"></div>
        <div class="fix"></div>
        <div class="foot"><span class="yt"></span><span><button type="button" class="link readp" hidden>Read this whole chat</button> &nbsp; <button type="button" class="link chatp" hidden>Chats</button> &nbsp; <button type="button" class="link trailp">Trail</button> &nbsp; <button type="button" class="link dayp">Today</button> &nbsp; <button type="button" class="link datap">Activity &amp; deletion</button> &nbsp; <button type="button" class="link hidetab" title="Hide bar on this tab until reload (for screen sharing)">Hide tab</button> &nbsp; <button type="button" class="link hidehr" title="Hide bar everywhere for 1 hour (for presentations)">Hide 1 hr</button></span></div>
      </div></div></div>
      <div class="fold live"><div><div class="pad"><div class="place"></div><div class="track"></div><div class="guess"></div><div class="say" role="status"></div><div class="acts"></div></div></div></div>
      <div class="head" role="button" tabindex="0" aria-label="Dhriti: open goals and notes"><span class="lead"><span class="dot"></span>${GEAR}</span><span class="lbl">Focus</span><span class="tmr"></span><button type="button" class="snd" hidden aria-label="Mute the timer’s sound">♪</button><span class="cur"></span><span class="grip" title="Drag to move">⠿</span></div>
    </div>`;
    // the page must not react to what is typed here (YouTube shortcuts, chat boxes)
    for (const k of ["keydown", "keyup", "keypress"]) root.addEventListener(k, (e) => e.stopPropagation());
    const pill = $(".pill"), head = $(".head");
    chrome.storage.local.get("dhriti_dock_pos", (st) => { if (st && st.dhriti_dock_pos) pos = st.dhriti_dock_pos; dock(); });
    let drag = null;
    head.addEventListener("pointerdown", (e) => {
      drag = { x: e.clientX, y: e.clientY, ...pos, moved: false };
      head.setPointerCapture(e.pointerId);
    });
    head.addEventListener("pointermove", (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      if (!drag.moved) return;
      pos = { right: Math.max(0, Math.min(innerWidth - 80, drag.right - dx)), bottom: Math.max(0, Math.min(innerHeight - 38, drag.bottom - dy)) };
      dock();
    });
    head.addEventListener("pointerup", () => {
      if (!drag) return;
      if (drag.moved) { try { chrome.storage.local.set({ dhriti_dock_pos: pos }); } catch (_) {} } else toggle();
      drag = null;
    });
    head.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    pill.addEventListener("pointerenter", () => clearTimeout(timer));
    pill.addEventListener("pointerleave", () => { if (pill.classList.contains("up") && !busy() && !sticky) lower(2500); });
    $(".goal").addEventListener("keydown", async (e) => {
      if (e.key !== "Enter" || !e.target.value.trim()) return;
      const r = await call("/api/focus/add", { text: e.target.value, source: "focus_bar" });
      if (r.ok) { e.target.value = ""; day = r; render(); } else say("Not added: " + r.error);
    });
    $(".park").addEventListener("keydown", async (e) => {
      const text = e.target.value.trim();
      if (e.key === "Enter" && text && await park(text)) e.target.value = "";
    });
    $(".trailp").onclick = () => send({ type: "TRAIL_GO", page: "trail" });
    $(".chatp").hidden = $(".readp").hidden = !window.__dhritiChat || !!(chrome.extension && chrome.extension.inIncognitoContext);
    $(".chatp").onclick = () => send({ type: "TRAIL_GO", page: "chats" });
    $(".readp").onclick = async (e) => {      // also what was said before Dhriti watched; the answers stay on this laptop
      const b = e.currentTarget, c = window.__dhritiChat(); b.disabled = true; b.textContent = `Reading ${c.all.length} exchanges`;
      const r = await call("/api/focus/trail_chat", c); b.disabled = false; b.textContent = "Read this whole chat";
      if (r.ok) send({ type: "TRAIL_GO", page: "chats", conv: r.conv }); else say("Not read: " + r.error);
    };
    $(".dayp").onclick = () => send({ type: "TRAIL_GO", page: "day" });
    $(".datap").onclick = () => send({ type: "TRAIL_GO", page: "data" });
    $(".hidetab").onclick = () => { pillSuppressed = true; try { sessionStorage.setItem("dhriti_pill_hide_tab", "1"); } catch (_) {} if (host) host.remove(); host = null; root = null; };
    $(".hidehr").onclick = () => { pillSuppressed = true; try { chrome.storage.local.set({ dhriti_pill_hide_until: Date.now() + 3600 * 1000 }); } catch (_) {} if (host) host.remove(); host = null; root = null; };
    $(".watch").onclick = async () => {      // the one switch for all of it; blocking is not touched
      const to = watching ? "off" : "on", r = await send({ type: "TESTER_SET", id: "springboard", level: to });
      say(r.ok ? "" : "Not saved: Dhriti's background program is not running."); refresh();
    };
    document.documentElement.appendChild(host);
    dock();
  }
  // Sits where you left it; grows upward, or downward when there is no room above.
  function dock() {
    if (!root) return;
    const p = $(".pill"), wide = p.classList.contains("up") || p.classList.contains("open"), w = Math.min(430, innerWidth - 16);
    const minW = wide ? w : Math.min(180, innerWidth - 16);
    const right = Math.max(8, Math.min(pos.right, Math.max(8, innerWidth - minW - 8)));
    const bottom = Math.max(8, Math.min(pos.bottom, Math.max(8, innerHeight - 44)));
    const down = innerHeight - bottom < 420 && bottom > innerHeight / 2;
    p.classList.toggle("down", down);
    p.style.right = right + "px";
    p.style.bottom = down ? "auto" : bottom + "px";
    p.style.top = down ? Math.max(8, innerHeight - bottom - 38) + "px" : "auto";
    if (host) {
      host.style.right = right + "px";
      host.style.bottom = down ? "auto" : bottom + "px";
      host.style.top = down ? Math.max(8, innerHeight - bottom - 38) + "px" : "auto";
    }
  }
  addEventListener("resize", dock);
  // typing in the page (the next message, the next search): get out of the way
  addEventListener("keydown", (e) => { if (root && e.target !== host && e.key.length === 1 && !sticky) lower(0); }, true);
  const say = (t) => { if (root && $(".msg")) $(".msg").textContent = t || ""; };
  async function park(text) {
    const r = await call("/api/focus/park", { text, source: "pill" });
    say(r.ok ? `Parked. ${r.open} waiting on the dashboard.` : "Not parked: " + r.error);
    return r.ok;
  }
  function toggle(to) {
    if (!root) return;
    open = to === undefined ? !open : to;
    if (open) lower(0);
    $(".pill").classList.toggle("open", open); say(""); render(); dock();
  }

  // ---------------------------------------------------------------- render
  const mark = (m) => { const e = el("span", "m m-" + m); if (MARK[m]) { e.textContent = MARK[m][0]; e.title = MARK[m][1]; } return e; };
  // How one thing was reached from the one before. item: {step, sure} or a plain step name.
  // sure of the link: fact (a click) or you (the person's own correction) draw a solid line, clear and maybe (guesses)
  // a dotted one, and what is not known draws no arrow at all. The broken middle says the subject itself changed.
  const SURE = { fact: "", you: "", clear: "guess", maybe: "guess" };
  const SAID = { fact: "opened from there", you: "you said where it came from", clear: "a good guess", maybe: "a guess" };
  function line(item) {
    const step = typeof item === "string" ? item : item.step, sure = (typeof item === "object" && item.sure) || "";
    const way = step === "jump" ? "M1 6h6M12 2.5l-2 7M17 2.5l-2 7M20 6h8" : /^(same|close|back)$/.test(step) ? "M1 6h27" : "M1 6h1M8 6h1M15 6h1M22 6h6";
    const t = [STEP[step] || "", SAID[sure] || (step === "unclear" ? "" : "how it followed is not known")].filter(Boolean).join(", ");
    const s = el("span"); s.title = t;
    if (!sure && step !== "unclear") return (s.className = "ln none", s);          // no link known: no arrow, no claim
    s.innerHTML = `<svg class="ln${step === "jump" ? " jump" : ""}${SURE[sure] ? " " + SURE[sure] : ""}" viewBox="0 0 30 12" role="img" aria-label="${t}">
      <path class="way" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="${way}"/>
      <path class="head" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M24.5 2.5 28 6l-3.5 3.5"/></svg>`;
    return s.firstChild;
  }
  const latest = () => { const r = (trail && trail.recent) || []; return r[r.length - 1]; };
  const goalList = () => ((day && day.goals) || []).map((g) => g.text).concat((day && day.anchors) || []).filter((g, i, a) => g && a.indexOf(g) === i);

  let timerState = null;
  const fmtTimer = (t) => {
    if (!t || !t.end) return "";
    const left = Math.ceil((t.end - Date.now()) / 1000);
    if (left <= 0) return "";
    const mm = Math.floor(left / 60), ss = String(left % 60).padStart(2, "0");
    return t.phase === "break" ? `Break · ${mm}:${ss}` : `${mm}:${ss}`;
  };
  async function pullTimer() {
    try {
      const r = await call("/api/timer/state");
      if (r && r.ok && r.timer) { timerState = r.timer; render(); }
    } catch (_) { /* quiet */ }
  }
  pullTimer();
  setInterval(pullTimer, 10000);
  setInterval(() => { if (timerState && timerState.end > Date.now()) render(); }, 1000);

  let sndMuted = false, sndAsked = false;
  function paintSnd() {
    const b = $(".snd");
    if (!b) return;
    b.hidden = !fmtTimer(timerState);
    b.setAttribute("aria-pressed", String(sndMuted));
    b.classList.toggle("off", sndMuted);
    b.title = sndMuted ? "The timer’s sound is muted" : "Mute the timer’s sound";
  }
  document.addEventListener("pointerdown", (e) => { if (e.target.closest && e.target.closest(".snd")) e.stopPropagation(); }, true);
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest(".snd");
    if (!b) return;
    e.stopPropagation(); e.preventDefault();
    sndMuted = !sndMuted;
    paintSnd();
    try { chrome.runtime.sendMessage({ type: "DH_AUDIO_MUTE", on: sndMuted }, () => void chrome.runtime.lastError); } catch (_) {}
  }, true);
  const sndAsk = () => {
    if (sndAsked) return;
    sndAsked = true;
    try {
      chrome.runtime.sendMessage({ type: "DH_AUDIO_STATE" }, (r) => {
        void chrome.runtime.lastError;
        if (r && r.ok && r.mute) { sndMuted = true; paintSnd(); }
      });
    } catch (_) {}
  };

  function render() {
    ensure();
    if (!root) return;
    const goals = (day && day.goals) || [], all = goalList(), t = latest(), tTxt = fmtTimer(timerState);
    $(".watch").textContent = "Springboard watch: " + (watching ? "on" : "off"); $(".watch").setAttribute("aria-checked", String(watching));
    $(".swt").textContent = watching ? "" : "Searches, chats and videos are not followed.";
    $(".pill").classList.toggle("ok", !!(day && day.ok && all.length && !(day.check || []).length));
    $(".pill").classList.toggle("busy", busy());
    const baseLbl = !day ? "Focus" : !day.ok ? "Dhriti is not answering" : all.length ? "Focus: " + all[0] + (all.length > 1 ? `  +${all.length - 1}` : "") : "No goal today";
    $(".lbl").textContent = tTxt ? (timerState && timerState.phase === "break" ? tTxt : `${baseLbl} · ${tTxt}`) : baseLbl;
    $(".cur").replaceChildren(...(t && Date.now() / 1000 - t.at < 1800 ? [el("span", "", t.name || t.topic), mark(t.mark)] : []));
    if (!open) return;
    $("ul").replaceChildren(...(goals.length ? goals.map((g) => {
      const li = el("li"); const b = btn("✕", async () => { const r = await call("/api/focus/remove", { id: g.id, source: "focus_bar" }); if (r.ok) { day = r; render(); } });
      b.setAttribute("aria-label", "Not doing this: " + g.text); b.title = "Not doing this";
      const name = el("span", "", g.text + " "); if (g.days > 1) name.append(el("small", "", `day ${g.days}`));
      const ok = btn("Done", () => finish(g), "done"); ok.setAttribute("aria-label", "Done: " + g.text); li.append(name, ok, b); return li;
    }) : [el("li", "", day && !day.ok ? "Not loaded: " + day.error : "None. Searches are still compared with each other.")]));
    const broken = (day && day.check) || [];
    $(".check").replaceChildren(...(broken.length ? [el("h4", "", "The daily check found a problem"), ...broken.map((x) => el("div", "", `${x.name}: ${x.say}.`)), checkAgain()] : []));
    const back = backAgain();
    if (back) { const a = el("div", "acts"); a.style.cssText = "margin:6px 0 13px"; a.append(...back.acts); $(".check").append(el("h4", "", "Came up again"), el("div", "", back.text), a); }
    drawBranch();
    const yt = (day && day.today && day.today.youtube) || {}, min = (s) => Math.round((s || 0) / 60);
    $(".yt").textContent = yt.on_s || yt.off_s ? `YouTube today: ${min(yt.on_s)} min on a goal, ${min(yt.off_s)} min not` : "";
    const fix = $(".fix"); fix.replaceChildren();
    if (t && t.h && all.length && t.mark !== "none") {
      const set = async (on, b) => {
        const r = await call("/api/focus/correct", { text_sha256: t.h, on_focus: on, trail_id: t.id, source: "pill" });
        if (r.ok) { t.mark = on ? "on" : "off"; render(); } else b.textContent = "Not saved: " + r.error;
      };
      const acts = el("div", "acts"); acts.style.marginTop = "4px";
      acts.append(t.mark === "on" ? btn("It does not fit my goals", (e) => set(false, e.target), "b") : btn("It fits my goal", (e) => set(true, e.target), "b"));
      fix.append(el("h4", "", `Last: ${t.name || t.topic}, ${(MARK[t.mark] || ["", "not checked"])[1]}`), acts);
      fix.firstChild.style.marginTop = "13px";
    }
  }

  // ------------------------------------------------------------ this branch
  const took = (s) => (s >= 90 ? Math.round(s / 60) + " min" : s >= 30 ? "1 min" : "");
  const here = () => (trail && trail.here) || null;
  const goTo = async (id, b) => {
    const r = await send({ type: "TRAIL_GO", id });
    if (!r.ok) { b.disabled = true; b.textContent = "That page is not remembered any more"; }
  };
  const flag = async (value, b, done) => {
    const r = await call("/api/focus/trail_branch", { id: here().root, flag: value });
    if (!r.ok) { b.textContent = "Not saved: " + r.error; return false; }
    trail = { ...trail, ...r }; if (done) { b.disabled = true; b.textContent = done; }
    return true;
  };
  function drawBranch() {
    const box = $(".branch"), h = here(); box.replaceChildren();
    if (!h) return;
    const last = h.path[h.path.length - 1], acts = el("div", "acts"), again = (b) => (e) => b(e.target).then((ok) => { if (ok) render(); });
    acts.style.marginTop = "6px";
    if (h.path.length > 1) acts.append(btn("Back to " + h.path[0].name, (e) => goTo(h.path[0].id, e.target), "b"));
    acts.append(btn(h.flag === "parked" ? "Unpark this branch" : "Park this branch", again((b) => flag(h.flag === "parked" ? "" : "parked", b)), "b"),
      btn(h.flag === "purpose" ? "Exploring on purpose: on" : "Exploring on purpose", again((b) => flag(h.flag === "purpose" ? "" : "purpose", b)), "b"));
    if (h.path.length > 1 && !/^(again|same chat)$/.test(h.link)) acts.append(btn(`${last.name} did not come from there`, again(async (b) => {
      const r = await call("/api/focus/trail_relink", { id: last.id, parent: "" });
      if (!r.ok) { b.textContent = "Not saved: " + r.error; return false; }
      trail = { ...trail, ...r }; return true;
    }), "b"));
    if (h.path.length > 1) {                        // choosing the right origin, not only denying the wrong one
      const others = ((trail && trail.recent) || []).filter((e) => e.id !== last.id && !h.path.some((p) => p.id === e.id)).slice(-4).reverse();
      if (others.length) acts.append(btn("It came from ...", (e) => {
        const pick = el("span", "acts");
        pick.replaceChildren(...others.map((c) => btn(c.name || c.topic, async (x) => {
          const b = x.target, r = await call("/api/focus/trail_relink", { id: last.id, parent: c.id });
          if (!r.ok) { b.textContent = "Not saved: " + r.error; return; }
          trail = { ...trail, ...r }; render();
        }, "b")));
        e.target.replaceWith(pick);
      }, "b"));
    }
    const facts = [h.count > 1 ? h.count + " entries" : "", took(h.secs)].filter(Boolean).join(", ");
    box.append(el("h4", "", "This branch"), el("div", "", h.path.map((x) => x.name).join(" → ") + (facts ? ` (${facts})` : "")));
    if (h.title) box.append(el("div", "msg", `Underneath, maybe: ${h.title}`));
    else if (h.guess) box.append(el("div", "msg", h.guess));
    const mind = (trail && trail.mind) || {};
    if (mind.reading || mind.hypothesis) {
      const mbox = el("div", "msg");
      mbox.style.opacity = "0.85";
      const parts = [];
      if (mind.reading) {
        const r = mind.reading;
        parts.push(r.not_sure && r.runner
          ? `Reading (not sure): ${r.text} or ${r.runner}`
          : `Reading: ${r.text} (${r.for} for${r.against ? `, ${r.against} against` : ""})`);
      }
      if (mind.hypothesis) {
        const hy = mind.hypothesis;
        parts.push(`Off-focus story: ${hy.leading} (${Math.round(hy.confidence * 100)}%${hy.contrarian != null ? `, contrarian ${Math.round(hy.contrarian * 100)}%` : ""})`);
      }
      mbox.textContent = parts.join(" · ");
      box.append(mbox);
    }
    box.append(acts); acts.style.marginBottom = "13px";
  }

  // --------------------------------------------------- things said once
  const checkAgain = () => { const d = el("div", "acts"); d.style.cssText = "margin:6px 0 13px"; d.append(btn("Check again", async (e) => {
    const b = e.target; b.disabled = true; b.textContent = "Checking, about a minute";      // e.target is gone after an await
    const r = await send({ type: "SELF_CHECK_ASK" }); if (!r.ok) b.textContent = "Not started: " + r.error; }, "b")); return d; };
  const free = () => !busy() && !open && !shown && !document.hidden && !document.fullscreenElement && !$(".pill").classList.contains("up");
  function notice(place, title, text, buttons, ms) {
    now = null; sticky = !ms;
    $(".place").textContent = place; $(".track").replaceChildren(); $(".guess").classList.remove("maybe"); $(".guess").textContent = title; $(".say").textContent = text;
    $(".live .acts").replaceChildren(...buttons);
    render(); raise(); clearTimeout(timer); if (ms) lower(ms);
  }
  const shut = (t) => btn(t, () => { sticky = false; lower(0); }, "b");
  const long = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  const studied = (g) => [g.try >= 60 ? long(g.try) + " trying" : "", g.read >= 60 ? long(g.read) + " reading" : ""].filter(Boolean).join(", ");
  const toDay = (d) => btn("Open Today", () => { send({ type: "TRAIL_GO", page: "day", day: d }); sticky = false; lower(0); }, "b");
  async function finish(g) {
    const r = await call("/api/focus/done", { id: g.id, source: "pill" });
    if (!r.ok) return say("Not saved: " + r.error);
    day = r; toggle(false);
    const d = r.goal, w = r.waiting || [], held = r.held_back || [], line = document.createElement("input");
    line.placeholder = "What stuck? One line if you like, then Enter"; line.maxLength = 300; line.setAttribute("aria-label", "What stuck from " + d.text);
    line.onkeydown = async (e) => {
      if (e.key !== "Enter" || !line.value.trim()) return;
      const s = await call("/api/focus/note", { id: d.id, note: line.value });
      if (s.ok) line.replaceWith(el("span", "", "Written down.")); else { line.value = ""; line.placeholder = "Not saved: " + s.error; }
    };
    const facts = [studied(d) || "no time was recorded for it", d.days > 1 ? `over ${d.days} days` : "", d.covered.length ? "covered " + d.covered.slice(0, 5).join(", ") : ""].filter(Boolean).join(", ");
    const names = [...w.slice(0, 3).map((t) => t.title || t.name), ...held.slice(0, 2).map((h) => `"${h.text}"`)];
    notice("Goal finished", d.text, facts[0].toUpperCase() + facts.slice(1) + "." + (names.length
      ? ` Parked meanwhile: ${names.join("; ")}${w.length + held.length > 5 ? ` and ${w.length + held.length - 5} more.` : ""} The written-down ones waited for this goal; they are on the Parked page.` : ""),
      [line, ...(w.length ? [btn("Open what was parked", (e) => goTo(w[w.length - 1].open, e.target), "b")] : []),
        ...(held.length ? [btn("The Parked page", () => { send({ type: "TRAIL_GO", page: "parked" }); sticky = false; lower(0); }, "b")] : []), toDay(), shut("Close")]);
  }
  /** A goal finished some days ago. Closing it is an answer too: it asks again tomorrow. */
  function askBack(g) {
    const ago = Math.max(1, Math.round((Date.now() / 1000 - g.at) / 86400));
    const answer = (got) => async (e) => {
      const b = e.target, r = await call("/api/focus/recalled", { id: g.id, got }); if (!r.ok) { b.textContent = "Not saved: " + r.error; return; }
      if (got === "later" || got === "stop") { sticky = false; return lower(0); }
      const next = r.goal.next ? `Asked again on ${new Date(r.goal.next + "T12:00").toLocaleDateString(undefined, { day: "numeric", month: "long" })}.` : "Not asked again.";
      $(".say").textContent = [g.note ? `You wrote: "${g.note}".` : "", g.covered.length ? `Covered then: ${g.covered.join(", ")}.` : "", next].filter(Boolean).join(" ");
      $(".live .acts").replaceChildren(...(got === "yes" ? [] : [btn("Make it a goal today", async (x) => { const c = x.target, s = await call("/api/focus/add", { text: g.text, source: "return" }); if (s.ok) { day = s; render(); c.disabled = true; c.textContent = "On today's list"; } else c.textContent = "Not added: " + s.error; }, "b")]), shut("Close"));
    };
    notice(`Finished ${ago === 1 ? "yesterday" : ago + " days ago"}`, `${g.text}: what do you still remember?`, "Say it to yourself first, then choose.",
      [btn("Most of it", answer("yes"), "b"), btn("Some", answer("partly"), "b"), btn("Nothing", answer("no"), "b"), btn("Tomorrow", answer("later"), "b"), btn("Do not ask again", answer("stop"), "b")]);
  }
  /** A goal carried on the list for days (dhriti/focus.py): asked about once, never twice for the same goal. */
  let putOffTold = "";
  function askPutOff(g) {
    putOffTold = g.text;
    const since = new Date(g.since + "T12:00").toLocaleDateString(undefined, { day: "numeric", month: "long" });
    const answer = (got) => async (e) => {
      const b = e.target, r = await call("/api/focus/put_off", { text: g.text, got });
      if (!r.ok) { b.textContent = "Not saved: " + r.error; return; }
      if (got === "keep") {
        // Sync acknowledgment with /goals so the user is never asked twice across surfaces.
        const match = (r.goals || []).find((x) => x.text === g.text && x.source === "carried");
        if (match && match.id) call("/api/focus/acknowledge_carried", { id: match.id }).catch(() => {});
      }
      day = r; sticky = false; lower(0); if (open) render();
    };
    notice(`Day ${g.days} on your list`, g.text, `It has been carried on your list since ${since}. Keep it for today, or take it off?`,
      [btn("Keep it", answer("keep"), "b"), btn("Take it off", answer("off"), "b"), btn("Not now", answer("close"), "b")]);
  }
  /** A long stretch as audience (dhriti/nudge.py): the numbers, the operator's own words, one small thing to make. */
  function nudge(n) {
    if (!free()) return false;
    const got = (g) => { call("/api/focus/nudged", { id: n.id, got: g }); sticky = false; lower(0); };
    const since = new Date(n.since * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
    const line = document.createElement("input"); line.maxLength = 300; line.placeholder = "One sentence of your own about it, then Enter"; line.setAttribute("aria-label", "Your own sentence about " + n.topic);
    line.onkeydown = async (e) => { const v = line.value.trim(); if (e.key !== "Enter" || !v) return; if (await park(v)) { line.replaceWith(el("span", "", "Written down, in your parked thoughts.")); call("/api/focus/nudged", { id: n.id, got: "do" }); } };
    notice(`Since ${since}: ${long(n.secs)} as audience, ${n.made >= 60 ? long(n.made) : "no time"} in an editor, exercise or document`, n.words ? (n.from === "goal" ? "Today's goal: " : "You said: ") + n.words : "Most of it was other people's work.", n.step ? n.step + "." : "",
      [...(n.step.startsWith("Write what") ? [line] : []), btn("I will make something", () => got("do"), "b"), btn("On purpose", () => got("purpose"), "b"), btn("Not today", () => got("today"), "b")]);
    return true;
  }
  async function once() {
    const broken = (day && day.check) || [];
    if (broken.length && free()) {
      const key = new Date().toDateString() + broken.map((x) => x.id).join(), { dhriti_check_told: told } = await chrome.storage.local.get("dhriti_check_told");
      if (told !== key) {
        await chrome.storage.local.set({ dhriti_check_told: key });
        return notice("Daily check", broken.map((x) => x.name).join(", ") + (broken.length > 1 ? " do not work" : ": not working"), broken.map((x) => x.say[0].toUpperCase() + x.say.slice(1)).join(". ") + ".", [...checkAgain().childNodes, shut("Close")]);
      }
    }
    if (free() && !(chrome.extension && chrome.extension.inIncognitoContext) && self.__dhriti && await self.__dhriti.level("screen_time") !== "off") {
      const r = await call("/api/screen/resume", {}), b = r.ok && r.resume;
      if (b && free()) {
        await call("/api/screen/resumed", { id: b.id });
        return notice("Before the break", b.name, `${long(b.secs)}${b.where !== b.name ? " in " + b.where : ""}. The break was ${long(b.gap)}.`,
          [...(b.entry ? [btn("Open it", (e) => goTo(b.entry, e.target), "b")] : []), btn("Open Today", () => { send({ type: "TRAIL_GO", page: "day" }); sticky = false; lower(0); }, "b"), shut("Close")], 30000);
      }
    }
    if (free() && !(chrome.extension && chrome.extension.inIncognitoContext)) {
      const r = await call("/api/focus/due", {});
      if (r.ok && r.due && free()) return askBack(r.due);
    }
    if (free() && day && day.put_off && day.put_off.text !== putOffTold && !(chrome.extension && chrome.extension.inIncognitoContext)) return askPutOff(day.put_off);
    if (trail && trail.evening && free() && !(location.hostname === "127.0.0.1" && location.pathname === "/trail")) {     // that page shows it already
      const r = await call("/api/focus/trail_evening", {}), s = r.ok && r.short;
      trail.evening = false;
      const k = s && s.kinds && s.kinds.parts;
      if (s) notice("Today so far", k && (k.make >= 60 || k.watch >= 60) ? `${k.make >= 60 ? long(k.make) : "No time"} in an editor, exercise or document, ${k.hand >= 60 ? long(k.hand) + " handing work to an AI, " : ""}${k.watch >= 60 ? long(k.watch) : "no time"} as audience` : `${long(s.secs)} on searches, AI chats and videos`,
        s.top.map((b) => `${b.name} ${long(b.secs)}`).join(", ") + "." + (s.away ? ` The longest change of subject: ${s.away.from} to ${s.away.to}, ${long(s.away.secs)}.` : "") + ((s.waiting || []).length ? ` Parked for later: ${s.waiting.slice(0, 3).join("; ")}` : ""),
        [toDay(), shut("Close")]);
    }
  }
  // a parked thought whose subject came up: under the newest entry, until it is answered
  function backAgain() {
    const b = trail && trail.back; if (!b) return null;
    const settle = async (path, e, ok) => { const at = e.target, r = await call(path, { id: b.id, kind: b.kind }); if (!r.ok) { at.textContent = "Not saved: " + r.error; return; } trail = { ...trail, ...r }; sticky = false; $(".live .acts").replaceChildren(); $(".say").textContent = ok; if (open) { render(); say(ok); } else lower(1500); };
    return { text: `You parked this on ${new Date(b.at * 1000).toLocaleDateString(undefined, { day: "numeric", month: "long" })}: "${b.text}"`, acts: [
      b.kind === "branch" ? btn("Open that branch", () => send({ type: "TRAIL_GO", page: "trail", day: b.day }), "b") : btn("Look it up", () => send({ type: "TRAIL_GO", page: "search", text: b.text }), "b"),
      btn(b.kind === "branch" ? "Unpark" : "Done with it", (e) => settle("/api/focus/park_done", e, b.kind === "branch" ? "Unparked." : "Taken off the parked list."), "b"),
      btn("Not now", (e) => settle("/api/focus/park_later", e, "Stays parked."), "b")] };
  }

  // ------------------------------------------------------------- live view
  function raise() { if (!root) return; $(".pill").classList.add("up"); dock(); }
  function lower(ms) {
    clearTimeout(timer);
    const go = () => { if (!root) return; $(".pill").classList.remove("up"); dock(); };
    if (ms) timer = setTimeout(go, ms); else go();
  }
  function sentence(t) {
    const r = trail.recent, prev = r[r.length - 2], h = here(), from = h && h.path[h.path.length - 2];
    const how = from && h.link && !/^(same subject|clicked from there|same chat|again)$/.test(h.link) ? ` (${h.link})` : "";
    const k = trail.talk, n = k && (k.turns > 1 ? `the last ${k.turns} answers` : "the answer before");
    const a = k ? (k.rel === "on" ? `Compared with ${n}: the same subject${k.about ? `, ${k.about}` : ""}.` : k.rel === "back" ? `Back to where this chat began${k.began ? `, ${k.began}` : ""}.`
        : `${n[0].toUpperCase() + n.slice(1)} ${k.turns > 1 ? "were" : "was"} about ${k.about || "something else"}. This is another subject.`)
      : h && h.link === "same chat" ? "Same chat, same subject." : from ? (h.sure === "maybe" ? "Maybe came from " : h.sure === "fact" ? "Opened from " : "Came from ") + from.name + how + "."
        + (h.steps > 1 ? ` ${h.steps} changes of subject since ${h.path[0].name}.` : "")
      : t.mark === "on" ? "" : { back: `Back to ${t.name}.`, same: "Same topic as before.", close: `Close to ${prev ? prev.name : "the last one"}.`, jump: "New, or I do not see the link." }[t.step] || "";
    const b = t.mark === "on" ? `Fits "${t.goal || goalList()[0] || "your goal"}".` : t.mark === "off" ? `Not about "${goalList()[0] || "your goals"}"${goalList().length > 1 ? " or your other goals" : ""}.`
      : t.mark === "unsure" ? "Not clear if it fits your goals." : "";
    const c = (t.points || []).length ? `The answer covers: ${t.points.join(", ")}.` : "";
    const d = h && h.know && h.count >= 3 && !h.flag && goalList().length ? `${h.count} steps into this${h.title ? `: "${h.title}"` : ""}.` + (packing ? " It is parked when your goal is done." : "") : "";
    return [a, b, c, d].filter(Boolean).join(" ");
  }
  /** st: {phase: reading|answer|checking|linking|done, place, query, trail, hidden, error, quiet, at} */
  let shownId = null, asked = 0, lastButlerTrailNotice = "";
  // The path of the branch, at most four names: its start, then the newest. Not linked: the one before, then this.
  function steps(fresh) {
    const h = here(), r = (trail && trail.recent) || [];
    if (fresh) return r.slice(-1).map((e) => ({ name: e.name || e.topic, mark: e.mark }));
    if (h && h.path.length > 1) {
      const p = h.path.map((x) => ({ ...x, step: x.move === "away" ? "jump" : "close" }));
      return p.length > 4 ? [p[0], { name: "…", step: "unclear" }, ...p.slice(-2)] : p;
    }
    return r.slice(-2).map((e) => ({ name: e.name || e.topic, mark: e.mark, step: e.step, sure: e.sure }));
  }
  /** Ask for the link once the rest is known. The daemon answers when Groq has. */
  async function findLinks(st) {
    const n = ++asked, r = await call("/api/focus/trail_link", {});
    if (n !== asked || !now || now.phase !== "linking") { if (r.ok && !busy()) { trail = { ...trail, ...r }; render(); } return; }
    live({ ...st, phase: "done", trail: r.ok ? { ...r, linking: false } : { ...st.trail, linking: false } });
  }
  async function live(st) {
    if (self.__dhriti && (await self.__dhriti.level("checklist_overlay") === "off" || await self.__dhriti.level("springboard") === "off")) return;
    ensure();
    if (st.phase === "done" && !st.error && st.trail && st.trail.linking) { st = { ...st, phase: "linking" }; findLinks(st); }
    now = { at: Date.now(), ...st };
    if (st.trail && st.trail.recent) trail = { recent: st.trail.recent, run: st.trail.run, here: st.trail.here, talk: st.trail.talk, back: st.trail.back, evening: st.trail.evening };
    if (!day) day = await call("/api/focus/get", {});
    const t = latest(), fresh = st.phase === "reading", items = steps(fresh), h = here();
    const kind = /search$/.test(st.place || "") ? "search" : /video$/.test(st.place || "") ? "video" : "message";
    $(".place").textContent = st.place + (st.error ? "" : { reading: `: reading your ${kind}` + (st.turns ? st.turns > 1 ? ` and the last ${st.turns} answers` : " and the answer before it" : ""), answer: ": waiting for the full answer", checking: goalList().length ? ": comparing with your goals" : ": comparing", linking: ": looking for what led here" }[st.phase] || "");
    const track = $(".track"); track.replaceChildren();
    items.forEach((e, i) => {
      if (i) track.append(line(e));
      const chip = el("span", "tp" + (!fresh && i === items.length - 1 && !st.hidden && !st.error ? " now" : ""));
      chip.append(el("span", "", e.name)); if (e.mark) chip.append(mark(e.mark)); track.append(chip);
    });
    const g = $(".guess"); g.textContent = !fresh && !st.hidden && !st.error && st.phase === "done" && h ? h.guess : "";
    g.classList.toggle("maybe", !!h && h.sure === "maybe");
    if (fresh) { if (items.length) track.append(line("start")); track.append(el("span", "tp now wait")); }
    if (!fresh && t && t.id !== shownId) { shownId = t.id; track.classList.remove("slide"); void track.offsetWidth; track.classList.add("slide"); }
    const run = (trail && trail.run) || {}, ask = st.phase === "done" && !st.quiet && !st.error && run.ask;
    if (ask) {
      const trailPath = h && Array.isArray(h.path) ? h.path : [];
      const branchId = String((t && t.id) || (trailPath.length && trailPath[trailPath.length - 1].id) || "");
      if (branchId && branchId !== lastButlerTrailNotice) {
        lastButlerTrailNotice = branchId;
        const goals = goalList(), goal = goals[0] || "";
        const fromName = (run.from && run.from.name) || "the opening subject";
        const toName = (trailPath.length ? trailPath[trailPath.length - 1].name : "") || (t && t.name) || "a different subject";
        const message = run.no_goal_chat
          ? `I have followed this conversation from ${fromName} to ${toName}, Sir. Two exchanges have brought two distinct subjects into the same thread. As you have set no goal today, I cannot call this off-course; I am simply showing you the change. I have not hidden or blocked anything.`
          : goal
            ? `Sir, I have followed this branch through ${run.topics} topics and ${run.jumps} changes of subject without a confirmed return to “${goal}”. This is an observation, not a verdict. I have not blocked anything; your Springboard choices remain available.`
            : `Sir, I have followed this line through ${run.topics} topics and ${run.jumps} changes of subject. No goal is set today, so I am showing you the path rather than judging it. I have not blocked anything.`;
        showButlerToast(message, "butler", {persistent:true,details:[
          {label:"Observed path",value:fromName+" → "+toName},{label:"Distinct topics",value:String(run.topics)},
          {label:"Subject changes",value:String(run.jumps)},{label:"Goal",value:goal||"No goal set today; no off-focus verdict is being made."},
          {label:"Action taken",value:"No block, pause, or answer-folding action. Springboard is showing the path for your decision."}
        ]});
        if (!(chrome.extension && chrome.extension.inIncognitoContext))
          call("/api/focus/intervention",{stage:"springboard_notice",surface:"chat",branch_basis:run.no_goal_chat?"no_goal_chat":"springboard",setting:"springboard_watch"});
      }
    }
    $(".say").textContent = st.error ? "Not checked: " + st.error + "." : st.hidden ? "Not kept in the trail." : fresh || !t ? ""
      : ask ? "" : sentence(t);
    const acts = $(".live .acts"); acts.replaceChildren();
    if (ask) {
      const calm = () => call("/api/focus/trail_calm", {});
      const far = h && h.path.length > 1, root = far ? h.path[0] : run.from;
      if (root && root.id !== t.id) acts.append(btn("Back to " + root.name, (e) => { calm(); goTo(root.id, e.target); }, "b"));
      if (far) acts.append(btn("Park this branch", async (e) => { if (await flag("parked", e.target, "Parked, see Trail")) calm(); }, "b"),
        btn("Exploring on purpose", async (e) => { if (await flag("purpose", e.target)) { calm(); lower(0); } }, "b"));
      else acts.append(btn("Park this for later", async (e) => {
        const text = st.query || t.name; e.target.disabled = true;
        const r = await call("/api/focus/park", { text, source: "pill" });
        e.target.textContent = r.ok ? "Parked" : "Not parked: " + r.error; if (r.ok) calm();
      }, "b"));
      acts.append(btn("Stay here", () => { calm(); lower(0); }, "b"));
    }
    const back = st.phase === "done" && !ask && !st.error && !st.hidden && backAgain();
    if (back) { $(".say").textContent = back.text; acts.append(...back.acts); }
    sticky = !!ask;
    render();
    if (open) return;
    raise(); clearTimeout(timer);
    // a long chat answer: step back to the small pill, the gear keeps turning there
    if (!ask && !/^(reading|checking|linking)$/.test(st.phase)) lower(st.phase === "answer" ? 5000 : back ? 20000 : 8000);
    else if (!ask) lower(30000);
  }

  async function refresh() {
    if (dead) return;
    if (!(chrome.runtime && chrome.runtime.id)) {
      dead = true;
      return;
    }
    try {
      let hideTab = false, hideUntil = 0;
      try { hideTab = sessionStorage.getItem("dhriti_pill_hide_tab") === "1"; } catch (_) {}
      try { const st = await chrome.storage.local.get("dhriti_pill_hide_until"); hideUntil = Number((st && st.dhriti_pill_hide_until) || 0); } catch (_) {}
      const lv = self.__dhriti ? await self.__dhriti.level("checklist_overlay") : "on";
      pillSuppressed = isStopped || lv === "off" || hideTab || Date.now() < hideUntil;
      if (pillSuppressed) {
        if (host) host.remove();
        host = null; root = null;
        return;
      }
      // Paint immediately before slow daemon calls so the sticky note never vanishes during loads.
      ensure();
      render();
      const gotDay = await call("/api/focus/get", {});
      if (gotDay && gotDay.ok) day = gotDay;
      else if (!day) {
        await new Promise((r) => setTimeout(r, 2500));
        const retryDay = await call("/api/focus/get", {});
        if (retryDay && retryDay.ok) day = retryDay;
        else if (!day) day = gotDay;
      }
      packing = !!self.__dhriti && await self.__dhriti.level("pack_curious") !== "off";
      watching = !self.__dhriti || await self.__dhriti.level("springboard") !== "off";
      const s = watching ? await call("/api/focus/trail", {}) : {};
      if (!watching) trail = now = null;
      if (s && s.ok && !busy()) trail = { recent: s.recent, run: s.run, here: s.here, talk: s.talk, back: s.back, evening: s.evening };
      render();
      if (s && s.ok && s.linking && !busy() && !document.hidden) {     // Groq's limit was reached earlier: try again, quietly
        const r = await call("/api/focus/trail_link", {});
        if (r && r.ok && !busy()) { trail = { recent: r.recent, run: r.run, here: r.here, back: r.back, evening: r.evening }; render(); }
      }
      if (day && day.ok) await once();
    } catch (_) {
      if (!pillSuppressed && !isStopped) { try { ensure(); render(); } catch (__) {} }
    }
  }

  // ------------------------------------------------------------- prompts
  let shown = null;
  function prompt(o) {
    ensure();
    if (shown) shown.remove();
    const box = document.createElement("div");
    box.className = o.mode === "banner" ? "banner" : "cover";
    const suggest = o.suggest || "";
    box.innerHTML = `<div class="card" role="dialog" aria-label="Dhriti"><div class="pt">${esc(o.title)}</div><div class="why">${esc(o.why || "")}</div>
      <div class="way"></div>
      <div class="row">
        <button class="main back">${esc(o.backLabel === "Back" ? "Go back" : o.backLabel || "Go back")}</button>
        ${o.onFocusHash ? '<button class="isfocus">It fits my goal</button>' : ""}
        <button class="grant">${o.grantMinutes || 10} more minutes</button>
      </div>
      <div class="row"><input class="add" value="${esc(suggest)}" aria-label="Name it as a goal" placeholder="Name it as a goal"><button class="add-btn">Make it a goal today</button></div></div>`;
    ((trail && trail.recent) || []).forEach((e, i) => { const c = el("span", "tp"); c.append(el("span", "", e.name || e.topic), mark(e.mark)); if (i) box.querySelector(".way").append(line(e.step)); box.querySelector(".way").append(c); });
    const done = (why) => { box.remove(); shown = null; if (o.onClose) o.onClose(why); };
    box.querySelector(".add-btn").onclick = async () => {
      const v = box.querySelector(".add").value.trim();
      if (!v) return;
      const r = await call("/api/focus/add", { text: v, source: "prompt:" + (o.surface || "") });
      if (r.ok) { day = r; render(); done("added"); }
    };
    box.querySelector(".grant").onclick = async (ev) => {
      const mins = o.grantMinutes || 10;
      const r = await call("/api/focus/grant", { surface: o.surface, minutes: mins, source: "prompt" });
      if (r && r.ok) {
        try { chrome.runtime.sendMessage({ type: "GRANT_ALARM", surface: o.surface || "search", minutes: mins }, () => void chrome.runtime.lastError); } catch (_) {}
        return done("granted");
      }
      ev.target.disabled = true; ev.target.textContent = (r && r.error) || "No more minutes today";
    };
    if (o.mode !== "banner") {          // the stopped thing is written down in the same moment, instead of followed
      const park = el("button", "", "Write it down for later");
      park.onclick = async () => {
        park.disabled = true;
        const t = (suggest || String(o.title || "")).trim();
        const r = t && await call("/api/focus/park", { text: t, source: "prompt:" + (o.surface || "") });
        if (!t || !r.ok) { park.textContent = (r && r.error) || "Nothing to write down"; park.disabled = false; return; }
        park.textContent = r.held ? `Written down, until "${r.held}" is done` : "Written down, for the evening";
        setTimeout(() => done("back"), 1500);
      };
      box.querySelector(".row").append(park);
    }
    const isf = box.querySelector(".isfocus");
    if (isf) isf.onclick = async () => { await call("/api/focus/correct", { text_sha256: o.onFocusHash, on_focus: true, source: "prompt" }); done("corrected"); };
    box.querySelector(".back").onclick = () => done("back");
    root.appendChild(box);
    shown = box;
  }

  window.__dhritiFocus = { prompt, refresh, call, live, butler: showButlerToast, get day() { return day; } };
  if (/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) addEventListener("dhriti-promises", () => send({ type: "PROMISE_SYNC" }));     // tied on /word: hold it now, not in a minute
  function showButlerToast(text, by, meta) {
    if (isStopped || !text || !document.body) return;
    meta=meta||{};let host=document.getElementById("dhriti-butler-toast");if(host)host.remove();
    host=document.createElement("div");host.id="dhriti-butler-toast";host.setAttribute("role","status");
    host.style.cssText="all:initial;box-sizing:border-box;position:fixed;right:18px;bottom:18px;z-index:2147483647;display:block;width:auto;max-width:min(430px,calc(100vw - 24px));max-height:min(70vh,520px);overflow-y:auto;zoom:1;transform:none;background:#f4f0e6;color:#21392f;border:1px solid #cbbd9f;border-left:4px solid #a47b3f;border-radius:5px;padding:15px 17px;box-shadow:0 14px 36px rgba(20,34,27,.24);font:15px/1.55 'Lora',Georgia,serif;";
    const style=document.createElement("style");style.textContent=`@font-face{font-family:'Lora';src:url('${chrome.runtime.getURL("fonts/lora.woff2")}') format('woff2');font-display:swap}
      @font-face{font-family:'Montserrat';src:url('${chrome.runtime.getURL("fonts/montserrat.woff2")}') format('woff2');font-display:swap}
      @font-face{font-family:'Poiret One';src:url('${chrome.runtime.getURL("fonts/poiret-one-400.woff2")}') format('woff2');font-display:swap}`;host.append(style);
    const hdr=document.createElement("div");hdr.style.cssText="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;";
    const lbl=document.createElement("span");lbl.textContent="Dhriti · Butler";lbl.style.cssText="color:#8a6734;font:600 10px/1.4 Montserrat,sans-serif;letter-spacing:.16em;text-transform:uppercase;";
    const x=document.createElement("button");x.type="button";x.textContent="×";x.setAttribute("aria-label","Dismiss Butler message");x.style.cssText="background:none;border:0;color:#58695d;font-size:19px;cursor:pointer;padding:0 2px;";x.onclick=()=>host.remove();hdr.append(lbl,x);
    const body=document.createElement("div");body.textContent=text;body.style.cssText="color:#21392f;font:400 15px/1.6 Lora,Georgia,serif;";host.append(hdr,body);
    const details=Array.isArray(meta.details)?meta.details.filter(d=>d&&d.label&&d.value!=null):[];
    if(details.length){const box=document.createElement("details");box.style.cssText="margin-top:11px;padding-top:8px;border-top:1px solid #d8c9aa;color:#45564a;";
      const summary=document.createElement("summary");summary.textContent="The particulars";summary.style.cssText="cursor:pointer;color:#244b3d;font:600 10px/1.5 Montserrat,sans-serif;letter-spacing:.08em;";
      const list=document.createElement("dl");list.style.cssText="display:grid;grid-template-columns:105px minmax(0,1fr);gap:5px 9px;margin:9px 0 0;font:12px/1.5 Montserrat,sans-serif;";
      details.forEach(d=>{const dt=document.createElement("dt");dt.textContent=d.label;dt.style.cssText="margin:0;color:#7a776a;font-weight:600;";const dd=document.createElement("dd");dd.textContent=String(d.value);dd.style.cssText="margin:0;color:#34483b;overflow-wrap:anywhere;";list.append(dt,dd);});box.append(summary,list);host.append(box);}
    if(meta.correctHash&&!(chrome.extension&&chrome.extension.inIncognitoContext)){const correct=document.createElement("button");correct.type="button";correct.textContent="This belongs to my goal";
      correct.style.cssText="margin-top:11px;background:#244b3d;color:#f8f4e9;border:1px solid #244b3d;border-radius:4px;padding:7px 10px;font:600 10px/1.4 Montserrat,sans-serif;cursor:pointer;";
      correct.onclick=async()=>{correct.disabled=true;const r=await call("/api/focus/correct",{text_sha256:meta.correctHash,on_focus:true,source:"butler_intervention"});body.textContent=r&&r.ok?"Thank you, Sir. I have corrected this judgement in the record.":"I could not save that correction. Please try again from the Focus bar.";correct.remove();};host.append(correct);}
    if(!(chrome.extension&&chrome.extension.inIncognitoContext)){const talk=document.createElement("a");talk.href="http://127.0.0.1:7311/butler";talk.target="_blank";talk.rel="noreferrer";talk.textContent="Continue the conversation";talk.style.cssText="display:inline-block;margin-top:11px;color:#76562d;font:600 10px/1.4 Montserrat,sans-serif;text-decoration:underline;";host.append(talk);}
    document.body.append(host);if(!meta.persistent)setTimeout(()=>{if(host.isConnected)host.remove();},16000);
  }
  async function checkButler() {
    if (document.hidden || !chrome.runtime || !chrome.runtime.id) return;
    try {
      const r = await new Promise((res) => chrome.runtime.sendMessage({ type: "DAEMON_CALL", path: "/api/butler/pulse", body: { private: !!chrome.extension.inIncognitoContext } }, (x) => res(x || {})));
      if (r && r.show && r.text) showButlerToast(r.text, r.by || "", r);
    } catch (_) {}
  }

  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (msg && msg.type === "guard_dormant") {
      isStopped = true;
      for (const id of ["dhriti-focus-bar", "dhriti-chatwatch", "dhriti-butler-toast", "dhriti-watch-tags", "dhriti-overlay-host"]) {
        try { const el = document.getElementById(id); if (el) el.remove(); } catch (_) {}
      }
      host = null; root = null;
      return;
    }
    if (isStopped) return;
    if (msg && msg.type === "PILL_PING") {
      let hideTab = false;
      try { hideTab = sessionStorage.getItem("dhriti_pill_hide_tab") === "1"; } catch (_) {}
      const reason = isStopped ? "stopped" : hideTab ? "hide_tab" : pillSuppressed ? "suppressed" : "";
      reply({ ok: true, visible: !!(host && document.documentElement.contains(host)), suppressed: pillSuppressed || isStopped, reason });
      return false;
    }
    if (msg && msg.type === "NUDGE") { ensure(); reply({ ok: nudge(msg.nudge) }); } return false; });
  chrome.runtime.onMessage.addListener((msg) => {
    if (msg && msg.type === "TRAIL") live(msg.st);
    if (msg && msg.type === "BUTLER_NOW") showButlerToast(msg.text, msg.by || "", msg);
    if (msg && msg.type === "PILL_SHOW") {
      try { sessionStorage.removeItem("dhriti_pill_hide_tab"); } catch (_) {}
      refresh();
    }
    if (msg && msg.type === "PILL_HIDE") {
      pillSuppressed = true;
      if (host) { host.remove(); host = null; }
      root = null;
      document.querySelectorAll("#dhriti-focus-bar").forEach((n) => n.remove());
    }
    if (msg && msg.type === "FOCUS_PROMPT") {
      const o = msg.opts || {};
      if (o.backLabel === "Back") o.onClose = (why) => { if (why === "back") history.back(); };
      prompt(o);
    }
  });
  // What led to what: a real click on a link is better evidence than any model.
  addEventListener("click", clickSeen, true); addEventListener("auxclick", clickSeen, true);
  function clickSeen(e) {
    if (!e.isTrusted || e.button > 1) return;
    const go = /^(127\.0\.0\.1|localhost)$/.test(location.hostname) && e.composedPath().find((n) => n.dataset && n.dataset.dhritiGo);
    if (go) return goTo(go.dataset.dhritiGo, go);        // "Open the last page" on Your day
    const a = e.composedPath().find((n) => n.tagName === "A" && n.href);
    if (!a) return;
    try {
      const here = new URL(location.href), target = new URL(a.href, location.href);
      const host = here.hostname.toLowerCase();
      const searchPage = (
        ((/(^|\.)google\.[a-z.]+$/).test(host) && here.pathname === "/search") ||
        host === "bing.com" || host.endsWith(".bing.com") ||
        host === "duckduckgo.com" || host.endsWith(".duckduckgo.com") ||
        host === "search.brave.com" ||
        ((host === "youtube.com" || host.endsWith(".youtube.com")) && here.pathname === "/results")
      ) && ["q", "query", "search_query"].some((k) => !!here.searchParams.get(k));
      let destination = target.href;
      // Search engines wrap some result links in a same-host redirect.
      if (target.hostname === here.hostname) {
        const redirect = target.searchParams.get("q") || target.searchParams.get("url") || target.searchParams.get("uddg");
        if (redirect && /^https?:\/\//i.test(redirect)) destination = redirect;
      }
      const outgoing = /^https?:$/.test(target.protocol) && target.hostname !== here.hostname;
      const nextSearch = /[?&](q|query|v|search_query)=/.test(target.href);
      if ((searchPage && (outgoing || destination !== target.href)) || nextSearch) {
        send({ type: "TRAIL_CLICK", href: destination });
      }
    } catch (_) { /* malformed and non-web links are not trail evidence */ }
  }
  // Time: only while this page is in front, and someone is there (or a video plays).
  let secs = 0, seen = Date.now();
  for (const k of ["pointermove", "keydown", "wheel", "scroll"]) addEventListener(k, () => { seen = Date.now(); }, { capture: true, passive: true });
  const flush = () => { if (secs >= 5 && chrome.runtime && chrome.runtime.id) send({ type: "TRAIL_TIME", s: secs }); secs = 0; };
  setInterval(() => {
    if (document.hidden || !document.hasFocus()) return flush();
    if (Date.now() - seen < 180000 || [...document.querySelectorAll("video")].some((v) => !v.paused && !v.ended)) secs += 5;
    if (secs >= 20) flush();
  }, 5000);
  addEventListener("pagehide", flush);

  // the page just loaded: the worker may already be part-way through this search
  refresh().then(() => send({ type: "TRAIL_PULL" })).then((st) => { if (st && st.phase && Date.now() - st.at < 9000 && !(now && now.at >= st.at)) live(st); });
  // Self-healing sticky-note watchdog: if an SPA/page script removes or detaches the pill, put it right back.
  let healQueued = false;
  const keepAlive = () => {
    if (dead || isStopped || pillSuppressed || !(chrome.runtime && chrome.runtime.id)) return;
    if (!host || !document.documentElement.contains(host)) {
      if (healQueued) return;
      healQueued = true;
      setTimeout(() => {
        healQueued = false;
        if (!dead && !isStopped && !pillSuppressed && (!host || !document.documentElement.contains(host))) {
          try { ensure(); render(); } catch (_) {}
        }
      }, 150);
    }
  };
  try {
    const mo = new MutationObserver(() => keepAlive());
    mo.observe(document.documentElement, { childList: true });
  } catch (_) {}
  setInterval(keepAlive, 5000);
  // keep the pill honest: every 30 s while it shows an error, every minute otherwise,
  // and whenever the tab comes back into view (goals added elsewhere appear here too)
  setInterval(() => { if (!dead && !document.hidden && (!day || !day.ok)) refresh(); }, 30000);
  setInterval(() => { if (!dead && !document.hidden) { refresh(); checkButler(); } }, 60000);
  setTimeout(checkButler, 8000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  if (self.__dhriti && self.__dhriti.onChange) self.__dhriti.onChange(refresh);
})();
