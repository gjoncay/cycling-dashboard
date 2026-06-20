# Project: Chillycholla Cycling

Self-hosted Strava cycling dashboard. FastAPI + SQLite backend, vanilla
JS/Leaflet/Chart.js frontend. Served tailnet-only at
`https://cycling.your-tailnet.ts.net`.

## Layout
- `app/main.py` — FastAPI: page routes, OAuth (`/auth/*`), data API (`/api/*`).
- `app/strava.py` — OAuth token exchange/refresh + activity sync (list endpoint only).
- `app/database.py` — SQLite schema (activities, journal_notes, strava_auth) + connection helper.
- `app/config.py` — env-driven config (Strava creds, APP_URL, DB_PATH, sport-type sets).
- `app/templates/` — Jinja2 (base + dashboard/heatmap/journal/settings).
- `app/static/` — css + js (dashboard charts, heatmap polylines, journal editor, polyline decoder).
- `tailscale/cycling.json` — serve config (proxies to 127.0.0.1:8000).

## Conventions
- Strava units are SI; convert in the API layer (meters→mi, meters→ft, sec→hr).
- Sync uses ONLY the paginated activity-list endpoint (polyline included) to stay
  under rate limits — never the per-activity detail endpoint.
- Road = `sport_type` "Ride"; Mountain/off-road = MountainBikeRide/GravelRide/etc
  (see `OFFROAD_SPORT_TYPES`). Heatmap: green = road, tan = trail.
- Never publish host ports — Tailscale is the only ingress. `.env` is gitignored.

## Remote access
Follow **@TAILSCALE_SIDECAR.md** for any change to how the app is exposed.
