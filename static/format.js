// Shared display helpers for the staff pages: phone numbers people can read.
window.VD = window.VD || {};
// "+919000016802" -> "+91 90000 16802"; other formats are shown as they are.
VD.phone = (p) => {
  const s = String(p || "").replace(/\s+/g, "");
  const m = s.match(/^\+91(\d{5})(\d{5})$/);
  return m ? `+91 ${m[1]} ${m[2]}` : (p || "");
};
// An ISO timestamp as "Today, 9:20 AM" / "Yesterday, 6:05 PM" / "Mon 21 Dec, 11:40 AM".
VD.when = (iso) => {
  const d = new Date(iso), now = new Date();
  const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  const diff = Math.round((day(d) - day(now)) / 86400000);
  const time = d.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" }).replace(/^0/, "").toUpperCase();
  const name = diff === 0 ? "Today" : diff === -1 ? "Yesterday" : diff === 1 ? "Tomorrow"
    : d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
  return `${name}, ${time}`;
};
