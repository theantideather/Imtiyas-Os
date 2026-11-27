(async function () {
  "use strict";
  await I.boot();
  const { h, t, api, icon } = I;
  const root = document.getElementById("pick");
  const mode = root.dataset.mode;
  root.append(h("div", { class: "page-head" }, h("h1", { class: "t-large" }, t(mode)),
    h("div", { class: "t-foot" }, mode === "panel" ? "Choose a room. On a real tablet, the kiosk browser opens straight to its room." : "Concept holographic door unit. Choose a room to simulate.")));
  for (const f of I.meta.floors) {
    const live = await api(`/api/floors/${f.id}/live`);
    const b = I.meta.buildings.find((x) => x.id === f.building_id);
    root.append(h("div", { class: "group-title" }, `${I.name(b)} · ${I.name(f)}`));
    const g = h("div", { class: "group" });
    live.rooms.forEach((r) => g.append(h("a", { class: "cell has-icon", href: `/${mode}/${r.id}` },
      h("span", { class: "icon-tile", style: `background:var(--s-${r.state})`, html: icon(mode === "panel" ? "tablet" : "holo") }),
      h("div", { class: "cell-main" }, h("div", { class: "t-head" }, I.name(r)), h("div", { class: "cell-sub" }, `${I.stateLabel(r.state)} · ${I.n(r.capacity)} ${t("seats")} · ${r.panel_lang === "ar" ? "العربية" : "English"}`)),
      h("span", { html: icon("chev", "chev") }))));
    root.append(g);
  }
})();
