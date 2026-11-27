/* Door panel. Polls every 2 s; if the network drops it keeps the last known state, dims it and says when. */
(async function () {
  "use strict";
  const roomId = Number(document.getElementById("pn").dataset.room);
  await I.boot();
  const { h, t, api } = I;
  const $ = (id) => document.getElementById(id);
  let last = null, lastOk = 0, langSet = false;

  function clock() { $("pn-clock").textContent = I.time(Date.now() / 1000); }
  setInterval(clock, 1000); clock();

  async function poll() {
    try {
      const d = await api(`/api/panel/${roomId}`);
      last = d; lastOk = Date.now();
      if (!langSet && !new URLSearchParams(location.search).get("lang")) { I.setLang(d.room.panel_lang, { local: true }); langSet = true; }
      render(d, false);
    } catch (e) {
      if (last) render(last, true);
    }
  }
  const qp = new URLSearchParams(location.search).get("lang");
  if (qp) I.setLang(qp, { local: true });

  function render(d, stale) {
    const st = $("pn-status");
    st.className = "pn-status st-" + d.state + (stale ? " stale" : "");
    $("pn-room").textContent = I.name(d.room);
    $("pn-floor").textContent = I.name(d.room, "floor");
    $("pn-state").textContent = I.stateLabel(d.state);
    $("pn-cap").textContent = `${I.n(d.room.capacity)} ${t("seats")}`;
    $("pn-eq").textContent = d.room.equipment.map(t).join(" · ");
    const det = $("pn-detail");
    const cur = d.current, nx = d.next;
    if (cur) det.textContent = `${cur.title || "Meeting"} · ${I.name(cur, "host")} · ${I.range(cur.start, cur.end)}`;
    else if (d.state === "closed") det.textContent = "";
    else if (nx) det.textContent = `${t("free_until")} ${I.time(nx.start)} · ${t("next")}: ${nx.title || "Meeting"}`;
    else det.textContent = t("free_all_day");

    const acts = $("pn-actions"); acts.innerHTML = "";
    if (!stale) {
      if (d.state === "free" || d.state === "soon") acts.append(btn(t("walkin"), walkin));
      if (d.state === "checkin") acts.append(btn(t("checkin"), () => act("checkin")));
      if (d.state === "busy") { acts.append(btn(t("extend"), extendSheet)); acts.append(btn(t("end_early"), () => act("end"), "ghost")); }
    }
    const off = $("pn-offline");
    off.hidden = !stale;
    if (stale) off.textContent = `${t("connection_lost")} ${t("last_updated")} ${I.time(lastOk / 1000)}.`;

    // today list
    const list = $("pn-list"); list.innerHTML = "";
    const items = d.today.filter((b) => b.status !== "pending");
    if (!items.length) list.append(h("div", { class: "pn-empty" }, t("free_all_day")));
    items.forEach((b) => {
      const s = b.status === "checked_in" ? "busy" : b.end <= d.now || b.status === "ended" ? "closed" : b.start <= d.now ? "checkin" : "free";
      list.append(h("div", { class: `pn-item st-${s}${b.end <= d.now ? " past" : ""}` },
        h("div", { class: "t" }, b.title || "Meeting"), h("div", { class: "m num" }, `${I.range(b.start, b.end)} · ${I.name(b, "host")}`)));
    });
    // timeline
    const [a, z] = d.day, span = z - a;
    const tl = $("pn-tl"); tl.innerHTML = "";
    items.forEach((b) => {
      const l = Math.max(0, (b.start - a) / span) * 100, w = Math.max(0.6, (Math.min(b.end, z) - Math.max(b.start, a)) / span * 100);
      const s = b.status === "checked_in" ? "var(--s-busy)" : b.end <= d.now ? "var(--gray)" : "var(--tint)";
      tl.append(h("div", { class: "blk", style: `inset-inline-start:${l}%;width:${w}%;--st:${s}` }));
    });
    if (d.now > a && d.now < z) tl.append(h("div", { class: "now", style: `inset-inline-start:${(d.now - a) / span * 100}%` }));
    const sc = $("pn-scale"); sc.innerHTML = "";
    for (let hr = d.rules.hours_start; hr <= d.rules.hours_end; hr += 3) sc.append(h("span", {}, I.n(hr)));
    const qr = $("pn-qr");
    const target = `${location.origin}/c/room/${roomId}`;
    if (qr.dataset.src !== target) { qr.src = `/api/qr.svg?data=${encodeURIComponent(target)}`; qr.dataset.src = target; }
  }

  function btn(label, fn, cls) { return h("button", { type: "button", class: cls || "", onclick: fn }, label); }

  async function act(a, minutes) {
    try { const d = await api(`/api/panel/${roomId}/${a}${minutes ? "?minutes=" + minutes : ""}`, { method: "POST" }); last = d; render(d, false); }
    catch (e) { I.toast(e.message, true); }
  }

  function chooser(title, options, fn) {
    const wrap = h("div", { class: "pn-sheet", role: "dialog", "aria-label": title });
    const box = h("div", {}, h("h2", {}, title), h("div", { class: "grid" }, ...options.map(([v, l]) => h("button", { type: "button", class: "pri", onclick: () => { wrap.remove(); fn(v); } }, l))),
      h("button", { type: "button", style: "width:100%;margin-top:10px", onclick: () => wrap.remove() }, t("cancel")));
    wrap.append(box); wrap.onclick = (e) => { if (e.target === wrap) wrap.remove(); };
    document.body.append(wrap);
  }
  function walkin() {
    const until = last && last.free_until;
    const opts = [[15, "15"], [30, "30"], [60, "60"]].filter(([m]) => !until || Date.now() / 1000 + m * 60 <= until + 60);
    if (!opts.length) return act("walkin", 15);
    chooser(`${t("walkin")} · ${t("minutes")}`, opts.map(([m, l]) => [m, `${I.n(Number(l))} ${t("minutes")}`]), (m) => act("walkin", m));
  }
  function extendSheet() { chooser(t("extend"), [[15, `+${I.n(15)}`], [30, `+${I.n(30)}`], [60, `+${I.n(60)}`]], (m) => act("extend", m)); }

  $("pn-issue").onclick = () => chooser(t("report_issue"), [["screen", t("screen")], ["video", t("video")], ["cleaning", "Cleaning"], ["temperature", "Temp"], ["furniture", "Furniture"], ["other", "Other"]],
    async (kind) => { try { await api("/api/issues", { method: "POST", body: { room_id: roomId, kind, note: "From door panel" } }); I.toast(t("issue_sent")); } catch (e) { I.toast(e.message, true); } });

  poll(); setInterval(poll, 2000);
})();
