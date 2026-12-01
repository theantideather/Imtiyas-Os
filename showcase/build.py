"""Build the Diwan showcase.

  python3 showcase/build.py
    dist/              static site for Netlify or any static host (also served by the app at /)
    artifact/index.html  single-file page with inline CSS and JS, media alongside
"""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
ROOT = HERE.parent
DIST = ROOT / "dist"
ART = HERE / "artifact"

TITLE = "Diwan"
DESC = "Diwan (ديوان): meeting rooms, desks and door panels on phone, tablet, wall panel, kiosk and desktop. On your own servers, in English and Arabic."

import re

SB = ('<div class="sb" aria-hidden="true"><span>9:41</span><span class="sb-i">'
      '<svg viewBox="0 0 18 12" fill="currentColor"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5.5" width="3" height="6.5" rx="1"/><rect x="10" y="3" width="3" height="9" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/></svg>'
      '<svg viewBox="0 0 16 12" fill="currentColor"><path d="M8 2.6c2.3 0 4.4.9 6 2.4l1.4-1.5A10.4 10.4 0 0 0 8 .5 10.4 10.4 0 0 0 .6 3.5L2 5a8.3 8.3 0 0 1 6-2.4zm0 3.7c1.3 0 2.5.5 3.4 1.3l1.4-1.5A7 7 0 0 0 8 4.2a7 7 0 0 0-4.8 1.9l1.4 1.5c.9-.8 2.1-1.3 3.4-1.3zM8 10l2-2.1a3 3 0 0 0-4 0z"/></svg>'
      '<svg viewBox="0 0 27 12" fill="none"><rect x=".5" y=".5" width="23" height="11" rx="3.5" stroke="currentColor" opacity=".4"/><rect x="2" y="2" width="17" height="8" rx="2" fill="currentColor"/><path d="M25 4v4c.8-.3 1.3-1.1 1.3-2S25.8 4.3 25 4z" fill="currentColor" opacity=".4"/></svg>'
      '</span></div>')


def iphone(html: str) -> str:
    """Give every phone screen a real iOS status bar and home indicator around the app."""
    return re.sub(r'<div class="phone"><div class="screen">(.*?)</div></div>',
                  lambda m: f'<div class="phone"><div class="screen">{SB}{m.group(1)}<div class="hi" aria-hidden="true"></div></div></div>',
                  html, flags=re.S)


body_en = iphone((SRC / "body.html").read_text())
body_ar = iphone((SRC / "body.ar.html").read_text())
body = (f'<div class="lang-root" id="lang-en" lang="en" dir="ltr">\n{body_en}\n</div>\n'
        f'<div class="lang-root" id="lang-ar" lang="ar" dir="rtl" hidden>\n{body_ar}\n</div>')
css = (SRC / "showcase.css").read_text()
js = (SRC / "showcase.js").read_text()

head = f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="color-scheme" content="light dark">
<meta name="description" content="{DESC}">
<meta property="og:title" content="{TITLE}">
<meta property="og:description" content="{DESC}">
<meta property="og:image" content="https://bookdiwan.netlify.app/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:type" content="website">
<meta property="og:url" content="https://bookdiwan.netlify.app/">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://bookdiwan.netlify.app/">
<link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png">
<link rel="manifest" href="/site.webmanifest">
<title>{TITLE}</title>"""

# Static site
if DIST.exists():
    shutil.rmtree(DIST)
(DIST / "media").mkdir(parents=True)
for f in (HERE / "media").iterdir():
    shutil.copy2(f, DIST / "media" / f.name)
shutil.copy2(SRC / "showcase.css", DIST / "showcase.css")
shutil.copy2(SRC / "showcase.js", DIST / "showcase.js")
shutil.copy2(ROOT / "diwan" / "static" / "icon.svg", DIST / "icon.svg")
(DIST / "index.html").write_text(f"""<!doctype html>
<html lang="en" dir="ltr">
<head>
{head}
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="media/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Diwan">
<link rel="stylesheet" href="showcase.css">
</head>
<body>
{body}
<script src="showcase.js" defer></script>
</body>
</html>
""")

# Hardware page: Diwan Delta door panel
hw_en = (SRC / "hardware.html").read_text()
hw_ar = (SRC / "hardware.ar.html").read_text()
hw_body = (f'<div class="lang-root" id="lang-en" lang="en" dir="ltr">\n{hw_en}\n</div>\n'
           f'<div class="lang-root" id="lang-ar" lang="ar" dir="rtl" hidden>\n{hw_ar}\n</div>')
HW_DESC = "Diwan Delta: the 10.1-inch door panel for Diwan. One PoE cable, light bars that show the room state from the corridor, a walnut or sage frame, Arabic first, on your own servers."
(DIST / "hardware.html").write_text(f"""<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="description" content="{HW_DESC}">
<meta property="og:title" content="Diwan Delta">
<meta property="og:description" content="{HW_DESC}">
<meta property="og:image" content="https://bookdiwan.netlify.app/og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://bookdiwan.netlify.app/hardware.html">
<link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png">
<title>Diwan Delta · door panel</title>
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="media/apple-touch-icon.png">
<link rel="stylesheet" href="showcase.css">
</head>
<body>
{hw_body}
<script src="showcase.js" defer></script>
</body>
</html>
""")

# Diwan Delta product site: dist/delta/ (English index.html, Arabic ar.html)
import subprocess, sys
DELTA = HERE / "delta"
subprocess.run([sys.executable, str(DELTA / "drawing.py")], check=True)
subprocess.run([sys.executable, str(DELTA / "make_ar.py")], check=True)
(DIST / "delta" / "vendor").mkdir(parents=True)
for f in ("delta.css", "delta.js", "boot.js", "drawing-en.svg", "drawing-ar.svg"):
    shutil.copy2(DELTA / f, DIST / "delta" / f)
for f in (DELTA / "vendor").iterdir():
    shutil.copy2(f, DIST / "delta" / "vendor" / f.name)
MARK = ('<svg viewBox="2 0 52 52" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M10 46V24c0-10 8-16 18-16s18 6 18 16v22"/><path d="M19 46V27c0-5 4-9 9-9s9 4 9 9v19"/><path d="M6 46h44"/></svg>')
for src, out, lang in (("index.src.html", "index.html", "en"), ("ar.src.html", "ar.html", "ar")):
    page = (DELTA / src).read_text()
    drawing = (DELTA / f"drawing-{lang}.svg").read_text()
    (DIST / "delta" / out).write_text(page.replace("<!--DRAWING-->", drawing).replace("<!--MARK-->", MARK))

# Launch files: 404, privacy, robots.txt, sitemap.xml, favicons, manifest, share image (made by launch_kit.py)
for f in (HERE / "site-extra").iterdir():
    shutil.copy2(f, DIST / f.name)

(DIST / "_headers").write_text("""/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: same-origin
  X-Frame-Options: DENY
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  Content-Security-Policy: default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'
/media/*
  Cache-Control: public, max-age=604800
""")

import base64
fonts = (HERE / "media" / "satoshi.css").read_text()
fonts = re.sub(r"url\('([a-z0-9-]+\.woff2)'\)", lambda m: "url('data:font/woff2;base64," + base64.b64encode((HERE / "media" / m.group(1)).read_bytes()).decode() + "')", fonts)
css = css.replace('@import url("media/satoshi.css");', fonts)

# Single-file artifact page (the publisher adds the document skeleton)
ART.mkdir(exist_ok=True)
(ART / "index.html").write_text(f"""<title>{TITLE}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
{css}
</style>
{body}
<script>
{js}
</script>
""")
print("built", DIST, "and", ART / "index.html")
