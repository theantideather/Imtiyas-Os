"""Build the Imtiaz OS showcase.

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

TITLE = "Imtiaz OS"
DESC = "Imtiaz OS: meeting rooms, desks, door panels and Beacon units on phone, tablet, wall panel and desktop. On your own servers, in English and Arabic."

body = (SRC / "body.html").read_text()
css = (SRC / "showcase.css").read_text()
js = (SRC / "showcase.js").read_text()

head = f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="color-scheme" content="light dark">
<meta name="description" content="{DESC}">
<meta property="og:title" content="{TITLE}">
<meta property="og:description" content="{DESC}">
<meta property="og:image" content="media/desk-staff.webp">
<title>{TITLE}</title>"""

# Static site
if DIST.exists():
    shutil.rmtree(DIST)
(DIST / "media").mkdir(parents=True)
for f in (HERE / "media").iterdir():
    shutil.copy2(f, DIST / "media" / f.name)
shutil.copy2(SRC / "showcase.css", DIST / "showcase.css")
shutil.copy2(SRC / "showcase.js", DIST / "showcase.js")
shutil.copy2(ROOT / "imtiaz" / "static" / "icon.svg", DIST / "icon.svg")
(DIST / "index.html").write_text(f"""<!doctype html>
<html lang="en" dir="ltr">
<head>
{head}
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="media/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Imtiaz OS">
<link rel="stylesheet" href="showcase.css">
</head>
<body>
{body}
<script src="showcase.js" defer></script>
</body>
</html>
""")
(DIST / "_headers").write_text("""/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: same-origin
  Content-Security-Policy: default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'
/media/*
  Cache-Control: public, max-age=604800
""")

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
