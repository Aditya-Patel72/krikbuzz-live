/**
 * Krikbuzz Live — Shared Static Header & Footer Layout
 * Renders the exact same header and footer across every page.
 */
(function () {
  function getCurrentPage() {
    const path = (window.location.pathname || "").split("/").pop();
    return path || "index.html";
  }

  function navLink(href, label, currentPage, hashMatch) {
    const isActive =
      currentPage === href ||
      (hashMatch && currentPage === "dashboard.html" && window.location.hash === hashMatch);
    const cls = isActive
      ? "text-[#00e676] font-semibold"
      : "text-slate-300 hover:text-[#00e676]";
    const targetHref = hashMatch ? `dashboard.html${hashMatch}` : href;
    return `<a href="${targetHref}" class="${cls} transition whitespace-nowrap">${label}</a>`;
  }

  function renderHeader() {
    const mount = document.getElementById("kb-header");
    if (!mount) return;
    const page = getCurrentPage();

    mount.innerHTML = `
      <header class="sticky top-0 z-40 w-full backdrop-blur-md bg-[#050b18]/90 border-b border-slate-800/80">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <a href="index.html" class="flex items-center gap-2.5 text-white font-extrabold tracking-tight text-lg shrink-0">
            <span class="w-9 h-9 rounded-xl bg-[#00e676]/15 border border-[#00e676]/40 flex items-center justify-center text-[#00e676]">
              <i class="bi bi-broadcast"></i>
            </span>
            <span>KRIKBUZZ <span class="kb-neon-text">LIVE</span></span>
          </a>

          <nav aria-label="Primary navigation" class="hidden md:flex items-center gap-6 text-sm font-medium">
            ${navLink("index.html", "Home", page)}
            ${navLink("dashboard.html", "Live Match", page)}
            ${navLink("dashboard.html#predictions", "Predictions", page, "#predictions")}
            ${navLink("dashboard.html#ask", "Ask AI", page, "#ask")}
            ${navLink("profile.html", "Profile", page)}
          </nav>

          <div class="flex items-center gap-2.5 shrink-0">
            <div id="nav-auth-area" class="flex items-center gap-2"></div>
            <button type="button" id="kb-mobile-menu-btn" aria-label="Toggle navigation menu" aria-expanded="false"
              class="md:hidden kb-btn-ghost w-9 h-9 flex items-center justify-center text-slate-200">
              <i class="bi bi-list text-xl"></i>
            </button>
          </div>
        </div>

        <nav id="kb-mobile-nav" aria-label="Mobile navigation"
          class="hidden md:hidden border-t border-slate-800/80 bg-[#050b18] px-4 py-3 flex flex-col gap-2.5 text-sm font-medium">
          ${navLink("index.html", "Home", page)}
          ${navLink("dashboard.html", "Live Match", page)}
          ${navLink("dashboard.html#predictions", "Predictions", page, "#predictions")}
          ${navLink("dashboard.html#ask", "Ask AI", page, "#ask")}
          ${navLink("profile.html", "Profile", page)}
        </nav>
      </header>
    `;

    const mobileBtn = document.getElementById("kb-mobile-menu-btn");
    const mobileNav = document.getElementById("kb-mobile-nav");
    if (mobileBtn && mobileNav) {
      mobileBtn.addEventListener("click", () => {
        const isHidden = mobileNav.classList.toggle("hidden");
        mobileBtn.setAttribute("aria-expanded", String(!isHidden));
      });
    }
  }

  function renderFooter() {
    const mount = document.getElementById("kb-footer");
    if (!mount) return;
    mount.innerHTML = `
      <footer class="w-full border-t border-slate-800/80 bg-[#050b18]/90 mt-auto">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 py-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-400">
          <div class="flex items-center gap-2 text-slate-300 font-bold tracking-tight">
            <span class="w-6 h-6 rounded-md bg-[#00e676]/15 border border-[#00e676]/40 flex items-center justify-center text-[#00e676] text-[11px]">
              <i class="bi bi-broadcast"></i>
            </span>
            <span>KRIKBUZZ <span class="kb-neon-text">LIVE</span></span>
            <span class="text-slate-600 font-normal ml-1">© 2026</span>
          </div>

          <div class="flex flex-wrap items-center justify-center gap-x-5 gap-y-2">
            <a href="index.html" class="hover:text-[#00e676] transition">Home</a>
            <a href="dashboard.html" class="hover:text-[#00e676] transition">Live Match</a>
            <a href="dashboard.html#predictions" class="hover:text-[#00e676] transition">Predictions</a>
            <a href="dashboard.html#ask" class="hover:text-[#00e676] transition">Ask AI</a>
            <a href="login.html" class="hover:text-[#00e676] transition">Log In</a>
            <a href="signup.html" class="hover:text-[#00e676] transition">Sign Up</a>
          </div>

          <div class="text-slate-500 text-center sm:text-right">
            Flask · MySQL · Redis · Socket.IO · Gemini AI
          </div>
        </div>
      </footer>
    `;
  }

  function mountLayout() {
    renderHeader();
    renderFooter();
    if (window.KrikbuzzAuth && typeof window.KrikbuzzAuth.renderNavAuth === "function") {
      window.KrikbuzzAuth.renderNavAuth();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountLayout);
  } else {
    mountLayout();
  }

  window.KrikbuzzLayout = { mountLayout, renderHeader, renderFooter };
})();
