/**
 * Admin Dashboard JS — protected server-side and client-side.
 */
document.addEventListener("DOMContentLoaded", async () => {
  window.KrikbuzzAuth.renderNavAuth();
  const esc = window.KrikbuzzAuth.escapeHtml;
  const user = window.KrikbuzzAuth.getUser();
  const gateEl = document.getElementById("admin-gate");
  const panelEl = document.getElementById("admin-panel");

  if (!user || user.role !== "admin") {
    if (gateEl) gateEl.classList.remove("hidden");
    if (panelEl) panelEl.classList.add("hidden");
    return;
  }

  if (gateEl) gateEl.classList.add("hidden");
  if (panelEl) panelEl.classList.remove("hidden");

  async function refreshStatus() {
    try {
      const data = await window.KrikbuzzAPI.request("/api/admin/status");
      document.getElementById("adm-users-count").textContent = String(data.users_count ?? 0);
      document.getElementById("adm-matches-count").textContent = String((data.matches || []).length);

      const sim = (data.simulators || []).find((s) => s.match_id === "demo");
      const simStatus = document.getElementById("adm-sim-status");
      const simSeq = document.getElementById("adm-sim-seq");
      if (simStatus) {
        simStatus.textContent = sim && sim.is_running ? "RUNNING" : "PAUSED";
        simStatus.className = sim && sim.is_running ? "text-[#00e676] font-bold" : "text-amber-300 font-bold";
      }
      if (simSeq) simSeq.textContent = `SEQ #${sim ? sim.current_seq : 0}`;

      const eventsBody = document.getElementById("adm-events-body");
      if (eventsBody) {
        const events = data.recent_events || [];
        eventsBody.innerHTML = events.length
          ? events
              .map(
                (e) => `
              <tr class="border-b border-slate-800/70 text-xs">
                <td class="py-2 px-3 font-mono text-[#00e676]">#${e.seq}</td>
                <td class="py-2 px-3 text-slate-300">${esc(e.match_id)}</td>
                <td class="py-2 px-3 text-white font-semibold">${esc(e.event_type)}</td>
                <td class="py-2 px-3 text-slate-400 font-mono truncate max-w-xs">${esc(JSON.stringify(e.payload).slice(0, 90))}</td>
              </tr>`
              )
              .join("")
          : `<tr><td colspan="4" class="text-center py-6 text-slate-400 text-sm">No events recorded yet.</td></tr>`;
      }
    } catch (err) {
      window.KrikbuzzAPI.showToast(err.message, "error");
    }
  }

  async function triggerDelivery(payload) {
    try {
      const res = await window.KrikbuzzAPI.request("/api/matches/demo/simulate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      window.KrikbuzzAPI.showToast(
        `Simulated SEQ #${res.ball.seq}: ${res.ball.totalScore}/${res.ball.wickets} (${res.ball.overs})`,
        "success"
      );
      refreshStatus();
    } catch (err) {
      window.KrikbuzzAPI.showToast(err.message, "error");
    }
  }

  document.getElementById("adm-toggle-btn")?.addEventListener("click", async () => {
    try {
      const res = await window.KrikbuzzAPI.request("/api/admin/simulator/demo/toggle", {
        method: "POST",
        body: JSON.stringify({}),
      });
      window.KrikbuzzAPI.showToast(
        `Simulator ${res.simulator.is_running ? "RESUMED" : "PAUSED"}.`,
        "info"
      );
      refreshStatus();
    } catch (err) {
      window.KrikbuzzAPI.showToast(err.message, "error");
    }
  });

  document.getElementById("adm-refresh-btn")?.addEventListener("click", refreshStatus);

  document.querySelectorAll("[data-sim-payload]").forEach((btn) => {
    btn.addEventListener("click", () => {
      try {
        triggerDelivery(JSON.parse(btn.dataset.simPayload));
      } catch (_) {}
    });
  });

  refreshStatus();
});
