from fastapi import APIRouter, Depends, HTTPException
import asyncpg

from app.deps import get_current_user, get_db_pool
from app.models.schemas import Profile, ProfileUpdate, Activity
from app.db.queries.profiles import get_profile, update_profile
from app.db.queries.activities import get_activities

router = APIRouter()


def _snake_key(key: str) -> str:
    """Convert camelCase to snake_case."""
    import re
    return re.sub(r"(?<!^)(?=[A-Z])", "_", key).lower()


def _row_to_profile(row: dict) -> dict:
    return Profile(
        id=str(row["id"]),
        name=row.get("name"),
        profile_pic_url=row.get("profile_pic_url"),
        goal_race=row.get("goal_race"),
        goal_race_date=row.get("goal_race_date"),
        weekly_availability=row.get("weekly_availability", 5),
        discipline=row.get("discipline", "road"),
        preferred_terrain=row.get("preferred_terrain"),
        elevation_comfort=row.get("elevation_comfort"),
        height_cm=row.get("height_cm"),
        weight_kg=row.get("weight_kg"),
        date_of_birth=row.get("date_of_birth"),
        gender=row.get("gender"),
        vo2max=row.get("vo2max"),
        resting_heart_rate=row.get("resting_heart_rate"),
        max_heart_rate=row.get("max_heart_rate"),
        running_experience=row.get("running_experience"),
        preferred_units=row.get("preferred_units", "metric"),
        weekly_mileage=row.get("weekly_mileage"),
        longest_recent_run=row.get("longest_recent_run"),
        rest_days=row.get("rest_days", []),
        goal_time=row.get("goal_time"),
        secondary_goal=row.get("secondary_goal"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    ).model_dump(by_alias=True)


def _row_to_activity(row: dict) -> dict:
    return Activity(
        id=str(row["id"]),
        strava_id=row["strava_id"],
        user_id=str(row["user_id"]),
        type=row["type"],
        name=row["name"],
        distance_m=row["distance_m"],
        moving_time_sec=row["moving_time_sec"],
        elapsed_time_sec=row["elapsed_time_sec"],
        total_elevation_m=row.get("total_elevation_m", 0),
        start_date=row["start_date"],
        avg_heart_rate=row.get("avg_heart_rate"),
        max_heart_rate=row.get("max_heart_rate"),
        avg_cadence=row.get("avg_cadence"),
        avg_pace_sek_km=row.get("avg_pace_sek_km"),
        suffer_score=row.get("suffer_score"),
        raw_json=row.get("raw_json", {}),
        created_at=row.get("created_at"),
    ).model_dump(by_alias=True)


@router.get("/profile")
async def get_athlete_profile(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    row = await get_profile(pool, user_id)
    if not row:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _row_to_profile(row)


@router.patch("/profile")
async def patch_athlete_profile(
    body: ProfileUpdate,
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    # Convert to snake_case dict, dropping None values
    data = {}
    for field_name, value in body.model_dump(exclude_none=True).items():
        data[field_name] = value

    row = await update_profile(pool, user_id, data)
    if not row:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _row_to_profile(row)


@router.get("/activities")
async def get_athlete_activities(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    rows = await get_activities(pool, user_id)
    return [_row_to_activity(r) for r in rows]
