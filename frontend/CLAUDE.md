# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

Artificial Runner — a React Native (Expo) mobile app for AI-powered running coaching. Migrated from a Next.js web app. The mobile app handles UI and auth; heavy AI/LLM orchestration and data processing live in the sibling `backend/` directory.

## Commands

```bash
npx expo start          # Start dev server
npx expo start --ios    # Start with iOS simulator
npx expo start --android # Start with Android emulator
npx expo lint           # Run ESLint
npx tsc --noEmit        # Type-check without emitting
```

## Architecture

**Stack:** Expo SDK 54, React Native 0.81, Expo Router 6 (file-based routing), NativeWind 4 (Tailwind for RN), Supabase (auth + DB), TypeScript strict mode.

**No server-side code in this repo.** All API routes (`/api/coach/*`, `/api/strava/*`, `/api/athlete/*`) will be served by the Python backend. The `services/` layer contains async stubs that will make HTTP calls to `EXPO_PUBLIC_API_BASE_URL`.

### Key Layers

- `app/` — Expo Router screens. Root Stack wraps `connect` (auth), `(tabs)` (Plan/Coach/Activities), and `profile` (modal).
- `services/` — Frontend API client. One file per domain: `auth.ts` (Supabase auth), `athlete.ts`, `coach.ts`, `strava.ts`. All call the Python backend except auth which uses Supabase directly.
- `types/index.ts` — All domain types in one file. Translated from the original Prisma schema. Includes DB models, LLM I/O types (`PlannedSessionInput`, `ChatResult`, `PlanDelta`), and pipeline types (`AthleteContext`, `WeekSummary`).
- `lib/supabase.ts` — Supabase client singleton using `EXPO_PUBLIC_SUPABASE_URL` and `EXPO_PUBLIC_SUPABASE_ANON_KEY`.
- `components/` — Reusable UI. `ui/icon-symbol.tsx` maps SF Symbols (iOS) to Material Icons (Android/Web).

### Navigation Structure

```
Stack (root _layout.tsx)
├── connect           — Sign In / Sign Up
├── (tabs)            — Bottom tab navigator
│   ├── plan          — Calendar + training metrics
│   ├── coach         — AI chat interface
│   └── activities    — Strava activity list
└── profile           — Modal screen
```

## Styling

Uses NativeWind (Tailwind CSS for React Native). Apply styles via `className` prop on RN components (`View`, `Text`, `TouchableOpacity`, etc.). **Do not use HTML tags** (`<div>`, `<span>`).

Design system: zinc-950 background, white primary text, zinc-400 secondary text, zinc-900 cards, zinc-800 borders. Strava buttons use #FC4C02. See `migration-spec.md` Section 5.9 for full design tokens.

## Environment Variables

Expo requires `EXPO_PUBLIC_` prefix for client-accessible env vars. Defined in `.env`:
- `EXPO_PUBLIC_SUPABASE_URL`
- `EXPO_PUBLIC_SUPABASE_ANON_KEY`
- `EXPO_PUBLIC_API_BASE_URL` (Python backend, not yet set)

## Reference

The `migration-spec.md` file at the repo root is the master blueprint. It contains the complete Prisma schema, all LLM prompts, business logic algorithms (VDOT estimation, ACWR, session matching), Strava integration details, and full UI/UX journey.

## Path Alias

`@/*` maps to the project root (e.g., `@/types`, `@/services/coach`, `@/lib/supabase`). Configured in `tsconfig.json`.
