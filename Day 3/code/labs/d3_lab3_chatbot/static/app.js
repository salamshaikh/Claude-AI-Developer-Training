// Lab 3 frontend: plain JavaScript, no framework, no API key (the key stays on the server).
const els = {
  messages: document.getElementById("messages"), form: document.getElementById("composer"),
  input: document.getElementById("input"), send: document.getElementById("send"),
  newChat: document.getElementById("new-chat"), error: document.getElementById("error"),
  meta: document.getElementById("meta"),
};
let sessionId = sessionStorage.getItem("sessionId"); // survives a page refresh, not a new tab

function addMessage(role, text, extraClass = "") {
  const li = document.createElement("li");
  li.className = `msg ${role} ${extraClass}`.trim();
  li.textContent = text;            // textContent, NEVER innerHTML: model output is untrusted (XSS)
  els.messages.appendChild(li);
  li.scrollIntoView({ behavior: "smooth", block: "end" });
  return li;
}

function showError(text) { els.error.textContent = text; els.error.hidden = !text; }

async function api(path, options = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (res.status === 204) return null;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    // FastAPI returns {"detail": "..."} for our errors and {"detail": [...]} for 422 validation errors
    const detail = Array.isArray(body.detail) ? body.detail.map(d => d.msg).join("; ") : body.detail;
    const err = new Error(detail || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return body;
}

async function loadHistory() {
  if (!sessionId) return;
  try {
    const h = await api(`/api/sessions/${encodeURIComponent(sessionId)}/history`);
    h.messages.forEach(m => addMessage(m.role, m.content));
  } catch { sessionId = null; sessionStorage.removeItem("sessionId"); } // expired: start fresh
}

async function sendMessage(text, retried = false) {
  const typing = addMessage("assistant", "AsterBot is thinking…", "typing");
  els.send.disabled = true;
  try {
    const data = await api("/api/chat", { method: "POST", body: JSON.stringify({ session_id: sessionId, message: text }) });
    sessionId = data.session_id;
    sessionStorage.setItem("sessionId", sessionId);
    typing.remove();
    addMessage("assistant", data.reply);
    els.meta.textContent = `Turn ${data.turn} · ${data.usage.input_tokens} in / ${data.usage.output_tokens} out tokens`;
  } catch (err) {
    typing.remove();
    if (err.status === 404 && !retried) {        // session expired on the server: start again once
      sessionId = null; sessionStorage.removeItem("sessionId");
      return sendMessage(text, true);
    }
    showError(err.message || "Something went wrong. Please try again.");
  } finally {
    els.send.disabled = false;
    els.input.focus();
  }
}

els.form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = els.input.value.trim();
  if (!text) return;
  showError("");
  addMessage("user", text);
  els.input.value = "";
  sendMessage(text);
});

els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); els.form.requestSubmit(); }
});

els.newChat.addEventListener("click", async () => {
  if (sessionId) await api(`/api/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" }).catch(() => {});
  sessionId = null; sessionStorage.removeItem("sessionId");
  els.messages.replaceChildren(); els.meta.textContent = ""; showError("");
  addMessage("assistant", "New conversation started. How can I help?");
});

loadHistory().then(() => {
  if (!els.messages.children.length) addMessage("assistant", "Hello! I'm AsterBot. How can I help today?");
});
