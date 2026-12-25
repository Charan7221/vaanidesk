// VaaniDesk public chat + voice client: chat by typing or talk by voice; actions appear as cards.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let CLINIC = new URLSearchParams(location.search).get("clinic") || "";
  const msgs = $("messages"), body = $("chatBody"), input = $("textInput"), sendBtn = $("sendBtn");
  const CHIPS = {
    "en-IN": ["Book an appointment tomorrow evening", "I need an OPD token for today", "My child has a fever, which doctor?", "Do I need to fast before a sugar test?"],
    "hi-IN": ["कल शाम डॉक्टर से मिलना है", "आज का OPD टोकन चाहिए", "क्या आप कैशलेस इंश्योरेंस लेते हैं?"],
    "te-IN": ["రేపు సాయంత్రం అపాయింట్‌మెంట్ కావాలి", "ఈరోజు OPD టోకెన్ కావాలి", "షుగర్ టెస్ట్ ముందు ఏమీ తినకూడదా?"],
  };

  // Words on the tap-able options, and what tapping one "says" for the caller, in the chosen language.
  const T = {
    "en-IN": { services: "Services & fees", doctors: "Doctors", timings: "Timings", mine: "My appointment",
      book: "Book", bookSvc: (n) => `I'd like to book a ${n}`, bookDoc: (d) => `Book an appointment with ${d}`,
      mineAsk: "I want to check my appointment", hours: "Opening hours", code: "Booking code",
      addCal: "Add to calendar", change: "Change time", cancel: "Cancel", copy: "Copy", copied: "Copied",
      changeSay: "I want to change the time of this appointment", cancelSay: "Please cancel this appointment",
      cancelAsk: "Cancel this appointment?", mute: "Mute", unmute: "Unmute", onCall: "On call",
      isFree: "is free", isTaken: "is taken · nearest free times", status: "Check status", confirmedNow: "Confirmed by the clinic", notConfirmed: "The clinic couldn't confirm this booking", confirmedNote: "Good news: the clinic has confirmed your booking.", notConfirmedNote: "The clinic couldn't confirm this booking. Please call them to pick another time.", nextDays: "Next free days", from: "from", daySay: (d, doc) => `${d}${doc ? " with " + doc : ""}, please`,
      yes: "Yes", no: "No, change it", noSay: "No, I want to change something", morning: "Morning", evening: "Evening",
      ynRe: /\b(shall i|should i|may i book|is (that|this) (right|correct|okay|ok)|correct|right|confirm|do you want me|would you like me|kar (du|doon|dun|dein|de)|theek hai|sahi hai|book karun|cheyana|cheyyana|cheyamantara|sarena|correct ena|kada)\b/i },
    "hi-IN": { services: "सेवाएँ और फ़ीस", doctors: "डॉक्टर", timings: "समय", mine: "मेरी अपॉइंटमेंट",
      book: "बुक करें", bookSvc: (n) => `मुझे ${n} बुक करना है`, bookDoc: (d) => `${d} के साथ अपॉइंटमेंट चाहिए`,
      mineAsk: "मुझे अपनी अपॉइंटमेंट देखनी है", hours: "क्लिनिक का समय", code: "बुकिंग कोड",
      addCal: "कैलेंडर में जोड़ें", change: "समय बदलें", cancel: "रद्द करें", copy: "कॉपी", copied: "कॉपी हो गया",
      changeSay: "मुझे इस अपॉइंटमेंट का समय बदलना है", cancelSay: "यह अपॉइंटमेंट रद्द कर दीजिए",
      cancelAsk: "यह अपॉइंटमेंट रद्द करें?", mute: "म्यूट", unmute: "अनम्यूट", onCall: "कॉल पर",
      isFree: "खाली है", isTaken: "बुक हो चुका है · सबसे नज़दीकी खाली समय", status: "स्थिति देखें", confirmedNow: "क्लिनिक ने कन्फ़र्म कर दिया", notConfirmed: "क्लिनिक यह बुकिंग कन्फ़र्म नहीं कर सका", confirmedNote: "अच्छी ख़बर: क्लिनिक ने आपकी बुकिंग कन्फ़र्म कर दी है।", notConfirmedNote: "क्लिनिक यह बुकिंग कन्फ़र्म नहीं कर सका। कृपया दूसरा समय लेने के लिए कॉल करें।", nextDays: "अगले खाली दिन", from: "से", daySay: (d, doc) => `${doc ? doc + " के साथ " : ""}${d} चाहिए`,
      yes: "हाँ", no: "नहीं, बदलना है", noSay: "नहीं, मुझे कुछ बदलना है", morning: "सुबह", evening: "शाम",
      ynRe: /(सही है|ठीक है|कर दूँ|कर दूं|बुक करूँ|बुक करूं|क्या मैं)/ },
    "te-IN": { services: "సేవలు & ఫీజులు", doctors: "డాక్టర్లు", timings: "సమయాలు", mine: "నా అపాయింట్‌మెంట్",
      book: "బుక్", bookSvc: (n) => `నాకు ${n} బుక్ చేయాలి`, bookDoc: (d) => `${d} గారితో అపాయింట్‌మెంట్ కావాలి`,
      mineAsk: "నా అపాయింట్‌మెంట్ చూడాలి", hours: "క్లినిక్ సమయాలు", code: "బుకింగ్ కోడ్",
      addCal: "క్యాలెండర్‌లో చేర్చండి", change: "సమయం మార్చండి", cancel: "రద్దు చేయండి", copy: "కాపీ", copied: "కాపీ అయింది",
      changeSay: "ఈ అపాయింట్‌మెంట్ సమయం మార్చాలి", cancelSay: "ఈ అపాయింట్‌మెంట్ రద్దు చేయండి",
      cancelAsk: "ఈ అపాయింట్‌మెంట్ రద్దు చేయాలా?", mute: "మ్యూట్", unmute: "అన్‌మ్యూట్", onCall: "కాల్‌లో",
      isFree: "ఖాళీగా ఉంది", isTaken: "బుక్ అయింది · దగ్గరలో ఖాళీ సమయాలు", status: "స్థితి చూడండి", confirmedNow: "క్లినిక్ కన్ఫర్మ్ చేసింది", notConfirmed: "క్లినిక్ ఈ బుకింగ్‌ను కన్ఫర్మ్ చేయలేకపోయింది", confirmedNote: "శుభవార్త: క్లినిక్ మీ బుకింగ్‌ను కన్ఫర్మ్ చేసింది.", notConfirmedNote: "క్లినిక్ ఈ బుకింగ్‌ను కన్ఫర్మ్ చేయలేకపోయింది. వేరే సమయం కోసం దయచేసి కాల్ చేయండి.", nextDays: "తదుపరి ఖాళీ రోజులు", from: "నుండి", daySay: (d, doc) => `${doc ? doc + " గారితో " : ""}${d} కావాలి`,
      yes: "అవును", no: "కాదు, మార్చాలి", noSay: "కాదు, నేను ఏదో మార్చాలి", morning: "ఉదయం", evening: "సాయంత్రం",
      ynRe: /(సరేనా|సరైనదేనా|కదా|చేయమంటారా|చేయనా|బుక్ చేయాలా)/ },
  };
  const t = () => T[lang()] || T["en-IN"];

  let cfg = { assistant: "Vaani", business: "", languages: ["en-IN", "hi-IN", "te-IN"], services: [], doctors: [] };
  let ws = null, mode = null, connecting = null, inCall = false, voiceReplies = true;
  let micCtx = null, micStream = null, micNode = null, playCtx = null, nextPlayTime = 0, active = [];
  let userBubble = null, botBubble = null, typingRow = null, lastRole = null, typedPending = null, greetedResolve = null;
  let consumed = 0;  // characters of the current reply already shown above an action card
  let muted = false, callStarted = 0, callTimerId = null;

  const lang = () => document.querySelector('input[name="lang"]:checked').value;
  const now = () => new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true }).toUpperCase();
  const scroll = () => { body.scrollTop = body.scrollHeight; };

  // ------------------------------------------------------------ config
  fetch(`/api/public-config${CLINIC ? "?clinic=" + encodeURIComponent(CLINIC) : ""}`).then(r => r.ok ? r.json() : Promise.reject())
    .then(c => {
      cfg = c;
      CLINIC = c.clinic;  // the server picks the clinic when the link doesn't name one
      const initial = (c.assistant || "V")[0].toUpperCase();
      document.title = `${c.assistant} · ${c.business}`;
      $("clinicName").textContent = c.business;
      $("agentName").textContent = $("headName").textContent = c.assistant;
      $("agentRole").textContent = `AI receptionist · ${c.business}`;
      document.querySelectorAll(".mini-avatar").forEach(a => (a.textContent = initial));
      $("welcomeTitle").textContent = `Hi! I'm ${c.assistant} from ${c.business}.`;
      if (c.emergency_number) $("emergency").textContent = c.emergency_number;
      if (c.access_code_required) $("codeField").hidden = false;
      if (c.phone_number) $("phoneLine").textContent = `Or call ${c.phone_number}`;
      document.querySelectorAll('input[name="lang"]').forEach(r => { r.closest("label").hidden = !c.languages.includes(r.value); });
      renderChips();
    }).catch(() => { $("welcomeText").textContent = "This clinic link isn't valid."; });

  const VIA = { whatsapp: "WhatsApp", sms: "SMS", email: "email" };
  function sentVia(r) {
    const ch = r.confirmation_channels || [];
    return ch.length ? "Sending by " + ch.map(c => VIA[c] || c).join(" + ") : null;
  }
  function renderChips() {
    $("chips").innerHTML = (CHIPS[lang()] || CHIPS["en-IN"]).map(x => `<button class="chip" type="button">${esc(x)}</button>`).join("");
    const svc = cfg.services || [];
    $("svcWrap").hidden = !svc.length;
    $("svcTitle").textContent = t().services;
    $("svcChips").innerHTML = svc.map(s => `<button class="chip" type="button" data-say="${esc(t().bookSvc(s.name))}">` +
      `${esc(s.name)}${s.price ? `<span class="price">${esc(s.price)}</span>` : ""}</button>`).join("");
    document.querySelectorAll("#quickbar .qb").forEach(b => { b.textContent = t()[b.dataset.q]; });
  }
  $("chips").onclick = (e) => { const b = e.target.closest(".chip"); if (b) sendText(b.textContent); };
  $("svcChips").onclick = (e) => { const b = e.target.closest("[data-say]"); if (b) sendText(b.dataset.say); };

  // Quick bar: answers that need no AI call (services, doctors, hours) appear instantly as tap-able cards.
  $("quickbar").onclick = (e) => {
    const b = e.target.closest(".qb");
    if (!b) return;
    const q = b.dataset.q, L = t();
    if (q === "services" && (cfg.services || []).length) {
      card("", "₹", esc(L.services), `<div class="opt-list">${cfg.services.map(s =>
        `<button class="opt" type="button" data-say="${esc(L.bookSvc(s.name))}"><b>${esc(s.name)}</b><span class="price">${esc(s.price || "")}</span></button>`).join("")}</div>`);
    } else if (q === "doctors" && (cfg.doctors || []).length) {
      card("", "🩺", esc(L.doctors), cfg.doctors.map(d =>
        `<div class="doc-line"><div><b>${esc(d.name)}</b><br><span>${esc(d.specialty || "")}</span></div>` +
        `<button class="slot" type="button" data-say="${esc(L.bookDoc(d.name))}">${esc(L.book)}</button></div>`).join(""));
    } else if (q === "timings" && cfg.hours) {
      card("", "🕘", esc(L.hours), `<div>${cfg.hours.split(/;\s*/).map(esc).join("<br>")}</div>` +
        (cfg.address ? `<span class="muted small">${esc(cfg.address)}</span>` : ""));
    } else if (q === "mine") {
      sendText(L.mineAsk);
    }
  };
  document.querySelectorAll('input[name="lang"]').forEach(r => r.onchange = renderChips);

  // ------------------------------------------------------------ state display
  function setState(state, text) {
    const wrap = $("orbWrap");
    wrap.className = "orb-wrap " + state;
    $("stateText").textContent = text;
    $("statePill").classList.toggle("live", state !== "idle");
    $("headSub").textContent = state === "idle" ? "Typically replies in about a second" : text;
  }
  setState("idle", "Ready to help");

  // ------------------------------------------------------------ messages
  function row(role, html, cls = "") {
    $("welcome").hidden = true;
    const cont = lastRole === role;
    lastRole = role;
    const r = document.createElement("div");
    r.className = `row ${role}${cont ? " cont" : ""}`;
    r.innerHTML = (role === "assistant" ? `<span class="mini-avatar">${esc((cfg.assistant || "V")[0])}</span>` : "") +
      `<div class="bubble ${cls}">${html}</div>`;
    msgs.appendChild(r);
    scroll();
    return r.querySelector(".bubble");
  }
  function setBubble(el, text, final) {
    el.innerHTML = esc(text) + (final ? `<span class="time">${now()}</span>` : "");
    el.classList.toggle("partial", !final);
    scroll();
  }
  function extra(html, cls) {
    $("welcome").hidden = true;
    const d = document.createElement("div");
    d.className = cls;
    d.innerHTML = html;
    msgs.appendChild(d);
    lastRole = null;
    scroll();
    return d;
  }
  const note = (text, bad = false) => extra(esc(text), "note" + (bad ? " bad" : ""));
  function showTyping() {
    if (typingRow) return;
    typingRow = document.createElement("div");
    typingRow.className = "row assistant";
    typingRow.innerHTML = `<span class="mini-avatar">${esc((cfg.assistant || "V")[0])}</span><div class="bubble typing"><i></i><i></i><i></i></div>`;
    msgs.appendChild(typingRow);
    setState(inCall && mode === "voice" ? "thinking" : "thinking", "Thinking…");
    scroll();
  }
  function hideTyping() { if (typingRow) { typingRow.remove(); typingRow = null; } }

  // ------------------------------------------------------------ cards for the receptionist's actions
  const card = (kind, icon, title, inner) => extra(`<div class="card-head"><span class="ic">${icon}</span>${title}</div><div class="card-body">${inner}</div>`, `card ${kind}`);
  const kv = (pairs) => `<dl class="kv2">${pairs.filter(p => p[1] != null && p[1] !== "").map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;
  // The nearest days that still have free slots: tap a day to ask for it (the receptionist then offers times).
  function nextDaysCard(days, doctor) {
    const L = t();
    card("", "🗓️", esc(L.nextDays + (doctor ? " · " + doctor : "")), `<div class="days">${days.map(d =>
      `<button class="day" type="button" data-say="${esc(L.daySay(d.day, doctor))}"><b>${esc(d.day)}</b>` +
      `<span>${esc(L.from)} ${esc(niceTime(d.first_times[0]))}</span></button>`).join("")}</div>`);
  }
  // Tapping a time says the day too ("Friday 28 Dec, 5:40 PM with Dr. Rao"), so the receptionist can't pick the wrong date.
  const dayLabel = (r) => { if (!r.date) return r.weekday || ""; const d = new Date(r.date + "T00:00:00");
    return `${r.weekday} ${d.getDate()} ${d.toLocaleString("en-IN", { month: "short" })}`; };
  function slotsHtml(times, doctor, day) {
    return `<div class="slots">${times.map(t => `<button class="slot" type="button" data-say="${esc(`${day ? day + ", " : ""}${niceTime(t)}${doctor ? " with " + doctor : ""}, please`)}">${esc(niceTime(t))}</button>`).join("")}</div>`;
  }
  function niceTime(t) { const [h, m] = t.split(":").map(Number); return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; }
  msgs.addEventListener("click", (e) => { const b = e.target.closest("[data-say]"); if (b) sendText(b.dataset.say); });

  // ------------------------------------------------------------ quick replies under a question
  // When the receptionist asks something with a few obvious answers, offer them as taps so the patient
  // doesn't have to type: the doctors it named, morning/evening, or yes/no for a read-back.
  function quickReplies(text) {
    clearQuickReplies();
    const last = text.split(/(?<=[.!?।])\s+/).filter(Boolean).pop() || "";
    if (!/[?？]\s*$/.test(last)) return;
    const L = t(), low = text.toLowerCase();
    let opts = [];
    const named = (cfg.doctors || []).filter(d => {
      const n = String(d.name || "").replace(/^dr\.?\s*/i, "").toLowerCase();
      return n && (low.includes(n) || n.split(/\s+/).some(w => w.length > 3 && low.includes(w)));
    });
    if (named.length >= 2) opts = named.map(d => [d.name, d.specialty || "", d.name]);
    else if ((/morning|सुबह|ఉదయం/i.test(text)) && (/evening|शाम|సాయంత్రం/i.test(text)))
      opts = [[L.morning, "", L.morning], [L.evening, "", L.evening]];
    else if (L.ynRe.test(last)) opts = [[L.yes, "", L.yes], [L.no, "", L.noSay]];
    if (!opts.length) return;
    extra(opts.map(([label, sub, say]) => `<button class="slot" type="button" data-say="${esc(say)}">${esc(label)}` +
      (sub ? `<span class="qr-sub">${esc(sub)}</span>` : "") + `</button>`).join(""), "quick-replies");
  }
  function clearQuickReplies() { msgs.querySelectorAll(".quick-replies").forEach(el => el.remove()); }

  // ------------------------------------------------------------ booking confirmation: code + actions
  const bookings = {};  // appointment id -> details, for "Add to calendar" and "Copy"
  function bookingCard(kind, icon, title, r, timeLabel) {
    const L = t();
    bookings[r.appointment_id] = r;
    const code = String(r.appointment_id || "").toUpperCase();
    const actions = `<div class="card-actions">` +
      (r.starts_at ? `<details class="cal-menu"><summary class="primary">${esc(L.addCal)}</summary><div class="cal-pop">` +
        `<a href="${esc(googleCalUrl(r))}" target="_blank" rel="noopener">Google Calendar</a>` +
        `<button type="button" data-ics="${esc(r.appointment_id)}">Apple / Outlook</button></div></details>` : "") +
      `<button type="button" data-say="${esc(L.changeSay)}">${esc(L.change)}</button>` +
      `<button type="button" class="danger" data-cancel="1">${esc(L.cancel)}</button>` +
      `<button type="button" data-copy="${esc(r.appointment_id)}">${esc(L.copy)}</button>` +
      (r.status_url ? `<a class="status-link" href="${esc(statusPath(r.status_url))}" target="_blank" rel="noopener">${esc(L.status)}</a>` : "") +
      `</div>`;
    const details = kv([["Doctor", r.provider], [timeLabel || "When", r.when], ["Fee", String(r.fee || "").replace(/ consultation fee$/, "")], ["Confirmation", sentVia(r)]])
      .replace("</dl>", `<dt>${esc(L.code)}</dt><dd class="code">${esc(code)}</dd></dl>`);  // one list, no gap
    const el = card(kind, icon, title, details + actions);
    if (r.pending_confirmation) watchStatus(r.appointment_id, el);
  }

  // ------------------------------------------------------------ pilot mode: the card turns green once staff confirm
  // (the patient may also have closed the chat: the status page and the clinic's message cover that case).
  const statusPath = (url) => { try { const u = new URL(url, location.href); return u.pathname + u.search; } catch (_) { return url; } };
  const watched = new Map();  // booking code -> card element
  let watchTimer = null;
  function watchStatus(code, el) {
    if (!code || !el) return;
    watched.set(code, el);
    if (!watchTimer) watchTimer = setInterval(checkStatuses, 15000);
  }
  async function checkStatuses() {
    for (const [code, el] of watched) {
      try {
        const q = cfg.clinic && cfg.clinic !== "default" ? `?c=${encodeURIComponent(cfg.clinic)}` : "";
        const r = await fetch(`/api/booking-status/${encodeURIComponent(code)}${q}`, { cache: "no-store" });
        if (!r.ok) continue;
        const d = await r.json();
        if (d.status === "pending") continue;
        watched.delete(code);
        const L = t(), ok = d.status === "confirmed";
        el.className = `card ${ok ? "ok" : "alert"} updated`;
        el.querySelector(".card-head").innerHTML = `<span class="ic">${ok ? "✓" : "!"}</span>${esc(ok ? L.confirmedNow : L.notConfirmed)}`;
        note(ok ? L.confirmedNote : L.notConfirmedNote, !ok);
      } catch (_) { /* try again next round */ }
    }
    if (!watched.size) { clearInterval(watchTimer); watchTimer = null; }
  }
  const icsTime = (iso) => new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
  const icsText = (s) => String(s || "").replace(/[\\;,]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
  const calTitle = (r) => `${r.pending_confirmation ? "Appointment request" : "Appointment"}${r.provider ? " with " + r.provider : ""}, ${cfg.business}`;
  const calNote = (r) => `${t().code}: ${String(r.appointment_id).toUpperCase()}` +
    (r.pending_confirmation ? "\nThe clinic will confirm this time." : "") + (cfg.clinic_phone ? "\nClinic: " + cfg.clinic_phone : "");
  // Google Calendar opens with the event filled in (no file to download): what most Android/Gmail users want.
  function googleCalUrl(r) {
    const q = new URLSearchParams({ action: "TEMPLATE", text: calTitle(r), dates: `${icsTime(r.starts_at)}/${icsTime(r.ends_at || r.starts_at)}`,
      details: calNote(r), location: cfg.address || "" });
    return `https://calendar.google.com/calendar/render?${q}`;
  }
  function downloadIcs(r) {
    const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//VaaniDesk//EN", "BEGIN:VEVENT",
      `UID:${r.appointment_id}@vaanidesk`, `DTSTAMP:${icsTime(new Date().toISOString())}`,
      `DTSTART:${icsTime(r.starts_at)}`, `DTEND:${icsTime(r.ends_at || r.starts_at)}`,
      `SUMMARY:${icsText(calTitle(r))}`, r.pending_confirmation ? "STATUS:TENTATIVE" : "STATUS:CONFIRMED",
      `LOCATION:${icsText(cfg.address)}`,
      `DESCRIPTION:${icsText(calNote(r))}`,
      "END:VEVENT", "END:VCALENDAR"];
    const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/calendar" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `appointment-${r.appointment_id}.ics` });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }
  msgs.addEventListener("click", async (e) => {
    const ics = e.target.closest("[data-ics]"), cp = e.target.closest("[data-copy]"), cx = e.target.closest("[data-cancel]");
    if (ics && bookings[ics.dataset.ics]) downloadIcs(bookings[ics.dataset.ics]);
    if (ics || e.target.closest(".cal-pop a")) { const m = e.target.closest("details.cal-menu"); if (m) m.open = false; }
    if (cx && confirm(t().cancelAsk)) sendText(t().cancelSay);
    if (cp && bookings[cp.dataset.copy]) {
      const r = bookings[cp.dataset.copy];
      const text = `${cfg.business}: ${r.provider ? r.provider + ", " : ""}${r.when}. ${t().code}: ${String(r.appointment_id).toUpperCase()}`;
      try { await navigator.clipboard.writeText(text); cp.textContent = t().copied; } catch (_) { prompt(t().copy, text); }
    }
  });

  function onTool(ev) {
    const a = ev.args || {}, r = ev.result || {};
    extra(esc(`⚙ ${ev.name}(${JSON.stringify(a)})\n→ ${JSON.stringify(r)}`), "step");
    switch (ev.name) {
      case "check_availability": {
        if (r.doctors) {
          const free = r.doctors.filter(d => d.available && d.available.length);
          if (free.length) card("", "🗓️", `Free times · ${r.weekday} ${r.date.slice(8)}/${r.date.slice(5, 7)}`,
            free.map(d => `<div><b>${esc(d.provider)}</b> <span class="muted small">${esc(d.specialty || "")}</span>${slotsHtml(d.available.slice(0, 6), d.provider, dayLabel(r))}</div>`).join(""));
        } else if (r.requested_time_free === true) {
          // the patient already picked this time: confirm it, don't show a new list to choose from
          note(`✓ ${dayLabel(r)}, ${r.requested_time}${r.provider ? " with " + r.provider : ""} ${t().isFree}`);
        } else if (r.requested_time_free === false && (r.nearest_free_times || []).length) {
          card("pending", "🗓️", esc(`${r.requested_time} ${t().isTaken}`), slotsHtml(r.nearest_free_times, r.provider, dayLabel(r)));
        } else if (r.available && r.available.length) {
          card("", "🗓️", `${esc(r.provider || "Free times")} · ${esc(r.weekday)}`, slotsHtml(r.available.slice(0, 8), r.provider, dayLabel(r)));
        }
        if ((r.next_free_days || []).length) nextDaysCard(r.next_free_days, r.provider);
        break;
      }
      case "book_appointment":
        if (r.booked) bookingCard(r.pending_confirmation ? "pending" : "ok", r.pending_confirmation ? "⏳" : "✓",
          r.pending_confirmation ? "Appointment requested · the clinic will confirm" : (r.updated ? "Appointment updated" : "Your appointment is booked"), r);
        break;
      case "reschedule_appointment":
        if (r.rescheduled) bookingCard("ok", "↻", "Appointment moved", r, "New time");
        else if (r.change_requested) bookingCard("pending", "⏳", "Change requested · your current appointment stays until the clinic confirms", r, "Requested time");
        break;
      case "cancel_appointment":
        if (r.cancelled) card("", "✕", "Appointment cancelled", kv([["Reference", r.appointment_id]]));
        break;
      case "get_opd_token":
        if (r.issued) card(r.pending_confirmation ? "pending" : "ok", "🎫", r.already_had_token ? "You already have this token" : (r.pending_confirmation ? "OPD token requested" : "OPD token"),
          `<div class="token-big"><b>${esc(r.token_number)}</b><div>${esc(r.doctor)}<div class="muted small">${esc(r.weekday)} · ${esc(r.session)}</div></div></div>` +
          kv([["Please arrive by", r.please_arrive_by], ["Estimated turn", r.estimated_turn], ["Patients ahead", r.patients_ahead],
              ["Fee", r.fee], ["Patient no.", r.patient_number], ["Confirmation", sentVia(r)]]) +
          (r.status_url ? `<div class="card-actions"><a class="status-link" href="${esc(statusPath(r.status_url))}" target="_blank" rel="noopener">${esc(t().status)}</a></div>` : ""));
        if (r.issued && r.pending_confirmation && r.token_id) watchStatus(r.token_id, msgs.lastElementChild);
        break;
      case "check_opd_status": {
        const t = (r.your_tokens || [])[0];
        if (t) card("", "🎫", `Your token ${t.token_number} · ${t.doctor}`, kv([["Now serving", t.now_serving ?? "not started"],
          ["Patients ahead", t.patients_ahead], ["Estimated turn", t.estimated_turn], ["Arrive by", t.please_arrive_by],
          ["Doctor late", t.doctor_running_late_minutes ? `${t.doctor_running_late_minutes} min` : null]]));
        else if (r.doctors) card("", "🏥", `OPD · ${r.weekday}`, r.doctors.map(d => d.sessions.map(s =>
          `<div class="doc-line"><b>${esc(d.doctor)}</b><span>${esc(s.label)} · ${s.cancelled ? "cancelled" : s.now_serving ? "now serving " + s.now_serving : s.ended ? "ended" : s.waiting + " waiting"}${s.delay_minutes ? " · " + s.delay_minutes + " min late" : ""}</span></div>`).join("")).join(""));
        break;
      }
      case "cancel_opd_token":
        if (r.cancelled) card("", "✕", `Token ${r.token_number} cancelled`, "");
        break;
      case "find_doctor":
        if (r.possible_emergency) card("alert", "!", `If this is happening now, call ${cfg.emergency_number || "108"}`, `<span>Signs like ${esc(r.possible_emergency.join(", "))} need emergency care.</span>`);
        if (r.department) card("", "🩺", `${esc(r.department)}`, (r.doctors || []).map(d =>
          `<div class="doc-line"><div><b>${esc(d.name)}</b><br><span>${esc(d.specialty)} · ${esc(d.consultation_fee)}</span></div>` +
          `<button class="slot" type="button" data-say="${esc(t().bookDoc(d.name))}">${esc(t().book)}</button></div>`).join("") +
          (r.follow_up ? `<span class="muted small">Follow-up: ${esc(r.follow_up)}</span>` : ""));
        break;
      case "search_clinic_knowledge":
        if ((r.citations || []).length) extra(`📄 Answered from ${r.citations.slice(0, 2).map(esc).join(" · ")}`, "source");
        break;
      case "request_callback":
        if (r.requested) card("ok", "☎", "The clinic will call you back", "<span>Your request is with the staff.</span>");
        break;
      case "transfer_to_human":
        if (r.emergency) card("alert", "!", `Emergency: call ${cfg.emergency_number || "108"} now`, "<span>Connecting you to the clinic staff as well.</span>");
        else note("Connecting you to the clinic staff…");
        break;
    }
  }

  // ------------------------------------------------------------ audio out (16 kHz PCM16)
  function playPcm(buf) {
    if (!voiceReplies) return;
    if (!playCtx) playCtx = new AudioContext({ sampleRate: 16000 });
    const i16 = new Int16Array(buf), f32 = new Float32Array(i16.length);
    for (let i = 0; i < i16.length; i++) f32[i] = i16[i] / 32768;
    const ab = playCtx.createBuffer(1, f32.length, 16000);
    ab.copyToChannel(f32, 0);
    const src = playCtx.createBufferSource();
    src.buffer = ab; src.connect(playCtx.destination);
    nextPlayTime = Math.max(nextPlayTime, playCtx.currentTime + 0.03);
    src.start(nextPlayTime); nextPlayTime += ab.duration;
    active.push(src);
    src.onended = () => { active = active.filter(s => s !== src); if (!active.length && inCall) setState(mode === "voice" ? "listening" : "idle", mode === "voice" ? "Listening…" : "Ready"); };
    setState("speaking", "Speaking…");
  }
  function stopPlayback() { active.forEach(s => { try { s.stop(); } catch (_) {} }); active = []; if (playCtx) nextPlayTime = playCtx.currentTime; }

  // ------------------------------------------------------------ server events
  function onEvent(ev) {
    switch (ev.type) {
      case "ready": break;
      case "user":
        if (typedPending !== null) { if (ev.final) typedPending = null; break; }  // typed: already shown
        if (!userBubble) userBubble = row("user", "", "partial");
        setBubble(userBubble, ev.text, ev.final);
        if (ev.final) { userBubble = null; showTyping(); }
        break;
      case "assistant": {
        hideTyping();
        const text = ev.text.slice(consumed).trim();
        if (text && !botBubble) botBubble = row("assistant", "", "partial");
        if (botBubble) setBubble(botBubble, text, ev.final);
        if (ev.final && text) quickReplies(text);
        if (ev.final && greetedResolve) {
          // The greeting opens the chat even if the patient tapped a quick option before it arrived.
          const r = botBubble && botBubble.closest(".row");
          if (r && r !== msgs.firstElementChild) { msgs.insertBefore(r, msgs.firstElementChild); r.classList.remove("cont"); }
          greetedResolve(); greetedResolve = null;
        }
        if (ev.final) { botBubble = null; consumed = 0; }
        if (ev.final) { if (!active.length) setState(inCall && mode === "voice" ? "listening" : "idle", inCall && mode === "voice" ? "Listening…" : "Ready"); }
        break;
      }
      case "tool":
        // close the "one moment" bubble so the answer appears below the card
        if (botBubble) { consumed += botBubble.textContent.length + 1; setBubble(botBubble, botBubble.textContent, true); botBubble = null; }
        onTool(ev); showTyping(); break;
      case "metrics": {
        const el = $("latency");
        el.textContent = `${(ev.latency_ms / 1000).toFixed(1)} s`;
        el.className = ev.latency_ms < 1500 ? "ok" : ev.latency_ms < 2500 ? "warn" : "bad";
        break;
      }
      case "interrupted": if (botBubble) { setBubble(botBubble, botBubble.textContent + " …", true); botBubble = null; }
        hideTyping(); if (inCall && mode === "voice") setState("listening", "Listening…"); break;
      case "listening": hideTyping(); if (inCall) setState(mode === "voice" ? "listening" : "idle", mode === "voice" ? "Listening…" : "Ready"); break;
      case "clear": stopPlayback(); break;
      case "hangup": note("The conversation has ended."); break;
      case "transfer": break;
      case "error": hideTyping(); note(ev.message, true); break;
      case "voice_unavailable":
        voiceDown = ev.message;
        if (inCall && mode === "voice") voiceToText();
        break;
    }
  }

  // ------------------------------------------------------------ connection
  function connect(wantMode) {
    if (ws && ws.readyState <= 1) return connecting || Promise.resolve();
    mode = wantMode;
    voiceReplies = wantMode === "voice" ? true : voiceReplies;
    $("voiceToggle").setAttribute("aria-pressed", String(voiceReplies));
    connecting = new Promise((resolve, reject) => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws/browser`);
      ws.binaryType = "arraybuffer";
      ws.onopen = () => ws.send(JSON.stringify({ type: "start", clinic: CLINIC || undefined, language: lang(),
        phone: $("phone").value.trim(), email: $("email").value.trim(), code: $("code").value }));
      ws.onmessage = (e) => {
        if (typeof e.data !== "string") return playPcm(e.data);
        const ev = JSON.parse(e.data);
        if (ev.type === "ready") { inCall = true; setState(mode === "voice" ? "listening" : "idle", mode === "voice" ? "Listening…" : "Ready"); updateButtons(); resolve(); }
        if (ev.type === "error" && !inCall) reject(new Error(ev.message));
        onEvent(ev);
      };
      ws.onclose = () => { finish(); reject(new Error("closed")); };
      ws.onerror = () => note("Connection problem. Please try again.", true);
    }).finally(() => { connecting = null; });
    return connecting;
  }

  // The voice service is down (e.g. out of credits): say so, stop the mic and carry on as a typed chat.
  let voiceDown = null;
  function voiceToText() {
    note(voiceDown, true);
    cleanupMic(); stopPlayback();
    mode = "text"; voiceReplies = false; $("voiceToggle").setAttribute("aria-pressed", "false");
    setState("idle", "Voice unavailable, please type");
    updateButtons();
    input.focus();
  }
  async function startVoice() {
    if (voiceDown) { note(voiceDown, true); input.focus(); return; }
    $("callBtn").disabled = true;
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
      micCtx = new AudioContext();
      await micCtx.audioWorklet.addModule("/static/mic-worklet.js");
    } catch (e) {
      note("Microphone not available, so you can type instead.", true);
      cleanupMic(); $("callBtn").disabled = false; return;
    }
    playCtx = playCtx || new AudioContext({ sampleRate: 16000 });
    if (inCall) {  // already chatting: keep the same conversation and switch it to voice
      mode = "voice"; voiceReplies = true; $("voiceToggle").setAttribute("aria-pressed", "true");
      setState("listening", "Listening…");
    } else {
      try { await connect("voice"); } catch (e) { cleanupMic(); $("callBtn").disabled = false; return; }
    }
    const src = micCtx.createMediaStreamSource(micStream);
    micNode = new AudioWorkletNode(micCtx, "mic-processor");
    micNode.port.onmessage = (e) => {
      // muted: keep the stream alive with silence (speech-to-text closes an idle stream), send no voice
      if (ws && ws.readyState === 1) ws.send(muted ? new ArrayBuffer(e.data.pcm.byteLength) : e.data.pcm);
      $("orb").style.transform = `scale(${1 + Math.min(0.22, e.data.level * 4)})`;
    };
    src.connect(micNode);
    $("callBtn").disabled = false;
    updateButtons();
  }

  function cleanupMic() {
    if (micNode) micNode.disconnect();
    if (micStream) micStream.getTracks().forEach(t => t.stop());
    if (micCtx) micCtx.close().catch(() => {});
    micNode = micStream = micCtx = null;
    $("orb").style.transform = "";
  }
  function endConversation(sendHangup = true) {
    if (sendHangup && ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hangup" }));
    if (ws) { try { ws.close(); } catch (_) {} }
    finish();
  }
  function finish() {
    const was = inCall;
    inCall = false; ws = null;
    cleanupMic(); hideTyping(); stopPlayback();
    botBubble = userBubble = null; typedPending = null;
    setState("idle", was ? "Conversation ended" : "Ready to help");
    updateButtons();
  }
  function tickTimer() {
    const s = Math.floor((Date.now() - callStarted) / 1000);
    $("callTimer").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }
  function updateButtons() {
    const live = inCall && mode === "voice";
    $("callExtra").hidden = !live;
    if (live && !callTimerId) { callStarted = Date.now(); tickTimer(); callTimerId = setInterval(tickTimer, 1000); }
    if (!live && callTimerId) { clearInterval(callTimerId); callTimerId = null; muted = false; }
    $("muteBtn").setAttribute("aria-pressed", String(muted));
    $("muteBtn").textContent = muted ? t().unmute : t().mute;
    const b = $("callBtn");
    b.classList.toggle("end", live);
    b.querySelector("span").textContent = live ? "End call" : "Start voice call";
    $("micBtn").classList.toggle("live", live);
    $("micBtn").title = live ? "End call" : "Voice call";
  }

  // ------------------------------------------------------------ sending text
  let greeted = null;  // resolves when the receptionist's greeting has arrived
  async function sendText(text) {
    text = (text || "").trim();
    if (!text) return;
    input.value = ""; autosize(); sendBtn.disabled = true;
    clearQuickReplies();
    stopPlayback();
    try {
      if (!inCall) {
        greeted = new Promise(r => { greetedResolve = r; setTimeout(r, 2500); });
        showTyping();
        await connect("chat");
        await greeted;  // show the greeting first, then the caller's message
      }
      typedPending = text;
      setBubble(row("user", ""), text, true);
      showTyping();
      ws.send(JSON.stringify({ type: "text", text }));
    } catch (e) {
      hideTyping(); typedPending = null;
      note(e.message && e.message !== "closed" ? e.message : "Couldn't connect. Please try again.", true);
    }
  }
  function autosize() { input.style.height = "auto"; input.style.height = Math.min(140, input.scrollHeight) + "px"; sendBtn.disabled = !input.value.trim(); }

  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendText(input.value); } });
  $("composer").onsubmit = (e) => { e.preventDefault(); sendText(input.value); };
  const toggleVoice = () => (inCall && mode === "voice" ? endConversation(true) : startVoice());
  $("callBtn").onclick = toggleVoice;
  $("muteBtn").onclick = () => { muted = !muted; updateButtons(); if (muted) setState("idle", t().mute); else setState("listening", "Listening…"); };
  $("micBtn").onclick = toggleVoice;
  $("voiceToggle").onclick = () => {
    voiceReplies = !voiceReplies;
    $("voiceToggle").setAttribute("aria-pressed", String(voiceReplies));
    if (!voiceReplies) stopPlayback();
  };
  $("stepsToggle").onclick = () => {
    const on = msgs.classList.toggle("show-steps");
    $("stepsToggle").setAttribute("aria-pressed", String(on));
  };
  $("newChat").onclick = () => {
    endConversation(true);
    msgs.innerHTML = ""; lastRole = null; $("welcome").hidden = false;
    setState("idle", "Ready to help");
  };
  // chat mode starts with voice replies off (typing is usually silent); the speaker button turns them on
  $("voiceToggle").setAttribute("aria-pressed", "false"); voiceReplies = false;
})();
