/* SlackSync Web Application Controller (Live Backend + Static Preview Mode) */
(function () {
  const STATIC_KEY = "slacksync_static_preview_v1";

  const state = {
    authenticated: false,
    staticMode: false,
    csrfToken: "",
    dashboard: null,
    section: "overview",
    taskFilter: "All",
    categoryFilter: "All",
    docFilter: "All",
    calendarView: "month",
    calendarCursor: new Date(),
    search: "",
    wizardStep: 1,
    authMode: "login",
    pendingOtpChallenge: null,
    selectedCategoryDetail: null,
  };

  function defaultStaticStore() {
    const today = new Date().toISOString().slice(0, 10);
    const dt = new Date();
    const fri = new Date(dt.getTime() + (((4 - dt.getDay() + 7) % 7 || 7) * 86400000)).toISOString().slice(0, 10);
    const tom = new Date(dt.getTime() + 86400000).toISOString().slice(0, 10);
    return {
      loggedIn: false,
      user: {
        id: "usr_preview",
        email: "demo@slacksync.web",
        name: "SlackSync Visitor",
        onboarding_completed: true,
        theme: "dark",
        calendar_pref: "month",
        reminder_lead_days: 1,
        browser_notifications: true,
      },
      categories: [
        { id: "c1", kind: "subject", name: "Mathematics", color: "#818cf8", is_default: 1 },
        { id: "c2", kind: "subject", name: "Programming", color: "#22d3ee", is_default: 1 },
        { id: "c3", kind: "subject", name: "Data Structures", color: "#34d399", is_default: 1 },
        { id: "c4", kind: "subject", name: "Computer Science", color: "#a78bfa", is_default: 1 },
        { id: "c5", kind: "subject", name: "Electronics", color: "#f59e0b", is_default: 1 },
        { id: "c6", kind: "club", name: "Robotics Club", color: "#fb7185", is_default: 1 },
        { id: "c7", kind: "club", name: "Coding Club", color: "#38bdf8", is_default: 1 },
        { id: "c8", kind: "club", name: "Gaming Club", color: "#c084fc", is_default: 1 },
        { id: "c9", kind: "club", name: "Technical Club", color: "#2dd4bf", is_default: 1 },
        { id: "c10", kind: "club", name: "Cultural Club", color: "#fbbf24", is_default: 1 },
      ],
      tasks: [],
      reminders: [],
      documents: [],
      calendar_events: [],
      summaries: [],
      notifications: [],
      _dates: { today, fri, tom },
    };
  }

  function loadStaticStore() {
    try {
      const raw = localStorage.getItem(STATIC_KEY);
      if (raw) return JSON.parse(raw);
    } catch {}
    return defaultStaticStore();
  }

  function saveStaticStore(store) {
    localStorage.setItem(STATIC_KEY, JSON.stringify(store));
  }

  function loadStaticDemoItems(store) {
    const today = new Date().toISOString().slice(0, 10);
    const dt = new Date();
    const fri = new Date(dt.getTime() + (((4 - dt.getDay() + 7) % 7 || 7) * 86400000)).toISOString().slice(0, 10);
    const tom = new Date(dt.getTime() + 86400000).toISOString().slice(0, 10);
    store.tasks = [
      {
        id: "tsk_demo_1",
        title: "Project Submission – Important Tasks",
        bullets: ["Finalize the UI prototype.", "Complete backend API integration.", "Prepare project documentation."],
        category_kind: "subject",
        category_name: "Computer Science",
        assigned_person: "Not specified",
        creation_date: today,
        deadline: fri,
        deadline_label: `Friday (${fri})`,
        priority: "High",
        status: "In Progress",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        related_docs: ["UI Prototype (Figma)", "Backend_API_Documentation_v2.pdf"],
        is_demo: true,
      },
      {
        id: "tsk_demo_2",
        title: "Review rover sensor wiring sheet for PID lab",
        bullets: ["Check pin mappings on the Excel sheet.", "Bring laptop to Lab 3 at 4:30 PM."],
        category_kind: "club",
        category_name: "Robotics Club",
        assigned_person: "Club Members",
        creation_date: today,
        deadline: tom,
        deadline_label: `Tomorrow (${tom})`,
        priority: "Medium",
        status: "Pending",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
        related_docs: ["Rover_Sensor_Pinout.xlsx"],
        is_demo: true,
      },
    ];
    store.summaries = [
      {
        id: "sum_demo_1",
        title: "Project Submission – Important Tasks",
        short_summary: "Finalize UI prototype, complete backend API integration, and submit documentation before Friday's review.",
        bullets: ["Finalize the UI prototype.", "Complete backend API integration.", "Prepare project documentation.", `Deadline: Friday (${fri}).`],
        decisions: ["Review scheduled for Friday."],
        deadlines: [fri],
        suggested_category_name: "Computer Science",
        is_announcement: true,
        engine_used: "Static Demo Preview",
        channel_name: "#cs-capstone",
        sender_name: "Prof. Mehta",
        message_date: today,
        raw_text: "We need to finalize the UI prototype, complete the backend API integration, and submit the project documentation before Friday's review.",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        is_demo: true,
      },
    ];
    store.documents = [
      {
        id: "doc_demo_1",
        name: "Backend_API_Documentation_v2.pdf",
        file_type: "PDF",
        category_kind: "subject",
        category_name: "Computer Science",
        task_title: "Project Submission – Important Tasks",
        conversation_label: "#cs-capstone",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        url: "https://docs.python.org/3/",
        upload_date: today,
        is_demo: true,
      },
      {
        id: "doc_demo_2",
        name: "Rover_Sensor_Pinout.xlsx",
        file_type: "Excel File",
        category_kind: "club",
        category_name: "Robotics Club",
        task_title: "Review rover sensor wiring sheet for PID lab",
        conversation_label: "#robotics-hardware",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
        url: "https://docs.google.com/spreadsheets/",
        upload_date: today,
        is_demo: true,
      },
    ];
    store.calendar_events = [
      {
        id: "evt_demo_1",
        title: "Project Submission & Review Meeting",
        event_type: "meeting",
        event_date: fri,
        event_time: "14:00",
        description: "Finalize UI prototype, backend API integration, and project documentation.",
        category_name: "Computer Science",
        task_id: "tsk_demo_1",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_CAPSTONE",
        related_docs: ["Backend_API_Documentation_v2.pdf"],
        is_demo: true,
      },
      {
        id: "evt_demo_2",
        title: "Robotics Club: Rover PID Tuning Session",
        event_type: "club_event",
        event_date: tom,
        event_time: "16:30",
        description: "Lab 3 autonomous rover tuning session.",
        category_name: "Robotics Club",
        task_id: "tsk_demo_2",
        slack_permalink: "https://app.slack.com/client/DEMO/C_DEMO_ROBOTICS",
        related_docs: ["Rover_Sensor_Pinout.xlsx"],
        is_demo: true,
      },
    ];
    store.reminders = [
      {
        id: "rem_demo_1",
        title: `1 day before: Project Submission & Review (${fri})`,
        remind_at: today,
        offset_label: "1 day before",
        status: "Pending",
        is_demo: true,
      },
    ];
    store.notifications = [
      {
        id: "ntf_demo_1",
        title: "Static Web Preview Active",
        body: "Data is stored locally in your browser. Run python3 backend/server.py for live Slack OAuth.",
        is_read: false,
      },
    ];
    return store;
  }

  async function staticApi(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};
    const store = loadStaticStore();
    const today = new Date().toISOString().slice(0, 10);

    if (url === "/api/auth/me") {
      if (!store.loggedIn) return { authenticated: false };
      if (store.sessionExpiresAt && Date.now() > store.sessionExpiresAt) {
        store.loggedIn = false;
        saveStaticStore(store);
        return { authenticated: false };
      }
      return {
        authenticated: true,
        csrf_token: "static",
        user: store.user,
        session: {
          remember_me: Boolean(store.rememberMe),
          session_days: store.rememberMe ? 60 : 1,
          expires_at: store.sessionExpiresAt ? new Date(store.sessionExpiresAt).toISOString() : "",
        },
      };
    }
    if (url === "/api/auth/login") {
      const code = String(Math.floor(100000 + Math.random() * 900000));
      store._pendingOtp = {
        challenge_id: "otp_static_" + Date.now(),
        code,
        remember_me: Boolean(body.remember_me),
      };
      if (body.email) store.user.email = body.email;
      saveStaticStore(store);
      return {
        requires_otp: true,
        challenge_id: store._pendingOtp.challenge_id,
        delivery_mode: "gmail_simulator",
        delivery_target: `Gmail OTP Simulator (${store.user.otp_email || store.user.email})`,
        expires_in_seconds: 300,
        remember_me: Boolean(body.remember_me),
        simulated_email_message: `To: ${store.user.otp_email || store.user.email}\nSubject: SlackSync Login OTP: ${code}\n\nYour 6-digit Gmail OTP code is: ${code}`,
        simulated_otp_code: code,
      };
    }
    if (url === "/api/auth/verify-otp") {
      if (!store._pendingOtp || store._pendingOtp.challenge_id !== body.challenge_id || store._pendingOtp.code !== String(body.otp_code || "").trim()) {
        throw new Error("Invalid Gmail OTP code.");
      }
      const remember = Boolean(store._pendingOtp.remember_me);
      const days = remember ? 60 : 1;
      store.loggedIn = true;
      store.rememberMe = remember;
      store.sessionExpiresAt = Date.now() + days * 86400 * 1000;
      delete store._pendingOtp;
      saveStaticStore(store);
      return { authenticated: true, csrf_token: "static", user: store.user, session_days: days };
    }
    if (url === "/api/auth/resend-otp") {
      const code = String(Math.floor(100000 + Math.random() * 900000));
      const remember = Boolean(store._pendingOtp?.remember_me);
      store._pendingOtp = { challenge_id: "otp_static_" + Date.now(), code, remember_me: remember };
      saveStaticStore(store);
      return {
        requires_otp: true,
        challenge_id: store._pendingOtp.challenge_id,
        delivery_mode: "gmail_simulator",
        delivery_target: `Gmail OTP Simulator (${store.user.otp_email || store.user.email})`,
        expires_in_seconds: 300,
        remember_me: remember,
        simulated_email_message: `To: ${store.user.otp_email || store.user.email}\nSubject: SlackSync Login OTP: ${code}\n\nYour 6-digit Gmail OTP code is: ${code}`,
        simulated_otp_code: code,
      };
    }
    if (url === "/api/auth/signup") {
      const remember = Boolean(body.remember_me);
      const days = remember ? 60 : 1;
      store.loggedIn = true;
      store.rememberMe = remember;
      store.sessionExpiresAt = Date.now() + days * 86400 * 1000;
      if (body.email) store.user.email = body.email;
      if (body.otp_email) store.user.otp_email = body.otp_email;
      if (body.name) store.user.name = body.name;
      store.user.onboarding_completed = false;
      saveStaticStore(store);
      return { authenticated: true, csrf_token: "static", user: store.user, session_days: days };
    }
    if (url === "/api/auth/logout") {
      store.loggedIn = false;
      saveStaticStore(store);
      return { authenticated: false };
    }
    if (url === "/api/dashboard") {
      const pending = store.tasks.filter((t) => t.status !== "Completed");
      const overdue = store.tasks.filter((t) => t.status === "Overdue");
      return {
        version: "1.0.0",
        user: store.user,
        session: {
          remember_me: Boolean(store.rememberMe),
          session_days: store.rememberMe ? 60 : 1,
          expires_at: store.sessionExpiresAt ? new Date(store.sessionExpiresAt).toISOString() : "",
        },
        slack: { connected: false, status: "disconnected", team_name: "", scopes: [], last_error: "", last_synced_at: "" },
        capabilities: {
          slack_oauth_configured: false,
          gmail_smtp_configured: false,
          openai_configured: false,
          openai_model: "Static Preview (Browser Local)",
          read_only_scopes: ["channels:read", "channels:history", "groups:read", "groups:history", "im:read", "im:history", "mpim:read", "mpim:history", "files:read", "users:read", "team:read"],
        },
        categories: store.categories,
        tasks: store.tasks,
        reminders: store.reminders,
        documents: store.documents,
        calendar_events: store.calendar_events,
        summaries: store.summaries,
        digest: {
          daily_summary: { date: today, highlights: store.summaries.map((s) => s.short_summary) },
          weekly_summary: { range: `Last 7 days (${today})`, highlights: store.summaries.map((s) => s.short_summary) },
          important_announcements: store.summaries.filter((s) => s.is_announcement),
          pending_responsibilities: pending,
          upcoming_deadlines: pending.filter((t) => t.deadline),
          overdue_tasks: overdue,
        },
        notifications: store.notifications,
      };
    }
    if (url === "/api/demo/load") {
      loadStaticDemoItems(store);
      saveStaticStore(store);
      return { loaded: true };
    }
    if (url === "/api/demo/clear") {
      store.tasks = store.tasks.filter((x) => !x.is_demo);
      store.summaries = store.summaries.filter((x) => !x.is_demo);
      store.documents = store.documents.filter((x) => !x.is_demo);
      store.calendar_events = store.calendar_events.filter((x) => !x.is_demo);
      store.reminders = store.reminders.filter((x) => !x.is_demo);
      saveStaticStore(store);
      return { cleared: true };
    }
    if (url === "/api/preferences" && method === "PATCH") {
      Object.assign(store.user, body);
      saveStaticStore(store);
      return { user: store.user };
    }
    if (url === "/api/tasks" && method === "POST") {
      const bullets = typeof body.bullets === "string"
        ? body.bullets.split("\n").map((s) => s.trim()).filter(Boolean)
        : (body.bullets || []);
      const task = {
        id: "tsk_" + Math.random().toString(36).slice(2, 10),
        title: body.title,
        bullets,
        category_kind: body.category_kind || "subject",
        category_name: body.category_name || "General",
        assigned_person: body.assigned_person || "You",
        creation_date: today,
        deadline: body.deadline || "",
        deadline_label: body.deadline || "Not specified",
        priority: body.priority || "Medium",
        status: body.status || "Pending",
        slack_permalink: body.slack_permalink || "",
        related_docs: [],
        is_demo: false,
      };
      store.tasks.unshift(task);
      if (task.deadline) {
        store.calendar_events.push({
          id: "evt_" + Math.random().toString(36).slice(2, 10),
          title: `Deadline: ${task.title}`,
          event_type: "deadline",
          event_date: task.deadline,
          event_time: "Due",
          description: bullets.join("\n"),
          category_name: task.category_name,
          task_id: task.id,
          slack_permalink: task.slack_permalink,
          related_docs: [],
          is_demo: false,
        });
      }
      saveStaticStore(store);
      return { task };
    }
    if (url.startsWith("/api/tasks/") && method === "PATCH") {
      const id = url.split("/").pop();
      const idx = store.tasks.findIndex((t) => t.id === id);
      if (idx >= 0) {
        if (typeof body.bullets === "string") {
          body.bullets = body.bullets.split("\n").map((s) => s.trim()).filter(Boolean);
        }
        Object.assign(store.tasks[idx], body);
        saveStaticStore(store);
        return { task: store.tasks[idx] };
      }
      throw new Error("Task not found");
    }
    if (url.startsWith("/api/tasks/") && method === "DELETE") {
      const id = url.split("/").pop();
      store.tasks = store.tasks.filter((t) => t.id !== id);
      store.calendar_events = store.calendar_events.filter((e) => e.task_id !== id);
      saveStaticStore(store);
      return { deleted: true };
    }
    if (url === "/api/reminders" && method === "POST") {
      const rem = { id: "rem_" + Math.random().toString(36).slice(2, 10), status: "Pending", is_demo: false, ...body };
      store.reminders.unshift(rem);
      saveStaticStore(store);
      return { reminder: rem };
    }
    if (url.startsWith("/api/reminders/") && method === "PATCH") {
      const id = url.split("/").pop();
      const rem = store.reminders.find((r) => r.id === id);
      if (rem) rem.status = body.status;
      saveStaticStore(store);
      return { reminder: rem };
    }
    if (url === "/api/documents" && method === "POST") {
      const doc = { id: "doc_" + Math.random().toString(36).slice(2, 10), upload_date: today, is_demo: false, ...body };
      store.documents.unshift(doc);
      saveStaticStore(store);
      return { document: doc };
    }
    if (url.startsWith("/api/documents/") && method === "DELETE") {
      const id = url.split("/").pop();
      store.documents = store.documents.filter((d) => d.id !== id);
      saveStaticStore(store);
      return { deleted: true };
    }
    if (url === "/api/categories" && method === "POST") {
      const cat = { id: "cat_" + Math.random().toString(36).slice(2, 10), is_default: 0, ...body };
      store.categories.push(cat);
      saveStaticStore(store);
      return { category: cat };
    }
    if (url === "/api/calendar" && method === "POST") {
      const ev = { id: "evt_" + Math.random().toString(36).slice(2, 10), related_docs: [], is_demo: false, ...body };
      store.calendar_events.push(ev);
      saveStaticStore(store);
      return { event: ev };
    }
    if (url === "/api/notifications/read") {
      store.notifications.forEach((n) => (n.is_read = true));
      saveStaticStore(store);
      return { ok: true };
    }
    if (url === "/api/privacy/purge-data") {
      store.tasks = [];
      store.summaries = [];
      store.documents = [];
      store.calendar_events = [];
      store.reminders = [];
      store.notifications = [];
      saveStaticStore(store);
      return { purged: true };
    }
    if (url === "/api/auth/logout-and-wipe") {
      const mode = body.mode || "full";
      if (mode === "full") {
        localStorage.removeItem(STATIC_KEY);
      } else {
        store.loggedIn = false;
        store.rememberMe = false;
        store.sessionExpiresAt = 0;
        store.tasks = [];
        store.summaries = [];
        store.documents = [];
        store.calendar_events = [];
        store.reminders = [];
        store.notifications = [];
        store.categories = defaultStaticStore().categories;
        saveStaticStore(store);
      }
      return { authenticated: false, wiped: true, mode };
    }
    if (url === "/api/account" && method === "DELETE") {
      localStorage.removeItem(STATIC_KEY);
      return { deleted: true };
    }
    if (url === "/api/updates/check") {
      return { current_version: "1.0.0", latest_version: "1.0.0", update_available: false, release_date: "2026-12-03", website_url: "download.html" };
    }
    throw new Error("Live Python backend required for live Slack OAuth sync (run: python3 backend/server.py).");
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function toast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 3400);
  }

  async function api(url, options = {}) {
    if (state.staticMode) {
      return staticApi(url, options);
    }
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (options.method && options.method !== "GET" && state.csrfToken) {
      headers["X-CSRF-Token"] = state.csrfToken;
    }
    const res = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function applyTheme(theme) {
    const t = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    const btn = document.getElementById("themeToggleBtn");
    if (btn) btn.textContent = t === "dark" ? "Light Mode" : "Dark Mode";
  }

  function openModal(title, html) {
    document.getElementById("modalTitle").textContent = title;
    document.getElementById("modalContent").innerHTML = html;
    document.getElementById("modalBackdrop").classList.remove("hidden");
  }

  function closeModal() {
    document.getElementById("modalBackdrop").classList.add("hidden");
  }

  function todayIso() {
    return new Date().toISOString().slice(0, 10);
  }

  function formatDateDisplay(d) {
    if (!d) return "Not specified";
    return d;
  }

  function priorityBadge(p) {
    if (p === "High") return `<span class="badge badge-rose">High</span>`;
    if (p === "Low") return `<span class="badge badge-cyan">Low</span>`;
    return `<span class="badge badge-amber">Medium</span>`;
  }

  function statusBadge(s) {
    if (s === "Completed") return `<span class="badge badge-emerald">Completed</span>`;
    if (s === "Overdue") return `<span class="badge badge-rose">Overdue</span>`;
    if (s === "In Progress") return `<span class="badge badge-accent">In Progress</span>`;
    return `<span class="badge">Pending</span>`;
  }

  // ---- Auth (with 2-Month Stay-Signed-In & Slack OTP Every Login) ----
  function showOtpStep(otpData) {
    state.pendingOtpChallenge = otpData;
    document.getElementById("authTabsWrap").classList.add("hidden");
    document.getElementById("authForm").classList.add("hidden");
    document.getElementById("otpForm").classList.remove("hidden");
    document.getElementById("otpError").classList.add("hidden");
    document.getElementById("otpCodeInput").value = "";
    document.getElementById("otpCodeInput").focus();

    const sessBadge = document.getElementById("otpSessionBadge");
    sessBadge.textContent = otpData.remember_me ? "60-Day (2-Month) Session" : "24h Session";
    sessBadge.className = otpData.remember_me ? "badge badge-cyan" : "badge";

    document.getElementById("otpDeliveryInfo").textContent =
      `A 6-digit verification code was sent via ${otpData.delivery_target}. Valid for 5 minutes.`;

    const simBox = document.getElementById("otpSimBox");
    if (otpData.simulated_email_message) {
      document.getElementById("otpSimText").textContent = otpData.simulated_email_message;
      simBox.classList.remove("hidden");
    } else {
      simBox.classList.add("hidden");
    }
  }

  function showCredentialsStep() {
    state.pendingOtpChallenge = null;
    document.getElementById("otpForm").classList.add("hidden");
    document.getElementById("authTabsWrap").classList.remove("hidden");
    document.getElementById("authForm").classList.remove("hidden");
    document.getElementById("authError").classList.add("hidden");
  }

  function initAuthUI() {
    const tabLogin = document.getElementById("tabLogin");
    const tabSignup = document.getElementById("tabSignup");
    const nameWrap = document.getElementById("signupNameWrap");
    const otpEmailWrap = document.getElementById("signupOtpEmailWrap");
    const submitBtn = document.getElementById("authSubmitBtn");

    function setMode(mode) {
      state.authMode = mode;
      showCredentialsStep();
      tabLogin.classList.toggle("active", mode === "login");
      tabSignup.classList.toggle("active", mode === "signup");
      nameWrap.classList.toggle("hidden", mode === "login");
      otpEmailWrap.classList.toggle("hidden", mode === "login");
      submitBtn.textContent = mode === "login" ? "Send Gmail OTP & Continue" : "Create Private Account";
      document.getElementById("authError").classList.add("hidden");
    }

    tabLogin.addEventListener("click", () => setMode("login"));
    tabSignup.addEventListener("click", () => setMode("signup"));

    document.getElementById("authForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("authError");
      errEl.classList.add("hidden");
      try {
        const remember_me = Boolean(document.getElementById("authRememberMe").checked);
        const payload = {
          email: document.getElementById("authEmail").value,
          password: document.getElementById("authPassword").value,
          remember_me,
        };
        if (state.authMode === "signup") {
          payload.name = document.getElementById("authName").value;
          const otpEmail = document.getElementById("authOtpEmail").value.trim();
          if (otpEmail) payload.otp_email = otpEmail;
          const res = await api("/api/auth/signup", { method: "POST", body: JSON.stringify(payload) });
          state.authenticated = true;
          state.csrfToken = res.csrf_token;
          await loadDashboard();
          return;
        }

        const res = await api("/api/auth/login", { method: "POST", body: JSON.stringify(payload) });
        if (res.requires_otp) {
          showOtpStep(res);
          return;
        }
        state.authenticated = true;
        state.csrfToken = res.csrf_token;
        await loadDashboard();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    document.getElementById("otpForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("otpError");
      errEl.classList.add("hidden");
      if (!state.pendingOtpChallenge) return;
      try {
        const res = await api("/api/auth/verify-otp", {
          method: "POST",
          body: JSON.stringify({
            challenge_id: state.pendingOtpChallenge.challenge_id,
            otp_code: document.getElementById("otpCodeInput").value.trim(),
          }),
        });
        state.authenticated = true;
        state.csrfToken = res.csrf_token;
        state.pendingOtpChallenge = null;
        showCredentialsStep();
        toast(res.session_days >= 60 ? "Gmail OTP verified! Staying signed in for 2 months (60 days)." : "Gmail OTP verified!");
        await loadDashboard();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    document.getElementById("otpResendBtn").addEventListener("click", async () => {
      const errEl = document.getElementById("otpError");
      errEl.classList.add("hidden");
      if (!state.pendingOtpChallenge) return;
      try {
        const res = await api("/api/auth/resend-otp", {
          method: "POST",
          body: JSON.stringify({ challenge_id: state.pendingOtpChallenge.challenge_id }),
        });
        showOtpStep(res);
        toast("New 6-digit OTP sent to your Gmail.");
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    document.getElementById("otpBackBtn").addEventListener("click", showCredentialsStep);
  }

  // ---- Bootstrap & Refresh ----
  async function detectBackend() {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 1500);
      const res = await fetch("/api/health", { signal: ctrl.signal, cache: "no-store" });
      clearTimeout(timer);
      if (!res.ok) return false;
      const data = await res.json().catch(() => null);
      return Boolean(data && data.ok);
    } catch {
      return false;
    }
  }

  async function bootstrap() {
    const params = new URLSearchParams(location.search);
    if (params.get("slack_connected")) {
      toast("Slack account connected (Read-Only) and synced!");
      history.replaceState({}, "", location.pathname);
    } else if (params.get("slack_error")) {
      toast("Slack notice: " + params.get("slack_error"));
      history.replaceState({}, "", location.pathname);
    }

    const hasBackend = await detectBackend();
    state.staticMode = !hasBackend;
    if (state.staticMode) {
      document.getElementById("staticModeNotice")?.classList.remove("hidden");
      const badge = document.getElementById("runtimeModeBadge");
      if (badge) {
        badge.className = "badge badge-amber";
        badge.textContent = "Static Web Preview";
      }
    }

    document.getElementById("enterStaticDemoBtn")?.addEventListener("click", async () => {
      const store = loadStaticStore();
      store.loggedIn = true;
      store.rememberMe = true;
      store.sessionExpiresAt = Date.now() + 60 * 86400 * 1000;
      store.user.onboarding_completed = true;
      if (!store.tasks.length) loadStaticDemoItems(store);
      saveStaticStore(store);
      state.authenticated = true;
      state.csrfToken = "static";
      await loadDashboard();
    });

    try {
      const me = await api("/api/auth/me");
      if (!me.authenticated) {
        showAuthScreen();
        return;
      }
      state.authenticated = true;
      state.csrfToken = me.csrf_token;
      await loadDashboard();
    } catch {
      showAuthScreen();
    }
  }

  function showAuthScreen() {
    document.getElementById("authScreen").classList.remove("hidden");
    document.getElementById("wizardScreen").classList.add("hidden");
    document.getElementById("appShell").classList.add("hidden");
  }

  async function loadDashboard() {
    const data = await api("/api/dashboard");
    state.dashboard = data;
    applyTheme(data.user.theme || "dark");
    state.calendarView = data.user.calendar_pref || state.calendarView || "month";

    document.getElementById("authScreen").classList.add("hidden");
    if (!data.user.onboarding_completed) {
      document.getElementById("wizardScreen").classList.remove("hidden");
      document.getElementById("appShell").classList.add("hidden");
      renderWizard();
      return;
    }

    document.getElementById("wizardScreen").classList.add("hidden");
    document.getElementById("appShell").classList.remove("hidden");
    renderShell();
    maybeNotifyDueReminders();
  }

  function maybeNotifyDueReminders() {
    const d = state.dashboard;
    if (!d || !d.user.browser_notifications || typeof Notification === "undefined") return;
    if (Notification.permission !== "granted") return;
    const today = todayIso();
    const due = d.reminders.filter((r) => r.status === "Pending" && r.remind_at <= today);
    if (due.length && !maybeNotifyDueReminders._notified) {
      maybeNotifyDueReminders._notified = true;
      new Notification("SlackSync Reminder", {
        body: `${due.length} reminder(s) require your attention today: ${due[0].title}`,
      });
    }
  }

  // ---- 7-Step Onboarding Wizard ----
  function renderWizard() {
    const step = state.wizardStep;
    const d = state.dashboard;
    document.getElementById("wizardStepCounter").textContent = `Step ${step} of 7`;

    const pips = [];
    for (let i = 1; i <= 7; i++) {
      const cls = i < step ? "done" : i === step ? "active" : "";
      pips.push(`<div class="wizard-pip ${cls}"></div>`);
    }
    document.getElementById("wizardProgress").innerHTML = pips.join("");

    const body = document.getElementById("wizardBody");
    const backBtn = document.getElementById("wizardBackBtn");
    const nextBtn = document.getElementById("wizardNextBtn");
    const skipBtn = document.getElementById("wizardSkipBtn");

    backBtn.style.visibility = step === 1 ? "hidden" : "visible";
    nextBtn.textContent = step === 7 ? "Open Dashboard" : "Continue";
    skipBtn.style.display = step === 7 ? "none" : "inline-flex";

    if (step === 1) {
      body.innerHTML = `
        <span class="badge badge-emerald" style="margin-bottom: 10px;">Read-Only Privacy Assistant</span>
        <h2 style="margin: 0 0 8px;">Welcome to SlackSync, ${esc(d.user.name)}!</h2>
        <p style="color: var(--text-muted);">
          SlackSync sits quietly on top of your Slack workspace &mdash; turning buried messages into plain-English AI summaries, smart tasks, deadlines, calendar events, and organized files.
        </p>
        <div class="task-card">
          <strong>Strict Read-Only Guarantee:</strong>
          <ul class="bullet-list">
            <li>Reads only Slack channels and DMs you authorize.</li>
            <li>Never sends messages, replies, or reactions on your behalf.</li>
            <li>Your workspace is strictly isolated to your account (${esc(d.user.email)}).</li>
          </ul>
        </div>
      `;
    } else if (step === 2) {
      body.innerHTML = `
        <h2 style="margin: 0 0 8px;">Private Account Confirmed</h2>
        <p style="color: var(--text-muted);">You are signed in as <strong>${esc(d.user.email)}</strong>. Customize your display name and default theme below.</p>
        <div class="field">
          <label>Display Name</label>
          <input id="wizName" class="input" value="${esc(d.user.name)}" />
        </div>
        <div class="field">
          <label>Interface Theme</label>
          <select id="wizTheme" class="select">
            <option value="dark" ${d.user.theme === "dark" ? "selected" : ""}>Dark Theme (Default)</option>
            <option value="light" ${d.user.theme === "light" ? "selected" : ""}>Light Theme</option>
          </select>
        </div>
      `;
    } else if (step === 3) {
      const oauthReady = d.capabilities.slack_oauth_configured;
      body.innerHTML = `
        <h2 style="margin: 0 0 8px;">Connect Your Slack Account (Read-Only)</h2>
        <p style="color: var(--text-muted);">Authorize official Slack OAuth 2.0 with read-only permissions. You can disconnect or revoke access anytime.</p>
        <div class="task-card">
          <strong>Requested Read-Only Scopes:</strong>
          <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px;">
            ${d.capabilities.read_only_scopes.map((s) => `<span class="badge badge-emerald">${esc(s)}</span>`).join("")}
          </div>
          <div style="margin-top: 10px; font-size: 0.82rem; color: var(--text-dim);">
            Write scopes (<code>chat:write</code>, <code>files:write</code>, <code>reactions:write</code>) are permanently blocked.
          </div>
        </div>
        ${d.slack.connected
          ? `<div class="badge badge-emerald">Connected to ${esc(d.slack.team_name)}</div>`
          : oauthReady
            ? `<button id="wizConnectSlackBtn" class="btn btn-primary" type="button">Connect Official Slack OAuth</button>`
            : `<div class="banner banner-warn" style="margin-top: 12px;">
                 <div><strong>Slack OAuth keys not set in server .env yet.</strong><div style="font-size:0.84rem;color:var(--text-muted);">You can skip this step now and explore with clearly labeled Sample Demo Data, or add <code>SLACK_CLIENT_ID</code> &amp; <code>SLACK_CLIENT_SECRET</code> in <code>backend/.env</code>.</div></div>
               </div>`
        }
      `;
      const btn = document.getElementById("wizConnectSlackBtn");
      if (btn) btn.addEventListener("click", startSlackOAuth);
    } else if (step === 4) {
      const subjs = d.categories.filter((c) => c.kind === "subject");
      const clubs = d.categories.filter((c) => c.kind === "club");
      body.innerHTML = `
        <h2 style="margin: 0 0 8px;">Select &amp; Customize Subjects and Clubs</h2>
        <p style="color: var(--text-muted);">SlackSync AI automatically organizes tasks and documents into these categories.</p>
        <div class="grid-2">
          <div class="task-card">
            <strong>Academic Subjects</strong>
            <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;">
              ${subjs.map((c) => `<span class="badge badge-accent">${esc(c.name)}</span>`).join("")}
            </div>
          </div>
          <div class="task-card">
            <strong>Clubs &amp; Organizations</strong>
            <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;">
              ${clubs.map((c) => `<span class="badge badge-violet">${esc(c.name)}</span>`).join("")}
            </div>
          </div>
        </div>
        <div style="display: flex; gap: 8px; margin-top: 12px;">
          <select id="wizCatKind" class="select" style="max-width: 140px;">
            <option value="subject">Subject</option>
            <option value="club">Club</option>
            <option value="project">Project</option>
          </select>
          <input id="wizCatName" class="input" placeholder="Add custom subject, club, or project..." />
          <button id="wizAddCatBtn" class="btn btn-secondary" type="button">Add</button>
        </div>
      `;
      document.getElementById("wizAddCatBtn").addEventListener("click", async () => {
        const kind = document.getElementById("wizCatKind").value;
        const name = document.getElementById("wizCatName").value.trim();
        if (!name) return;
        try {
          await api("/api/categories", { method: "POST", body: JSON.stringify({ kind, name }) });
          state.dashboard = await api("/api/dashboard");
          renderWizard();
          toast(`Added ${name}`);
        } catch (err) {
          toast(err.message);
        }
      });
    } else if (step === 5) {
      body.innerHTML = `
        <h2 style="margin: 0 0 8px;">Configure Reminders &amp; Calendar</h2>
        <p style="color: var(--text-muted);">Choose how early automatic deadline reminders should alert you and your preferred default calendar layout.</p>
        <div class="field">
          <label>Default Reminder Lead Time</label>
          <select id="wizLeadDays" class="select">
            <option value="0" ${d.user.reminder_lead_days === 0 ? "selected" : ""}>On deadline day</option>
            <option value="1" ${d.user.reminder_lead_days === 1 ? "selected" : ""}>1 day before</option>
            <option value="3" ${d.user.reminder_lead_days === 3 ? "selected" : ""}>3 days before</option>
            <option value="7" ${d.user.reminder_lead_days === 7 ? "selected" : ""}>1 week before</option>
          </select>
        </div>
        <div class="field">
          <label>Default Calendar View</label>
          <select id="wizCalPref" class="select">
            <option value="day" ${d.user.calendar_pref === "day" ? "selected" : ""}>Daily View</option>
            <option value="week" ${d.user.calendar_pref === "week" ? "selected" : ""}>Weekly View</option>
            <option value="month" ${d.user.calendar_pref === "month" ? "selected" : ""}>Monthly View</option>
            <option value="agenda" ${d.user.calendar_pref === "agenda" ? "selected" : ""}>Agenda View</option>
          </select>
        </div>
        <label style="display:flex;align-items:center;gap:8px;font-size:0.9rem;">
          <input id="wizBrowserNotif" type="checkbox" ${d.user.browser_notifications ? "checked" : ""} />
          Enable desktop/browser notifications for upcoming deadlines
        </label>
      `;
    } else if (step === 6) {
      const hasDemo = d.tasks.some((t) => t.is_demo);
      body.innerHTML = `
        <h2 style="margin: 0 0 8px;">Synchronize Slack Data</h2>
        <p style="color: var(--text-muted);">
          ${d.slack.connected
            ? `Your Slack workspace (${esc(d.slack.team_name)}) is ready to synchronize.`
            : "No live Slack workspace is connected yet. You can load clearly labeled Sample Demo Data to preview every dashboard feature, or continue with a clean empty workspace."}
        </p>
        <div style="display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px;">
          ${d.slack.connected
            ? `<button id="wizSyncBtn" class="btn btn-primary" type="button">Sync Slack Now</button>`
            : `<button id="wizDemoBtn" class="btn btn-primary" type="button">${hasDemo ? "Reload Sample Demo Data" : "Load Sample Demo Data"}</button>`}
        </div>
      `;
      const syncBtn = document.getElementById("wizSyncBtn");
      if (syncBtn) syncBtn.addEventListener("click", syncSlackNow);
      const demoBtn = document.getElementById("wizDemoBtn");
      if (demoBtn) demoBtn.addEventListener("click", async () => {
        await api("/api/demo/load", { method: "POST", body: "{}" });
        state.dashboard = await api("/api/dashboard");
        toast("Sample Demo Data loaded (clearly labeled DEMO DATA).");
        renderWizard();
      });
    } else if (step === 7) {
      body.innerHTML = `
        <span class="badge badge-emerald" style="margin-bottom: 10px;">Setup Complete</span>
        <h2 style="margin: 0 0 8px;">Your Personal SlackSync Dashboard Is Ready</h2>
        <p style="color: var(--text-muted);">
          Open your dashboard to inspect today's focus items, smart tasks, interactive 4-view calendar, centralized document links, and AI conversation breakdowns.
        </p>
      `;
    }
  }

  document.getElementById("wizardBackBtn").addEventListener("click", () => {
    if (state.wizardStep > 1) {
      state.wizardStep--;
      renderWizard();
    }
  });

  document.getElementById("wizardSkipBtn").addEventListener("click", async () => {
    await api("/api/preferences", { method: "PATCH", body: JSON.stringify({ onboarding_completed: true }) });
    await loadDashboard();
  });

  document.getElementById("wizardNextBtn").addEventListener("click", async () => {
    if (state.wizardStep === 2) {
      const name = document.getElementById("wizName")?.value;
      const theme = document.getElementById("wizTheme")?.value;
      await api("/api/preferences", { method: "PATCH", body: JSON.stringify({ name, theme }) });
      state.dashboard = await api("/api/dashboard");
      applyTheme(theme);
    } else if (state.wizardStep === 5) {
      const reminder_lead_days = Number(document.getElementById("wizLeadDays")?.value || 1);
      const calendar_pref = document.getElementById("wizCalPref")?.value || "month";
      const browser_notifications = Boolean(document.getElementById("wizBrowserNotif")?.checked);
      if (browser_notifications && typeof Notification !== "undefined" && Notification.permission === "default") {
        Notification.requestPermission().catch(() => {});
      }
      await api("/api/preferences", {
        method: "PATCH",
        body: JSON.stringify({ reminder_lead_days, calendar_pref, browser_notifications }),
      });
      state.dashboard = await api("/api/dashboard");
    }

    if (state.wizardStep < 7) {
      state.wizardStep++;
      renderWizard();
    } else {
      await api("/api/preferences", { method: "PATCH", body: JSON.stringify({ onboarding_completed: true }) });
      await loadDashboard();
    }
  });

  // ---- Main Shell Rendering ----
  function renderShell() {
    const d = state.dashboard;
    const openTasks = d.tasks.filter((t) => t.status !== "Completed").length;
    const pendingRem = d.reminders.filter((r) => r.status === "Pending").length;
    const subjs = d.categories.filter((c) => c.kind === "subject").length;
    const clubs = d.categories.filter((c) => c.kind === "club").length;

    document.getElementById("navBadgeTasks").textContent = openTasks;
    document.getElementById("navBadgeEvents").textContent = d.calendar_events.length;
    document.getElementById("navBadgeAi").textContent = d.summaries.length;
    document.getElementById("navBadgeRem").textContent = pendingRem;
    document.getElementById("navBadgeSubj").textContent = subjs;
    document.getElementById("navBadgeClubs").textContent = clubs;
    document.getElementById("navBadgeDocs").textContent = d.documents.length;

    document.querySelectorAll(".nav-item[data-section]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-section") === state.section);
    });

    const pill = document.getElementById("slackStatusPill");
    if (d.slack.status === "connected") {
      pill.className = "badge badge-emerald";
      pill.textContent = `Connected: ${d.slack.team_name}`;
    } else if (d.slack.status === "expired" || d.slack.status === "revoked") {
      pill.className = "badge badge-rose";
      pill.textContent = `Slack ${d.slack.status.toUpperCase()}`;
    } else {
      pill.className = "badge";
      pill.textContent = "Slack Disconnected";
    }

    const unread = d.notifications.filter((n) => !n.is_read).length;
    const notifCount = document.getElementById("notifCount");
    notifCount.textContent = unread;
    notifCount.classList.toggle("hidden", unread === 0);

    renderBanners();
    renderSection();
  }

  function renderBanners() {
    const d = state.dashboard;
    const banners = [];
    const hasDemo = d.tasks.some((t) => t.is_demo) || d.summaries.some((s) => s.is_demo);

    if (hasDemo) {
      banners.push(`
        <div class="banner banner-demo">
          <div>
            <span class="badge badge-amber">DEMO DATA ACTIVE</span>
            <span style="margin-left:8px;font-size:0.88rem;">You are viewing clearly labeled sample data. Connect your Slack account for live workspace data.</span>
          </div>
          <button id="clearDemoBannerBtn" class="btn btn-secondary btn-sm" type="button">Clear Demo Data</button>
        </div>
      `);
    }

    if (d.slack.status === "expired" || d.slack.status === "revoked") {
      banners.push(`
        <div class="banner banner-warn">
          <div>
            <strong>Slack Authorization ${esc(d.slack.status)}</strong>: ${esc(d.slack.last_error || "Please reconnect your Slack workspace.")}
          </div>
          <button id="reconnectSlackBtn" class="btn btn-primary btn-sm" type="button">Reconnect Slack</button>
        </div>
      `);
    }

    document.getElementById("globalBanners").innerHTML = banners.join("");
    document.getElementById("clearDemoBannerBtn")?.addEventListener("click", async () => {
      await api("/api/demo/clear", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("Demo data cleared.");
    });
    document.getElementById("reconnectSlackBtn")?.addEventListener("click", startSlackOAuth);
  }

  function filterBySearch(items, fields) {
    const q = state.search.trim().toLowerCase();
    if (!q) return items;
    return items.filter((item) =>
      fields.some((f) => JSON.stringify(item[f] || "").toLowerCase().includes(q))
    );
  }

  function renderSection() {
    const root = document.getElementById("sectionRoot");
    if (state.section === "overview") renderOverview(root);
    else if (state.section === "tasks") renderTasks(root);
    else if (state.section === "calendar") renderCalendar(root);
    else if (state.section === "subjects") renderCategorySection(root, "subject", "Academic Subjects");
    else if (state.section === "clubs") renderCategorySection(root, "club", "My Clubs & Organizations");
    else if (state.section === "documents") renderDocuments(root);
    else if (state.section === "ai") renderAiSummaries(root);
    else if (state.section === "reminders") renderReminders(root);
    else if (state.section === "settings") renderSettings(root);
  }

  // ---- Section: Overview ----
  function renderOverview(root) {
    const d = state.dashboard;
    const pending = d.tasks.filter((t) => t.status === "Pending" || t.status === "In Progress");
    const completed = d.tasks.filter((t) => t.status === "Completed");
    const overdue = d.tasks.filter((t) => t.status === "Overdue");
    const upcoming = d.digest.upcoming_deadlines || [];
    const announcements = d.digest.important_announcements || [];
    const recentDocs = d.documents.slice(0, 5);

    const disconnectedBlock = !d.slack.connected && !d.tasks.length
      ? `<div class="panel" style="text-align:center; padding: 32px;">
           <h2 style="margin:0 0 8px;">Your workspace is clean and disconnected</h2>
           <p style="color:var(--text-muted); max-width:560px; margin:0 auto 18px;">
             Connect your Slack account with strictly read-only OAuth permissions, add tasks manually, or load clearly labeled Sample Demo Data to preview every feature.
           </p>
           <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
             <button id="ovConnectSlack" class="btn btn-primary" type="button">Connect Slack (Read-Only)</button>
             <button id="ovNewTask" class="btn btn-secondary" type="button">+ Create Task</button>
             <button id="ovLoadDemo" class="btn btn-secondary" type="button">Load Sample Demo Data</button>
           </div>
         </div>`
      : "";

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">Overview &mdash; Focus Today</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">What is happening, what you need to do, deadlines, and documents in one private workspace.</div>
        </div>
        <button id="ovCreateTaskBtn" class="btn btn-primary" type="button">+ New Task</button>
      </div>

      ${disconnectedBlock}

      <div class="stats-grid">
        <div class="stat-card"><small>Total Pending / Active</small><div class="num">${pending.length}</div></div>
        <div class="stat-card"><small>Tasks Completed</small><div class="num" style="color:var(--emerald);">${completed.length}</div></div>
        <div class="stat-card"><small>Upcoming Deadlines (7d)</small><div class="num" style="color:var(--amber);">${upcoming.length}</div></div>
        <div class="stat-card"><small>Overdue Tasks</small><div class="num" style="color:var(--rose);">${overdue.length}</div></div>
      </div>

      <div class="grid-2">
        <section class="panel">
          <div class="panel-head">
            <h3>Upcoming Deadlines &amp; Overdue</h3>
            <button class="btn btn-secondary btn-sm" type="button" data-jump="tasks">View All Tasks</button>
          </div>
          ${[...overdue, ...upcoming].slice(0, 5).map(renderTaskRowCompact).join("") || `<div class="empty-state">No overdue or upcoming deadlines in the next 7 days.</div>`}
        </section>

        <section class="panel">
          <div class="panel-head">
            <h3>Important Announcements</h3>
            <button class="btn btn-secondary btn-sm" type="button" data-jump="ai">Open AI Summary</button>
          </div>
          ${announcements.slice(0, 4).map((a) => `
            <div class="task-card">
              <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                <strong>${esc(a.title)}</strong>
                ${a.is_demo ? `<span class="badge badge-amber">DEMO</span>` : `<span class="badge badge-accent">${esc(a.suggested_category_name)}</span>`}
              </div>
              <p style="margin:6px 0;color:var(--text-muted);font-size:0.87rem;">${esc(a.short_summary)}</p>
              ${a.slack_permalink ? `<a href="${esc(a.slack_permalink)}" target="_blank" style="font-size:0.8rem;color:var(--accent-hover);">Open Original Slack Thread &nearr;</a>` : ""}
            </div>
          `).join("") || `<div class="empty-state">No announcements extracted yet.</div>`}
        </section>
      </div>

      <section class="panel">
        <div class="panel-head">
          <h3>Recently Received Documents &amp; Links</h3>
          <button class="btn btn-secondary btn-sm" type="button" data-jump="documents">Open Document Library</button>
        </div>
        ${recentDocs.length
          ? `<div class="grid-3">${recentDocs.map((doc) => `
              <div class="task-card">
                <div style="display:flex;justify-content:space-between;gap:6px;">
                  <span class="badge badge-cyan">${esc(doc.file_type)}</span>
                  ${doc.is_demo ? `<span class="badge badge-amber">DEMO</span>` : ""}
                </div>
                <div style="font-weight:600;margin-top:8px;">${esc(doc.name)}</div>
                <div style="font-size:0.82rem;color:var(--text-muted);margin:4px 0 8px;">${esc(doc.category_name)} &bull; ${esc(doc.upload_date)}</div>
                <a href="${esc(doc.url)}" target="_blank" class="btn btn-secondary btn-sm">Open Resource &nearr;</a>
              </div>
            `).join("")}</div>`
          : `<div class="empty-state">No documents or links collected yet.</div>`}
      </section>
    `;

    root.querySelectorAll("[data-jump]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.section = btn.getAttribute("data-jump");
        renderShell();
      })
    );
    document.getElementById("ovCreateTaskBtn")?.addEventListener("click", () => openTaskModal());
    document.getElementById("ovNewTask")?.addEventListener("click", () => openTaskModal());
    document.getElementById("ovConnectSlack")?.addEventListener("click", startSlackOAuth);
    document.getElementById("ovLoadDemo")?.addEventListener("click", async () => {
      await api("/api/demo/load", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("Sample Demo Data loaded.");
    });
    bindTaskRowEvents(root);
  }

  function renderTaskRowCompact(t) {
    return `
      <div class="task-card ${t.status === "Overdue" ? "overdue" : ""} ${t.status === "Completed" ? "completed" : ""}">
        <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">
          <div>
            <strong>${esc(t.title)}</strong>
            <div style="font-size:0.82rem;color:var(--text-muted);">${esc(t.category_name)} &bull; Due: ${esc(t.deadline_label || "Not specified")}</div>
          </div>
          <div style="display:flex;gap:6px;">
            ${priorityBadge(t.priority)}
            ${statusBadge(t.status)}
          </div>
        </div>
      </div>
    `;
  }

  // ---- Section: My Tasks ----
  function renderTasks(root) {
    const d = state.dashboard;
    const tabs = ["All", "Pending", "In Progress", "Completed", "Overdue"];
    let tasks = filterBySearch(d.tasks, ["title", "bullets", "category_name", "assigned_person"]);
    if (state.taskFilter !== "All") {
      tasks = tasks.filter((t) => t.status === state.taskFilter);
    }
    if (state.categoryFilter !== "All") {
      tasks = tasks.filter((t) => t.category_name === state.categoryFilter);
    }

    const catNames = ["All", ...new Set(d.categories.map((c) => c.name))];

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">My Tasks</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">Smart tasks extracted from Slack plus your personal manually created tasks.</div>
        </div>
        <button id="newTaskBtn" class="btn btn-primary" type="button">+ Create Task</button>
      </div>

      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin-bottom:14px;">
        <div class="tab-bar" style="margin:0;">
          ${tabs.map((tab) => `<button class="tab-btn ${state.taskFilter === tab ? "active" : ""}" data-tf="${tab}" type="button">${tab}</button>`).join("")}
        </div>
        <select id="taskCategoryFilter" class="select" style="max-width:220px;">
          ${catNames.map((n) => `<option value="${esc(n)}" ${state.categoryFilter === n ? "selected" : ""}>Category: ${esc(n)}</option>`).join("")}
        </select>
      </div>

      ${tasks.length ? tasks.map(renderFullTaskCard).join("") : `<div class="empty-state">No tasks match the current filters.</div>`}
    `;

    root.querySelectorAll("[data-tf]").forEach((b) =>
      b.addEventListener("click", () => {
        state.taskFilter = b.getAttribute("data-tf");
        renderTasks(root);
      })
    );
    document.getElementById("taskCategoryFilter").addEventListener("change", (e) => {
      state.categoryFilter = e.target.value;
      renderTasks(root);
    });
    document.getElementById("newTaskBtn").addEventListener("click", () => openTaskModal());
    bindTaskRowEvents(root);
  }

  function renderFullTaskCard(t) {
    return `
      <article class="task-card ${t.status === "Overdue" ? "overdue" : ""} ${t.status === "Completed" ? "completed" : ""}">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:flex-start;">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <strong style="font-size:1.02rem;">${esc(t.title)}</strong>
              ${t.is_demo ? `<span class="badge badge-amber">DEMO DATA</span>` : ""}
              <span class="badge badge-accent">${esc(t.category_name)}</span>
              ${priorityBadge(t.priority)}
              ${statusBadge(t.status)}
            </div>
            <div style="font-size:0.83rem;color:var(--text-muted);margin-top:4px;">
              Assigned: <strong>${esc(t.assigned_person)}</strong> &bull;
              Created: ${esc(t.creation_date)} &bull;
              Deadline: <strong>${esc(t.deadline_label || "Not specified")}</strong>
            </div>
          </div>

          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <select class="select task-status-sel" data-id="${esc(t.id)}" style="width:auto;padding:5px 8px;font-size:0.8rem;">
              ${["Pending", "In Progress", "Completed", "Overdue"].map((st) => `<option value="${st}" ${t.status === st ? "selected" : ""}>${st}</option>`).join("")}
            </select>
            <button class="btn btn-secondary btn-sm task-edit-btn" data-id="${esc(t.id)}" type="button">Edit</button>
            <button class="btn btn-danger btn-sm task-del-btn" data-id="${esc(t.id)}" type="button">Delete</button>
          </div>
        </div>

        ${t.bullets?.length ? `<ul class="bullet-list">${t.bullets.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>` : ""}

        <div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:8px;font-size:0.82rem;color:var(--text-dim);">
          ${t.slack_permalink ? `<a href="${esc(t.slack_permalink)}" target="_blank" style="color:var(--accent-hover);">Original Slack Message &nearr;</a>` : ""}
          ${t.related_docs?.length ? `<span>Related resources: ${t.related_docs.map(esc).join(", ")}</span>` : ""}
        </div>
      </article>
    `;
  }

  function bindTaskRowEvents(root) {
    root.querySelectorAll(".task-status-sel").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const id = sel.getAttribute("data-id");
        await api(`/api/tasks/${id}`, { method: "PATCH", body: JSON.stringify({ status: sel.value }) });
        await loadDashboard();
        toast("Task status updated.");
      });
    });
    root.querySelectorAll(".task-edit-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.getAttribute("data-id");
        const task = state.dashboard.tasks.find((t) => t.id === id);
        if (task) openTaskModal(task);
      });
    });
    root.querySelectorAll(".task-del-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.getAttribute("data-id");
        await api(`/api/tasks/${id}`, { method: "DELETE" });
        await loadDashboard();
        toast("Task deleted.");
      });
    });
  }

  function openTaskModal(existing = null) {
    const cats = state.dashboard.categories;
    openModal(
      existing ? "Edit Task" : "Create New Task",
      `<form id="taskModalForm">
        <div class="field">
          <label>Task Title</label>
          <input id="tmTitle" class="input" required value="${esc(existing?.title || "")}" placeholder="e.g. Submit Electronics Lab Report" />
        </div>
        <div class="field">
          <label>Point-wise Description (one bullet per line)</label>
          <textarea id="tmBullets" class="textarea" rows="4" placeholder="Finalize circuit diagram&#10;Export oscilloscope plots">${esc((existing?.bullets || []).join("\n"))}</textarea>
        </div>
        <div class="grid-2">
          <div class="field">
            <label>Subject / Club / Project</label>
            <select id="tmCategory" class="select">
              ${cats.map((c) => `<option value="${esc(c.kind)}::${esc(c.name)}" ${existing?.category_name === c.name ? "selected" : ""}>[${esc(c.kind)}] ${esc(c.name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Assigned Person</label>
            <input id="tmAssignee" class="input" value="${esc(existing?.assigned_person || "You")}" />
          </div>
        </div>
        <div class="grid-3">
          <div class="field">
            <label>Deadline (Optional)</label>
            <input id="tmDeadline" class="input" type="date" value="${esc(existing?.deadline || "")}" />
          </div>
          <div class="field">
            <label>Priority</label>
            <select id="tmPriority" class="select">
              ${["High", "Medium", "Low"].map((p) => `<option value="${p}" ${existing?.priority === p ? "selected" : ""}>${p}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Status</label>
            <select id="tmStatus" class="select">
              ${["Pending", "In Progress", "Completed", "Overdue"].map((s) => `<option value="${s}" ${existing?.status === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="field">
          <label>Original Slack Message Link (Optional)</label>
          <input id="tmSlackLink" class="input" type="url" value="${esc(existing?.slack_permalink || "")}" placeholder="https://..." />
        </div>
        <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:12px;">
          <button class="btn btn-primary" type="submit">${existing ? "Save Changes" : "Create Task"}</button>
        </div>
      </form>`
    );

    document.getElementById("taskModalForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const [category_kind, category_name] = document.getElementById("tmCategory").value.split("::");
      const deadline = document.getElementById("tmDeadline").value;
      const payload = {
        title: document.getElementById("tmTitle").value,
        bullets: document.getElementById("tmBullets").value,
        category_kind,
        category_name,
        assigned_person: document.getElementById("tmAssignee").value || "Not specified",
        deadline,
        deadline_label: deadline || "Not specified",
        priority: document.getElementById("tmPriority").value,
        status: document.getElementById("tmStatus").value,
        slack_permalink: document.getElementById("tmSlackLink").value,
      };
      if (existing) {
        await api(`/api/tasks/${existing.id}`, { method: "PATCH", body: JSON.stringify(payload) });
        toast("Task updated.");
      } else {
        await api("/api/tasks", { method: "POST", body: JSON.stringify(payload) });
        toast("Task created.");
      }
      closeModal();
      await loadDashboard();
    });
  }

  // ---- Section: Calendar (Daily, Weekly, Monthly, Agenda) ----
  function renderCalendar(root) {
    const d = state.dashboard;
    const events = filterBySearch(d.calendar_events, ["title", "description", "category_name", "event_type"]);
    const cursor = state.calendarCursor;
    const year = cursor.getFullYear();
    const month = cursor.getMonth();

    const legend = `
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;">
        <span class="badge ev-deadline">Deadlines</span>
        <span class="badge ev-meeting">Meetings</span>
        <span class="badge ev-assignment">Assignments</span>
        <span class="badge ev-club_event">Club Events</span>
        <span class="badge ev-reminder">Personal Reminders</span>
        <span class="badge ev-announcement">Announcements</span>
      </div>
    `;

    let bodyHtml = "";
    if (state.calendarView === "month") {
      const firstDay = new Date(year, month, 1);
      const startOffset = firstDay.getDay();
      const daysInMonth = new Date(year, month + 1, 0).getDate();
      const cells = [];
      ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].forEach((w) => cells.push(`<div class="cal-weekday">${w}</div>`));
      for (let i = 0; i < startOffset; i++) cells.push(`<div class="cal-cell muted"></div>`);
      const today = todayIso();
      for (let day = 1; day <= daysInMonth; day++) {
        const iso = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
        const dayEvents = events.filter((ev) => ev.event_date === iso);
        cells.push(`
          <div class="cal-cell ${iso === today ? "today" : ""}">
            <div class="cal-day-num">${day}</div>
            ${dayEvents.map((ev) => `<button class="cal-chip ev-${esc(ev.event_type)}" data-ev-id="${esc(ev.id)}" type="button">${esc(ev.title)}</button>`).join("")}
          </div>
        `);
      }
      bodyHtml = `<div class="cal-month-grid">${cells.join("")}</div>`;
    } else if (state.calendarView === "week") {
      const start = new Date(cursor);
      start.setDate(cursor.getDate() - cursor.getDay());
      const cols = [];
      for (let i = 0; i < 7; i++) {
        const dt = new Date(start);
        dt.setDate(start.getDate() + i);
        const iso = dt.toISOString().slice(0, 10);
        const dayEvents = events.filter((ev) => ev.event_date === iso);
        cols.push(`
          <div class="cal-cell ${iso === todayIso() ? "today" : ""}" style="min-height:180px;">
            <div class="cal-day-num">${dt.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}</div>
            ${dayEvents.map((ev) => `<button class="cal-chip ev-${esc(ev.event_type)}" data-ev-id="${esc(ev.id)}" type="button">${esc(ev.event_time)} &bull; ${esc(ev.title)}</button>`).join("") || `<span style="font-size:0.75rem;color:var(--text-dim);">No events</span>`}
          </div>
        `);
      }
      bodyHtml = `<div class="cal-month-grid">${cols.join("")}</div>`;
    } else if (state.calendarView === "day") {
      const iso = cursor.toISOString().slice(0, 10);
      const dayEvents = events.filter((ev) => ev.event_date === iso);
      bodyHtml = `
        <div class="panel">
          <h3>Events on ${esc(iso)}</h3>
          ${dayEvents.map((ev) => `
            <div class="task-card" style="cursor:pointer;" data-ev-id="${esc(ev.id)}">
              <div style="display:flex;justify-content:space-between;gap:8px;">
                <strong>${esc(ev.title)}</strong>
                <span class="badge ev-${esc(ev.event_type)}">${esc(ev.event_type.replace("_", " "))}</span>
              </div>
              <div style="font-size:0.84rem;color:var(--text-muted);margin-top:4px;">${esc(ev.event_time)} &bull; ${esc(ev.category_name)}</div>
            </div>
          `).join("") || `<div class="empty-state">No events scheduled for ${esc(iso)}.</div>`}
        </div>
      `;
    } else {
      // Agenda View
      bodyHtml = events.length
        ? events.map((ev) => `
            <div class="task-card" style="cursor:pointer;" data-ev-id="${esc(ev.id)}">
              <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                <div>
                  <strong>${esc(ev.title)}</strong>
                  <div style="font-size:0.83rem;color:var(--text-muted);">${esc(ev.event_date)} (${esc(ev.event_time)}) &bull; ${esc(ev.category_name)}</div>
                </div>
                <span class="badge ev-${esc(ev.event_type)}">${esc(ev.event_type.replace("_", " "))}</span>
              </div>
            </div>
          `).join("")
        : `<div class="empty-state">No calendar events yet.</div>`;
    }

    const headerLabel = cursor.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">Calendar &mdash; ${esc(headerLabel)}</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">Click any event to inspect its description, associated task, Slack message, and documents.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button id="calPrev" class="btn btn-secondary btn-sm" type="button">&larr;</button>
          <button id="calToday" class="btn btn-secondary btn-sm" type="button">Today</button>
          <button id="calNext" class="btn btn-secondary btn-sm" type="button">&rarr;</button>
          <button id="calAddEv" class="btn btn-primary btn-sm" type="button">+ Add Event</button>
        </div>
      </div>

      <div class="tab-bar">
        ${[["day", "Daily"], ["week", "Weekly"], ["month", "Monthly"], ["agenda", "Agenda"]].map(([k, lbl]) =>
          `<button class="tab-btn ${state.calendarView === k ? "active" : ""}" data-cv="${k}" type="button">${lbl} View</button>`
        ).join("")}
      </div>

      ${legend}
      ${bodyHtml}
    `;

    root.querySelectorAll("[data-cv]").forEach((b) =>
      b.addEventListener("click", () => {
        state.calendarView = b.getAttribute("data-cv");
        renderCalendar(root);
      })
    );
    document.getElementById("calToday").addEventListener("click", () => {
      state.calendarCursor = new Date();
      renderCalendar(root);
    });
    document.getElementById("calPrev").addEventListener("click", () => {
      const step = state.calendarView === "day" ? -1 : state.calendarView === "week" ? -7 : -30;
      state.calendarCursor = new Date(state.calendarCursor.getTime() + step * 86400000);
      renderCalendar(root);
    });
    document.getElementById("calNext").addEventListener("click", () => {
      const step = state.calendarView === "day" ? 1 : state.calendarView === "week" ? 7 : 30;
      state.calendarCursor = new Date(state.calendarCursor.getTime() + step * 86400000);
      renderCalendar(root);
    });
    document.getElementById("calAddEv").addEventListener("click", openAddEventModal);

    root.querySelectorAll("[data-ev-id]").forEach((el) => {
      el.addEventListener("click", () => {
        const ev = d.calendar_events.find((x) => x.id === el.getAttribute("data-ev-id"));
        if (!ev) return;
        const linkedTask = d.tasks.find((t) => t.id === ev.task_id);
        openModal(
          ev.title,
          `
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
              <span class="badge ev-${esc(ev.event_type)}">${esc(ev.event_type.replace("_", " "))}</span>
              <span class="badge badge-accent">${esc(ev.category_name)}</span>
              <span class="badge">${esc(ev.event_date)} &bull; ${esc(ev.event_time)}</span>
            </div>
            <p style="color:var(--text-muted);">${esc(ev.description || "No additional description.")}</p>
            ${linkedTask ? `<div class="task-card"><strong>Associated Task:</strong> ${esc(linkedTask.title)} (${esc(linkedTask.status)})</div>` : ""}
            ${ev.related_docs?.length ? `<div class="task-card"><strong>Related Documents:</strong><ul class="bullet-list">${ev.related_docs.map((doc) => `<li>${esc(doc)}</li>`).join("")}</ul></div>` : ""}
            ${ev.slack_permalink ? `<a href="${esc(ev.slack_permalink)}" target="_blank" class="btn btn-primary btn-sm">Open Original Slack Message &nearr;</a>` : ""}
          `
        );
      });
    });
  }

  function openAddEventModal() {
    const cats = state.dashboard.categories;
    openModal(
      "Add Calendar Event",
      `<form id="addEventForm">
        <div class="field"><label>Title</label><input id="evTitle" class="input" required /></div>
        <div class="grid-2">
          <div class="field"><label>Date</label><input id="evDate" class="input" type="date" required value="${todayIso()}" /></div>
          <div class="field"><label>Time</label><input id="evTime" class="input" value="10:00" /></div>
        </div>
        <div class="grid-2">
          <div class="field"><label>Event Type</label>
            <select id="evType" class="select">
              <option value="deadline">Deadline</option>
              <option value="meeting">Meeting</option>
              <option value="assignment">Assignment</option>
              <option value="club_event">Club Event</option>
              <option value="reminder">Personal Reminder</option>
              <option value="announcement">Announcement</option>
            </select>
          </div>
          <div class="field"><label>Category</label>
            <select id="evCat" class="select">
              ${cats.map((c) => `<option value="${esc(c.kind)}::${esc(c.name)}">${esc(c.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="field"><label>Description</label><textarea id="evDesc" class="textarea" rows="3"></textarea></div>
        <button class="btn btn-primary" type="submit">Save Event</button>
      </form>`
    );
    document.getElementById("addEventForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const [category_kind, category_name] = document.getElementById("evCat").value.split("::");
      await api("/api/calendar", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("evTitle").value,
          event_date: document.getElementById("evDate").value,
          event_time: document.getElementById("evTime").value,
          event_type: document.getElementById("evType").value,
          category_kind,
          category_name,
          description: document.getElementById("evDesc").value,
        }),
      });
      closeModal();
      await loadDashboard();
      toast("Calendar event saved.");
    });
  }

  // ---- Section: Subjects / My Clubs ----
  function renderCategorySection(root, kind, heading) {
    const d = state.dashboard;
    const cats = d.categories.filter((c) => c.kind === kind || (kind === "club" && c.kind === "project"));
    const activeCat = state.selectedCategoryDetail && cats.some((c) => c.name === state.selectedCategoryDetail)
      ? state.selectedCategoryDetail
      : cats[0]?.name || "";

    const catTasks = d.tasks.filter((t) => t.category_name === activeCat);
    const catDocs = d.documents.filter((doc) => doc.category_name === activeCat);
    const catAnn = d.summaries.filter((s) => s.suggested_category_name === activeCat);

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">${esc(heading)}</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">AI suggests categories automatically; create custom categories or reassign items anytime.</div>
        </div>
        <button id="addCatModalBtn" class="btn btn-primary" type="button">+ Add ${kind === "subject" ? "Subject" : "Club / Project"}</button>
      </div>

      <div class="grid-3" style="margin-bottom:18px;">
        ${cats.map((c) => {
          const count = d.tasks.filter((t) => t.category_name === c.name && t.status !== "Completed").length;
          const docCount = d.documents.filter((doc) => doc.category_name === c.name).length;
          return `
            <div class="task-card" style="cursor:pointer; border-color:${c.name === activeCat ? "var(--accent)" : "var(--border)"};" data-pick-cat="${esc(c.name)}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${esc(c.name)}</strong>
                <span class="badge">${esc(c.kind)}</span>
              </div>
              <div style="font-size:0.83rem;color:var(--text-muted);margin-top:6px;">
                ${count} active tasks &bull; ${docCount} documents
              </div>
            </div>
          `;
        }).join("")}
      </div>

      ${activeCat ? `
        <div class="panel">
          <div class="panel-head">
            <h3>${esc(activeCat)} &mdash; Workspace</h3>
          </div>
          <div class="grid-2">
            <div>
              <h4 style="margin-top:0;">Tasks (${catTasks.length})</h4>
              ${catTasks.map(renderFullTaskCard).join("") || `<div class="empty-state">No tasks in ${esc(activeCat)} yet.</div>`}
            </div>
            <div>
              <h4 style="margin-top:0;">Documents &amp; Announcements (${catDocs.length + catAnn.length})</h4>
              ${catDocs.map((doc) => `
                <div class="task-card">
                  <span class="badge badge-cyan">${esc(doc.file_type)}</span>
                  <strong style="margin-left:6px;">${esc(doc.name)}</strong>
                  <div style="margin-top:6px;"><a href="${esc(doc.url)}" target="_blank" style="color:var(--accent-hover);font-size:0.84rem;">Open Resource &nearr;</a></div>
                </div>
              `).join("")}
              ${catAnn.map((s) => `
                <div class="task-card">
                  <strong>${esc(s.title)}</strong>
                  <p style="margin:6px 0 0;color:var(--text-muted);font-size:0.85rem;">${esc(s.short_summary)}</p>
                </div>
              `).join("")}
              ${catDocs.length + catAnn.length === 0 ? `<div class="empty-state">No resources or announcements in ${esc(activeCat)} yet.</div>` : ""}
            </div>
          </div>
        </div>
      ` : ""}
    `;

    root.querySelectorAll("[data-pick-cat]").forEach((el) =>
      el.addEventListener("click", () => {
        state.selectedCategoryDetail = el.getAttribute("data-pick-cat");
        renderCategorySection(root, kind, heading);
      })
    );

    document.getElementById("addCatModalBtn").addEventListener("click", () => {
      openModal(
        `Add Custom ${kind === "subject" ? "Subject" : "Club or Project"}`,
        `<form id="addCatForm">
          <div class="field">
            <label>Category Type</label>
            <select id="acKind" class="select">
              <option value="subject" ${kind === "subject" ? "selected" : ""}>Academic Subject</option>
              <option value="club" ${kind === "club" ? "selected" : ""}>Club / Organization</option>
              <option value="project">Project</option>
            </select>
          </div>
          <div class="field"><label>Name</label><input id="acName" class="input" required placeholder="e.g. Machine Learning or AI Research Club" /></div>
          <button class="btn btn-primary" type="submit">Create Category</button>
        </form>`
      );
      document.getElementById("addCatForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await api("/api/categories", {
            method: "POST",
            body: JSON.stringify({
              kind: document.getElementById("acKind").value,
              name: document.getElementById("acName").value,
            }),
          });
          closeModal();
          await loadDashboard();
          toast("Category added.");
        } catch (err) {
          toast(err.message);
        }
      });
    });

    bindTaskRowEvents(root);
  }

  // ---- Section: Documents ----
  function renderDocuments(root) {
    const d = state.dashboard;
    let docs = filterBySearch(d.documents, ["name", "file_type", "category_name", "task_title", "conversation_label"]);
    const types = ["All", ...new Set(d.documents.map((doc) => doc.file_type))];
    if (state.docFilter !== "All") {
      docs = docs.filter((doc) => doc.file_type === state.docFilter);
    }

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">Centralized Document &amp; Link Library</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">All PDFs, Word, Excel, PowerPoint, Google Docs, Drive links, images &amp; URLs indexed without duplicating files.</div>
        </div>
        <button id="addDocBtn" class="btn btn-primary" type="button">+ Add Resource Link</button>
      </div>

      <div class="tab-bar">
        ${types.map((tp) => `<button class="tab-btn ${state.docFilter === tp ? "active" : ""}" data-df="${esc(tp)}" type="button">${esc(tp)}</button>`).join("")}
      </div>

      ${docs.length
        ? `<div class="grid-2">${docs.map((doc) => `
            <article class="task-card">
              <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                <span class="badge badge-cyan">${esc(doc.file_type)}</span>
                <div style="display:flex;gap:6px;">
                  ${doc.is_demo ? `<span class="badge badge-amber">DEMO</span>` : ""}
                  <span class="badge badge-accent">${esc(doc.category_name)}</span>
                </div>
              </div>
              <h3 style="margin:10px 0 4px;font-size:1rem;">${esc(doc.name)}</h3>
              <div style="font-size:0.83rem;color:var(--text-muted);">
                ${doc.task_title ? `Task: <strong>${esc(doc.task_title)}</strong> &bull; ` : ""}
                Source: ${esc(doc.conversation_label || "Manual")} &bull; Date: ${esc(doc.upload_date)}
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
                <a href="${esc(doc.url)}" target="_blank" class="btn btn-primary btn-sm">Open Resource &nearr;</a>
                ${doc.slack_permalink ? `<a href="${esc(doc.slack_permalink)}" target="_blank" class="btn btn-secondary btn-sm">Slack Thread &nearr;</a>` : ""}
                <button class="btn btn-danger btn-sm doc-del-btn" data-id="${esc(doc.id)}" type="button">Remove</button>
              </div>
            </article>
          `).join("")}</div>`
        : `<div class="empty-state">No documents or links match this filter.</div>`}
    `;

    root.querySelectorAll("[data-df]").forEach((b) =>
      b.addEventListener("click", () => {
        state.docFilter = b.getAttribute("data-df");
        renderDocuments(root);
      })
    );
    root.querySelectorAll(".doc-del-btn").forEach((b) =>
      b.addEventListener("click", async () => {
        await api(`/api/documents/${b.getAttribute("data-id")}`, { method: "DELETE" });
        await loadDashboard();
        toast("Resource link removed.");
      })
    );
    document.getElementById("addDocBtn").addEventListener("click", () => {
      const cats = d.categories;
      openModal(
        "Add Document or Resource Link",
        `<form id="addDocForm">
          <div class="field"><label>Document Name</label><input id="adName" class="input" required placeholder="e.g. Calculus Midterm Formula Sheet.pdf" /></div>
          <div class="grid-2">
            <div class="field"><label>File Type</label>
              <select id="adType" class="select">
                <option>PDF</option><option>Word Document</option><option>Excel File</option>
                <option>PowerPoint</option><option>Google Docs</option><option>Google Drive</option>
                <option>Image</option><option>Website Link</option>
              </select>
            </div>
            <div class="field"><label>Subject / Club</label>
              <select id="adCat" class="select">
                ${cats.map((c) => `<option value="${esc(c.kind)}::${esc(c.name)}">${esc(c.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="field"><label>Direct Link URL</label><input id="adUrl" class="input" type="url" required placeholder="https://..." /></div>
          <button class="btn btn-primary" type="submit">Save Reference</button>
        </form>`
      );
      document.getElementById("addDocForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const [category_kind, category_name] = document.getElementById("adCat").value.split("::");
        await api("/api/documents", {
          method: "POST",
          body: JSON.stringify({
            name: document.getElementById("adName").value,
            file_type: document.getElementById("adType").value,
            category_kind,
            category_name,
            url: document.getElementById("adUrl").value,
          }),
        });
        closeModal();
        await loadDashboard();
        toast("Resource reference added.");
      });
    });
  }

  // ---- Section: AI Summary ----
  function renderAiSummaries(root) {
    const d = state.dashboard;
    const digest = d.digest;
    const sums = filterBySearch(d.summaries, ["title", "short_summary", "raw_text", "channel_name"]);

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">AI Summary &amp; Conversation Digest</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">Engine: <strong>${esc(d.capabilities.openai_model)}</strong> &bull; Strictly grounded (unclear fields marked <code>Not specified</code>).</div>
        </div>
      </div>

      <div class="grid-2">
        <section class="panel">
          <h3>Daily Slack Summary (${esc(digest.daily_summary.date)})</h3>
          ${digest.daily_summary.highlights.length
            ? `<ul class="bullet-list">${digest.daily_summary.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>`
            : `<p style="color:var(--text-muted);">No Slack activity summarized today.</p>`}
        </section>

        <section class="panel">
          <h3>Weekly Slack Summary (${esc(digest.weekly_summary.range)})</h3>
          ${digest.weekly_summary.highlights.length
            ? `<ul class="bullet-list">${digest.weekly_summary.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>`
            : `<p style="color:var(--text-muted);">No weekly Slack activity yet.</p>`}
        </section>
      </div>

      <section class="panel">
        <h3>Conversation-by-Conversation AI Breakdowns (${sums.length})</h3>
        ${sums.length ? sums.map((s) => `
          <article class="task-card">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;align-items:center;">
              <div>
                <strong style="font-size:1.05rem;">${esc(s.title)}</strong>
                <div style="font-size:0.82rem;color:var(--text-muted);">${esc(s.channel_name || "#slack")} &bull; From ${esc(s.sender_name || "Member")} &bull; ${esc(s.message_date || "")}</div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                ${s.is_demo ? `<span class="badge badge-amber">DEMO DATA</span>` : ""}
                <span class="badge badge-accent">${esc(s.suggested_category_name)}</span>
                <span class="badge badge-emerald">${esc(s.engine_used)}</span>
              </div>
            </div>

            <div class="grid-2" style="margin-top:12px;">
              <div style="padding:12px;border-radius:9px;background:var(--bg-surface);border:1px solid var(--border);">
                <div style="font-size:0.75rem;color:var(--text-dim);margin-bottom:6px;">ORIGINAL SLACK MESSAGE</div>
                <div style="font-family:var(--mono);font-size:0.82rem;color:var(--text-muted);">${esc(s.raw_text)}</div>
              </div>
              <div style="padding:12px;border-radius:9px;background:rgba(16,185,129,0.06);border:1px solid rgba(16,185,129,0.22);">
                <div style="font-size:0.75rem;color:var(--emerald);margin-bottom:6px;">AI PLAIN-ENGLISH BREAKDOWN</div>
                <ul class="bullet-list" style="margin-top:0;">${s.bullets.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>
                <div style="font-size:0.82rem;color:var(--text-muted);">
                  <strong>Decisions:</strong> ${s.decisions.map(esc).join("; ")}<br/>
                  <strong>Deadlines:</strong> ${s.deadlines.map(esc).join(", ")}
                </div>
              </div>
            </div>
            ${s.slack_permalink ? `<div style="margin-top:8px;"><a href="${esc(s.slack_permalink)}" target="_blank" style="font-size:0.83rem;color:var(--accent-hover);">Open Original Slack Discussion &nearr;</a></div>` : ""}
          </article>
        `).join("") : `<div class="empty-state">No AI summaries generated yet. Connect Slack or load Sample Demo Data to see AI breakdowns.</div>`}
      </section>
    `;
  }

  // ---- Section: Reminders ----
  function renderReminders(root) {
    const d = state.dashboard;
    const rems = d.reminders;
    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">Deadlines &amp; Reminders</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">Automatic deadline alerts and custom reminders (1 day, 3 days, 1 week before).</div>
        </div>
        <button id="addRemBtn" class="btn btn-primary" type="button">+ Custom Reminder</button>
      </div>

      ${rems.length ? rems.map((r) => `
        <div class="task-card">
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:center;">
            <div>
              <strong>${esc(r.title)}</strong>
              <div style="font-size:0.83rem;color:var(--text-muted);">
                Notify on: <strong>${esc(r.remind_at)}</strong> (${esc(r.offset_label)}) &bull; Status: <strong>${esc(r.status)}</strong>
              </div>
            </div>
            <div style="display:flex;gap:6px;">
              ${r.is_demo ? `<span class="badge badge-amber">DEMO</span>` : ""}
              ${r.status === "Pending"
                ? `<button class="btn btn-secondary btn-sm rem-act" data-id="${esc(r.id)}" data-st="Completed" type="button">Mark Completed</button>
                   <button class="btn btn-danger btn-sm rem-act" data-id="${esc(r.id)}" data-st="Dismissed" type="button">Dismiss</button>`
                : `<span class="badge">${esc(r.status)}</span>`}
            </div>
          </div>
        </div>
      `).join("") : `<div class="empty-state">No reminders scheduled.</div>`}
    `;

    root.querySelectorAll(".rem-act").forEach((b) =>
      b.addEventListener("click", async () => {
        await api(`/api/reminders/${b.getAttribute("data-id")}`, {
          method: "PATCH",
          body: JSON.stringify({ status: b.getAttribute("data-st") }),
        });
        await loadDashboard();
        toast("Reminder updated.");
      })
    );

    document.getElementById("addRemBtn").addEventListener("click", () => {
      openModal(
        "Create Custom Reminder",
        `<form id="addRemForm">
          <div class="field"><label>Reminder Title</label><input id="rmTitle" class="input" required placeholder="e.g. Submit Robotics CAD files" /></div>
          <div class="grid-2">
            <div class="field"><label>Remind Date</label><input id="rmDate" class="input" type="date" required value="${todayIso()}" /></div>
            <div class="field"><label>Lead Time Label</label>
              <select id="rmOffset" class="select">
                <option>1 day before</option>
                <option>3 days before</option>
                <option>1 week before</option>
                <option>On deadline day</option>
                <option>Custom</option>
              </select>
            </div>
          </div>
          <button class="btn btn-primary" type="submit">Create Reminder</button>
        </form>`
      );
      document.getElementById("addRemForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        await api("/api/reminders", {
          method: "POST",
          body: JSON.stringify({
            title: document.getElementById("rmTitle").value,
            remind_at: document.getElementById("rmDate").value,
            offset_label: document.getElementById("rmOffset").value,
          }),
        });
        closeModal();
        await loadDashboard();
        toast("Custom reminder scheduled.");
      });
    });
  }

  // ---- Section: Privacy & Settings ----
  function renderSettings(root) {
    const d = state.dashboard;
    const sess = d.session || {};
    const sessLabel = sess.remember_me
      ? `2-Month Stay-Signed-In Active (${sess.session_days || 60} days)`
      : `Standard Session (${sess.session_days || 1} day)`;
    const sessExp = sess.expires_at ? sess.expires_at.slice(0, 10) : "Active";

    root.innerHTML = `
      <div class="panel-head">
        <div>
          <h1 style="margin:0;font-size:1.5rem;">Privacy, Slack Connection &amp; Settings</h1>
          <div style="color:var(--text-muted);font-size:0.9rem;">
            Signed in privately as <strong>${esc(d.user.email)}</strong> &bull;
            <span class="badge ${sess.remember_me ? "badge-cyan" : ""}">${esc(sessLabel)} (Expires ${esc(sessExp)})</span>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <section class="panel">
          <h3>Slack Account Integration (Read-Only)</h3>
          <p style="color:var(--text-muted);font-size:0.88rem;">
            Status: <strong>${esc(d.slack.status.toUpperCase())}</strong>
            ${d.slack.team_name ? ` &bull; Workspace: <strong>${esc(d.slack.team_name)}</strong>` : ""}
            ${d.slack.last_synced_at ? `<br/>Last synced: ${esc(d.slack.last_synced_at)}` : ""}
          </p>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">
            ${d.slack.connected
              ? `<button id="setSyncBtn" class="btn btn-primary btn-sm" type="button">Sync Now</button>
                 <button id="setDiscBtn" class="btn btn-danger btn-sm" type="button">Disconnect Slack</button>`
              : `<button id="setConnBtn" class="btn btn-primary btn-sm" type="button">Connect Slack (OAuth 2.0)</button>`}
          </div>
          <div style="font-size:0.82rem;color:var(--text-dim);">
            <strong>Enforced Read-Only Scopes:</strong><br/>
            ${d.capabilities.read_only_scopes.map((s) => `<code>${esc(s)}</code>`).join(", ")}
          </div>
        </section>

        <section class="panel">
          <h3>Gmail Login OTP Delivery (Required Every Login)</h3>
          <p style="color:var(--text-muted);font-size:0.86rem;">
            Recipient Gmail: <strong>${esc(d.user.otp_email || d.user.email)}</strong> &bull;
            SMTP: <strong>${d.capabilities.gmail_smtp_configured ? "Gmail SMTP Ready (Live Email)" : "Simulator Fallback"}</strong>
          </p>
          <form id="gmailOtpForm" style="display:flex;flex-direction:column;gap:8px;">
            <input id="setOtpEmailInput" class="input" type="email" value="${esc(d.user.otp_email || d.user.email)}" placeholder="Recipient Gmail (e.g. you@gmail.com)" />
            <input id="setSmtpUserInput" class="input" type="email" placeholder="Sender Gmail (for SMTP, e.g. you@gmail.com)" />
            <input id="setSmtpAppPwInput" class="input" type="password" placeholder="16-char Gmail App Password (optional if set in .env)" />
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="btn btn-primary btn-sm" type="submit">Save &amp; Send Test Gmail OTP</button>
              ${d.capabilities.gmail_smtp_configured ? `<button id="clearSmtpBtn" class="btn btn-danger btn-sm" type="button">Clear Saved SMTP</button>` : ""}
            </div>
          </form>
        </section>
      </div>

      <div class="grid-2">
        <section class="panel">
          <h3>Updates &amp; Official Portal</h3>
          <p style="color:var(--text-muted);font-size:0.88rem;">
            Installed Version: <strong>v${esc(d.version)}</strong> &bull; AI Engine: <strong>${esc(d.capabilities.openai_model)}</strong>
          </p>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="checkUpdatesBtn" class="btn btn-secondary btn-sm" type="button">Check for Updates</button>
            <a href="download.html" class="btn btn-secondary btn-sm">Desktop App &amp; Releases &nearr;</a>
            <a href="support.html" class="btn btn-secondary btn-sm">Support &amp; FAQ &nearr;</a>
          </div>
          <div id="updateStatusBox" style="margin-top:10px;font-size:0.85rem;color:var(--text-muted);"></div>
        </section>

        <section class="panel">
          <h3>Demo Sandbox &amp; Data Privacy Controls</h3>
          <p style="color:var(--text-muted);font-size:0.88rem;">
            All tasks, summaries, documents, and encrypted Slack tokens live strictly inside your private account partition.
          </p>
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button id="setLoadDemo" class="btn btn-secondary btn-sm" type="button">Load Sample Demo Data</button>
            <button id="setClearDemo" class="btn btn-secondary btn-sm" type="button">Clear Demo Data</button>
            <button id="setPurgeData" class="btn btn-danger btn-sm" type="button">Delete All Synced Data</button>
            <button id="setLogoutWipe" class="btn btn-danger btn-sm" type="button">Sign Out &amp; Remove All Data</button>
            <button id="setDeleteAccount" class="btn btn-danger btn-sm" type="button">Permanently Delete Account</button>
          </div>
        </section>
      </div>
    `;

    document.getElementById("gmailOtpForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const payload = {
          otp_email: document.getElementById("setOtpEmailInput").value.trim(),
          gmail_smtp_user: document.getElementById("setSmtpUserInput").value.trim(),
          gmail_app_password: document.getElementById("setSmtpAppPwInput").value.trim(),
          send_test: true,
        };
        const res = await api("/api/preferences/gmail-otp", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        await loadDashboard();
        const mode = res.delivery?.delivery_mode;
        if (mode === "gmail_smtp") {
          toast("Test 6-digit OTP email sent to your Gmail!");
        } else if (res.delivery?.simulated_email_message) {
          toast("Saved recipient email. Simulator test OTP: " + res.delivery.simulated_email_message.split(": ").pop());
        } else {
          toast("Gmail OTP settings saved.");
        }
      } catch (err) {
        toast(err.message);
      }
    });
    document.getElementById("clearSmtpBtn")?.addEventListener("click", async () => {
      await api("/api/preferences/gmail-otp", {
        method: "POST",
        body: JSON.stringify({ clear_smtp: true }),
      });
      await loadDashboard();
      toast("Saved Gmail SMTP credentials cleared.");
    });

    document.getElementById("setConnBtn")?.addEventListener("click", startSlackOAuth);
    document.getElementById("setSyncBtn")?.addEventListener("click", syncSlackNow);
    document.getElementById("setDiscBtn")?.addEventListener("click", async () => {
      await api("/api/slack/disconnect", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("Slack disconnected and token revoked.");
    });
    document.getElementById("setLoadDemo").addEventListener("click", async () => {
      await api("/api/demo/load", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("Sample Demo Data loaded.");
    });
    document.getElementById("setClearDemo").addEventListener("click", async () => {
      await api("/api/demo/clear", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("Demo data cleared.");
    });
    document.getElementById("setPurgeData").addEventListener("click", async () => {
      if (!confirm("Delete all synced Slack messages, summaries, tasks, reminders, and documents?")) return;
      await api("/api/privacy/purge-data", { method: "POST", body: "{}" });
      await loadDashboard();
      toast("All synced data permanently deleted.");
    });
    document.getElementById("setLogoutWipe").addEventListener("click", openLogoutWipeModal);
    document.getElementById("setDeleteAccount").addEventListener("click", async () => {
      if (!confirm("Permanently delete your SlackSync account and all private data? This cannot be undone.")) return;
      await api("/api/account", { method: "DELETE" });
      state.authenticated = false;
      showAuthScreen();
      toast("Account deleted.");
    });
    document.getElementById("checkUpdatesBtn").addEventListener("click", async () => {
      const box = document.getElementById("updateStatusBox");
      box.textContent = "Checking official release manifest...";
      const res = await api("/api/updates/check");
      box.innerHTML = res.update_available
        ? `Update available: <strong>v${esc(res.latest_version)}</strong>! <a href="${esc(res.website_url)}" target="_blank" style="color:var(--accent-hover);text-decoration:underline;">Open Download Page</a>`
        : `You are on the latest stable version (<strong>v${esc(res.current_version)}</strong>, released ${esc(res.release_date || "2026-12-03")}).`;
    });
  }

  // ---- Actions ----
  async function startSlackOAuth() {
    try {
      const res = await api("/api/slack/connect-url");
      window.location.href = res.url;
    } catch (err) {
      toast(err.message);
    }
  }

  async function syncSlackNow() {
    try {
      const res = await api("/api/slack/sync", { method: "POST", body: "{}" });
      await loadDashboard();
      toast(`Synced ${res.team_name}: ${res.new_summaries} new summaries, ${res.new_tasks} tasks.`);
    } catch (err) {
      await loadDashboard();
      toast(err.message);
    }
  }

  // ---- Global Listeners ----
  document.querySelectorAll(".nav-item[data-section]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.section = btn.getAttribute("data-section");
      document.getElementById("sidebar").classList.remove("open");
      renderShell();
    });
  });

  document.getElementById("mobileNavBtn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });

  document.getElementById("globalSearch").addEventListener("input", (e) => {
    state.search = e.target.value;
    renderSection();
  });

  document.getElementById("syncNowBtn").addEventListener("click", syncSlackNow);

  document.getElementById("themeToggleBtn").addEventListener("click", async () => {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next);
    if (state.authenticated) {
      await api("/api/preferences", { method: "PATCH", body: JSON.stringify({ theme: next }) });
    }
  });

  document.getElementById("notifBellBtn").addEventListener("click", async () => {
    const pop = document.getElementById("notifPopover");
    const isHidden = pop.classList.contains("hidden");
    if (!isHidden) {
      pop.classList.add("hidden");
      return;
    }
    const list = state.dashboard?.notifications || [];
    pop.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <strong>Notifications</strong>
        <button id="markReadBtn" class="btn btn-secondary btn-sm" type="button">Mark all read</button>
      </div>
      ${list.length ? list.map((n) => `
        <div class="task-card" style="padding:10px;">
          <div style="font-weight:600;font-size:0.86rem;">${esc(n.title)}</div>
          <div style="font-size:0.8rem;color:var(--text-muted);">${esc(n.body)}</div>
        </div>
      `).join("") : `<div style="color:var(--text-dim);font-size:0.85rem;">No notifications yet.</div>`}
    `;
    pop.classList.remove("hidden");
    document.getElementById("markReadBtn")?.addEventListener("click", async () => {
      await api("/api/notifications/read", { method: "POST", body: "{}" });
      await loadDashboard();
      pop.classList.add("hidden");
    });
  });

  function openLogoutWipeModal() {
    openModal(
      "Sign Out & Remove All Data",
      `
        <div class="task-card" style="border-color: var(--border-strong); background: rgba(229,9,20,0.08); margin-bottom: 14px;">
          <strong style="color: var(--accent-hover);">Permanent Privacy Wipe</strong>
          <p style="margin:6px 0 0;font-size:0.86rem;color:var(--text-muted);">
            This revokes your Slack OAuth token, cancels all active 60-day sessions, clears local browser cache, and permanently deletes all your tasks, AI summaries, documents, calendar events, reminders, and custom categories.
          </p>
        </div>
        <div style="display:flex;flex-direction:column;gap:10px;">
          <button id="confirmWipeFullBtn" class="btn btn-primary" type="button">Sign Out &amp; Remove All Data + Account</button>
          <button id="confirmWipeDataBtn" class="btn btn-danger" type="button">Sign Out &amp; Wipe Workspace Data Only (Keep Login)</button>
          <button id="cancelWipeBtn" class="btn btn-secondary" type="button">Cancel</button>
        </div>
      `
    );

    async function executeWipe(mode) {
      await api("/api/auth/logout-and-wipe", {
        method: "POST",
        body: JSON.stringify({ mode }),
      });
      localStorage.removeItem(STATIC_KEY);
      state.authenticated = false;
      state.csrfToken = "";
      state.dashboard = null;
      closeModal();
      showAuthScreen();
      toast(
        mode === "full"
          ? "Signed out and permanently erased your account and all data."
          : "Signed out and wiped all workspace data."
      );
    }

    document.getElementById("confirmWipeFullBtn").addEventListener("click", () => executeWipe("full"));
    document.getElementById("confirmWipeDataBtn").addEventListener("click", () => executeWipe("data_only"));
    document.getElementById("cancelWipeBtn").addEventListener("click", closeModal);
  }

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST", body: "{}" });
    state.authenticated = false;
    state.csrfToken = "";
    state.dashboard = null;
    showAuthScreen();
  });

  document.getElementById("logoutWipeBtn").addEventListener("click", openLogoutWipeModal);

  document.getElementById("modalCloseBtn").addEventListener("click", closeModal);
  document.getElementById("modalBackdrop").addEventListener("click", (e) => {
    if (e.target === e.currentTarget) closeModal();
  });

  initAuthUI();
  bootstrap();
})();
