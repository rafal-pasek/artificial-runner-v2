import json
from datetime import datetime

import asyncpg


async def get_activities(
    pool: asyncpg.Pool, user_id: str, limit: int = 50
) -> list[dict]:
    rows = await pool.fetch(
        """
        SELECT * FROM activities
        WHERE user_id = $1
        ORDER BY start_date DESC
        LIMIT $2
        """,
        user_id,
        limit,
    )
    return [dict(r) for r in rows]


async def get_activities_since(
    pool: asyncpg.Pool, user_id: str, since: datetime
) -> list[dict]:
    rows = await pool.fetch(
        """
        SELECT * FROM activities
        WHERE user_id = $1 AND start_date >= $2
        ORDER BY start_date ASC
        """,
        user_id,
        since,
    )
    return [dict(r) for r in rows]


async def get_latest_activity_date(
    pool: asyncpg.Pool, user_id: str
) -> datetime | None:
    row = await pool.fetchrow(
        "SELECT MAX(start_date) AS latest FROM activities WHERE user_id = $1",
        user_id,
    )
    return row["latest"] if row else None


async def upsert_activity(pool: asyncpg.Pool, user_id: str, data: dict) -> dict:
    raw_json = json.dumps(data.get("raw_json", {}))
    row = await pool.fetchrow(
        """
        INSERT INTO activities (
            strava_id, user_id, type, name, distance_m, moving_time_sec,
            elapsed_time_sec, total_elevation_m, start_date,
            avg_heart_rate, max_heart_rate, avg_cadence, avg_pace_sek_km,
            suffer_score, raw_json
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15::jsonb)
        ON CONFLICT (strava_id) DO UPDATE SET
            type = EXCLUDED.type,
            name = EXCLUDED.name,
            distance_m = EXCLUDED.distance_m,
            moving_time_sec = EXCLUDED.moving_time_sec,
            elapsed_time_sec = EXCLUDED.elapsed_time_sec,
            total_elevation_m = EXCLUDED.total_elevation_m,
            start_date = EXCLUDED.start_date,
            avg_heart_rate = EXCLUDED.avg_heart_rate,
            max_heart_rate = EXCLUDED.max_heart_rate,
            avg_cadence = EXCLUDED.avg_cadence,
            avg_pace_sek_km = EXCLUDED.avg_pace_sek_km,
            suffer_score = EXCLUDED.suffer_score,
            raw_json = EXCLUDED.raw_json
        RETURNING *
        """,
        data["strava_id"],
        user_id,
        data["type"],
        data["name"],
        data["distance_m"],
        data["moving_time_sec"],
        data["elapsed_time_sec"],
        data["total_elevation_m"],
        data["start_date"],
        data.get("avg_heart_rate"),
        data.get("max_heart_rate"),
        data.get("avg_cadence"),
        data.get("avg_pace_sek_km"),
        data.get("suffer_score"),
        raw_json,
    )
    return dict(row)
