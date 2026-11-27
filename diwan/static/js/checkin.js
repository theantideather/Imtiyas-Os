(async function () {
  "use strict";
  await I.boot();
  const el = document.getElementById("ci");
  const msg = document.getElementById("ci-msg");
  try {
    const b = await I.api(`/api/checkin/${el.dataset.kind}/${el.dataset.rid}`, { method: "POST" });
    msg.textContent = `${I.t("checked_in_ok")} · ${I.range(b.start, b.end)}`;
    msg.style.color = "var(--green)";
  } catch (e) { msg.textContent = e.message; }
})();
