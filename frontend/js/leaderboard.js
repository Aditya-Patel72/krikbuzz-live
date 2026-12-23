/**
 * Leaderboard renderer (M4).
 */
window.KrikbuzzLeaderboard = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);

  function render(rows) {
    const tbody = document.getElementById("leaderboard-body");
    if (!tbody) return;
    if (!rows || !rows.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="text-center py-6 text-slate-400 text-sm">No scored predictions yet. Complete an over to populate the leaderboard!</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map((r) => {
        const medal =
          r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : `#${r.rank}`;
        return `
          <tr class="border-b border-slate-800/70 hover:bg-white/[0.02]">
            <td class="py-2.5 px-3 font-bold ${r.rank <= 3 ? "text-[#00e676]" : "text-slate-300"}">${medal}</td>
            <td class="py-2.5 px-3 text-white font-medium">${esc(r.username)}</td>
            <td class="py-2.5 px-3 text-right font-bold text-[#00e676]">${r.points}</td>
            <td class="py-2.5 px-3 text-right text-slate-300">${r.correct_predictions}/${r.total_predictions}</td>
            <td class="py-2.5 px-3 text-right text-slate-300">${r.accuracy}%</td>
          </tr>
        `;
      })
      .join("");
  }

  async function load(matchId) {
    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${matchId}/leaderboard`);
      render(data.leaderboard || []);
    } catch (_) {
      const tbody = document.getElementById("leaderboard-body");
      if (tbody) tbody.innerHTML = `<tr><td colspan="5" class="text-center py-6 text-rose-400 text-sm">Failed to load leaderboard.</td></tr>`;
    }
  }

  return { load, render };
})();
