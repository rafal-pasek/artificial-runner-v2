import asyncpg


async def get_profile(pool: asyncpg.Pool, user_id: str) -> dict | None:
    row = await pool.fetchrow("SELECT * FROM profiles WHERE id = $1", user_id)
    return dict(row) if row else None


async def update_profile(pool: asyncpg.Pool, user_id: str, data: dict) -> dict | None:
    if not data:
        return await get_profile(pool, user_id)

    sets = []
    vals = []
    i = 2  # $1 is user_id
    for key, val in data.items():
        sets.append(f"{key} = ${i}")
        vals.append(val)
        i += 1

    query = f"UPDATE profiles SET {', '.join(sets)} WHERE id = $1 RETURNING *"
    row = await pool.fetchrow(query, user_id, *vals)
    return dict(row) if row else None
