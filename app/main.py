"""Chillycholla Cycling — FastAPI app: pages, Strava OAuth, and the data API."""
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import config, strava
from .database import get_db, init_db

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="Chillycholla Cycling")


class RevalidatingStatic(StaticFiles):
    """Serve static files with `Cache-Control: no-cache` so the browser always
    revalidates (cheap 304 via ETag when unchanged). Prevents stale CSS/JS from
    sticking around after an app update."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/static", RevalidatingStatic(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Unit conversions from Strava's SI units.
METERS_TO_MILES = 1 / 1609.344
METERS_TO_FEET = 3.280839895
SECONDS_TO_HOURS = 1 / 3600

PERIOD_WINDOWS = {"week": 7, "month": 30, "year": 365}
POWER_WINDOWS = {"all": None, "year": 365, "month": 30}


@app.on_event("startup")
def _startup() -> None:
    init_db()


# ---------------------------------------------------------------- pages -----
def _page(request: Request, template: str, active: str) -> HTMLResponse:
    return templates.TemplateResponse(
        template,
        {
            "request": request,
            "active": active,
            "connected": strava.is_connected(),
            "configured": config.strava_configured(),
            "app_url": config.APP_URL,
            "callback_domain": config.APP_URL.split("://")[-1],
        },
    )


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return _page(request, "dashboard.html", "dashboard")


@app.get("/heatmap", response_class=HTMLResponse)
def heatmap(request: Request):
    return _page(request, "heatmap.html", "heatmap")


@app.get("/journal", response_class=HTMLResponse)
def journal(request: Request):
    return _page(request, "journal.html", "journal")


@app.get("/settings", response_class=HTMLResponse)
def settings(request: Request):
    return _page(request, "settings.html", "settings")


# -------------------------------------------------------------- oauth -------
@app.get("/auth/login")
def auth_login():
    if not config.strava_configured():
        raise HTTPException(400, "Strava client credentials are not set in .env")
    return RedirectResponse(strava.authorize_url())


@app.get("/auth/callback")
def auth_callback(code: str | None = None, error: str | None = None):
    if error or not code:
        return RedirectResponse("/settings?auth=denied")
    try:
        strava.exchange_code(code)
    except httpx.HTTPError:
        return RedirectResponse("/settings?auth=failed")
    return RedirectResponse("/settings?auth=ok")


# --------------------------------------------------------------- api --------
@app.get("/api/status")
def api_status():
    with get_db() as db:
        count = db.execute("SELECT COUNT(*) AS c FROM activities").fetchone()["c"]
    return {
        "configured": config.strava_configured(),
        "connected": strava.is_connected(),
        "activity_count": count,
    }


@app.post("/api/sync")
def api_sync(full: bool = False):
    if not strava.is_connected():
        raise HTTPException(400, "Not connected to Strava")
    try:
        result = strava.sync_activities(full=full)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"Strava API error: {exc.response.status_code}")
    with get_db() as db:
        total = db.execute("SELECT COUNT(*) AS c FROM activities").fetchone()["c"]
    return {"synced": result["synced"], "total": total, "rate_limited": result["rate_limited"]}


def _sport_clause(sport: str) -> tuple[str, list]:
    """Build a WHERE fragment for the Road/Mountain/All toggle."""
    if sport == "Ride":
        return "AND sport_type = ?", ["Ride"]
    if sport == "MountainBikeRide":
        return "AND sport_type IN ({})".format(
            ",".join("?" * len(config.OFFROAD_SPORT_TYPES))
        ), list(config.OFFROAD_SPORT_TYPES)
    return "", []


@app.get("/api/stats")
def api_stats(period: str = "week", sport: str = "all"):
    days = PERIOD_WINDOWS.get(period, 7)
    clause, params = _sport_clause(sport)
    with get_db() as db:
        row = db.execute(
            f"""
            SELECT
                COALESCE(SUM(distance), 0)             AS distance,
                COALESCE(SUM(total_elevation_gain), 0) AS elevation,
                COALESCE(SUM(moving_time), 0)          AS moving_time,
                COUNT(*)                               AS rides
            FROM activities
            WHERE start_date >= datetime('now', ?) {clause}
            """,
            [f"-{days} days", *params],
        ).fetchone()
    return {
        "period": period,
        "miles": round(row["distance"] * METERS_TO_MILES, 2),
        "feet": round(row["elevation"] * METERS_TO_FEET, 0),
        "hours": round(row["moving_time"] * SECONDS_TO_HOURS, 1),
        "rides": row["rides"],
    }


@app.get("/api/trends")
def api_trends(sport: str = "all"):
    """Monthly mileage (cumulative) and elevation for the trailing 12 months."""
    clause, params = _sport_clause(sport)
    with get_db() as db:
        rows = db.execute(
            f"""
            SELECT strftime('%Y-%m', start_date) AS month,
                   COALESCE(SUM(distance), 0)             AS distance,
                   COALESCE(SUM(total_elevation_gain), 0) AS elevation
            FROM activities
            WHERE start_date >= datetime('now', '-12 months') {clause}
            GROUP BY month
            ORDER BY month
            """,
            params,
        ).fetchall()

    labels, monthly_miles, elevation = [], [], []
    cumulative = []
    running = 0.0
    for r in rows:
        miles = r["distance"] * METERS_TO_MILES
        running += miles
        labels.append(r["month"])
        monthly_miles.append(round(miles, 1))
        cumulative.append(round(running, 1))
        elevation.append(round(r["elevation"] * METERS_TO_FEET, 0))
    return {
        "labels": labels,
        "cumulative_miles": cumulative,
        "monthly_miles": monthly_miles,
        "elevation_feet": elevation,
    }


@app.get("/api/power")
def api_power(period: str = "all"):
    """Best wattage records + top power rides for a time window.

    Uses the power fields Strava returns on the activity list (average /
    weighted-average / max watts, kilojoules) — no extra per-ride calls.
    """
    days = POWER_WINDOWS.get(period, None)
    date_clause, params = "", []
    if days:
        date_clause = "AND start_date >= datetime('now', ?)"
        params = [f"-{days} days"]

    with get_db() as db:
        has_power = db.execute(
            f"SELECT COUNT(*) AS c FROM activities WHERE average_watts IS NOT NULL {date_clause}",
            params,
        ).fetchone()["c"]

        def record(col):
            row = db.execute(
                f"SELECT {col} AS v, name, start_date FROM activities "
                f"WHERE {col} IS NOT NULL {date_clause} ORDER BY {col} DESC LIMIT 1",
                params,
            ).fetchone()
            if not row or row["v"] is None:
                return None
            return {"value": round(row["v"]), "name": row["name"], "date": row["start_date"]}

        records = {
            "max_watts": record("max_watts"),
            "weighted_average_watts": record("weighted_average_watts"),
            "average_watts": record("average_watts"),
            "kilojoules": record("kilojoules"),
        }

        rows = db.execute(
            f"""
            SELECT activity_id, name, sport_type, start_date,
                   average_watts, weighted_average_watts, max_watts, kilojoules
            FROM activities
            WHERE COALESCE(weighted_average_watts, average_watts) IS NOT NULL {date_clause}
            ORDER BY COALESCE(weighted_average_watts, average_watts) DESC
            LIMIT 8
            """,
            params,
        ).fetchall()

    def _w(v):
        return round(v) if v is not None else None

    top = [
        {
            "activity_id": r["activity_id"],
            "name": r["name"],
            "sport_type": r["sport_type"],
            "is_offroad": r["sport_type"] in config.OFFROAD_SPORT_TYPES,
            "start_date": r["start_date"],
            "average_watts": _w(r["average_watts"]),
            "weighted_average_watts": _w(r["weighted_average_watts"]),
            "max_watts": _w(r["max_watts"]),
            "kilojoules": _w(r["kilojoules"]),
        }
        for r in rows
    ]
    return {"period": period, "has_power": has_power > 0, "records": records, "top_rides": top}


def _activity_dict(row) -> dict:
    return {
        "activity_id": row["activity_id"],
        "name": row["name"],
        "sport_type": row["sport_type"],
        "is_offroad": row["sport_type"] in config.OFFROAD_SPORT_TYPES,
        "miles": round(row["distance"] * METERS_TO_MILES, 2),
        "feet": round(row["total_elevation_gain"] * METERS_TO_FEET, 0),
        "hours": round(row["moving_time"] * SECONDS_TO_HOURS, 2),
        "start_date": row["start_date"],
        "summary_polyline": row["summary_polyline"],
        "has_note": bool(row["note_id"]),
    }


@app.get("/api/activities")
def api_activities():
    with get_db() as db:
        rows = db.execute(
            """
            SELECT a.*, j.note_id
            FROM activities a
            LEFT JOIN journal_notes j ON j.activity_id = a.activity_id
            ORDER BY a.start_date DESC
            """
        ).fetchall()
    return [_activity_dict(r) for r in rows]


@app.get("/api/activities/{activity_id}")
def api_activity(activity_id: int):
    with get_db() as db:
        row = db.execute(
            """
            SELECT a.*, j.note_id
            FROM activities a
            LEFT JOIN journal_notes j ON j.activity_id = a.activity_id
            WHERE a.activity_id = ?
            """,
            (activity_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Activity not found")
    return _activity_dict(row)


class JournalIn(BaseModel):
    ride_conditions_weather: str | None = None
    notes_markdown: str | None = None
    tire_pressure_front: float | None = None
    tire_pressure_rear: float | None = None
    suspension_settings: str | None = None


@app.get("/api/journal/{activity_id}")
def api_get_journal(activity_id: int):
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM journal_notes WHERE activity_id = ?", (activity_id,)
        ).fetchone()
    if not row:
        return {
            "activity_id": activity_id,
            "ride_conditions_weather": None,
            "notes_markdown": None,
            "tire_pressure_front": None,
            "tire_pressure_rear": None,
            "suspension_settings": None,
        }
    return dict(row)


@app.put("/api/journal/{activity_id}")
def api_put_journal(activity_id: int, body: JournalIn):
    with get_db() as db:
        exists = db.execute(
            "SELECT 1 FROM activities WHERE activity_id = ?", (activity_id,)
        ).fetchone()
        if not exists:
            raise HTTPException(404, "Activity not found")
        db.execute(
            """
            INSERT INTO journal_notes
                (activity_id, ride_conditions_weather, notes_markdown,
                 tire_pressure_front, tire_pressure_rear, suspension_settings, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(activity_id) DO UPDATE SET
                ride_conditions_weather=excluded.ride_conditions_weather,
                notes_markdown=excluded.notes_markdown,
                tire_pressure_front=excluded.tire_pressure_front,
                tire_pressure_rear=excluded.tire_pressure_rear,
                suspension_settings=excluded.suspension_settings,
                updated_at=CURRENT_TIMESTAMP
            """,
            (
                activity_id,
                body.ride_conditions_weather,
                body.notes_markdown,
                body.tire_pressure_front,
                body.tire_pressure_rear,
                body.suspension_settings,
            ),
        )
    return {"ok": True}
