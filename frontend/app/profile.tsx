import { useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useAuth } from "@/lib/auth-context";
import { signOut } from "@/services/auth";
import {
  linkStrava,
  fetchStravaActivities,
  disconnectStrava,
} from "@/services/strava";

export default function ProfileScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { session } = useAuth();
  const [loading, setLoading] = useState<string | null>(null);

  const meta = session?.user.user_metadata ?? {};
  const name = meta.name ?? "Runner";
  const email = session?.user.email ?? "";
  const isStravaConnected = !!meta.strava_id;

  async function handleLinkStrava() {
    setLoading("strava");
    try {
      const result = await linkStrava();
      Alert.alert("Connected", `Linked to ${result.athleteName}`);
    } catch (err: any) {
      if (!err.message?.includes("cancelled")) {
        Alert.alert("Error", err.message);
      }
    } finally {
      setLoading(null);
    }
  }

  async function handleSync() {
    setLoading("sync");
    try {
      const data = await fetchStravaActivities();
      Alert.alert("Synced", `${data.length} activities fetched from Strava.`);
    } catch (err: any) {
      Alert.alert("Error", err.message);
    } finally {
      setLoading(null);
    }
  }

  async function handleDisconnect() {
    Alert.alert(
      "Disconnect Strava",
      "Are you sure you want to unlink your Strava account?",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Disconnect",
          style: "destructive",
          onPress: async () => {
            setLoading("disconnect");
            try {
              await disconnectStrava();
            } catch (err: any) {
              Alert.alert("Error", err.message);
            } finally {
              setLoading(null);
            }
          },
        },
      ]
    );
  }

  async function handleSignOut() {
    await signOut();
    router.replace("/connect");
  }

  return (
    <View className="flex-1 bg-zinc-950" style={{ paddingTop: insets.top }}>
      {/* Header */}
      <View className="flex-row items-center justify-between px-6 pb-4 pt-2 border-b border-zinc-800">
        <Text className="text-xl font-semibold tracking-tight text-white">
          Profile
        </Text>
        <TouchableOpacity onPress={() => router.back()}>
          <Text className="text-sm font-semibold text-zinc-400">Close</Text>
        </TouchableOpacity>
      </View>

      <ScrollView
        className="flex-1 px-6"
        contentContainerClassName="pt-6 pb-10"
      >
        {/* Avatar + name */}
        <View className="items-center mb-8">
          <View className="h-16 w-16 items-center justify-center rounded-full bg-zinc-800 mb-3">
            <Text className="text-lg font-semibold text-zinc-300">
              {name
                .split(" ")
                .map((w: string) => w[0])
                .join("")
                .toUpperCase()
                .slice(0, 2)}
            </Text>
          </View>
          <Text className="text-lg font-semibold text-white">{name}</Text>
          <Text className="text-sm text-zinc-400">{email}</Text>
        </View>

        {/* Profile details */}
        <View className="rounded-xl bg-zinc-900 border border-zinc-800 p-4 gap-3 mb-4">
          <ProfileRow label="Terrain" value={meta.preferred_terrain} />
          <ProfileRow label="Elevation" value={meta.elevation_comfort} />
          <ProfileRow label="Goal" value={meta.goal_race} />
          <ProfileRow label="Weekly mileage" value={meta.weekly_mileage} />
          <ProfileRow label="Days/week" value={meta.weekly_availability} />
          <ProfileRow
            label="Rest days"
            value={meta.rest_days?.join(", ")}
          />
        </View>

        {/* Strava section */}
        <View className="rounded-xl bg-zinc-900 border border-zinc-800 p-4 mb-4">
          <Text className="text-sm font-semibold text-white mb-3">Strava</Text>

          {isStravaConnected ? (
            <>
              <View className="flex-row items-center justify-between mb-3">
                <View>
                  <Text className="text-sm text-white">
                    {meta.strava_athlete_name}
                  </Text>
                  <Text className="text-xs text-zinc-400">Connected</Text>
                </View>
                <View className="h-2 w-2 rounded-full bg-green-400" />
              </View>

              <TouchableOpacity
                onPress={handleSync}
                disabled={loading === "sync"}
                className="items-center rounded-xl border border-zinc-700 py-3 mb-2"
                activeOpacity={0.8}
              >
                {loading === "sync" ? (
                  <ActivityIndicator color="#ffffff" size="small" />
                ) : (
                  <Text className="text-sm font-semibold text-white">
                    Sync Activities
                  </Text>
                )}
              </TouchableOpacity>

              <TouchableOpacity
                onPress={handleDisconnect}
                disabled={loading === "disconnect"}
                className="items-center py-2"
                activeOpacity={0.8}
              >
                <Text className="text-xs text-zinc-500">
                  Disconnect Strava
                </Text>
              </TouchableOpacity>
            </>
          ) : (
            <TouchableOpacity
              onPress={handleLinkStrava}
              disabled={loading === "strava"}
              className="items-center rounded-xl py-3"
              style={{ backgroundColor: "#FC4C02" }}
              activeOpacity={0.8}
            >
              {loading === "strava" ? (
                <ActivityIndicator color="#ffffff" size="small" />
              ) : (
                <Text className="text-sm font-semibold text-white">
                  Connect Strava
                </Text>
              )}
            </TouchableOpacity>
          )}
        </View>

        {/* Sign out */}
        <TouchableOpacity
          onPress={handleSignOut}
          className="items-center rounded-xl border border-zinc-800 py-3.5 mt-2"
          activeOpacity={0.8}
        >
          <Text className="text-sm font-semibold text-red-400">Sign Out</Text>
        </TouchableOpacity>
      </ScrollView>
    </View>
  );
}

function ProfileRow({
  label,
  value,
}: {
  label: string;
  value?: string | number;
}) {
  return (
    <View className="flex-row justify-between">
      <Text className="text-sm text-zinc-400">{label}</Text>
      <Text className="text-sm text-white capitalize">{value ?? "—"}</Text>
    </View>
  );
}
