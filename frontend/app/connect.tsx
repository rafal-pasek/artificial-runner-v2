import { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  ScrollView,
} from "react-native";
import { signIn, signUp } from "@/services/auth";

export default function ConnectScreen() {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit() {
    setError("");

    if (!email.trim() || !password.trim()) {
      setError("Email and password are required.");
      return;
    }

    if (mode === "signup" && password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setLoading(true);
    try {
      if (mode === "signup") {
        await signUp(email.trim(), password, name.trim() || undefined);
      } else {
        await signIn(email.trim(), password);
      }
    } catch (err: any) {
      setError(err.message ?? "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView
      className="flex-1 bg-zinc-950"
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <ScrollView
        contentContainerClassName="flex-1 justify-center px-6"
        keyboardShouldPersistTaps="handled"
      >
        {/* Logo */}
        <View className="items-center mb-10">
          <View className="h-14 w-14 items-center justify-center rounded-xl bg-white">
            <Text className="text-xl font-bold text-zinc-950">ar</Text>
          </View>
          <Text className="mt-4 text-2xl font-semibold tracking-tight text-white">
            artificial runner
          </Text>
          <Text className="mt-1 text-sm text-zinc-400">
            AI coaching powered by your training data
          </Text>
        </View>

        {/* Mode toggle */}
        <View className="flex-row mb-6 rounded-xl bg-zinc-900 p-1">
          <TouchableOpacity
            onPress={() => { setMode("signin"); setError(""); }}
            className={`flex-1 items-center rounded-lg py-2.5 ${
              mode === "signin" ? "bg-white" : ""
            }`}
          >
            <Text
              className={`text-sm font-semibold ${
                mode === "signin" ? "text-zinc-950" : "text-zinc-400"
              }`}
            >
              Sign In
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            onPress={() => { setMode("signup"); setError(""); }}
            className={`flex-1 items-center rounded-lg py-2.5 ${
              mode === "signup" ? "bg-white" : ""
            }`}
          >
            <Text
              className={`text-sm font-semibold ${
                mode === "signup" ? "text-zinc-950" : "text-zinc-400"
              }`}
            >
              Sign Up
            </Text>
          </TouchableOpacity>
        </View>

        {/* Form */}
        <View className="gap-3">
          {mode === "signup" && (
            <TextInput
              className="rounded-xl bg-zinc-900 px-4 py-3.5 text-white border border-zinc-800"
              placeholder="Name"
              placeholderTextColor="#71717a"
              value={name}
              onChangeText={setName}
              autoCapitalize="words"
            />
          )}
          <TextInput
            className="rounded-xl bg-zinc-900 px-4 py-3.5 text-white border border-zinc-800"
            placeholder="Email"
            placeholderTextColor="#71717a"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            keyboardType="email-address"
            textContentType="emailAddress"
          />
          <TextInput
            className="rounded-xl bg-zinc-900 px-4 py-3.5 text-white border border-zinc-800"
            placeholder="Password"
            placeholderTextColor="#71717a"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
            textContentType={mode === "signup" ? "newPassword" : "password"}
          />
        </View>

        {/* Error */}
        {error ? (
          <Text className="mt-3 text-sm text-red-400">{error}</Text>
        ) : null}

        {/* Submit */}
        <TouchableOpacity
          onPress={handleSubmit}
          disabled={loading}
          className="mt-5 items-center rounded-xl bg-white py-3.5"
          activeOpacity={0.8}
        >
          {loading ? (
            <ActivityIndicator color="#09090b" />
          ) : (
            <Text className="text-sm font-semibold text-zinc-950">
              {mode === "signin" ? "Sign In" : "Create Account"}
            </Text>
          )}
        </TouchableOpacity>

        {/* Feature cards */}
        <View className="flex-row mt-10 gap-3">
          {[
            { label: "Sync", desc: "Auto-import runs" },
            { label: "Plan", desc: "Weekly training" },
            { label: "Coach", desc: "Chat with AI" },
          ].map((f) => (
            <View
              key={f.label}
              className="flex-1 items-center rounded-xl bg-zinc-900 border border-zinc-800 py-4"
            >
              <Text className="text-xs font-semibold text-white">
                {f.label}
              </Text>
              <Text className="mt-1 text-xs text-zinc-500">{f.desc}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
