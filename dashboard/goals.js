/* The plan of today, goals, what was finished, life away from the screen. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, note, say, store } = window.Dhriti;
  const chip = (t, f, c = "chip") => el("button", { type: "button", className: c, textContent: t, onclick: f }), quiet = (t, f) => chip(t, f, "link");
  const mins = (s) => { const m = Math.round(s / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; }, many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
  const clock = (seconds) => { seconds = Math.max(0, Math.floor(seconds)); const h = String(Math.floor(seconds / 3600)).padStart(2, "0"), m = String(Math.floor(seconds % 3600 / 60)).padStart(2, "0"), s = String(seconds % 60).padStart(2, "0"); return h + ":" + m + ":" + s; };
  const pauseLabels = { owner_paused: "paused by you", device_locked: "paused while the device was locked", device_idle: "paused after five minutes of device idle", activity_heartbeat_lost: "paused because the activity check stopped", activity_heartbeat_invalid: "paused because the activity check was invalid", workday_end: "paused at workday end", workday_closed: "paused when you ended the workday", day_rollover: "paused at day rollover", switched_goal: "paused when another goal timer started", postponed: "paused when postponed", goal_completed: "completed", goal_removed: "paused when removed", dhriti_stopped: "paused because Dhrithi was stopped", activity_check_unavailable: "paused because idle status could not be checked" };
  function updateGoalClocks() {
    document.querySelectorAll(".goal-work-time[data-work-seconds]").forEach((node) => {
      const base = Number(node.dataset.workSeconds) || 0, started = Number(node.dataset.sessionStartedAt) || 0;
      const total = base + (started ? Math.max(0, Date.now() / 1000 - started) : 0);
      const reason = node.dataset.pauseReason || "";
      node.textContent = "Session time: " + clock(total) + (started ? " · timer running" : reason ? " · " + (pauseLabels[reason] || "paused") : base ? " · paused" : " · not started");
    });
  }
  setInterval(updateGoalClocks, 1000);
  const tell = (e) => { $("msg").textContent = say(e); $("msg").scrollIntoView({ block: "center" }); };
  let R = {}, D = {};
  const turn = (f) => async (...a) => { try { $("msg").textContent = ""; await f(...a); } catch (e) { tell(e); } };

  // ------------------------------------------------------------- the plan
  function row(t = {}) {
    const r = el("div", { className: "r" }, el("input", { value: t.label || "", maxLength: 300, placeholder: "What will be done", aria: { label: "What will be done" } }), el("input", { type: "number", min: 1, max: 1440, value: t.minutes || "", placeholder: "min", aria: { label: "Minutes" } }), quiet("Remove", () => r.remove()));
    r.t = t; r.firstChild.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); row().firstChild.focus(); } };
    const empty = [...$("rows").children].find((x) => t.label && !x.firstChild.value.trim()); if (empty) empty.replaceWith(r); else $("rows").append(r); return r;
  }
  function target(t) {
    const done = t.status === "done" || t.claimed, out = t.status === "dropped", tick = el("input", { type: "checkbox", checked: done, disabled: out || !!t.claimed, aria: { label: "Done: " + t.label }, onchange: turn(async () => { try { await post("/ritual/target/done", { target_id: t.id, done: tick.checked }); } catch (e) { tick.checked = !tick.checked; throw e; } await plan(); }) });
    const box = el("div", { className: "g" + (done || out ? " did" : "") }, tick, el("div", {}, el("h4", { textContent: t.label }), el("p", { className: "w", textContent: [t.minutes ? t.minutes + " min" : "", t.added_after_seal ? "added later" : "", out ? "dropped: " + (t.drop_reason || "") : ""].filter(Boolean).join(", ") })), t.url ? el("a", { className: "link", href: t.url, target: "_blank", rel: "noopener", textContent: "Open" }) : null);
    if (!done && !out) box.append(quiet("Drop", (e) => { e.target.hidden = true; const why = el("input", { placeholder: "Why? The review shows it.", maxLength: 200 }); box.append(el("form", { onsubmit: turn(async (ev) => { ev.preventDefault(); await post("/ritual/target/drop", { target_id: t.id, reason: why.value }); await plan(); }) }, why, el("button", { className: "chip", textContent: "Drop it" }), quiet("Keep it", plan))); why.focus(); }));
    return box;
  }
  async function plan() {
    R = await get("/ritual/state"); $("live").hidden = !R.sealed; $("write").hidden = R.sealed;
    if (R.sealed) {
      const on = R.targets.filter((t) => t.status !== "dropped"), n = on.filter((t) => t.status === "done" || t.claimed).length, w = R.if_then || {};
      $("sum").textContent = R.contract_line; $("livehint").textContent = `${n} of ${on.length} done.` + (w.expected_obstacle ? ` If ${w.expected_obstacle}, then ${w.if_then_response}. Back to work when ${w.return_condition}.` : "");
      $("targets").replaceChildren(...R.targets.map(target)); return;
    }
    $("sum").textContent = "No plan is written for today."; if (!$("rows").children.length) row();
    const open = ((R.yesterday || {}).targets || []).filter((t) => t.status !== "done" && t.status !== "dropped" && !t.claimed);
    $("carry").replaceChildren(...(open.length ? [el("p", { className: "hint", textContent: "Left from yesterday:" }), ...open.map((t) => el("div", { className: "g" }, el("div", { textContent: t.label }), chip("Take it along", (e) => { row({ ...t, source: "yesterday" }); e.target.disabled = true; })))] : []));
  }
  $("addrow").onclick = () => row().firstChild.focus(); $("line").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); $("rows").querySelector("input")?.focus(); } };
  $("fromlib").onclick = () => { $("lib").hidden = !$("lib").hidden; $("libq").focus(); };
  let wait = 0; $("libq").oninput = () => { clearTimeout(wait); wait = setTimeout(turn(async () => { const q = $("libq").value.trim(); if (q.length < 2) return $("libhits").replaceChildren(); const d = await get(`/api/vidura/browse?q=${encodeURIComponent(q)}&limit=6&sort=relevance`); $("libhits").replaceChildren(...(d.items.length ? d.items.map((x) => el("div", { className: "g" }, el("div", { textContent: x.title }), chip("Take it", (e) => { row({ label: x.title, url: x.url, source: "vidura", minutes: x.duration_s ? Math.max(1, Math.round(x.duration_s / 60)) : "" }); e.target.disabled = true; }))) : [el("p", { className: "hint", textContent: "Nothing saved has these words." })])); }), 220); };
  $("plan").onsubmit = turn(async (e) => {
    e.preventDefault(); const line = $("line").value.trim(); if (!line) { $("line").focus(); $("msg").textContent = "Write the sentence first."; return; }
    const targets = [...$("rows").children].map((r) => { const [l, m] = r.querySelectorAll("input"), n = parseInt(m.value, 10), t = { label: l.value.trim(), kind: r.t.kind || "" }; if (n > 0) t.minutes = n; if (r.t.url) t.url = r.t.url; if (r.t.source) t.source = r.t.source; return t; }).filter((t) => t.label), body = { contract_line: line, targets };
    for (const k of ["expected_obstacle", "if_then_response", "return_condition"]) if ($("p-" + k).value.trim()) body[k] = $("p-" + k).value.trim();
    $("seal").disabled = true; try { await post("/ritual/seal", body); note("The plan is sealed."); await plan(); scrollTo(0, 0); } finally { $("seal").disabled = false; }
  });
  $("more").onsubmit = turn(async (e) => { e.preventDefault(); const t = $("moretext").value.trim(); if (!t) return; await post("/ritual/target/add", { label: t }); $("moretext").value = ""; await plan(); });

  // ------------------------------------------------------------ the goals
  async function goals() {
    D = await get("/api/focus"); const again = async (p, b) => { await post("/api/focus/" + p, b); await goals(); };
    let screen = {};
    try { screen = await post("/api/screen/day", { day: "" }); } catch (_) { screen = {}; }
    const effortByGoal = new Map((screen.goals || []).map((g) => [g.id, g]));
    const workday = D.workday || {}, ws = (D.workday_status || {}).state || "not_configured";
    $("workday-start").value = workday.start || ""; $("workday-end").value = workday.end || "";
    const activeDays = new Set(workday.working_days || [0, 1, 2, 3, 4, 5, 6]);
    $("workday-days").querySelectorAll('input[type="checkbox"]').forEach((input) => { input.checked = activeDays.has(Number(input.value)); });
    const workdayMessage = ws === "active" ? `Work window active: ${workday.start}–${workday.end}, using this computer's local time.`
      : ws === "before" ? `Your work window begins at ${workday.start}.`
      : ws === "ended" ? `Your work window ended at ${workday.end}. Unfinished goals are still safe and will carry forward.`
      : ws === "closed" ? "You have ended and reviewed today's workday. Unfinished goals have been preserved."
      : ws === "non_working_day" ? "Today is not selected as a working day."
      : ws === "past" ? "This is a past day."
      : ws === "future" ? "This is a future day."
      : "No work window is configured. Dhrithi will not guess your workday end.";
    $("workday-status").textContent = workdayMessage;
    $("workday-close").disabled = ws === "closed";
    $("workday-reopen").hidden = ws !== "closed";
    const carried = D.carry_notice || [];
    const carriedById = new Map(carried.map((g) => [g.id, g]));
    // Never render the same goal twice (giant carried-forward banner + active goal card):
    // merge the carried-forward decision directly into that goal's single card below.
    const orphanCarried = carried.filter((g) => !(D.goals || []).some((a) => a.id === g.id));
    $("carry-forward").replaceChildren(...orphanCarried.map((g) => el("div", { className: "carry-card" },
      el("div", {}, el("strong", { textContent: "Carried forward from " + (g.carried_from || "an earlier day") }),
        el("p", { textContent: g.text }),
        el("p", { className: "w", textContent: "This goal remains active today unless you choose otherwise." })),
      chip("Continue today", turn(async () => { await post("/api/focus/acknowledge_carried", { id: g.id }); await goals(); note("Kept for today: " + g.text); })),
      quiet("Postpone", turn(async () => { await post("/api/focus/postpone", { id: g.id }); await goals(); note("Moved to Postponed: " + g.text); })),
      quiet("Drop", turn(async () => { await again("remove", { id: g.id }); note("Dropped: " + g.text); })))));
    $("goals").replaceChildren(...(D.goals.length ? D.goals.map((g) => {
      const tracked = effortByGoal.get(g.id);
      const breakdown = tracked ? [
        ["try", "practising"],
        ["read", "studying"],
        ["join", "asking/talking"],
        ["hand", "delegated to AI"],
        ["know", "audience"],
        ["unclear", "unclear"],
      ].filter(([k]) => Number(tracked[k] || 0) >= 30).map(([k, lbl]) => `${mins(Number(tracked[k]))} ${lbl}`) : [];
      const seconds = tracked ? Number(tracked.try || 0) + Number(tracked.read || 0) : 0;
      const sinceLbl = (g.since && g.since !== D.date) ? `Since ${g.since}: ` : "";
      const effort = !screen.ok ? "Tracked effort unavailable right now" : breakdown.length
        ? `Tracked activity: ${sinceLbl}${breakdown.join(" · ")} (not a stopwatch)`
        : seconds > 0
        ? `Tracked activity: ${sinceLbl}${mins(seconds)} (goal-linked practice or study; not a stopwatch)`
        : "No goal-linked activity recorded yet";
      const carry = carriedById.get(g.id);
      const timer = el("p", { className: "goal-work-time", textContent: "" });
      timer.dataset.workSeconds = String(g.work_seconds || 0);
      timer.dataset.sessionStartedAt = g.session_started_at ? String(g.session_started_at) : "";
      timer.dataset.pauseReason = g.session_pause_reason || "";
      const card = el("div", { className: "g" }, el("div", {}, el("h4", { textContent: g.text }),
        el("p", { className: "w", textContent: (carry ? `Carried forward from ${carry.carried_from || "an earlier day"}` : g.source === "carried" ? "Carried forward" : g.source === "resumed" ? "Resumed from postponed work" : "Active goal") +
          (Number.isFinite(g.elapsed_total_hours) ? ` · Open ${Math.floor(g.elapsed_total_hours / 24)}d ${g.elapsed_total_hours % 24}h elapsed` : "") + " · " + effort }),
        timer),
        carry ? chip("Keep for today", turn(async () => { await post("/api/focus/acknowledge_carried", { id: g.id }); await goals(); note("Kept for today: " + g.text); })) : null,
        chip(g.session_running ? "Pause work timer" : "Start work timer", turn(async () => {
          await post(g.session_running ? "/api/focus/session/pause" : "/api/focus/session/start", { id: g.id });
          await goals(); note(g.session_running ? "Work timer paused." : "Work timer started for: " + g.text);
        })),
        chip("Done", turn(async () => { await again("done", { id: g.id }); note("Finished: " + g.text, () => again("undone", { id: g.id })); })),
        quiet("Postpone", turn(async () => { await post("/api/focus/postpone", { id: g.id }); await goals(); note("Moved to Postponed: " + g.text); })),
        quiet("Not doing this", turn(async () => { await again("remove", { id: g.id }); note("Taken off the list.", () => again("add", { text: g.text })); })));
      return card;
    }) : [el("p", { className: "hint" }, "No goal is open. You can work without a goal, write one, or choose something from Postponed.")]));
    updateGoalClocks();
    const postponed = D.postponed || [];
    $("postponed").replaceChildren(...(postponed.length ? postponed.map((g) => {
      const date = el("input", { type: "date", value: g.resume_on || "", aria: { label: "Planned resume date for " + g.text } });
      return el("div", { className: "g postponed-item" },
        el("div", {}, el("h4", { textContent: g.text }),
          el("p", { className: "w", textContent: ["Postponed " + (g.postponed_days === 0 ? "today" : g.postponed_days + " day(s) ago"),
            g.resume_on ? "Planned for " + g.resume_on : "No date set",
            g.postponed_reason ? "Reason: " + g.postponed_reason : "",
            Number.isFinite(g.elapsed_total_hours) ? `Open ${Math.floor(g.elapsed_total_hours / 24)}d ${g.elapsed_total_hours % 24}h elapsed` : "",
            g.work_seconds ? "Tracked session " + mins(g.work_seconds) : ""].filter(Boolean).join(" · ") })),
        el("div", { className: "postponed-schedule" }, date,
          chip("Save date", turn(async () => { await post("/api/focus/schedule_postponed", { id: g.id, resume_on: date.value }); await goals(); note(date.value ? "Resume date saved." : "Resume date cleared."); }))),
        chip("Add to today", turn(async () => { await post("/api/focus/resume_postponed", { id: g.id }); await goals(); note("Added to today's active goals: " + g.text); })),
        quiet("Drop", turn(async () => { await post("/api/focus/drop_postponed", { id: g.id }); await goals(); note("Dropped: " + g.text); })),
        quiet("Delete now", turn(async () => { if (!confirm("Delete this postponed goal from the current goal store? Any historical backup copies follow the backup-retention policy.")) return; await post("/api/focus/delete_postponed", { id: g.id }); await goals(); note("Deleted postponed goal from the current goal store."); })));
    }) : [el("p", { className: "hint" }, "Nothing is postponed.")]));
    const archived = D.archived || [], archiveNotice = D.archive_notice || {};
    $("archive-sec").hidden = !archived.length;
    $("archive-status").textContent = archiveNotice.date === D.date && archiveNotice.count
      ? `${archiveNotice.count} completed goal(s) moved to the archive after 30 days. Their records have been kept.` : "";
    $("archive").replaceChildren(...archived.map((g) => el("div", { className: "g" },
      el("div", {}, el("h4", { textContent: g.text }),
        el("p", { className: "w", textContent: "Completed " + new Date((g.at || 0) * 1000).toLocaleDateString() +
          " · Archived after 30 days · History retained" })),
      quiet("Delete history now", turn(async () => {
        if (!confirm("Permanently delete this completed goal's history from the current Dhrithi store? This does not promise removal from older backups or exported copies.")) return;
        await post("/api/focus/delete_history", { id: g.id }); await goals();
        note("Completed goal history deleted from the current Dhrithi store.");
      })))));
    const s = screen, f = s.finished || []; $("finsec").hidden = !f.length;
    $("fin").replaceChildren(...f.map((g) => el("div", { className: "g" }, el("div", {}, el("h4", { textContent: g.text }), el("p", { textContent: [g.covered && g.covered.length ? "Covered: " + g.covered.join(", ") : "", g.note].filter(Boolean).join(". ") }), el("p", { className: "w", textContent: [g.try + g.read >= 60 ? mins(g.try + g.read) : "", g.work_seconds ? "Session " + mins(g.work_seconds) : "", g.days ? many(g.days, "day") : ""].filter(Boolean).join(", ") })), quiet("Open it again", turn(() => again("undone", { id: g.id }))))));
    weeks(D.matters || { goals: [], weeks: [] });
    commitments();
  }
  async function commitments() {               // upcoming matters & prep areas (dhriti/commitments.py)
    let r; try { r = await get("/api/commitments"); } catch (_) { return; }
    const list = (r && r.commitments) || [];
    const act = (b, msg) => turn(async () => { await post("/api/commitments", b); if (msg) note(msg); await commitments(); });
    $("commits").replaceChildren(...(list.length ? list.map((c) => el("div", { className: "g" },
      el("div", {},
        el("h4", { textContent: `${c.title} · ${c.day} (${c.days} day${c.days === 1 ? "" : "s"} left, ${c.level})` }),
        el("p", { className: "w", textContent: `${c.authority}${c.source ? " — " + c.source : ""}` }),
        ...(c.areas || []).map((a) => el("p", { className: "w" },
          el("span", { textContent: `${a.done ? "Done: " : ""}${a.label} — ${Math.round(a.minutes)} min across ${many(a.days_on, "day")}${a.later ? `, later ${a.later}x` : ""} ` }),
          !a.done && a.id ? quiet("Done", act({ action: "done", id: c.id, area_id: a.id }, `Marked done: ${a.label}`)) : ""))),
      c.authority !== "promised" ? chip("Keep", act({ action: "keep", id: c.id }, "Kept as promised.")) : "",
      quiet("Edit", () => {
        const nt = prompt("Edit commitment title:", c.title);
        if (nt === null) return;
        const nd = prompt("Edit date (YYYY-MM-DD):", c.day);
        if (nd === null) return;
        act({ action: "edit", id: c.id, title: nt.trim(), day: nd.trim() }, `Updated: ${nt.trim()}`)();
      }),
      quiet("Lift", act({ action: "lift", id: c.id }, `Removed: ${c.title}`))))
      : [el("p", { className: "hint" }, "Nothing upcoming added yet. Add a deadline or promise above so Dhriti keeps it in mind when judging drift. ", el("a", { className: "link", href: "/guide#how-to", textContent: "How Commitments work" }))]));
  }
  $("cadd").onsubmit = turn(async (e) => {
    e.preventDefault();
    const title = $("ctitle").value.trim(), day = $("cday").value.trim();
    if (!title || !day) { $("msg").textContent = "Enter both a title and a date."; return; }
    const requirements = $("careas").value.split(",").map((x) => x.trim()).filter(Boolean)
      .map((label) => ({ label, topics: label.toLowerCase().split(/\s+/).filter((w) => w.length >= 2), importance: "normal" }));
    await post("/api/commitments", { action: "add", title, day, requirements, authority: "promised" });
    $("ctitle").value = ""; $("cday").value = ""; $("careas").value = "";
    note(`Added: ${title}`);
    await commitments();
  });
  function weeks(m) {                        // what the days held, week by week (dhriti/matters.py)
    const ws = m.weeks || [], gs = m.goals || [], box = $("weeks");
    $("wsec").hidden = !gs.length;
    if (!gs.length) return;
    box.replaceChildren(...gs.map((g) => el("div", { className: "g" }, el("div", {}, el("h4", { textContent: g.text }),
      el("p", { className: "w", textContent: g.near.length ? `${g.hours} h over ${many(ws.length, "week")}, nearest to it: ${g.near.map((p) => p.name + " (" + p.said + ")").join(", ")}` : "Nothing near it in these weeks." })),
      g.near.length ? el("table", {}, el("tr", {}, el("th", { textContent: "Piece" }), ...ws.map((w) => el("th", { textContent: w }))), ...g.near.map((p) => el("tr", {}, el("td", { textContent: `${p.name} (${p.hours} h)` }), ...ws.map((w) => el("td", { textContent: p.weeks[w] ? p.weeks[w] + " h" : "—" }))))) : "")));
  }
  $("add").onsubmit = turn(async (e) => {
    e.preventDefault(); const t = $("new").value.trim(); if (!t) return;
    const similar = await post("/api/focus/similar", { text: t });
    const match = (similar.matches || [])[0];
    if (match && match.status === "postponed") {
      const resume = confirm(`I found a similar goal in Postponed: “${match.text}”. Would you like me to resume that one for today? Choose Cancel to create a separate goal instead.`);
      if (resume) {
        await post("/api/focus/resume_postponed", { id: match.id });
        $("new").value = ""; await goals(); note("Resumed the existing goal: " + match.text); return;
      }
    } else if (match && match.status === "active" && match.score >= 0.88) {
      const separate = confirm(`This looks very similar to an active goal: “${match.text}”. Create another separate goal anyway?`);
      if (!separate) return;
    } else if (match) {
      if (!confirm(`I found a possibly related ${match.status} goal: “${match.text}”. Create this as a separate goal?`)) return;
    }
    await post("/api/focus/add", { text: t, source: "page" }); $("new").value = ""; await goals();
  });
  $("workday-form").onsubmit = turn(async (e) => {
    e.preventDefault();
    const working_days = [...$("workday-days").querySelectorAll('input[type="checkbox"]:checked')].map((input) => Number(input.value));
    await post("/api/focus/workday", { start: $("workday-start").value, end: $("workday-end").value, working_days });
    await goals(); note("Work window saved. It uses this computer's local time.");
  });
  $("workday-clear").onclick = turn(async () => {
    $("workday-start").value = ""; $("workday-end").value = "";
    const working_days = [...$("workday-days").querySelectorAll('input[type="checkbox"]:checked')].map((input) => Number(input.value));
    await post("/api/focus/workday", { start: "", end: "", working_days: working_days.length ? working_days : [0, 1, 2, 3, 4, 5, 6] });
    await goals(); note("Automatic workday timing is now disabled.");
  });
  $("workday-close").onclick = turn(async () => {
    if (!confirm("End and review today's workday? Unfinished active goals will be preserved and carried forward to the next day. Postponed goals and parked thoughts will remain separate.")) return;
    await post("/api/focus/end_workday", {});
    await goals(); note("Workday ended. Unfinished goals were preserved; nothing was deleted.");
  });
  $("workday-reopen").onclick = turn(async () => {
    await post("/api/focus/reopen_workday", {});
    await goals(); note("Today's workday is open again.");
  });
  window.addEventListener("dhriti-goals", turn(goals)); window.Dhriti.onChange(["goals"], turn(goals)); window.Dhriti.onChange(["plan"], turn(plan));
  window.addEventListener("focus", turn(goals));
  document.addEventListener("visibilitychange", () => { if (!document.hidden) turn(goals)(); });

  // --------------------------------------------- away from the screen
  async function life() {
    const d = await get("/life/list"), on = (d.items || []).filter((x) => !x.retired_at);
    $("life").replaceChildren(...on.map((x) => el("div", { className: "g" },
      el("div", {}, el("h4", { textContent: x.label })),
      chip("Done today", turn(async (e) => { await post("/life/log", { id: x.id }); e.target.textContent = "Written down"; e.target.disabled = true; })),
      quiet("Remove", turn(async () => { await post("/life/retire", { id: x.id }); note(`Removed: ${x.label}`); await life(); })))));
  }
  $("lifeadd").onsubmit = turn(async (e) => { e.preventDefault(); const t = $("lifenew").value.trim(); if (!t) return; await post("/life/declare", { label: t, kind: $("lifekind").value }); $("lifenew").value = ""; await life(); });
  // things the old dashboard kept only inside the browser are taken over once, and only removed there when they arrived
  async function takeOver() {
    for (const x of store("dhriti_life_alts") || []) if (x && (x.label || x.text)) await post("/life/declare", { label: x.label || x.text, kind: x.kind || x.category || "other" }).catch((e) => { if (e.status !== 400) throw e; /* it is there already */ }); if (store("dhriti_life_alts")) store("dhriti_life_alts", null);
  }
  // ------------------------------------------------ performer balance target
  async function balance() {
    let r; try { r = await get("/api/goals/balance"); } catch (_) { return; }
    const b = r && r.balance; if (!b) return;
    const scopeName = { day: "today's override", week: "this week's override", default: "everyday default" }[b.source] || b.source;
    const parts = [];
    parts.push(b.enabled ? `Active: at least ${b.min_performer_pct}% Performer / at most ${b.max_other_pct}% Audience & AI (${scopeName}).` : "Not enabled yet — pick a percentage and press Save.");
    if (b.total_min >= 1) parts.push(`So far today: ${b.performer_pct}% Performer (${b.performer_min} min), ${b.other_pct}% Audience & AI (${b.other_min} min: ${b.delegated_min || 0} delegated, ${b.asking_min || 0} asking, ${b.audience_min || 0} watching).`);
    if (b.status === "resting") parts.push("Intentional rest mode is ON — balance nudges are quiet while tracking continues.");
    else if (b.status === "warming_up") parts.push(`Quiet warmup: first remark after ${b.min_minutes} min tracked.`);
    else if (b.intervene_message) parts.push(b.intervene_message);
    if (b.offline_min > 0) parts.push(`Includes ${b.offline_min} min offline study.`);
    $("bal-status").textContent = parts.join(" ");
    const curScope = $("bal-scope").value;
    const canClear = (curScope === "day" && b.has_day_override) || (curScope === "week" && b.has_week_override) || (curScope === "default" && b.default && b.default.enabled);
    $("bal-clear").hidden = !canClear;
    $("bal-clear").textContent = curScope === "default" ? "Turn off default" : `Clear ${curScope} override`;
    const offBtn = $("bal-offline-btn");
    if (offBtn) {
      offBtn.textContent = b.offline_active ? `Stop offline (${b.offline_active.subject})` : "I am studying offline";
      offBtn.setAttribute("aria-pressed", String(!!b.offline_active));
      offBtn.dataset.active = b.offline_active ? "1" : "";
    }
    const restBtn = $("bal-rest-btn");
    if (restBtn) {
      restBtn.setAttribute("aria-pressed", String(!!b.rest_mode));
      restBtn.textContent = b.rest_mode ? "End intentional rest" : "Intentional rest";
      restBtn.dataset.resting = b.rest_mode ? "1" : "";
    }
    const prof = $("bal-profile");
    if (prof && b.profile) prof.value = b.profile;
    const wk = $("bal-weekly");
    if (wk && b.weekly && b.weekly.total_min >= 1) {
      wk.textContent = `Weighted 7-day balance: ${b.weekly.performer_pct}% Performer (${b.weekly.performer_min} min) / ${b.weekly.other_pct}% Audience & AI (${b.weekly.other_min} min) across ${many(b.weekly.days_with_data, "day")}.`;
    } else if (wk) wk.textContent = "";
  }
  $("bal-offline-btn").onclick = turn(async () => {
    const active = $("bal-offline-btn").dataset.active === "1";
    await post("/api/goals/balance", active ? { action: "offline_stop" } : { action: "offline_start", subject: $("bal-offline-sub").value.trim() || "Offline study" });
    note(active ? "Offline study saved to Performer." : "Offline study timer started.");
    if (!active) $("bal-offline-sub").value = "";
    await balance();
  });
  $("bal-rest-btn").onclick = turn(async () => {
    const resting = $("bal-rest-btn").dataset.resting === "1";
    await post("/api/goals/balance", { action: "rest", resting: !resting });
    note(!resting ? "Intentional rest on — nudges paused." : "Rest mode ended.");
    await balance();
  });
  $("bal-profile").onchange = turn(async (e) => {
    await post("/api/goals/balance", { action: "profile", profile: e.target.value });
    note(`Stage profile set to ${e.target.value} (past days unchanged).`);
    await balance();
  });
  $("bal-pct").addEventListener("input", () => {
    const v = Math.max(10, Math.min(95, Math.round(Number($("bal-pct").value) || 60)));
    $("bal-other-hint").textContent = `max ${100 - v}% Audience & AI`;
  });
  $("bal-scope").addEventListener("change", balance);
  $("bal-form").onsubmit = turn(async (e) => {
    e.preventDefault();
    const scope = $("bal-scope").value;
    const pct = Math.max(10, Math.min(95, Math.round(Number($("bal-pct").value) || 60)));
    await post("/api/goals/balance", { action: "set", scope, min_performer_pct: pct, enabled: true });
    note(`Saved ${pct}% performer target (${scope}).`);
    await balance();
  });
  $("bal-clear").onclick = turn(async () => {
    const scope = $("bal-scope").value;
    await post("/api/goals/balance", { action: "clear", scope });
    note(scope === "default" ? "Performer target turned off." : `Cleared ${scope} override.`);
    await balance();
  });

  turn(plan)(); turn(goals)(); balance(); takeOver().catch(() => {}).then(turn(life));
})();
