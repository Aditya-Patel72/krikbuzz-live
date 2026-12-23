/**
 * User Profile JS.
 */
document.addEventListener("DOMContentLoaded", async () => {
  window.KrikbuzzAuth.renderNavAuth();
  const esc = window.KrikbuzzAuth.escapeHtml;

  if (!window.KrikbuzzAuth.isLoggedIn()) {
    window.location.href = "login.html";
    return;
  }

  try {
    const meRes = await window.KrikbuzzAPI.request("/api/auth/me");
    const u = meRes.user;
    document.getElementById("prof-name").textContent = u.name;
    document.getElementById("prof-email").textContent = u.email;
    document.getElementById("prof-role").textContent = u.role.toUpperCase();
    document.getElementById("prof-avatar").textContent = (u.name || "F").slice(0, 1).toUpperCase();
    if (u.created_at) {
      document.getElementById("prof-joined").textContent = new Date(u.created_at).toLocaleDateString();
    }
  } catch (err) {
    window.KrikbuzzAPI.showToast(err.message, "error");
  }

  try {
    const predRes = await window.KrikbuzzAPI.request("/api/matches/demo/predictions");
    const preds = predRes.predictions || [];
    const totalPoints = preds.reduce((acc, p) => acc + (p.points || 0), 0);
    const exact = preds.filter((p) => p.points === 10).length;
    document.getElementById("prof-points").textContent = String(totalPoints);
    document.getElementById("prof-total-preds").textContent = String(preds.length);
    document.getElementById("prof-exact-preds").textContent = String(exact);

    const tbody = document.getElementById("prof-preds-body");
    if (tbody) {
      tbody.innerHTML = preds.length
        ? preds
            .map(
              (p) => `
            <tr class="border-b border-slate-800/70 text-sm">
              <td class="py-2.5 px-3">Inn ${p.innings} · Over ${p.over + 1}</td>
              <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded bg-slate-800 text-slate-200 text-xs">${esc(p.bucket)}</span></td>
              <td class="py-2.5 px-3 text-slate-400">${p.actual_runs !== null ? `${p.actual_runs} (${esc(p.actual_bucket || "")})` : "Pending"}</td>
              <td class="py-2.5 px-3 text-right font-bold ${p.points === 10 ? "text-[#00e676]" : p.points === 3 ? "text-sky-300" : "text-slate-400"}">${p.points !== null ? `+${p.points}` : "—"}</td>
            </tr>`
            )
            .join("")
        : `<tr><td colspan="4" class="text-center py-6 text-slate-400 text-sm">You haven't made any predictions yet.</td></tr>`;
    }
  } catch (_) {}

  document.getElementById("prof-logout-btn")?.addEventListener("click", () => {
    window.KrikbuzzAuth.logout("index.html");
  });
});
