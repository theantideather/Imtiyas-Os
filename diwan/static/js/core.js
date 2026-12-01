/* Diwan shared runtime: API, i18n (en/ar with true RTL), formatting, icons, sheets, toasts. */
(function () {
  "use strict";

  const STR = {
    en: {
      app: "Diwan", staff: "Staff app", panel: "Door panel", console: "Admin console",
      home: "Home", rooms: "Rooms", desks: "Desks", people: "People", bookings: "Bookings", visitors: "Visitors",
      good_morning: "Good morning", good_afternoon: "Good afternoon", good_evening: "Good evening",
      book: "Book", book_room: "Book room", book_desk: "Book desk", cancel: "Cancel", done: "Done", close: "Close",
      err_timeout: "The server is taking too long. Please try again.", err_offline: "You are offline. Check the network and try again.",
      err_network: "Could not reach Diwan. Please try again.", err_busy: "Too many requests. Please wait {s} seconds and try again.",
      err_too_big: "That is too large to send.", err_signin: "Please sign in again.", err_server: "Something went wrong on our side. Please try again.",
      err_input: "Please check what you entered.",
      checkin: "Check in", extend: "Extend", end_early: "End early", walkin: "Walk-in", end: "End",
      free: "Free", soon: "Next meeting soon", checkin_s: "Waiting for check-in", busy: "In use", prep: "Preparation", closed: "Closed",
      free_until: "Free until", free_all_day: "Free for the rest of the day", until: "until", next: "Next", now: "Now",
      today: "Today", tomorrow: "Tomorrow", seats: "seats", people_n: "people", minutes: "min", hour: "h",
      date: "Date", start: "Start", duration: "Duration", capacity: "People", equipment: "Equipment",
      title: "Title", optional: "Optional", repeat: "Repeat", none: "Never", daily: "Every day", weekly: "Every week", times: "times",
      services: "Services", catering: "Catering", av: "AV setup", needs_approval: "Needs approval",
      available_rooms: "Available rooms", no_rooms: "No room fits. Try a shorter time or fewer equipment filters.",
      quick: "Quick book", quick_sub: "Smallest free room, starting now", now_30: "30 min now", now_60: "1 h now",
      upcoming: "Up next", nothing_booked: "Nothing booked. Your day is open.", your_desk: "Your desk today",
      no_desk: "No desk booked today", find_desk: "Find a desk", where_is: "Find a colleague", in_meeting: "In a meeting",
      at_desk: "At desk", not_in: "Not in today", search_people: "Name or team",
      my_bookings: "My bookings", past: "Earlier", pending: "Pending approval", confirmed: "Confirmed", checked_in: "Checked in",
      ended: "Ended", released: "Released, no check-in", cancelled: "Cancelled", rejected: "Declined",
      booked_ok: "Booked", sent_approval: "Sent for approval", checked_in_ok: "Checked in", cancelled_ok: "Cancelled",
      extended_ok: "Extended", ended_ok: "Ended. The room is free again.",
      report_issue: "Report a problem", issue_sent: "Thanks. Facilities has it.", favourite: "Favourite",
      invite_visitor: "Invite a visitor", visitor_name: "Visitor name", company: "Company", arrive: "Arrives",
      invite: "Invite", visitor_code: "Visitor code", language: "Language", numerals: "Numerals", you_are: "Signed in as",
      switch_user: "Demo persona", window: "Window", dual_monitor: "Dual monitor", standing: "Standing desk",
      screen: "Screen", video: "Video", whiteboard: "Whiteboard", phone: "Phone", accessible: "Accessible", projector: "Projector",
      floor: "Floor", building: "Building", offline: "Offline", last_updated: "Last updated", connection_lost: "Connection lost. Showing the last known state.",
      overview: "Overview", floorplan: "Floor-plan editor", approvals: "Approvals", rules: "Booking rules", panels: "Panels",
      issues: "Issues", reports: "Reports", audit: "Audit log", qr: "QR stickers", approve: "Approve", reject: "Decline",
      save: "Save", saved: "Saved", export: "Export CSV", utilisation: "Utilisation", no_show_rate: "No-show rate",
      online: "Online", battery: "Battery", resolve: "Resolve", resolved: "Resolved", open: "Open",
      chain_ok: "Hash chain verified", chain_bad: "Hash chain broken at entry", entries: "entries",
      scan_to_checkin: "Scan to check in", print: "Print",
      wo_hint: "Booked rooms are released if nobody checks in within", no_show: "no-shows", list: "List", plan: "Plan",
    },
    ar: {
      app: "ديوان", staff: "تطبيق الموظفين", panel: "شاشة الباب", console: "لوحة الإدارة",
      home: "الرئيسية", rooms: "القاعات", desks: "المكاتب", people: "الزملاء", bookings: "الحجوزات", visitors: "الزوار",
      good_morning: "صباح الخير", good_afternoon: "مساء الخير", good_evening: "مساء الخير",
      book: "احجز", book_room: "احجز القاعة", book_desk: "احجز المكتب", cancel: "إلغاء", done: "تم", close: "إغلاق",
      err_timeout: "يستغرق الخادم وقتًا طويلًا. حاول مرة أخرى.", err_offline: "أنت غير متصل. تحقق من الشبكة وحاول مرة أخرى.",
      err_network: "تعذّر الوصول إلى ديوان. حاول مرة أخرى.", err_busy: "طلبات كثيرة. انتظر {s} ثانية ثم حاول مرة أخرى.",
      err_too_big: "الحجم أكبر من المسموح.", err_signin: "يرجى تسجيل الدخول مرة أخرى.", err_server: "حدث خطأ من جهتنا. حاول مرة أخرى.",
      err_input: "يرجى مراجعة ما أدخلته.",
      checkin: "تسجيل الحضور", extend: "تمديد", end_early: "إنهاء مبكر", walkin: "حجز فوري", end: "إنهاء",
      free: "متاحة", soon: "اجتماع قريب", checkin_s: "بانتظار تسجيل الحضور", busy: "مشغولة", prep: "قيد التجهيز", closed: "مغلقة",
      free_until: "متاحة حتى", free_all_day: "متاحة لبقية اليوم", until: "حتى", next: "التالي", now: "الآن",
      today: "اليوم", tomorrow: "غدًا", seats: "مقاعد", people_n: "أشخاص", minutes: "د", hour: "س",
      date: "التاريخ", start: "البداية", duration: "المدة", capacity: "الأشخاص", equipment: "التجهيزات",
      title: "العنوان", optional: "اختياري", repeat: "تكرار", none: "أبدًا", daily: "يوميًا", weekly: "أسبوعيًا", times: "مرات",
      services: "الخدمات", catering: "ضيافة", av: "تجهيز صوت وصورة", needs_approval: "يتطلب موافقة",
      available_rooms: "القاعات المتاحة", no_rooms: "لا توجد قاعة مناسبة. جرّب وقتًا أقصر أو تجهيزات أقل.",
      quick: "حجز سريع", quick_sub: "أصغر قاعة متاحة، تبدأ الآن", now_30: "٣٠ د الآن", now_60: "ساعة الآن",
      upcoming: "التالي", nothing_booked: "لا حجوزات. يومك مفتوح.", your_desk: "مكتبك اليوم",
      no_desk: "لم تحجز مكتبًا اليوم", find_desk: "ابحث عن مكتب", where_is: "ابحث عن زميل", in_meeting: "في اجتماع",
      at_desk: "على مكتبه", not_in: "غير موجود اليوم", search_people: "الاسم أو الفريق",
      my_bookings: "حجوزاتي", past: "سابقًا", pending: "بانتظار الموافقة", confirmed: "مؤكد", checked_in: "تم الحضور",
      ended: "انتهى", released: "أُلغي لعدم الحضور", cancelled: "ملغى", rejected: "مرفوض",
      booked_ok: "تم الحجز", sent_approval: "أُرسل للموافقة", checked_in_ok: "تم تسجيل الحضور", cancelled_ok: "تم الإلغاء",
      extended_ok: "تم التمديد", ended_ok: "انتهى. القاعة متاحة مجددًا.",
      report_issue: "الإبلاغ عن مشكلة", issue_sent: "شكرًا. وصل البلاغ للمرافق.", favourite: "مفضلة",
      invite_visitor: "دعوة زائر", visitor_name: "اسم الزائر", company: "الشركة", arrive: "الوصول",
      invite: "دعوة", visitor_code: "رمز الزائر", language: "اللغة", numerals: "الأرقام", you_are: "مسجل باسم",
      switch_user: "شخصية العرض", window: "نافذة", dual_monitor: "شاشتان", standing: "مكتب وقوف",
      screen: "شاشة", video: "فيديو", whiteboard: "سبورة", phone: "هاتف", accessible: "مهيأة", projector: "جهاز عرض",
      floor: "الطابق", building: "المبنى", offline: "غير متصل", last_updated: "آخر تحديث", connection_lost: "انقطع الاتصال. تُعرض آخر حالة معروفة.",
      overview: "نظرة عامة", floorplan: "محرر المخطط", approvals: "الموافقات", rules: "قواعد الحجز", panels: "الشاشات",
      issues: "البلاغات", reports: "التقارير", audit: "سجل التدقيق", qr: "ملصقات QR", approve: "موافقة", reject: "رفض",
      save: "حفظ", saved: "تم الحفظ", export: "تصدير CSV", utilisation: "نسبة الاستخدام", no_show_rate: "نسبة عدم الحضور",
      online: "متصل", battery: "البطارية", resolve: "حل", resolved: "محلول", open: "مفتوح",
      chain_ok: "تم التحقق من سلسلة التجزئة", chain_bad: "انقطعت السلسلة عند السجل", entries: "سجلات",
      scan_to_checkin: "امسح لتسجيل الحضور", print: "طباعة",
      wo_hint: "تُلغى الحجوزات إذا لم يُسجَّل الحضور خلال", no_show: "عدم حضور", list: "قائمة", plan: "مخطط",
    },
  };

  const store = {
    get(k, d) { try { const v = localStorage.getItem("diwan:" + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("diwan:" + k, JSON.stringify(v)); } catch (e) { /* private mode */ } },
  };

  const I = {
    lang: "en", numerals: "latn", tz: "Asia/Kolkata", user: null, meta: null,
    t(k) { return (STR[I.lang] && STR[I.lang][k]) || STR.en[k] || k; },
    setLang(lang, opts) {
      I.lang = lang === "ar" ? "ar" : "en";
      document.documentElement.lang = I.lang;
      document.documentElement.dir = I.lang === "ar" ? "rtl" : "ltr";
      if (!opts || !opts.local) { store.set("lang", I.lang); I.api("/api/me", { method: "POST", body: { lang: I.lang } }).catch(() => {}); }
      document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = I.t(el.dataset.t); });
    },
    locale() { return (I.lang === "ar" ? "ar" : "en-GB") + "-u-nu-" + I.numerals; },
    n(v, o) { return new Intl.NumberFormat(I.locale(), o).format(v); },
    time(ts) { return ts ? new Intl.DateTimeFormat(I.locale(), { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: I.tz }).format(ts * 1000) : ""; },
    day(ts) {
      const d = new Intl.DateTimeFormat("en-CA", { timeZone: I.tz }).format(ts * 1000);
      const now = Date.now() / 1000;
      const today = new Intl.DateTimeFormat("en-CA", { timeZone: I.tz }).format(now * 1000);
      const tom = new Intl.DateTimeFormat("en-CA", { timeZone: I.tz }).format((now + 86400) * 1000);
      if (d === today) return I.t("today");
      if (d === tom) return I.t("tomorrow");
      return new Intl.DateTimeFormat(I.locale(), { weekday: "short", day: "numeric", month: "short", timeZone: I.tz }).format(ts * 1000);
    },
    range(a, b) { return I.time(a) + " – " + I.time(b); },
    dur(sec) { const m = Math.round(sec / 60); return m < 60 ? I.n(m) + " " + I.t("minutes") : I.n(Math.floor(m / 60)) + " " + I.t("hour") + (m % 60 ? " " + I.n(m % 60) + " " + I.t("minutes") : ""); },
    name(o, key) { key = key || "name"; return I.lang === "ar" && o[key + "_ar"] ? o[key + "_ar"] : o[key]; },
    stateLabel(s) { return I.t({ free: "free", soon: "soon", checkin: "checkin_s", busy: "busy", prep: "prep", closed: "closed" }[s] || s); },

    /* Local date + "HH:MM" in the building time zone -> unix seconds */
    toTs(dateStr, hhmm) {
      const [y, m, d] = dateStr.split("-").map(Number);
      const [hh, mm] = hhmm.split(":").map(Number);
      const guess = Date.UTC(y, m - 1, d, hh, mm) / 1000;
      const off = I.tzOffset(guess);
      return guess - off;
    },
    tzOffset(ts) {
      const p = new Intl.DateTimeFormat("en-US", { timeZone: I.tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }).formatToParts(ts * 1000);
      const g = (t) => Number(p.find((x) => x.type === t).value);
      return (Date.UTC(g("year"), g("month") - 1, g("day"), g("hour"), g("minute"), g("second")) / 1000) - ts;
    },
    localDate(ts) { return new Intl.DateTimeFormat("en-CA", { timeZone: I.tz }).format(ts * 1000); },
    localHM(ts) { return new Intl.DateTimeFormat("en-GB", { timeZone: I.tz, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(ts * 1000); },

    /* One way to call the server: a 15 s timeout, one retry for reads, a unique key on every submit
       (so a double tap cannot book twice), and plain messages for every failure. */
    async api(url, opts) {
      opts = opts || {};
      const method = opts.method || "GET";
      const init = { method, headers: {}, credentials: "same-origin" };
      if (opts.body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(opts.body); }
      // A door panel is given its device token once, in its setup link (#token=...); it is kept on the device.
      if (url.startsWith("/api/panel/")) {
        try {
          const m = location.hash.match(/token=([^&]+)/);
          if (m) { localStorage.setItem("diwan_panel_token", decodeURIComponent(m[1])); history.replaceState(null, "", location.pathname + location.search); }
          const tok = localStorage.getItem("diwan_panel_token");
          if (tok) init.headers["X-Panel-Token"] = tok;
        } catch (e) { /* storage blocked: the server will say if a token is needed */ }
      }
      if (method !== "GET") init.headers["Idempotency-Key"] = opts.key || (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random());
      const tries = method === "GET" ? 2 : 1;
      let lastErr;
      for (let i = 0; i < tries; i++) {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), opts.timeout || 15000);
        try {
          const r = await fetch(url, { ...init, signal: ctrl.signal });
          clearTimeout(timer);
          const ct = r.headers.get("content-type") || "";
          const data = ct.includes("json") ? await r.json().catch(() => null) : await r.text();
          if (r.ok) return data;
          const e = new Error(I.errorText(r.status, data, r.headers.get("Retry-After")));
          e.status = r.status;
          if (r.status >= 500 && i + 1 < tries) { lastErr = e; await new Promise((ok) => setTimeout(ok, 600)); continue; }
          throw e;
        } catch (err) {
          clearTimeout(timer);
          if (err.status) throw err;
          const e = new Error(err.name === "AbortError" ? I.t("err_timeout") : (navigator.onLine === false ? I.t("err_offline") : I.t("err_network")));
          e.status = 0; lastErr = e;
          if (i + 1 < tries) { await new Promise((ok) => setTimeout(ok, 600)); continue; }
          throw e;
        }
      }
      throw lastErr;
    },
    errorText(status, data, retryAfter) {
      if (status === 429) return I.t("err_busy").replace("{s}", retryAfter || "30");
      if (status === 413) return I.t("err_too_big");
      if (status === 401) return I.t("err_signin");
      if (status >= 500) return I.t("err_server");
      const d = data && data.detail;
      return typeof d === "string" ? d : I.t("err_input");
    },

    h(tag, attrs, ...kids) {
      const el = document.createElement(tag);
      for (const [k, v] of Object.entries(attrs || {})) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "class") el.className = v;
        else if (k === "html") el.innerHTML = v;
        else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? "" : v);
      }
      for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(kid));
      return el;
    },
    esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); },

    icon(name, cls) {
      const p = ICONS[name] || ICONS.dot;
      return `<svg class="${cls || ""}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
    },

    toast(msg, err) {
      let t = document.querySelector(".toast");
      if (!t) { t = I.h("div", { class: "toast", role: "status", "aria-live": "polite" }); document.body.append(t); }
      t.className = "toast" + (err ? " err" : "");
      t.innerHTML = `<span class="dot"></span><span>${I.esc(msg)}</span>`;
      requestAnimationFrame(() => t.classList.add("show"));
      clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 2600);
    },

    sheet(title, body, opts) {
      opts = opts || {};
      const scrim = I.h("div", { class: "scrim", role: "dialog", "aria-modal": "true", "aria-label": title });
      const sheet = I.h("div", { class: "sheet" });
      const closeBtn = I.h("button", { class: "btn btn-plain", type: "button" }, I.t("cancel"));
      const right = opts.action ? I.h("button", { class: "btn btn-plain t-head", type: "button", style: "font-weight:600" }, opts.action) : I.h("span", { style: "width:70px" });
      sheet.append(I.h("div", { class: "sheet-grab" }), I.h("div", { class: "sheet-head" }, closeBtn, I.h("h2", {}, title), right), I.h("div", { class: "sheet-body" }, body));
      scrim.append(sheet);
      document.body.append(scrim);
      const close = () => { scrim.classList.remove("open"); setTimeout(() => scrim.remove(), 350); document.removeEventListener("keydown", onKey); };
      const onKey = (e) => { if (e.key === "Escape") close(); };
      document.addEventListener("keydown", onKey);
      closeBtn.onclick = close;
      scrim.addEventListener("click", (e) => { if (e.target === scrim) close(); });
      if (opts.action && opts.onAction) right.onclick = () => opts.onAction(close);
      requestAnimationFrame(() => scrim.classList.add("open"));
      const f = sheet.querySelector("input,button.btn-fill"); if (f && opts.focus !== false) setTimeout(() => f.focus(), 300);
      return { close, el: sheet };
    },

    seg(options, value, onChange, cls) {
      const el = I.h("div", { class: "seg " + (cls || ""), role: "group" });
      options.forEach(([v, label]) => {
        const b = I.h("button", { type: "button", "aria-pressed": String(v === value) }, label);
        b.onclick = () => { el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", "false")); b.setAttribute("aria-pressed", "true"); onChange(v); };
        el.append(b);
      });
      return el;
    },

    async boot() {
      I.lang = store.get("lang", "en");
      try {
        const [me, meta] = await Promise.all([I.api("/api/me"), I.api("/api/meta")]);
        I.user = me; I.meta = meta;
        I.lang = me.lang || I.lang; I.numerals = me.numerals || "latn";
        I.tz = (meta.buildings[0] && meta.buildings[0].tz) || I.tz;
      } catch (e) { /* offline boot */ }
      I.setLang(I.lang, { local: true });
      I.wireChrome();
    },

    wireChrome() {
      const lb = document.getElementById("lang-btn");
      if (lb) { lb.textContent = I.lang === "ar" ? "English" : "العربية"; lb.onclick = () => { I.setLang(I.lang === "ar" ? "en" : "ar"); location.reload(); }; }
      const pb = document.getElementById("persona-btn");
      if (pb && I.meta) {
        pb.innerHTML = `<span class="avatar">${I.esc(initials(I.user.name))}</span>`;
        pb.title = I.t("you_are") + " " + I.user.name;
        pb.onclick = () => {
          const g = I.h("div", { class: "group" });
          I.meta.users.forEach((u) => {
            const c = I.h("button", { class: "cell", type: "button" },
              I.h("span", { class: "avatar", html: I.esc(initials(u.name)) }),
              I.h("div", { class: "cell-main" }, I.h("div", {}, I.name(u)), I.h("div", { class: "cell-sub" }, `${u.dept} · ${u.role}`)),
              u.id === I.user.id ? I.h("span", { html: I.icon("check", "chev"), style: "color:var(--tint)" }) : null);
            c.onclick = async () => { await I.api("/api/me", { method: "POST", body: { uid: u.id } }); location.reload(); };
            g.append(c);
          });
          const numSeg = I.seg([["latn", "123"], ["arab", "١٢٣"]], I.numerals, async (v) => { await I.api("/api/me", { method: "POST", body: { numerals: v } }); location.reload(); });
          const body = I.h("div", {}, I.h("div", { class: "group-title" }, I.t("switch_user")), g,
            I.h("div", { class: "group-title" }, I.t("numerals")), I.h("div", { class: "group" }, I.h("div", { class: "cell" }, I.h("div", { class: "cell-main" }, I.t("numerals")), numSeg)),
            I.h("p", { class: "group-foot" }, "Demo only. Production sign-in uses Google Workspace or Microsoft Entra ID over OpenID Connect, and roles are enforced on the server."));
          I.sheet(I.t("you_are"), body, { focus: false });
        };
      }
    },
    store,
  };

  function initials(n) { return (n || "?").split(/\s+/).map((x) => x[0]).slice(0, 2).join("").toUpperCase(); }
  I.initials = initials;

  /* Hand-drawn line icons in the spirit of SF Symbols (not copies). */
  const ICONS = {
    home: '<path d="M3.5 10.5 12 3.5l8.5 7"/><path d="M5.5 9v10.5h13V9"/><path d="M10 19.5v-5h4v5"/>',
    room: '<rect x="3.5" y="5" width="17" height="14" rx="3"/><path d="M8 19v-4.5a4 4 0 0 1 8 0V19"/><circle cx="12" cy="9.3" r="1.6"/>',
    desk: '<path d="M3 9.5h18"/><path d="M5 9.5V19M19 9.5V19"/><rect x="8" y="3.5" width="8" height="6" rx="1.2"/><path d="M5 14h5"/>',
    people: '<circle cx="9" cy="8.5" r="3.2"/><path d="M3.5 19.5c.6-3.3 2.8-5 5.5-5s4.9 1.7 5.5 5"/><circle cx="17" cy="9.5" r="2.4"/><path d="M15.8 14.6c2.4 0 4.2 1.4 4.7 4.4"/>',
    cal: '<rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/><path d="M7.5 13h2M11 13h2M14.5 13h2M7.5 16.5h2M11 16.5h2"/>',
    search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    chev: '<path d="m9 5 7 7-7 7"/>',
    qr: '<rect x="3.5" y="3.5" width="6.5" height="6.5" rx="1.2"/><rect x="14" y="3.5" width="6.5" height="6.5" rx="1.2"/><rect x="3.5" y="14" width="6.5" height="6.5" rx="1.2"/><path d="M14 14h2.5v2.5H14zM18 18h2.5v2.5H18zM14 18.5v2M18.5 14h2"/>',
    star: '<path d="m12 3.8 2.5 5.1 5.6.8-4 3.9 1 5.6L12 16.6l-5.1 2.6 1-5.6-4-3.9 5.6-.8z"/>',
    bolt: '<path d="M13 3 5 13.5h6L10 21l8-10.5h-6z"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
    shield: '<path d="M12 3.5 5 6v5.5c0 4.4 3 7.6 7 9 4-1.4 7-4.6 7-9V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    list: '<path d="M9 6.5h11M9 12h11M9 17.5h11"/><circle cx="4.5" cy="6.5" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="17.5" r="1"/>',
    tablet: '<rect x="4.5" y="2.5" width="15" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>',
    wrench: '<path d="M14.5 6.5a4 4 0 0 0 4.8 5.2L12 19a2.1 2.1 0 0 1-3-3l7.3-7.3"/><path d="M14.5 6.5 17 4l3 3-2.5 2.5"/>',
    sliders: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
    map: '<path d="M3.5 6.5 9 4l6 2.5L20.5 4v13.5L15 20l-6-2.5L3.5 20z"/><path d="M9 4v13.5M15 6.5V20"/>',
    badge: '<rect x="5" y="3.5" width="14" height="17" rx="3"/><circle cx="12" cy="10" r="2.6"/><path d="M8.5 16.5c.7-1.6 2-2.4 3.5-2.4s2.8.8 3.5 2.4"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z"/>',
    holo: '<ellipse cx="12" cy="4.5" rx="5" ry="1.6"/><path d="M7 4.5v14M17 4.5v14"/><ellipse cx="12" cy="18.5" rx="5" ry="1.6"/><circle cx="12" cy="9.5" r="1.6"/><path d="M9.8 15c.3-1.6 1.1-2.6 2.2-2.6s1.9 1 2.2 2.6"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z"/>',
    doc: '<path d="M6.5 3.5h7l4 4v13h-11z"/><path d="M13.5 3.5v4h4M9 12h6M9 15.5h6"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    dot: '<circle cx="12" cy="12" r="3"/>',
    door: '<path d="M6 20.5V4.5a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v16M4 20.5h16"/><circle cx="14.5" cy="12.5" r=".9" fill="currentColor"/>',
  };
  I.ICONS = ICONS;

  window.I = I;
})();
