import type { Message, ChatResult, TrainingPlan, PlanOutline } from "@/types";
import { supabase } from "@/lib/supabase";

const API_BASE = process.env.EXPO_PUBLIC_API_BASE_URL;

async function authHeaders(): Promise<Record<string, string>> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session?.access_token) throw new Error("Not authenticated");
  return {
    Authorization: `Bearer ${session.access_token}`,
    "Content-Type": "application/json",
  };
}

/**
 * Fetch conversation history (last messages).
 * Maps to: GET /api/coach/chat
 */
export async function getConversation(): Promise<Message[]> {
  const res = await fetch(`${API_BASE}/api/coach/chat`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch conversation");
  return res.json();
}

/**
 * Send a message to the AI coach and get a reply (may include plan deltas).
 * Maps to: POST /api/coach/chat
 */
export async function sendMessage(message: string): Promise<ChatResult> {
  const url = `${API_BASE}/api/coach/chat`;
  console.log("sendMessage URL:", url);
  const res = await fetch(url, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify({ message }),
  });
  if (!res.ok) {
    const text = await res.text();
    console.error("sendMessage failed:", res.status, text);
    throw new Error(`Failed: ${res.status} ${text}`);
  }
  return res.json();
}

/**
 * Fetch the current training plan and outline.
 * Maps to: GET /api/coach/plan
 */
export async function getPlan(): Promise<{
  plan: TrainingPlan[];
  outline: PlanOutline | null;
}> {
  const res = await fetch(`${API_BASE}/api/coach/plan`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch plan");
  return res.json();
}

/**
 * Generate a single-week training plan.
 * Maps to: POST /api/coach/plan
 */
export async function generateTrainingPlan(): Promise<TrainingPlan> {
  const res = await fetch(`${API_BASE}/api/coach/plan`, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to generate plan");
  return res.json();
}

/**
 * Generate a multi-week training plan (two-pass: outline then detail).
 * Maps to: POST /api/coach/plan/generate-multi
 */
export async function generateMultiWeekPlan(
  weeks?: number
): Promise<TrainingPlan[]> {
  const res = await fetch(`${API_BASE}/api/coach/plan/generate-multi`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(weeks ? { weeks } : {}),
  });
  if (!res.ok) throw new Error("Failed to generate multi-week plan");
  return res.json();
}

/**
 * Generate the coach's welcome/intro message after onboarding.
 * Maps to: POST /api/coach/intro
 */
export async function generateCoachIntro(): Promise<string> {
  const res = await fetch(`${API_BASE}/api/coach/intro`, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to generate intro");
  const data = await res.json();
  return data.message;
}

/**
 * Get the post-run debrief for a specific activity.
 * Maps to: GET /api/coach/debrief?activityId=
 */
export async function getDebrief(activityId: string): Promise<Message | null> {
  const res = await fetch(
    `${API_BASE}/api/coach/debrief?activityId=${encodeURIComponent(activityId)}`,
    { headers: await authHeaders() }
  );
  if (res.status === 404) return null;
  if (!res.ok) throw new Error("Failed to fetch debrief");
  return res.json();
}
