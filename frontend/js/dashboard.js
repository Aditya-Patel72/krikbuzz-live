/**
 * Main Dashboard orchestrator.
 */
document.addEventListener("DOMContentLoaded", async () => {
  window.KrikbuzzAuth.renderNavAuth();

  const params = new URLSearchParams(window.location.search);
  const matchId = params.get("matchId") || window.KRIKBUZZ_CONFIG.DEFAULT_MATCH_ID;

  // Tab switching for right-hand interactive panel
  const tabBtns = document.querySelectorAll("[data-tab-target]");
  const tabPanels = document.querySelectorAll("[data-tab-panel]");
  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tabTarget;
      tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
      tabPanels.forEach((p) => p.classList.toggle("hidden", p.dataset.tabPanel !== target));
    });
  });

  function updateConnectionStatus(state, label) {
    const badge = document.getElementById("ws-status-badge");
    const text = document.getElementById("ws-status-text");
    if (!badge || !text) return;
    text.textContent = label;
    badge.className = "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ";
    if (state === "live") {
      badge.className += "bg-emerald-500/15 text-emerald-300 border-emerald-500/35";
    } else if (state === "reconnecting" || state === "connecting") {
      badge.className += "bg-amber-500/15 text-amber-300 border-amber-500/35";
    } else {
      badge.className += "bg-rose-500/15 text-rose-300 border-rose-500/35";
    }
  }

  function renderInningsSummary(summary) {
    const card = document.getElementById("innings-summary-card");
    const text = document.getElementById("innings-summary-text");
    const list = document.getElementById("innings-summary-highlights");
    if (!card || !text || !list || !summary) return;
    card.classList.remove("hidden");
    text.textContent = summary.summary || "";
    const esc = window.KrikbuzzAuth.escapeHtml;
    list.innerHTML = (summary.highlights || [])
      .map((h) => `<li class="flex gap-2 items-start"><i class="bi bi-check-circle-fill text-[#00e676] mt-0.5"></i><span>${esc(h)}</span></li>`)
      .join("");
  }

  async function loadInitialMatch() {
    const errBox = document.getElementById("dashboard-error");
    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${matchId}`);
      const match = data.match;
      window.KrikbuzzScoreboard.renderFromMatch(match);

      const sb = match.scoreboard || {};
      window.KrikbuzzPredictions.updateTargetOver(sb.innings || match.current_innings || 1, sb.legal_balls || 0);

      // Load recent ball history for commentary feed
      const ballsRes = await window.KrikbuzzAPI.request(`/api/matches/${matchId}/balls?since=0&limit=50`);
      window.KrikbuzzCommentary.setInitial(ballsRes.balls || []);

      // Load summary if available
      const sumRes = await window.KrikbuzzAPI.request(`/api/matches/${matchId}/summary`);
      if (sumRes.summaries && sumRes.summaries.length) {
        renderInningsSummary(sumRes.summaries[sumRes.summaries.length - 1]);
      }

      if (errBox) errBox.classList.add("hidden");
    } catch (err) {
      if (errBox) {
        errBox.textContent = `Could not load match data: ${err.message}`;
        errBox.classList.remove("hidden");
      }
    }
  }

  // Initialize modules
  window.KrikbuzzPredictions.init(matchId);
  window.KrikbuzzLeaderboard.load(matchId);
  window.KrikbuzzChat.init(matchId);
  window.KrikbuzzAskMatch.init(matchId);

  await loadInitialMatch();

  // Connect WebSocket / Socket.IO with automatic reconnect & replay
  window.KrikbuzzSocket.connect(matchId, {
    onStatus: updateConnectionStatus,
    onBall: (ball) => {
      window.KrikbuzzScoreboard.applyBallEvent(ball);
      window.KrikbuzzCommentary.prependBall(ball);
      const parts = String(ball.overs || "0.0").split(".");
      const legalBalls = (parseInt(parts[0] || "0", 10) * 6) + parseInt(parts[1] || "0", 10);
      window.KrikbuzzPredictions.updateTargetOver(ball.innings || 1, legalBalls);
    },
    onCommentary: (evt) => window.KrikbuzzCommentary.updateCommentary(evt),
    onChat: (msg) => window.KrikbuzzChat.appendMessage(msg),
    onLeaderboard: (data) => {
      if (data && data.leaderboard) {
        window.KrikbuzzLeaderboard.render(data.leaderboard);
        window.KrikbuzzPredictions.loadMyPredictions();
      }
    },
    onSummary: (data) => renderInningsSummary(data),
    onSynced: () => {
      loadInitialMatch().catch(() => {});
    },
  });
});
