// OPD reception screen: token queues per doctor and session, walk-in tokens, Next patient, delays.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = async (path, opts = {}) => {
    const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
    return data;
  };
  const post = (path, body) => api(path, { method: "POST", body: JSON.stringify(body) });
  const nice = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  const isoDate = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const STATUS = {
    waiting: ["Waiting", ""], in_consultation: ["With doctor", "ok"], done: ["Done", "muted-badge"],
    skipped: ["Missed turn", "warn"], cancelled: ["Cancelled", "bad"],
  };

  let day = new Date(); day.setHours(0, 0, 0, 0);
  let data = null;

  // ------------------------------------------------------------ rendering
  const phone = (p) => (window.VD ? VD.phone(p) : p || "");
  const btn = (attrs, label, cls = "mini") => `<button type="button" class="${cls}" ${attrs}>${label}</button>`;
  // One obvious action per patient (what the desk does next); the rarer ones under "More".
  const actionCell = (primary, more) => `<div class="row-actions">${primary || ""}` +
    (more.length ? `<details class="more"><summary aria-label="More actions">More</summary><div class="menu">${more.join("")}</div></details>` : "") + `</div>`;

  function feeBadge(t, togglable) {
    if (t.fee_type == null) return "";
    if (t.fee_type === "follow_up" && !t.fee_amount) return `<span class="badge ok">Free follow-up</span>`;
    if (!t.fee_amount) return `<span class="badge muted-badge">No fee</span>`;
    const amt = `${esc(data.currency)}${t.fee_amount}`;
    if (!togglable) return `<span class="badge">${amt}</span>`;
    return t.paid
      ? `<button type="button" class="badge ok fee" data-token="${esc(t.id)}" data-status="unpaid" title="Paid. Tap to undo">${amt} paid</button>`
      : `<button type="button" class="badge warn fee" data-token="${esc(t.id)}" data-status="paid" title="Tap when the patient has paid">${amt} due</button>`;
  }

  function tokenRow(t) {
    const [label, cls] = STATUS[t.status] || [t.status, ""];
    const T = (status, text, c) => btn(`data-token="${esc(t.id)}" data-status="${status}"`, text, c);
    const unconfirmed = t.confirmed === false && ["waiting", "in_consultation"].includes(t.status);
    let primary = "", more = [];
    if (unconfirmed) { primary = T("confirm", "Confirm", "mini primary"); more.push(T("reject", "Reject")); }
    else if (t.status === "waiting") { primary = T("in_consultation", "Call in", "mini primary"); more.push(T("skipped", "Missed turn")); }
    else if (t.status === "in_consultation") primary = T("done", "Done", "mini primary");
    else if (t.status === "skipped" || t.status === "done") more.push(T("waiting", "Back to queue"));
    if (t.status === "waiting" || t.status === "skipped") more.push(T("cancelled", "Cancel token", "mini danger-text"));
    const who = [t.age ? `${t.age} y` : "", t.reason || ""].filter(Boolean).join(", ");
    const meta = [phone(t.phone), `${t.source === "call" ? "phone" : "desk"} ${t.created_at}`].filter(Boolean).join(" · ");
    return `<tr class="${t.status === "in_consultation" ? "is-serving" : ""}${["done", "cancelled"].includes(t.status) ? " is-past" : ""}">
      <td class="tok"><span class="tok-num">${t.number}</span></td>
      <td class="who"><b>${esc(t.patient_name)}</b>${who ? ` <span class="muted">${esc(who)}</span>` : ""}<div class="small muted">${esc(meta)}</div></td>
      <td class="state"><span class="badge ${cls}">${label}</span>${unconfirmed ? ` <span class="badge mark" title="Pilot mode: staff haven't confirmed this AI token yet">Needs confirming</span>` : ""}
        ${feeBadge(t, t.status !== "cancelled")}</td>
      <td class="act">${actionCell(primary, more)}</td>
    </tr>`;
  }

  const VISIT = { null: ["Expected", ""], arrived: ["Arrived", "ok"], done: ["Seen", "muted-badge"], no_show: ["No-show", "bad"] };
  function apptRow(a) {
    const [label, cls] = VISIT[a.visit] || VISIT.null;
    const A = (v, text, c) => btn(`data-appt="${esc(a.id)}" data-visit="${v}"`, text, c);
    const pending = a.confirmed === false;
    let primary = "", more = [];
    if (pending) { primary = A("confirm", "Confirm", "mini primary"); more.push(A("reject", "Reject")); }
    else if (!a.visit) { primary = A("arrived", "Arrived", "mini primary"); more.push(A("no_show", "No-show")); }
    else if (a.visit === "arrived") primary = A("done", "Seen", "mini primary");
    if (a.visit) more.push(A("", "Undo"));
    return `<tr class="is-appt${a.visit === "done" || a.visit === "no_show" ? " is-past" : ""}">
      <td class="tok"><span class="appt-time" title="Fixed-time appointment">${nice(a.time)}</span></td>
      <td class="who"><b>${esc(a.patient_name)}</b> <span class="badge appt-badge">Appointment</span>${a.reason ? ` <span class="muted">${esc(a.reason)}</span>` : ""}
        <div class="small muted">${esc([phone(a.phone), a.source === "call" ? "phone" : "desk"].filter(Boolean).join(" · "))}</div></td>
      <td class="state"><span class="badge ${cls}">${label}</span>${pending ? ` <span class="badge mark" title="Pilot mode: staff haven't confirmed this AI booking yet">Needs confirming</span>` : ""} ${feeBadge(a, false)}</td>
      <td class="act">${actionCell(primary, more)}</td>
    </tr>`;
  }

  function sessionCard(doc, s) {
    const flags = [];
    if (s.cancelled) flags.push(`<span class="badge bad">Cancelled${s.note ? ": " + esc(s.note) : ""}</span>`);
    else if (s.delay_minutes) flags.push(`<span class="badge mark">Running ${s.delay_minutes} min late</span>`);
    if (s.ended) flags.push(`<span class="badge muted-badge">Ended</span>`);
    else if (!s.accepting_tokens && !s.cancelled) flags.push(`<span class="badge muted-badge">Phone tokens closed</span>`);
    const key = `data-doc="${esc(doc.id)}" data-session="${esc(s.session)}"`;
    const label = s.label[0].toUpperCase() + s.label.slice(1);
    return `<section class="panel opd-session${s.cancelled ? " is-cancelled" : ""}">
      <div class="opd-head">
        <div class="opd-title"><h2>${esc(doc.name)}</h2>
          <div class="muted">${esc(doc.department || doc.specialty)} · ${esc(label)} OPD, ${nice(s.from)} to ${nice(s.to)}</div>
          <div class="opd-stats"><span><b>${s.waiting}</b> waiting</span><span><b>${s.issued}</b> token${s.issued === 1 ? "" : "s"}</span><span><b>${s.appointments.length}</b> appointment${s.appointments.length === 1 ? "" : "s"}</span>${s.new_token_estimated_turn ? `<span>Next walk-in seen about <b>${esc(s.new_token_estimated_turn)}</b></span>` : ""}</div>
          ${flags.length ? `<div class="opd-flags">${flags.join(" ")}</div>` : ""}</div>
        <div class="ticket" aria-label="Now serving token ${s.now_serving ?? "none"}"><span>Now serving</span><b>${s.now_serving ?? "–"}</b></div>
      </div>
      <div class="opd-bar">
        <button class="primary next-btn" data-act="next" ${key} ${s.waiting || s.now_serving ? "" : "disabled"}>Next patient</button>
        <button data-act="walkin" ${key} ${s.ended || s.cancelled ? "disabled" : ""}>Walk-in token</button>
        <button data-act="late" ${key}>${s.delay_minutes ? "Change delay" : "Doctor late"}</button>
        <details class="more"><summary aria-label="More session actions">More</summary><div class="menu">
          <button type="button" data-act="${s.cancelled ? "reopen" : "cancel"}" ${key} class="${s.cancelled ? "" : "danger-text"}">${s.cancelled ? "Reopen this OPD" : "Cancel this OPD"}</button></div></details>
      </div>
      ${s.tokens.length || s.appointments.length ? `<div class="table-wrap"><table class="opd-table">
        <thead><tr><th>Token</th><th>Patient</th><th>Status</th><th><span class="sr-only">Actions</span></th></tr></thead>
        <tbody>${s.appointments.map(apptRow).join("")}${s.tokens.map(tokenRow).join("")}</tbody></table></div>`
        : `<p class="empty">No patients yet. Give a walk-in a token, or wait for phone bookings.</p>`}
    </section>`;
  }

  function render() {
    $("dayLabel").textContent = new Date(data.date + "T00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
    $("updated").textContent = `Updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
    if (!data.enabled) { $("doctors").innerHTML = `<p class="panel muted">OPD tokens are switched off. Set <code>opd: enabled: true</code> in config/business.yaml.</p>`; return; }
    const cards = data.doctors.flatMap(doc => doc.sessions.map(s => sessionCard(doc, s)));
    $("doctors").innerHTML = cards.length ? cards.join("") : `<p class="panel muted">The clinic is closed on ${esc(data.weekday)}.</p>`;
  }

  async function load() {
    data = await api(`/api/opd?day=${isoDate(day)}`);
    render();
  }

  // ------------------------------------------------------------ dialogs
  const dlg = $("dlg");
  function open(title, body, onSubmit) {
    $("dlgTitle").textContent = title;
    $("dlgBody").innerHTML = body;
    dlg.showModal();
    $("dlgBody").querySelectorAll("[data-action]").forEach(btn => btn.addEventListener("click", async (e) => {
      e.preventDefault();
      const err = $("dlgBody").querySelector(".err");
      try { const msg = await onSubmit(btn.dataset.action, new FormData($("dlgForm"))); if (msg) { err.textContent = msg; err.classList.add("ok-text"); setTimeout(() => dlg.close(), 1600); } else dlg.close(); await load(); }
      catch (ex) { if (err) { err.classList.remove("ok-text"); err.textContent = ex.message; } }
    }));
  }

  function walkIn(doc, session) {
    open(`Walk-in token · ${doc.name}`, `
      <div class="stack-form">
        <label class="field">Patient name <input name="patient_name" required autocomplete="off" /></label>
        <label class="field">Phone (for SMS and future visits) <input name="phone" type="tel" placeholder="+91…" /></label>
        <div class="tabs"><label class="field">Age <input name="age" type="number" min="0" max="120" /></label>
        <label class="field">Reason <input name="reason" placeholder="e.g. fever" /></label></div>
        <button class="primary" data-action="issue">Give token</button>
      </div><p class="err small"></p>`,
    async (_, f) => {
      if (f.get("patient_name").trim().length < 2) throw new Error("Enter the patient's name");
      const r = await post("/api/opd/tokens", { provider_id: doc.id, session, day: isoDate(day), patient_name: f.get("patient_name").trim(),
        phone: f.get("phone") || null, age: f.get("age") ? Number(f.get("age")) : null, reason: f.get("reason") || null });
      const fee = r.fee_type === "follow_up" && !r.fee_amount ? "free follow-up" : `fee ${data.currency}${r.fee_amount}${r.fee_type === "follow_up" ? " (follow-up)" : ""}`;
      return r.created ? `Token ${r.number} given, ${fee}.` : `This patient already has token ${r.number}.`;
    });
  }

  function late(doc, s) {
    open(`Doctor running late · ${doc.name}`, `
      <div class="stack-form">
        <label class="field">Delay <select name="delay">${[0, 15, 30, 45, 60, 90, 120].map(m => `<option value="${m}" ${m === s.delay_minutes ? "selected" : ""}>${m ? m + " minutes" : "On time"}</option>`).join("")}</select></label>
        <p class="small muted">VaaniDesk tells callers about the delay and adds it to every patient's estimated time.</p>
        <button class="primary" data-action="save">Save</button>
      </div><p class="err small"></p>`,
    async (_, f) => { await post("/api/opd/session-status", { provider_id: doc.id, day: isoDate(day), session: s.session, delay_minutes: Number(f.get("delay")) }); });
  }

  function cancelSession(doc, s) {
    open(`Cancel ${s.label} OPD · ${doc.name}`, `
      <div class="stack-form">
        <label class="field">Note for callers <input name="note" placeholder="e.g. Doctor on leave today" /></label>
        <p class="small muted">No new tokens will be given. Patients who already have a token should be informed by the desk.</p>
        <button class="danger" data-action="cancel">Cancel this OPD</button>
      </div><p class="err small"></p>`,
    async (_, f) => { await post("/api/opd/session-status", { provider_id: doc.id, day: isoDate(day), session: s.session, cancelled: true, note: f.get("note") || "" }); });
  }

  // ------------------------------------------------------------ events
  $("doctors").addEventListener("click", async (e) => {
    const btn = e.target.closest("button");
    if (!btn || btn.disabled) return;
    const menu = btn.closest("details.more");
    if (menu) menu.open = false;
    try {
      if (btn.dataset.appt) {
        const v = btn.dataset.visit;
        if (v === "confirm" || v === "reject") {
          if (v === "reject" && !confirm("Reject and cancel this appointment? The patient is told to call the clinic.")) return;
          await post(`/api/pending/appointment/${btn.dataset.appt}`, { approve: v === "confirm" });
        } else await post(`/api/opd/appointments/${btn.dataset.appt}/visit`, { visit: v || null });
        return load();
      }
      if (btn.dataset.token) {
        if (["confirm", "reject"].includes(btn.dataset.status)) {
          if (btn.dataset.status === "reject" && !confirm("Reject this token? The patient is told to call the clinic.")) return;
          await post(`/api/pending/token/${btn.dataset.token}`, { approve: btn.dataset.status === "confirm" });
          return load();
        }
        if (btn.dataset.status === "cancelled" && !confirm("Cancel this token?")) return;
        if (["paid", "unpaid"].includes(btn.dataset.status)) await post(`/api/opd/tokens/${btn.dataset.token}/paid`, { paid: btn.dataset.status === "paid" });
        else await post(`/api/opd/tokens/${btn.dataset.token}/status`, { status: btn.dataset.status });
        return load();
      }
      const doc = data.doctors.find(d => d.id === btn.dataset.doc);
      const s = doc && doc.sessions.find(x => x.session === btn.dataset.session);
      if (!s) return;
      if (btn.dataset.act === "next") { btn.disabled = true; await post("/api/opd/next", { provider_id: doc.id, session: s.session, day: isoDate(day) }); return load(); }
      if (btn.dataset.act === "walkin") return walkIn(doc, s.session);
      if (btn.dataset.act === "late") return late(doc, s);
      if (btn.dataset.act === "cancel") return cancelSession(doc, s);
      if (btn.dataset.act === "reopen") { await post("/api/opd/session-status", { provider_id: doc.id, day: isoDate(day), session: s.session, cancelled: false, note: "" }); return load(); }
    } catch (ex) { alert(ex.message); }
  });

  const shift = (n) => { day.setDate(day.getDate() + n); load(); };
  $("prev").onclick = () => shift(-1);
  $("next").onclick = () => shift(1);
  $("today").onclick = () => { day = new Date(); day.setHours(0, 0, 0, 0); load(); };
  load().catch(e => ($("doctors").innerHTML = `<p class="muted">Could not load the OPD queue: ${esc(e.message)}</p>`));
  setInterval(() => { if (!dlg.open && !document.hidden) load().catch(() => {}); }, 10000);
})();
