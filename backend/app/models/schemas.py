from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


def to_camel(s: str) -> str:
    parts = s.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


# ── Enums as literals ──────────────────────────────────────────────────────

SessionType = Literal[
    "easy", "tempo", "long", "intervals", "rest", "cross",
    "hill_repeats", "vertical", "technical", "back_to_back_long",
]
EffortLevel = Literal["easy", "moderate", "hard"]
SessionStatus = Literal["planned", "completed", "skipped", "modified"]
StepType = Literal["warmup", "work", "recovery", "rest", "cooldown"]
DurationType = Literal["time", "distance", "open"]
TargetType = Literal["pace", "heartRate", "open"] | None
Discipline = Literal["road", "trail", "ultra", "mixed"]
PreferredTerrain = Literal["road", "gravel", "technical", "alpine", "mixed"]
ElevationComfort = Literal["flat", "moderate", "hilly", "mountain"]
WeeklyMileage = Literal["<20", "20-40", "40-60", "60-80", "80+"]
LongestRecentRun = Literal["<10", "10-20", "20-30", "30+"]
Phase = Literal["base", "build", "peak", "taper"]
MessageRole = Literal["user", "assistant"]


# ── Database models ─────────────────────────────────────────────────────────

class Profile(CamelModel):
    id: str
    name: str | None = None
    profile_pic_url: str | None = None
    goal_race: str | None = None
    goal_race_date: date | None = None
    weekly_availability: int = 5
    discipline: Discipline = "road"
    preferred_terrain: PreferredTerrain | None = None
    elevation_comfort: ElevationComfort | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    vo2max: float | None = None
    resting_heart_rate: int | None = None
    max_heart_rate: int | None = None
    running_experience: str | None = None
    preferred_units: str = "metric"
    weekly_mileage: WeeklyMileage | None = None
    longest_recent_run: LongestRecentRun | None = None
    rest_days: list[str] = []
    goal_time: str | None = None
    secondary_goal: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProfileUpdate(CamelModel):
    name: str | None = None
    goal_race: str | None = None
    goal_race_date: date | None = None
    weekly_availability: int | None = None
    discipline: Discipline | None = None
    preferred_terrain: PreferredTerrain | None = None
    elevation_comfort: ElevationComfort | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    vo2max: float | None = None
    resting_heart_rate: int | None = None
    max_heart_rate: int | None = None
    running_experience: str | None = None
    preferred_units: str | None = None
    weekly_mileage: WeeklyMileage | None = None
    longest_recent_run: LongestRecentRun | None = None
    rest_days: list[str] | None = None
    goal_time: str | None = None
    secondary_goal: str | None = None


class WeekOutline(CamelModel):
    week: int
    phase: Phase
    volume_km: float
    long_run_km: float
    key_session: str
    intensity: Literal["low", "moderate", "high"]
    recovery: bool
    notes: str


class PlanOutline(CamelModel):
    id: str
    user_id: str
    total_weeks: int
    start_monday: date
    has_race_date: bool
    weeks: list[WeekOutline]
    created_at: datetime | None = None
    updated_at: datetime | None = None


class Activity(CamelModel):
    id: str
    strava_id: str
    user_id: str
    type: str
    name: str
    distance_m: float
    moving_time_sec: int
    elapsed_time_sec: int
    total_elevation_m: float
    start_date: datetime
    avg_heart_rate: float | None = None
    max_heart_rate: float | None = None
    avg_cadence: float | None = None
    avg_pace_sek_km: float | None = None
    suffer_score: int | None = None
    raw_json: dict = {}
    created_at: datetime | None = None


class WorkoutStep(CamelModel):
    id: str
    session_id: str
    order: int
    step_type: StepType
    duration_type: DurationType
    duration_value: float | None = None
    target_type: TargetType = None
    target_value_low: float | None = None
    target_value_high: float | None = None
    repeat_group: int | None = None
    repeat_count: int | None = None
    notes: str | None = None
    created_at: datetime | None = None


class PlannedSession(CamelModel):
    id: str
    plan_id: str
    day: date
    session_type: SessionType
    distance_km: float | None = None
    duration_min: int | None = None
    effort_level: EffortLevel = "easy"
    description: str = ""
    rationale: str = ""
    status: SessionStatus = "planned"
    completed_activity_id: str | None = None
    target_elevation_m: float | None = None
    terrain_type: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    steps: list[WorkoutStep] = []


class TrainingPlan(CamelModel):
    id: str
    user_id: str
    week_start: date
    created_at: datetime | None = None
    updated_at: datetime | None = None
    sessions: list[PlannedSession] = []


class Message(CamelModel):
    id: str
    conversation_id: str
    role: MessageRole
    content: str
    activity_id: str | None = None
    created_at: datetime | None = None


class Conversation(CamelModel):
    id: str
    user_id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    messages: list[Message] = []


# ── LLM I/O types ──────────────────────────────────────────────────────────

class WorkoutStepInput(CamelModel):
    order: int
    step_type: StepType
    duration_type: DurationType
    duration_value: float | None = None
    target_type: TargetType = None
    target_value_low: float | None = None
    target_value_high: float | None = None
    repeat_group: int | None = None
    repeat_count: int | None = None
    notes: str | None = None


class PlannedSessionInput(CamelModel):
    day: str  # ISO date
    session_type: SessionType
    distance_km: float | None = None
    duration_min: int | None = None
    effort_level: EffortLevel
    description: str
    rationale: str
    steps: list[WorkoutStepInput] = []
    target_elevation_m: float | None = None
    terrain_type: str | None = None


class PlanDeltaAction(CamelModel):
    type: Literal["update", "delete", "swap", "noop"]
    day: str | None = None
    day_a: str | None = None
    day_b: str | None = None
    session: PlannedSessionInput | None = None


class PlanDelta(CamelModel):
    actions: list[PlanDeltaAction]
    explanation: str


class ChatResult(CamelModel):
    reply: str
    plan_delta: PlanDelta | None = None


class ChatRequest(CamelModel):
    message: str


class GenerateMultiRequest(CamelModel):
    weeks: int | None = None


# ── Pipeline types ──────────────────────────────────────────────────────────

class IntensityDistribution(BaseModel):
    easy: float
    moderate: float
    hard: float


class FitnessSnapshot(BaseModel):
    vdot: float | None = None
    weekly_km_4w_avg: float = 0
    acwr: float = 1.0
    intensity_distribution: IntensityDistribution | None = None
    weekly_vert_m_4w_avg: float = 0
    avg_vert_rate_m_hr: float | None = None


class AthleteProfile(BaseModel):
    name: str | None = None
    goal_race: str | None = None
    goal_race_date: date | None = None
    goal_time: str | None = None
    secondary_goal: str | None = None
    weekly_availability: int = 5
    vo2max: float | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    age: int | None = None
    gender: str | None = None
    resting_heart_rate: int | None = None
    max_heart_rate: int | None = None
    running_experience: str | None = None
    discipline: Discipline = "road"
    preferred_terrain: PreferredTerrain | None = None
    elevation_comfort: ElevationComfort | None = None
    weekly_mileage: WeeklyMileage | None = None
    longest_recent_run: LongestRecentRun | None = None
    rest_days: list[str] = []


class WeekSummary(BaseModel):
    week_start: date
    total_distance_km: float
    total_duration_min: int
    run_count: int
    avg_pace_sek_km: float | None = None
    avg_heart_rate: float | None = None
    intensity_distribution: IntensityDistribution
    elevation_m: float
    avg_vert_rate_m_hr: float | None = None


class AthleteContext(BaseModel):
    profile: AthleteProfile
    fitness_snapshot: FitnessSnapshot
    recent_weeks: list[WeekSummary]
    current_plan: list[PlannedSession]
    conversation_history: list[Message]


class NormalizedActivity(BaseModel):
    strava_id: str
    type: str
    name: str
    distance_m: float
    moving_time_sec: int
    elapsed_time_sec: int
    total_elevation_m: float
    start_date: datetime
    avg_heart_rate: float | None = None
    max_heart_rate: float | None = None
    avg_cadence: float | None = None
    avg_pace_sek_km: float | None = None
    suffer_score: int | None = None
    raw_json: dict = {}
