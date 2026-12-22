// timegate.js: "How many minutes?" for a timed site, then straight on to the page
// that was asked for. Everything it needs is in the extension, so it also works
// when Dhriti's background program is not running.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  // The address comes last and unencoded (network rule); its own parameters are not ours.
  const at = location.search.indexOf("u=");
  const target = at < 0 ? "" : location.search.slice(at + 2) + location.hash;
  const over = Number((location.search.slice(0, at).match(/[?&]over=(\d+)/) || [])[1] || 0);
  let site = "";
  const ask = (m) => new Promise((res) => chrome.runtime.sendMessage(m, (r) => { void chrome.runtime.lastError; res(r || { error: "the extension did not answer; reload this page" }); }));
  const go = () => location.replace(target);
  const fail = (e) => { $("msg").textContent = "Not opened: " + e + "."; };

  async function open(minutes) {
    const m = Math.round(Number(minutes));
    if (!(m >= 1 && m <= 600)) { $("msg").textContent = "Type a number from 1 to 600."; $("min").focus(); return; }
    const r = await ask({ type: "TIMED_OPEN", site, minutes: m });
    if (r.error) return fail(r.error);
    try { localStorage.setItem("last_minutes", String(m)); } catch (_) {}
    go();
  }
  $("form").addEventListener("submit", (e) => { e.preventDefault(); open($("min").value); });
  for (const m of [5, 15, 30, 60]) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = m + " min"; b.onclick = () => open(m);
    $("chips").append(b);
  }
  $("off").addEventListener("click", async () => {
    const r = await ask({ type: "TIMED_ASK", site, ask: false });
    if (r.error) return fail(r.error);
    go();
  });

  // Windows (Dhriti Guard) still refuses this site although it should ask or open freely.
  function held(row) {
    $("site").textContent = site; document.querySelector(".foot").hidden = true; $("chips").hidden = true;
    document.querySelector("label").hidden = true; $("min").hidden = true; $("min").required = false;
    const b = $("go"); b.type = "button";
    if (!row.waiting) {
      $("fact").textContent = "This site is allowed. Windows released it a moment ago and the browser needs a few seconds to notice.";
      b.textContent = "Open"; b.onclick = go; return;
    }
    $("fact").textContent = "Dhriti's lock in Windows still holds this site from before it was moved to the sites that ask for time.";
    b.textContent = "Release it";
    b.onclick = async () => {
      $("msg").textContent = "Windows asks for permission. Yes releases the site.";
      try {
        const r = await (await fetch("http://127.0.0.1:7311/api/tester/guard_install", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })).json();
        if (!r.ok) return fail(r.error || "the installer did not start");
      } catch (_) { return fail("Dhriti's background program is not running"); }
      const poll = setInterval(async () => {
        const st = await ask({ type: "TIMED_STATE", url: target }), now = (st.sites || []).find((s) => s.site === st.here);
        if (now && !now.waiting) { clearInterval(poll); location.reload(); }
      }, 3000);
    };
  }

  ask({ type: "TIMED_STATE", url: target }).then((st) => {
    if (st.error) return fail(st.error);
    const row = (st.sites || []).find((s) => s.site === st.here);
    if (!row) { $("site").textContent = "This site is not on the timed list"; $("form").hidden = true; $("off").hidden = true; return; }
    site = row.site;
    if (row.waiting || (/[?&]held=1&/.test(location.search.slice(0, at)) && !row.asking)) return held(row);
    if (!row.asking) {   // already open, switched off or paused: nothing to ask
      const k = "fwd " + target, seen = Number(sessionStorage.getItem(k) || 0);
      if (Date.now() - seen > 5000) { sessionStorage.setItem(k, String(Date.now())); return go(); }
    }
    $("site").textContent = site;
    $("fact").textContent = (over ? `Time is up (${over} min). ` : "") +
      (row.times_today ? `Today: ${row.minutes_today} min in ${row.times_today} visit${row.times_today === 1 ? "" : "s"}.` : "Not opened yet today.");
    $("off").textContent = `Stop asking for ${site}`;
    try { $("min").value = localStorage.getItem("last_minutes") || ""; } catch (_) {}
    $("min").focus(); $("min").select();
  });
})();
