// Patient's booking status page: shows "waiting for the clinic" / "confirmed" / "cancelled" and refreshes
// itself while the clinic hasn't decided yet.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const code = location.pathname.split("/").filter(Boolean).pop() || "";
  const clinic = new URLSearchParams(location.search).get("c");
  const api = `/api/booking-status/${encodeURIComponent(code)}${clinic ? "?c=" + encodeURIComponent(clinic) : ""}`;
  const TEXT = {
    pending: ["Waiting for the clinic to confirm", "The clinic checks every request. This page updates by itself, so you can keep it open or come back later."],
    confirmed: ["Confirmed", "Your booking is confirmed. Please arrive 10 minutes early."],
    done: ["Visit completed", "Thank you for visiting."],
    cancelled: ["Cancelled", "This booking was cancelled or couldn't be confirmed. Please call the clinic to book another time."],
  };
  let timer = null;

  async function load() {
    let d;
    try {
      const r = await fetch(api, { cache: "no-store" });
      if (r.status === 404) return show404();
      if (!r.ok) throw new Error(r.status);
      d = await r.json();
    } catch (_) {
      $("hint").textContent = "Couldn't check right now. We'll try again in a moment.";
      return schedule(30000);
    }
    document.title = `${TEXT[d.status][0]} · ${d.clinic}`;
    $("clinic").textContent = d.clinic;
    $("card").className = `bk-card ${d.status}`;
    $("statusText").textContent = TEXT[d.status][0];
    $("hint").textContent = TEXT[d.status][1];
    const rows = [["Patient", d.patient], ["Doctor", d.doctor], [d.kind === "token" ? "Session" : "When", d.when],
                  ["Booking code", code.toUpperCase()]];
    $("details").innerHTML = (d.kind === "token" ? `<dt>Token</dt><dd class="big">${esc(d.number)}</dd>` : "") +
      rows.filter(r => r[1]).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
    $("details").hidden = false;
    const phone = d.clinic_phone ? `<a class="${d.status === "cancelled" ? "primary" : ""}" href="tel:${esc(d.clinic_phone)}">Call the clinic</a>` : "";
    const map = d.address ? `<a href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(d.clinic + ", " + d.address)}" target="_blank" rel="noopener">Directions</a>` : "";
    $("actions").innerHTML = phone + map;
    $("foot").textContent = d.address || "";
    if (d.status === "pending") schedule(20000); else clearTimeout(timer);
  }
  function schedule(ms) { clearTimeout(timer); timer = setTimeout(load, document.hidden ? ms * 3 : ms); }
  function show404() {
    $("card").className = "bk-card cancelled";
    $("statusText").textContent = "Booking not found";
    $("hint").textContent = "Please check the link, or call the clinic.";
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && $("card").classList.contains("pending")) load(); });
  load();
})();
