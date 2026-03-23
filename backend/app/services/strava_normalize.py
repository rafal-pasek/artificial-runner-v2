from datetime import datetime

from app.models.schemas import NormalizedActivity


def normalize_activity(raw: dict) -> NormalizedActivity:
    avg_speed = raw.get("average_speed", 0)
    avg_pace = (1000 / avg_speed) if avg_speed and avg_speed > 0 else None

    return NormalizedActivity(
        strava_id=str(raw["id"]),
        type=raw.get("sport_type") or raw.get("type", "Run"),
        name=raw.get("name", "Activity"),
        distance_m=raw.get("distance", 0),
        moving_time_sec=raw.get("moving_time", 0),
        elapsed_time_sec=raw.get("elapsed_time", 0),
        total_elevation_m=raw.get("total_elevation_gain", 0),
        start_date=datetime.fromisoformat(raw["start_date"].replace("Z", "+00:00")),
        avg_heart_rate=raw.get("average_heartrate"),
        max_heart_rate=raw.get("max_heartrate"),
        avg_cadence=raw.get("average_cadence"),
        avg_pace_sek_km=avg_pace,
        suffer_score=raw.get("suffer_score"),
        raw_json=raw,
    )
