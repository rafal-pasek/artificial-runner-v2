import { useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  Platform,
} from "react-native";
import DateTimePicker from "@react-native-community/datetimepicker";
import { useRouter } from "expo-router";
import { supabase } from "@/lib/supabase";
import { updateProfile } from "@/services/athlete";
import { generateCoachIntro } from "@/services/coach";
import type { PreferredTerrain, ElevationComfort, WeeklyMileage, LongestRecentRun } from "@/types";

// ─── Constants ───────────────────────────────────────────────────────────────

const TERRAINS: { value: PreferredTerrain; label: string }[] = [
  { value: "road", label: "Road" },
  { value: "gravel", label: "Gravel" },
  { value: "technical", label: "Technical" },
  { value: "alpine", label: "Alpine" },
];

const ELEVATIONS: { value: ElevationComfort; label: string }[] = [
  { value: "flat", label: "Flat" },
  { value: "moderate", label: "Moderate" },
  { value: "hilly", label: "Hilly" },
  { value: "mountain", label: "Mountain" },
];

const GOALS_BY_TERRAIN: Record<PreferredTerrain, string[]> = {
  road: ["Marathon", "Half Marathon", "10K", "5K", "General fitness", "Get faster", "Stay consistent"],
  gravel: ["Marathon", "Half Marathon", "50K", "General fitness", "Get faster", "Stay consistent"],
  technical: ["Trail marathon", "50K", "100K", "Vertical KM", "General fitness", "Get faster"],
  alpine: ["Sky race", "Vertical KM", "50K", "100K", "100-mile", "General fitness"],
  mixed: ["Marathon", "Half Marathon", "50K", "General fitness", "Get faster", "Stay consistent"],
};

const RACE_GOALS: Record<PreferredTerrain, string[]> = {
  road: ["Marathon", "Half Marathon", "10K", "5K"],
  gravel: ["Marathon", "Half Marathon", "50K"],
  technical: ["Trail marathon", "50K", "100K", "Vertical KM"],
  alpine: ["Sky race", "Vertical KM", "50K", "100K", "100-mile"],
  mixed: [],
};

const MILEAGE_OPTIONS: { value: WeeklyMileage; label: string }[] = [
  { value: "<20", label: "<20 km" },
  { value: "20-40", label: "20-40 km" },
  { value: "40-60", label: "40-60 km" },
  { value: "60-80", label: "60-80 km" },
  { value: "80+", label: "80+ km" },
];

const LONGEST_RUN_OPTIONS: { value: LongestRecentRun; label: string }[] = [
  { value: "<10", label: "<10 km" },
  { value: "10-20", label: "10-20 km" },
  { value: "20-30", label: "20-30 km" },
  { value: "30+", label: "30+ km" },
];

const DAYS_OF_WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const DAYS_FULL = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];

const AVAILABILITY_OPTIONS = [2, 3, 4, 5, 6, 7];

// ─── Helpers ─────────────────────────────────────────────────────────────────

function deriveDiscipline(terrain: PreferredTerrain) {
  if (terrain === "road" || terrain === "gravel") return "road";
  if (terrain === "technical" || terrain === "alpine") return "trail";
  return "mixed";
}

// ─── Component ───────────────────────────────────────────────────────────────

export default function OnboardingScreen() {
  const router = useRouter();
  const [step, setStep] = useState(0);

  // Form state
  const [terrain, setTerrain] = useState<PreferredTerrain | null>(null);
  const [elevation, setElevation] = useState<ElevationComfort | null>(null);
  const [goal, setGoal] = useState<string | null>(null);
  const [goalDate, setGoalDate] = useState<Date | null>(null);
  const [showDatePicker, setShowDatePicker] = useState(Platform.OS === "ios");
  const [mileage, setMileage] = useState<WeeklyMileage | null>(null);
  const [longestRun, setLongestRun] = useState<LongestRecentRun | null>(null);
  const [restDays, setRestDays] = useState<string[]>([]);
  const [availability, setAvailability] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  const isRaceGoal = terrain && goal ? RACE_GOALS[terrain].includes(goal) : false;

  // Step validation
  function canAdvance(): boolean {
    switch (step) {
      case 0: return terrain !== null;
      case 1: return true; // elevation is optional
      case 2: return goal !== null;
      case 3: return !isRaceGoal || goalDate !== null; // date required for race goals
      case 4: return mileage !== null;
      case 5: return longestRun !== null;
      case 6: return availability !== null;
      case 7: return restDays.length === maxRestDays;
      default: return false;
    }
  }

  function handleNext() {
    // If goal changed from race to non-race, skip date if we're moving forward
    if (step === 2 && goal && terrain && !RACE_GOALS[terrain].includes(goal)) {
      // Non-race goal: skip date step — still allow but not required
    }
    if (step < 7) {
      setStep(step + 1);
    } else {
      handleSubmit();
    }
  }

  function handleBack() {
    if (step > 0) setStep(step - 1);
  }

  async function handleSubmit() {
    if (!terrain || !goal || !availability) return;
    setSaving(true);
    try {
      // Update profile via backend
      await updateProfile({
        preferredTerrain: terrain,
        elevationComfort: elevation,
        goalRace: goal,
        goalRaceDate: goalDate?.toISOString().slice(0, 10) ?? null,
        discipline: deriveDiscipline(terrain),
        weeklyMileage: mileage,
        longestRecentRun: longestRun,
        restDays: restDays,
        weeklyAvailability: availability,
      } as any);
      // Also update Supabase user metadata for local state
      await supabase.auth.updateUser({
        data: {
          preferred_terrain: terrain,
          goal_race: goal,
          onboarded: true,
        },
      });
      // Fire-and-forget coach intro
      generateCoachIntro().catch(() => {});
      router.replace("/(tabs)/plan");
    } catch {
      // TODO: show error
    } finally {
      setSaving(false);
    }
  }

  const maxRestDays = availability ? 7 - availability : 7;

  function toggleRestDay(day: string) {
    setRestDays((prev) => {
      if (prev.includes(day)) return prev.filter((d) => d !== day);
      if (prev.length >= maxRestDays) return prev;
      return [...prev, day];
    });
  }

  // ─── Step renderers ──────────────────────────────────────────────────────

  const steps: { title: string; subtitle: string; content: React.ReactNode }[] = [
    {
      title: "What terrain do you run on?",
      subtitle: "This shapes your training style",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {TERRAINS.map((t) => (
            <OptionButton
              key={t.value}
              label={t.label}
              selected={terrain === t.value}
              onPress={() => {
                setTerrain(t.value);
                setGoal(null); // reset goal when terrain changes
              }}
            />
          ))}
        </View>
      ),
    },
    {
      title: "Elevation comfort",
      subtitle: "How hilly are your usual routes?",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {ELEVATIONS.map((e) => (
            <OptionButton
              key={e.value}
              label={e.label}
              selected={elevation === e.value}
              onPress={() =>
                setElevation(elevation === e.value ? null : e.value)
              }
            />
          ))}
        </View>
      ),
    },
    {
      title: "What's your goal?",
      subtitle: "Pick a race or training focus",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {(terrain ? GOALS_BY_TERRAIN[terrain] : []).map((g) => (
            <OptionButton
              key={g}
              label={g}
              selected={goal === g}
              onPress={() => setGoal(g)}
            />
          ))}
        </View>
      ),
    },
    {
      title: "Target date",
      subtitle: isRaceGoal
        ? "When is your race?"
        : "Optional — set a target date or skip",
      content: (
        <View>
          {Platform.OS === "android" && (
            <TouchableOpacity
              onPress={() => setShowDatePicker(true)}
              className="rounded-xl bg-zinc-900 border border-zinc-800 px-4 py-3.5"
            >
              <Text className="text-white">
                {goalDate
                  ? goalDate.toLocaleDateString()
                  : "Tap to pick a date"}
              </Text>
            </TouchableOpacity>
          )}
          {showDatePicker && (
            <DateTimePicker
              value={goalDate ?? new Date()}
              mode="date"
              display={Platform.OS === "ios" ? "spinner" : "default"}
              minimumDate={new Date()}
              themeVariant="dark"
              onChange={(_event, date) => {
                if (Platform.OS === "android") setShowDatePicker(false);
                if (date) setGoalDate(date);
              }}
            />
          )}
          {goalDate && (
            <TouchableOpacity onPress={() => setGoalDate(null)} className="mt-3">
              <Text className="text-sm text-zinc-400">Clear date</Text>
            </TouchableOpacity>
          )}
        </View>
      ),
    },
    {
      title: "Weekly mileage",
      subtitle: "How much do you typically run per week?",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {MILEAGE_OPTIONS.map((m) => (
            <OptionButton
              key={m.value}
              label={m.label}
              selected={mileage === m.value}
              onPress={() => setMileage(m.value)}
            />
          ))}
        </View>
      ),
    },
    {
      title: "Longest recent run",
      subtitle: "Your longest run in the past month",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {LONGEST_RUN_OPTIONS.map((l) => (
            <OptionButton
              key={l.value}
              label={l.label}
              selected={longestRun === l.value}
              onPress={() => setLongestRun(l.value)}
            />
          ))}
        </View>
      ),
    },
    {
      title: "Days per week",
      subtitle: "How many days can you train?",
      content: (
        <View className="flex-row flex-wrap gap-3">
          {AVAILABILITY_OPTIONS.map((n) => (
            <OptionButton
              key={n}
              label={`${n}`}
              selected={availability === n}
              onPress={() => {
                setAvailability(n);
                setRestDays([]);
              }}
            />
          ))}
        </View>
      ),
    },
    {
      title: "Preferred rest days",
      subtitle: `Select ${maxRestDays} day${maxRestDays !== 1 ? "s" : ""} you'd rather not train`,
      content: (
        <View className="flex-row flex-wrap gap-3">
          {DAYS_OF_WEEK.map((d, i) => {
            const selected = restDays.includes(DAYS_FULL[i]);
            const disabled = !selected && restDays.length >= maxRestDays;
            return (
              <OptionButton
                key={d}
                label={d}
                selected={selected}
                disabled={disabled}
                onPress={() => toggleRestDay(DAYS_FULL[i])}
              />
            );
          })}
        </View>
      ),
    },
  ];

  const current = steps[step];

  return (
    <View className="flex-1 bg-zinc-950 pt-16 px-6">
      {/* Progress bar */}
      <View className="flex-row gap-1.5 mb-8">
        {steps.map((_, i) => (
          <View
            key={i}
            className={`h-1 flex-1 rounded-full ${
              i <= step ? "bg-white" : "bg-zinc-800"
            }`}
          />
        ))}
      </View>

      {/* Step content */}
      <ScrollView
        className="flex-1"
        contentContainerClassName="flex-1 justify-center"
        showsVerticalScrollIndicator={false}
      >
        <Text className="text-2xl font-semibold tracking-tight text-white">
          {current.title}
        </Text>
        <Text className="mt-1 text-sm text-zinc-400 mb-8">
          {current.subtitle}
        </Text>
        {current.content}
      </ScrollView>

      {/* Navigation */}
      <View className="flex-row gap-3 pb-10 pt-4">
        {step > 0 && (
          <TouchableOpacity
            onPress={handleBack}
            className="flex-1 items-center rounded-xl border border-zinc-800 py-3.5"
          >
            <Text className="text-sm font-semibold text-zinc-400">Back</Text>
          </TouchableOpacity>
        )}
        <TouchableOpacity
          onPress={handleNext}
          disabled={!canAdvance() || saving}
          className={`flex-1 items-center rounded-xl py-3.5 ${
            canAdvance() ? "bg-white" : "bg-zinc-800"
          }`}
          activeOpacity={0.8}
        >
          <Text
            className={`text-sm font-semibold ${
              canAdvance() ? "text-zinc-950" : "text-zinc-600"
            }`}
          >
            {step === 7 ? (saving ? "Saving..." : "Finish") : "Next"}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

// ─── Shared button ───────────────────────────────────────────────────────────

function OptionButton({
  label,
  selected,
  disabled,
  onPress,
}: {
  label: string;
  selected: boolean;
  disabled?: boolean;
  onPress: () => void;
}) {
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={disabled}
      className={`rounded-xl px-5 py-3 border ${
        selected
          ? "bg-white border-white"
          : disabled
            ? "bg-zinc-900/50 border-zinc-800/50"
            : "bg-zinc-900 border-zinc-800"
      }`}
      activeOpacity={0.7}
    >
      <Text
        className={`text-sm font-semibold ${
          selected ? "text-zinc-950" : disabled ? "text-zinc-600" : "text-zinc-300"
        }`}
      >
        {label}
      </Text>
    </TouchableOpacity>
  );
}
