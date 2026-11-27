/* Imtiaz OS showcase: device tabs, play videos only while visible, live-app links when served by the app. */
(function () {
  "use strict";
  const tabs = Array.from(document.querySelectorAll('.chooser [role="tab"]'));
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
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus();
    });
  });

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function play(v) {
    if (reduce) return;
    if (v.preload === "none") v.preload = "auto";
    const p = v.play(); if (p && p.catch) p.catch(() => {});
  }
  const vids = document.querySelectorAll("video[data-auto]");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      const v = e.target;
      if (e.isIntersecting && !v.closest("[hidden]")) play(v); else v.pause();
    }), { threshold: 0.25 });
    vids.forEach((v) => io.observe(v));
  }

  // When this page is served by the Imtiaz OS server itself, show links into the live app.
  fetch("/api/health", { cache: "no-store" }).then((r) => r.ok ? r.json() : null).then((d) => {
    if (d && d.app === "ok") document.querySelectorAll(".live-only").forEach((el) => { el.hidden = false; });
  }).catch(() => {});
})();
