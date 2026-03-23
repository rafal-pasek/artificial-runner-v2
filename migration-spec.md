# Artificial Runner — Migration Specification

> Master blueprint for rebuilding the Next.js web app as a React Native (Expo) mobile app.
> Generated from full codebase analysis. Every model, prompt, algorithm, and screen is documented below.

---

## Table of Contents

1. [Database Schema & Data Models](#1-database-schema--data-models)
2. [Core AI & LLM Logic](#2-core-ai--llm-logic)
3. [Running Data & Business Logic](#3-running-data--business-logic)
4. [Authentication & Third-Party Integrations](#4-authentication--third-party-integrations)
5. [UI/UX User Journey](#5-uiux-user-journey)
6. [Environment Variables](#6-environment-variables)
7. [Dependencies](#7-dependencies)

---

## 1. Database Schema & Data Models

Source: `prisma/schema.prisma`

The app uses PostgreSQL with Prisma ORM. Below is every model, field, type, default, constraint, and relation.

### 1.1 User

```prisma
model User {
  id             String    @id @default(cuid())
  stravaId       String?   @unique
  email          String?   @unique
  passwordHash   String?
  accessToken    String?
  refreshToken   String?
  tokenExpiresAt DateTime?
  name           String?
  profilePicUrl  String?

  // Athlete profile
  goalRace             String?
  goalRaceDate         DateTime?
  weeklyAvailability   Int       @default(5)
  discipline           String    @default("road")   // "road" | "trail" | "ultra" | "mixed"
  preferredTerrain     String?                       // "road" | "gravel" | "technical" | "alpine" | "mixed"
  elevationComfort     String?                       // "flat" | "moderate" | "hilly" | "mountain"

  // Physical attributes
  heightCm             Float?
  weightKg             Float?
  dateOfBirth          DateTime?
  gender               String?

  // Running profile
  vo2max               Float?
  restingHeartRate     Int?
  maxHeartRate         Int?
  runningExperience    String?
  preferredUnits       String    @default("metric")
  weeklyMileage        String?   // "<20" | "20-40" | "40-60" | "60-80" | "80+"
  longestRecentRun     String?   // "<10" | "10-20" | "20-30" | "30+"
  restDays             String[]  @default([])

  // Goal details
  goalTime             String?
  secondaryGoal        String?

  createdAt      DateTime  @default(now())
  updatedAt      DateTime  @updatedAt

  // Relations
  activities     Activity[]
  trainingPlans  TrainingPlan[]
  conversations  Conversation[]
  planOutline    PlanOutline?
}
```

**Key behaviors:**
- `discipline` is derived from `preferredTerrain` on the client: road/gravel → "road", technical/alpine → "trail"
- `restDays` is a PostgreSQL text array of lowercase day names (e.g. `["monday", "sunday"]`)
- `weeklyMileage` and `longestRecentRun` are categorical string ranges, not numbers
- A user can exist with only email/password (no Strava) or can later link Strava
- `goalRace` being null triggers the onboarding flow

### 1.2 PlanOutline

```prisma
model PlanOutline {
  id          String   @id @default(cuid())
  userId      String   @unique
  totalWeeks  Int
  startMonday DateTime
  hasRaceDate Boolean
  weeks       Json     // WeekOutline[]
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  user User @relation(fields: [userId], references: [id], onDelete: Cascade)
}
```

**`weeks` JSON structure — `WeekOutline[]`:**

```typescript
interface WeekOutline {
  week: number;        // 1-indexed week number
  phase: string;       // "base" | "build" | "peak" | "taper"
  volumeKm: number;    // target weekly volume
  longRunKm: number;   // target long run distance
  keySession: string;  // "easy" | "tempo" | "intervals" | "long" | "hill_repeats" | "vertical" | "technical"
  intensity: string;   // "low" | "moderate" | "high"
  recovery: boolean;   // true = recovery week (every 4th week)
  notes: string;       // 5-10 word rationale
}
```

### 1.3 Activity

```prisma
model Activity {
  id              String   @id @default(cuid())
  stravaId        String   @unique
  userId          String
  type            String                  // "Run", "Walk", "Ride", etc.
  name            String
  distanceM       Float                   // meters
  movingTimeSec   Int                     // seconds
  elapsedTimeSec  Int
  totalElevationM Float                   // meters of elevation gain
  startDate       DateTime
  avgHeartRate    Float?
  maxHeartRate    Float?
  avgCadence      Float?
  avgPaceSekKm    Float?                  // seconds per km (converted from m/s)
  sufferScore     Int?
  rawJson         Json                    // full Strava activity JSON
  createdAt       DateTime @default(now())

  user User @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@index([userId, startDate])
}
```

### 1.4 TrainingPlan

```prisma
model TrainingPlan {
  id        String   @id @default(cuid())
  userId    String
  weekStart DateTime             // Monday of the week
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt

  sessions PlannedSession[]
  user     User @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@unique([userId, weekStart])
  @@index([userId])
}
```

### 1.5 PlannedSession

```prisma
model PlannedSession {
  id                  String   @id @default(cuid())
  planId              String
  day                 DateTime
  sessionType         String   // "easy" | "tempo" | "long" | "intervals" | "rest" | "cross" | "hill_repeats" | "vertical" | "technical" | "back_to_back_long"
  distanceKm          Float?
  durationMin         Int?
  effortLevel         String   // "easy" | "moderate" | "hard"
  description         String
  rationale           String
  status              String   @default("planned")  // "planned" | "completed" | "skipped" | "modified"
  completedActivityId String?
  targetElevationM    Float?
  terrainType         String?  // "road" | "trail" | "mixed" | "technical"
  createdAt           DateTime @default(now())
  updatedAt           DateTime @updatedAt

  steps WorkoutStep[]
  plan  TrainingPlan @relation(fields: [planId], references: [id], onDelete: Cascade)

  @@index([planId])
  @@index([planId, day, status])
}
```

### 1.6 WorkoutStep

```prisma
model WorkoutStep {
  id              String   @id @default(cuid())
  sessionId       String
  order           Int                   // 0-indexed position
  stepType        String                // "warmup" | "work" | "recovery" | "rest" | "cooldown"
  durationType    String                // "time" | "distance" | "open"
  durationValue   Float?                // seconds (if time) or meters (if distance)
  targetType      String?               // "pace" | "heartRate" | "open"
  targetValueLow  Float?                // sec/km (pace) or bpm (HR)
  targetValueHigh Float?
  repeatGroup     Int?                  // same int = grouped for repeats
  repeatCount     Int?                  // only on first step of group
  notes           String?
  createdAt       DateTime @default(now())

  session PlannedSession @relation(fields: [sessionId], references: [id], onDelete: Cascade)

  @@index([sessionId, order])
}
```

### 1.7 Conversation & Message

```prisma
model Conversation {
  id        String    @id @default(cuid())
  userId    String
  createdAt DateTime  @default(now())
  updatedAt DateTime  @updatedAt

  messages Message[]
  user     User @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@index([userId])
}

model Message {
  id             String   @id @default(cuid())
  conversationId String
  role           String   // "user" | "assistant"
  content        String   @db.Text
  activityId     String?  // links debrief messages to an activity
  createdAt      DateTime @default(now())

  conversation Conversation @relation(fields: [conversationId], references: [id], onDelete: Cascade)

  @@index([conversationId, createdAt])
  @@index([activityId])
}
```

### 1.8 Enum Value Reference

| Field | Allowed values |
|---|---|
| `sessionType` | easy, tempo, long, intervals, rest, cross, hill_repeats, vertical, technical, back_to_back_long |
| `effortLevel` | easy, moderate, hard |
| `status` | planned, completed, skipped, modified |
| `stepType` | warmup, work, recovery, rest, cooldown |
| `durationType` | time, distance, open |
| `targetType` | pace, heartRate, open, null |
| `discipline` | road, trail, ultra, mixed |
| `preferredTerrain` | road, gravel, technical, alpine, mixed |
| `elevationComfort` | flat, moderate, hilly, mountain |
| `weeklyMileage` | <20, 20-40, 40-60, 60-80, 80+ |
| `longestRecentRun` | <10, 10-20, 20-30, 30+ |
| `phase` | base, build, peak, taper |

---

## 2. Core AI & LLM Logic

Source: `lib/coach/index.ts`, `lib/coach/prompts.ts`

### 2.1 Model & SDK Configuration

```typescript
import Anthropic from "@anthropic-ai/sdk";

const anthropic = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY! });
const MODEL = "claude-sonnet-4-6";
const MAX_TOKENS = 8096;
```

### 2.2 System Prompt (Coach Persona)

```
You are an expert running coach. Your coaching philosophy is based on polarized training (80% easy, 20% hard). You are honest, direct, and evidence-based. You never give generic advice — every response is grounded in the athlete's actual training data. You always explain the *why* behind every recommendation. You are not sycophantic. If training looks off, say so.

If the athlete has no recent training data, rely on their self-reported weekly mileage and longest run. Be conservative — under-prescribe and explain you'll adjust once real data arrives.
```

### 2.3 Discipline-Specific Instructions

Appended to prompts based on `profile.discipline`:

**Road:**
```
This athlete trains for road running. Use pace-based targets with standard periodization. Allowed session types: easy | tempo | long | intervals | rest | cross.
```

**Trail:**
```
This athlete trains for trail running. Use effort-based coaching (not pace-based). Include vertical gain targets. Prescribe hill repeats, technical terrain sessions, and back-to-back long runs when appropriate. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.
```

**Ultra:**
```
This athlete trains for ultra running. Use effort-based coaching (not pace-based). Emphasise time-on-feet over distance. Include vertical gain targets, back-to-back long runs, and hiking intervals. Prescribe hill repeats and technical terrain sessions. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.
```

**Mixed:**
```
This athlete trains across road and trail. Combine pace-based targets for road sessions with effort-based coaching for trail/off-road work. Include vertical gain targets where relevant. Prescribe hill repeats and technical terrain sessions as appropriate. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.
```

### 2.4 Context Block Format

The `buildContextBlock(ctx)` function formats `AthleteContext` into a structured text block sent to every Claude call:

```
=== DISCIPLINE CONTEXT ===
{discipline instructions from 2.3}

=== ATHLETE CONTEXT ===
Name: {name}
Goal: {goalRace} ({daysToRace} days away)
Target time: {goalTime}
Secondary goal: {secondaryGoal}
Availability: {weeklyAvailability} days/week
Preferred rest days: {restDays}
Discipline: {discipline}
Preferred terrain: {preferredTerrain}
Elevation comfort: {elevationComfort}
Self-reported weekly mileage: {weeklyMileage} km
Longest recent run: {longestRecentRun} km
Experience: {runningExperience}
VO2max: {vo2max} (user-reported)
Max HR: {maxHeartRate}, Resting HR: {restingHeartRate}
Height: {heightCm}cm, Weight: {weightKg}kg, Age: {age}, Gender: {gender}

=== FITNESS SNAPSHOT ===
Estimated VDOT: {vdot}
4-week avg weekly volume: {weeklyKm4wAvg}km
ACWR: {acwr} (safe range: 0.8–1.3)
Last week intensity: {easy}% easy / {moderate}% moderate / {hard}% hard
4-week avg weekly elevation: {weeklyVertM4wAvg}m  (trail/ultra only)
Last week vert rate: {avgVertRateMHr}m/hr  (trail/ultra only)

=== RECENT TRAINING (last 8 weeks) ===
  Week of Mon Mar 03 2026: 42km over 5 runs, avg pace 5:15/km, avg HR 142, intensity 60% easy / 20% moderate / 20% hard, elevation 320m

=== PLANNED SESSIONS ===
  Mon Mar 10 2026: easy — 8km @ easy effort [planned]
  Tue Mar 11 2026: intervals — 10km @ hard effort [completed]
```

### 2.5 LLM Function Signatures

#### `generate(systemPrompt, userPrompt) → string`
Single-turn Claude call. Used for plan generation, outlines, debriefs.

#### `chatWithHistory(systemPrompt, history, userMessage) → string`
Multi-turn Claude call. Deduplicates consecutive same-role messages. Prepends `"(conversation start)"` if first message is assistant role. Sends last 10 conversation turns.

### 2.6 Plan Generation — Weekly (Single Week)

**User prompt template:**
```
{contextBlock}

Generate a training plan for this week. Return ONLY a JSON array with EXACTLY 7 sessions — one for each day of the week.

The week dates are:
Monday: 2026-03-09
Tuesday: 2026-03-10
...

IMPORTANT RULES:
- Return EXACTLY 7 sessions, one per day (Monday through Sunday)
- Use these EXACT dates for the "day" field
- The athlete trains {availDays} days/week, so include exactly {7 - availDays} rest days (sessionType "rest")
{restDayNote}

{STEPS_SCHEMA}

Each session must have:
{SESSION_SCHEMA_FIELDS}

Return only the JSON array, no prose.
```

**Expected output:** JSON array of 7 `PlannedSessionInput` objects.

**`PlannedSessionInput` type:**
```typescript
interface PlannedSessionInput {
  day: string;                    // ISO date "2026-03-09"
  sessionType: string;
  distanceKm: number | null;
  durationMin: number | null;
  effortLevel: string;
  description: string;
  rationale: string;
  steps?: WorkoutStepInput[];
  targetElevationM?: number | null;
  terrainType?: string | null;
}
```

### 2.7 Plan Generation — Multi-Week (Two-Pass)

#### Pass 1: Outline Generation

**Prompt:**
```
Generate a macro training outline for {totalWeeks} weeks.

{If race date: "This plan leads to a goal race. Structure periodization accordingly: base → build → peak → taper."}
{If no race: "This is open-ended training with no specific race. Focus on steady progression with regular recovery weeks. Stay mostly in base/build phases."}

Return ONLY a JSON array with one entry per week:
[
  {
    "week": 1,
    "phase": "base",
    "volumeKm": 35,
    "longRunKm": 14,
    "keySession": "easy",
    "intensity": "low",
    "recovery": false,
    "notes": "Establish baseline"
  }
]

Rules:
- Max 10% weekly volume increase during base/build
- Every 4th week is a recovery week (reduce volume 20-30%)
- Taper: reduce volume 20-40% over final 2-3 weeks
- keySession: the most important workout type that week
- intensity: "low" | "moderate" | "high"
- notes: 5-10 word rationale for this week

Return ONLY the JSON array, no prose.
```

#### Pass 1b: Outline Extension

When extending an existing plan, sends the existing outline summary and asks for N additional weeks continuing from where it left off.

#### Pass 2: Batch Detail Generation (4 weeks at a time)

**Prompt:**
```
You are generating detailed sessions for weeks {start}-{end} of a {total}-week plan.

=== FULL PLAN OUTLINE ===
  Week 1: base phase, 35km, key=easy, normal
  Week 2: base phase, 38km, key=easy, normal
  ...

=== WEEKS TO DETAIL ===
  === WEEK 1 (base phase) ===
  Target volume: 35km
  Long run target: 14km
  Key session: easy
  Intensity: low
  Notes: Establish baseline
  Dates:
    Monday: 2026-03-09
    Tuesday: 2026-03-10
    ...

The athlete trains {availDays} days/week, so include exactly {restDays} rest days per week.

{STEPS_SCHEMA}

Each session must have:
{SESSION_SCHEMA_FIELDS}

Generate sessions for ALL the weeks above. Return a JSON object with week numbers as keys:
{
  "1": [ ...7 sessions for week 1... ],
  "2": [ ...7 sessions... ]
}

IMPORTANT:
- Each week MUST have EXACTLY 7 sessions (one per day, Monday through Sunday)
- Use the EXACT dates provided above for each "day" field
- Return ONLY the JSON object, no prose
```

**Constants:**
- `MAX_WEEKS = 24` (total plan length cap)
- `BATCH_SIZE = 4` (weeks per LLM call)

### 2.8 Workout Steps Schema (sent to LLM)

```
Each session must include a "steps" array of structured workout steps. Rules:
- Rest days: empty steps array []
- Easy runs: single work step with pace or HR target
- Intervals: warmup step + repeat group (work + recovery steps with same repeatGroup number, repeatCount on first step of group) + cooldown step
- Tempo: warmup step + work step at tempo pace + cooldown step
- Long runs: single work step with open or easy pace target

Each step object must have:
- order: integer starting from 0
- stepType: one of "warmup" | "work" | "recovery" | "rest" | "cooldown"
- durationType: one of "time" | "distance" | "open"
- durationValue: number (seconds if time, meters if distance) or null if open
- targetType: one of "pace" | "heartRate" | "open" | null
- targetValueLow: number (sec/km or bpm) or null
- targetValueHigh: number (sec/km or bpm) or null
- repeatGroup: integer (steps with same repeatGroup are looped together) or null
- repeatCount: integer (number of repeats, only on the FIRST step of a repeat group) or null
- notes: string or null

Example interval session steps:
[
  {"order":0,"stepType":"warmup","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":130,"targetValueHigh":145,"repeatGroup":null,"repeatCount":null,"notes":"Easy jog to warm up"},
  {"order":1,"stepType":"work","durationType":"distance","durationValue":400,"targetType":"pace","targetValueLow":210,"targetValueHigh":225,"repeatGroup":1,"repeatCount":8,"notes":"400m at 5K pace"},
  {"order":2,"stepType":"recovery","durationType":"time","durationValue":90,"targetType":"open","targetValueLow":null,"targetValueHigh":null,"repeatGroup":1,"repeatCount":null,"notes":"Walk/jog recovery"},
  {"order":3,"stepType":"cooldown","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":120,"targetValueHigh":140,"repeatGroup":null,"repeatCount":null,"notes":"Easy cooldown jog"}
]
```

### 2.9 Chat (Unified Reply + Plan Delta)

**System prompt additions for chat:**
```
IMPORTANT: Match the tone and length of your reply to the athlete's message. If they say something casual like "hey" or "thanks", reply casually and briefly — one or two sentences max. Only provide detailed training analysis when the athlete asks a specific question about their training, plan, or performance. Be conversational first, coach second.

=== PLAN MODIFICATION RULES ===
If the athlete's message requires changes to their training plan, include a "planAction" field.
Only output the sessions that CHANGE. Do not repeat unchanged sessions.

planAction delta action types:
- "update": modify a session — include full session object with steps
- "delete": skip a day — athlete can't train that day
- "swap": move a session from dayA to dayB
- "noop": no plan changes needed

Locked sessions (status "completed" or "skipped") CANNOT be modified.

=== RESPONSE FORMAT ===
You MUST respond with valid JSON only. No markdown, no code fences.

{
  "reply": "your conversational response here",
  "planAction": null
}

If plan changes are needed:
{
  "reply": "your conversational response explaining the changes",
  "planAction": {
    "actions": [
      { "type": "update", "day": "2026-03-12", "session": { ...full session... } }
    ],
    "explanation": "brief explanation"
  }
}

CRITICAL: If you describe a plan change in your reply, you MUST include a planAction with the corresponding actions. NEVER say you changed the plan while returning "planAction": null.
```

**User message sent as:** `{contextBlock}\n\nAthlete says: {userMessage}`

**Response types:**

```typescript
interface ChatResult {
  reply: string;
  planDelta: PlanDelta | null;
}

interface PlanDelta {
  actions: PlanDeltaAction[];
  explanation: string;
}

type PlanDeltaAction =
  | { type: "update"; day: string; session: PlannedSessionInput }
  | { type: "delete"; day: string }
  | { type: "swap"; dayA: string; dayB: string }
  | { type: "noop" };
```

### 2.10 Coach Intro (Post-Onboarding)

**Prompt:**
```
{contextBlock}

The athlete just finished setting up their profile. Write a short, warm intro message (3-5 sentences max).

Guidelines:
- Greet them by name if available
- Briefly acknowledge their goal and current training level
- Tell them they can generate their training plan on the Plan tab whenever they're ready
- Invite them to chat first if they want to share more context
- If no recent training data exists, mention you'll be conservative initially
- Be conversational, not robotic

Return ONLY the message text, no JSON wrapping.
```

### 2.11 Post-Run Debrief

**Prompt:**
```
{contextBlock}

Latest run: "{activity.name}"
  Distance: {km}km
  Duration: {min}min
  Avg pace: {pace}/km
  Avg HR: {hr}
  Elevation: {elevation}m

Give a brief post-run debrief (3-5 sentences). Comment on how this run fits into the week's training load, what went well, and one thing to note for next time.
```

---

## 3. Running Data & Business Logic

Source: `lib/pipeline/`, `lib/strava/`, `lib/coach/persistence.ts`, `lib/coach/phases.ts`, `lib/constants/sessions.ts`

### 3.1 AthleteContext (Pipeline Output)

The `AthleteContext` interface is the mediation layer between raw data and the LLM. **No raw Strava JSON ever reaches the coach.**

```typescript
interface AthleteContext {
  profile: {
    name: string | null;
    goalRace: string | null;
    goalRaceDate: Date | null;
    goalTime: string | null;
    secondaryGoal: string | null;
    weeklyAvailability: number;
    vo2max: number | null;
    heightCm: number | null;
    weightKg: number | null;
    age: number | null;               // computed from dateOfBirth
    gender: string | null;
    restingHeartRate: number | null;
    maxHeartRate: number | null;
    runningExperience: string | null;
    discipline: string;
    preferredTerrain: string | null;
    elevationComfort: string | null;
    weeklyMileage: string | null;
    longestRecentRun: string | null;
    restDays: string[];
  };
  fitnessSnapshot: {
    vdot: number | null;
    weeklyKm4wAvg: number;
    acwr: number;
    intensityDistribution: { easy: number; moderate: number; hard: number } | null;
    weeklyVertM4wAvg: number;
    avgVertRateMHr: number | null;
  };
  recentWeeks: WeekSummary[];         // last 8 weeks
  currentPlan: PlannedSession[];
  conversationHistory: Message[];     // last 10 messages
}
```

### 3.2 Training Metrics Computation

Source: `lib/pipeline/metrics.ts`

#### `weekStart(date: Date) → Date`
Returns the Monday of the week containing `date` (UTC-aligned).

```typescript
const day = d.getUTCDay();
const diff = (day === 0 ? -6 : 1) - day;
d.setUTCDate(d.getUTCDate() + diff);
d.setUTCHours(0, 0, 0, 0);
```

#### `classifyEffort(avgHR: number | null) → "easy" | "moderate" | "hard"`

| HR range | Classification |
|---|---|
| `< 140 bpm` | easy |
| `140–164 bpm` | moderate |
| `≥ 165 bpm` | hard |
| `null` | moderate (default) |

#### `summarizeWeeks(activities, weeksBack = 8) → WeekSummary[]`

1. Filter to `type === "Run"` only
2. Filter to activities within `weeksBack * 7` days
3. Bucket by Monday-aligned week
4. Per week compute:
   - `totalDistanceKm` = sum of `distanceM / 1000`, rounded to 1 decimal
   - `totalDurationMin` = sum of `movingTimeSec / 60`, rounded to integer
   - `runCount` = number of runs
   - `avgPaceSekKm` = average of non-null `avgPaceSekKm` values, rounded to integer
   - `avgHeartRate` = average of non-null `avgHeartRate` values, rounded to integer
   - `intensityDistribution` = `{ easy: %, moderate: %, hard: % }` based on `classifyEffort` for each run
   - `elevationM` = sum of `totalElevationM`, rounded to integer
   - `avgVertRateMHr` = `elevationM / (totalDurationMin / 60)`, rounded to 1 decimal (null if no duration)
5. Return sorted by weekStart ascending

```typescript
interface WeekSummary {
  weekStart: Date;
  totalDistanceKm: number;
  totalDurationMin: number;
  runCount: number;
  avgPaceSekKm: number | null;
  avgHeartRate: number | null;
  intensityDistribution: { easy: number; moderate: number; hard: number };
  elevationM: number;
  avgVertRateMHr: number | null;
}
```

#### `rollingAvgKm(weeks, n = 4) → number`
Average `totalDistanceKm` of the last `n` weeks. Returns 0 if no weeks.

#### `acwr(weeks) → number`
Acute:Chronic Workload Ratio.
- Acute = last week's `totalDistanceKm`
- Chronic = `rollingAvgKm(weeks, 4)`
- Safe range: 0.8–1.3
- Returns 1 if chronic is 0

#### `estimateVdot(weeks) → number | null`
Rough VDOT proxy from most recent week with both pace and HR data:
```typescript
const paceMinKm = avgPaceSekKm / 60;
const hrRatio = avgHeartRate / 180;
const rawVdot = 80 / (paceMinKm * hrRatio);
return Math.round(Math.min(85, Math.max(20, rawVdot)));
```

### 3.3 Strava Data Normalization

Source: `lib/strava/normalize.ts`

Converts Strava API response to app schema:

```typescript
interface NormalizedActivity {
  stravaId: string;           // String(raw.id)
  type: string;               // raw.sport_type || raw.type
  name: string;
  distanceM: number;          // raw.distance
  movingTimeSec: number;      // raw.moving_time
  elapsedTimeSec: number;     // raw.elapsed_time
  totalElevationM: number;    // raw.total_elevation_gain
  startDate: Date;            // new Date(raw.start_date)
  avgHeartRate: number | null;
  maxHeartRate: number | null;
  avgCadence: number | null;
  avgPaceSekKm: number | null; // 1000 / raw.average_speed (m/s → sec/km)
  sufferScore: number | null;
  rawJson: Record<string, unknown>;  // full raw object
}
```

**Pace conversion:** `avgPaceSekKm = 1000 / average_speed` (where `average_speed` is in m/s).

### 3.4 Activity Sync Logic

Source: `lib/strava/sync.ts`

#### `ensureFreshToken(userId) → string`
1. Load user from DB
2. If `tokenExpiresAt > now`: return existing `accessToken`
3. Otherwise: call Strava token refresh, update DB, return new token

#### `syncActivities(userId) → number`
1. Get fresh access token
2. Find most recent activity in DB → compute `after` timestamp
3. Paginate through Strava API (50 per page)
4. For each activity:
   a. Normalize via `normalizeActivity()`
   b. Upsert in DB by `stravaId`
   c. Call `matchAndCompleteSession(activity)`
5. Stop when page returns < 50 results
6. Return total synced count

### 3.5 Session Matching (Auto-Completion)

Source: `lib/strava/session-matcher.ts`

When a Strava activity is synced, it's automatically matched to a planned session:

**Activity type → compatible session types:**

| Strava type | Compatible sessions |
|---|---|
| Run | easy, tempo, long, intervals |
| Walk | easy |
| Ride, VirtualRide, Swim, etc. | cross |
| (any unknown type) | cross |
| (rest sessions) | never matched |

**Scoring algorithm:**
```typescript
function scoreCandidate(activity, session): number {
  if (session.distanceKm !== null) {
    return 1 / (1 + Math.abs(activityKm - session.distanceKm));
  }
  if (session.durationMin !== null) {
    return 1 / (1 + Math.abs(activityMin - session.durationMin));
  }
  return 0;
}
```

**Matching process:**
1. Determine calendar day boundaries (UTC)
2. Find all planned sessions on that day with compatible session types
3. Score each candidate by distance similarity (or duration if no distance)
4. Best score wins → mark as `status: "completed"`, set `completedActivityId`

### 3.6 Plan Delta Application

Source: `lib/coach/persistence.ts`

When chat returns plan modifications:

1. Identify "locked" days (sessions with status "completed" or "skipped") — these cannot be modified
2. For each action:
   - **delete**: Set session status to "skipped"
   - **swap**: Exchange `day` values between two sessions
   - **update**: Delete existing session for that day, create new one with steps

### 3.7 Phase Computation (Legacy/Utility)

Source: `lib/coach/phases.ts`

```typescript
type Phase = "base" | "build" | "peak" | "taper";

function computePhase(weekIndex, totalWeeks): Phase {
  const pct = weekIndex / totalWeeks;
  if (pct < 0.4) return "base";
  if (pct < 0.75) return "build";
  if (pct < 0.9) return "peak";
  return "taper";
}

function isRecoveryWeek(weekIndex): boolean {
  return (weekIndex + 1) % 4 === 0;  // every 4th week
}
```

Note: Phase computation is now primarily handled by the LLM via outline generation, but these utility functions are still available.

### 3.8 Session Display Constants

Source: `lib/constants/sessions.ts`

```typescript
const SESSION_DOT: Record<string, string> = {
  easy: "bg-green-400",
  tempo: "bg-yellow-400",
  long: "bg-blue-400",
  intervals: "bg-red-400",
  rest: "bg-zinc-600",
  cross: "bg-purple-400",
  hill_repeats: "bg-amber-300",
  vertical: "bg-amber-400",
  technical: "bg-teal-400",
  back_to_back_long: "bg-indigo-400",
};

const SESSION_LABELS: Record<string, string> = {
  easy: "Easy Run",
  tempo: "Tempo",
  long: "Long Run",
  intervals: "Intervals",
  rest: "Rest Day",
  cross: "Cross-training",
  hill_repeats: "Hill Repeats",
  vertical: "Vertical",
  technical: "Technical",
  back_to_back_long: "B2B Long",
};

const SESSION_SHORT: Record<string, string> = {
  easy: "Easy",
  tempo: "Tempo",
  long: "Long",
  intervals: "Intervals",
  rest: "Rest",
  cross: "Cross",
  hill_repeats: "Hills",
  vertical: "Vert",
  technical: "Tech",
  back_to_back_long: "B2B",
};

const EFFORT_COLOR: Record<string, string> = {
  easy: "text-green-400",
  moderate: "text-yellow-400",
  hard: "text-red-400",
};

const EFFORT_BG: Record<string, string> = {
  easy: "bg-green-400/10",
  moderate: "bg-yellow-400/10",
  hard: "bg-red-400/10",
};
```

### 3.9 Pace Formatting Helper

```typescript
function formatPace(secKm: number | null): string {
  if (!secKm) return "unknown";
  const min = Math.floor(secKm / 60);
  const sec = Math.round(secKm % 60);
  return `${min}:${String(sec).padStart(2, "0")}/km`;
}
```

---

## 4. Authentication & Third-Party Integrations

### 4.1 Auth Architecture

Source: `lib/auth.ts`

**Strategy:** NextAuth.js v5 with JWT sessions and Credentials provider.

```typescript
const authConfig: NextAuthConfig = {
  providers: [
    Credentials({
      name: "credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        // 1. Find user by email
        // 2. Compare password hash with bcrypt
        // 3. Return { id, name, email } or null
      },
    }),
  ],
  callbacks: {
    jwt({ token, user }) {
      // Store user.id as token.userId
      if (user?.id) token.userId = user.id;
      return token;
    },
    session({ session, token }) {
      // Attach token.userId to session.user.id
      if (token.userId) session.user.id = token.userId as string;
      return session;
    },
    signIn() { return true; },
  },
  session: { strategy: "jwt" },
  pages: { signIn: "/connect" },
  secret: process.env.NEXTAUTH_SECRET,
};
```

**Password hashing:** bcryptjs with 12 salt rounds.

### 4.2 Sign-Up Flow

Source: `app/api/auth/signup/route.ts`

```
POST /api/auth/signup
Body: { email: string, password: string, name?: string }

Validation:
- Email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/
- Password: length >= 8
- No duplicate emails (409 Conflict)

Process:
1. bcrypt.hash(password, 12)
2. prisma.user.create({ email, passwordHash, name })
3. Return { ok: true }
```

### 4.3 Strava OAuth Integration

Source: `app/api/strava/link/route.ts`, `app/api/strava/link/callback/route.ts`

**OAuth flow is separate from auth — Strava is linked to an existing authenticated user, not used as a login provider.**

#### Initiate Link: `GET /api/strava/link`

```
Redirect to: https://www.strava.com/oauth/authorize?
  client_id={STRAVA_CLIENT_ID}
  &redirect_uri={NEXTAUTH_URL}/api/strava/link/callback
  &response_type=code
  &scope=read,activity:read_all
  &approval_prompt=auto
  &state={userId}
```

**Scopes required:** `read,activity:read_all`

#### Callback: `GET /api/strava/link/callback`

```
Query params: code, error, state

Process:
1. If error === "access_denied" → redirect /dashboard?strava_error=denied
2. Exchange code for tokens:
   POST https://www.strava.com/oauth/token
   Body: {
     client_id: STRAVA_CLIENT_ID,
     client_secret: STRAVA_CLIENT_SECRET,
     code: code,
     grant_type: "authorization_code"
   }
3. Extract: access_token, refresh_token, expires_at, athlete.id, athlete.firstname, athlete.lastname, athlete.profile
4. Check if stravaId already linked to another user:
   - If orphaned (no email): delete old user, proceed
   - If real user (has email): redirect /dashboard?strava_error=already_linked
5. Update current user:
   stravaId, accessToken, refreshToken,
   tokenExpiresAt = new Date(expires_at * 1000),
   name (if not set), profilePicUrl
6. Redirect /dashboard?strava_linked=true
```

#### Token Refresh: `lib/strava/client.ts`

```
POST https://www.strava.com/oauth/token
Body: {
  client_id: STRAVA_CLIENT_ID,
  client_secret: STRAVA_CLIENT_SECRET,
  grant_type: "refresh_token",
  refresh_token: {stored_refresh_token}
}
Response: { access_token, refresh_token, expires_at }
```

### 4.4 Strava API Client

Source: `lib/strava/client.ts`

```typescript
const STRAVA_BASE = "https://www.strava.com/api/v3";

// All requests include: Authorization: Bearer {accessToken}

getAthlete(accessToken)           → GET /athlete
getActivities(accessToken, page, perPage, after?) → GET /athlete/activities?page=&per_page=&after=
getActivity(accessToken, id)      → GET /activities/{id}
refreshAccessToken(refreshToken)  → POST /oauth/token
```

**Rate limits:** 100 requests/15 min, 1000 requests/day.

### 4.5 Strava Webhook

Source: `app/api/strava/webhook/route.ts`

#### Verification: `GET /api/strava/webhook`
```
Query: hub.mode, hub.verify_token, hub.challenge
Validation: hub.mode === "subscribe" && hub.verify_token === STRAVA_WEBHOOK_VERIFY_TOKEN
Response: { "hub.challenge": challenge }
```

#### Event Processing: `POST /api/strava/webhook`
```
Body: { object_type, aspect_type, object_id, owner_id, ... }

Only processes: object_type === "activity" && aspect_type === "create"

Flow:
1. Find user by stravaId (owner_id)
2. Refresh token if needed
3. Fetch full activity from Strava API
4. Normalize and upsert in DB
5. Match to planned session (auto-complete)
6. If type === "Run": generate post-run debrief via Claude
7. Save debrief as assistant message linked to activityId
```

### 4.6 Strava Disconnect

Source: `app/api/athlete/strava/disconnect/route.ts`

```
POST /api/athlete/strava/disconnect
Auth: Required

Process:
1. Update user: set stravaId, accessToken, refreshToken, tokenExpiresAt all to null
2. Return { ok: true }
```

---

## 5. UI/UX User Journey

### 5.1 Screen Map

```
/                     → Redirects to /connect
/connect              → Sign In / Sign Up page
/dashboard            → Main app (tabs: Plan, Coach, Activities)
  └ ProfileSetup      → Onboarding overlay (if goalRace is null)
  └ Plan tab          → MonthlyCalendar + TrainingMetrics
  └ Coach tab         → ChatPanel (full-height chat)
  └ Activities tab    → ActivityList
  └ Profile overlay   → ProfilePage (edit profile, link Strava)
```

### 5.2 Landing / Auth Screen (`/connect`)

**Component:** `ConnectPage` (client component)

- Toggle between Sign In / Sign Up modes
- Sign Up fields: Name, Email, Password (min 8 chars)
- Sign In fields: Email, Password
- On success: redirect to `/dashboard`
- Branding: "ar" logo mark, "artificial runner" title, "AI coaching powered by your training data" subtitle
- Bottom feature cards: Sync (Auto-import runs), Plan (Weekly training), Coach (Chat with AI)

### 5.3 Onboarding (`ProfileSetup`)

**Trigger:** `user.goalRace === null` on dashboard load

**Fields (in order):**

1. **Terrain** — 4 buttons: Road, Gravel, Technical, Alpine
2. **Elevation** — 4 buttons: Flat, Moderate, Hilly, Mountain (toggle on/off)
3. **Goal** — Dynamic presets based on terrain:
   - Road: Marathon, Half Marathon, 10K, 5K, General fitness, Get faster, Stay consistent
   - Gravel: Marathon, Half Marathon, 50K, General fitness, Get faster, Stay consistent
   - Technical: Trail marathon, 50K, 100K, Vertical KM, General fitness, Get faster
   - Alpine: Sky race, Vertical KM, 50K, 100K, 100-mile, General fitness
   - Plus "Other..." option for custom goal text input
4. **Target date** — Date picker (required if goal is a race distance, optional otherwise)
5. **Weekly mileage** — 5 buttons: <20 km, 20-40 km, 40-60 km, 60-80 km, 80+ km
6. **Longest recent run** — 4 buttons: <10 km, 10-20 km, 20-30 km, 30+ km
7. **Rest days** — 7 toggle buttons: Mon–Sun (multi-select)
8. **Days per week** — 6 buttons: 2, 3, 4, 5, 6, 7

**Race goals per terrain (require date):**
- Road: Marathon, Half Marathon, 10K, 5K
- Gravel: Marathon, Half Marathon, 50K
- Technical: Trail marathon, 50K, 100K, Vertical KM
- Alpine: Sky race, Vertical KM, 50K, 100K, 100-mile

**Submit action:**
1. PATCH `/api/athlete/profile` with all fields
2. Fire-and-forget POST `/api/coach/intro` (generates welcome message)
3. `router.refresh()` → dashboard renders with tabs

### 5.4 Dashboard Shell

**Component:** `DashboardShell`

**Header:**
- Left: "ar" logo + "artificial runner" text (or back arrow + "Profile" if profile page is open)
- Center: Tab navigation — Plan, Coach (with unread dot), Activities
- Right: Avatar menu (profile pic, name, "Profile" link, "Sign out")

**State management:**
- `activeTab`: "plan" | "coach" | "activities"
- `showProfile`: boolean overlay
- `planRefreshKey`: incremented when chat modifies plan → triggers MonthlyCalendar refetch
- `hasUnreadCoach`: true if last message is from assistant and user hasn't visited Coach tab

**Strava link return handling:**
- If URL has `?strava_linked=true` or `?strava_error=*` → open profile page, clean URL

### 5.5 Plan Tab (`MonthlyCalendar`)

- Month-based calendar view, Monday-aligned weeks
- Navigation: prev/next month arrows
- Each day cell shows:
  - Color-coded dot by session type (see SESSION_DOT colors in §3.8)
  - Short session label (see SESSION_SHORT in §3.8)
- Click a day → expands to show session detail:
  - Session type label, effort level (color-coded)
  - Distance or duration target
  - Description and rationale
  - Workout steps (via `WorkoutSteps` component)
  - If completed: link to activity debrief
- "Generate Plan" button triggers POST `/api/coach/plan/generate-multi`
- "Extend Plan" button for adding more weeks

**`TrainingMetrics`** shows below the calendar:
- Phase timeline (colored bar: base=blue, build=yellow, peak=red, taper=green) — only if race date exists
- "Now" marker on timeline
- Weekly volume bar chart
- Effort distribution (easy/moderate/hard %)
- Session type mix

### 5.6 Coach Tab (`ChatPanel`)

- Full-height message interface (fills viewport below header)
- Messages: user on right (white on zinc-800), assistant on left (zinc-300 on zinc-900)
- Input form at bottom: text input + send button
- Auto-scrolls to newest message on load and new message
- On send:
  1. Optimistically add user message to UI
  2. POST `/api/coach/chat` with `{ message }`
  3. Append assistant reply
  4. If `planUpdated: true` → call `onPlanUpdated()` to refresh calendar
- Load initial messages via GET `/api/coach/chat`

### 5.7 Activities Tab (`ActivityList`)

- List of last 50 Strava activities (GET `/api/athlete/activities`)
- Each row shows: date, name, type, distance (km), time, pace, HR, elevation
- Includes mini polyline map if `rawJson.map.summary_polyline` exists
- Click activity → shows coach debrief (GET `/api/coach/debrief?activityId=`)

### 5.8 Profile Page (`ProfilePage`)

- Full profile editor (all fields from onboarding plus physical attributes)
- Strava connection section:
  - If not connected: "Connect Strava" button (orange #FC4C02) → GET `/api/strava/link`
  - If connected: Shows Strava athlete name, "Sync Activities" button, "Disconnect" option
- Save changes: PATCH `/api/athlete/profile`

### 5.9 Design System

- **Background:** zinc-950 (near-black)
- **Text:** white primary, zinc-400/zinc-500 secondary
- **Cards/inputs:** zinc-900, border zinc-800
- **Active states:** white bg with zinc-950 text
- **Accent:** white on zinc-950 (not colored — minimal)
- **Strava buttons only:** #FC4C02 (Strava orange)
- **Logo:** "ar" text mark in white rounded square
- **Typography:** System font stack, semibold headings, tracking-tight
- **Corners:** rounded-xl (12px) for buttons/cards, rounded-lg for smaller elements
- **Spacing:** Tailwind scale, generally px-4/px-6 padding

### 5.10 Navigation Flow Diagram

```
App Launch
    │
    ▼
/ (redirect)
    │
    ▼
/connect ──── Sign Up ──── POST /api/auth/signup
    │                           │
    │                           ▼
    └── Sign In ──── signIn("credentials")
                         │
                         ▼
                    /dashboard
                         │
                    ┌────┴────┐
                    │         │
             goalRace?     goalRace ✓
             = null           │
                │         ┌───┴───┐───────────┐
                ▼         ▼       ▼           ▼
          ProfileSetup  Plan    Coach    Activities
                │         │       │           │
                │         │       │       click activity
                │         │       │           │
                │     Generate  Send msg   View debrief
                │      Plan      │
                │         │    plan delta?
                │         │      │
                ▼         ▼      ▼
           Save profile  Calendar updates
                │
                ▼
           Coach intro generated
                │
                ▼
           Dashboard (tabs)
```

---

## 6. Environment Variables

```
# Database
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Auth
NEXTAUTH_SECRET=<random-secret>
NEXTAUTH_URL=http://localhost:3000    # or production URL

# Strava OAuth
STRAVA_CLIENT_ID=<from-strava-api-settings>
STRAVA_CLIENT_SECRET=<from-strava-api-settings>
STRAVA_WEBHOOK_VERIFY_TOKEN=<your-custom-token-for-webhook-verification>

# AI
ANTHROPIC_API_KEY=<anthropic-api-key>
```

---

## 7. Dependencies

Source: `package.json`

### Runtime

| Package | Version | Purpose |
|---|---|---|
| next | 15.3.3 | Framework |
| react / react-dom | 19.1.0 | UI |
| next-auth | 5.0.0-beta.25 | Authentication |
| @anthropic-ai/sdk | 0.78.0 | Claude API client |
| @prisma/client | 7.4.2 | Database ORM |
| @prisma/adapter-pg | 7.4.2 | PostgreSQL adapter |
| pg | 8.20.0 | PostgreSQL driver |
| bcryptjs | 3.0.3 | Password hashing |
| zod | 4.3.6 | Runtime validation |
| tailwindcss | 4.1.8 | Styling |

### Dev

| Package | Version | Purpose |
|---|---|---|
| typescript | 5.x | Type checking |
| vitest | 3.2.1 | Unit testing |
| @playwright/test | (dev) | E2E testing |
| prisma | 7.4.2 | Schema management |
| eslint | 9.x | Linting |

---

## API Route Summary

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/auth/signup` | Create account |
| GET/POST | `/api/auth/[...nextauth]` | NextAuth handlers |
| GET | `/api/athlete/profile` | Get user profile |
| PATCH | `/api/athlete/profile` | Update user profile |
| GET | `/api/athlete/activities` | List activities (last 50) |
| POST | `/api/athlete/strava/disconnect` | Unlink Strava |
| GET | `/api/strava/link` | Initiate Strava OAuth |
| GET | `/api/strava/link/callback` | Strava OAuth callback |
| POST | `/api/strava/sync` | Manual activity sync |
| GET/POST | `/api/strava/webhook` | Strava webhook |
| GET | `/api/coach/chat` | Get conversation history |
| POST | `/api/coach/chat` | Send message + get reply |
| GET | `/api/coach/plan` | Get plan + outline |
| POST | `/api/coach/plan` | Generate single-week plan |
| POST | `/api/coach/plan/generate-multi` | Generate multi-week plan (2-pass) |
| POST | `/api/coach/intro` | Generate welcome message |
| GET | `/api/coach/debrief` | Get post-run debrief |
