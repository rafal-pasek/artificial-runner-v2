import { Redirect } from "expo-router";
import { useAuth } from "@/lib/auth-context";
import { View, ActivityIndicator } from "react-native";

export default function Index() {
  const { session, isLoading } = useAuth();

  if (isLoading) {
    return (
      <View className="flex-1 items-center justify-center bg-zinc-950">
        <ActivityIndicator color="#ffffff" />
      </View>
    );
  }

  if (!session) {
    return <Redirect href="/connect" />;
  }

  if (!session.user.user_metadata?.onboarded) {
    return <Redirect href="/onboarding" />;
  }

  return <Redirect href="/(tabs)/plan" />;
}
