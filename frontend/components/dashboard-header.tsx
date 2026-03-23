import { View, Text, TouchableOpacity } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { useAuth } from "@/lib/auth-context";

export function DashboardHeader() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { session } = useAuth();

  const name = session?.user.user_metadata?.name ?? session?.user.email ?? "";
  const initials = name
    ? name
        .split(" ")
        .map((w: string) => w[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : "?";

  return (
    <View
      style={{ paddingTop: insets.top }}
      className="bg-zinc-950 border-b border-zinc-800 px-4 pb-3"
    >
      <View className="flex-row items-center justify-between">
        {/* Title */}
        <Text className="text-base font-semibold tracking-tight text-white">
          artificial runner
        </Text>

        {/* Avatar */}
        <TouchableOpacity
          onPress={() => router.push("/profile")}
          className="h-8 w-8 items-center justify-center rounded-full bg-zinc-800"
        >
          <Text className="text-xs font-semibold text-zinc-300">
            {initials}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}
