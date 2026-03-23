from fastapi import Depends, HTTPException, Request
import asyncpg

from app.db.pool import get_pool
from app.auth.jwt import verify_supabase_jwt


async def get_db_pool() -> asyncpg.Pool:
    return get_pool()


async def get_current_user(request: Request) -> str:
    """Extract and verify the Supabase JWT from the Authorization header.
    Returns the user ID (sub claim).
    """
    auth = request.headers.get("Authorization")
    if not auth or not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization token")
    token = auth.removeprefix("Bearer ")
    try:
        payload = verify_supabase_jwt(token)
    except Exception as e:
        import sys
        print(f"AUTH FAILED: {e}", file=sys.stderr)
        print(f"TOKEN: {token[:80]}...", file=sys.stderr)
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    return user_id
