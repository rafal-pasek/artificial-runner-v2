import { useEffect, useState } from "react";
import { View, Text, ActivityIndicator } from "react-native";
import { useRouter } from "expo-router";
import { supabase } from "@/lib/supabase";
import { syncStrava } from "@/services/athlete";

const STRAVA_CLIENT_ID = process.env.EXPO_PUBLIC_STRAVA_CLIENT_ID!;
const STRAVA_CLIENT_SECRET = process.env.EXPO_PUBLIC_STRAVA_CLIENT_SECRET!;

export default function StravaCallbackScreen() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const err = params.get("error");

    if (err || !code) {
      setError(err ?? "No authorization code received.");
      return;
    }

    async function exchange() {
      try {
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

        if (!tokenResponse.ok) throw new Error("Failed to exchange Strava token.");

        const tokenData = await tokenResponse.json();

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

        // Sync activities into the backend DB so the coach has data
        try { await syncStrava(); } catch (_) {}

        router.replace("/(tabs)/activities");
      } catch (e: any) {
        setError(e?.message ?? "Something went wrong.");
      }
    }

    exchange();
  }, []);

  return (
    <View className="flex-1 bg-zinc-950 items-center justify-center px-6">
      {error ? (
        <Text className="text-red-400 text-sm text-center">{error}</Text>
      ) : (
        <>
          <ActivityIndicator color="#ffffff" />
          <Text className="text-zinc-400 text-sm mt-4">Connecting Strava…</Text>
        </>
      )}
    </View>
  );
}
