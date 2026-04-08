import { useEffect, useState, useCallback } from "react";
import {
  View,
  Text,
  FlatList,
  ActivityIndicator,
  RefreshControl,
  TouchableOpacity,
} from "react-native";
import { useFocusEffect } from "expo-router";
import { useAuth } from "@/lib/auth-context";
import {
  fetchStravaActivities,
  type StravaActivity,
} from "@/services/strava";
import { syncStrava } from "@/services/athlete";
import ActivityMap from "@/components/activity-map";

function formatPace(secKm: number | null): string {
  if (!secKm) return "\u2014";
  const min = Math.floor(secKm / 60);
  const sec = Math.round(secKm % 60);
  return `${min}:${String(sec).padStart(2, "0")}/km`;
}

function formatDistance(meters: number): string {
  return (meters / 1000).toFixed(1);
}

function formatDuration(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m ${s}s`;
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

export default function ActivitiesScreen() {
  const { session } = useAuth();
  const isStravaConnected = !!session?.user.user_metadata?.strava_id;

  const [activities, setActivities] = useState<StravaActivity[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const loadActivities = useCallback(async () => {
    if (!isStravaConnected) {
      setLoading(false);
      return;
    }
    try {
      setError("");
      const data = await fetchStravaActivities();
      setActivities(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [isStravaConnected]);

  useFocusEffect(
    useCallback(() => {
      if (!isStravaConnected) return;
      // Sync in background, then load — don't block the UI
      syncStrava().catch(() => {}).finally(() => loadActivities());
    }, [isStravaConnected])
  );

  function onRefresh() {
    setRefreshing(true);
    loadActivities();
  }


  if (!isStravaConnected) {
    return (
      <View className="flex-1 items-center justify-center bg-zinc-950 px-6">
        <Text className="text-lg font-semibold text-white mb-2">
          No Strava connected
        </Text>
        <Text className="text-sm text-zinc-400 text-center">
          Connect your Strava account in your Profile to see activities here.
        </Text>
      </View>
    );
  }

  if (loading) {
    return (
      <View className="flex-1 items-center justify-center bg-zinc-950">
        <ActivityIndicator color="#ffffff" />
      </View>
    );
  }

  if (error) {
    return (
      <View className="flex-1 items-center justify-center bg-zinc-950 px-6">
        <Text className="text-sm text-red-400 text-center mb-4">{error}</Text>
        <TouchableOpacity
          onPress={loadActivities}
          className="rounded-xl bg-zinc-800 px-5 py-2.5"
        >
          <Text className="text-sm font-semibold text-white">Retry</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <View className="flex-1 bg-zinc-950">
      <FlatList
        data={activities}
        keyExtractor={(item) => item.id}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor="#ffffff"
          />
        }
        contentContainerStyle={{ paddingHorizontal: 16, paddingBottom: 20 }}
        ItemSeparatorComponent={() => <View className="h-2" />}
        renderItem={({ item }) => {
          const expanded = expandedId === item.id;

          return (
            <TouchableOpacity
              onPress={() => setExpandedId(expanded ? null : item.id)}
              activeOpacity={0.7}
              className="rounded-xl bg-zinc-900 border border-zinc-800 overflow-hidden"
            >
              {/* Route map */}
              {item.summaryPolyline && (
                <ActivityMap polylineStr={item.summaryPolyline} />
              )}

              <View className="p-4">
                {/* Top row */}
                <View className="flex-row items-center justify-between mb-1">
                  <Text className="text-xs text-zinc-500">
                    {formatDate(item.startDate)}
                  </Text>
                  <Text className="text-xs text-zinc-500">{item.type}</Text>
                </View>

                {/* Name */}
                <Text className="text-base font-semibold text-white mb-3">
                  {item.name}
                </Text>

                {/* Stats row */}
                <View className="flex-row">
                  <StatCell
                    label="Distance"
                    value={`${formatDistance(item.distanceM)} km`}
                  />
                  <StatCell
                    label="Time"
                    value={formatDuration(item.movingTimeSec)}
                  />
                  <StatCell
                    label="Pace"
                    value={formatPace(item.avgPaceSekKm)}
                  />
                </View>

                {/* Expanded details */}
                {expanded && (
                  <View className="flex-row mt-3 pt-3 border-t border-zinc-800">
                    <StatCell
                      label="Elevation"
                      value={`${Math.round(item.totalElevationM)}m`}
                    />
                    <StatCell
                      label="Avg HR"
                      value={
                        item.avgHeartRate
                          ? `${Math.round(item.avgHeartRate)} bpm`
                          : "\u2014"
                      }
                    />
                    <StatCell
                      label="Max HR"
                      value={
                        item.maxHeartRate
                          ? `${Math.round(item.maxHeartRate)} bpm`
                          : "\u2014"
                      }
                    />
                  </View>
                )}
              </View>
            </TouchableOpacity>
          );
        }}
        ListEmptyComponent={
          <View className="items-center justify-center pt-20">
            <Text className="text-zinc-400">No activities found.</Text>
          </View>
        }
      />
    </View>
  );
}

function StatCell({ label, value }: { label: string; value: string }) {
  return (
    <View className="flex-1">
      <Text className="text-xs text-zinc-500">{label}</Text>
      <Text className="text-sm font-semibold text-white">{value}</Text>
    </View>
  );
}
