/* Imtiaz OS admin console. */
(async function () {
  "use strict";
  await I.boot();
  const { h, t, api, icon, esc } = I;
  const view = document.getElementById("view");
  const S = { floor: I.store.get("cfloor", 1), sel: null };
  const isAdmin = () => I.user && I.user.role === "admin";

  const head = (title, sub, right) => h("div", { class: "page-head row" },
    h("div", { style: "flex:1;min-width:0" }, h("h1", { class: "t-large" }, title), sub ? h("div", { class: "t-foot" }, sub) : null), right || null);
  const wrap = (...k) => h("div", { class: "wrap" }, ...k);
  const btn = (cls, label, fn) => h("button", { class: cls, type: "button", onclick: fn }, label);

  const routes = { overview, floorplan, approvals, rules, panels, issues, reports, visitors, qr, audit };
  async function route() {
    const tab = (location.hash || "#overview").slice(1);
    document.querySelectorAll("[data-tab]").forEach((a) => (a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    if (I.user && I.user.role === "staff") {
      view.replaceChildren(wrap(head(t("console")), h("div", { class: "group" }, h("div", { class: "empty", html: icon("shield") + "The console is for managers and admins. Switch persona from the avatar at the top." }))));
      return;
    }
    view.innerHTML = '<div class="wrap"><div class="page-head"><div class="skel" style="height:40px;width:40%"></div></div><div class="skel" style="height:200px"></div></div>';
    try { await (routes[tab] || overview)(); } catch (e) { view.replaceChildren(wrap(h("div", { class: "empty" }, e.message))); }
    counts();
  }
  window.addEventListener("hashchange", route);

  async function counts() {
    try {
      const o = await api("/api/admin/overview");
      const set = (k, v) => { const el = document.getElementById("c-" + k); if (el) el.textContent = v ? I.n(v) : ""; };
      set("approvals", o.pending); set("issues", o.issues); set("panels", o.panels_offline);
    } catch (e) { /* ignore */ }
  }

  // ------------------------------------------------------------------ overview
  async function overview() {
    const [o, rep] = await Promise.all([api("/api/admin/overview"), api("/api/admin/report?days=14")]);
    const pct = (v) => I.n(v, { style: "percent", maximumFractionDigits: 0 });
    const kpi = (l, v, sub, col) => h("div", { class: "kpi" }, h("div", { class: "kpi-l" }, l), h("div", { class: "kpi-v", style: col ? `color:${col}` : "" }, v), sub ? h("div", { class: "t-cap" }, sub) : null);
    const inUse = (o.rooms.busy || 0) + (o.rooms.checkin || 0);
    const avgUtil = rep.rooms.reduce((a, r) => a + r.utilisation, 0) / (rep.rooms.length || 1);
    const w = wrap(head(t("overview"), new Intl.DateTimeFormat(I.locale(), { dateStyle: "full", timeZone: I.tz }).format(Date.now()),
      h("a", { class: "btn btn-tint btn-sm", href: "/api/admin/export.csv" }, t("export"))));
    w.append(h("div", { class: "kpis" },
      kpi("Rooms in use now", `${I.n(inUse)} / ${I.n(o.rooms_total)}`, `${I.n(o.rooms.free || 0)} ${t("free").toLowerCase()}`),
      kpi("Desks taken now", `${I.n(o.desks.taken)} / ${I.n(o.desks.total)}`, pct(o.desks.taken / (o.desks.total || 1))),
      kpi(t("no_show_rate") + " · 14d", pct(o.no_show_rate), `${I.n(o.bookings_14d)} bookings`, o.no_show_rate > .15 ? "var(--orange)" : ""),
      kpi("Hours handed back", I.n(o.released_saved_hours), "Released by auto-release · 14d", "var(--green)")));
    w.append(h("div", { class: "kpis", style: "margin-top:12px" },
      kpi(t("approvals"), I.n(o.pending), null, o.pending ? "var(--orange)" : ""),
      kpi(t("issues"), I.n(o.issues), "open", o.issues ? "var(--red)" : ""),
      kpi("Panels offline", I.n(o.panels_offline), null, o.panels_offline ? "var(--red)" : "var(--green)"),
      kpi(t("utilisation") + " · avg", pct(avgUtil), "working hours, 14d")));

    const grid = h("div", { class: "grid2", style: "margin-top:4px" });
    const l = h("div"), r = h("div");
    grid.append(l, r);
    l.append(h("div", { class: "group-title" }, "Busiest hours · 14d"), heatmap(rep));
    const states = ["free", "soon", "checkin", "busy", "prep", "closed"];
    const g = h("div", { class: "group" });
    states.forEach((s) => g.append(h("div", { class: "cell" }, h("i", { class: `dot st-${s}` }), h("div", { class: "cell-main" }, I.stateLabel(s)), h("span", { class: "cell-val num" }, I.n(o.rooms[s] || 0)))));
    r.append(h("div", { class: "group-title" }, "Rooms right now"), g);
    const top = [...rep.rooms].sort((a, b) => b.utilisation - a.utilisation).slice(0, 5);
    const tg = h("div", { class: "group" });
    top.forEach((x) => tg.append(h("div", { class: "cell" }, h("div", { class: "cell-main" }, h("div", { class: "t-head" }, I.name(x)), h("div", { class: "cell-sub" }, x.floor)),
      h("div", { class: "bar", style: "width:90px" }, h("i", { style: `width:${Math.min(100, x.utilisation * 100)}%` })), h("span", { class: "cell-val num", style: "width:44px;text-align:end" }, pct(x.utilisation)))));
    r.append(h("div", { class: "group-title" }, "Most used rooms"), tg);
    w.append(grid);
    view.replaceChildren(w);
  }

  function heatmap(rep) {
    const [a, z] = rep.hours;
    const max = Math.max(1, ...rep.heatmap.flat());
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const cw = 30, ch = 24, lx = 38, W = lx + (z - a) * cw, H = 7 * ch + 22;
    let svg = `<svg viewBox="0 0 ${W} ${H}" class="plan" role="img" aria-label="Bookings by weekday and hour">`;
    for (let d = 0; d < 7; d++) {
      svg += `<text x="0" y="${d * ch + 16}" class="rmeta" style="font-size:11px">${days[d]}</text>`;
      for (let hr = a; hr < z; hr++) {
        const v = rep.heatmap[d][hr] / max;
        svg += `<rect x="${lx + (hr - a) * cw}" y="${d * ch}" width="${cw - 3}" height="${ch - 3}" rx="5" fill="var(--tint)" fill-opacity="${v ? 0.12 + v * 0.88 : 0.05}"><title>${days[d]} ${hr}:00 · ${rep.heatmap[d][hr]}</title></rect>`;
      }
    }
    for (let hr = a; hr < z; hr += 2) svg += `<text x="${lx + (hr - a) * cw}" y="${H - 4}" class="rmeta" style="font-size:10px">${hr}</text>`;
    return h("div", { class: "plan-wrap", html: svg + "</svg>" });
  }

  // ------------------------------------------------------------------ floor plan editor
  async function floorplan() {
    const data = await api(`/api/floors/${S.floor}/live`);
    const floorSeg = I.seg(I.meta.floors.map((f) => [f.id, I.name(f)]), S.floor, (v) => { S.floor = v; I.store.set("cfloor", v); S.sel = null; floorplan(); });
    const w = wrap(head(t("floorplan"), "Drag to move, drag the corner to resize, click to edit. Changes save and are audited.", floorSeg));
    const grid = h("div", { class: "grid2" });
    const pw = h("div", { class: "plan-wrap" });
    const insp = h("div");
    grid.append(pw, insp);
    w.append(grid);
    view.replaceChildren(w);
    const draw = () => Plan.render(pw, data, {
      mode: "edit", selected: S.sel,
      onMove: async (kind, obj) => {
        try {
          if (kind === "room") await api(`/api/admin/rooms/${obj.id}`, { method: "PUT", body: { x: obj.x, y: obj.y, w: obj.w, h: obj.h } });
          else await api(`/api/admin/desks/${obj.id}`, { method: "PUT", body: { x: obj.x, y: obj.y } });
          I.toast(t("saved"));
        } catch (e) { I.toast(e.message, true); floorplan(); }
      },
      onSelect: (kind, obj) => { S.sel = (kind === "room" ? "r" : "d") + obj.id; draw(); inspector(kind, obj); },
    });
    draw();
    inspector(null);

    function inspector(kind, obj) {
      insp.innerHTML = "";
      if (!kind) {
        insp.append(h("div", { class: "group-title", style: "margin-top:0" }, "Inspector"), h("div", { class: "group" }, h("div", { class: "empty" }, "Select a room or desk.")));
        if (isAdmin()) insp.append(h("button", { class: "btn btn-tint btn-block", type: "button", style: "margin-top:14px", onclick: addRoom }, "+ New room"));
        return;
      }
      if (kind === "desk") {
        const sw = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!obj.active }), h("span"));
        sw.querySelector("input").onchange = async (e) => { await api(`/api/admin/desks/${obj.id}`, { method: "PUT", body: { active: e.target.checked } }); I.toast(t("saved")); };
        insp.append(h("div", { class: "group-title", style: "margin-top:0" }, "Desk " + obj.label),
          h("div", { class: "group" }, h("div", { class: "cell" }, h("div", { class: "cell-main" }, "Zone"), h("span", { class: "cell-val" }, obj.zone)),
            h("div", { class: "cell" }, h("div", { class: "cell-main" }, "Features"), h("span", { class: "cell-val" }, obj.features.map(t).join(", ") || "-")),
            h("div", { class: "cell" }, h("div", { class: "cell-main" }, "Bookable"), sw)));
        return;
      }
      const name = h("input", { class: "input", value: obj.name });
      const nameAr = h("input", { class: "input", value: obj.name_ar, dir: "rtl" });
      const cap = h("input", { class: "input", type: "number", min: 1, max: 500, value: obj.capacity });
      const eq = new Set(obj.equipment);
      const chips = h("div", { class: "chips" }, ...I.meta.equipment.map((e) => {
        const c = h("button", { class: "chip", type: "button", "aria-pressed": String(eq.has(e)) }, t(e));
        c.onclick = () => { eq.has(e) ? eq.delete(e) : eq.add(e); c.setAttribute("aria-pressed", String(eq.has(e))); };
        return c;
      }));
      const appr = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!obj.requires_approval }), h("span"));
      const act = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!obj.active }), h("span"));
      let lang = obj.panel_lang;
      insp.append(h("div", { class: "group-title", style: "margin-top:0" }, I.name(obj)),
        h("div", { class: "group", style: "padding:12px" }, h("div", { class: "stack" },
          h("div", { class: "field" }, h("label", {}, "Name"), name), h("div", { class: "field" }, h("label", {}, "الاسم بالعربية"), nameAr),
          h("div", { class: "field" }, h("label", {}, "Seats"), cap), h("div", { class: "field" }, h("label", {}, t("equipment")), chips))),
        h("div", { class: "group", style: "margin-top:12px" },
          h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("needs_approval")), appr),
          h("div", { class: "cell" }, h("div", { class: "cell-main" }, "Bookable"), act),
          h("div", { class: "cell" }, h("div", { class: "cell-main" }, "Panel language"), I.seg([["en", "English"], ["ar", "العربية"]], lang, (v) => { lang = v; }))),
        h("div", { class: "row", style: "margin-top:14px" },
          btn("btn btn-fill", t("save"), async () => {
            try {
              const r = await api(`/api/admin/rooms/${obj.id}`, { method: "PUT", body: { name: name.value, name_ar: nameAr.value, capacity: Number(cap.value), equipment: [...eq], requires_approval: appr.querySelector("input").checked, active: act.querySelector("input").checked, panel_lang: lang } });
              Object.assign(obj, r); draw(); I.toast(t("saved"));
            } catch (e) { I.toast(e.message, true); }
          }),
          h("a", { class: "btn btn-gray", href: `/panel/${obj.id}`, target: "_blank" }, t("panel")),
          h("a", { class: "btn btn-gray", href: `/beacon/${obj.id}`, target: "_blank" }, t("beacon"))),
        !isAdmin() ? h("p", { class: "group-foot" }, "Managers can view. Only admins can save changes.") : null);
    }
    async function addRoom() {
      const name = h("input", { class: "input", placeholder: "Room name" });
      const cap = h("input", { class: "input", type: "number", value: 6, min: 1 });
      const sh = I.sheet("New room", h("div", { class: "stack" }, name, cap), {
        action: t("save"), onAction: async () => {
          try { await api("/api/admin/rooms", { method: "POST", body: { floor_id: S.floor, name: name.value, capacity: Number(cap.value), x: 440, y: 460, w: 200, h: 130 } }); sh.close(); I.toast(t("saved")); floorplan(); }
          catch (e) { I.toast(e.message, true); }
        },
      });
    }
  }

  // ------------------------------------------------------------------ approvals
  async function approvals() {
    const list = await api("/api/admin/approvals");
    const w = wrap(head(t("approvals"), "Large rooms need a manager's yes. Booking holds the slot until decided."));
    const g = h("div", { class: "group" });
    list.forEach((b) => g.append(h("div", { class: "cell" }, h("span", { class: "avatar lg" }, I.initials(b.host)),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, `${b.title || "Booking"} · ${b.room}`), h("div", { class: "cell-sub" }, `${b.host} · ${b.dept} · ${I.day(b.start)} ${I.range(b.start, b.end)} · ${I.n(b.attendees)}/${I.n(b.capacity)}`)),
      btn("btn btn-fill btn-xs", t("approve"), () => decide(b.id, "approve")), btn("btn btn-danger btn-xs", t("reject"), () => decide(b.id, "reject")))));
    if (!list.length) g.append(h("div", { class: "empty", html: icon("check") + "Nothing waiting." }));
    w.append(g);
    view.replaceChildren(w);
  }
  async function decide(id, d) { try { await api(`/api/admin/approvals/${id}/${d}`, { method: "POST" }); I.toast(t("saved")); route(); } catch (e) { I.toast(e.message, true); } }

  // ------------------------------------------------------------------ rules
  async function rules() {
    const r = await api("/api/admin/rules");
    const defs = [
      ["checkin_window_min", "Check-in window", "minutes after start before a booking is released", 0, 60, 5],
      ["soon_min", "\"Next meeting soon\" threshold", "minutes before a booking", 5, 60, 5],
      ["max_duration_min", "Longest booking", "minutes", 30, 600, 30],
      ["advance_days", "Book ahead up to", "days", 1, 180, 1],
      ["hours_start", "Building opens", "hour", 0, 23, 1],
      ["hours_end", "Building closes", "hour", 1, 24, 1],
      ["approval_capacity", "Approval needed from", "seats", 2, 100, 1],
    ];
    const vals = { ...r };
    const w = wrap(head(t("rules"), "Every change is written to the audit log."));
    const g = h("div", { class: "group" });
    defs.forEach(([k, label, unit, min, max, step]) => {
      const v = h("span", { class: "num t-head", style: "min-width:44px;text-align:center" }, I.n(vals[k]));
      g.append(h("div", { class: "cell" }, h("div", { class: "cell-main" }, h("div", {}, label), h("div", { class: "cell-sub" }, unit)), v,
        h("div", { class: "stepper" },
          h("button", { type: "button", onclick: () => { vals[k] = Math.max(min, vals[k] - step); v.textContent = I.n(vals[k]); } }, "−"),
          h("button", { type: "button", onclick: () => { vals[k] = Math.min(max, vals[k] + step); v.textContent = I.n(vals[k]); } }, "+"))));
    });
    const desk = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: !!vals.desk_checkin_required }), h("span"));
    desk.querySelector("input").onchange = (e) => { vals.desk_checkin_required = e.target.checked ? 1 : 0; };
    g.append(h("div", { class: "cell" }, h("div", { class: "cell-main" }, h("div", {}, "Desks need check-in"), h("div", { class: "cell-sub" }, "Unclaimed desks are released too")), desk));
    w.append(g, h("div", { class: "row", style: "margin-top:16px" }, btn("btn btn-fill", t("save"), async () => {
      try { await api("/api/admin/rules", { method: "PUT", body: vals }); I.toast(t("saved")); } catch (e) { I.toast(e.message, true); }
    }), !isAdmin() ? h("span", { class: "t-foot" }, "Only admins can change rules.") : null));
    view.replaceChildren(w);
  }

  // ------------------------------------------------------------------ panels
  async function panels() {
    const list = await api("/api/admin/panels");
    const on = list.filter((p) => p.online).length;
    const w = wrap(head(t("panels"), `${I.n(on)} / ${I.n(list.length)} ${t("online").toLowerCase()}. A panel counts as offline after two minutes without a check-in.`));
    const tb = h("table", { class: "table" }, h("thead", {}, h("tr", {}, ...["Panel", t("floor"), "Status", t("battery"), t("language"), "Last seen", ""].map((x) => h("th", {}, x)))));
    const body = h("tbody");
    list.forEach((p) => body.append(h("tr", {},
      h("td", { class: "t-head" }, p.room), h("td", {}, p.floor),
      h("td", {}, h("span", { class: "badge " + (p.online ? "green" : "red") }, p.online ? t("online") : t("offline"))),
      h("td", {}, h("div", { class: "row" }, h("div", { class: "bar", style: "width:60px" }, h("i", { style: `width:${p.battery}%;background:${p.battery < 30 ? "var(--red)" : "var(--green)"}` })), h("span", { class: "num t-foot" }, I.n(p.battery) + "%"))),
      h("td", {}, p.panel_lang === "ar" ? "العربية" : "English"),
      h("td", { class: "num t-foot" }, p.last_seen ? `${I.day(p.last_seen)} ${I.time(p.last_seen)}` : "never"),
      h("td", {}, h("a", { class: "btn btn-tint btn-xs", href: `/panel/${p.room_id}`, target: "_blank" }, "Open")))));
    tb.append(body);
    w.append(h("div", { class: "table-wrap" }, tb));
    view.replaceChildren(w);
  }

  // ------------------------------------------------------------------ issues
  async function issues() {
    const list = await api("/api/admin/issues");
    const w = wrap(head(t("issues"), "Reported from the staff app, door panels and Beacon voice."));
    const g = h("div", { class: "group" });
    const col = { screen: "var(--indigo)", video: "var(--indigo)", cleaning: "var(--teal)", temperature: "var(--orange)", furniture: "var(--gray)", other: "var(--gray)" };
    list.forEach((i) => g.append(h("div", { class: "cell has-icon" }, h("span", { class: "icon-tile", style: `background:${col[i.kind]}`, html: icon("wrench") }),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, `${i.room || "-"} · ${i.kind}`), h("div", { class: "cell-sub" }, `${i.note || ""} · ${i.reporter || "Beacon"} · ${I.day(i.created_at)} ${I.time(i.created_at)}`)),
      i.status === "open" ? btn("btn btn-tint btn-xs", t("resolve"), async () => { await api(`/api/admin/issues/${i.id}/resolve`, { method: "POST" }); I.toast(t("resolved")); route(); }) : h("span", { class: "badge green" }, t("resolved")))));
    if (!list.length) g.append(h("div", { class: "empty" }, "No issues."));
    w.append(g);
    view.replaceChildren(w);
  }

  // ------------------------------------------------------------------ reports
  async function reports() {
    let days = 14;
    const w = wrap();
    const out = h("div");
    const seg = I.seg([[7, "7d"], [14, "14d"], [30, "30d"]], days, (v) => { days = v; load(); });
    w.append(head(t("reports"), "Utilisation is booked-and-used time against working hours on weekdays. Fit is people booked against seats.", h("div", { class: "row" }, seg, h("a", { class: "btn btn-tint btn-sm", href: "/api/admin/export.csv" }, t("export")))), out);
    view.replaceChildren(w);
    async function load() {
      const rep = await api(`/api/admin/report?days=${days}`);
      const pct = (v) => I.n(v, { style: "percent", maximumFractionDigits: 0 });
      const tb = h("table", { class: "table" }, h("thead", {}, h("tr", {}, ...["Room", t("floor"), "Seats", t("utilisation"), "Bookings", t("no_show"), "Avg people", "Fit"].map((x) => h("th", {}, x)))));
      const body = h("tbody");
      rep.rooms.forEach((r) => body.append(h("tr", {}, h("td", { class: "t-head" }, I.name(r)), h("td", {}, r.floor), h("td", { class: "num" }, I.n(r.capacity)),
        h("td", {}, h("div", { class: "row" }, h("div", { class: "bar", style: "width:90px" }, h("i", { style: `width:${Math.min(100, r.utilisation * 100)}%` })), h("span", { class: "num t-foot" }, pct(r.utilisation)))),
        h("td", { class: "num" }, I.n(r.bookings)), h("td", { class: "num" }, h("span", { class: "badge " + (r.bookings && r.no_shows / r.bookings > .2 ? "red" : "") }, I.n(r.no_shows))),
        h("td", { class: "num" }, I.n(r.avg_attendees)), h("td", {}, h("span", { class: "badge " + (r.fit < .35 ? "orange" : "green") }, pct(r.fit))))));
      tb.append(body);
      const small = rep.rooms.filter((r) => r.fit < .35 && r.capacity >= 8).map((r) => I.name(r));
      out.replaceChildren(h("div", { class: "group-title", style: "margin-top:0" }, "Busiest hours"), heatmap(rep),
        small.length ? h("div", { class: "card", style: "margin-top:16px" }, h("div", { class: "t-head" }, "Suggestion"), h("div", { class: "t-sub muted", style: "margin-top:4px" }, `${small.join(", ")} usually hold far fewer people than they seat. Splitting one into two focus rooms could cut waiting for small meetings.`)) : null,
        h("div", { class: "group-title" }, "By room"), h("div", { class: "table-wrap" }, tb));
    }
    load();
  }

  // ------------------------------------------------------------------ visitors
  async function visitors() {
    const list = await api("/api/visitors");
    const w = wrap(head(t("visitors"), "Reception view. Visitors show their four-letter code."));
    const g = h("div", { class: "group" });
    list.forEach((v) => g.append(h("div", { class: "cell" }, h("span", { class: "avatar lg", style: "background:var(--pink)" }, I.initials(v.name)),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, `${v.name} · ${v.company || "-"}`), h("div", { class: "cell-sub" }, `Host ${v.host} · ${I.day(v.arrive)} ${I.time(v.arrive)} · code ${v.code}`)),
      v.status === "arrived" ? h("span", { class: "badge green" }, "arrived") : btn("btn btn-fill btn-xs", "Mark arrived", async () => { await api(`/api/admin/visitors/${v.id}/arrive`, { method: "POST" }); route(); }))));
    w.append(g);
    view.replaceChildren(w);
  }

  // ------------------------------------------------------------------ QR stickers
  async function qr() {
    const data = await api(`/api/floors/${S.floor}/live`);
    const floorSeg = I.seg(I.meta.floors.map((f) => [f.id, I.name(f)]), S.floor, (v) => { S.floor = v; I.store.set("cfloor", v); qr(); });
    const w = wrap(head(t("qr"), "Print and stick one beside each room and desk. Scanning opens check-in for the person's own booking.", h("div", { class: "row" }, floorSeg, btn("btn btn-tint btn-sm", t("print"), () => window.print()))));
    const grid = h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px" });
    const card = (label, sub, url) => h("div", { class: "card", style: "text-align:center;padding:12px" }, h("img", { src: `/api/qr.svg?data=${encodeURIComponent(url)}`, alt: "QR for " + label, width: 120, height: 120, style: "margin:0 auto;background:#fff;border-radius:8px", loading: "lazy" }),
      h("div", { class: "t-head", style: "margin-top:8px" }, label), h("div", { class: "t-cap" }, sub));
    data.rooms.forEach((r) => grid.append(card(I.name(r), t("scan_to_checkin"), `${location.origin}/c/room/${r.id}`)));
    data.desks.forEach((d) => grid.append(card(d.label, t("scan_to_checkin"), `${location.origin}/c/desk/${d.id}`)));
    w.append(grid);
    view.replaceChildren(w);
  }

  // ------------------------------------------------------------------ audit
  async function audit() {
    const a = await api("/api/admin/audit?limit=300");
    const w = wrap(head(t("audit"), "Append-only. The database rejects any edit or delete, and each entry carries the hash of the one before."));
    w.append(h("div", { class: "card", style: "margin-bottom:14px" }, h("div", { class: "row" },
      h("span", { class: "icon-tile", style: `background:${a.verify.ok ? "var(--green)" : "var(--red)"}`, html: icon("shield") }),
      h("div", {}, h("div", { class: "t-head" }, a.verify.ok ? t("chain_ok") : `${t("chain_bad")} #${a.verify.broken_at}`), h("div", { class: "t-cap" }, `${I.n(a.verify.checked)} ${t("entries")}`)))));
    const tb = h("table", { class: "table" }, h("thead", {}, h("tr", {}, ...["#", "Time", "Actor", "Action", "Entity", "Detail", "Hash"].map((x) => h("th", {}, x)))));
    const body = h("tbody");
    a.rows.forEach((r) => body.append(h("tr", {}, h("td", { class: "num t-foot" }, r.id), h("td", { class: "num t-foot", style: "white-space:nowrap" }, `${I.day(r.ts)} ${I.time(r.ts)}`),
      h("td", {}, r.actor), h("td", {}, h("span", { class: "badge tint" }, r.action)), h("td", { class: "t-foot" }, r.entity),
      h("td", { class: "t-cap", style: "max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap", title: r.detail }, r.detail),
      h("td", { style: "font:12px var(--mono);color:var(--label2)" }, r.hash.slice(0, 10)))));
    tb.append(body);
    w.append(h("div", { class: "table-wrap" }, tb));
    view.replaceChildren(w);
  }

  route();
})();
