import json
import logging
import re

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

import asyncpg

logger = logging.getLogger(__name__)

from app.models.schemas import AthleteContext, ChatResult, PlanDelta, PlanDeltaAction, PlannedSessionInput, WorkoutStepInput
from app.coach.llm import chat_with_history
from app.coach.prompts import build_chat_system, build_chat_user
from app.db.queries.conversations import get_or_create_conversation, get_recent_messages, add_message
from app.services.plan_delta import apply_plan_delta


def _parse_chat_response(text: str) -> ChatResult:
    """Parse LLM JSON response into ChatResult."""
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # LLM sometimes adds preamble before the JSON — try to extract it
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                return ChatResult(reply=text.strip(), plan_delta=None)
        else:
            return ChatResult(reply=text.strip(), plan_delta=None)

    reply = data.get("reply", text)
    plan_action = data.get("planAction")
    plan_delta = None

    if plan_action and isinstance(plan_action, dict):
        actions = []
        for a in plan_action.get("actions", []):
            action_type = a.get("type", "noop")
            session = None
            if action_type == "update" and "session" in a:
                s = a["session"]
                steps = []
                for st in s.get("steps", []):
                    step_type = _normalize_step_type(st.get("stepType", st.get("step_type", "work")))
                    steps.append(WorkoutStepInput(
                        order=st.get("order", 0),
                        step_type=step_type,
                        duration_type=st.get("durationType", st.get("duration_type", "open")),
                        duration_value=st.get("durationValue", st.get("duration_value")),
                        target_type=st.get("targetType", st.get("target_type")),
                        target_value_low=st.get("targetValueLow", st.get("target_value_low")),
                        target_value_high=st.get("targetValueHigh", st.get("target_value_high")),
                        repeat_group=st.get("repeatGroup", st.get("repeat_group")),
                        repeat_count=st.get("repeatCount", st.get("repeat_count")),
                        notes=st.get("notes"),
                    ))
                session = PlannedSessionInput(
                    day=s.get("day", a.get("day", "")),
                    session_type=s.get("sessionType", s.get("session_type", "easy")),
                    distance_km=s.get("distanceKm", s.get("distance_km")),
                    duration_min=s.get("durationMin", s.get("duration_min")),
                    effort_level=s.get("effortLevel", s.get("effort_level", "easy")),
                    description=s.get("description", ""),
                    rationale=s.get("rationale", ""),
                    steps=steps,
                    target_elevation_m=s.get("targetElevationM", s.get("target_elevation_m")),
                    terrain_type=s.get("terrainType", s.get("terrain_type")),
                )
            actions.append(PlanDeltaAction(
                type=action_type,
                day=a.get("day"),
                day_a=a.get("dayA", a.get("day_a")),
                day_b=a.get("dayB", a.get("day_b")),
                session=session,
            ))
        plan_delta = PlanDelta(
            actions=actions,
            explanation=plan_action.get("explanation", ""),
        )

    return ChatResult(reply=reply, plan_delta=plan_delta)


async def handle_chat(
    pool: asyncpg.Pool,
    user_id: str,
    user_message: str,
    ctx: AthleteContext,
) -> ChatResult:
    """Process a chat message: call LLM, parse response, apply plan delta, persist messages."""
    conv = await get_or_create_conversation(pool, user_id)
    history = await get_recent_messages(pool, conv["id"], 10)

    system = build_chat_system(ctx)
    user_prompt = build_chat_user(ctx, user_message)

    raw = await chat_with_history(system, history, user_prompt)
    result = _parse_chat_response(raw)

    # Save messages
    await add_message(pool, conv["id"], "user", user_message)
    await add_message(pool, conv["id"], "assistant", result.reply)

    # Apply plan delta if present
    if result.plan_delta:
        actions = result.plan_delta.actions
        logger.info("plan_delta parsed: %d action(s): %s", len(actions), [a.type for a in actions])
        try:
            await apply_plan_delta(pool, user_id, result.plan_delta)
            logger.info("plan_delta applied successfully")
        except Exception:
            logger.exception("plan_delta apply failed")
    else:
        logger.info("plan_delta: None (no plan changes)")

    return result
