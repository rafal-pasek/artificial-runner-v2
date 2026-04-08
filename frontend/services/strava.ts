import * as WebBrowser from "expo-web-browser";
import { Platform } from "react-native";
import { supabase } from "@/lib/supabase";

WebBrowser.maybeCompleteAuthSession();

const STRAVA_CLIENT_ID = process.env.EXPO_PUBLIC_STRAVA_CLIENT_ID!;
const STRAVA_CLIENT_SECRET = process.env.EXPO_PUBLIC_STRAVA_CLIENT_SECRET!;
const SUPABASE_URL = process.env.EXPO_PUBLIC_SUPABASE_URL!;
const STRAVA_REDIRECT_URI = `${SUPABASE_URL}/functions/v1/strava-redirect`;

/**
 * Open Strava OAuth in browser, exchange code for tokens, store in user metadata.
 */
export async function linkStrava(): Promise<{
  athleteId: string;
  athleteName: string;
}> {
  const isWeb = Platform.OS === "web";
  // On web, redirect back to the app's own strava-callback route.
  // On native, use the deep link scheme.
  const appRedirectUri = isWeb
    ? `${window.location.origin}/strava-callback`
    : "artificialrunner://redirect";

  const authUrl =
    `https://www.strava.com/oauth/authorize?` +
    `client_id=${STRAVA_CLIENT_ID}` +
    `&redirect_uri=${encodeURIComponent(STRAVA_REDIRECT_URI)}` +
    `&response_type=code` +
    `&scope=read,activity:read_all` +
    `&approval_prompt=force` +
    `&state=${encodeURIComponent(appRedirectUri)}`;

  if (isWeb) {
    // On web, redirect the whole page — popups get blocked and deep links don't work.
    window.location.href = authUrl;
    // This promise never resolves; the page navigates away.
    return new Promise(() => {});
  }

  const result = await WebBrowser.openAuthSessionAsync(authUrl, appRedirectUri);

  if (result.type !== "success") {
    throw new Error("Strava authorization was cancelled.");
  }

  // Parse the code from the redirect URL
  const url = new URL(result.url);
  const code = url.searchParams.get("code");
  const error = url.searchParams.get("error");

  if (error || !code) {
    throw new Error(error ?? "No authorization code received.");
  }

  // Exchange code for tokens
  const tokenResponse = await fetch("https://www.strava.com/oauth/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      client_id: STRAVA_CLIENT_ID,
      client_secret: STRAVA_CLIENT_SECRET,
      code,
      grant_type: "authorization_code",
    }),
  });

  if (!tokenResponse.ok) {
    throw new Error("Failed to exchange Strava token.");
  }

  const tokenData = await tokenResponse.json();

  // Store tokens in Supabase user metadata
  await supabase.auth.updateUser({
    data: {
      strava_id: String(tokenData.athlete.id),
      strava_access_token: tokenData.access_token,
      strava_refresh_token: tokenData.refresh_token,
      strava_token_expires_at: tokenData.expires_at,
      strava_athlete_name: `${tokenData.athlete.firstname} ${tokenData.athlete.lastname}`,
      strava_profile_pic: tokenData.athlete.profile,
    },
  });

  return {
    athleteId: String(tokenData.athlete.id),
    athleteName: `${tokenData.athlete.firstname} ${tokenData.athlete.lastname}`,
  };
}

/**
 * Refresh the Strava access token if expired.
 * Returns the current valid access token.
 */
export async function ensureFreshToken(): Promise<string> {
  const { data } = await supabase.auth.getUser();
  const meta = data.user?.user_metadata;
  if (!meta?.strava_refresh_token) throw new Error("Strava not connected.");

  const now = Math.floor(Date.now() / 1000);
  if (meta.strava_token_expires_at > now) {
    return meta.strava_access_token;
  }

  // Refresh
  const res = await fetch("https://www.strava.com/oauth/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      client_id: STRAVA_CLIENT_ID,
      client_secret: STRAVA_CLIENT_SECRET,
      grant_type: "refresh_token",
      refresh_token: meta.strava_refresh_token,
    }),
  });

  if (!res.ok) throw new Error("Failed to refresh Strava token.");

  const tokenData = await res.json();

  await supabase.auth.updateUser({
    data: {
      strava_access_token: tokenData.access_token,
      strava_refresh_token: tokenData.refresh_token,
      strava_token_expires_at: tokenData.expires_at,
    },
  });

  return tokenData.access_token;
}

/**
 * Fetch recent activities from Strava API and return normalized data.
 */
export async function fetchStravaActivities(): Promise<StravaActivity[]> {
  const accessToken = await ensureFreshToken();

  const res = await fetch(
    "https://www.strava.com/api/v3/athlete/activities?per_page=50",
    { headers: { Authorization: `Bearer ${accessToken}` } }
  );

  if (!res.ok) throw new Error("Failed to fetch Strava activities.");

  const raw = await res.json();

  return raw.map((a: any) => ({
    id: String(a.id),
    type: a.sport_type ?? a.type,
    name: a.name,
    distanceM: a.distance,
    movingTimeSec: a.moving_time,
    elapsedTimeSec: a.elapsed_time,
    totalElevationM: a.total_elevation_gain,
    startDate: a.start_date,
    avgHeartRate: a.average_heartrate ?? null,
    maxHeartRate: a.max_heartrate ?? null,
    avgPaceSekKm: a.average_speed > 0 ? 1000 / a.average_speed : null,
    summaryPolyline: a.map?.summary_polyline ?? null,
  }));
}

export interface StravaActivity {
  id: string;
  type: string;
  name: string;
  distanceM: number;
  movingTimeSec: number;
  elapsedTimeSec: number;
  totalElevationM: number;
  startDate: string;
  avgHeartRate: number | null;
  maxHeartRate: number | null;
  avgPaceSekKm: number | null;
  summaryPolyline: string | null;
}

/**
 * Disconnect Strava from the user's account.
 */
export async function disconnectStrava(): Promise<void> {
  await supabase.auth.updateUser({
    data: {
      strava_id: null,
      strava_access_token: null,
      strava_refresh_token: null,
      strava_token_expires_at: null,
      strava_athlete_name: null,
      strava_profile_pic: null,
    },
  });
}
