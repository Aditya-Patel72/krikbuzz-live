/**
 * Over Predictions module (M4).
 */
window.KrikbuzzPredictions = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);
  let selectedBucket = "6-10";
  let currentMatchId = "demo";
  let currentInnings = 1;
  let currentOver = 0;

  function updateTargetOver(innings, legalBalls) {
    currentInnings = innings || 1;
    // Next unlocked over is strictly (current_over + 1)
    currentOver = Math.floor((legalBalls || 0) / 6) + 1;
    const label = document.getElementById("pred-target-over");
    if (label) label.textContent = `Innings ${currentInnings} · Over ${currentOver + 1} (index ${currentOver})`;
    const overInput = document.getElementById("pred-over-input");
    if (overInput && !overInput.dataset.userEdited) {
      overInput.value = String(currentOver);
    }
  }

  function init(matchId) {
    currentMatchId = matchId;
    const bucketBtns = document.querySelectorAll("[data-bucket]");
    bucketBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedBucket = btn.dataset.bucket;
        bucketBtns.forEach((b) => {
          b.classList.remove("border-[#00e676]", "bg-[#00e676]/15", "text-[#00e676]");
          b.classList.add("border-slate-700", "text-slate-300");
        });
        btn.classList.add("border-[#00e676]", "bg-[#00e676]/15", "text-[#00e676]");
        btn.classList.remove("border-slate-700", "text-slate-300");
      });
    });

    const overInput = document.getElementById("pred-over-input");
    if (overInput) {
      overInput.addEventListener("input", () => {
        overInput.dataset.userEdited = "true";
      });
    }

    const submitBtn = document.getElementById("pred-submit-btn");
    if (submitBtn) {
      submitBtn.addEventListener("click", submitPrediction);
    }

    loadMyPredictions();
  }

  async function submitPrediction() {
    const statusEl = document.getElementById("pred-status");
    if (!window.KrikbuzzAuth.isLoggedIn()) {
      window.KrikbuzzAPI.showToast("Please log in to submit a prediction.", "error");
      if (statusEl) statusEl.innerHTML = `<span class="text-rose-400">Please <a href="login.html" class="underline">log in</a> to predict.</span>`;
      return;
    }

    const overInput = document.getElementById("pred-over-input");
    const overVal = overInput ? parseInt(overInput.value, 10) : currentOver;
    const btn = document.getElementById("pred-submit-btn");
    if (btn) btn.disabled = true;

    try {
      const res = await window.KrikbuzzAPI.request(`/api/matches/${currentMatchId}/predictions`, {
        method: "POST",
        body: JSON.stringify({
          innings: currentInnings,
          over: overVal,
          bucket: selectedBucket,
        }),
      });
      window.KrikbuzzAPI.showToast(`Prediction locked: ${res.prediction.bucket} runs in Over ${overVal + 1}!`, "success");
      if (statusEl) statusEl.innerHTML = `<span class="text-[#00e676]">Prediction submitted for Over ${overVal + 1} (${esc(res.prediction.bucket)} runs).</span>`;
      loadMyPredictions();
    } catch (err) {
      window.KrikbuzzAPI.showToast(err.message, "error");
      if (statusEl) statusEl.innerHTML = `<span class="text-rose-400">${esc(err.message)}</span>`;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function loadMyPredictions() {
    const listEl = document.getElementById("my-predictions-list");
    if (!listEl) return;
    if (!window.KrikbuzzAuth.isLoggedIn()) {
      listEl.innerHTML = `<div class="text-xs text-slate-400">Log in to view your prediction history.</div>`;
      return;
    }
    try {
      const data = await window.KrikbuzzAPI.request(`/api/matches/${currentMatchId}/predictions`);
      const preds = data.predictions || [];
      if (!preds.length) {
        listEl.innerHTML = `<div class="text-xs text-slate-400">No predictions yet. Pick a bucket above!</div>`;
        return;
      }
      listEl.innerHTML = preds
        .map((p) => {
          const badge =
            p.points === null
              ? `<span class="text-amber-300 text-xs font-semibold">Pending</span>`
              : p.points === 10
              ? `<span class="text-[#00e676] text-xs font-bold">+10 pts</span>`
              : p.points === 3
              ? `<span class="text-sky-300 text-xs font-bold">+3 pts</span>`
              : `<span class="text-slate-400 text-xs">0 pts</span>`;
          return `
            <div class="flex items-center justify-between py-2 border-b border-slate-800/80 last:border-0 text-xs">
              <div>
                <span class="font-semibold text-white">Inn ${p.innings} · Over ${p.over + 1}</span>
                <span class="ml-2 px-1.5 py-0.5 rounded bg-slate-800 text-slate-200">${esc(p.bucket)}</span>
              </div>
              <div class="flex items-center gap-2">
                ${p.actual_runs !== null ? `<span class="text-slate-400">Actual: ${p.actual_runs}</span>` : ""}
                ${badge}
              </div>
            </div>
          `;
        })
        .join("");
    } catch (_) {
      listEl.innerHTML = `<div class="text-xs text-rose-400">Could not load predictions.</div>`;
    }
  }

  return { init, updateTargetOver, loadMyPredictions };
})();
