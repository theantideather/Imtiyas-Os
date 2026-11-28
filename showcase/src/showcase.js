/* Diwan site: English and Arabic, reveal on scroll, videos that play only while visible. */
(function () {
  "use strict";
  document.documentElement.classList.add("js");
  const roots = { en: document.getElementById("lang-en"), ar: document.getElementById("lang-ar") };
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function play(v) {
    if (reduce) return;
    if (v.preload === "none") v.preload = "auto";
    const p = v.play(); if (p && p.catch) p.catch(() => {});
  }

  function setLang(lang, keepPlace) {
    if (!roots[lang]) lang = "en";
    const other = lang === "ar" ? "en" : "ar";
    // keep the reader at the same section when switching
    let anchor = null;
    if (keepPlace) {
      const secs = roots[other].querySelectorAll("section[id]");
      for (const s of secs) { if (s.getBoundingClientRect().bottom > 80) { anchor = s.id.replace(/-ar$/, ""); break; } }
    }
    roots[other].hidden = true;
    roots[other].querySelectorAll("video").forEach((v) => v.pause());
    roots[lang].hidden = false;
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.title = lang === "ar" ? "ديوان" : "Diwan";
    try { localStorage.setItem("diwan:lang", lang); } catch (e) { /* private mode */ }
    if (anchor) {
      const target = document.getElementById(lang === "ar" ? anchor + "-ar" : anchor);
      if (target) target.scrollIntoView({ behavior: "instant", block: "start" });
    }
    roots[lang].querySelectorAll("video[data-auto]").forEach((v) => { if (visible(v)) play(v); });
  }
  function visible(v) {
    if (v.closest("[hidden]")) return false;
    const r = v.getBoundingClientRect();
    return r.bottom > 0 && r.top < innerHeight;
  }
  document.querySelectorAll(".lang-btn").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.lang, true)));

  // device tabs, one set per language
  Object.values(roots).forEach((root) => {
    const tabs = Array.from(root.querySelectorAll('.chooser [role="tab"]'));
    function select(tab) {
      tabs.forEach((t) => {
        const on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
        const pane = document.getElementById(t.getAttribute("aria-controls"));
        pane.hidden = !on;
        pane.querySelectorAll("video[data-auto]").forEach((v) => (on ? play(v) : v.pause()));
      });
    }
    tabs.forEach((t, i) => {
      t.addEventListener("click", () => select(t));
      t.addEventListener("keydown", (e) => {
        const rtl = root.dir === "rtl";
        const d = e.key === "ArrowRight" ? (rtl ? -1 : 1) : e.key === "ArrowLeft" ? (rtl ? 1 : -1) : 0;
        if (!d) return;
        e.preventDefault();
        const n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus();
      });
    });
  });

  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      const v = e.target;
      if (e.isIntersecting && !v.closest("[hidden]")) play(v); else v.pause();
    }), { threshold: 0.25 });
    document.querySelectorAll("video[data-auto]").forEach((v) => io.observe(v));
  }

  // gentle reveal as sections scroll in
  if ("IntersectionObserver" in window) {
    const ro = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); ro.unobserve(e.target); }
    }), { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    document.querySelectorAll(".rv").forEach((el, i) => { el.style.transitionDelay = (i % 4) * 70 + "ms"; ro.observe(el); });
  } else {
    document.querySelectorAll(".rv").forEach((el) => el.classList.add("in"));
  }

  let saved = null;
  try { saved = localStorage.getItem("diwan:lang"); } catch (e) { /* ignore */ }
  setLang(saved || ((navigator.language || "").startsWith("ar") ? "ar" : "en"), false);

  // When served by the Diwan server itself, show links into the live app.
  fetch("/api/health", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).then((d) => {
    if (d && d.app === "ok") document.querySelectorAll(".live-only").forEach((el) => { el.hidden = false; });
  }).catch(() => {});
})();
