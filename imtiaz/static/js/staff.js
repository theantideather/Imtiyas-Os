/* Imtiaz OS staff app: home, rooms, desks, people, bookings, visitors. */
(async function () {
  "use strict";
  await I.boot();
  const { h, t, api, icon, esc } = I;
  const view = document.getElementById("view");

  const now = () => Math.floor(Date.now() / 1000);
  const roundUp = (ts, step) => Math.ceil(ts / step) * step;
  const S = {
    floor: I.store.get("floor", 1),
    date: I.localDate(now()),
    start: I.localHM(roundUp(now(), 900)),
    dur: 60, cap: 2, eq: [], layout: I.store.get("layout", "list"),
  };

  const head = (title, sub, right) => h("div", { class: "page-head row" },
    h("div", { style: "flex:1;min-width:0" }, h("h1", { class: "t-large" }, title), sub ? h("div", { class: "t-foot" }, sub) : null), right || null);

  const routes = { home, rooms, desks, people, bookings, visitors };
  async function route() {
    const tab = (location.hash || "#home").slice(1).split("?")[0];
    document.querySelectorAll("[data-tab]").forEach((a) => (a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    view.innerHTML = '<div class="wrap"><div class="page-head"><div class="skel" style="height:40px;width:50%"></div></div><div class="skel"></div></div>';
    try { await (routes[tab] || home)(); } catch (e) { view.innerHTML = `<div class="wrap empty">${esc(e.message)}</div>`; }
    view.focus({ preventScroll: true });
    refreshCount();
  }
  window.addEventListener("hashchange", route);

  async function refreshCount() {
    try {
      const m = await api("/api/bookings/mine");
      const n = m.bookings.filter((b) => ["pending", "confirmed", "checked_in"].includes(b.status)).length;
      const el = document.getElementById("count-bookings"); if (el) el.textContent = n ? I.n(n) : "";
    } catch (e) { /* ignore */ }
  }

  // ------------------------------------------------------------------ HOME
  async function home() {
    const [mine, live] = await Promise.all([api("/api/bookings/mine"), api(`/api/floors/${S.floor}/live`)]);
    const hr = Number(I.localHM(now()).slice(0, 2));
    const greet = hr < 12 ? t("good_morning") : hr < 17 ? t("good_afternoon") : t("good_evening");
    const first = I.name(I.user).split(" ")[0];
    const date = new Intl.DateTimeFormat(I.locale(), { weekday: "long", day: "numeric", month: "long", timeZone: I.tz }).format(Date.now());
    const w = h("div", { class: "wrap" }, head(`${greet}, ${first}`, date));

    const active = mine.bookings.filter((b) => ["pending", "confirmed", "checked_in"].includes(b.status));
    const nextRoom = active.find((b) => b.kind === "room");
    const desk = active.find((b) => b.kind === "desk" && b.start <= now() + 43200);

    const grid = h("div", { class: "grid2" });
    const left = h("div", { class: "stack" }), right = h("div", { class: "stack" });
    grid.append(left, right);

    // Up next
    const up = h("div", { class: "card card-hero" });
    if (nextRoom) {
      const live = nextRoom.start <= now() && nextRoom.end > now();
      const canCheck = nextRoom.status === "confirmed" && nextRoom.start - mine.window * 60 <= now();
      up.append(
        h("div", { class: "row" }, h("span", { class: "badge " + (nextRoom.status === "checked_in" ? "green" : nextRoom.status === "pending" ? "orange" : "tint") }, t(nextRoom.status)),
          h("span", { class: "t-foot" }, live ? t("now") : I.day(nextRoom.start))),
        h("div", { class: "t-title2", style: "margin-top:10px" }, nextRoom.title || t("book_room")),
        h("div", { class: "t-sub muted", style: "margin-top:4px" }, `${I.name(nextRoom, "place")} · ${I.name(nextRoom, "floor")} · ${I.range(nextRoom.start, nextRoom.end)}`),
        h("div", { class: "row wrap-ok", style: "margin-top:16px" },
          canCheck ? btn("btn btn-fill btn-pill", t("checkin"), () => act(nextRoom.id, "checkin", "checked_in_ok")) : null,
          nextRoom.status === "checked_in" ? btn("btn btn-tint btn-pill", "+15 " + t("minutes"), () => act(nextRoom.id, "extend", "extended_ok", 15)) : null,
          nextRoom.status === "checked_in" ? btn("btn btn-gray btn-pill", t("end_early"), () => act(nextRoom.id, "end", "ended_ok")) : null,
          nextRoom.status !== "checked_in" ? btn("btn btn-gray btn-pill", t("cancel"), () => act(nextRoom.id, "cancel", "cancelled_ok")) : null),
        nextRoom.status === "confirmed" ? h("p", { class: "t-cap", style: "margin:12px 0 0" }, `${t("wo_hint")} ${I.n(mine.window)} ${t("minutes")}.`) : null);
    } else {
      up.append(h("div", { class: "t-foot" }, t("upcoming")), h("div", { class: "t-title3", style: "margin-top:6px" }, t("nothing_booked")));
    }
    left.append(up);

    // Quick book
    left.append(h("div", { class: "group-title" }, t("quick")));
    const q = h("div", { class: "group" },
      quickCell("bolt", "var(--orange)", t("now_30"), t("quick_sub"), 30),
      quickCell("clock", "var(--indigo)", t("now_60"), t("quick_sub"), 60));
    left.append(q);

    // live plan
    const free = live.rooms.filter((r) => r.state === "free").length;
    left.append(h("div", { class: "group-title" }, `${I.name(live.floor)} · ${I.n(free)} ${t("free").toLowerCase()}`));
    const pw = h("div", { class: "plan-wrap" });
    Plan.render(pw, live, { mode: "rooms", me: I.user.id, onRoom: (r) => roomSheet(r, { start: roundUp(now(), 300), end: roundUp(now(), 300) + 1800 }) });
    pw.insertAdjacentHTML("beforeend", Plan.legend());
    left.append(pw);

    // desk + shortcuts
    right.append(h("div", { class: "group-title", style: "margin-top:0" }, t("your_desk")));
    right.append(h("div", { class: "group" }, desk
      ? h("a", { class: "cell has-icon", href: "#desks" }, tile("desk", "var(--teal)"), h("div", { class: "cell-main" }, h("div", { class: "t-head" }, desk.place), h("div", { class: "cell-sub" }, `${I.name(desk, "floor")} · ${t(desk.status)}`)), chev())
      : h("a", { class: "cell has-icon", href: "#desks" }, tile("desk", "var(--gray)"), h("div", { class: "cell-main" }, h("div", {}, t("no_desk")), h("div", { class: "cell-sub" }, t("find_desk"))), chev())));

    right.append(h("div", { class: "group-title" }, t("upcoming")));
    const list = h("div", { class: "group" });
    active.slice(0, 5).forEach((b) => list.append(bookingCell(b, mine.window)));
    if (!active.length) list.append(h("div", { class: "cell muted" }, t("nothing_booked")));
    right.append(list);

    right.append(h("div", { class: "group-title" }, "Imtiaz OS"));
    right.append(h("div", { class: "group" },
      h("a", { class: "cell has-icon", href: "#people" }, tile("search", "var(--tint)"), h("div", { class: "cell-main" }, t("where_is")), chev()),
      h("a", { class: "cell has-icon", href: "#visitors" }, tile("badge", "var(--pink)"), h("div", { class: "cell-main" }, t("invite_visitor")), chev()),
      h("button", { class: "cell has-icon", type: "button", onclick: () => issueSheet() }, tile("wrench", "var(--gray)"), h("div", { class: "cell-main" }, t("report_issue")), chev())));

    w.append(grid);
    view.replaceChildren(w);
  }

  function quickCell(ic, col, label, sub, mins) {
    const c = h("button", { class: "cell has-icon", type: "button" }, tile(ic, col), h("div", { class: "cell-main" }, h("div", { class: "t-head" }, label), h("div", { class: "cell-sub" }, sub)), chev());
    c.onclick = async () => {
      try { const r = await api(`/api/quickbook?minutes=${mins}&capacity=1`, { method: "POST" }); I.toast(`${t("booked_ok")}: ${I.name(r.room)}`); route(); }
      catch (e) { I.toast(e.message, true); }
    };
    return c;
  }

  // ------------------------------------------------------------------ ROOMS
  async function rooms() {
    const w = h("div", { class: "wrap" });
    const layoutSeg = I.seg([["list", "List"], ["plan", "Plan"]], S.layout, (v) => { S.layout = v; I.store.set("layout", v); results(); });
    w.append(head(t("rooms"), null, layoutSeg));

    const times = [];
    for (let m = I.meta.rules.hours_start * 60; m < I.meta.rules.hours_end * 60; m += 15) times.push(`${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`);
    if (!times.includes(S.start)) S.start = times.find((x) => x >= I.localHM(now())) || times[0];

    const dateIn = h("input", { class: "input", type: "date", value: S.date, min: I.localDate(now()), "aria-label": t("date") });
    const timeSel = h("select", { class: "input", "aria-label": t("start") }, ...times.map((x) => h("option", { value: x, selected: x === S.start }, x)));
    dateIn.onchange = () => { S.date = dateIn.value; results(); };
    timeSel.onchange = () => { S.start = timeSel.value; results(); };
    const capVal = h("span", { class: "num t-head", style: "min-width:28px;text-align:center" }, I.n(S.cap));
    const stepper = h("div", { class: "stepper" },
      h("button", { type: "button", "aria-label": "fewer", onclick: () => { S.cap = Math.max(1, S.cap - 1); capVal.textContent = I.n(S.cap); results(); } }, "−"),
      h("button", { type: "button", "aria-label": "more", onclick: () => { S.cap = Math.min(40, S.cap + 1); capVal.textContent = I.n(S.cap); results(); } }, "+"));
    const durSeg = I.seg([[30, "30m"], [60, "1h"], [90, "1.5h"], [120, "2h"]], S.dur, (v) => { S.dur = v; results(); }, "full");
    const chips = h("div", { class: "chips" }, ...I.meta.equipment.map((e) => {
      const c = h("button", { class: "chip", type: "button", "aria-pressed": String(S.eq.includes(e)) }, t(e));
      c.onclick = () => { S.eq = S.eq.includes(e) ? S.eq.filter((x) => x !== e) : [...S.eq, e]; c.setAttribute("aria-pressed", String(S.eq.includes(e))); results(); };
      return c;
    }));

    const filters = h("div", { class: "group" },
      h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("date")), h("div", { style: "width:170px" }, dateIn)),
      h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("start")), h("div", { style: "width:110px" }, timeSel)),
      h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("duration")), h("div", { style: "width:220px" }, durSeg)),
      h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("capacity")), capVal, stepper),
      h("div", { class: "cell", style: "flex-direction:column;align-items:stretch;gap:10px" }, h("div", {}, t("equipment")), chips));
    const out = h("div");
    const grid = h("div", { class: "grid2" }, h("div", {}, h("div", { class: "group-title", style: "margin-top:0" }, t("available_rooms")), out), h("div", {}, filters));
    w.append(grid);
    view.replaceChildren(w);

    async function results() {
      const start = I.toTs(S.date, S.start), end = start + S.dur * 60;
      out.innerHTML = '<div class="skel"></div>';
      if (S.layout === "plan") {
        const floorSeg = floorPicker(() => results());
        const data = await api(`/api/floors/${S.floor}/live?at=${Math.max(start, now())}&until=${end}`);
        const pw = h("div", { class: "plan-wrap" });
        Plan.render(pw, data, { mode: "rooms", window: true, me: I.user.id, onRoom: (r) => r.available ? roomSheet(r, { start, end }) : I.toast(I.stateLabel(r.state), true) });
        pw.insertAdjacentHTML("beforeend", Plan.legend());
        out.replaceChildren(h("div", { style: "margin-bottom:10px" }, floorSeg), pw);
        return;
      }
      const list = await api(`/api/rooms/search?start=${start}&end=${end}&capacity=${S.cap}&equipment=${S.eq.join(",")}`);
      if (!list.length) { out.replaceChildren(h("div", { class: "group" }, h("div", { class: "empty", html: icon("room") + esc(t("no_rooms")) }))); return; }
      const g = h("div", { class: "group" });
      list.forEach((r) => {
        g.append(h("button", { class: "cell has-icon", type: "button", onclick: () => roomSheet(r, { start, end }) },
          tile("room", r.favourite ? "var(--yellow)" : "var(--tint)"),
          h("div", { class: "cell-main" },
            h("div", { class: "t-head" }, I.name(r), r.favourite ? h("span", { style: "color:var(--orange);margin-inline-start:6px", html: "★" }) : null),
            h("div", { class: "cell-sub" }, `${I.name(r, "floor")} · ${I.n(r.capacity)} ${t("seats")} · ${r.equipment.map(t).join(", ")}`)),
          r.requires_approval ? h("span", { class: "badge orange" }, t("needs_approval")) : null, chev()));
      });
      out.replaceChildren(g, h("p", { class: "group-foot" }, `${I.n(list.length)} · ${I.day(start)} ${I.range(start, end)}`));
    }
    results();
  }

  function floorPicker(cb) {
    return I.seg(I.meta.floors.map((f) => [f.id, I.name(f)]), S.floor, (v) => { S.floor = v; I.store.set("floor", v); cb(); });
  }

  function roomSheet(r, when) {
    let att = Math.min(Math.max(S.cap, 1), r.capacity), repeat = "none", count = 4;
    const services = new Set();
    const title = h("input", { class: "input", placeholder: t("title") + " (" + t("optional") + ")", maxlength: 120 });
    const attV = h("span", { class: "num t-head" }, I.n(att));
    const fav = (I.user.favourites || []).includes(r.id);
    const favSw = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: fav, "aria-label": t("favourite") }), h("span"));
    favSw.querySelector("input").onchange = async () => { const res = await api(`/api/favourites/${r.id}`, { method: "POST" }); I.user.favourites = res.favourites; };
    const countRow = h("div", { class: "cell", style: "display:none" }, h("div", { class: "cell-main" }, t("times")),
      I.seg([[2, "2"], [4, "4"], [8, "8"], [12, "12"]], count, (v) => { count = v; }));
    const body = h("div", {},
      h("div", { class: "card", style: "margin-bottom:8px" },
        h("div", { class: "row" }, h("i", { class: `dot st-${r.state || "free"}` }), h("span", { class: "t-foot" }, I.stateLabel(r.state || "free"))),
        h("div", { class: "t-title2", style: "margin-top:6px" }, I.name(r)),
        h("div", { class: "t-sub muted" }, `${I.day(when.start)} · ${I.range(when.start, when.end)}`),
        h("div", { class: "chips", style: "margin-top:12px" }, h("span", { class: "badge" }, `${I.n(r.capacity)} ${t("seats")}`), ...r.equipment.map((e) => h("span", { class: "badge" }, t(e))),
          r.requires_approval ? h("span", { class: "badge orange" }, t("needs_approval")) : null)),
      h("div", { class: "group-title" }, t("title")),
      h("div", { class: "group", style: "padding:8px" }, title),
      h("div", { class: "group-title" }, ""),
      h("div", { class: "group" },
        h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("capacity")), attV, h("div", { class: "stepper" },
          h("button", { type: "button", onclick: () => { att = Math.max(1, att - 1); attV.textContent = I.n(att); } }, "−"),
          h("button", { type: "button", onclick: () => { att = Math.min(r.capacity, att + 1); attV.textContent = I.n(att); } }, "+"))),
        h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("repeat")),
          I.seg([["none", t("none")], ["daily", t("daily")], ["weekly", t("weekly")]], repeat, (v) => { repeat = v; countRow.style.display = v === "none" ? "none" : ""; })),
        countRow,
        h("div", { class: "cell" }, h("div", { class: "cell-main" }, t("services")), h("div", { class: "chips" }, ...["catering", "av"].map((sv) => {
          const c = h("button", { class: "chip", type: "button", "aria-pressed": "false" }, t(sv));
          c.onclick = () => { services.has(sv) ? services.delete(sv) : services.add(sv); c.setAttribute("aria-pressed", String(services.has(sv))); };
          return c;
        }))),
        h("div", { class: "cell" }, h("div", { class: "cell-main" }, "★ " + t("favourite")), favSw)),
      h("button", { class: "btn btn-fill btn-block", type: "button", style: "margin-top:20px", onclick: book }, t("book_room")),
      h("button", { class: "btn btn-plain btn-block", type: "button", style: "margin-top:6px", onclick: () => { sh.close(); issueSheet(r.id); } }, t("report_issue")));
    const sh = I.sheet(I.name(r), body, { focus: false });
    async function book() {
      try {
        const res = await api("/api/bookings", { method: "POST", body: { kind: "room", resource_id: r.id, start: when.start, end: when.end, title: title.value, attendees: att, services: [...services], repeat, count } });
        sh.close();
        I.toast(res.status === "pending" ? t("sent_approval") : t("booked_ok") + (res.ids.length > 1 ? ` ×${I.n(res.ids.length)}` : ""));
        if (res.skipped.length) setTimeout(() => I.toast(`${I.n(res.skipped.length)} skipped: ${res.skipped[0].reason}`, true), 2800);
        route();
      } catch (e) { I.toast(e.message, true); }
    }
  }

  // ------------------------------------------------------------------ DESKS
  async function desks() {
    const w = h("div", { class: "wrap" });
    w.append(head(t("desks"), null, floorPicker(() => desks())));
    const data = await api(`/api/floors/${S.floor}/live?until=${now() + 4 * 3600}`);
    const free = data.desks.filter((d) => !d.booking).length;
    const pw = h("div", { class: "plan-wrap" });
    Plan.render(pw, data, { mode: "desks", me: I.user.id, onDesk: deskSheet, onRoom: (r) => roomSheet(r, { start: roundUp(now(), 300), end: roundUp(now(), 300) + 1800 }) });
    pw.insertAdjacentHTML("beforeend", `<div class="legend"><span><i class="dot" style="border:2px solid var(--green)"></i>${esc(t("free"))}</span><span><i class="dot" style="background:var(--label3)"></i>${esc(t("busy"))}</span><span><i class="dot" style="background:var(--tint)"></i>${esc(t("your_desk"))}</span><span><i class="dot" style="background:var(--teal)"></i>${esc(t("standing"))}</span></div>`);
    w.append(h("div", { class: "group-title", style: "margin-top:0" }, `${I.n(free)} / ${I.n(data.desks.length)} ${t("free").toLowerCase()}`), pw);
    view.replaceChildren(w);
  }

  function deskSheet(d) {
    if (d.booking && d.booking.user_id !== I.user.id) { I.toast(`${d.label} · ${I.name(d.booking)} (${d.booking.dept})`); return; }
    let part = "day";
    const body = h("div", {},
      h("div", { class: "card" }, h("div", { class: "t-title2" }, d.label), h("div", { class: "t-sub muted" }, `Zone ${d.zone}`),
        h("div", { class: "chips", style: "margin-top:12px" }, ...d.features.map((f) => h("span", { class: "badge tint" }, t(f))))),
      h("div", { class: "group-title" }, t("duration")),
      h("div", { class: "group" }, h("div", { class: "cell" }, I.seg([["am", "08–13"], ["pm", "13–18"], ["day", "08–18"]], part, (v) => { part = v; }, "full"))),
      d.booking ? h("button", { class: "btn btn-danger btn-block", type: "button", style: "margin-top:20px", onclick: async () => { await api(`/api/bookings/${d.booking.id}/cancel`, { method: "POST" }); sh.close(); I.toast(t("cancelled_ok")); route(); } }, t("cancel"))
        : h("button", { class: "btn btn-fill btn-block", type: "button", style: "margin-top:20px", onclick: book }, t("book_desk")));
    const sh = I.sheet(t("book_desk"), body, { focus: false });
    async function book() {
      const today = I.localDate(now());
      const [a, b] = { am: ["08:00", "13:00"], pm: ["13:00", "18:00"], day: ["08:00", "18:00"] }[part];
      let s = I.toTs(today, a); const e = I.toTs(today, b);
      if (s < now()) s = roundUp(now(), 300);
      try { await api("/api/bookings", { method: "POST", body: { kind: "desk", resource_id: d.id, start: s, end: e } }); sh.close(); I.toast(`${t("booked_ok")}: ${d.label}`); route(); }
      catch (err) { I.toast(err.message, true); }
    }
  }

  // ------------------------------------------------------------------ PEOPLE
  async function people() {
    const w = h("div", { class: "wrap" });
    w.append(head(t("people")));
    const input = h("input", { type: "search", placeholder: t("search_people"), "aria-label": t("search_people") });
    w.append(h("div", { class: "search" }, h("span", { html: icon("search") }), input));
    const out = h("div", { style: "margin-top:16px" });
    w.append(out);
    view.replaceChildren(w);
    let timer;
    const load = async () => {
      const list = await api(`/api/people?q=${encodeURIComponent(input.value)}`);
      const g = h("div", { class: "group" });
      list.forEach((p) => {
        const status = p.meeting ? [t("in_meeting"), `${I.name(p.meeting)} · ${t("until")} ${I.time(p.meeting.end)}`, "red"]
          : p.desk ? [t("at_desk"), `${p.desk.label} · ${I.name(p.desk, "floor")}`, p.desk.status === "checked_in" ? "green" : "tint"] : [t("not_in"), "", ""];
        g.append(h("div", { class: "cell" }, h("span", { class: "avatar lg" }, I.initials(p.name)),
          h("div", { class: "cell-main" }, h("div", { class: "t-head" }, I.name(p)), h("div", { class: "cell-sub" }, `${p.dept}${status[1] ? " · " + status[1] : ""}`)),
          h("span", { class: "badge " + status[2] }, status[0])));
      });
      out.replaceChildren(g);
    };
    input.oninput = () => { clearTimeout(timer); timer = setTimeout(load, 200); };
    load();
  }

  // ------------------------------------------------------------------ BOOKINGS
  async function bookings() {
    const m = await api("/api/bookings/mine");
    const w = h("div", { class: "wrap" });
    w.append(head(t("my_bookings"), `${I.n(m.stats.total)} · 30d · ${I.n(m.stats.no_shows)} ${t("no_show")}`));
    const active = m.bookings.filter((b) => ["pending", "confirmed", "checked_in"].includes(b.status));
    const past = m.bookings.filter((b) => !active.includes(b)).reverse().slice(0, 10);
    const byDay = {};
    active.forEach((b) => { (byDay[I.day(b.start)] = byDay[I.day(b.start)] || []).push(b); });
    if (!active.length) w.append(h("div", { class: "group" }, h("div", { class: "empty", html: icon("cal") + esc(t("nothing_booked")) })));
    Object.entries(byDay).forEach(([day, list]) => {
      w.append(h("div", { class: "group-title" }, day));
      const g = h("div", { class: "group" });
      list.forEach((b) => g.append(bookingCell(b, m.window, true)));
      w.append(g);
    });
    if (past.length) {
      w.append(h("div", { class: "group-title" }, t("past")));
      const g = h("div", { class: "group" });
      past.forEach((b) => g.append(bookingCell(b, m.window)));
      w.append(g);
    }
    view.replaceChildren(w);
  }

  function bookingCell(b, win, actions) {
    const isNow = b.start <= now() && b.end > now();
    const canCheck = b.status === "confirmed" && b.start - win * 60 <= now() && b.end > now();
    const badge = { checked_in: "green", pending: "orange", confirmed: "tint", released: "red", cancelled: "", ended: "", rejected: "red" }[b.status];
    const cell = h("div", { class: "cell has-icon" }, tile(b.kind === "room" ? "room" : "desk", b.kind === "room" ? "var(--tint)" : "var(--teal)"),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, b.title || I.name(b, "place")),
        h("div", { class: "cell-sub" }, `${I.name(b, "place")} · ${I.range(b.start, b.end)}${b.series ? " · ↻" : ""}${b.services.length ? " · " + b.services.map(t).join(", ") : ""}`)),
      h("span", { class: "badge " + badge }, isNow && b.status === "checked_in" ? t("now") : t(b.status)));
    if (actions) {
      const acts = h("div", { class: "row", style: "gap:6px" });
      if (canCheck) acts.append(btn("btn btn-fill btn-xs", t("checkin"), () => act(b.id, "checkin", "checked_in_ok")));
      if (b.status === "checked_in") { acts.append(btn("btn btn-tint btn-xs", "+15", () => act(b.id, "extend", "extended_ok", 15))); acts.append(btn("btn btn-gray btn-xs", t("end"), () => act(b.id, "end", "ended_ok"))); }
      if (["pending", "confirmed"].includes(b.status)) acts.append(btn("btn btn-gray btn-xs", t("cancel"), () => act(b.id, "cancel", "cancelled_ok")));
      cell.append(acts);
    }
    return cell;
  }

  async function act(id, action, okKey, minutes) {
    try { await api(`/api/bookings/${id}/${action}${minutes ? "?minutes=" + minutes : ""}`, { method: "POST" }); I.toast(t(okKey)); route(); }
    catch (e) { I.toast(e.message, true); }
  }

  // ------------------------------------------------------------------ VISITORS
  async function visitors() {
    const list = await api("/api/visitors");
    const w = h("div", { class: "wrap" });
    w.append(head(t("visitors"), null, btn("btn btn-fill btn-sm", "+ " + t("invite"), inviteSheet)));
    const g = h("div", { class: "group" });
    list.forEach((v) => g.append(h("div", { class: "cell" }, h("span", { class: "avatar lg", style: "background:var(--pink)" }, I.initials(v.name)),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, v.name), h("div", { class: "cell-sub" }, `${v.company || "-"} · ${I.day(v.arrive)} ${I.time(v.arrive)} · ${v.host}`)),
      h("span", { class: "badge " + (v.status === "arrived" ? "green" : "tint") }, v.status), h("span", { class: "badge num" }, v.code))));
    if (!list.length) g.append(h("div", { class: "empty", html: icon("badge") + "No visitors yet." }));
    w.append(g);
    view.replaceChildren(w);
  }

  function inviteSheet() {
    const name = h("input", { class: "input", placeholder: t("visitor_name") });
    const comp = h("input", { class: "input", placeholder: t("company") + " (" + t("optional") + ")" });
    const at = h("input", { class: "input", type: "time", value: I.localHM(roundUp(now() + 3600, 1800)) });
    const body = h("div", {}, h("div", { class: "stack" }, name, comp, h("div", { class: "field" }, h("label", {}, t("arrive") + " · " + t("today")), at)),
      h("p", { class: "group-foot" }, "The visitor gets a four-letter code for reception. Nothing is sent outside your network."));
    const sh = I.sheet(t("invite_visitor"), body, {
      action: t("invite"), onAction: async () => {
        try { const r = await api("/api/visitors", { method: "POST", body: { name: name.value, company: comp.value, arrive: I.toTs(I.localDate(now()), at.value) } }); sh.close(); I.toast(`${t("visitor_code")}: ${r.code}`); route(); }
        catch (e) { I.toast(e.message, true); }
      },
    });
  }

  function issueSheet(roomId) {
    let kind = "screen";
    const sel = h("select", { class: "input" }, ...I.meta.floors.flatMap(() => []));
    const note = h("textarea", { class: "input", rows: 3, style: "height:auto;padding:10px", placeholder: "What happened?" });
    const body = h("div", { class: "stack" });
    api(`/api/floors/${S.floor}/live`).then((d) => {
      d.rooms.forEach((r) => sel.append(h("option", { value: r.id, selected: r.id === roomId }, I.name(r))));
    });
    body.append(sel, I.seg([["screen", t("screen")], ["video", t("video")], ["cleaning", "Cleaning"], ["temperature", "Temp"], ["other", "Other"]], kind, (v) => { kind = v; }, "full"), note);
    const sh = I.sheet(t("report_issue"), body, {
      action: "Send", onAction: async () => {
        try { await api("/api/issues", { method: "POST", body: { room_id: Number(sel.value), kind, note: note.value } }); sh.close(); I.toast(t("issue_sent")); }
        catch (e) { I.toast(e.message, true); }
      },
    });
  }

  // ------------------------------------------------------------------ bits
  function tile(ic, color) { return h("span", { class: "icon-tile", style: `background:${color}`, html: icon(ic) }); }
  function chev() { return h("span", { html: icon("chev", "chev") }); }
  function btn(cls, label, fn) { return h("button", { class: cls, type: "button", onclick: fn }, label); }

  route();
})();
