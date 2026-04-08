# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

Artificial Runner — an AI-powered running coaching app. The repo has two independent parts:
- `frontend/` — React Native (Expo) mobile app (iOS, Android, Web)
- `backend/` — Python FastAPI server that handles AI orchestration, Strava integration, and data processing

`migration-spec.md` at the repo root is the master blueprint with the full schema, all LLM prompts, business logic algorithms (VDOT, ACWR, session matching), and full UI/UX journey.

## Commands

### Frontend (`cd frontend`)
```bash
npm install
npx expo start              # Dev server (choose iOS/Android/Web interactively)
npx expo start --ios        # iOS simulator
npx expo start --android    # Android emulator
npx expo lint               # ESLint
npx tsc --noEmit            # Type-check
```

### Backend (`cd backend`)
```bash
pip install -e .
uvicorn app.main:app --reload   # Dev server on :8000
```

## Architecture

```
Mobile App (Expo + Supabase auth)
    │  JWT (Authorization: Bearer)
    ▼
FastAPI Backend (:8000)
    ├── asyncpg → PostgreSQL (Supabase)
    └── Anthropic Claude API (claude-sonnet-4-6)
```

### Frontend

**Stack:** Expo SDK 54, React Native 0.81, Expo Router 6 (file-based routing), NativeWind 4, TypeScript strict mode, Supabase JS SDK.

Key layers:
- `app/` — Screens. Root Stack: `connect` (auth), `(tabs)` (Plan/Coach/Activities), `profile` (modal)
- `services/` — API client, one file per domain. `auth.ts` calls Supabase directly; everything else calls the Python backend
- `types/index.ts` — All domain types: DB models, LLM I/O (`ChatResult`, `PlanDelta`), pipeline types (`AthleteContext`)
- `lib/supabase.ts` — Supabase client singleton
- `lib/auth-context.tsx` — Auth session React context

**Styling:** NativeWind `className` on RN primitives (`View`, `Text`, etc.), never HTML tags. Color scheme: `zinc-950` bg, `white` primary text, `zinc-400` secondary, `zinc-900` cards, `zinc-800` borders. Strava buttons: `#FC4C02`.

**Path alias:** `@/*` → project root (e.g. `@/types`, `@/services/coach`).

### Backend

**Stack:** FastAPI, asyncpg (PostgreSQL connection pool), Anthropic SDK, HTTPX, Pydantic v2, JWT verification against Supabase JWKS.

Key layers:
- `app/routers/` — HTTP endpoints: `athlete.py`, `coach.py`, `strava.py`
- `app/coach/` — LLM orchestration: `llm.py` (Claude client), `prompts.py`, `chat.py`, `plan_generator.py`, `debrief.py`, `session_matcher.py`
- `app/services/` — Business logic: `context.py` (builds `AthleteContext` for LLM), `metrics.py` (VDOT/ACWR), `strava_client.py`, `plan_delta.py`
- `app/db/` — `pool.py` (asyncpg pool), `queries/` (SQL query functions)
- `app/models/schemas.py` — All Pydantic models (CamelCase alias generator for frontend compatibility)
- `app/auth/jwt.py` — Verifies Supabase JWT (RS256/ES256 via JWKS, or HS256 via secret)
- `app/deps.py` — FastAPI dependency injection (`get_current_user`, `get_db_pool`)
- `sql/` — Schema DDL and RLS policies

### AI Coach Chat Flow

1. Frontend POSTs message to `POST /api/coach/chat`
2. Backend builds `AthleteContext` (profile + recent activities + planned sessions + VDOT/ACWR metrics)
3. Calls Claude via `chat_with_history(system_prompt, history, user_message)`
4. Parses JSON response → `ChatResult(reply, plan_delta)`
5. If `plan_delta` present, applies session updates to DB
6. Returns reply to frontend

Coach responses are structured JSON: `{ "reply": "...", "planAction": { "actions": [...] } }`

### Strava Integration

- OAuth tokens stored in Supabase auth user metadata
- Webhook at `POST /api/strava/webhook` auto-processes activity uploads → triggers debrief generation
- Token refresh via `ensure_fresh_token()` in `strava_client.py`

## Environment Variables

**Frontend** (`.env`):
```
EXPO_PUBLIC_SUPABASE_URL
EXPO_PUBLIC_SUPABASE_ANON_KEY
EXPO_PUBLIC_API_BASE_URL      # e.g. http://localhost:8000
```

**Backend** (`.env`, see `.env.example`):
```
SUPABASE_URL
SUPABASE_SERVICE_ROLE_KEY
SUPABASE_JWT_SECRET
SUPABASE_DB_URL
STRAVA_CLIENT_ID
STRAVA_CLIENT_SECRET
STRAVA_WEBHOOK_VERIFY_TOKEN
ANTHROPIC_API_KEY
```
