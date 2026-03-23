from fastapi import APIRouter, Depends, HTTPException, Query
import asyncpg

from app.deps import get_current_user, get_db_pool
from app.models.schemas import (
    ChatRequest,
    ChatResult,
    GenerateMultiRequest,
    Message,
    TrainingPlan,
    PlannedSession,
    WorkoutStep,
    PlanOutline,
    WeekOutline,
)
from app.services.context import build_athlete_context
from app.db.queries.conversations import (
    get_or_create_conversation,
    get_messages,
    get_debrief_message,
)
from app.db.queries.plans import get_plans, get_current_sessions
from app.db.queries.outlines import get_outline
from app.db.queries.activities import get_activities
from app.coach.chat import handle_chat
from app.coach.plan_generator import generate_single_week, generate_multi_week
from app.coach.intro import generate_intro
from app.coach.debrief import generate_debrief

router = APIRouter()


def _row_to_message(row: dict) -> dict:
    return Message(
        id=str(row["id"]),
        conversation_id=str(row["conversation_id"]),
        role=row["role"],
        content=row["content"],
        activity_id=str(row["activity_id"]) if row.get("activity_id") else None,
        created_at=row.get("created_at"),
    ).model_dump(by_alias=True)


def _row_to_step(row: dict) -> dict:
    return WorkoutStep(
        id=str(row["id"]),
        session_id=str(row["session_id"]),
        order=row["order"],
        step_type=row["step_type"],
        duration_type=row["duration_type"],
        duration_value=row.get("duration_value"),
        target_type=row.get("target_type"),
        target_value_low=row.get("target_value_low"),
        target_value_high=row.get("target_value_high"),
        repeat_group=row.get("repeat_group"),
        repeat_count=row.get("repeat_count"),
        notes=row.get("notes"),
        created_at=row.get("created_at"),
    ).model_dump(by_alias=True)


def _row_to_session(row: dict) -> dict:
    steps = [_row_to_step(s) for s in row.get("steps", [])]
    return PlannedSession(
        id=str(row["id"]),
        plan_id=str(row["plan_id"]),
        day=row["day"],
        session_type=row["session_type"],
        distance_km=row.get("distance_km"),
        duration_min=row.get("duration_min"),
        effort_level=row.get("effort_level", "easy"),
        description=row.get("description", ""),
        rationale=row.get("rationale", ""),
        status=row.get("status", "planned"),
        completed_activity_id=str(row["completed_activity_id"]) if row.get("completed_activity_id") else None,
        target_elevation_m=row.get("target_elevation_m"),
        terrain_type=row.get("terrain_type"),
        steps=[],  # set below
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    ).model_dump(by_alias=True) | {"steps": steps}


def _row_to_plan(row: dict) -> dict:
    sessions = [_row_to_session(s) for s in row.get("sessions", [])]
    return TrainingPlan(
        id=str(row["id"]),
        user_id=str(row["user_id"]),
        week_start=row["week_start"],
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        sessions=[],
    ).model_dump(by_alias=True) | {"sessions": sessions}


def _row_to_outline(row: dict) -> dict | None:
    if not row:
        return None
    weeks_data = row.get("weeks", [])
    if isinstance(weeks_data, str):
        import json
        weeks_data = json.loads(weeks_data)
    weeks = []
    for w in weeks_data:
        weeks.append(WeekOutline(
            week=w["week"],
            phase=w["phase"],
            volume_km=w.get("volumeKm", w.get("volume_km", 0)),
            long_run_km=w.get("longRunKm", w.get("long_run_km", 0)),
            key_session=w.get("keySession", w.get("key_session", "easy")),
            intensity=w.get("intensity", "low"),
            recovery=w.get("recovery", False),
            notes=w.get("notes", ""),
        ).model_dump(by_alias=True))
    return PlanOutline(
        id=str(row["id"]),
        user_id=str(row["user_id"]),
        total_weeks=row["total_weeks"],
        start_monday=row["start_monday"],
        has_race_date=row.get("has_race_date", False),
        weeks=[],
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    ).model_dump(by_alias=True) | {"weeks": weeks}


@router.get("/chat")
async def get_conversation(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    conv = await get_or_create_conversation(pool, user_id)
    msgs = await get_messages(pool, conv["id"])
    return [_row_to_message(m) for m in msgs]


@router.post("/chat")
async def post_chat(
    body: ChatRequest,
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    ctx = await build_athlete_context(pool, user_id)
    result = await handle_chat(pool, user_id, body.message, ctx)
    return result.model_dump(by_alias=True)


@router.get("/plan")
async def get_plan(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    plans = await get_plans(pool, user_id)
    outline = await get_outline(pool, user_id)
    return {
        "plan": [_row_to_plan(p) for p in plans],
        "outline": _row_to_outline(outline),
    }


@router.post("/plan")
async def post_plan(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    ctx = await build_athlete_context(pool, user_id)
    plan = await generate_single_week(pool, user_id, ctx)
    # Refetch the full plan with sessions
    plans = await get_plans(pool, user_id)
    matching = [p for p in plans if str(p["id"]) == str(plan["id"])]
    if matching:
        return _row_to_plan(matching[0])
    return _row_to_plan(plan)


@router.post("/plan/generate-multi")
async def post_plan_multi(
    body: GenerateMultiRequest | None = None,
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    ctx = await build_athlete_context(pool, user_id)
    weeks = body.weeks if body else None
    await generate_multi_week(pool, user_id, ctx, weeks)
    # Return all plans
    plans = await get_plans(pool, user_id)
    return [_row_to_plan(p) for p in plans]


@router.post("/intro")
async def post_intro(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    ctx = await build_athlete_context(pool, user_id)
    reply = await generate_intro(pool, user_id, ctx)
    return {"message": reply}


@router.get("/debrief")
async def get_debrief(
    activity_id: str = Query(..., alias="activityId"),
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    # Check if debrief exists
    existing = await get_debrief_message(pool, user_id, activity_id)
    if existing:
        return _row_to_message(existing)

    # Generate on demand
    activities = await get_activities(pool, user_id)
    activity = next((a for a in activities if str(a["id"]) == activity_id), None)
    if not activity:
        raise HTTPException(status_code=404, detail="Activity not found")

    ctx = await build_athlete_context(pool, user_id)
    msg = await generate_debrief(pool, user_id, ctx, activity)
    return _row_to_message(msg)
