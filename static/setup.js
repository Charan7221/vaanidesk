// Clinic setup: edit the clinic profile (doctors, hours, fees, departments, FAQ, settings) and staff accounts.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = async (path, opts = {}) => {
    const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
    return data;
  };
  const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
  const DAY_NAMES = { mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday" };
  const LANGS = { "en-IN": "English", "hi-IN": "Hindi", "te-IN": "Telugu" };
  let cfg = null;

  const field = (label, name, value, type = "text", extra = "") =>
    `<label class="field">${label}<input name="${name}" type="${type}" value="${esc(value ?? "")}" ${extra} /></label>`;
  const check = (label, name, on) => `<label class="check"><input type="checkbox" name="${name}" ${on ? "checked" : ""} /> ${label}</label>`;
  const num = (v) => (v === "" || v == null ? null : Number(v));

  function render() {
    $("clinic").innerHTML = [
      field("Clinic name", "name", cfg.name), field("Assistant's name", "assistant_name", cfg.assistant_name),
      field("Address", "address", cfg.address), field("Clinic phone", "phone", cfg.phone),
      field("Transfer calls to (staff number)", "handoff_number", cfg.handoff_number),
      field("Emergency / ambulance number", "emergency_number", cfg.emergency_number),
      `<div class="field">Languages<div>${Object.entries(LANGS).map(([k, v]) => check(v, "lang_" + k, cfg.languages.includes(k))).join(" ")}</div></div>`,
      `<label class="field">Phone greeting<select name="multilingual_greeting">${[["full", "Full greeting in every language"], ["short", "One language + \"you can also speak…\""], ["off", "Clinic's first language only"]].map(([m, l]) => `<option value="${m}" ${cfg.multilingual_greeting === m ? "selected" : ""}>${l}</option>`).join("")}</select></label>`,
    ].join("");
    $("hours").innerHTML = DAYS.map(hourRow).join("");
    renderDoctors(); renderDepts(); renderFaq();
    const f = cfg.fees;
    $("fees").innerHTML = [field("Currency", "currency", f.currency), field("Default consultation fee", "consultation_fee", f.consultation_fee, "number", 'min="0"'),
      field("Follow-up window (days)", "follow_up_days", f.follow_up_days, "number", 'min="0"'), field("Follow-up fee (0 = free)", "follow_up_fee", f.follow_up_fee, "number", 'min="0"')].join("");
    $("texts").innerHTML = `
      <label class="field">Services and prices (one per line: <code>name | price</code>)<textarea name="services" rows="5">${esc(cfg.services.map(s => `${s.name} | ${s.price}`).join("\n"))}</textarea></label>
      <label class="field">Policies for the assistant (one per line)<textarea name="policies" rows="5">${esc(cfg.policies.join("\n"))}</textarea></label>`;
    const o = cfg.opd;
    $("settings").innerHTML = [
      check("<b>Pilot mode</b>: AI bookings wait for staff confirmation", "pilot_mode", cfg.pilot_mode),
      check("Tell callers they're talking to an AI assistant", "consent_notice", cfg.consent_notice),
      field("Delete call transcripts after (days, 0 = keep)", "transcript_retention_days", cfg.transcript_retention_days, "number", 'min="0"'),
      field("SMS alerts for follow-ups to", "staff_alert_phone", cfg.staff_alert_phone, "tel", 'placeholder="defaults to transfer number"'),
      field("Appointment length (minutes)", "slot_minutes", cfg.slot_minutes, "number", 'min="5"'),
      field("Book up to (days ahead)", "booking_horizon_days", cfg.booking_horizon_days, "number", 'min="1"'),
      check("Day-before reminders (WhatsApp/SMS/email)", "rem_enabled", (cfg.reminders || {}).enabled !== false),
      field("Send reminders at", "rem_at", (cfg.reminders || {}).send_at || "18:00", "time"),
      check("Send booking / token confirmations to patients", "n_confirm", (cfg.notifications || {}).confirmations !== false),
      `<label class="field">Send to the patient's mobile by<select id="n_phone">${[["whatsapp,sms", "WhatsApp, then SMS if WhatsApp fails"], ["whatsapp", "WhatsApp only"], ["sms", "SMS only"], ["", "Don't message the mobile"]]
        .map(([k, l]) => `<option value="${k}" ${((cfg.notifications || {}).phone_channels || ["whatsapp", "sms"]).join(",") === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>`,
      check("Also email patients who give an email", "n_email", (cfg.notifications || {}).email !== false),
      check("OPD walk-in tokens", "opd_enabled", o.enabled),
      field("Average consultation (minutes)", "opd_avg", o.avg_consult_minutes, "number", 'min="1"'),
      field("Max tokens per doctor per session", "opd_max", o.max_tokens_per_session, "number", 'min="1"'),
      field("Phone tokens stop before session end (minutes)", "opd_stop", o.stop_before_end_minutes, "number", 'min="0"'),
      field("Tokens up to (days ahead)", "opd_advance", o.advance_days, "number", 'min="0"'),
    ].join("");
  }

  // ---- opening hours: a switch per day, time pickers per session (each session = one OPD)
  const sess = ([from, to]) => `<span class="hwin"><input type="time" class="hfrom" value="${esc(from)}" aria-label="Opens" step="300" />` +
    `<span class="muted">to</span><input type="time" class="hto" value="${esc(to)}" aria-label="Closes" step="300" />` +
    `<button type="button" class="icon-mini hdel" aria-label="Remove this session">×</button></span>`;
  function hourRow(d) {
    const w = cfg.hours[d] || [];
    return `<div class="hrow${w.length ? "" : " closed"}" data-day="${d}">
      <span class="hday">${DAY_NAMES[d]}</span>
      <label class="switch"><input type="checkbox" class="hopen" ${w.length ? "checked" : ""} /><span>${w.length ? "Open" : "Closed"}</span></label>
      <div class="hsess">${w.map(sess).join("")}<button type="button" class="mini hadd">Add session</button></div>
      ${d === "mon" ? `<button type="button" class="mini hcopy">Copy to Tue–Sat</button>` : ""}</div>`;
  }
  $("hours").addEventListener("click", (e) => {
    const row = e.target.closest(".hrow");
    if (!row) return;
    if (e.target.closest(".hadd")) {
      const last = [...row.querySelectorAll(".hto")].pop();
      const from = last ? last.value : "09:00";
      const [h, m] = from.split(":").map(Number);
      const to = `${String(Math.min(h + 3, 23)).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
      e.target.insertAdjacentHTML("beforebegin", sess([last ? `${String(Math.min(h + 1, 22)).padStart(2, "0")}:00` : "09:00", last ? to : "13:00"]));
    }
    if (e.target.closest(".hdel")) {
      e.target.closest(".hwin").remove();
      if (!row.querySelector(".hwin")) setOpen(row, false);
    }
    if (e.target.closest(".hcopy")) {
      const html = [...row.querySelectorAll(".hwin")].map(w => sess([w.querySelector(".hfrom").value, w.querySelector(".hto").value])).join("");
      ["tue", "wed", "thu", "fri", "sat"].forEach(d => {
        const r2 = $("hours").querySelector(`[data-day="${d}"]`);
        r2.querySelectorAll(".hwin").forEach(x => x.remove());
        r2.querySelector(".hadd").insertAdjacentHTML("beforebegin", html);
        setOpen(r2, !!html);
      });
    }
  });
  $("hours").addEventListener("change", (e) => {
    const row = e.target.closest(".hrow");
    if (e.target.classList.contains("hopen")) {
      if (e.target.checked && !row.querySelector(".hwin")) row.querySelector(".hadd").insertAdjacentHTML("beforebegin", sess(["09:00", "13:00"]));
      setOpen(row, e.target.checked);
    }
    if (e.target.matches(".hfrom, .hto")) checkWin(e.target.closest(".hwin"));
  });
  function setOpen(row, open) {
    row.classList.toggle("closed", !open);
    row.querySelector(".hopen").checked = open;
    row.querySelector(".switch span").textContent = open ? "Open" : "Closed";
  }
  function checkWin(w) {
    const bad = w.querySelector(".hfrom").value >= w.querySelector(".hto").value;
    w.querySelectorAll("input").forEach(i => i.classList.toggle("bad-input", bad));
    return !bad;
  }

  function deptOptions(sel) {
    return `<option value="">—</option>` + cfg.departments.map(d => `<option value="${esc(d.id)}" ${d.id === sel ? "selected" : ""}>${esc(d.name)}</option>`).join("");
  }
  function renderDoctors() {
    $("doctors").innerHTML = cfg.providers.map((p, i) => `<tr data-i="${i}">
      <td><input data-k="id" value="${esc(p.id)}" size="10" /></td><td><input data-k="name" value="${esc(p.name)}" /></td>
      <td><input data-k="specialty" value="${esc(p.specialty)}" /></td><td><select data-k="department">${deptOptions(p.department)}</select></td>
      <td><input data-k="consultation_fee" type="number" min="0" value="${esc(p.consultation_fee ?? "")}" size="6" placeholder="dept." /></td>
      <td><button class="mini" data-del="providers" data-i="${i}">Remove</button></td></tr>`).join("");
  }
  function renderDepts() {
    $("depts").innerHTML = cfg.departments.map((d, i) => `<fieldset class="stack dept" data-i="${i}">
      <legend>${esc(d.name || "New department")}</legend>
      <div class="grid3">${field("Id", "id", d.id)}${field("Name", "name", d.name)}
        ${field("Fee", "consultation_fee", d.consultation_fee, "number", 'min="0" placeholder="default"')}
        ${field("Min age", "age_min", d.age_min, "number", 'min="0"')}${field("Max age", "age_max", d.age_max, "number", 'min="0"')}
        <label class="field">Only for<select name="gender"><option value="">anyone</option><option value="female" ${d.gender === "female" ? "selected" : ""}>women</option></select></label>
        ${field("Follow-up days", "follow_up_days", d.follow_up_days, "number", 'min="0" placeholder="default"')}
        ${field("Follow-up fee", "follow_up_fee", d.follow_up_fee, "number", 'min="0" placeholder="default"')}
        ${check("Default (unmatched problems)", "default", d.default)}</div>
      <label class="field">Treats<textarea name="treats" rows="2">${esc(d.treats.join(", "))}</textarea></label>
      <button class="mini" data-del="departments" data-i="${i}">Remove department</button></fieldset>`).join("");
  }
  function renderFaq() {
    $("faq").innerHTML = cfg.faq.map((f, i) => `<div class="faq-row" data-i="${i}">
      <input data-k="q" value="${esc(f.q)}" placeholder="Question" /><input data-k="a" value="${esc(f.a)}" placeholder="Answer" />
      <button class="mini" data-del="faq" data-i="${i}">Remove</button></div>`).join("");
  }

  // read the forms back into cfg
  function collect(strict = false) {
    const v = (name) => document.querySelector(`[name="${name}"]`);
    ["name", "assistant_name", "address", "phone", "handoff_number", "emergency_number", "staff_alert_phone"].forEach(k => cfg[k] = v(k).value.trim());
    cfg.multilingual_greeting = v("multilingual_greeting").value;
    cfg.languages = Object.keys(LANGS).filter(k => v("lang_" + k).checked);
    DAYS.forEach(d => {
      const row = $("hours").querySelector(`[data-day="${d}"]`);
      const wins = row.classList.contains("closed") ? [] : [...row.querySelectorAll(".hwin")];
      if (!wins.map(checkWin).every(Boolean) && strict) throw new Error(`${DAY_NAMES[d]}: each session must open before it closes`);
      cfg.hours[d] = wins.map(w => [w.querySelector(".hfrom").value, w.querySelector(".hto").value]).sort();
    });
    cfg.providers = [...$("doctors").querySelectorAll("tr")].map(tr => {
      const g = (k) => tr.querySelector(`[data-k="${k}"]`).value.trim();
      return { id: g("id"), name: g("name"), specialty: g("specialty"), department: g("department") || null, consultation_fee: num(g("consultation_fee")) };
    });
    cfg.departments = [...document.querySelectorAll(".dept")].map(fs => {
      const g = (k) => fs.querySelector(`[name="${k}"]`);
      return { id: g("id").value.trim(), name: g("name").value.trim(), treats: g("treats").value.split(",").map(t => t.trim()).filter(Boolean),
        age_min: num(g("age_min").value), age_max: num(g("age_max").value), gender: g("gender").value || null, default: g("default").checked,
        consultation_fee: num(g("consultation_fee").value), follow_up_days: num(g("follow_up_days").value), follow_up_fee: num(g("follow_up_fee").value) };
    });
    cfg.faq = [...$("faq").querySelectorAll(".faq-row")].map(r => ({ q: r.querySelector('[data-k="q"]').value.trim(), a: r.querySelector('[data-k="a"]').value.trim() })).filter(f => f.q && f.a);
    cfg.fees = { currency: v("currency").value.trim() || "₹", consultation_fee: num(v("consultation_fee").value) ?? 0,
      follow_up_days: num(v("follow_up_days").value) ?? 7, follow_up_fee: num(v("follow_up_fee").value) ?? 0 };
    cfg.services = v("services").value.split("\n").map(l => l.split("|")).filter(p => p[0].trim()).map(([n, p]) => ({ name: n.trim(), price: (p || "").trim() }));
    cfg.policies = v("policies").value.split("\n").map(l => l.trim()).filter(Boolean);
    cfg.pilot_mode = v("pilot_mode").checked; cfg.consent_notice = v("consent_notice").checked;
    cfg.transcript_retention_days = num(v("transcript_retention_days").value) ?? 90;
    cfg.slot_minutes = num(v("slot_minutes").value) ?? 20; cfg.booking_horizon_days = num(v("booking_horizon_days").value) ?? 14;
    cfg.reminders = { enabled: v("rem_enabled").checked, send_at: v("rem_at").value || "18:00" };
    cfg.notifications = { confirmations: v("n_confirm").checked, email: v("n_email").checked,
      phone_channels: v("n_phone").value ? v("n_phone").value.split(",") : [] };
    cfg.opd = { ...cfg.opd, enabled: v("opd_enabled").checked, avg_consult_minutes: num(v("opd_avg").value) ?? 10,
      max_tokens_per_session: num(v("opd_max").value) ?? 40, stop_before_end_minutes: num(v("opd_stop").value) ?? 30, advance_days: num(v("opd_advance").value) ?? 2 };
  }

  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-del]");
    if (!b) return;
    e.preventDefault(); collect(); cfg[b.dataset.del].splice(Number(b.dataset.i), 1); render();
  });
  $("addDoctor").onclick = () => { collect(); cfg.providers.push({ id: "", name: "", specialty: "", department: null, consultation_fee: null }); render(); };
  $("addDept").onclick = () => { collect(); cfg.departments.push({ id: "", name: "", treats: [], default: false }); render(); };
  $("addFaq").onclick = () => { collect(); cfg.faq.push({ q: "", a: "" }); render(); };
  $("save").onclick = async () => {
    $("status").className = "small";
    try { collect(true); } catch (ex) { $("status").textContent = ex.message; $("status").classList.add("err"); return; }
    $("status").textContent = "Saving…";
    try { await api("/api/setup", { method: "PUT", body: JSON.stringify({ config: cfg }) }); $("status").textContent = "Saved. New calls use these settings now."; $("status").classList.add("ok-text"); $("fileNote").hidden = true; }
    catch (ex) { $("status").textContent = ex.message; $("status").classList.add("err"); }
  };

  // ---- staff + audit
  async function loadStaff() {
    const staff = await api("/api/staff");
    $("staff").innerHTML = staff.map(u => `<tr><td>${esc(u.email)}${u.name ? `<div class="small muted">${esc(u.name)}</div>` : ""}</td>
      <td>${u.role === "owner" ? "Owner" : "Receptionist"}${u.active ? "" : ` <span class="badge bad">disabled</span>`}</td>
      <td class="small">${u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "never"}</td>
      <td class="nowrap"><button class="mini" data-reset="${esc(u.id)}">Reset password</button>
        <button class="mini" data-active="${esc(u.id)}" data-to="${u.active ? 0 : 1}">${u.active ? "Disable" : "Enable"}</button></td></tr>`).join("") || `<tr><td colspan="4" class="muted">No staff accounts yet.</td></tr>`;
    $("staff").querySelectorAll("[data-reset]").forEach(b => b.onclick = async () => {
      const pw = prompt("New password (10+ characters):"); if (!pw) return;
      try { await api(`/api/staff/${b.dataset.reset}`, { method: "POST", body: JSON.stringify({ password: pw }) }); alert("Password changed."); } catch (ex) { alert(ex.message); }
    });
    $("staff").querySelectorAll("[data-active]").forEach(b => b.onclick = async () => {
      try { await api(`/api/staff/${b.dataset.active}`, { method: "POST", body: JSON.stringify({ active: b.dataset.to === "1" }) }); loadStaff(); } catch (ex) { alert(ex.message); }
    });
  }
  $("staffForm").onsubmit = async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    try { await api("/api/staff", { method: "POST", body: JSON.stringify(Object.fromEntries(f)) }); e.target.reset(); $("staffErr").textContent = ""; loadStaff(); loadAudit(); }
    catch (ex) { $("staffErr").textContent = ex.message; }
  };
  async function loadAudit() {
    const rows = await api("/api/audit?limit=50");
    $("audit").innerHTML = rows.map(r => `<tr><td class="small nowrap">${esc(r.at)}</td><td class="small">${esc(r.actor)}</td>
      <td>${esc(r.action)} ${r.target ? `<span class="muted small">${esc(r.target)}</span>` : ""}</td>
      <td class="small muted">${esc(r.detail ? JSON.stringify(r.detail) : "")}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">Nothing yet.</td></tr>`;
  }

  api("/api/setup").then(d => {
    cfg = d.config; render();
    if (new URLSearchParams(location.search).get("welcome")) {
      document.querySelector(".setup-bar").insertAdjacentHTML("beforebegin", `<section class="panel welcome">
        <h2>Welcome to VaaniDesk 👋</h2>
        <p>Your clinic is ready with sample data. Three steps to go live:</p>
        <ol><li>Replace the sample <b>doctors, hours and fees</b> below with yours, then press <b>Save changes</b>.</li>
        <li>Upload your fee list, insurance and test-preparation notes on <a href="/knowledge">Knowledge</a>.</li>
        <li>Try it on <a href="/demo?clinic=${encodeURIComponent(d.clinic_id)}" target="_blank">your demo link</a>, then add your receptionists under <b>Staff accounts</b>.</li></ol></section>`);
    }
    if (d.config_file) { $("fileNote").hidden = false; $("fileName").textContent = d.config_file.split(/[\\/]/).pop(); }
  }).catch(ex => { document.querySelector("main").innerHTML = `<p class="panel">${esc(ex.message)}</p>`; });
  loadStaff().catch(() => {}); loadAudit().catch(() => {});
})();
