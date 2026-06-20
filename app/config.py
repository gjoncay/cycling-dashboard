"""Runtime configuration, read from environment variables."""
import os

# Base public URL the app is served at (used to build the Strava OAuth redirect).
# Defaults to the Tailscale node URL; override with APP_URL for local testing.
APP_URL = os.environ.get("APP_URL", "https://cycling.your-tailnet.ts.net").rstrip("/")

STRAVA_CLIENT_ID = os.environ.get("STRAVA_CLIENT_ID", "").strip()
STRAVA_CLIENT_SECRET = os.environ.get("STRAVA_CLIENT_SECRET", "").strip()

# Where the OAuth dance returns to. Must live under the Authorization Callback
# Domain configured in the Strava API application settings.
REDIRECT_URI = f"{APP_URL}/auth/callback"

# Scope needed to read all activities, including private ones.
STRAVA_SCOPE = "read,activity:read_all"

DB_PATH = os.environ.get("DB_PATH", "/data/cycling.db")

# Cycling sport_types we ingest from Strava. Stored raw; the dashboard toggles
# Road (Ride) vs Mountain (MountainBikeRide) per the brief, while "All" shows
# every cycling activity below.
CYCLING_SPORT_TYPES = {
    "Ride",
    "MountainBikeRide",
    "GravelRide",
    "VirtualRide",
    "EBikeRide",
    "EMountainBikeRide",
}

# Off-road classification drives the glowing trail color on the heatmap.
OFFROAD_SPORT_TYPES = {"MountainBikeRide", "GravelRide", "EMountainBikeRide"}


def strava_configured() -> bool:
    return bool(STRAVA_CLIENT_ID and STRAVA_CLIENT_SECRET)
