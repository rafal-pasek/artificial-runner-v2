import asyncpg

from app.services.strava_client import ensure_fresh_token, fetch_activities
from app.services.strava_normalize import normalize_activity
from app.db.queries.activities import upsert_activity, get_latest_activity_date
from app.services.session_matcher import match_and_complete_session


async def sync_activities(pool: asyncpg.Pool, user_id: str) -> int:
    """Full sync: paginate Strava, normalize, upsert, match sessions.
    Returns the number of activities synced.
    """
    access_token = await ensure_fresh_token(user_id)

    # Determine the 'after' timestamp
    latest = await get_latest_activity_date(pool, user_id)
    after = int(latest.timestamp()) if latest else None

    total = 0
    page = 1

    while True:
        raw_activities = await fetch_activities(
            access_token, page=page, per_page=50, after=after
        )
        if not raw_activities:
            break

        for raw in raw_activities:
            normalized = normalize_activity(raw)
            activity_dict = normalized.model_dump()
            stored = await upsert_activity(pool, user_id, activity_dict)
            await match_and_complete_session(pool, user_id, stored)
            total += 1

        if len(raw_activities) < 50:
            break
        page += 1

    return total
