/* KrishiMitra — Core Frontend Interactions (ES6+) */
(function () {
  "use strict";

  const THEME_KEY = "km_theme";

  function applyTheme(theme) {
    const t = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem(THEME_KEY, t); } catch (_) {}
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = t === "dark" ? "bi bi-sun" : "bi bi-moon";
      }
      btn.setAttribute("aria-label", t === "dark" ? "Switch to light mode" : "Switch to dark mode");
    });
  }

  // Initialize theme early
  const saved = (function () {
    try { return localStorage.getItem(THEME_KEY); } catch (_) { return null; }
  })();
  const initialTheme = saved || document.documentElement.getAttribute("data-theme") || "light";
  applyTheme(initialTheme);

  // CSRF-aware fetch helper exposed globally
  window.kmFetch = async function (url, options = {}) {
    const meta = document.querySelector('meta[name="csrf-token"]');
    const token = meta ? meta.getAttribute("content") : "";
    const headers = Object.assign(
      { "X-CSRFToken": token, Accept: "application/json" },
      options.headers || {}
    );
    if (options.body && typeof options.body === "object" && !(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(options.body);
    }
    return fetch(url, Object.assign({}, options, { headers }));
  };

  document.addEventListener("DOMContentLoaded", () => {
    // Theme toggle buttons
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cur = document.documentElement.getAttribute("data-theme") || "light";
        applyTheme(cur === "dark" ? "light" : "dark");
      });
    });

    // Public mobile navigation toggle
    const navToggle = document.getElementById("kmMobileNavToggle");
    const navMenu = document.getElementById("kmMobileNavMenu");
    if (navToggle && navMenu) {
      navToggle.addEventListener("click", () => {
        navMenu.classList.toggle("is-open");
      });
    }

    // Dashboard sidebar drawer
    const sideToggle = document.getElementById("kmSidebarToggle");
    const sidebar = document.getElementById("kmSidebar");
    const overlay = document.getElementById("kmSidebarOverlay");
    function closeSidebar() {
      if (sidebar) sidebar.classList.remove("is-open");
      if (overlay) overlay.classList.remove("is-open");
    }
    if (sideToggle && sidebar) {
      sideToggle.addEventListener("click", () => {
        sidebar.classList.toggle("is-open");
        if (overlay) overlay.classList.toggle("is-open");
      });
    }
    if (overlay) overlay.addEventListener("click", closeSidebar);

    // Password show/hide toggles
    document.querySelectorAll("[data-pw-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = document.getElementById(btn.getAttribute("data-pw-toggle"));
        if (!input) return;
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        const icon = btn.querySelector("i");
        if (icon) icon.className = show ? "bi bi-eye-slash" : "bi bi-eye";
      });
    });

    // Dismissible alerts
    document.querySelectorAll(".km-alert-close").forEach((btn) => {
      btn.addEventListener("click", () => {
        const alertEl = btn.closest(".km-alert");
        if (alertEl) alertEl.remove();
      });
    });

    // Confirm destructive actions
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (e) => {
        if (!window.confirm(form.getAttribute("data-confirm"))) {
          e.preventDefault();
        }
      });
    });

    // Subtle scroll-reveal observer
    const reveals = document.querySelectorAll(".km-reveal");
    if (reveals.length && "IntersectionObserver" in window) {
      const obs = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              obs.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );
      reveals.forEach((el) => obs.observe(el));
    } else {
      reveals.forEach((el) => el.classList.add("is-visible"));
    }

    // Inline image upload preview on Disease Detection page
    const fileInput = document.getElementById("leafImageInput");
    const previewImg = document.getElementById("leafImagePreview");
    if (fileInput && previewImg) {
      fileInput.addEventListener("change", () => {
        const f = fileInput.files && fileInput.files[0];
        if (!f) {
          previewImg.classList.add("d-none");
          return;
        }
        const reader = new FileReader();
        reader.onload = (ev) => {
          previewImg.src = ev.target.result;
          previewImg.classList.remove("d-none");
        };
        reader.readAsDataURL(f);
      });
    }

    // Quick task toggle via Fetch API on dashboard
    document.querySelectorAll("[data-task-toggle]").forEach((cb) => {
      cb.addEventListener("change", async () => {
        const id = cb.getAttribute("data-task-toggle");
        const res = await window.kmFetch(`/api/tasks/${id}/toggle`, { method: "POST" });
        if (res.ok) {
          const data = await res.json();
          const row = cb.closest("[data-task-row]");
          if (row) {
            row.style.opacity = data.task.status === "completed" ? "0.52" : "1";
          }
        }
      });
    });
  });
})();
