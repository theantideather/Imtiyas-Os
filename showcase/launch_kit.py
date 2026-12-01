"""Launch files for a Diwan website: robots.txt, sitemap.xml, a bilingual 404 page, a privacy page,
favicons in every size, a web manifest and a 1200 x 630 share image.

  python3 launch_kit.py OUT_DIR BASE_URL SITE_NAME ICON_SVG SHARE_SOURCE PAGE[,PAGE...]

Used by both Diwan sites (the platform showcase and the Diwan Delta site).
The privacy page states only what is true of these static pages: no cookies, no analytics, no forms.
"""
import json
import subprocess
import sys
import os
from pathlib import Path
from PIL import Image

out, base, name, icon, share, pages = Path(sys.argv[1]), sys.argv[2].rstrip("/"), sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5]), sys.argv[6].split(",")
out.mkdir(parents=True, exist_ok=True)

(out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n")
urls = "".join(f"  <url><loc>{base}/{p}</loc></url>\n" for p in pages + ["privacy.html"])
(out / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')

STYLE = """*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f1f1f1;color:#141211;
font:400 18px/1.5 "Satoshi","Noto Sans Arabic",-apple-system,"Segoe UI",sans-serif;padding:24px}
@font-face{font-family:Satoshi;src:url(/media/satoshi-500.woff2) format("woff2");font-weight:500}
@font-face{font-family:Satoshi;src:url(/media/satoshi-900.woff2) format("woff2");font-weight:900}
@font-face{font-family:"Noto Sans Arabic";src:url(/media/noto-sans-arabic-500.woff2) format("woff2")}
main{max-width:640px;width:100%}.mark{width:44px;height:44px;color:#560F12}h1{font-size:clamp(34px,6vw,54px);line-height:1.05;margin:18px 0 6px;font-weight:900;letter-spacing:-.02em}
p{color:#55625f;margin:0 0 6px}.ar{direction:rtl;text-align:right;margin-top:28px;padding-top:22px;border-top:1px solid #ddd}
.ar h1{letter-spacing:0;font-weight:700;font-size:clamp(28px,5vw,44px)}a.btn{display:inline-block;margin-top:18px;padding:12px 22px;border-radius:99px;background:#141211;color:#f7f3ea;text-decoration:none;font-weight:700}
h2{font-size:20px;margin:22px 0 4px}ul{padding-inline-start:20px;color:#55625f}"""
MARK = '<svg class="mark" viewBox="2 0 52 52" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 46V24c0-10 8-16 18-16s18 6 18 16v22"/><path d="M19 46V27c0-5 4-9 9-9s9 4 9 9v19"/><path d="M6 46h44"/></svg>'
HEAD = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/favicon-32.png" sizes="32x32"><link rel="icon" href="/media/icon.svg" type="image/svg+xml"><style>{STYLE}</style>'

(out / "404.html").write_text(HEAD + f"""<title>Page not found · {name}</title><meta name="robots" content="noindex"><meta name="description" content="This page does not exist on the {name} website."></head><body><main>
{MARK}<h1>This page is not here.</h1><p>The link may be old, or the address may have a typo.</p><a class="btn" href="/">Go to {name}</a>
<div class="ar" lang="ar"><h1>هذه الصفحة غير موجودة.</h1><p>قد يكون الرابط قديمًا أو في العنوان خطأ.</p><a class="btn" href="/">العودة إلى الصفحة الرئيسية</a></div>
</main></body></html>""")

(out / "privacy.html").write_text(HEAD + f"""<title>Privacy · {name}</title><meta name="description" content="What the {name} website does and does not collect."><link rel="canonical" href="{base}/privacy.html"></head><body><main>
{MARK}<h1>Privacy</h1><p>This website describes Diwan. It is a set of static pages.</p>
<h2>What this website does not do</h2><ul><li>It sets no cookies.</li><li>It runs no analytics or tracking scripts.</li><li>It has no forms and asks you for nothing.</li><li>It loads nothing from other websites: fonts, images and films are served from this site.</li></ul>
<h2>Hosting</h2><p>The site is hosted on Netlify, which keeps standard server logs (such as IP address and pages requested) to run the service.</p>
<h2>The Diwan application</h2><p>Diwan itself is installed on each customer's own servers. Booking data stays with the customer and is not sent to us or to this website.</p>
<div class="ar" lang="ar"><h1>الخصوصية</h1><p>يعرّف هذا الموقع بديوان، وهو صفحات ثابتة.</p>
<h2>ما لا يفعله هذا الموقع</h2><ul><li>لا يضع أي ملفات تعريف ارتباط.</li><li>لا يشغّل أي أدوات تحليل أو تتبّع.</li><li>لا يحتوي على نماذج ولا يطلب منك أي بيانات.</li><li>لا يحمّل شيئًا من مواقع أخرى: الخطوط والصور والأفلام من هذا الموقع.</li></ul>
<h2>الاستضافة</h2><p>الموقع مستضاف على Netlify التي تحتفظ بسجلات الخادم المعتادة (مثل عنوان IP والصفحات المطلوبة) لتشغيل الخدمة.</p>
<h2>تطبيق ديوان</h2><p>يُثبَّت ديوان على خوادم كل عميل. وتبقى بيانات الحجز لدى العميل ولا تُرسل إلينا ولا إلى هذا الموقع.</p></div>
<a class="btn" href="/">{name}</a></main></body></html>""")

# favicons from the SVG mark, drawn on a rounded tile
js = out / "_icons.cjs"
js.write_text("""const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage();
  const svg = require('fs').readFileSync(%s, 'utf8');
  for (const s of [32, 192, 512]) {
    await p.setViewportSize({ width: s, height: s });
    await p.setContent(`<html><body style="margin:0;background:transparent"><div style="width:${s}px;height:${s}px;border-radius:${s*0.22}px;background:#17211f;display:grid;place-items:center"><div style="width:${s*0.66}px;height:${s*0.66}px;color:#D0B26C">${svg.replace('<svg', '<svg width="100%%" height="100%%" style="color:#D0B26C"')}</div></div></body></html>`);
    await p.screenshot({ path: %s.replace('SIZE', s), omitBackground: true });
  }
  await b.close(); })();""" % (json.dumps(str(icon)), json.dumps(str(out / "favicon-SIZE.png"))))
subprocess.run(["node", str(js)], check=True, env={**os.environ, "NODE_PATH": subprocess.check_output(["npm", "root", "-g"]).decode().strip()})
js.unlink()
(out / "site.webmanifest").write_text(json.dumps({
    "name": name, "short_name": name, "start_url": "/", "display": "standalone", "background_color": "#f1f1f1", "theme_color": "#17211f",
    "icons": [{"src": "/favicon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/favicon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=1))

# share image, 1200 x 630 JPEG (the size and format every network reads)
im = Image.open(share).convert("RGB")
w, h = im.size; r = 1200 / 630
box = (0, (h - w / r) / 2, w, (h + w / r) / 2) if w / h < r else ((w - h * r) / 2, 0, (w + h * r) / 2, h)
im.crop(tuple(int(x) for x in box)).resize((1200, 630), Image.LANCZOS).save(out / "og.jpg", quality=84)
print("launch kit written to", out)
