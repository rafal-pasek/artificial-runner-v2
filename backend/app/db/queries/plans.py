import json
from datetime import date

import asyncpg


async def get_plans(pool: asyncpg.Pool, user_id: str) -> list[dict]:
    """Get all training plans with sessions and steps."""
    plans = await pool.fetch(
        "SELECT * FROM training_plans WHERE user_id = $1 ORDER BY week_start ASC",
        user_id,
    )
    result = []
    for p in plans:
        plan = dict(p)
        sessions = await pool.fetch(
            "SELECT * FROM planned_sessions WHERE plan_id = $1 ORDER BY day ASC",
            p["id"],
        )
        plan["sessions"] = []
        for s in sessions:
            sess = dict(s)
            steps = await pool.fetch(
                'SELECT * FROM workout_steps WHERE session_id = $1 ORDER BY "order" ASC',
                s["id"],
            )
            sess["steps"] = [dict(st) for st in steps]
            plan["sessions"].append(sess)
        result.append(plan)
    return result


async def get_current_sessions(pool: asyncpg.Pool, user_id: str) -> list[dict]:
    """Get all planned sessions for the user (all plans)."""
    rows = await pool.fetch(
        """
        SELECT ps.*, tp.week_start
        FROM planned_sessions ps
        JOIN training_plans tp ON ps.plan_id = tp.id
        WHERE tp.user_id = $1
        ORDER BY ps.day ASC
        """,
        user_id,
    )
    result = []
    for r in rows:
        sess = dict(r)
        steps = await pool.fetch(
            'SELECT * FROM workout_steps WHERE session_id = $1 ORDER BY "order" ASC',
            r["id"],
        )
        sess["steps"] = [dict(st) for st in steps]
        result.append(sess)
    return result


async def upsert_plan_with_sessions(
    pool: asyncpg.Pool,
    user_id: str,
    week_start: date,
    sessions: list[dict],
) -> dict:
    """Create or replace a training plan for a given week."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Upsert plan
            plan = await conn.fetchrow(
                """
                INSERT INTO training_plans (user_id, week_start)
                VALUES ($1, $2)
                ON CONFLICT (user_id, week_start) DO UPDATE SET updated_at = now()
                RETURNING *
                """,
                user_id,
                week_start,
            )
            plan_id = plan["id"]

            # Delete existing sessions for this plan
            await conn.execute(
                "DELETE FROM planned_sessions WHERE plan_id = $1", plan_id
            )

            # Insert sessions and steps
            for sess in sessions:
                row = await conn.fetchrow(
                    """
                    INSERT INTO planned_sessions (
                        plan_id, day, session_type, distance_km, duration_min,
                        effort_level, description, rationale, status,
                        target_elevation_m, terrain_type
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                    RETURNING *
                    """,
                    plan_id,
                    sess["day"],
                    sess["session_type"],
                    sess.get("distance_km"),
                    sess.get("duration_min"),
                    sess.get("effort_level", "easy"),
                    sess.get("description", ""),
                    sess.get("rationale", ""),
                    sess.get("status", "planned"),
                    sess.get("target_elevation_m"),
                    sess.get("terrain_type"),
                )
                session_id = row["id"]

                for step in sess.get("steps", []):
                    await conn.execute(
                        """
                        INSERT INTO workout_steps (
                            session_id, "order", step_type, duration_type,
                            duration_value, target_type, target_value_low,
                            target_value_high, repeat_group, repeat_count, notes
                        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                        """,
                        session_id,
                        step.get("order", 0),
                        step["step_type"],
                        step["duration_type"],
                        step.get("duration_value"),
                        step.get("target_type"),
                        step.get("target_value_low"),
                        step.get("target_value_high"),
                        step.get("repeat_group"),
                        step.get("repeat_count"),
                        step.get("notes"),
                    )

            return dict(plan)


async def upsert_single_session(
    pool: asyncpg.Pool,
    user_id: str,
    week_start: date,
    session: dict,
) -> None:
    """Insert or replace a single session without touching other sessions in the week."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Get or create plan for the week
            plan = await conn.fetchrow(
                """
                INSERT INTO training_plans (user_id, week_start)
                VALUES ($1, $2)
                ON CONFLICT (user_id, week_start) DO UPDATE SET updated_at = now()
                RETURNING *
                """,
                user_id,
                week_start,
            )
            plan_id = plan["id"]

            # Delete only the session for this specific day
            await conn.execute(
                "DELETE FROM planned_sessions WHERE plan_id = $1 AND day = $2",
                plan_id,
                session["day"],
            )

            # Insert the new session
            row = await conn.fetchrow(
                """
                INSERT INTO planned_sessions (
                    plan_id, day, session_type, distance_km, duration_min,
                    effort_level, description, rationale, status,
                    target_elevation_m, terrain_type
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                RETURNING *
                """,
                plan_id,
                session["day"],
                session["session_type"],
                session.get("distance_km"),
                session.get("duration_min"),
                session.get("effort_level", "easy"),
                session.get("description", ""),
                session.get("rationale", ""),
                session.get("status", "planned"),
                session.get("target_elevation_m"),
                session.get("terrain_type"),
            )
            session_id = row["id"]

            for step in session.get("steps", []):
                await conn.execute(
                    """
                    INSERT INTO workout_steps (
                        session_id, "order", step_type, duration_type,
                        duration_value, target_type, target_value_low,
                        target_value_high, repeat_group, repeat_count, notes
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                    """,
                    session_id,
                    step.get("order", 0),
                    step["step_type"],
                    step["duration_type"],
                    step.get("duration_value"),
                    step.get("target_type"),
                    step.get("target_value_low"),
                    step.get("target_value_high"),
                    step.get("repeat_group"),
                    step.get("repeat_count"),
                    step.get("notes"),
                )


async def update_session_status(
    pool: asyncpg.Pool,
    session_id: str,
    status: str,
    completed_activity_id: str | None = None,
) -> None:
    await pool.execute(
        """
        UPDATE planned_sessions
        SET status = $1, completed_activity_id = $2
        WHERE id = $3
        """,
        status,
        completed_activity_id,
        session_id,
    )


async def get_sessions_for_day(
    pool: asyncpg.Pool, user_id: str, day: date
) -> list[dict]:
    rows = await pool.fetch(
        """
        SELECT ps.* FROM planned_sessions ps
        JOIN training_plans tp ON ps.plan_id = tp.id
        WHERE tp.user_id = $1 AND ps.day = $2
        ORDER BY ps.created_at ASC
        """,
        user_id,
        day,
    )
    return [dict(r) for r in rows]


async def delete_session_for_day(
    pool: asyncpg.Pool, user_id: str, day: date
) -> None:
    await pool.execute(
        """
        DELETE FROM planned_sessions
        WHERE id IN (
            SELECT ps.id FROM planned_sessions ps
            JOIN training_plans tp ON ps.plan_id = tp.id
            WHERE tp.user_id = $1 AND ps.day = $2 AND ps.status = 'planned'
        )
        """,
        user_id,
        day,
    )


async def swap_sessions(
    pool: asyncpg.Pool, user_id: str, day_a: date, day_b: date
) -> None:
    """Swap the day values of sessions on two different days."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            sessions_a = await get_sessions_for_day(pool, user_id, day_a)
            sessions_b = await get_sessions_for_day(pool, user_id, day_b)
            for s in sessions_a:
                if s["status"] == "planned":
                    await conn.execute(
                        "UPDATE planned_sessions SET day = $1 WHERE id = $2",
                        day_b,
                        s["id"],
                    )
            for s in sessions_b:
                if s["status"] == "planned":
                    await conn.execute(
                        "UPDATE planned_sessions SET day = $1 WHERE id = $2",
                        day_a,
                        s["id"],
                    )
