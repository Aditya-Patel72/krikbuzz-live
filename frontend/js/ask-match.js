/**
 * Ask the Match AI grounded Q&A interface (M6b).
 */
window.KrikbuzzAskMatch = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);
  let currentMatchId = "demo";

  function appendBubble(role, text, source = "") {
    const box = document.getElementById("ask-messages");
    if (!box) return;
    const isUser = role === "user";
    const div = document.createElement("div");
    div.className = `flex ${isUser ? "justify-end" : "justify-start"} kb-animate-in`;
    div.innerHTML = isUser
      ? `<div class="max-w-[85%] rounded-2xl rounded-tr-sm bg-[#00e676]/20 border border-[#00e676]/40 text-white px-3.5 py-2 text-sm">${esc(text)}</div>`
      : `<div class="max-w-[90%] rounded-2xl rounded-tl-sm bg-slate-800/90 border border-slate-700 text-slate-100 px-3.5 py-2.5 text-sm">
           <div class="text-[10px] uppercase tracking-wider text-[#00e676] font-bold mb-1">Match AI ${source ? `· ${esc(source)}` : ""}</div>
           <div>${esc(text)}</div>
         </div>`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function askQuestion(question) {
    const q = (question || "").trim();
    if (!q) return;
    appendBubble("user", q);

    const btn = document.getElementById("ask-send-btn");
    const input = document.getElementById("ask-input");
    if (btn) btn.disabled = true;
    if (input) input.value = "";

    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${currentMatchId}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      appendBubble("ai", data.answer || "No answer available.", data.source || "verified");
    } catch (err) {
      appendBubble("ai", `Unable to retrieve match data right now: ${err.message}`, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function init(matchId) {
    currentMatchId = matchId;
    const form = document.getElementById("ask-form");
    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const input = document.getElementById("ask-input");
        if (input) askQuestion(input.value);
      });
    }
    document.querySelectorAll("[data-suggested-q]").forEach((btn) => {
      btn.addEventListener("click", () => askQuestion(btn.dataset.suggestedQ));
    });
  }

  return { init, askQuestion };
})();
