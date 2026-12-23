/**
 * Ball-by-ball Commentary feed with live AI commentary updates.
 */
window.KrikbuzzCommentary = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);
  const itemsBySeq = new Map();

  function getBadge(ball) {
    if (ball.isWicket) return `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40">WICKET</span>`;
    if (ball.extrasType === "wide") return `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40">WIDE</span>`;
    if (ball.extrasType === "noball") return `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40">NO BALL</span>`;
    if (ball.batterRuns === 6) return `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">SIX!</span>`;
    if (ball.batterRuns === 4) return `<span class="px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-500/20 text-sky-300 border border-sky-500/40">FOUR!</span>`;
    return "";
  }

  function renderItem(ball) {
    const timeStr = ball.timestamp
      ? new Date(ball.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
      : "";
    const pill = window.KrikbuzzScoreboard.ballBadgeInfo(ball);
    return `
      <div id="comm-seq-${ball.seq}" class="kb-card-subtle p-3.5 flex gap-3 items-start kb-animate-in">
        <div class="flex flex-col items-center shrink-0">
          <span class="ball-pill ${pill.cls}">${esc(pill.label)}</span>
          <span class="text-[11px] text-slate-400 mt-1 font-mono">${ball.over}.${ball.ball}</span>
        </div>
        <div class="flex-1 min-w-0">
          <div class="flex flex-wrap items-center gap-2 mb-1">
            <span class="text-sm font-semibold text-white">${esc(ball.bowler || "Bowler")} to ${esc(ball.striker || "Batter")}</span>
            ${getBadge(ball)}
            <span class="text-[11px] text-slate-500 ml-auto font-mono">#${ball.seq} ${timeStr ? "· " + esc(timeStr) : ""}</span>
          </div>
          <p class="text-sm text-slate-300 leading-relaxed" data-comm-text>${esc(ball.commentary || `${ball.runs} run(s).`)}</p>
        </div>
      </div>
    `;
  }

  function setInitial(balls) {
    const container = document.getElementById("commentary-feed");
    if (!container) return;
    itemsBySeq.clear();
    if (!balls || !balls.length) {
      container.innerHTML = `<div class="text-center py-8 text-slate-400 text-sm">No deliveries yet. Waiting for live match updates...</div>`;
      return;
    }
    const sorted = [...balls].sort((a, b) => b.seq - a.seq);
    sorted.forEach((b) => itemsBySeq.set(b.seq, b));
    container.innerHTML = sorted.map(renderItem).join("");
  }

  function prependBall(ball) {
    const container = document.getElementById("commentary-feed");
    if (!container || itemsBySeq.has(ball.seq)) return;
    if (itemsBySeq.size === 0) container.innerHTML = "";
    itemsBySeq.set(ball.seq, ball);
    const wrapper = document.createElement("div");
    wrapper.innerHTML = renderItem(ball);
    container.prepend(wrapper.firstElementChild);
    while (container.children.length > 60) {
      container.removeChild(container.lastChild);
    }
  }

  function updateCommentary(evt) {
    if (!evt || typeof evt.seq !== "number") return;
    const row = document.getElementById(`comm-seq-${evt.seq}`);
    if (row) {
      const p = row.querySelector("[data-comm-text]");
      if (p) {
        p.textContent = evt.commentary;
        if (evt.source === "gemini") {
          p.classList.add("text-emerald-100");
        }
      }
    }
  }

  return { setInitial, prependBall, updateCommentary };
})();
