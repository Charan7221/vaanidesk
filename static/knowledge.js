// Knowledge base admin: list / upload / delete documents and test retrieval.
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = async (path, opts = {}) => {
    const r = await fetch(path, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
    return data;
  };

  async function load() {
    const d = await api("/api/knowledge");
    // Staff don't need search internals; keep them in a small "technical details" note.
    $("backend").innerHTML = `<summary>Technical details</summary>Search: keywords (BM25)` +
      (d.embedding_model ? ` + meaning search (${esc(d.embedding_model)}, ${esc(d.vector_backend)})` : `. Meaning search is off (no embedding model set).`);
    $("docs").innerHTML = d.documents.map(doc => `<tr>
        <td><b>${esc(doc.source)}</b></td>
        <td>${doc.origin === "upload" ? "Uploaded here" : "Built in (setup files)"}</td>
        <td>${doc.chunks}</td>
        <td class="row-actions">${doc.origin === "upload" ? `<button class="mini" data-del="${esc(doc.source)}">Delete</button>` : ""}</td>
      </tr>`).join("") || `<tr><td colspan="4" class="empty">No documents yet. Upload your fee list, insurance panel or clinic rules so the receptionist can answer from them.</td></tr>`;
    document.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
      if (!confirm(`Delete ${b.dataset.del}?`)) return;
      await api(`/api/knowledge/${encodeURIComponent(b.dataset.del)}`, { method: "DELETE" });
      load();
    });
  }

  $("upload").onsubmit = async (e) => {
    e.preventDefault();
    const file = $("file").files[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    $("uploadMsg").textContent = "Reading the document…";
    try {
      const r = await api("/api/knowledge", { method: "POST", body });
      $("uploadMsg").textContent = `Added ${r.source}. The receptionist can answer from it now.`;
      $("file").value = "";
      load();
    } catch (ex) { $("uploadMsg").textContent = ex.message; }
  };

  $("searchForm").onsubmit = async (e) => {
    e.preventDefault();
    const r = await api(`/api/knowledge/search?q=${encodeURIComponent($("q").value)}&k=3`);
    $("results").innerHTML = r.results.map((h, i) => `<div class="hit">
        <div class="small"><b>${esc(h.citation)}</b>${i === 0 ? ' <span class="badge ok">Best match</span>' : ""}</div>
        <div class="small muted">${esc(h.text)}</div></div>`).join("") || `<p class="muted">Nothing in your documents matches that. The receptionist would offer to have staff call the patient back.</p>`;
  };
  load().catch(e => ($("docs").innerHTML = `<tr><td colspan="4">${esc(e.message)}</td></tr>`));
})();
