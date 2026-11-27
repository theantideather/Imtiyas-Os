# Imtiaz OS

Workplace booking for meeting rooms, desks, door panels and Beacon units, on your own server, in English and Arabic. Rebuilt from the Majlis product page, with more features, an Apple-style interface and the Royal Army of Oman palette with royal maroon and gold.

## Run it

```bash
pip install -r requirements.txt
./run.sh            # http://localhost:8000
./run.sh --reset    # wipe and reseed the demo data
python3 -m pytest -q tests
```

The demo database seeds itself on first start (3 floors, 19 rooms, 72 desks, 10 people, two weeks of history). Switch persona (staff, manager, admin) from the avatar at the top right.

| URL | What |
|---|---|
| `/` | Showcase: every device, panel states, demo videos (built from `showcase/`) |
| `/app` | Staff app: home, rooms, desks, people, bookings, visitors |
| `/panel`, `/panel/<room>` | Door panel for a 10-inch landscape tablet |
| `/beacon`, `/beacon/<room>` | Beacon holographic door unit (concept) simulator |
| `/console` | Admin console |
| `/guide` | Product guide |
| `/api/docs` | API reference |

## Showcase site

`python3 showcase/build.py` builds `dist/`, a static site with the device showcase, screenshots and videos. It deploys to Netlify as is: import this repo in Netlify and it reads `netlify.toml` (build `python3 showcase/build.py`, publish `dist`). Any static host works too. The app serves the same page at `/` and adds links into the live app. Tested at iPad Pro 13-inch (1032 x 1376 and 1376 x 1032), phone and desktop widths.

## Stack

Python 3.11+, FastAPI, SQLite (standard library), Jinja templates, plain JavaScript with no build step. System fonts only, nothing loaded from outside. Strict CSP, no inline scripts.

```
imtiaz/
  main.py        API, pages, auto-release scheduler, Beacon presence and voice
  db.py          schema, triggers, hash-chained audit log, demo seed
  templates/     one template per screen
  static/css     ios.css (design system), panel.css, beacon.css, home.css
  static/js      core.js (i18n, API, sheets), plan.js (floor plan), one file per app
  static/video   demo recordings (MP4)
tests/           API and rule tests
```

## Beyond Majlis

- Quick book: the smallest free room, starting now, in one tap
- Recurring bookings (daily or weekly), favourite rooms, catering and AV requests
- Find a colleague: who is at which desk, who is in a meeting
- Visitor invites with a reception code
- Report a problem from the app, the door panel or by voice
- Beacon: presence check-in, auto-end of empty meetings, voice commands, status light ring
- Reports: utilisation, no-shows, room fit, weekday by hour heatmap, a right-sizing suggestion, CSV export
- Printable QR stickers for every room and desk
- Audit log verified as a hash chain in the console
- Arabic or Western numerals per person, light and dark mode

## Not built yet

OpenID Connect sign-in (the demo uses persona switching), PostgreSQL, offline installer bundle, SIEM forwarding, Beacon hardware. These are marked "Planned" on the product page.
