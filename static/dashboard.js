// Owner dashboard: KPIs, call log with transcripts, appointments.
(() => {
  const $ = (id) => document.getElementById(id);
  const LANG = { "en-IN": "English", "hi-IN": "Hindi", "te-IN": "Telugu" };
  const OUTCOME_CLASS = { booked: "ok", token: "ok", cancelled: "warn", transferred: "warn", failed: "bad", info: "", "in progress": "" };
  const PERIOD = { "1": "Today", "7": "Last 7 days", "30": "Last 30 days" };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = (path, opts) => fetch(path, opts).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });

  const phone = (p) => (window.VD ? VD.phone(p) : p || "");
  const when = (iso) => (window.VD ? VD.when(iso) : new Date(iso).toLocaleString());
  // The four numbers an owner asks about first, large; the rest on one quiet line below.
  const stat = (label, value, note) => `<div class="stat"><div class="stat-value">${esc(value)}</div>` +
    `<div class="stat-label">${esc(label)}</div>${note ? `<div class="stat-note">${esc(note)}</div>` : ""}</div>`;

  async function loadStats() {
    const s = await api(`/api/stats?days=${$("range").value}`);
    loadResponseTime(s);
    const langs = Object.entries(s.by_language).map(([k, v]) => `${LANG[k] || k} ${v}`).join(", ") || "–";
    const period = PERIOD[$("range").value] || "";
    $("period").textContent = `${period} · since ${new Date(s.since).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}` +
      (s.failed_calls ? ` · ${s.failed_calls} failed connection${s.failed_calls > 1 ? "s" : ""} not counted` : "");
    const tokens = s.opd_tokens ?? 0;
    $("kpis").innerHTML = `<div class="stat-row">` +
      stat("Calls answered", s.total_calls) +
      stat("Booked by the receptionist", s.booked + tokens, `${s.booked} appointments, ${tokens} OPD tokens`) +
      stat("Booking rate", `${Math.round(s.conversion_rate * 100)}%`, "of calls ended in a booking") +
      stat("Average reply time", s.avg_latency_ms ? `${(s.avg_latency_ms / 1000).toFixed(1)} s` : "–", "from the caller’s last word to the first reply") +
      `</div><div class="stat-more"><span><b>${esc(s.transferred)}</b> transferred to staff</span>` +
      `<span><b>${esc(s.upcoming_appointments)}</b> upcoming appointments</span><span>Languages: ${esc(langs)}</span></div>`;
  }

  async function loadCalls() {
    const calls = await api(`/api/calls?limit=50&days=${$("range").value}`);
    $("calls").innerHTML = calls.map(c => `
      <tr class="clickable" data-id="${esc(c.id)}">
        <td class="nowrap">${esc(when(c.started_at))}</td>
        <td class="nowrap">${esc(phone(c.caller) || (c.channel === "browser" ? "Web chat" : "Unknown"))}</td>
        <td>${esc(LANG[c.language] || c.language || "–")}</td>
        <td><span class="badge ${OUTCOME_CLASS[c.outcome || "in progress"] || ""}">${esc(c.outcome || c.status)}</span></td>
        <td>${c.avg_latency_ms ? esc(c.avg_latency_ms) + " ms" : "–"}</td>
        <td class="small">${esc(c.summary || "")}</td>
      </tr>`).join("") || `<tr><td colspan="6" class="muted">No calls in this period — try the live demo.</td></tr>`;
    document.querySelectorAll("#calls tr.clickable").forEach(tr => tr.onclick = () => openCall(tr.dataset.id));
  }

  async function loadAppts() {
    const appts = await api("/api/appointments");
    $("appts").innerHTML = appts.map(a => `
      <tr>
        <td>${esc(a.start_local)}</td>
        <td>${esc(a.patient_name)}<div class="small muted nowrap">${esc(phone(a.phone))}</div></td>
        <td>${esc(a.provider || "")}</td>
        <td class="nowrap">${a.status === "booked" ? `<button class="mini" data-msg="${esc(a.id)}">Message</button> <button class="mini" data-cancel="${esc(a.id)}">Cancel</button>` : `<span class="badge warn">${esc(a.status)}</span>`}</td>
      </tr>`).join("") || `<tr><td colspan="4" class="muted">No upcoming appointments.</td></tr>`;
    document.querySelectorAll("[data-msg]").forEach(b => b.onclick = () => {
      const a = appts.find(x => x.id === b.dataset.msg);
      openCompose({ phone: a.phone, email: a.email, who: `${a.patient_name} · ${a.start_local} · ${a.provider}` });
    });
    document.querySelectorAll("[data-cancel]").forEach(b => b.onclick = async () => {
      if (!confirm("Cancel this appointment?")) return;
      await api(`/api/appointments/${b.dataset.cancel}/cancel`, { method: "POST" });
      refresh();
    });
  }

  const KIND = { outage: "AI failed mid-call", abandoned: "Call ended before booking", callback: "Asked for a call back",
                 transfer_failed: "Transfer failed", rejected: "Booking rejected",
                 message_failed: "Message didn't reach the patient", tell_patient: "Tell the patient the decision" };
  // After Confirm / Reject: say whether the patient was told. If not, staff must call (it's also on the list below).
  function showDecision(res, ok) {
    const el = $("decisionNote");
    if (!res) return;
    const what = ok ? "Confirmed" : "Rejected";
    el.className = `decision-note ${res.patient_told ? "ok" : "warn"}`;
    el.innerHTML = res.patient_told
      ? `<b>${what}.</b> The patient has been sent a message.`
      : `<b>${what}, but the patient was NOT messaged</b> (WhatsApp/SMS isn't set up, or it failed). ` +
        (res.phone ? `Please call them: <a href="tel:${esc(res.phone)}">${esc(phone(res.phone))}</a>. ` : "There is no phone number on this booking. ") +
        `It's on your follow-up list until you mark it done.`;
    el.hidden = false;
    clearTimeout(showDecision.t);
    if (res.patient_told) showDecision.t = setTimeout(() => { el.hidden = true; }, 8000);
  }
  async function loadAttention() {
    const a = await api("/api/attention");
    const warn = a.setup_warnings || [];
    const n = a.pending.length + a.follow_ups.length + warn.length;
    $("attention").hidden = n === 0;
    $("setupWarn").hidden = !warn.length;
    $("setupWarn").innerHTML = warn.map(w => `<li>${esc(w)}</li>`).join("");
    $("attnCount").textContent = n || "";
    $("pendingWrap").hidden = !a.pending.length;
    $("followWrap").hidden = !a.follow_ups.length;
    $("pending").innerHTML = a.pending.map(p => `
      <tr><td>${esc(p.patient_name)}<div class="small muted nowrap">${esc(phone(p.phone))}</div></td>
        <td>${esc(p.doctor)}</td><td>${esc(p.when)}${p.kind === "token" ? ` <span class="badge">OPD</span>` : ""}</td>
        <td class="nowrap"><button class="primary" data-decide="${esc(p.kind)}/${esc(p.id)}" data-ok="1">Confirm</button>
          <button data-decide="${esc(p.kind)}/${esc(p.id)}" data-ok="0">Reject</button></td></tr>`).join("");
    $("follow").innerHTML = a.follow_ups.map(f => `
      <tr><td class="small">${esc(f.at)}</td>
        <td>${esc(f.patient_name || "–")}<div class="small muted nowrap">${esc(phone(f.phone) || "number unknown")}</div></td>
        <td><b>${esc(KIND[f.kind] || f.kind)}</b><div class="small muted">${esc(f.reason)}</div>
          ${f.call_id ? `<a href="#" class="small" data-call="${esc(f.call_id)}">Open call</a>` : ""}</td>
        <td><button data-done="${esc(f.id)}">Done</button></td></tr>`).join("");
    document.querySelectorAll("[data-decide]").forEach(b => b.onclick = async () => {
      const ok = b.dataset.ok === "1";
      if (!ok && !confirm("Reject and cancel this booking? The patient is told to call the clinic.")) return;
      const res = await api(`/api/pending/${b.dataset.decide}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ approve: ok }) });
      showDecision(res, ok);
      refresh();
    });
    document.querySelectorAll("[data-done]").forEach(b => b.onclick = async () => {
      const note = prompt("What did you do? (optional)") ?? null;
      await api(`/api/follow-ups/${b.dataset.done}/done`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) });
      refresh();
    });
    document.querySelectorAll("#follow [data-call]").forEach(l => l.onclick = (e) => { e.preventDefault(); openCall(l.dataset.call); });
  }

  // ---- messages to patients
  const VIA = { whatsapp: "WhatsApp", sms: "SMS", email: "Email", none: "—" };
  const MSTATUS = { sent: ["Sent", "ok"], failed: ["Failed", "bad"], not_configured: ["Not set up", "warn"] };
  let channels = {};
  async function loadMessages() {
    const d = await api("/api/messages?limit=30");
    channels = d.channels;
    $("channels").innerHTML = Object.entries(d.channels).map(([k, on]) => `<span class="badge ${on ? "ok" : "off"}" title="${on ? "Set up" : "Not set up yet: see docs/GO_LIVE.md"}">${VIA[k]} ${on ? "✓" : "off"}</span>`).join(" ");
    $("msgs").innerHTML = d.messages.map(m => {
      const [label, cls] = MSTATUS[m.status] || [m.status, ""];
      return `<tr><td class="small nowrap">${esc(when(m.at))}</td><td class="small nowrap">${esc(phone(m.to))}</td><td class="small">${esc(VIA[m.channel] || m.channel)}</td>
        <td class="small">${esc(m.preview.slice(0, 140))}</td><td><span class="badge ${cls}" title="${esc(m.error || "")}">${label}</span></td></tr>`;
    }).join("") || `<tr><td colspan="5" class="muted">No messages yet. Booking confirmations, reminders and your messages appear here.</td></tr>`;
  }
  const QUICK = ["The doctor is running about 30 minutes late today. Sorry for the wait.",
                 "Please bring your previous prescriptions and reports to your visit.",
                 "Your reports are ready. You can collect them at the reception."];
  function openCompose({ phone = "", email = "", who = "" } = {}) {
    const f = $("msgForm");
    f.reset(); f.phone.value = phone || ""; f.email.value = email || "";
    $("msgFor").textContent = who; $("msgErr").textContent = "";
    const phoneVia = channels.whatsapp ? "WhatsApp (SMS if that fails)" : channels.sms ? "SMS" : null;
    $("msgVia").textContent = `Sent by ${[phoneVia, channels.email ? "email" : null].filter(Boolean).join(" and ") || "— no messaging set up yet (see docs/GO_LIVE.md)"}.`;
    f.querySelector(".msg-quick").innerHTML = QUICK.map(q => `<button type="button" class="chip-sm">${esc(q)}</button>`).join("");
    f.querySelectorAll(".chip-sm").forEach(c => c.onclick = () => { f.text.value = c.textContent; });
    $("msgDialog").showModal();
  }
  $("newMsg").onclick = () => openCompose();
  $("msgForm").querySelector("[data-send]").onclick = async (e) => {
    e.preventDefault();
    const f = $("msgForm"), btn = e.target;
    btn.disabled = true;
    try {
      const r = await fetch("/api/messages", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone: f.phone.value, email: f.email.value, subject: f.subject.value, text: f.text.value }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Please fill in the message and a phone or email.");
      $("msgErr").textContent = d.sent.length ? "" : "Not sent: " + (d.failed.length ? "the provider rejected it (see the message log)." : "no messaging is set up yet.");
      if (d.sent.length) $("msgDialog").close();
      loadMessages();
    } catch (ex) { $("msgErr").textContent = ex.message; }
    btn.disabled = false;
  };

  // ---- where the caller's wait went, per reply: a small timeline (0 = the caller stopped speaking)
  const STAGE = { end_of_turn: ["Waiting for end of turn", "st-wait"], llm: ["LLM thinking", "st-llm"],
                  tool: ["Tool", "st-tool"], voice: ["Voice starting", "st-voice"] };
  function timeline(tm) {
    const end = tm.first_audio ?? tm.reply_ready;
    if (!end) return "";
    const pct = (ms) => `${Math.max(0, Math.min(100, (ms / end) * 100)).toFixed(1)}%`;
    const seg = (kind, from, to, label) => to > from ? `<i class="${STAGE[kind][1]}" style="left:${pct(from)};width:${pct(to - from)}" title="${esc(label)}: ${to - from} ms"></i>` : "";
    const r0 = (tm.llm_rounds || [])[0];
    let bars = r0 ? seg("end_of_turn", 0, r0.start, STAGE.end_of_turn[0]) : "";
    for (const r of tm.llm_rounds || []) bars += seg("llm", r.start, Math.min(r.end ?? end, end), "LLM round");
    if (tm.first_text != null && tm.first_audio != null) bars += seg("voice", tm.first_text, tm.first_audio, STAGE.voice[0]);
    // tools last, drawn on top: they often run while the filler ("One moment, please") is being spoken
    for (const t of tm.tools || []) bars += seg("tool", t.start, Math.min(t.start + t.ms, end), `Tool ${t.name}`);
    const tools = (tm.tools || []).map(t => `${esc(t.name)} ${t.ms} ms`).join(", ");
    return `<div class="timeline" title="0 = caller stopped speaking">${bars}</div><div class="timeline-legend small">first audio ${tm.first_audio ?? "–"} ms${r0 && r0.first_token != null ? ` · LLM first token ${r0.first_token - r0.start} ms` : ""}${tools ? ` · ${tools}` : ""}</div>`;
  }

  async function loadResponseTime(s) {
    const r = s.response_time;
    if (!r || !r.turns) { $("rtPanel").hidden = true; return; }
    $("rtPanel").hidden = false;
    const v = (x) => x.p50 == null ? "–" : `${(x.p50 / 1000).toFixed(2)} s`;
    const p90 = (x) => x.p90 == null ? "" : `p90 ${(x.p90 / 1000).toFixed(2)} s`;
    $("rtTiles").innerHTML = [["Caller waits (first audio)", r.first_audio, "st-total"], ["End of turn", r.end_of_turn, "st-wait"],
      ["LLM first token", r.llm_first_token, "st-llm"], ["Tools", r.tools, "st-tool"], ["Voice starting", r.voice, "st-voice"]]
      .map(([label, x, cls]) => `<div class="rt"><span class="dot ${cls}"></span><div class="small muted">${label}</div><b>${v(x)}</b><div class="small muted">${p90(x)}</div></div>`).join("");
    $("rtNote").textContent = `Median (p50) and p90 over ${r.turns} replies in this period. Click a call to see each reply's timeline.`;
  }

  // What the receptionist did behind the scenes, in words a receptionist would use.
  // The raw tool call stays one click away (for debugging).
  const hm = (t) => { const m = /^(\d{1,2}):(\d{2})$/.exec(String(t)); if (!m) return t; const h = +m[1]; return `${h % 12 || 12}:${m[2]} ${h < 12 ? "AM" : "PM"}`; };
  function describeStep(name, a, r) {
    const failed = r && (r.error || r.ok === false || r.booked === false);
    const slots = Array.isArray(r && r.available) ? r.available : null;
    const map = {
      find_doctor: () => `Looked for the right doctor${a.symptoms || a.query ? ` for “${a.symptoms || a.query}”` : ""}`,
      check_availability: () => `Checked free times${a.date ? ` on ${a.date}` : ""}${a.part_of_day ? ` (${a.part_of_day})` : ""}${slots ? `: ${slots.length ? slots.slice(0, 4).map(hm).join(", ") + (slots.length > 4 ? "…" : "") : "none free"}` : ""}`,
      book_appointment: () => failed ? "Tried to book an appointment, but it did not go through" : `Booked an appointment${a.time ? ` at ${hm(a.time)}` : ""}${r && r.pending ? " (waiting for staff to confirm)" : ""}`,
      find_appointments: () => "Looked up the caller's appointments",
      verify_phone_code: () => failed ? "Phone check code did not match" : "Checked the caller's phone code",
      cancel_appointment: () => failed ? "Tried to cancel an appointment, but it did not go through" : "Cancelled an appointment",
      reschedule_appointment: () => failed ? "Tried to move an appointment, but it did not go through" : `Moved an appointment${a.time ? ` to ${hm(a.time)}` : ""}`,
      get_opd_token: () => failed ? "Tried to give an OPD token, but it did not go through" : `Gave OPD token${r && r.token ? ` ${r.token}` : ""}`,
      check_opd_status: () => "Checked how the OPD queue is moving",
      cancel_opd_token: () => "Cancelled an OPD token",
      request_callback: () => "Added a call-back request for staff",
      transfer_to_human: () => "Passed the call to staff",
      end_call: () => "Ended the call",
    };
    return (map[name] || (() => `Ran ${name.replace(/_/g, " ")}`))();
  }

  async function openCall(id) {
    const c = await api(`/api/calls/${id}`);
    const mins = c.duration_s == null ? "" : c.duration_s < 60 ? `${Math.round(c.duration_s)} sec` : `${Math.floor(c.duration_s / 60)} min ${Math.round(c.duration_s % 60)} sec`;
    $("dlgTitle").textContent = [c.caller ? phone(c.caller) : (c.channel === "browser" ? "Website chat" : c.channel), when(c.started_at), mins].filter(Boolean).join(", ");
    $("dlgBody").innerHTML = (c.summary ? `<div class="msg event">${esc(c.summary)}</div>` : "") + c.turns.map(t => {
      if (t.role === "tool") {
        const r = (t.meta && t.meta.result) || {};
        if (t.text === "search_clinic_knowledge") {
          const cites = (r.citations || []).map(c => `<span class="badge">${esc(c)}</span>`).join(" ") || "nothing found";
          return `<div class="msg event">Looked up “${esc((t.meta.args || {}).query)}” in clinic documents: ${cites}</div>`;
        }
        return `<details class="msg event step"><summary>${esc(describeStep(t.text, (t.meta && t.meta.args) || {}, r))}</summary><code>${esc(JSON.stringify(t.meta))}</code></details>`;
      }
      const lat = t.latency_ms ? ` <span class="badge">${t.latency_ms} ms</span>` : "";
      const tl = t.role === "assistant" && t.meta && t.meta.timing ? timeline(t.meta.timing) : "";
      return `<div class="msg ${t.role === "user" ? "user" : "assistant"}">${esc(t.text)}${lat}${tl}</div>`;
    }).join("");
    $("callDialog").showModal();
  }
  $("dlgClose").onclick = () => $("callDialog").close();

  async function refresh() {
    try { await Promise.all([loadAttention(), loadStats(), loadCalls(), loadAppts(), loadMessages()]); } catch (e) { console.error(e); }
  }
  $("range").onchange = refresh;
  refresh();
  setInterval(refresh, 15000);
})();
