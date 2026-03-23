import json

import asyncpg


async def get_outline(pool: asyncpg.Pool, user_id: str) -> dict | None:
    row = await pool.fetchrow(
        "SELECT * FROM plan_outlines WHERE user_id = $1 ORDER BY created_at DESC LIMIT 1",
        user_id,
    )
    return dict(row) if row else None


async def upsert_outline(
    pool: asyncpg.Pool,
    user_id: str,
    total_weeks: int,
    start_monday: str,
    has_race_date: bool,
    weeks: list[dict],
) -> dict:
    weeks_json = json.dumps(weeks)
    # Delete existing outlines for this user
    await pool.execute("DELETE FROM plan_outlines WHERE user_id = $1", user_id)
    row = await pool.fetchrow(
        """
        INSERT INTO plan_outlines (user_id, total_weeks, start_monday, has_race_date, weeks)
        VALUES ($1, $2, $3, $4, $5::jsonb)
        RETURNING *
        """,
        user_id,
        total_weeks,
        start_monday,
        has_race_date,
        weeks_json,
    )
    return dict(row)
