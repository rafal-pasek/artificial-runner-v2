-- Enable RLS on all tables
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_outlines ENABLE ROW LEVEL SECURITY;
ALTER TABLE activities ENABLE ROW LEVEL SECURITY;
ALTER TABLE training_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE planned_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE workout_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;

-- Profiles
CREATE POLICY profiles_select ON profiles FOR SELECT USING (id = auth.uid());
CREATE POLICY profiles_update ON profiles FOR UPDATE USING (id = auth.uid());

-- Plan outlines
CREATE POLICY plan_outlines_select ON plan_outlines FOR SELECT USING (user_id = auth.uid());
CREATE POLICY plan_outlines_all ON plan_outlines FOR ALL USING (user_id = auth.uid());

-- Activities
CREATE POLICY activities_select ON activities FOR SELECT USING (user_id = auth.uid());
CREATE POLICY activities_all ON activities FOR ALL USING (user_id = auth.uid());

-- Training plans
CREATE POLICY training_plans_select ON training_plans FOR SELECT USING (user_id = auth.uid());
CREATE POLICY training_plans_all ON training_plans FOR ALL USING (user_id = auth.uid());

-- Planned sessions (via plan ownership)
CREATE POLICY planned_sessions_select ON planned_sessions FOR SELECT
    USING (plan_id IN (SELECT id FROM training_plans WHERE user_id = auth.uid()));
CREATE POLICY planned_sessions_all ON planned_sessions FOR ALL
    USING (plan_id IN (SELECT id FROM training_plans WHERE user_id = auth.uid()));

-- Workout steps (via session -> plan ownership)
CREATE POLICY workout_steps_select ON workout_steps FOR SELECT
    USING (session_id IN (
        SELECT ps.id FROM planned_sessions ps
        JOIN training_plans tp ON ps.plan_id = tp.id
        WHERE tp.user_id = auth.uid()
    ));
CREATE POLICY workout_steps_all ON workout_steps FOR ALL
    USING (session_id IN (
        SELECT ps.id FROM planned_sessions ps
        JOIN training_plans tp ON ps.plan_id = tp.id
        WHERE tp.user_id = auth.uid()
    ));

-- Conversations
CREATE POLICY conversations_select ON conversations FOR SELECT USING (user_id = auth.uid());
CREATE POLICY conversations_all ON conversations FOR ALL USING (user_id = auth.uid());

-- Messages (via conversation ownership)
CREATE POLICY messages_select ON messages FOR SELECT
    USING (conversation_id IN (SELECT id FROM conversations WHERE user_id = auth.uid()));
CREATE POLICY messages_all ON messages FOR ALL
    USING (conversation_id IN (SELECT id FROM conversations WHERE user_id = auth.uid()));
