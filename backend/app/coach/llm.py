import anthropic

from app.config import settings

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 8096

_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _client


async def generate(system_prompt: str, user_prompt: str) -> str:
    """Single-turn Claude call for plan generation, outlines, debriefs."""
    client = get_client()
    response = await client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text


async def chat_with_history(
    system_prompt: str, history: list[dict], user_message: str
) -> str:
    """Multi-turn Claude call. Sends last 10 conversation turns."""
    messages: list[dict] = []

    # Build messages from history, deduplicating consecutive same-role
    for msg in history[-10:]:
        role = msg["role"]
        content = msg["content"]
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"] += "\n" + content
        else:
            messages.append({"role": role, "content": content})

    # Ensure first message is user role (prepend if assistant)
    if messages and messages[0]["role"] == "assistant":
        messages.insert(0, {"role": "user", "content": "(conversation start)"})

    # Add the new user message
    if messages and messages[-1]["role"] == "user":
        messages[-1]["content"] += "\n" + user_message
    else:
        messages.append({"role": "user", "content": user_message})

    client = get_client()
    response = await client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=messages,
    )
    return response.content[0].text
