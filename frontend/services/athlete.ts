import type { User, Activity } from "@/types";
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
 * Fetch the current user's profile.
 * Maps to: GET /api/athlete/profile
 */
export async function getProfile(): Promise<User> {
  const res = await fetch(`${API_BASE}/api/athlete/profile`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch profile");
  return res.json();
}

/**
 * Update the current user's profile fields.
 * Maps to: PATCH /api/athlete/profile
 */
export async function updateProfile(data: Partial<User>): Promise<User> {
  const res = await fetch(`${API_BASE}/api/athlete/profile`, {
    method: "PATCH",
    headers: await authHeaders(),
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to update profile");
  return res.json();
}

/**
 * Sync Strava activities into the backend DB.
 * Maps to: POST /api/strava/sync
 */
export async function syncStrava(): Promise<{ synced: number }> {
  const res = await fetch(`${API_BASE}/api/strava/sync`, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to sync Strava activities");
  return res.json();
}

/**
 * Fetch the user's last 50 activities.
 * Maps to: GET /api/athlete/activities
 */
export async function getActivities(): Promise<Activity[]> {
  const res = await fetch(`${API_BASE}/api/athlete/activities`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch activities");
  return res.json();
}
