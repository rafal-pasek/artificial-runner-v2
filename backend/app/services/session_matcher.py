from datetime import date

import asyncpg

from app.db.queries.plans import get_sessions_for_day, update_session_status

# Strava type -> compatible session types
COMPATIBLE_SESSIONS: dict[str, list[str]] = {
    "Run": ["easy", "tempo", "long", "intervals", "hill_repeats", "vertical", "technical", "back_to_back_long"],
    "Walk": ["easy"],
    "Ride": ["cross"],
    "VirtualRide": ["cross"],
    "Swim": ["cross"],
}


def score_candidate(activity_km: float, activity_min: float, session: dict) -> float:
    if session.get("distance_km") is not None:
        return 1 / (1 + abs(activity_km - session["distance_km"]))
    if session.get("duration_min") is not None:
        return 1 / (1 + abs(activity_min - session["duration_min"]))
    return 0


async def match_and_complete_session(
    pool: asyncpg.Pool,
    user_id: str,
    activity: dict,
) -> None:
    """Try to auto-complete a planned session based on a synced activity."""
    activity_date = activity["start_date"]
    if hasattr(activity_date, "date"):
        activity_date = activity_date.date()
    elif isinstance(activity_date, str):
        activity_date = date.fromisoformat(activity_date[:10])

    sessions = await get_sessions_for_day(pool, user_id, activity_date)

    # Filter to planned sessions with compatible types
    activity_type = activity.get("type", "Run")
    compatible = COMPATIBLE_SESSIONS.get(activity_type, ["cross"])

    candidates = [
        s for s in sessions
        if s["status"] == "planned" and s["session_type"] in compatible
    ]

    if not candidates:
        return

    activity_km = activity.get("distance_m", 0) / 1000
    activity_min = activity.get("moving_time_sec", 0) / 60

    best = max(candidates, key=lambda s: score_candidate(activity_km, activity_min, s))
    await update_session_status(pool, best["id"], "completed", activity.get("id"))
