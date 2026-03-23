import asyncpg

from app.models.schemas import AthleteContext
from app.coach.llm import generate
from app.coach.prompts import SYSTEM_PROMPT, build_debrief_prompt
from app.db.queries.conversations import get_or_create_conversation, add_message, get_debrief_message


async def generate_debrief(
    pool: asyncpg.Pool,
    user_id: str,
    ctx: AthleteContext,
    activity: dict,
) -> dict:
    """Generate a post-run debrief for an activity."""
    activity_id = str(activity["id"])

    # Check if debrief already exists
    existing = await get_debrief_message(pool, user_id, activity_id)
    if existing:
        return existing

    prompt = build_debrief_prompt(ctx, activity)
    reply = await generate(SYSTEM_PROMPT, prompt)

    conv = await get_or_create_conversation(pool, user_id)
    msg = await add_message(pool, conv["id"], "assistant", reply, activity_id=activity_id)
    return msg
