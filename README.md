# Diwan

Workplace booking for meeting rooms, desks and door panels, on your own servers in Oman, in English and Arabic. Rebuilt from the Majlis product page, with more features, an Apple-style interface and the Diwan palette: main green #0A786B, pale sage #EEF1F0, teal #187373, gold #D0B26C and maroon #560F12, the same as Diwan for iPhone.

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
| `/console` | Admin console |
| `/guide` | Product guide |
| `/api/docs` | API reference |

## Showcase site

`python3 showcase/build.py` builds `dist/`, a static site with the device showcase, screenshots and videos. It deploys to Netlify as is: import this repo in Netlify and it reads `netlify.toml` (build `python3 showcase/build.py`, publish `dist`). Any static host works too. The app serves the same page at `/` and adds links into the live app. Tested at iPad Pro 13-inch (1032 x 1376 and 1376 x 1032), phone and desktop widths.

## Stack

Python 3.11+, FastAPI, SQLite (standard library), Jinja templates, plain JavaScript with no build step. System fonts only, nothing loaded from outside. Strict CSP, no inline scripts.

```
diwan/
  main.py        API, pages, auto-release scheduler
  db.py          schema, triggers, hash-chained audit log, demo seed
  templates/     one template per screen
  static/css     ios.css (design system), panel.css, home.css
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
- Reports: utilisation, no-shows, room fit, weekday by hour heatmap, a right-sizing suggestion, CSV export
- Printable QR stickers for every room and desk
- Audit log verified as a hash chain in the console
- Arabic or Western numerals per person, light and dark mode

## Not built yet

OpenID Connect sign-in (the demo uses persona switching), PostgreSQL, offline installer bundle, SIEM forwarding. These are marked "Planned" on the product page.

## Running Diwan in production

| Setting | What it does |
| --- | --- |
| `DIWAN_DEMO=0` | Production mode: every API call needs a signed-in session; the persona picker is off. The default (`1`) is the demo. |
| `DIWAN_DOCS=1` | Serve the API reference at `/api/docs`. On in demo mode, off in production unless set. |
| `DIWAN_PANEL_TOKEN=...` | Door panels must send this token (`X-Panel-Token`). Give each panel its setup link once: `/panel/<room>#token=...`. |
| `DIWAN_RATE_LIMITS=0` | Turns rate limiting off. Only for load tests. |
| `DIWAN_LOG_LEVEL=INFO` | Log level. Every API request is logged with a request ID that also appears in error replies. |

**Limits built in:** sign-in 10 a minute, writes 60 a minute, exports 6 a minute and reads 600 a minute per address; door panels 30 actions and 120 reads a minute per room. Request bodies are capped at 64 KB. Over a limit, the reply is `429` with `Retry-After`.

**Double submits:** a repeated booking, visitor or issue request within 10 seconds (or with the same `Idempotency-Key`) returns the first result instead of creating a second record.

**Uptime monitoring:** point the monitor at `/api/health`. It answers `200` when the database responds and `503` when it does not.

**Backups:** run `python3 scripts/backup.py backup /path/to/backups` daily from cron, and `python3 scripts/backup.py drill /path/to/backups` monthly. The drill restores the backup into a scratch copy and compares every table, so it proves the backup can actually be restored.

**Tests:** `python3 -m pytest tests` covers rate limits, size limits, double submits, pagination, error replies, sign-in in production mode, object-level access, admin-only routes, a real 20-user concurrent booking race, and a full backup and restore.
