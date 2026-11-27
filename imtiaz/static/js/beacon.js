/* Beacon simulator: presence count, voice commands, speech replies. */
(async function () {
  "use strict";
  const roomId = Number(document.getElementById("bk").dataset.room);
  await I.boot();
  const { h, api, t } = I;
  const $ = (id) => document.getElementById(id);
  const unit = $("unit");
  let last = null, firstLog = true;

  function render(d, stale) {
    last = d;
    unit.className = `unit st-${d.state}${stale ? " stale" : ""}`;
    $("h-room").textContent = I.name(d.room);
    $("h-state").textContent = I.stateLabel(d.state);
    $("h-time").textContent = d.current ? `${t("until")} ${I.time(d.current.end)}` : d.next ? `${t("next")} ${I.time(d.next.start)}` : t("free_all_day");
    $("bk-title").textContent = `Beacon · ${I.name(d.room)}`;
    const qr = $("bk-qr"), target = `${location.origin}/c/room/${roomId}`;
    if (qr.dataset.src !== target) { qr.src = `/api/qr.svg?data=${encodeURIComponent(target)}`; qr.dataset.src = target; }
  }

  async function poll() { try { render(await api(`/api/panel/${roomId}`)); } catch (e) { if (last) render(last, true); } }

  function log(who, text) {
    const g = $("log");
    if (firstLog) { g.innerHTML = ""; firstLog = false; }
    g.prepend(h("div", { class: "cell" }, h("span", { class: who === "me" ? "badge" : "badge tint" }, who === "me" ? "You" : "Beacon"), h("div", { class: "cell-main " + (who === "me" ? "log-me" : "log-bk") }, text)));
  }

  function speak(text) {
    const b = $("bubble"); b.textContent = text; b.hidden = false;
    unit.classList.add("speaking");
    clearTimeout(b._h); b._h = setTimeout(() => { b.hidden = true; unit.classList.remove("speaking"); }, Math.max(2200, text.length * 60));
    try {
      if ("speechSynthesis" in window) { const u = new SpeechSynthesisUtterance(text); u.lang = I.lang === "ar" ? "ar-SA" : "en-GB"; u.rate = 1.02; speechSynthesis.cancel(); speechSynthesis.speak(u); }
    } catch (e) { /* no audio */ }
  }

  async function say(text) {
    if (!text.trim()) return;
    log("me", text);
    unit.classList.add("listening");
    try {
      const d = await api(`/api/beacon/${roomId}/voice`, { method: "POST", body: { text: text.replace(/^(hey|ok)\s+imtiaz[,\s]*/i, "") } });
      render(d); log("bk", d.say); speak(d.say);
    } catch (e) { log("bk", e.message); }
    unit.classList.remove("listening");
  }

  const presets = ["Hey Imtiaz, when is this room free?", "Book for 30 minutes", "Extend by 15 minutes", "We're done", "The screen is not working"];
  presets.forEach((p) => $("presets").append(h("button", { class: "chip", type: "button", onclick: () => say(p) }, p)));
  $("send").onclick = () => { say($("vt").value); $("vt").value = ""; };
  $("vt").addEventListener("keydown", (e) => { if (e.key === "Enter") $("send").click(); });

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    $("mic").onclick = () => {
      const r = new SR(); r.lang = I.lang === "ar" ? "ar-SA" : "en-IN"; r.interimResults = false;
      unit.classList.add("listening");
      r.onresult = (e) => say(e.results[0][0].transcript);
      r.onend = () => unit.classList.remove("listening");
      r.start();
    };
  } else { $("mic").disabled = true; $("mic").title = "Speech recognition is not available in this browser"; }

  let pt;
  $("pc").oninput = (e) => {
    const n = Number(e.target.value);
    $("pc-v").textContent = I.n(n);
    document.querySelector(".cam").classList.toggle("on", n > 0);
    clearTimeout(pt);
    pt = setTimeout(async () => {
      try {
        const d = await api(`/api/beacon/${roomId}/presence`, { method: "POST", body: { count: n } });
        render(d);
        if (d.did === "auto_checkin") { log("bk", "Someone is here. Checked the meeting in."); speak("Welcome. I have checked you in."); }
        if (d.did === "auto_end_empty") { log("bk", "The room has been empty for ten minutes. Meeting ended, room freed."); speak("This room looks empty, so I have freed it."); }
      } catch (err) { I.toast(err.message, true); }
    }, 250);
  };

  poll(); setInterval(poll, 2000);
})();
