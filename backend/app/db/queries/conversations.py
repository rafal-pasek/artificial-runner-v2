import asyncpg


async def get_or_create_conversation(pool: asyncpg.Pool, user_id: str) -> dict:
    """Get the user's conversation, creating one if it doesn't exist."""
    row = await pool.fetchrow(
        "SELECT * FROM conversations WHERE user_id = $1 ORDER BY created_at DESC LIMIT 1",
        user_id,
    )
    if row:
        return dict(row)
    row = await pool.fetchrow(
        "INSERT INTO conversations (user_id) VALUES ($1) RETURNING *",
        user_id,
    )
    return dict(row)


async def get_messages(
    pool: asyncpg.Pool, conversation_id: str, limit: int = 50
) -> list[dict]:
    rows = await pool.fetch(
        """
        SELECT * FROM messages
        WHERE conversation_id = $1
        ORDER BY created_at ASC
        LIMIT $2
        """,
        conversation_id,
        limit,
    )
    return [dict(r) for r in rows]


async def get_recent_messages(
    pool: asyncpg.Pool, conversation_id: str, limit: int = 10
) -> list[dict]:
    rows = await pool.fetch(
        """
        SELECT * FROM messages
        WHERE conversation_id = $1
        ORDER BY created_at DESC
        LIMIT $2
        """,
        conversation_id,
        limit,
    )
    return [dict(r) for r in reversed(rows)]


async def add_message(
    pool: asyncpg.Pool,
    conversation_id: str,
    role: str,
    content: str,
    activity_id: str | None = None,
) -> dict:
    row = await pool.fetchrow(
        """
        INSERT INTO messages (conversation_id, role, content, activity_id)
        VALUES ($1, $2, $3, $4)
        RETURNING *
        """,
        conversation_id,
        role,
        content,
        activity_id,
    )
    # Update conversation timestamp
    await pool.execute(
        "UPDATE conversations SET updated_at = now() WHERE id = $1",
        conversation_id,
    )
    return dict(row)


async def get_debrief_message(
    pool: asyncpg.Pool, user_id: str, activity_id: str
) -> dict | None:
    row = await pool.fetchrow(
        """
        SELECT m.* FROM messages m
        JOIN conversations c ON m.conversation_id = c.id
        WHERE c.user_id = $1 AND m.activity_id = $2
        LIMIT 1
        """,
        user_id,
        activity_id,
    )
    return dict(row) if row else None
