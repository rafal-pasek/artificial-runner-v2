import { Stack, useRouter, useSegments } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";
import { AuthProvider, useAuth } from "@/lib/auth-context";

import "../global.css";

function RootNavigator() {
  const { session, isLoading } = useAuth();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    if (isLoading) return;

    const inAuthScreen = segments[0] === "connect";
    const inOnboarding = segments[0] === "onboarding";

    if (!session && !inAuthScreen) {
      router.replace("/connect");
    } else if (session && inAuthScreen) {
      const onboarded = session.user.user_metadata?.onboarded;
      if (onboarded) {
        router.replace("/(tabs)/plan");
      } else {
        router.replace("/onboarding");
      }
    } else if (session && !inOnboarding && !segments[0]?.startsWith("(tabs)") && segments[0] !== "profile") {
      const onboarded = session.user.user_metadata?.onboarded;
      if (!onboarded) {
        router.replace("/onboarding");
      }
    }
  }, [session, isLoading, segments]);

  return (
    <>
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: "#09090b" },
        }}
      >
        <Stack.Screen name="index" />
        <Stack.Screen name="connect" />
        <Stack.Screen name="onboarding" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen
          name="profile"
          options={{ presentation: "modal", headerShown: false }}
        />
      </Stack>
      <StatusBar style="light" />
    </>
  );
}

export default function RootLayout() {
  return (
    <AuthProvider>
      <RootNavigator />
    </AuthProvider>
  );
}
