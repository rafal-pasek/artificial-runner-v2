from fastapi import APIRouter, Depends, HTTPException, Request, Response
import asyncpg

from app.deps import get_current_user, get_db_pool
from app.config import settings
from app.services.strava_sync import sync_activities
from app.services.strava_client import ensure_fresh_token, fetch_activity
from app.services.strava_normalize import normalize_activity
from app.db.queries.activities import upsert_activity
from app.db.queries.profiles import get_profile
from app.services.session_matcher import match_and_complete_session
from app.services.context import build_athlete_context
from app.coach.debrief import generate_debrief

router = APIRouter()


@router.post("/sync")
async def strava_sync(
    user_id: str = Depends(get_current_user),
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    try:
        count = await sync_activities(pool, user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"synced": count}


@router.get("/webhook")
async def strava_webhook_verify(request: Request):
    """Strava webhook subscription verification."""
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.strava_webhook_verify_token:
        return {"hub.challenge": challenge}

    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhook")
async def strava_webhook_event(
    request: Request,
    pool: asyncpg.Pool = Depends(get_db_pool),
):
    """Process Strava webhook events."""
    body = await request.json()

    object_type = body.get("object_type")
    aspect_type = body.get("aspect_type")
    object_id = body.get("object_id")
    owner_id = body.get("owner_id")

    # Only process new activity creation
    if object_type != "activity" or aspect_type != "create":
        return Response(status_code=200)

    # Find user by strava_id — query profiles isn't enough since strava_id
    # is in Supabase auth metadata. We search all profiles and match via admin API.
    # For webhook processing, we look up the user via strava_id in auth metadata.
    strava_id = str(owner_id)

    # Find user by strava_id via Supabase Admin API
    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.supabase_url}/auth/v1/admin/users",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key,
            },
            params={"page": 1, "per_page": 1000},
        )
        if resp.status_code != 200:
            return Response(status_code=200)

        users = resp.json().get("users", [])
        user_id = None
        for u in users:
            meta = u.get("user_metadata", {})
            if meta.get("strava_id") == strava_id:
                user_id = u["id"]
                break

    if not user_id:
        return Response(status_code=200)

    try:
        access_token = await ensure_fresh_token(user_id)
        raw = await fetch_activity(access_token, str(object_id))
        normalized = normalize_activity(raw)
        stored = await upsert_activity(pool, user_id, normalized.model_dump())
        await match_and_complete_session(pool, user_id, stored)

        # Generate debrief for runs
        if normalized.type == "Run":
            try:
                ctx = await build_athlete_context(pool, user_id)
                await generate_debrief(pool, user_id, ctx, stored)
            except Exception:
                pass  # Non-critical — don't fail the webhook
    except Exception:
        pass  # Webhook must return 200

    return Response(status_code=200)
