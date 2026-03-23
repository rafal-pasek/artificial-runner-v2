import asyncpg

from app.models.schemas import AthleteContext
from app.coach.llm import generate
from app.coach.prompts import SYSTEM_PROMPT, build_intro_prompt
from app.db.queries.conversations import get_or_create_conversation, add_message


async def generate_intro(
    pool: asyncpg.Pool,
    user_id: str,
    ctx: AthleteContext,
) -> str:
    """Generate the coach's welcome message after onboarding."""
    prompt = build_intro_prompt(ctx)
    reply = await generate(SYSTEM_PROMPT, prompt)

    conv = await get_or_create_conversation(pool, user_id)
    await add_message(pool, conv["id"], "assistant", reply)

    return reply
