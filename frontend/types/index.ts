// ─── Enum-like union types ───────────────────────────────────────────────────

export type SessionType =
  | "easy"
  | "tempo"
  | "long"
  | "intervals"
  | "rest"
  | "cross"
  | "hill_repeats"
  | "vertical"
  | "technical"
  | "back_to_back_long";

export type EffortLevel = "easy" | "moderate" | "hard";

export type SessionStatus = "planned" | "completed" | "skipped" | "modified";

export type StepType = "warmup" | "work" | "recovery" | "rest" | "cooldown";

export type DurationType = "time" | "distance" | "open";

export type TargetType = "pace" | "heartRate" | "open" | null;

export type Discipline = "road" | "trail" | "ultra" | "mixed";

export type PreferredTerrain =
  | "road"
  | "gravel"
  | "technical"
  | "alpine"
  | "mixed";

export type ElevationComfort = "flat" | "moderate" | "hilly" | "mountain";

export type WeeklyMileage = "<20" | "20-40" | "40-60" | "60-80" | "80+";

export type LongestRecentRun = "<10" | "10-20" | "20-30" | "30+";

export type Phase = "base" | "build" | "peak" | "taper";

export type MessageRole = "user" | "assistant";

// ─── Database models ─────────────────────────────────────────────────────────

export interface User {
  id: string;
  stravaId: string | null;
  email: string | null;
  passwordHash: string | null;
  accessToken: string | null;
  refreshToken: string | null;
  tokenExpiresAt: string | null; // ISO date string

  // Athlete profile
  goalRace: string | null;
  goalRaceDate: string | null; // ISO date string
  weeklyAvailability: number;
  discipline: Discipline;
  preferredTerrain: PreferredTerrain | null;
  elevationComfort: ElevationComfort | null;

  // Physical attributes
  heightCm: number | null;
  weightKg: number | null;
  dateOfBirth: string | null; // ISO date string
  gender: string | null;

  // Running profile
  vo2max: number | null;
  restingHeartRate: number | null;
  maxHeartRate: number | null;
  runningExperience: string | null;
  preferredUnits: string;
  weeklyMileage: WeeklyMileage | null;
  longestRecentRun: LongestRecentRun | null;
  restDays: string[];

  // Goal details
  goalTime: string | null;
  secondaryGoal: string | null;

  createdAt: string; // ISO date string
  updatedAt: string;
}

export interface PlanOutline {
  id: string;
  userId: string;
  totalWeeks: number;
  startMonday: string; // ISO date string
  hasRaceDate: boolean;
  weeks: WeekOutline[];
  createdAt: string;
  updatedAt: string;
}

export interface WeekOutline {
  week: number;
  phase: Phase;
  volumeKm: number;
  longRunKm: number;
  keySession: string;
  intensity: "low" | "moderate" | "high";
  recovery: boolean;
  notes: string;
}

export interface Activity {
  id: string;
  stravaId: string;
  userId: string;
  type: string;
  name: string;
  distanceM: number;
  movingTimeSec: number;
  elapsedTimeSec: number;
  totalElevationM: number;
  startDate: string; // ISO date string
  avgHeartRate: number | null;
  maxHeartRate: number | null;
  avgCadence: number | null;
  avgPaceSekKm: number | null;
  sufferScore: number | null;
  rawJson: Record<string, unknown>;
  createdAt: string;
}

export interface TrainingPlan {
  id: string;
  userId: string;
  weekStart: string; // ISO date string
  createdAt: string;
  updatedAt: string;
  sessions: PlannedSession[];
}

export interface PlannedSession {
  id: string;
  planId: string;
  day: string; // ISO date string
  sessionType: SessionType;
  distanceKm: number | null;
  durationMin: number | null;
  effortLevel: EffortLevel;
  description: string;
  rationale: string;
  status: SessionStatus;
  completedActivityId: string | null;
  targetElevationM: number | null;
  terrainType: string | null;
  createdAt: string;
  updatedAt: string;
  steps: WorkoutStep[];
}

export interface WorkoutStep {
  id: string;
  sessionId: string;
  order: number;
  stepType: StepType;
  durationType: DurationType;
  durationValue: number | null;
  targetType: TargetType;
  targetValueLow: number | null;
  targetValueHigh: number | null;
  repeatGroup: number | null;
  repeatCount: number | null;
  notes: string | null;
  createdAt: string;
}

export interface Conversation {
  id: string;
  userId: string;
  createdAt: string;
  updatedAt: string;
  messages: Message[];
}

export interface Message {
  id: string;
  conversationId: string;
  role: MessageRole;
  content: string;
  activityId: string | null;
  createdAt: string;
}

// ─── LLM input/output types ─────────────────────────────────────────────────

export interface PlannedSessionInput {
  day: string; // ISO date "2026-03-09"
  sessionType: SessionType;
  distanceKm: number | null;
  durationMin: number | null;
  effortLevel: EffortLevel;
  description: string;
  rationale: string;
  steps?: WorkoutStepInput[];
  targetElevationM?: number | null;
  terrainType?: string | null;
}

export interface WorkoutStepInput {
  order: number;
  stepType: StepType;
  durationType: DurationType;
  durationValue: number | null;
  targetType: TargetType;
  targetValueLow: number | null;
  targetValueHigh: number | null;
  repeatGroup: number | null;
  repeatCount: number | null;
  notes: string | null;
}

export interface ChatResult {
  reply: string;
  planDelta: PlanDelta | null;
}

export interface PlanDelta {
  actions: PlanDeltaAction[];
  explanation: string;
}

export type PlanDeltaAction =
  | { type: "update"; day: string; session: PlannedSessionInput }
  | { type: "delete"; day: string }
  | { type: "swap"; dayA: string; dayB: string }
  | { type: "noop" };

// ─── Pipeline types ──────────────────────────────────────────────────────────

export interface AthleteContext {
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
    age: number | null;
    gender: string | null;
    restingHeartRate: number | null;
    maxHeartRate: number | null;
    runningExperience: string | null;
    discipline: Discipline;
    preferredTerrain: PreferredTerrain | null;
    elevationComfort: ElevationComfort | null;
    weeklyMileage: WeeklyMileage | null;
    longestRecentRun: LongestRecentRun | null;
    restDays: string[];
  };
  fitnessSnapshot: {
    vdot: number | null;
    weeklyKm4wAvg: number;
    acwr: number;
    intensityDistribution: {
      easy: number;
      moderate: number;
      hard: number;
    } | null;
    weeklyVertM4wAvg: number;
    avgVertRateMHr: number | null;
  };
  recentWeeks: WeekSummary[];
  currentPlan: PlannedSession[];
  conversationHistory: Message[];
}

export interface WeekSummary {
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

// ─── Strava normalization ────────────────────────────────────────────────────

export interface NormalizedActivity {
  stravaId: string;
  type: string;
  name: string;
  distanceM: number;
  movingTimeSec: number;
  elapsedTimeSec: number;
  totalElevationM: number;
  startDate: Date;
  avgHeartRate: number | null;
  maxHeartRate: number | null;
  avgCadence: number | null;
  avgPaceSekKm: number | null;
  sufferScore: number | null;
  rawJson: Record<string, unknown>;
}
