/*
 * youtube_chain.js: YouTube watch time against today's focus
 * (tester switch youtube_rabbit_hole).
 *
 * Every 30 s of actual playback (video playing, tab visible) the title and
 * channel are judged against today's focus goals (local model; borderline
 * titles go to the LLM once, cached). Off-focus seconds add up for the day.
 *  - watch: the pill shows off-focus minutes / limit, this video's verdict,
 *    and the recommendation chain.
 *  - on: when off-focus minutes since the last grant reach the limit
 *    (tester page, default 15), the video pauses behind the focus prompt:
 *    add it as a goal, take minutes (logged), or go back.
 * A video inside a playlist you marked as focus always counts as on focus.
 */
(() => {
  "use strict";
  if (window.__dhritiYtChain) return;
  window.__dhritiYtChain = true;
  const D = self.__dhriti;
  const level = () => (D ? D.level("youtube_rabbit_hole") : Promise.resolve("watch"));
  let goalSnapshot = { at: 0, active: false };
  async function hasActiveGoal() {
    if (Date.now() - goalSnapshot.at < 10000) return goalSnapshot.active;
    const snapshot = await call("/api/focus/get", {});
    if (snapshot && snapshot.ok) {
      goalSnapshot = { at: Date.now(), active: Array.isArray(snapshot.goals) && snapshot.goals.length > 0 };
    }
    return goalSnapshot.active && Date.now() - goalSnapshot.at < 60000;
  }
  const call = (path, body) => new Promise((res) => {
    try { chrome.runtime.sendMessage({ type: "DAEMON_CALL", path, body }, (r) => res(r || { ok: false })); }
    catch (_) { res({ ok: false }); }
  });

  const params = () => new URL(location.href).searchParams;
  const isMusic = () => /(^|\.)music\.youtube\.com$/i.test(location.hostname);
  const vid = () => {
    const u = new URL(location.href);
    if (u.pathname === "/watch") return u.searchParams.get("v");
    const m = /^\/shorts\/([\w-]{6,})/.exec(u.pathname);
    if (m) return m[1];
    if (isMusic()) {
      const v = document.querySelector("video");
      if (v && !v.paused && !v.ended) {
        const mt = document.querySelector("ytmusic-player-bar .title");
        const title = mt ? mt.textContent.trim() : "";
        if (title) return "ytm:" + title.slice(0, 80);
      }
    }
    return null;
  };
  const meta = () => {
    if (isMusic()) {
      const mt = document.querySelector("ytmusic-player-bar .title");
      const mc = document.querySelector("ytmusic-player-bar .byline a, ytmusic-player-bar .byline");
      const title = (mt && mt.textContent.trim()) || document.title.replace(/ - YouTube Music$/, "").replace(/^\(\d+\)\s*/, "").trim();
      return { title, channel: mc ? mc.textContent.trim().split("•")[0].trim() : "" };
    }
    const t = document.querySelector("h1.ytd-watch-metadata, ytd-reel-video-renderer[is-active] h2, h1.title");
    const c = document.querySelector("ytd-watch-metadata ytd-channel-name a, #owner #channel-name a, ytd-reel-video-renderer[is-active] ytd-channel-name a");
    const title = (t && t.textContent.trim()) || document.title.replace(/ - YouTube$/, "").replace(/^\(\d+\)\s*/, "").trim();
    return { title, channel: c ? c.textContent.trim() : "" };
  };

  // chain of videos reached from recommendations (kept for the readout)
  let chain = Number(sessionStorage.getItem("dhriti_yt_chain") || 0);
  let prevPath = location.pathname, lastId = null;
  window.addEventListener("yt-navigate-finish", () => {
    const id = vid();
    if (id && id !== lastId) {
      chain = /^\/(watch|shorts)/.test(prevPath) ? chain + 1 : 0;
      sessionStorage.setItem("dhriti_yt_chain", String(chain));
      lastId = id; current = null;
    }
    if (location.pathname === "/results") { chain = 0; sessionStorage.setItem("dhriti_yt_chain", "0"); }
    prevPath = location.pathname;
    paint();
  });

  // ---------------------------------------------------------------- pill
  let pill = null, current = null, last = null;
  async function paint() {
    const lv = await level();
    if (lv === "off") { if (pill) pill.remove(); pill = null; return; }
    if (!pill || !document.documentElement.contains(pill)) {
      document.querySelectorAll("[data-dhriti-yt-pill]").forEach((n) => n.remove());
      pill = document.createElement("div");
      pill.setAttribute("data-dhriti-yt-pill", "1");
      pill.attachShadow({ mode: "open" }).innerHTML = `<style>
        :host{all:initial;position:fixed;left:14px;bottom:14px;z-index:2147483000;font:12px/1.35 system-ui,sans-serif}
        .p{background:rgba(14,16,28,.92);color:#e6e8f2;border:1px solid rgba(139,120,246,.45);border-radius:12px;padding:6px 12px;max-width:420px}
        .off{color:#fca5a5}.on{color:#6ee7b7}.uns{color:#fcd34d}
        button{font:inherit;font-size:11px;margin-left:6px;background:transparent;color:#c4b5fd;border:1px solid rgba(139,120,246,.5);border-radius:999px;padding:1px 8px;cursor:pointer}</style>
        <div class="p"><span class="t">YouTube vs focus: waiting for playback</span><button class="pl" hidden>Count this playlist as focus</button></div>`;
      pill.shadowRoot.querySelector(".pl").onclick = async (e) => {
        const r = await call("/api/focus/playlist", { list_id: params().get("list"), title: document.title, source: "youtube" });
        e.target.textContent = r.ok ? "Playlist counts as focus" : "Failed";
        e.target.disabled = true;
      };
      document.documentElement.appendChild(pill);
    }
    pill.shadowRoot.querySelector(".pl").hidden = !params().get("list");
    const el = pill.shadowRoot.querySelector(".t");
    if (!last) return;
    if (!(chrome.runtime && chrome.runtime.id)) { el.remove(); return; }
    if (!last.ok) { el.textContent = "YouTube vs focus: " + (last.error || "daemon not reachable"); return; }
    if (last.verdict === "no_focus") { el.innerHTML = '<span class="uns">No focus goals today: watch time is not judged.</span>'; return; }
    const tr = last.tracker || {};
    const cls = { on: "on", off: "off" }[current && current.verdict] || "uns";
    el.innerHTML = `This video: <span class="${cls}">${current ? current.verdict : "…"}</span>${current && current.by ? " (" + current.by + ")" : ""}` +
      ` · off-focus today <b class="${tr.off_since_grant_min >= tr.limit_min ? "off" : ""}">${tr.off_min || 0}</b> min` +
      ` (limit ${tr.limit_min} since last grant: ${tr.off_since_grant_min || 0}) · on-focus ${tr.on_min || 0} min · chain ${chain}`;
  }

  // ---------------------------------------------------------------- tick
  const TICK = 20;
  let played = 0, lastT = null, prompted = false, trailed = { vid: "", id: "" };
  setInterval(async () => {
    const v = document.querySelector("video");
    const id = vid();
    if (!v || !id || v.paused || v.ended || document.hidden) { lastT = null; return; }
    const ct = v.currentTime;
    if (lastT != null && ct > lastT) played += Math.min(5, ct - lastT);
    lastT = ct;
    if (played < TICK) return;
    const secs = Math.round(played); played = 0;
    const configuredLevel = await level();
    const goalAutoPrompt = configuredLevel === "watch" && await hasActiveGoal();
    const lv = goalAutoPrompt ? "on" : configuredLevel;
    const isPrivate = !!chrome.extension.inIncognitoContext;
    const m = meta(), F = window.__dhritiFocus, place = isMusic() ? "YouTube Music" : "YouTube video";
    const watching = !!F && !!D && await D.level("checklist_overlay") !== "off" && await D.level("springboard") !== "off";
    if (lv === "off" && !watching) return;
    if (id !== trailed.vid && watching) {   // one trail entry per video
      trailed = { vid: id, id: "" };
      F.live({ phase: "reading", place, query: m.title });
      const a = await call("/api/focus/trail_add", { text: m.title, surface: "youtube", place, key: id, private: isPrivate });
      trailed.id = a.entry ? a.entry.id : "";
      F.live(!a.ok ? { phase: "done", place, error: a.error || "no reply" } : a.hidden ? { phase: "done", place, hidden: true } : { phase: "checking", place, query: m.title, trail: a });
    }
    const entry = trailed.id; trailed.id = "";   // the first judgement marks it
    if (lv === "off") {      // the minutes are not judged now, only where the video came from
      if (entry) F.live({ phase: "done", place, query: m.title, trail: await call("/api/focus/trail_none", { id: entry, private: isPrivate }) });
      return;
    }
    last = await call("/api/focus/judge", { text: m.title + (m.channel ? " — channel: " + m.channel : ""), title: m.title,
      kind: "youtube", surface: "youtube", seconds: secs, list_id: params().get("list") || "", trail_id: entry, private: isPrivate });
    if (entry && F) F.live(last.ok ? { phase: "done", place, query: m.title, trail: last.trail, quiet: last.action === "remind" || last.granted } : { phase: "done", place, error: last.error || "no reply" });
    if (last && last.ok) current = { verdict: last.verdict, by: last.by };
    paint();
    if (lv === "on" && last && last.action === "remind" && !prompted) {
      prompted = true;
      if (!goalAutoPrompt) v.pause();   // an explicit "on" setting keeps its chosen hold; goal auto-watch never pauses
      if (F) F.prompt({
        mode: goalAutoPrompt ? "banner" : "cover",
        surface: "youtube",
        title: goalAutoPrompt ? "A quiet word, Sir." : "I have paused this video, Sir.",
        why: `I assessed “${m.title}” as ${last.verdict} against your active goal or viewing limit. My check: ${last.why}. ${goalAutoPrompt ? "This is a reminder only; I have not paused playback because this prompt comes from goal-aware Watch." : `I paused playback because your YouTube setting is On and the viewing limit (${last.tracker.limit_min} minutes) was reached.`}`,
        suggest: m.title.slice(0, 80), onFocusHash: last.text_sha256, grantMinutes: 10,
        backLabel: goalAutoPrompt ? "Dismiss" : "Back",
        onClose: (why) => { prompted = false; if (!goalAutoPrompt && why === "back") history.back(); }
      });
    }
  }, 1000);

  paint();
  if (D && D.onChange) D.onChange(paint);
})();
