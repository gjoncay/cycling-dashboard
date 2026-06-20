"""Strava OAuth + activity sync."""
import time

import httpx

from . import config
from .database import get_db

AUTH_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
ACTIVITIES_URL = "https://www.strava.com/api/v3/athlete/activities"


def authorize_url() -> str:
    """Where to send the browser to grant access."""
    params = httpx.QueryParams(
        {
            "client_id": config.STRAVA_CLIENT_ID,
            "redirect_uri": config.REDIRECT_URI,
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": config.STRAVA_SCOPE,
        }
    )
    return f"{AUTH_URL}?{params}"


def exchange_code(code: str) -> None:
    """Trade an authorization code for tokens and persist them."""
    resp = httpx.post(
        TOKEN_URL,
        data={
            "client_id": config.STRAVA_CLIENT_ID,
            "client_secret": config.STRAVA_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    resp.raise_for_status()
    _save_tokens(resp.json())


def _save_tokens(data: dict) -> None:
    with get_db() as db:
        db.execute("DELETE FROM strava_auth")
        db.execute(
            "INSERT INTO strava_auth (id, access_token, refresh_token, expires_at) "
            "VALUES (1, ?, ?, ?)",
            (data["access_token"], data["refresh_token"], data["expires_at"]),
        )


def get_auth() -> dict | None:
    with get_db() as db:
        row = db.execute(
            "SELECT access_token, refresh_token, expires_at FROM strava_auth WHERE id = 1"
        ).fetchone()
    return dict(row) if row else None


def is_connected() -> bool:
    return get_auth() is not None


def _valid_access_token() -> str:
    """Return a non-expired access token, refreshing if needed."""
    auth = get_auth()
    if not auth:
        raise RuntimeError("Not connected to Strava")
    # Refresh a minute early to avoid edge-of-expiry failures.
    if auth["expires_at"] - 60 > time.time():
        return auth["access_token"]

    resp = httpx.post(
        TOKEN_URL,
        data={
            "client_id": config.STRAVA_CLIENT_ID,
            "client_secret": config.STRAVA_CLIENT_SECRET,
            "refresh_token": auth["refresh_token"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    _save_tokens(data)
    return data["access_token"]


def latest_activity_epoch() -> int:
    """Unix time of the newest stored activity, for incremental sync."""
    with get_db() as db:
        row = db.execute(
            "SELECT MAX(strftime('%s', start_date)) AS latest FROM activities"
        ).fetchone()
    return int(row["latest"]) if row and row["latest"] else 0


def sync_activities(full: bool = False) -> dict:
    """Pull cycling activities from Strava into the DB.

    Only the paginated activity *list* endpoint is used (100/page, polyline
    included), so even thousands of rides cost only tens of requests — well
    under Strava's limits. If a 429 is hit anyway, stop cleanly and report
    what was saved; the next sync resumes from the newest stored ride.

    Returns {"synced": int, "rate_limited": bool}.
    """
    token = _valid_access_token()
    after = 0 if full else latest_activity_epoch()
    headers = {"Authorization": f"Bearer {token}"}
    page = 1
    upserted = 0
    rate_limited = False

    with httpx.Client(timeout=60) as client:
        while True:
            params = {"per_page": 100, "page": page}
            if after:
                params["after"] = after
            resp = client.get(ACTIVITIES_URL, headers=headers, params=params)
            if resp.status_code == 429:
                rate_limited = True
                break
            resp.raise_for_status()
            batch = resp.json()
            if not batch:
                break
            for act in batch:
                if act.get("sport_type") not in config.CYCLING_SPORT_TYPES:
                    continue
                upserted += _upsert_activity(act)
            page += 1

    return {"synced": upserted, "rate_limited": rate_limited}


def _upsert_activity(act: dict) -> int:
    polyline = (act.get("map") or {}).get("summary_polyline")
    with get_db() as db:
        db.execute(
            """
            INSERT INTO activities
                (activity_id, name, distance, moving_time, elapsed_time,
                 total_elevation_gain, sport_type, start_date, summary_polyline, gear_id,
                 average_watts, max_watts, weighted_average_watts, kilojoules, device_watts)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(activity_id) DO UPDATE SET
                name=excluded.name,
                distance=excluded.distance,
                moving_time=excluded.moving_time,
                elapsed_time=excluded.elapsed_time,
                total_elevation_gain=excluded.total_elevation_gain,
                sport_type=excluded.sport_type,
                start_date=excluded.start_date,
                summary_polyline=excluded.summary_polyline,
                gear_id=excluded.gear_id,
                average_watts=excluded.average_watts,
                max_watts=excluded.max_watts,
                weighted_average_watts=excluded.weighted_average_watts,
                kilojoules=excluded.kilojoules,
                device_watts=excluded.device_watts
            """,
            (
                act["id"],
                act.get("name", "Untitled ride"),
                act.get("distance", 0.0),
                act.get("moving_time", 0),
                act.get("elapsed_time", 0),
                act.get("total_elevation_gain", 0.0),
                act.get("sport_type", "Ride"),
                act.get("start_date_local", act.get("start_date")),
                polyline,
                act.get("gear_id"),
                act.get("average_watts"),
                act.get("max_watts"),
                act.get("weighted_average_watts"),
                act.get("kilojoules"),
                1 if act.get("device_watts") else 0,
            ),
        )
    return 1
