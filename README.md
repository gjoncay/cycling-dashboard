# Chillycholla Cycling

A self-hosted dashboard for your Strava cycling data: high-density stats, a dark
route heatmap with glowing paths (green road / tan trail), and a per-ride
mechanical + qualitative journal. FastAPI + SQLite, served only over Tailscale at
`https://cycling.your-tailnet.ts.net`.

## One-time setup

### 1. Create a Strava API application
At <https://www.strava.com/settings/api>:

| Field | Value |
|---|---|
| Application Name | `Chillycholla Cycling` |
| Category | `Visualizer` |
| Website | `https://cycling.your-tailnet.ts.net` |
| **Authorization Callback Domain** | `cycling.your-tailnet.ts.net` (bare domain, no scheme/path) |

Click **Create** → copy the **Client ID** and **Client Secret**.

### 2. Configure secrets
```bash
cp .env.example .env
```
Edit `.env` and set `TS_AUTHKEY`, `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET`, and
`APP_URL` (your tailnet URL, e.g. `https://cycling.your-tailnet.ts.net`).

### 3. Launch
```bash
docker compose up -d --build
```
Pre-warm the Tailscale cert (~60–90s on first run), then verify:
```bash
curl -sI --max-time 120 https://cycling.your-tailnet.ts.net/ | grep -i '^HTTP'
```

### 4. Connect & sync
Open the URL → **Settings** → **Connect with Strava** → authorize. Then
**Sync rides**. The first full sync of even thousands of rides is only a few
dozen API requests (it reads the paginated activity list, which already carries
the map polyline), so it stays well under Strava's rate limits.

## Features
- **Dashboard** — Total mileage / vertical ascent / training hours, segmented by
  week / month / year, filtered All / Road / Mountain, plus cumulative-mileage
  and monthly-elevation trend charts.
- **Heatmap** — CARTO dark canvas; decoded Strava polylines drawn as glowing
  paths (pine green = road/paved, desert tan = mountain/trail). Click a route for
  ride stats and a link to its journal entry.
- **Journal** — ride list + dual-pane markdown editor (write / live preview),
  with weather/conditions and a mechanical log (tire PSI front/rear, suspension).
  Entries link 1:1 to the Strava activity ID with cascade delete.

## Stack
FastAPI · SQLite (stdlib `sqlite3`) · Jinja2 · vanilla JS · Leaflet · Chart.js ·
marked.js. Tailscale sidecar for ingress — see `TAILSCALE_SIDECAR.md`.
