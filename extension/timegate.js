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

  // ---- The browser refused this address because of a Windows rule (held=1) ----
  // An open browser rereads those rules only every 15 minutes or so, or when
  // "Reload policies" is pressed on its own rules page. So ask the browser itself:
  // a hidden frame to the site is refused in the same way, before anything is sent.
  const isHeld = /[?&]held=1&/.test(location.search.slice(0, at));
  const refused = () => new Promise(async (res) => {
    const me = await chrome.tabs.getCurrent();
    const f = document.createElement("iframe");
    f.hidden = true; f.setAttribute("sandbox", "");
    const end = (v) => { clearTimeout(timer); f.remove(); chrome.webNavigation.onErrorOccurred.removeListener(bad); chrome.webNavigation.onCommitted.removeListener(good); res(v); };
    const mine = (d) => d.tabId === me.id && d.frameId !== 0 && /^https?:/.test(d.url);
    const bad = (d) => { if (mine(d)) end(/ERR_BLOCKED_BY_ADMINISTRATOR/.test(d.error || "")); };
    const good = (d) => { if (mine(d)) end(false); };
    const timer = setTimeout(() => end(true), 6000);
    chrome.webNavigation.onErrorOccurred.addListener(bad);
    chrome.webNavigation.onCommitted.addListener(good);
    f.src = new URL("/favicon.ico", target).href;
    document.body.append(f);
  });
  function held(row) {
    $("site").textContent = site; document.querySelector(".foot").hidden = true; $("chips").hidden = true;
    document.querySelector("label").hidden = true; $("min").hidden = true; $("min").required = false;
    const b = $("go"); b.type = "button";
    if (/[?&]test=1&/.test(location.search.slice(0, at))) {
      $("fact").textContent = "Testing: Dhriti would only mark this page, and noted it. Its part in Windows still refuses the address, until that part is updated once. An open browser follows up to 15 minutes later.";
      b.textContent = "Update the Windows part";
      b.onclick = async () => {
        $("msg").textContent = "Windows asks for permission.";
        try {
          const r = await (await fetch("http://127.0.0.1:7311/api/tester/guard_install", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })).json();
          if (!r.ok) return fail(r.error || "the installer did not start");
        } catch (_) { return fail("Dhriti's background program is not running"); }
        b.textContent = "Try the page again"; b.onclick = go;
      };
      return;
    }
    if (row && row.waiting) {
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
      return;
    }
    $("fact").textContent = "Dhriti does not block this site. The browser still uses an older copy of the Windows rules, which it renews about every 15 minutes. This page goes on by itself once the site is allowed.";
    $("msg").classList.add("plain");
    $("msg").textContent = "To renew it now: open the browser's rules page and press \"Reload policies\" there.";
    b.textContent = "Open the rules page";
    b.onclick = () => chrome.tabs.create({ url: "chrome://policy" });
    (async function watch() {
      await new Promise((r) => setTimeout(r, 2000));
      if (await refused()) return watch();
      goOn(row);
    })();
  }
  // released: ask for the minutes if this site asks, otherwise straight to it
  const goOn = (row) => (row && row.asking ? location.replace(location.pathname + "?u=" + target) : go());

  ask({ type: "TIMED_STATE", url: target }).then((st) => {
    if (st.error) return fail(st.error);
    const row = (st.sites || []).find((s) => s.site === st.here);
    if (isHeld) {
      site = row ? row.site : new URL(target).hostname.replace(/^www\./, "");
      if ((row && row.waiting) || /[?&]test=1&/.test(location.search.slice(0, at))) return held(row);
      return refused().then((no) => (no ? held(row) : goOn(row)));
    }
    if (!row) { $("site").textContent = "This site is not on the timed list"; $("form").hidden = true; $("off").hidden = true; return; }
    site = row.site;
    if (row.waiting) return held(row);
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
