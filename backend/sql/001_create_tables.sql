-- Profiles: mirrors athlete data from Supabase auth + onboarding fields
CREATE TABLE IF NOT EXISTS profiles (
    id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    name            TEXT,
    profile_pic_url TEXT,

    -- Athlete profile
    goal_race           TEXT,
    goal_race_date      DATE,
    weekly_availability INT NOT NULL DEFAULT 5,
    discipline          TEXT NOT NULL DEFAULT 'road',
    preferred_terrain   TEXT,
    elevation_comfort   TEXT,

    -- Physical attributes
    height_cm       REAL,
    weight_kg       REAL,
    date_of_birth   DATE,
    gender          TEXT,

    -- Running profile
    vo2max              REAL,
    resting_heart_rate  INT,
    max_heart_rate      INT,
    running_experience  TEXT,
    preferred_units     TEXT NOT NULL DEFAULT 'metric',
    weekly_mileage      TEXT,
    longest_recent_run  TEXT,
    rest_days           TEXT[] NOT NULL DEFAULT '{}',

    -- Goal details
    goal_time       TEXT,
    secondary_goal  TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Auto-create profile when a new auth user is created
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, name)
    VALUES (NEW.id, NEW.raw_user_meta_data ->> 'name')
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Updated_at trigger
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER profiles_updated_at
    BEFORE UPDATE ON profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Plan outlines
CREATE TABLE IF NOT EXISTS plan_outlines (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    total_weeks  INT NOT NULL,
    start_monday DATE NOT NULL,
    has_race_date BOOLEAN NOT NULL DEFAULT false,
    weeks        JSONB NOT NULL DEFAULT '[]',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_plan_outlines_user ON plan_outlines(user_id);

CREATE TRIGGER plan_outlines_updated_at
    BEFORE UPDATE ON plan_outlines
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Activities
CREATE TABLE IF NOT EXISTS activities (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    strava_id         TEXT NOT NULL UNIQUE,
    user_id           UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    type              TEXT NOT NULL,
    name              TEXT NOT NULL,
    distance_m        REAL NOT NULL,
    moving_time_sec   INT NOT NULL,
    elapsed_time_sec  INT NOT NULL,
    total_elevation_m REAL NOT NULL DEFAULT 0,
    start_date        TIMESTAMPTZ NOT NULL,
    avg_heart_rate    REAL,
    max_heart_rate    REAL,
    avg_cadence       REAL,
    avg_pace_sek_km   REAL,
    suffer_score      INT,
    raw_json          JSONB NOT NULL DEFAULT '{}',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_activities_user_date ON activities(user_id, start_date);

-- Training plans
CREATE TABLE IF NOT EXISTS training_plans (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    week_start DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(user_id, week_start)
);

CREATE INDEX IF NOT EXISTS idx_training_plans_user ON training_plans(user_id);

CREATE TRIGGER training_plans_updated_at
    BEFORE UPDATE ON training_plans
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Planned sessions
CREATE TABLE IF NOT EXISTS planned_sessions (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id               UUID NOT NULL REFERENCES training_plans(id) ON DELETE CASCADE,
    day                   DATE NOT NULL,
    session_type          TEXT NOT NULL,
    distance_km           REAL,
    duration_min          INT,
    effort_level          TEXT NOT NULL DEFAULT 'easy',
    description           TEXT NOT NULL DEFAULT '',
    rationale             TEXT NOT NULL DEFAULT '',
    status                TEXT NOT NULL DEFAULT 'planned',
    completed_activity_id UUID REFERENCES activities(id) ON DELETE SET NULL,
    target_elevation_m    REAL,
    terrain_type          TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_planned_sessions_plan ON planned_sessions(plan_id);
CREATE INDEX IF NOT EXISTS idx_planned_sessions_plan_day ON planned_sessions(plan_id, day, status);

CREATE TRIGGER planned_sessions_updated_at
    BEFORE UPDATE ON planned_sessions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Workout steps
CREATE TABLE IF NOT EXISTS workout_steps (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id       UUID NOT NULL REFERENCES planned_sessions(id) ON DELETE CASCADE,
    "order"          INT NOT NULL,
    step_type        TEXT NOT NULL,
    duration_type    TEXT NOT NULL,
    duration_value   REAL,
    target_type      TEXT,
    target_value_low REAL,
    target_value_high REAL,
    repeat_group     INT,
    repeat_count     INT,
    notes            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_workout_steps_session ON workout_steps(session_id, "order");

-- Conversations
CREATE TABLE IF NOT EXISTS conversations (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id);

CREATE TRIGGER conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Messages
CREATE TABLE IF NOT EXISTS messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,
    content         TEXT NOT NULL,
    activity_id     UUID REFERENCES activities(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_messages_conv_date ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_messages_activity ON messages(activity_id);
