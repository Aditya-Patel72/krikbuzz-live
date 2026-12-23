/**
 * API & Toast helper module.
 */
window.KrikbuzzAPI = (function () {
  const getBase = () => window.KRIKBUZZ_CONFIG.API_BASE_URL.replace(/\/$/, "");

  function getToken() {
    return localStorage.getItem("kb_token") || "";
  }

  function showToast(message, type = "info") {
    let container = document.getElementById("kb-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "kb-toast-container";
      container.setAttribute("role", "status");
      container.setAttribute("aria-live", "polite");
      document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `kb-toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.25s ease";
      setTimeout(() => toast.remove(), 260);
    }, 3500);
  }

  async function request(path, options = {}) {
    const headers = Object.assign(
      { "Content-Type": "application/json" },
      options.headers || {}
    );
    const token = getToken();
    if (token && !headers.Authorization) {
      headers.Authorization = `Bearer ${token}`;
    }

    const res = await fetch(`${getBase()}${path}`, {
      ...options,
      headers,
    });

    let data = {};
    try {
      data = await res.json();
    } catch (_) {
      data = {};
    }

    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  return { request, showToast, getToken };
})();
