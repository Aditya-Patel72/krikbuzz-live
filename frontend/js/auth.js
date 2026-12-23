/**
 * Auth & session helper module.
 */
window.KrikbuzzAuth = (function () {
  function getUser() {
    try {
      const raw = localStorage.getItem("kb_user");
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function getToken() {
    return localStorage.getItem("kb_token") || "";
  }

  function isLoggedIn() {
    return Boolean(getToken() && getUser());
  }

  function saveSession(token, user) {
    localStorage.setItem("kb_token", token);
    localStorage.setItem("kb_user", JSON.stringify(user));
  }

  function logout(redirectUrl = "login.html") {
    localStorage.removeItem("kb_token");
    localStorage.removeItem("kb_user");
    window.location.href = redirectUrl;
  }

  function renderNavAuth(containerId = "nav-auth-area") {
    const el = document.getElementById(containerId);
    if (!el) return;
    const user = getUser();
    if (user && getToken()) {
      const adminLink =
        user.role === "admin"
          ? `<a href="admin.html" class="kb-btn-ghost px-3 py-1.5 text-sm font-medium text-amber-300 border-amber-400/30">Admin</a>`
          : "";
      el.innerHTML = `
        ${adminLink}
        <a href="profile.html" class="kb-btn-ghost px-3 py-1.5 text-sm font-medium flex items-center gap-2">
          <i class="bi bi-person-circle text-[#00e676]"></i>
          <span class="kb-hide-sm">${escapeHtml(user.name)}</span>
        </a>
        <button type="button" id="kb-logout-btn" class="kb-btn-ghost px-3 py-1.5 text-sm text-slate-300 hover:text-white">Logout</button>
      `;
      const btn = document.getElementById("kb-logout-btn");
      if (btn) btn.addEventListener("click", () => logout("index.html"));
    } else {
      el.innerHTML = `
        <a href="login.html" class="kb-btn-ghost px-3.5 py-1.5 text-sm font-medium">Log In</a>
        <a href="signup.html" class="kb-btn-primary px-3.5 py-1.5 text-sm inline-flex items-center">Sign Up</a>
      `;
    }
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  return { getUser, getToken, isLoggedIn, saveSession, logout, renderNavAuth, escapeHtml };
})();
