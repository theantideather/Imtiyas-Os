/* Live floor plan renderer (SVG). Used by the staff app and the console editor. */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs, parent) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    if (parent) parent.append(el);
    return el;
  };

  /**
   * opts: { mode: "rooms" | "desks" | "edit", onRoom(room), onDesk(desk), selected, me, onMove(kind, obj) }
   */
  function render(host, data, opts) {
    opts = opts || {};
    host.innerHTML = "";
    const W = data.floor.width, H = data.floor.height;
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "plan", role: "img", "aria-label": I.name(data.floor) + " floor plan" }, host);
    s("rect", { x: 10, y: 10, width: W - 20, height: H - 20, rx: 24, class: "outline" }, svg);
    s("path", { d: `M30 190 H${W - 30} M30 430 H${W - 30} M300 190 V430`, class: "corridor" }, svg);

    // zones
    const zones = {};
    data.desks.forEach((d) => { (zones[d.zone] = zones[d.zone] || []).push(d); });
    Object.entries(zones).forEach(([z, ds]) => {
      const x = Math.min(...ds.map((d) => d.x)), y = Math.min(...ds.map((d) => d.y));
      const t = s("text", { x, y: y - 10, class: "zone" }, svg); t.textContent = "ZONE " + z;
    });

    data.rooms.forEach((r) => {
      const state = r.state || "free";
      const unavailable = opts.mode === "rooms" && opts.window && !r.available;
      const g = s("g", { class: `room st-${state}${unavailable ? " unavail" : ""}${opts.selected === "r" + r.id ? " sel" : ""}${opts.mode === "edit" ? " drag" : ""}`, tabindex: 0, role: "button",
        "aria-label": `${I.name(r)}, ${I.stateLabel(state)}, ${r.capacity} ${I.t("seats")}` }, svg);
      s("rect", { x: r.x, y: r.y, width: r.w, height: r.h, rx: 12 }, g);
      const tx = I.lang === "ar" ? r.x + r.w - 14 : r.x + 14;
      const anchor = I.lang === "ar" ? "end" : "start";
      const t1 = s("text", { x: tx, y: r.y + 26, class: "rname", "text-anchor": anchor }, g); t1.textContent = I.name(r);
      const t2 = s("text", { x: tx, y: r.y + 45, class: "rmeta", "text-anchor": anchor }, g);
      t2.textContent = `${I.n(r.capacity)} ${I.t("seats")} · ${I.stateLabel(state)}`;
      if (r.h > 90) {
        const t3 = s("text", { x: tx, y: r.y + r.h - 14, class: "rmeta", "text-anchor": anchor }, g);
        t3.textContent = r.current ? `${I.t("until")} ${I.time(r.current.end)}` : r.next ? `${I.t("next")} ${I.time(r.next.start)}` : I.t("free_all_day");
      }
      // status dot
      s("circle", { cx: I.lang === "ar" ? r.x + 16 : r.x + r.w - 16, cy: r.y + 20, r: 6, fill: "var(--st)" }, g);
      if (opts.mode === "edit") {
        const hnd = s("rect", { x: r.x + r.w - 12, y: r.y + r.h - 12, width: 14, height: 14, rx: 4, class: "handle" }, g);
        draggable(svg, g, r, opts, hnd);
      } else {
        const go = () => opts.onRoom && opts.onRoom(r);
        g.addEventListener("click", go);
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
      }
    });

    data.desks.forEach((d) => {
      const mine = d.booking && opts.me && d.booking.user_id === opts.me;
      const taken = d.booking && !mine;
      const g = s("g", { class: `desk${taken ? " taken" : ""}${mine ? " mine" : ""}${opts.selected === "d" + d.id ? " sel" : ""}${opts.mode === "edit" ? " drag" : ""}`,
        tabindex: opts.mode === "desks" || opts.mode === "edit" ? 0 : -1, role: "button",
        "aria-label": `${d.label}${taken ? ", " + d.booking.name : ""}` }, svg);
      s("rect", { x: d.x, y: d.y, width: 34, height: 40 }, g);
      const t = s("text", { x: d.x + 17, y: d.y + 24, "text-anchor": "middle" }, g);
      t.textContent = taken ? I.initials(d.booking.name) : d.label.slice(-2);
      if (d.features.includes("standing")) s("circle", { cx: d.x + 28, cy: d.y + 7, r: 2.5, fill: "var(--teal)" }, g);
      if (opts.mode === "edit") draggable(svg, g, d, opts, null, true);
      else {
        const go = () => opts.onDesk && opts.onDesk(d);
        g.addEventListener("click", go);
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
      }
    });
    return svg;
  }

  function draggable(svg, g, obj, opts, handle, isDesk) {
    let start = null, mode = null;
    const pt = (e) => { const p = svg.createSVGPoint(); p.x = e.clientX; p.y = e.clientY; return p.matrixTransform(svg.getScreenCTM().inverse()); };
    const snap = (v) => Math.round(v / 10) * 10;
    const down = (e, m) => {
      e.preventDefault(); e.stopPropagation();
      mode = m; start = { p: pt(e), x: obj.x, y: obj.y, w: obj.w, h: obj.h };
      g.setPointerCapture(e.pointerId);
    };
    g.addEventListener("pointerdown", (e) => down(e, e.target === handle ? "size" : "move"));
    g.addEventListener("pointermove", (e) => {
      if (!start) return;
      const p = pt(e), dx = p.x - start.p.x, dy = p.y - start.p.y;
      if (mode === "move") { obj.x = snap(start.x + dx); obj.y = snap(start.y + dy); }
      else { obj.w = Math.max(60, snap(start.w + dx)); obj.h = Math.max(60, snap(start.h + dy)); }
      const rect = g.querySelector("rect");
      const offX = obj.x - Number(rect.getAttribute("x")), offY = obj.y - Number(rect.getAttribute("y"));
      if (mode === "move") {
        g.querySelectorAll("rect,text,circle").forEach((el) => {
          ["x", "cx"].forEach((a) => el.hasAttribute(a) && el.setAttribute(a, Number(el.getAttribute(a)) + offX));
          ["y", "cy"].forEach((a) => el.hasAttribute(a) && el.setAttribute(a, Number(el.getAttribute(a)) + offY));
        });
      } else {
        rect.setAttribute("width", obj.w); rect.setAttribute("height", obj.h);
        if (handle) { handle.setAttribute("x", obj.x + obj.w - 12); handle.setAttribute("y", obj.y + obj.h - 12); }
      }
    });
    g.addEventListener("pointerup", () => {
      if (!start) return;
      const changed = start.x !== obj.x || start.y !== obj.y || start.w !== obj.w || start.h !== obj.h;
      start = null;
      if (changed && opts.onMove) opts.onMove(isDesk ? "desk" : "room", obj);
      else if (!changed && opts.onSelect) opts.onSelect(isDesk ? "desk" : "room", obj);
    });
  }

  function legend() {
    return `<div class="legend">${["free", "soon", "checkin", "busy", "prep", "closed"].map((st) => `<span><i class="dot st-${st}"></i>${I.stateLabel(st)}</span>`).join("")}</div>`;
  }

  window.Plan = { render, legend };
})();
