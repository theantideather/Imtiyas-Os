/* Beacon simulator: presence count, voice commands and spoken replies, in English and Arabic. */
(async function () {
  "use strict";
  let roomId = Number(document.getElementById("bk").dataset.room);
  await I.boot();
  const { h, api, t } = I;
  const $ = (id) => document.getElementById(id);
  const unit = $("unit");
  let last = null, people = 0, hasLog = false;

  const B = {
    en: {
      nfc: "Tap badge", note: "Concept rendering. Transparent column, projected figure, sensors in the cap, check-in code in the base.",
      concept: "Concept hardware", presence: "People in the room", send: "Send", talk: "Talk to Beacon", conversation: "Conversation",
      presence_foot: "The sensor sends a head count, never an image. Someone arriving during check-in time checks the meeting in. Ten empty minutes end it.",
      empty: "Nothing said yet. Tap a suggestion above.", spec: "Hardware concept", placeholder: 'Try "Hey Diwan, book for 30 minutes"',
      presets: ["When is this room free?", "Book for 30 minutes", "Extend by 15 minutes", "We're done", "The screen is not working"],
      arrived: "Someone walked in. Meeting checked in.", left: "Room empty for ten minutes. Booking ended, room released.",
      welcome: "Welcome. You're checked in.", freed: "This room looks empty, so I've released it.",
      specs: [["Display", "Transparent column, projected figure"], ["Status light", "Base ring, six states"], ["Sensing", "Head count on the unit, no images"], ["Audio", "Microphone array, wake phrase on the unit"], ["Check-in", "QR code and badge tap"], ["Offline", "Keeps the last state, dims, says when"]],
      people: "people",
    },
    ar: {
      nfc: "مرّر البطاقة", note: "تصوّر مبدئي: عمود شفاف، وشخصية مُسقطة، وحساسات في الغطاء، ورمز تسجيل الحضور في القاعدة.",
      concept: "جهاز مبدئي", presence: "عدد الحاضرين في القاعة", send: "إرسال", talk: "تحدّث إلى بيكون", conversation: "المحادثة",
      presence_foot: "يرسل الحساس عدد الأشخاص فقط، ولا يرسل أي صورة. وصول أحد خلال وقت الحضور يسجّل الاجتماع، وعشر دقائق بلا أحد تنهيه.",
      empty: "لا شيء بعد. اختر أحد الاقتراحات.", spec: "مواصفات الجهاز", placeholder: "جرّب: «احجز ٣٠ دقيقة»",
      presets: ["متى تصبح القاعة متاحة؟", "احجز ٣٠ دقيقة", "مدّد ١٥ دقيقة", "انتهينا", "الشاشة لا تعمل"],
      arrived: "دخل أحدهم. تم تسجيل حضور الاجتماع.", left: "القاعة فارغة منذ عشر دقائق. أُنهي الحجز وأصبحت متاحة.",
      welcome: "أهلًا بكم. تم تسجيل حضوركم.", freed: "يبدو أن القاعة فارغة، لذا أتحتها للآخرين.",
      specs: [["العرض", "عمود شفاف مع شخصية مُسقطة"], ["ضوء الحالة", "حلقة في القاعدة، ست حالات"], ["الاستشعار", "عدّ الأشخاص داخل الجهاز، بلا صور"], ["الصوت", "مصفوفة ميكروفونات، وعبارة التنبيه داخل الجهاز"], ["الحضور", "رمز QR أو تمرير البطاقة"], ["دون اتصال", "يحتفظ بآخر حالة ويخفت ويذكر الوقت"]],
      people: "أشخاص",
    },
  };
  const b = (k) => (B[I.lang] || B.en)[k];
  const PERSON = '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="7.5" r="3.6"/><path d="M4.5 20c.7-4.3 3.6-6.6 7.5-6.6s6.8 2.3 7.5 6.6z"/></svg>';

  function chrome() {
    document.querySelectorAll("[data-b]").forEach((el) => { el.textContent = b(el.dataset.b); });
    $("vt").placeholder = b("placeholder");
    $("presets").innerHTML = "";
    b("presets").forEach((p) => $("presets").append(h("button", { class: "chip", type: "button", onclick: () => say(p) }, p)));
    $("spec").innerHTML = "";
    b("specs").forEach(([k, v]) => $("spec").append(h("div", { class: "cell" }, h("div", { class: "cell-main" }, k), h("span", { class: "cell-val" }, v))));
    document.querySelectorAll("#lang-seg button").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.l === I.lang)));
    drawPeople();
    if (last) render(last);
  }

  function drawPeople() {
    $("people").innerHTML = Array.from({ length: 8 }, (_, i) => PERSON.replace("<svg", `<svg class="${i < people ? "on" : ""}"`)).join("") +
      `<span class="t-foot num" style="margin-inline-start:8px;align-self:center">${I.n(people)} ${b("people")}</span>`;
    $("lens").classList.toggle("on", people > 0);
  }

  function render(d, stale) {
    last = d;
    unit.className = `unit st-${d.state}${stale ? " stale" : ""}${unit.classList.contains("speaking") ? " speaking" : ""}`;
    $("h-room").textContent = I.name(d.room);
    $("h-state").textContent = I.stateLabel(d.state);
    const tl = d.current ? `${t("until")} ${I.time(d.current.end)}` : d.next ? `${t("next")} ${I.time(d.next.start)}` : t("free_all_day");
    $("h-time").textContent = tl;
    $("bk-title").textContent = `${t("beacon")} · ${I.name(d.room)}`;
    $("now-dot").className = `dot st-${d.state}`;
    $("now-state").textContent = I.stateLabel(d.state);
    $("now-detail").textContent = d.current ? `${d.current.title || ""} · ${I.range(d.current.start, d.current.end)}` : tl;
    const qr = $("bk-qr"), target = `${location.origin}/c/room/${roomId}`;
    if (qr.dataset.src !== target) { qr.src = `/api/qr.svg?data=${encodeURIComponent(target)}`; qr.dataset.src = target; }
  }

  async function poll() { try { render(await api(`/api/panel/${roomId}`)); } catch (e) { if (last) render(last, true); } }

  function log(who, text) {
    const g = $("log");
    if (!hasLog) { g.innerHTML = ""; hasLog = true; }
    g.append(h("div", { class: "msg " + who }, text));
    g.scrollTop = g.scrollHeight;
  }

  function speak(text) {
    const bb = $("bubble"); bb.textContent = text; bb.hidden = false;
    unit.classList.add("speaking");
    clearTimeout(bb._h); bb._h = setTimeout(() => { bb.hidden = true; unit.classList.remove("speaking"); }, Math.max(2400, text.length * 65));
    try {
      if ("speechSynthesis" in window) { const u = new SpeechSynthesisUtterance(text); u.lang = I.lang === "ar" ? "ar-SA" : "en-GB"; speechSynthesis.cancel(); speechSynthesis.speak(u); }
    } catch (e) { /* no audio */ }
  }

  async function say(text) {
    if (!text.trim()) return;
    log("me", text);
    unit.classList.add("listening");
    try {
      const d = await api(`/api/beacon/${roomId}/voice`, { method: "POST", body: { text: text.replace(/^(hey|ok)\s+diwan[,\s]*/i, ""), lang: I.lang } });
      render(d); log("bk", d.say); speak(d.say);
    } catch (e) { log("sys", e.message); }
    unit.classList.remove("listening");
  }

  async function setPeople(n) {
    people = Math.max(0, Math.min(8, n)); drawPeople();
    try {
      const d = await api(`/api/beacon/${roomId}/presence`, { method: "POST", body: { count: people } });
      render(d);
      if (d.did === "auto_checkin") { log("sys", b("arrived")); speak(b("welcome")); }
      if (d.did === "auto_end_empty") { log("sys", b("left")); speak(b("freed")); }
    } catch (err) { I.toast(err.message, true); }
  }

  $("pc-plus").onclick = () => setPeople(people + 1);
  $("pc-minus").onclick = () => setPeople(people - 1);
  $("send").onclick = () => { say($("vt").value); $("vt").value = ""; };
  $("vt").addEventListener("keydown", (e) => { if (e.key === "Enter") $("send").click(); });
  document.querySelectorAll("#lang-seg button").forEach((x) => { x.onclick = () => { I.setLang(x.dataset.l); chrome(); I.wireChrome(); }; });

  // room switcher
  for (const f of I.meta.floors) {
    const live = await api(`/api/floors/${f.id}/live`);
    const og = h("optgroup", { label: I.name(f) });
    live.rooms.forEach((r) => og.append(h("option", { value: r.id, selected: r.id === roomId }, I.name(r))));
    $("room-pick").append(og);
  }
  $("room-pick").onchange = (e) => { roomId = Number(e.target.value); history.replaceState(null, "", `/beacon/${roomId}`); people = 0; drawPeople(); poll(); };

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    $("mic").onclick = () => {
      const r = new SR(); r.lang = I.lang === "ar" ? "ar-SA" : "en-IN"; r.interimResults = false;
      $("mic").classList.add("live"); unit.classList.add("listening");
      r.onresult = (e) => say(e.results[0][0].transcript);
      r.onend = () => { $("mic").classList.remove("live"); unit.classList.remove("listening"); };
      r.start();
    };
  } else { $("mic").disabled = true; $("mic").title = "Speech recognition is not available in this browser"; }

  chrome();
  poll(); setInterval(poll, 2000);
})();
