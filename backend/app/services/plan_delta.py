import logging
from datetime import date

import asyncpg

from app.models.schemas import PlanDelta
from app.db.queries.plans import (
    get_sessions_for_day,
    delete_session_for_day,
    swap_sessions,
    upsert_single_session,
)
from app.services.metrics import week_start

logger = logging.getLogger(__name__)


async def apply_plan_delta(
    pool: asyncpg.Pool, user_id: str, delta: PlanDelta
) -> None:
    """Apply chat-returned plan modifications to the database."""
    for action in delta.actions:
        if action.type == "noop":
            continue

        if action.type == "delete" and action.day:
            day = date.fromisoformat(action.day)
            # Check for locked sessions
            sessions = await get_sessions_for_day(pool, user_id, day)
            locked = [s for s in sessions if s["status"] in ("completed", "skipped")]
            if locked:
                continue
            await delete_session_for_day(pool, user_id, day)

        elif action.type == "swap" and action.day_a and action.day_b:
            day_a = date.fromisoformat(action.day_a)
            day_b = date.fromisoformat(action.day_b)
            await swap_sessions(pool, user_id, day_a, day_b)

        elif action.type == "update" and action.session:
            action_day = action.day or action.session.day
            if not action_day:
                logger.warning("update action missing day, skipping")
                continue
            day = date.fromisoformat(action_day)
            logger.info("applying update: day=%s session_type=%s distance=%s duration=%s", day, action.session.session_type, action.session.distance_km, action.session.duration_min)
            # Check for locked sessions
            sessions = await get_sessions_for_day(pool, user_id, day)
            locked = [s for s in sessions if s["status"] in ("completed", "skipped")]
            if locked:
                continue

            ws = week_start(day)
            sess = action.session
            session_dict = {
                "day": day,
                "session_type": sess.session_type,
                "distance_km": sess.distance_km,
                "duration_min": sess.duration_min,
                "effort_level": sess.effort_level,
                "description": sess.description,
                "rationale": sess.rationale,
                "target_elevation_m": sess.target_elevation_m,
                "terrain_type": sess.terrain_type,
                "steps": [
                    {
                        "order": step.order,
                        "step_type": step.step_type,
                        "duration_type": step.duration_type,
                        "duration_value": step.duration_value,
                        "target_type": step.target_type,
                        "target_value_low": step.target_value_low,
                        "target_value_high": step.target_value_high,
                        "repeat_group": step.repeat_group,
                        "repeat_count": step.repeat_count,
                        "notes": step.notes,
                    }
                    for step in sess.steps
                ],
            }

            await upsert_single_session(pool, user_id, ws, session_dict)
