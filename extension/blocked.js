// blocked.js — renders the quiet wall and the factual receipt for an intervention.
// The contract line remains hidden until the operator reveals it. When a
// rule redirects a page, the receipt names the check, reason, source,
// evidence, time (or its absence), and the relevant review or recovery path.
// It does not invent provenance or offer unrelated next steps.
//
// Wall principle: no unsolicited conversation. Accountability is not silence;
// the one report action records a possible mistake without silently changing
// a user-owned list or promise.

(function () {
  // Intervention receipt: which check acted, why, who/what made the decision, and when.
  const NAMES = {
    adult_intent:"Search-intent check", page_check:"Page check after arrival", image_blur:"Image-suitability check",
    block_list:"Your saved site list", word:"Your saved word list", sink:"Your timed-site list",
    image_search_block:"Image-search restriction", site_blocking:"Active daily plan", promise:"A promise you created",
    windows_policy:"Windows or browser policy"
  };
  const CHANGE = {
    image_search_block:"This follows your image-search restriction. Review its setting in Dhriti Settings; a pause may not lift a locked restriction.",
    block_list:"This address matches your saved site list. A report records a possible mistake; it does not silently remove the list entry. Review the list in Settings.",
    word:"This address matched a word in your saved block list. Review blocklist.txt and the related setting in Dhriti Settings.",
    sink:"You marked this site as a timed site. Review that entry under your timed-site settings.",
    site_blocking:"This follows the active daily plan. It ends when that plan's restriction window ends, or when you change or pause the plan.",
    promise:"This follows the promise you created. Its end time and the way you chose to reopen it are shown above.",
    page_check:"This came from a page check. A model-assisted judgement can be mistaken; use the report below to challenge it.",
    adult_intent:"This came from a search-intent check. A model-assisted judgement can be mistaken; use the report below to challenge it."
  };
  const LEADS = {
    adult_intent:"I have stopped this search because the search-intent check classified it as outside the boundary you enabled.",
    page_check:"I have held this page after a page check. I will show you the judgement and its source rather than leave the reason hidden.",
    image_blur:"I have softened this image while the image-suitability check is in effect.",
    block_list:"I have stopped this destination because it matches a site on your saved list.",
    word:"I have stopped this destination because its address contains a word on your saved list.",
    sink:"I have held this destination because you marked it as a timed site.",
    image_search_block:"I have stopped this image-search page under the image-search restriction you enabled.",
    site_blocking:"I have stopped this page because its domain is included in your active daily plan.",
    promise:"I am holding this site because you asked me to keep this promise.",
    windows_policy:"The browser or Windows policy refused this page. I detected that refusal; I did not create the policy."
  };
  function setText(id,value){const node=document.getElementById(id);if(node)node.textContent=value==null?"":String(value);}
  function explain(q,what,r){
    const ex=document.getElementById("explain"),parts=String(r||"").split(" · ");
    const f=q.get("f")||(/locked list/i.test(r)?"block_list":/image search/i.test(r)?"image_search_block":"");
    const src=q.get("src")||"",check=(parts[0]||NAMES[f]||"Rule source not identified").replace(/\s*\(switch:[^)]*\)/,"");
    const why=parts.slice(1).join(" · ")||(r||"The browser supplied no detailed reason.");
    const typed=q.get("q")||"",target=what||(f==="word"?"An address containing a listed word":"The requested page");
    setText("ex-title","I have held this page, Sir.");
    setText("ex-lead",LEADS[f]||"I have held this page, but the rule record does not identify the reason. I will not invent one.");
    setText("ex-what",target);setText("ex-check",NAMES[f]||check);setText("ex-why",why);
    let who="Decision source not identified. The record does not say whether Dhriti, the browser, Windows, or another policy made this decision.";
    if(src==="model")who="Dhriti's model-assisted judgement. This is an inference, not a certainty, and it can be wrong.";
    else if(src==="list")who="Your saved list and its enabled setting. I enforced the rule you configured.";
    else if(src==="promise")who="You created the promise; I am holding the boundary you chose.";
    else if(src==="sealed_plan")who="Your active daily plan, enforced by Dhriti's browser rule.";
    else if(src==="windows")who="Windows or the browser's administrator policy. I detected the refusal; I did not originate it.";
    else if(src)who="The record identifies source '"+src+"', but does not identify the actor responsible for the decision.";
    setText("ex-who",who);
    const facts=[];
    if(src)facts.push("Decision source: "+src);
    if(q.get("cid"))facts.push("Check reference: "+q.get("cid"));
    if(q.get("score"))facts.push("Model score supplied: "+q.get("score"));
    if(typed)facts.push("A search phrase was supplied and is concealed until you reveal it below.");
    if(what)facts.push("Destination identified as: "+what);
    if(!facts.length)facts.push("No source identifier, score, or check reference accompanied this record.");
    const evidence=document.getElementById("ex-evidence");evidence.replaceChildren();evidence.append(document.createTextNode(facts.join(" · ")));
    if(typed){const secret=document.createElement("span");secret.className="secret";secret.textContent=" Reveal search phrase";secret.setAttribute("role","button");secret.tabIndex=0;
      const toggle=()=>{secret.textContent=secret.textContent.includes("Reveal")?" "+typed:" Reveal search phrase";};
      secret.addEventListener("click",toggle);secret.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();toggle();}});evidence.append(secret);}
    const at=Number(q.get("at"));
    setText("ex-when",at>0?new Date(at).toLocaleString():"The blocking rule did not provide an action timestamp. This page is being shown now: "+new Date().toLocaleString());
    setText("ex-change",CHANGE[f]||(src==="model"?"This was a model-assisted judgement and may be mistaken. Report it below; the report will preserve the reason and source.":"I do not have enough information to promise a safe way to lift this rule. Review the relevant setting or record a mistaken intervention below."));
    const openable=src==="model"?(q.get("o")||(/^https?:/.test(q.get("u")||"")?q.get("u"):"")):"";
    const text=document.getElementById("ex-text"),send=document.getElementById("ex-send"),result=document.getElementById("ex-result");
    send.textContent=openable?"Report and open this page":"Record a mistaken block";
    text.addEventListener("input",()=>{send.disabled=text.value.trim().length<10;});
    send.addEventListener("click",()=>{send.disabled=true;chrome.runtime.sendMessage({type:"WALL_REPORT",why:text.value.trim().slice(0,600),f,r,cid:q.get("cid")||"",src,q:typed,open:openable},res=>{
      if(res&&res.open){location.replace(res.open);return;}
      if(!res||!res.ok){result.textContent="Not recorded: Dhriti's background service did not answer. Reconnect the extension and try again.";send.disabled=false;return;}
      result.textContent=src==="list"||["block_list","sink","word"].includes(f)?"Recorded for review. Your saved list has not been changed.":"Recorded for review in Dhriti's activity.";text.disabled=true;});});
    ex.hidden=false;
  }

  /** A promise the operator tied (dhriti/promises.py): their own words, since when, until when, and the way out they chose. */
  function promise(q, what) {
    const set = (id, t) => { document.getElementById(id).textContent = t; };
    const when = (t) => new Date(t * 1000).toLocaleString(undefined, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
    const text = document.getElementById("ex-text"), send = document.getElementById("ex-send"), out = document.getElementById("ex-result"), box = document.getElementById("ex-report");
    const show = (p) => {
      if (!p || !p.on || p.until * 1000 < Date.now() || p.open * 1000 > Date.now()) { if (/^https?:/.test(q.get("u") || "")) location.replace(q.get("u")); return; }
      set("ex-title", "I have kept the promise you made, Sir.");
      set("ex-lead", "You asked me to hold this site under your own promise. I am enforcing that promise, not making a new judgement about the page.");
      set("ex-what", what); set("ex-check", "A promise you created"); set("ex-who", "You created the promise; I am keeping the boundary you chose."); set("ex-why", (p.group_names && p.group_names.length ? p.group_names.join(", ") : "The sites in your promise") + " are included in it.");
      set("ex-evidence", `Your promise: “${p.text}”. Tied ${when(p.at)}.`);
      set("ex-when", `Tied ${when(p.at)}. Holds until ${when(p.until)}.`);
      set("ex-change", p.knot === "hold" ? "You tied it without a way out. It ends by itself." : p.opens_at ? `Asked to open. Opens at ${new Date(p.opens_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} for 30 minutes.`
        : p.knot === "wait" ? "Opens for 30 minutes, 20 minutes after you ask below." : "Opens for 30 minutes when you write why below.");
      box.hidden = p.knot === "hold" || !!p.opens_at;
      box.querySelector("label").textContent = "Why now?";
      send.textContent = p.knot === "wait" ? "Ask to open" : "Open for 30 minutes";
      document.getElementById("explain").hidden = false;
      const next = Math.min(p.until, p.opens_at || Infinity) * 1000 - Date.now();
      if (next < 6 * 3600000) setTimeout(() => chrome.runtime.sendMessage({ type: "PROMISE_SYNC" }, () => chrome.runtime.sendMessage({ type: "PROMISE_GET", id: q.get("pid") }, (r) => show(r && r.promise))), next + 1500);
    };
    text.addEventListener("input", () => { send.disabled = text.value.trim().length < 10; });
    send.addEventListener("click", () => { send.disabled = true; chrome.runtime.sendMessage({ type: "PROMISE_ASK", id: q.get("pid"), why: text.value.trim() }, (r) => { if (r && r.ok) show(r.promise); else { out.textContent = "Not opened: " + ((r && r.error) || "Dhriti did not answer") + "."; send.disabled = false; } }); });
    chrome.runtime.sendMessage({ type: "PROMISE_GET", id: q.get("pid") }, (r) => show(r && r.promise));
  }

  chrome.storage.local.get("cachedPolicy", (stored) => {
    const policy = stored.cachedPolicy || {};
    const line = document.getElementById("line");
    const count = document.getElementById("count");

    // the line content (revealed only via the dot)
    if (policy.contract_line) {
      line.textContent = policy.contract_line; // the user's own words
    } else if (policy.enforce) {
      line.textContent = "The window is open.";
    } else {
      line.textContent = "No day plan is running.";
    }

    // the count line: shown when the mirror is enabled and the count
    // is a fact. Not clickable. Not styled like a notification.
    if (policy.mirror_unopened_count !== null &&
        policy.mirror_unopened_count !== undefined) {
      count.textContent = policy.mirror_unopened_count +
        " saved item(s) are unopened.";
      count.hidden = false;
    }

    // §3.13: the emergency contacts (declared cold), small text,
    // only when a break is initiated during an active session.
    // A fact on the wall, not a notification.
    const contacts = document.getElementById("contacts");
    if (Array.isArray(policy.emergency_contacts) &&
        policy.emergency_contacts.length > 0) {
      contacts.textContent = "while you sit with this: " +
        policy.emergency_contacts
          .map((c) => c.label + " (" + c.contact + ")")
          .join(", ");
      contacts.hidden = false;
    }

    // Beta tester kit (OD-4): name the rule and the host. A fact, not a
    // link: the switch lives in the extension popup and on the Settings page.
    try {
      // Network rules put the page address last and unencoded: its own ?at= or &q= are not ours.
      const raw = location.search.startsWith("?u=") ? -1 : location.search.indexOf("&u=");
      const q = new URLSearchParams(raw < 0 ? location.search : location.search.slice(0, raw));
      if (raw >= 0) q.set("u", location.search.slice(raw + 3));
      const u = q.get("u") || "", r = q.get("r") || "";
      let what = u;
      try { what = new URL(u).hostname.replace(/^www\./, ""); } catch (_) {}
      if (u === "list") what = "";
      if (q.get("f") === "promise") promise(q, what); else explain(q, what, r);
    } catch (_) { explain(new URLSearchParams(location.search), "", "Explanation record unavailable · the browser did not supply the rule details."); }

    // reveal on the dot click; clicking again hides it again
    const dot = document.getElementById("reveal-dot");
    dot.addEventListener("click", () => { line.hidden = !line.hidden; });
  });
})();
