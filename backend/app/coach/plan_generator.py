import json
import re
from datetime import date, timedelta

import asyncpg

from app.models.schemas import AthleteContext
from app.coach.llm import generate
from app.coach.prompts import (
    SYSTEM_PROMPT,
    build_weekly_plan_prompt,
    build_outline_prompt,
    build_batch_detail_prompt,
)
from app.db.queries.plans import upsert_plan_with_sessions
from app.db.queries.outlines import upsert_outline
from app.services.metrics import week_start

MAX_WEEKS = 24
BATCH_SIZE = 4

_VALID_STEP_TYPES = {"warmup", "work", "recovery", "rest", "cooldown"}
_STEP_TYPE_MAP = {
    "run": "work",
    "jog": "work",
    "interval": "work",
    "sprint": "work",
    "main": "work",
    "walk": "recovery",
    "rest_step": "rest",
}

def _normalize_step_type(raw: str) -> str:
    if raw in _VALID_STEP_TYPES:
        return raw
    return _STEP_TYPE_MAP.get(raw, "work")


def _parse_json(text: str):
    """Strip markdown fences and parse JSON."""
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return json.loads(cleaned)


def _normalize_session(sess: dict) -> dict:
    """Convert camelCase LLM output to snake_case for DB."""
    return {
        "day": date.fromisoformat(sess["day"]),
        "session_type": sess.get("sessionType", sess.get("session_type", "easy")),
        "distance_km": sess.get("distanceKm", sess.get("distance_km")),
        "duration_min": sess.get("durationMin", sess.get("duration_min")),
        "effort_level": sess.get("effortLevel", sess.get("effort_level", "easy")),
        "description": sess.get("description", ""),
        "rationale": sess.get("rationale", ""),
        "target_elevation_m": sess.get("targetElevationM", sess.get("target_elevation_m")),
        "terrain_type": sess.get("terrainType", sess.get("terrain_type")),
        "steps": [
            {
                "order": s.get("order", i),
                "step_type": _normalize_step_type(s.get("stepType", s.get("step_type", "work"))),
                "duration_type": s.get("durationType", s.get("duration_type", "open")),
                "duration_value": s.get("durationValue", s.get("duration_value")),
                "target_type": s.get("targetType", s.get("target_type")),
                "target_value_low": s.get("targetValueLow", s.get("target_value_low")),
                "target_value_high": s.get("targetValueHigh", s.get("target_value_high")),
                "repeat_group": s.get("repeatGroup", s.get("repeat_group")),
                "repeat_count": s.get("repeatCount", s.get("repeat_count")),
                "notes": s.get("notes"),
            }
            for i, s in enumerate(sess.get("steps", []))
        ],
    }


async def generate_single_week(
    pool: asyncpg.Pool,
    user_id: str,
    ctx: AthleteContext,
    target_monday: date | None = None,
) -> dict:
    """Generate a single-week training plan."""
    if target_monday is None:
        target_monday = week_start(date.today())

    user_prompt = build_weekly_plan_prompt(ctx, target_monday)
    raw = await generate(SYSTEM_PROMPT, user_prompt)
    sessions = _parse_json(raw)

    normalized = [_normalize_session(s) for s in sessions]
    plan = await upsert_plan_with_sessions(pool, user_id, target_monday, normalized)
    return plan


async def generate_multi_week(
    pool: asyncpg.Pool,
    user_id: str,
    ctx: AthleteContext,
    total_weeks: int | None = None,
) -> list[dict]:
    """Two-pass multi-week plan generation: outline then batch detail."""
    has_race = ctx.profile.goal_race_date is not None
    first_monday = week_start(date.today())

    if total_weeks is None:
        if has_race and ctx.profile.goal_race_date:
            delta = (ctx.profile.goal_race_date - date.today()).days
            total_weeks = max(4, min(MAX_WEEKS, (delta // 7) + 1))
        else:
            total_weeks = 12

    total_weeks = min(total_weeks, MAX_WEEKS)

    # Pass 1: Generate outline
    outline_prompt = build_outline_prompt(ctx, total_weeks, has_race)
    outline_raw = await generate(SYSTEM_PROMPT, outline_prompt)
    outline_weeks = _parse_json(outline_raw)

    # Save outline
    await upsert_outline(
        pool,
        user_id,
        total_weeks,
        first_monday.isoformat(),
        has_race,
        outline_weeks,
    )

    # Pass 2: Batch detail generation (4 weeks at a time)
    plans = []
    for batch_start in range(1, total_weeks + 1, BATCH_SIZE):
        batch_end = min(batch_start + BATCH_SIZE - 1, total_weeks)

        detail_prompt = build_batch_detail_prompt(
            ctx, outline_weeks, batch_start, batch_end, total_weeks, first_monday
        )
        detail_raw = await generate(SYSTEM_PROMPT, detail_prompt)
        week_map = _parse_json(detail_raw)

        for week_num_str, sessions in week_map.items():
            week_num = int(week_num_str)
            week_monday = first_monday + timedelta(weeks=week_num - 1)
            normalized = [_normalize_session(s) for s in sessions]
            plan = await upsert_plan_with_sessions(
                pool, user_id, week_monday, normalized
            )
            plans.append(plan)

    return plans
