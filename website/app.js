/* SlackSync Official Website Scripts */
(function () {
  const THEME_KEY = "slacksync_site_theme";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.setAttribute("aria-label", theme === "light" ? "Switch to dark theme" : "Switch to light theme");
      btn.innerHTML = theme === "light"
        ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
        : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>';
    }
  }

  function initRedlineFX() {
    if (!document.querySelector(".ambient-halo")) {
      const halo = document.createElement("div");
      halo.className = "ambient-halo";
      halo.setAttribute("aria-hidden", "true");
      document.body.prepend(halo);
    }
    if (!document.querySelector(".crt-scanlines")) {
      const scan = document.createElement("div");
      scan.className = "crt-scanlines";
      scan.setAttribute("aria-hidden", "true");
      document.body.prepend(scan);
    }
  }

  function initTheme() {
    initRedlineFX();
    const saved = localStorage.getItem(THEME_KEY) || "dark";
    applyTheme(saved);
    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    }
  }

  function initNav() {
    const page = location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".nav-links a").forEach((link) => {
      const href = link.getAttribute("href");
      if (href === page || (page === "" && href === "index.html")) {
        link.classList.add("active");
      }
    });

    const mobileBtn = document.getElementById("mobileMenuBtn");
    const navLinks = document.getElementById("navLinks");
    if (mobileBtn && navLinks) {
      mobileBtn.addEventListener("click", () => {
        navLinks.classList.toggle("open");
      });
    }
  }

  function initPreviewTabs() {
    const tabs = document.querySelectorAll(".preview-tab");
    if (!tabs.length) return;
    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.getAttribute("data-preview");
        tabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        document.querySelectorAll(".preview-panel").forEach((p) => {
          p.classList.toggle("active", p.getAttribute("data-panel") === target);
        });
        document.querySelectorAll(".preview-nav-item").forEach((n) => {
          n.classList.toggle("active", n.getAttribute("data-nav") === target);
        });
      });
    });
  }

  function detectOS() {
    const ua = navigator.userAgent.toLowerCase();
    const plat = (navigator.platform || "").toLowerCase();
    if (ua.includes("mac") || plat.includes("mac")) return "macos";
    if (ua.includes("win") || plat.includes("win")) return "windows";
    if (ua.includes("linux") || plat.includes("linux")) return "linux";
    return "macos";
  }

  function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "—";
    const units = ["B", "KB", "MB", "GB"];
    let idx = 0;
    let val = bytes;
    while (val >= 1024 && idx < units.length - 1) {
      val /= 1024;
      idx++;
    }
    return `${val.toFixed(idx === 0 ? 0 : 2)} ${units[idx]}`;
  }

  async function hydrateReleases() {
    const manifestEl = document.getElementById("releaseManifestRoot");
    const heroOsBadge = document.getElementById("detectedOsBadge");
    if (!manifestEl && !heroOsBadge) return;

    try {
      const res = await fetch("downloads/releases.json", { cache: "no-store" });
      if (!res.ok) throw new Error("Release manifest unavailable");
      const data = await res.json();
      const osKey = detectOS();

      document.querySelectorAll("[data-latest-version]").forEach((el) => {
        el.textContent = `v${data.latestVersion}`;
      });
      document.querySelectorAll("[data-release-date]").forEach((el) => {
        el.textContent = data.releaseDate;
      });

      if (heroOsBadge) {
        const currentPlatform = data.platforms[osKey];
        if (currentPlatform && currentPlatform.status === "available") {
          heroOsBadge.textContent = `${currentPlatform.label} v${data.latestVersion} Ready (${formatBytes(currentPlatform.sizeBytes)})`;
        } else {
          heroOsBadge.textContent = `v${data.latestVersion} — See verified OS installers on Download page`;
        }
      }

      if (!manifestEl) return;

      ["macos", "windows", "linux"].forEach((key) => {
        const info = data.platforms[key];
        const card = document.getElementById(`os-card-${key}`);
        if (!card || !info) return;

        const statusBadge = card.querySelector("[data-os-status]");
        const sizeEl = card.querySelector("[data-os-size]");
        const reqEl = card.querySelector("[data-os-req]");
        const shaEl = card.querySelector("[data-os-sha]");
        const btn = card.querySelector("[data-os-download]");
        const noteEl = card.querySelector("[data-os-note]");

        if (reqEl) reqEl.textContent = info.requirements;
        if (noteEl && info.note) noteEl.textContent = info.note;

        if (key === osKey) {
          card.style.borderColor = "rgba(99, 102, 241, 0.55)";
          const recBadge = card.querySelector("[data-os-recommended]");
          if (recBadge) recBadge.style.display = "inline-flex";
        }

        if (info.status === "available" && info.url) {
          if (statusBadge) {
            statusBadge.className = "pill pill-emerald";
            statusBadge.textContent = "Verified Build Ready";
          }
          if (sizeEl) sizeEl.textContent = formatBytes(info.sizeBytes);
          if (shaEl) shaEl.textContent = info.sha256 || "Verified";
          if (btn) {
            btn.href = info.url;
            btn.setAttribute("download", info.filename || "");
            btn.classList.remove("btn-disabled");
            btn.removeAttribute("aria-disabled");
            btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg> Download ${info.installerType}`;
          }
        } else {
          if (statusBadge) {
            statusBadge.className = "pill pill-amber";
            statusBadge.textContent = "Coming Soon";
          }
          if (sizeEl) sizeEl.textContent = "Build pending";
          if (shaEl) shaEl.textContent = "Available upon release";
          if (btn) {
            btn.removeAttribute("href");
            btn.classList.add("btn-disabled");
            btn.setAttribute("aria-disabled", "true");
            btn.textContent = `${info.installerType} — Coming Soon`;
          }
        }
      });

      const notesList = document.getElementById("releaseNotesList");
      if (notesList && Array.isArray(data.releaseNotes)) {
        notesList.innerHTML = data.releaseNotes.map((n) => `<li>${n}</li>`).join("");
      }
    } catch (err) {
      console.warn("Could not load releases.json:", err);
    }
  }

  function initFAQ() {
    const items = document.querySelectorAll(".faq-item");
    if (!items.length) return;
    items.forEach((item) => {
      const q = item.querySelector(".faq-q");
      if (q) {
        q.addEventListener("click", () => {
          item.classList.toggle("open");
        });
      }
    });

    const searchInput = document.getElementById("faqSearch");
    if (searchInput) {
      searchInput.addEventListener("input", () => {
        const term = searchInput.value.trim().toLowerCase();
        items.forEach((item) => {
          const text = item.textContent.toLowerCase();
          item.style.display = !term || text.includes(term) ? "block" : "none";
        });
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initNav();
    initPreviewTabs();
    hydrateReleases();
    initFAQ();
  });
})();
