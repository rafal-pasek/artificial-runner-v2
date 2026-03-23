import time

import httpx

from app.config import settings

STRAVA_BASE = "https://www.strava.com/api/v3"


async def get_strava_tokens(user_id: str) -> dict:
    """Read Strava tokens from Supabase auth.users via Admin API."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.supabase_url}/auth/v1/admin/users/{user_id}",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key,
            },
        )
        resp.raise_for_status()
        user_data = resp.json()
        meta = user_data.get("user_metadata", {})
        return {
            "strava_id": meta.get("strava_id"),
            "access_token": meta.get("strava_access_token"),
            "refresh_token": meta.get("strava_refresh_token"),
            "expires_at": meta.get("strava_token_expires_at"),
        }


async def update_strava_tokens(
    user_id: str, access_token: str, refresh_token: str, expires_at: int
) -> None:
    """Write updated Strava tokens back to Supabase user metadata."""
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{settings.supabase_url}/auth/v1/admin/users/{user_id}",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key,
                "Content-Type": "application/json",
            },
            json={
                "user_metadata": {
                    "strava_access_token": access_token,
                    "strava_refresh_token": refresh_token,
                    "strava_token_expires_at": expires_at,
                }
            },
        )
        resp.raise_for_status()


async def ensure_fresh_token(user_id: str) -> str:
    """Return a valid Strava access token, refreshing if expired."""
    tokens = await get_strava_tokens(user_id)
    if not tokens.get("refresh_token"):
        raise ValueError("Strava not connected")

    now = int(time.time())
    if tokens.get("expires_at") and tokens["expires_at"] > now:
        return tokens["access_token"]

    # Refresh
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://www.strava.com/oauth/token",
            json={
                "client_id": settings.strava_client_id,
                "client_secret": settings.strava_client_secret,
                "grant_type": "refresh_token",
                "refresh_token": tokens["refresh_token"],
            },
        )
        resp.raise_for_status()
        data = resp.json()

    await update_strava_tokens(
        user_id, data["access_token"], data["refresh_token"], data["expires_at"]
    )
    return data["access_token"]


async def fetch_activities(
    access_token: str, page: int = 1, per_page: int = 50, after: int | None = None
) -> list[dict]:
    params: dict = {"page": page, "per_page": per_page}
    if after:
        params["after"] = after

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{STRAVA_BASE}/athlete/activities",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
        )
        resp.raise_for_status()
        return resp.json()


async def fetch_activity(access_token: str, activity_id: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{STRAVA_BASE}/activities/{activity_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()
