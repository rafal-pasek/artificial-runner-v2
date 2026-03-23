from datetime import date, datetime, timedelta, timezone

import asyncpg

from app.models.schemas import (
    AthleteContext,
    AthleteProfile,
    FitnessSnapshot,
    IntensityDistribution,
    PlannedSession,
    Message,
    WorkoutStep,
)
from app.db.queries.profiles import get_profile
from app.db.queries.activities import get_activities_since
from app.db.queries.plans import get_current_sessions
from app.db.queries.conversations import get_or_create_conversation, get_recent_messages
from app.services.metrics import summarize_weeks, rolling_avg_km, acwr, estimate_vdot


def _row_to_planned_session(row: dict) -> PlannedSession:
    steps = [
        WorkoutStep(
            id=str(s["id"]),
            session_id=str(s["session_id"]),
            order=s["order"],
            step_type=s["step_type"],
            duration_type=s["duration_type"],
            duration_value=s.get("duration_value"),
            target_type=s.get("target_type"),
            target_value_low=s.get("target_value_low"),
            target_value_high=s.get("target_value_high"),
            repeat_group=s.get("repeat_group"),
            repeat_count=s.get("repeat_count"),
            notes=s.get("notes"),
        )
        for s in row.get("steps", [])
    ]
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
        steps=steps,
    )


def _row_to_message(row: dict) -> Message:
    return Message(
        id=str(row["id"]),
        conversation_id=str(row["conversation_id"]),
        role=row["role"],
        content=row["content"],
        activity_id=str(row["activity_id"]) if row.get("activity_id") else None,
        created_at=row.get("created_at"),
    )


async def build_athlete_context(pool: asyncpg.Pool, user_id: str) -> AthleteContext:
    profile_row = await get_profile(pool, user_id)
    if not profile_row:
        raise ValueError("Profile not found")

    # Compute age
    age = None
    if profile_row.get("date_of_birth"):
        today = date.today()
        dob = profile_row["date_of_birth"]
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    athlete_profile = AthleteProfile(
        name=profile_row.get("name"),
        goal_race=profile_row.get("goal_race"),
        goal_race_date=profile_row.get("goal_race_date"),
        goal_time=profile_row.get("goal_time"),
        secondary_goal=profile_row.get("secondary_goal"),
        weekly_availability=profile_row.get("weekly_availability", 5),
        vo2max=profile_row.get("vo2max"),
        height_cm=profile_row.get("height_cm"),
        weight_kg=profile_row.get("weight_kg"),
        age=age,
        gender=profile_row.get("gender"),
        resting_heart_rate=profile_row.get("resting_heart_rate"),
        max_heart_rate=profile_row.get("max_heart_rate"),
        running_experience=profile_row.get("running_experience"),
        discipline=profile_row.get("discipline", "road"),
        preferred_terrain=profile_row.get("preferred_terrain"),
        elevation_comfort=profile_row.get("elevation_comfort"),
        weekly_mileage=profile_row.get("weekly_mileage"),
        longest_recent_run=profile_row.get("longest_recent_run"),
        rest_days=profile_row.get("rest_days", []),
    )

    # Get activities from last 8 weeks
    since = datetime.now(timezone.utc) - timedelta(days=56)
    activities = await get_activities_since(pool, user_id, since)
    weeks = summarize_weeks(activities, 8)

    vdot = estimate_vdot(weeks)
    weekly_km = rolling_avg_km(weeks, 4)
    acwr_val = acwr(weeks)

    intensity = None
    if weeks:
        last_week = weeks[-1]
        intensity = last_week.intensity_distribution

    vert_avg = 0.0
    vert_rate = None
    if weeks:
        last_4 = weeks[-4:]
        vert_avg = round(sum(w.elevation_m for w in last_4) / len(last_4), 1)
        rates = [w.avg_vert_rate_m_hr for w in last_4 if w.avg_vert_rate_m_hr is not None]
        if rates:
            vert_rate = round(sum(rates) / len(rates), 1)

    fitness = FitnessSnapshot(
        vdot=vdot,
        weekly_km_4w_avg=weekly_km,
        acwr=acwr_val,
        intensity_distribution=intensity,
        weekly_vert_m_4w_avg=vert_avg,
        avg_vert_rate_m_hr=vert_rate,
    )

    # Current plan sessions
    session_rows = await get_current_sessions(pool, user_id)
    current_plan = [_row_to_planned_session(r) for r in session_rows]

    # Conversation history
    conv = await get_or_create_conversation(pool, user_id)
    msg_rows = await get_recent_messages(pool, conv["id"], 10)
    history = [_row_to_message(r) for r in msg_rows]

    return AthleteContext(
        profile=athlete_profile,
        fitness_snapshot=fitness,
        recent_weeks=weeks,
        current_plan=current_plan,
        conversation_history=history,
    )
