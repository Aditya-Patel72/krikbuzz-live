/**
 * Real-time Fan Chat with AI moderation error handling (M5).
 */
window.KrikbuzzChat = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);
  let currentMatchId = "demo";
  const seenIds = new Set();

  function renderMessage(msg) {
    const timeStr = msg.created_at
      ? new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : "";
    return `
      <div class="kb-card-subtle px-3 py-2 kb-animate-in">
        <div class="flex items-center justify-between gap-2 mb-0.5">
          <span class="text-xs font-bold text-[#00e676]">${esc(msg.username || "Fan")}</span>
          <span class="text-[10px] text-slate-500">${esc(timeStr)}</span>
        </div>
        <p class="text-sm text-slate-200 break-words">${esc(msg.text)}</p>
      </div>
    `;
  }

  function appendMessage(msg) {
    const box = document.getElementById("chat-messages");
    if (!box || !msg || (msg.id && seenIds.has(msg.id))) return;
    if (seenIds.size === 0 && box.textContent.includes("No messages")) box.innerHTML = "";
    if (msg.id) seenIds.add(msg.id);
    const wrap = document.createElement("div");
    wrap.innerHTML = renderMessage(msg);
    box.appendChild(wrap.firstElementChild);
    box.scrollTop = box.scrollHeight;
  }

  async function loadHistory(matchId) {
    const box = document.getElementById("chat-messages");
    if (!box) return;
    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${matchId}/chat`);
      const msgs = data.messages || [];
      seenIds.clear();
      if (!msgs.length) {
        box.innerHTML = `<div class="text-center py-6 text-slate-400 text-xs">No messages yet. Say hello to fellow fans!</div>`;
        return;
      }
      msgs.forEach((m) => { if (m.id) seenIds.add(m.id); });
      box.innerHTML = msgs.map(renderMessage).join("");
      box.scrollTop = box.scrollHeight;
    } catch (_) {
      box.innerHTML = `<div class="text-center py-6 text-rose-400 text-xs">Could not load chat history.</div>`;
    }
  }

  async function sendMessage(e) {
    e.preventDefault();
    const input = document.getElementById("chat-input");
    const errEl = document.getElementById("chat-error");
    const btn = document.getElementById("chat-send-btn");
    if (!input) return;
    if (errEl) errEl.classList.add("hidden");

    if (!window.KrikbuzzAuth.isLoggedIn()) {
      if (errEl) {
        errEl.textContent = "Please log in to send chat messages.";
        errEl.classList.remove("hidden");
      }
      return;
    }

    const text = input.value.trim();
    if (!text) return;

    if (btn) btn.disabled = true;
    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${currentMatchId}/chat`, {
        method: "POST",
        body: JSON.stringify({ text }),
      });
      input.value = "";
      appendMessage(data.message);
    } catch (err) {
      const msg = err.status === 422
        ? `Blocked by moderation: ${err.message}`
        : err.status === 429
        ? `Slow down! ${err.message}`
        : err.message;
      if (errEl) {
        errEl.textContent = msg;
        errEl.classList.remove("hidden");
      }
      window.KrikbuzzAPI.showToast(msg, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function init(matchId) {
    currentMatchId = matchId;
    const form = document.getElementById("chat-form");
    if (form) form.addEventListener("submit", sendMessage);
    loadHistory(matchId);
  }

  return { init, appendMessage, loadHistory };
})();
