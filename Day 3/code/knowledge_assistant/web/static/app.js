// Knowledge Assistant v3.0 frontend. Plain JavaScript; every model output is rendered with
// textContent (never innerHTML) because it is untrusted text.
const $ = (id) => document.getElementById(id);
let sessionId = sessionStorage.getItem("kaSession");

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  if (res.status === 204) return null;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map(d => d.msg).join("; ") : body.detail;
    const e = new Error(detail || `HTTP ${res.status}`); e.status = res.status; throw e;
  }
  return body;
}
const postJSON = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

async function ensureSession() {
  if (sessionId) {
    try { await api(`/api/sessions/${sessionId}/history`); return; } catch { /* expired */ }
  }
  sessionId = (await api("/api/sessions", { method: "POST" })).session_id;
  sessionStorage.setItem("kaSession", sessionId);
}

function showError(msg) { $("error").textContent = msg || ""; $("error").hidden = !msg; }

function addMessage(role, text, sources = [], cls = "") {
  const li = document.createElement("li");
  li.className = `msg ${role} ${cls}`.trim();
  li.textContent = text;
  if (sources.length) {
    const s = document.createElement("span");
    s.className = "sources";
    s.textContent = "Sources: " + sources.join(" · ");
    li.appendChild(s);
  }
  $("messages").appendChild(li);
  li.scrollIntoView({ block: "end" });
  return li;
}

async function refreshDocs() {
  const docs = await api(`/api/sessions/${sessionId}/documents`);
  const ul = $("docs"); ul.replaceChildren();
  for (const d of docs) {
    const li = document.createElement("li"); li.className = "doc";
    const name = document.createElement("div"); name.className = "name"; name.textContent = d.name;
    const info = document.createElement("div"); info.className = "info";
    info.textContent = `${d.kind}${d.pages ? ` · ${d.pages} page(s)` : ""} · ${d.size_kb} KB${d.scanned ? " · scanned" : ""}${d.category ? ` · ${d.category}` : ""}`;
    const actions = document.createElement("div"); actions.className = "actions";
    const pick = document.createElement("input"); pick.type = "checkbox"; pick.checked = true; pick.value = d.id;
    pick.title = "Use in 'My documents' answers"; pick.className = "doc-pick";
    actions.append(pick,
      button("Summarise", () => docAction(d.id, "summary", r => r.summary)),
      button("Extract", () => docAction(d.id, "extract", r => JSON.stringify(r, null, 2))),
      button("Remove", async () => { await api(`/api/sessions/${sessionId}/documents/${d.id}`, { method: "DELETE" }); refreshDocs(); }));
    li.append(name, info, actions); ul.appendChild(li);
  }
}

function button(label, onClick) {
  const b = document.createElement("button"); b.type = "button"; b.className = "small"; b.textContent = label;
  b.addEventListener("click", async () => { b.disabled = true; try { await onClick(); } catch (e) { showError(e.message); } finally { b.disabled = false; } });
  return b;
}

async function docAction(docId, action, render) {
  const out = $("doc-output"); out.hidden = false; out.textContent = "Working…";
  const r = await api(`/api/sessions/${sessionId}/documents/${docId}/${action}`, { method: "POST" });
  out.textContent = render(r);
  if (action === "extract") refreshDocs();
}

$("upload-form").addEventListener("submit", async (e) => {
  e.preventDefault(); showError("");
  const file = $("file").files[0]; if (!file) return;
  const form = new FormData(); form.append("file", file);
  try { await api(`/api/sessions/${sessionId}/documents`, { method: "POST", body: form }); $("file").value = ""; await refreshDocs(); }
  catch (err) { showError(err.message); }
});

$("composer").addEventListener("submit", async (e) => {
  e.preventDefault(); showError("");
  const text = $("input").value.trim(); if (!text) return;
  const mode = document.querySelector("input[name=mode]:checked").value;
  const docIds = [...document.querySelectorAll(".doc-pick:checked")].map(x => x.value);
  addMessage("user", text); $("input").value = ""; $("send").disabled = true;
  const typing = addMessage("assistant", "Thinking…", [], "typing");
  try {
    const r = await postJSON("/api/chat", { session_id: sessionId, message: text, mode, doc_ids: docIds });
    typing.remove(); addMessage("assistant", r.reply, r.sources || []);
  } catch (err) {
    typing.remove();
    if (err.status === 404) { sessionStorage.removeItem("kaSession"); sessionId = null; await ensureSession(); }
    showError(err.message);
  } finally { $("send").disabled = false; $("input").focus(); }
});

$("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("composer").requestSubmit(); } });

$("new-chat").addEventListener("click", async () => {
  if (sessionId) await api(`/api/sessions/${sessionId}`, { method: "DELETE" }).catch(() => {});
  sessionStorage.removeItem("kaSession"); sessionId = null;
  $("messages").replaceChildren(); $("doc-output").hidden = true; showError("");
  await ensureSession(); await refreshDocs();
  addMessage("assistant", "New conversation. Upload documents or ask about company policies.");
});

(async () => {
  await ensureSession();
  const h = await api(`/api/sessions/${sessionId}/history`);
  for (const t of h.transcript) { const [q, a] = t.split("\nA: "); addMessage("user", q.replace(/^Q \(\w+\): /, "")); addMessage("assistant", a); }
  await refreshDocs();
  const v = await api("/api/health"); $("version").textContent = `Aster Freight Ltd · v${v.version} · ${v.model}`;
  if (!h.transcript.length) addMessage("assistant", "Hello! Ask about company policies, or upload a document and switch to 'My documents'.");
})();
