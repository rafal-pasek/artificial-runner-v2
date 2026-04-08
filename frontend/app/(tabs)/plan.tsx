import { useState, useMemo, useEffect, useCallback } from "react";
import { useFocusEffect } from "expo-router";
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  ActivityIndicator,
} from "react-native";
import type { PlannedSession } from "@/types";
import {
  SESSION_DOT_COLOR,
  SESSION_SHORT,
  SESSION_LABELS,
  EFFORT_COLOR,
  EFFORT_LABEL,
} from "@/lib/constants/sessions";
import { getPlan, generateMultiWeekPlan } from "@/services/coach";

// ─── Date helpers ────────────────────────────────────────────────────────────

const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

function toDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function getCalendarDays(year: number, month: number): (Date | null)[] {
  const firstDay = new Date(year, month, 1);
  // Monday = 0, Sunday = 6
  let startDow = firstDay.getDay() - 1;
  if (startDow < 0) startDow = 6;

  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells: (Date | null)[] = [];

  // Leading blanks
  for (let i = 0; i < startDow; i++) cells.push(null);

  // Month days
  for (let d = 1; d <= daysInMonth; d++) {
    cells.push(new Date(year, month, d));
  }

  // Trailing blanks to fill last row
  while (cells.length % 7 !== 0) cells.push(null);

  return cells;
}

function isToday(d: Date): boolean {
  const now = new Date();
  return (
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  );
}

// ─── Component ───────────────────────────────────────────────────────────────

export default function PlanScreen() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth());
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const [sessions, setSessions] = useState<PlannedSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPlan = useCallback(async () => {
    try {
      const data = await getPlan();
      const allSessions = data.plan.flatMap((p) => p.sessions);
      setSessions(allSessions);
    } catch (e: any) {
      setError(e?.message ?? "Failed to load plan");
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(loadPlan);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    try {
      const plans = await generateMultiWeekPlan();
      const allSessions = plans.flatMap((p) => p.sessions);
      setSessions(allSessions);
    } catch (e: any) {
      setError(e?.message ?? "Failed to generate plan");
    } finally {
      setGenerating(false);
    }
  }

  const sessionsByDate = useMemo(() => {
    const map: Record<string, PlannedSession> = {};
    for (const s of sessions) {
      const key = s.day.slice(0, 10); // "2026-03-09"
      map[key] = s;
    }
    return map;
  }, [sessions]);

  const calendarDays = useMemo(
    () => getCalendarDays(year, month),
    [year, month]
  );

  const selectedSession = selectedDate
    ? sessionsByDate[selectedDate] ?? null
    : null;

  function prevMonth() {
    if (month === 0) {
      setMonth(11);
      setYear(year - 1);
    } else {
      setMonth(month - 1);
    }
    setSelectedDate(null);
  }

  function nextMonth() {
    if (month === 11) {
      setMonth(0);
      setYear(year + 1);
    } else {
      setMonth(month + 1);
    }
    setSelectedDate(null);
  }

  return (
    <ScrollView className="flex-1 bg-zinc-950" contentContainerClassName="pb-8">
      {/* Month navigation */}
      <View className="flex-row items-center justify-between px-4 py-4">
        <TouchableOpacity onPress={prevMonth} className="px-3 py-1">
          <Text className="text-lg text-zinc-400">{"<"}</Text>
        </TouchableOpacity>
        <Text className="text-base font-semibold text-white">
          {MONTH_NAMES[month]} {year}
        </Text>
        <TouchableOpacity onPress={nextMonth} className="px-3 py-1">
          <Text className="text-lg text-zinc-400">{">"}</Text>
        </TouchableOpacity>
      </View>

      {/* Day headers */}
      <View className="flex-row px-2">
        {DAY_LABELS.map((d) => (
          <View key={d} className="flex-1 items-center pb-2">
            <Text className="text-xs text-zinc-500">{d}</Text>
          </View>
        ))}
      </View>

      {/* Calendar grid */}
      <View className="flex-row flex-wrap px-2">
        {calendarDays.map((date, i) => {
          if (!date) {
            return <View key={`blank-${i}`} className="w-[14.28%] h-16" />;
          }

          const key = toDateKey(date);
          const session = sessionsByDate[key];
          const dotColor = session
            ? SESSION_DOT_COLOR[session.sessionType] ?? "#52525b"
            : null;
          const shortLabel = session
            ? SESSION_SHORT[session.sessionType] ?? session.sessionType
            : null;
          const today = isToday(date);
          const selected = selectedDate === key;

          return (
            <TouchableOpacity
              key={key}
              onPress={() => setSelectedDate(selected ? null : key)}
              className={`w-[14.28%] h-16 items-center pt-1.5 rounded-lg ${
                selected ? "bg-zinc-800" : ""
              }`}
              activeOpacity={0.6}
            >
              <Text
                className={`text-xs font-semibold ${
                  today
                    ? "text-white"
                    : selected
                      ? "text-white"
                      : "text-zinc-400"
                }`}
              >
                {date.getDate()}
              </Text>
              {today && !dotColor && (
                <View className="mt-1 h-1.5 w-1.5 rounded-full bg-white" />
              )}
              {dotColor && (
                <>
                  <View
                    className="mt-1 h-2 w-2 rounded-full"
                    style={{ backgroundColor: dotColor }}
                  />
                  <Text
                    className="mt-0.5 text-center"
                    style={{ fontSize: 8, color: dotColor }}
                  >
                    {shortLabel}
                  </Text>
                </>
              )}
            </TouchableOpacity>
          );
        })}
      </View>

      {/* Selected day detail */}
      {selectedDate && (
        <View className="mx-4 mt-4 rounded-xl bg-zinc-900 border border-zinc-800 p-4">
          {selectedSession ? (
            <SessionDetail session={selectedSession} />
          ) : (
            <Text className="text-sm text-zinc-500">
              No session planned for this day.
            </Text>
          )}
        </View>
      )}

      {/* Error display */}
      {error && (
        <View className="mx-4 mt-4 rounded-xl bg-red-950 border border-red-800 p-4">
          <Text className="text-sm text-red-400">{error}</Text>
        </View>
      )}

      {/* Generate plan CTA */}
      {sessions.length === 0 && (
        <View className="mx-4 mt-6 items-center">
          <Text className="text-sm text-zinc-400 mb-4 text-center">
            No training plan yet. Generate one to get started.
          </Text>
          <TouchableOpacity
            className="rounded-xl bg-white px-6 py-3"
            activeOpacity={0.8}
            disabled={generating}
            onPress={handleGenerate}
          >
            {generating ? (
              <ActivityIndicator size="small" color="#09090b" />
            ) : (
              <Text className="text-sm font-semibold text-zinc-950">
                Generate Plan
              </Text>
            )}
          </TouchableOpacity>
        </View>
      )}
    </ScrollView>
  );
}

// ─── Session detail card ─────────────────────────────────────────────────────

function SessionDetail({ session }: { session: PlannedSession }) {
  const label = SESSION_LABELS[session.sessionType] ?? session.sessionType;
  const effortColor = EFFORT_COLOR[session.effortLevel] ?? "#ffffff";
  const effortLabel = EFFORT_LABEL[session.effortLevel] ?? session.effortLevel;

  return (
    <View>
      {/* Header */}
      <View className="flex-row items-center justify-between mb-2">
        <View className="flex-row items-center gap-2">
          <View
            className="h-3 w-3 rounded-full"
            style={{
              backgroundColor:
                SESSION_DOT_COLOR[session.sessionType] ?? "#52525b",
            }}
          />
          <Text className="text-base font-semibold text-white">{label}</Text>
        </View>
        <Text className="text-xs font-semibold" style={{ color: effortColor }}>
          {effortLabel}
        </Text>
      </View>

      {/* Targets */}
      <View className="flex-row gap-4 mb-3">
        {session.distanceKm != null && (
          <View>
            <Text className="text-xs text-zinc-500">Distance</Text>
            <Text className="text-sm font-semibold text-white">
              {session.distanceKm} km
            </Text>
          </View>
        )}
        {session.durationMin != null && (
          <View>
            <Text className="text-xs text-zinc-500">Duration</Text>
            <Text className="text-sm font-semibold text-white">
              {session.durationMin} min
            </Text>
          </View>
        )}
        {session.targetElevationM != null && (
          <View>
            <Text className="text-xs text-zinc-500">Elevation</Text>
            <Text className="text-sm font-semibold text-white">
              {session.targetElevationM}m
            </Text>
          </View>
        )}
      </View>

      {/* Description */}
      <Text className="text-sm text-zinc-300 mb-1">{session.description}</Text>
      <Text className="text-xs text-zinc-500 italic">{session.rationale}</Text>

      {/* Workout steps */}
      {session.steps.length > 0 && (
        <View className="mt-3 pt-3 border-t border-zinc-800">
          <Text className="text-xs font-semibold text-zinc-400 mb-2">
            Workout Steps
          </Text>
          {session.steps.map((step) => (
            <View key={step.id} className="flex-row items-center gap-2 mb-1">
              <Text className="text-xs text-zinc-500 w-16 capitalize">
                {step.stepType}
              </Text>
              <Text className="text-xs text-zinc-300 flex-1">
                {formatStepTarget(step)}
              </Text>
              {step.repeatCount != null && (
                <Text className="text-xs text-zinc-500">
                  x{step.repeatCount}
                </Text>
              )}
            </View>
          ))}
        </View>
      )}

      {/* Status */}
      {session.status !== "planned" && (
        <View className="mt-3 pt-3 border-t border-zinc-800">
          <Text
            className={`text-xs font-semibold capitalize ${
              session.status === "completed"
                ? "text-green-400"
                : session.status === "skipped"
                  ? "text-zinc-500"
                  : "text-yellow-400"
            }`}
          >
            {session.status}
          </Text>
        </View>
      )}
    </View>
  );
}

function formatStepTarget(step: {
  durationType: string;
  durationValue: number | null;
  targetType: string | null;
  targetValueLow: number | null;
  targetValueHigh: number | null;
  notes: string | null;
}): string {
  const parts: string[] = [];

  if (step.durationValue != null) {
    if (step.durationType === "time") {
      const min = Math.floor(step.durationValue / 60);
      const sec = step.durationValue % 60;
      parts.push(sec > 0 ? `${min}m ${sec}s` : `${min}m`);
    } else if (step.durationType === "distance") {
      parts.push(
        step.durationValue >= 1000
          ? `${(step.durationValue / 1000).toFixed(1)}km`
          : `${step.durationValue}m`
      );
    }
  } else if (step.durationType === "open") {
    parts.push("open");
  }

  if (step.targetType === "pace" && step.targetValueLow != null) {
    const lo = formatPaceSec(step.targetValueLow);
    const hi = step.targetValueHigh
      ? formatPaceSec(step.targetValueHigh)
      : null;
    parts.push(hi ? `${lo}-${hi}/km` : `${lo}/km`);
  } else if (step.targetType === "heartRate" && step.targetValueLow != null) {
    const hi = step.targetValueHigh ?? step.targetValueLow;
    parts.push(`${step.targetValueLow}-${hi} bpm`);
  }

  if (step.notes) parts.push(`- ${step.notes}`);

  return parts.join(" ") || "—";
}

function formatPaceSec(secKm: number): string {
  const min = Math.floor(secKm / 60);
  const sec = Math.round(secKm % 60);
  return `${min}:${String(sec).padStart(2, "0")}`;
}
