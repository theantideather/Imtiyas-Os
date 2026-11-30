"""Technical drawing of Diwan Delta, redrawn from the manufacturer's drawing (WA1058T).

  python3 showcase/delta/drawing.py   ->  showcase/delta/drawing-en.svg, drawing-ar.svg

All figures in millimetres, taken from the supplier drawing. 1 mm = K px.
The SVG is inlined into the page at build time, so it uses the page fonts.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = 2.4
W, H, D = 259.36, 178.36, 26.0          # overall
SW, SH, BZ = 217.4, 136.4, 20.98         # active screen, bezel
CHIN = 11.5                              # rear port housing depth
BODY = D - CHIN                          # slim body depth
INK, LINE, DIM, ACC, PAPER, FILL = "#141211", "#2e2a27", "#86692a", "#560F12", "#f9f6ef", "#ece6da"

T = {
    "en": dict(dir="ltr", title="Diwan Delta", sub="10.1-inch door panel  ·  technical drawing", unit="All dimensions in mm",
               src="Redrawn from the manufacturer's drawing", front="Front", top="Top", side="Side", back="Back", bottom="Bottom edge",
               camera="Camera", mic="Microphone", nfc="NFC 13.56 MHz", rfid="RFID 125 kHz", screen="Active area", bezel="Bezel",
               vesa="VESA 75 × 75 (M4)", power="Power", speaker="Speaker", ring="Light ring", housing="Port housing",
               ports=["DC in 12 V", "Micro USB (OTG)", "RJ45 · PoE", "Recovery", "USB · RS-232", "USB 3.0", "Audio 3.5 mm", "SD card", "SIM (4G option)"],
               back_ports=["SD", "Audio", "USB", "Serial", "LAN", "OTG", "DC"]),
    "ar": dict(dir="rtl", title="ديوان دلتا", sub="لوحة الباب ١٠٫١ بوصة  ·  رسم فني", unit="جميع الأبعاد بالمليمتر",
               src="أعيد رسمه من رسم الشركة المصنعة", front="الواجهة", top="الأعلى", side="الجانب", back="الخلف", bottom="الحافة السفلية",
               camera="الكاميرا", mic="الميكروفون", nfc="NFC ‏13.56 ميغاهرتز", rfid="RFID ‏125 كيلوهرتز", screen="مساحة العرض", bezel="الإطار",
               vesa="VESA 75 × 75 (M4)", power="التشغيل", speaker="سماعة", ring="الحلقة الضوئية", housing="حاضنة المنافذ",
               ports=["طاقة 12 فولت", "Micro USB (OTG)", "RJ45 · PoE", "استعادة", "USB · RS-232", "USB 3.0", "صوت 3.5 مم", "بطاقة SD", "شريحة SIM"],
               back_ports=["SD", "صوت", "USB", "تسلسلي", "LAN", "OTG", "DC"]),
}

PORTS = [  # x from centre (mm, seen from the front), kind, w, h (mm on the bottom face)
    (-82.4, "round", 6.4, 6.4), (-67.6, "rect", 8, 3), (-49.8, "rj", 16, 13), (-36.9, "dot", 1.6, 1.6),
    (-4.4, "usb", 13.5, 5.6), (13.8, "usb3", 13.5, 5.6), (31.4, "round", 6, 6), (54.5, "rect", 25, 2.4), (87, "rect", 15, 1.8),
]


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


class SVG:
    def __init__(self, lang):
        self.t, self.o, self.rtl = T[lang], [], lang == "ar"

    def add(self, s):
        self.o.append(s)

    def rect(self, x, y, w, h, r=0, fill="none", stroke=LINE, sw=1.6, extra=""):
        self.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(r)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')

    def line(self, x1, y1, x2, y2, c=DIM, sw=1, extra=""):
        self.add(f'<line x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" stroke="{c}" stroke-width="{sw}" {extra}/>')

    def circle(self, x, y, r, fill="none", stroke=LINE, sw=1.4):
        self.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def text(self, x, y, s, size=14, c=INK, anchor="mid", weight=500, rot=None, latin=False):
        """anchor is visual: left = text runs right from x."""
        rtl = self.rtl and not latin and any("\u0600" <= ch <= "\u06ff" for ch in s)
        a = {"mid": "middle", "left": "end" if rtl else "start", "right": "start" if rtl else "end"}[anchor]
        tr = f' transform="rotate({rot} {f(x)} {f(y)})"' if rot is not None else ""
        d = ' direction="rtl"' if rtl else ' direction="ltr"'
        self.add(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" fill="{c}" text-anchor="{a}" font-weight="{weight}"{d}{tr}>{s}</text>')

    def hdim(self, x1, x2, y, label, ext_from=None, above=True):
        if ext_from is not None:
            for x in (x1, x2):
                self.line(x, ext_from, x, y + (-6 if above else 6), c=DIM, sw=0.8, extra='stroke-dasharray="3 3"')
        self.line(x1, y, x2, y, extra='marker-start="url(#ar)" marker-end="url(#ar)"')
        self.text((x1 + x2) / 2, y - 7 if above else y + 17, label, 13, DIM, latin=True)

    def vdim(self, x, y1, y2, label, ext_from=None, right=True):
        if ext_from is not None:
            for y in (y1, y2):
                self.line(ext_from, y, x + (6 if right else -6), y, c=DIM, sw=0.8, extra='stroke-dasharray="3 3"')
        self.line(x, y1, x, y2, extra='marker-start="url(#ar)" marker-end="url(#ar)"')
        self.text(x + (16 if right else -9), (y1 + y2) / 2, label, 13, DIM, rot=-90, latin=True)

    def leader(self, x, y, tx, ty, label, anchor="left", c=ACC, size=14):
        self.circle(x, y, 3.2, fill=c, stroke="none")
        self.add(f'<polyline points="{f(x)},{f(y)} {f(tx)},{f(ty)} {f(tx + (34 if anchor == "left" else -34))},{f(ty)}" fill="none" stroke="{c}" stroke-width="1"/>')
        self.text(tx + (40 if anchor == "left" else -40), ty + 5, label, size, INK, anchor)

    def caption(self, x, y, s):
        self.text(x, y, s, 15, ACC, "left", 700)


def build(lang):
    s = SVG(lang)
    t = s.t
    fw, fh, sw_, sh_, bz = W * K, H * K, SW * K, SH * K, BZ * K
    VW, VH = 1720, 1070
    fx, fy = 190, 262                       # front view origin
    s.add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VW} {VH}" role="img" aria-label="{t["title"]}: {t["sub"]}" '
          f'font-family="Satoshi, \'Noto Sans Arabic\', system-ui, sans-serif" style="direction:ltr">')
    s.add('<defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
          f'<path d="M1 1 L9 5 L1 9" fill="none" stroke="{DIM}" stroke-width="1.4"/></marker>'
          '<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#141211" stroke-opacity=".05" stroke-width="1"/></pattern>'
          '<pattern id="holes" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3.5" cy="3.5" r="1.4" fill="#2b3a37" fill-opacity=".55"/></pattern></defs>')
    s.rect(0, 0, VW, VH, fill=PAPER, stroke="none")
    s.rect(0, 0, VW, VH, fill="url(#grid)", stroke="none")
    s.rect(14, 14, VW - 28, VH - 28, stroke=DIM, sw=1, extra='stroke-opacity=".6"')
    s.rect(20, 20, VW - 40, VH - 40, stroke=DIM, sw=0.6, extra='stroke-opacity=".35"')

    # ---------------- top view (looking down on the top edge)
    ty = 112
    s.caption(fx, ty - 42, t["top"])
    s.rect(fx, ty, fw, BODY * K, r=10, fill=FILL)
    s.rect(fx + 30, ty + BODY * K - 2, fw - 60, 6, r=3, fill=INK, stroke="none")    # glass edge
    s.line(fx + 8, ty + 5, fx + fw - 8, ty + 5, c=LINE, sw=0.8)
    mx = fx + fw / 2
    s.circle(mx, ty + BODY * K / 2, 2.6, fill=INK, stroke="none")
    s.hdim(fx, mx, ty - 14, "129.68", ext_from=ty)
    s.hdim(mx, fx + fw, ty - 14, "129.68", ext_from=ty)
    s.leader(mx, ty + BODY * K / 2, mx + 70, ty + BODY * K + 30, t["mic"])

    # ---------------- front view
    s.caption(fx, fy - 30, t["front"])
    # light ring: a thin coloured line just outside the outline
    s.rect(fx - 3, fy - 3, fw + 6, fh + 6, r=27, stroke="#0A786B", sw=2.4, extra='stroke-opacity=".9"')
    s.rect(fx, fy, fw, fh, r=24, fill="#1b1f1e", stroke=INK, sw=1.8)
    sx, sy = fx + bz * (fw - sw_) / (2 * bz), fy + (fh - sh_) / 2
    s.rect(sx, sy, sw_, sh_, r=2, fill="#dfe7e4", stroke="none")
    # a quiet hint of the Diwan door screen
    s.rect(sx + 26, sy + 30, sw_ * 0.34, 12, r=6, fill="#0A786B", stroke="none", extra='fill-opacity=".55"')
    s.rect(sx + 26, sy + 56, sw_ * 0.52, 28, r=6, fill="#13211f", stroke="none", extra='fill-opacity=".18"')
    s.rect(sx + 26, sy + 96, sw_ * 0.40, 10, r=5, fill="#13211f", stroke="none", extra='fill-opacity=".12"')
    s.rect(sx + 26, sy + sh_ - 66, sw_ * 0.30, 40, r=20, fill="#0A786B", stroke="none", extra='fill-opacity=".55"')
    s.line(sx, sy + sh_, sx + sw_, sy, c=DIM, sw=0.9, extra='stroke-dasharray="6 4" marker-start="url(#ar)" marker-end="url(#ar)"')
    s.text(sx + sw_ * 0.62, sy + sh_ * 0.42 - 8, "256.65 (10.1\")", 14, DIM, rot=-32.1, latin=True)
    cam = (fx + fw / 2, fy + bz / 2)
    s.circle(*cam, 4.2, fill="#0f1a24", stroke="#56606a", sw=1)
    nfc = (fx + fw / 2 - 82 * K, fy + fh - bz / 2)
    rfid = (fx + fw / 2 - 3 * K, fy + fh - bz / 2)
    for (x, y) in (nfc, rfid):
        for r in (8, 14, 20):
            s.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="none" stroke="#0A786B" stroke-width="1.2" stroke-opacity="{1.1 - r / 24:.2f}"/>')
    # dimensions on the front
    s.hdim(fx, fx + fw, fy - 58, "259.36", ext_from=fy)
    s.hdim(sx, sx + sw_, sy + 18, "217.4")
    s.vdim(fx + fw + 44, fy, fy + fh, "178.36", ext_from=fx + fw)
    s.vdim(sx + sw_ - 18, sy, sy + sh_, "136.4")
    s.hdim(sx + sw_, fx + fw, fy + fh * 0.8, "20.98", above=True)
    s.vdim(sx + 130, fy + fh - bz, fy + fh, "20.98", right=False)
    s.leader(*cam, cam[0] + 48, fy - 22, t["camera"])
    s.leader(*nfc, nfc[0] - 20, fy + fh + 44, t["nfc"])
    s.leader(*rfid, rfid[0] + 30, fy + fh + 44, t["rfid"])
    s.leader(fx - 3, fy + fh * 0.62, fx - 40, fy + fh * 0.72, t["ring"], anchor="right", c="#0A786B", size=13)

    # ---------------- bottom edge (ports), aligned under the front view
    by = fy + fh + 190
    s.caption(fx, by - 104, t["bottom"])
    s.rect(fx, by, fw, BODY * K, r=10, fill=FILL)
    s.rect(fx + fw * 0.08, by + BODY * K - 1, fw * 0.84, CHIN * K, r=8, fill=FILL)     # rear port housing
    s.rect(fx + 30, by - 4, fw - 60, 6, r=3, fill=INK, stroke="none")                 # glass edge
    py = by + BODY * K * 0.62
    for i, (px, kind, w, h) in enumerate(PORTS):
        cx = fx + fw / 2 + px * K
        if kind == "round":
            s.circle(cx, py, w * K / 2, fill="#0b0c0c", stroke=INK, sw=1)
        elif kind == "dot":
            s.circle(cx, py, 2.4, fill=INK, stroke="none")
        else:
            col = {"usb3": "#1f6fd1", "usb": "#cfd5d3"}.get(kind, "#0b0c0c")
            s.rect(cx - w * K / 2, py - h * K / 2, w * K, h * K, r=1.5, fill="#0b0c0c", stroke=INK, sw=1)
            if kind in ("usb", "usb3"):
                s.rect(cx - w * K / 2 + 4, py - 3, w * K - 8, 6, r=1, fill=col, stroke="none")
            if kind == "rj":
                s.rect(cx - 10, py - h * K / 2 + 3, 20, 7, fill="#2b3a37", stroke="none")
        up = i % 2 == 0
        ly = by - 30 - (i % 4 == 0) * 0 if up else by + BODY * K + CHIN * K + 34
        ly = (by - 34 - (24 if i in (2, 6) else 0)) if up else (by + BODY * K + CHIN * K + 34 + (24 if i in (3, 7) else 0))
        s.line(cx, py, cx, ly + (8 if up else -14), c=ACC, sw=1)
        s.circle(cx, py, 2.2, fill=ACC, stroke="none")
        s.text(cx, ly, t["ports"][i], 13, INK, "mid", 600)
    s.vdim(fx + fw + 44, by, by + BODY * K + CHIN * K, "26", ext_from=fx + fw)

    # ---------------- side view
    sdx = fx + fw + 110
    s.caption(sdx, fy - 30, t["side"])
    s.add(f'<path d="M{f(sdx)} {f(fy + 12)} q0 -12 12 -12 h{f(BODY * K - 18)} q8 0 8 10 v{f(fh - 20)} q0 10 -8 10 h{f(-(BODY * K - 18))} q-12 0 -12 -12 z" fill="{FILL}" stroke="{LINE}" stroke-width="1.6"/>')
    chy = fy + fh * 0.68
    s.rect(sdx + BODY * K - 4, chy, CHIN * K + 4, fy + fh - chy, r=6, fill=FILL)
    s.line(sdx + 3, fy + 18, sdx + 3, fy + fh - 18, c=INK, sw=3)                           # glass
    s.line(sdx + BODY * K, fy + 30, sdx + BODY * K, fy + 80, c=LINE, sw=3)                  # side button
    s.hdim(sdx, sdx + D * K, fy - 58, "26", ext_from=fy)
    s.hdim(sdx + BODY * K, sdx + D * K, fy + fh + 30, "11.5", ext_from=fy + fh, above=False)
    s.leader(sdx + BODY * K + CHIN * K, chy + 40, sdx + D * K + 30, fy + fh + 84, t["housing"], size=13)

    # ---------------- back view (mirrored)
    bx = sdx + D * K + 120
    bw, bh = fw * 0.88, fh * 0.88            # drawn at 88% so the sheet fits; dimensions are true
    k = bw / W
    s.caption(bx, fy - 48, t["back"] + "  ·  88%")
    s.rect(bx, fy, bw, bh, r=22, fill=FILL, stroke=INK, sw=1.8)
    s.rect(bx + 20, fy + 20, bw - 40, bh - 70, r=14, fill="none", stroke=LINE, sw=1)
    for side in (0, 1):                      # speaker grilles, top corners
        gx = bx + 28 if side == 0 else bx + bw - 28 - 66 * k
        s.rect(gx, fy + 28, 66 * k, 46 * k, r=6, fill="url(#holes)", stroke="none")
    vx, vy = bx + bw / 2, fy + 18 + 95 * k
    s.rect(vx - 52 * k, vy - 52 * k, 104 * k, 104 * k, r=6, fill="#dfe5e3", stroke=LINE, sw=1.2)
    for dx in (-37.5, 37.5):
        for dy in (-37.5, 37.5):
            s.circle(vx + dx * k, vy + dy * k, 4, fill="#fff", stroke=INK, sw=1.2)
    s.hdim(vx - 37.5 * k, vx + 37.5 * k, vy - 37.5 * k - 14, "75")
    s.vdim(vx + 37.5 * k + 16, vy - 37.5 * k, vy + 37.5 * k, "75")
    s.leader(vx - 37.5 * k, vy - 37.5 * k, vx - 10, fy - 16, t["vesa"], anchor="left", size=13)
    s.leader(bx + 28 + 33 * k, fy + 28 + 23 * k, bx + 70, fy - 16, t["speaker"], anchor="left", size=13)
    sy2 = fy + bh - 46
    s.rect(bx + 40, sy2, bw - 80, 26, r=6, fill="#dfe5e3", stroke=LINE, sw=1)
    xs = [0.12, 0.2, 0.28, 0.37, 0.66, 0.75, 0.84]
    for i, p in enumerate(xs):
        s.text(bx + 40 + (bw - 80) * p, sy2 + 18, t["back_ports"][i], 11.5, INK, "mid", 600)
    pwx, pwy = bx + 70, fy + bh - 70
    s.circle(pwx, pwy, 9, fill="#fff", stroke=INK, sw=1.4)
    s.add(f'<path d="M{f(pwx)} {f(pwy - 5)} v5 M{f(pwx - 4)} {f(pwy - 3)} a5 5 0 1 0 8 0" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    s.leader(pwx, pwy, pwx + 60, fy + bh + 76, t["power"], size=13)

    # ---------------- title block
    tx, tyb, tw, th = bx, by - 6, bw, 150
    s.rect(tx, tyb, tw, th, r=10, fill="#ffffff", stroke=INK, sw=1, extra='fill-opacity=".7"')
    s.line(tx, tyb + 92, tx + tw, tyb + 92, c=INK, sw=0.6, extra='stroke-opacity=".4"')
    s.line(tx + tw / 2, tyb + 92, tx + tw / 2, tyb + th, c=INK, sw=0.6, extra='stroke-opacity=".4"')
    edge = tx + 24 if not s.rtl else tx + tw - 24
    anc = "left" if not s.rtl else "right"
    s.text(edge, tyb + 44, t["title"], 30, INK, anc, 700)
    s.text(edge, tyb + 72, t["sub"], 14.5, "#4a5754", anc, 500)
    s.add(f'<path d="M{f(tx + tw - 64 if not s.rtl else tx + 24)} {f(tyb + 66)} v-20 a20 20 0 0 1 40 0 v20" fill="none" stroke="#560F12" stroke-width="3"/>')
    s.text(tx + tw * 0.25, tyb + 126, t["unit"], 13, "#4a5754", "mid")
    s.text(tx + tw * 0.75, tyb + 126, t["src"], 13, "#4a5754", "mid")
    s.add("</svg>")
    return "\n".join(s.o)


if __name__ == "__main__":
    for lang in ("en", "ar"):
        (HERE / f"drawing-{lang}.svg").write_text(build(lang))
    print("wrote drawing-en.svg, drawing-ar.svg")
