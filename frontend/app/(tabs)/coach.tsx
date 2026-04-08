import { useState, useRef, useCallback, useEffect } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  Animated,
} from "react-native";
import type { Message } from "@/types";
import { getConversation, sendMessage } from "@/services/coach";

function generateId() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}

export default function CoachScreen() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const flatListRef = useRef<FlatList>(null);

  const scrollToEnd = useCallback(() => {
    setTimeout(() => {
      flatListRef.current?.scrollToEnd({ animated: true });
    }, 100);
  }, []);

  useEffect(() => {
    getConversation()
      .then((msgs) => {
        setMessages(msgs);
        scrollToEnd();
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function handleSend() {
    const text = input.trim();
    if (!text || sending) return;

    const userMessage: Message = {
      id: generateId(),
      conversationId: "",
      role: "user",
      content: text,
      activityId: null,
      createdAt: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setSending(true);
    scrollToEnd();

    try {
      const result = await sendMessage(text);
      console.log("Coach reply:", result);

      const assistantMessage: Message = {
        id: generateId(),
        conversationId: "",
        role: "assistant",
        content: result.reply,
        activityId: null,
        createdAt: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);
      scrollToEnd();
    } catch (err: any) {
      const debugInfo = `Error: ${err?.message || err}\nAPI: ${process.env.EXPO_PUBLIC_API_BASE_URL || "NOT SET"}`;
      console.error("Coach error:", debugInfo);
      const errorMessage: Message = {
        id: generateId(),
        conversationId: "",
        role: "assistant",
        content: debugInfo,
        activityId: null,
        createdAt: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMessage]);
      scrollToEnd();
    } finally {
      setSending(false);
    }
  }

  return (
    <KeyboardAvoidingView
      className="flex-1 bg-zinc-950"
      behavior={Platform.OS === "ios" ? "padding" : "height"}
      keyboardVerticalOffset={Platform.OS === "ios" ? 90 : 0}
    >
      {/* Messages */}
      <FlatList
        ref={flatListRef}
        data={messages}
        keyExtractor={(item) => item.id}
        className="flex-1 px-4"
        contentContainerStyle={
          messages.length === 0
            ? { flex: 1, justifyContent: "center", alignItems: "center" }
            : { paddingTop: 12, paddingBottom: 8 }
        }
        onContentSizeChange={scrollToEnd}
        renderItem={({ item }) => <ChatBubble message={item} />}
        ItemSeparatorComponent={() => <View className="h-2" />}
        ListEmptyComponent={
          <View className="items-center px-6">
            <Text className="text-lg font-semibold text-white mb-2">
              Coach
            </Text>
            <Text className="text-sm text-zinc-400 text-center">
              Ask about your training, request plan changes, or get advice on
              an upcoming race.
            </Text>
          </View>
        }
      />

      {/* Typing indicator */}
      {sending && (
        <View className="px-4 pt-1 pb-2">
          <TypingIndicator />
        </View>
      )}

      {/* Input bar */}
      <View className="flex-row items-end gap-2 px-4 pt-2 pb-2 border-t border-zinc-800">
        <TextInput
          className="flex-1 rounded-xl bg-zinc-900 border border-zinc-800 px-4 py-3 text-white text-sm"
          placeholder="Message your coach..."
          placeholderTextColor="#71717a"
          value={input}
          onChangeText={setInput}
          multiline
          maxLength={2000}
          editable={!sending}
          onSubmitEditing={handleSend}
          blurOnSubmit={false}
        />
        <TouchableOpacity
          onPress={handleSend}
          disabled={!input.trim() || sending}
          className={`h-11 w-11 items-center justify-center rounded-xl ${
            input.trim() && !sending ? "bg-white" : "bg-zinc-800"
          }`}
          activeOpacity={0.7}
        >
          <Text
            className={`text-sm font-bold ${
              input.trim() && !sending ? "text-zinc-950" : "text-zinc-600"
            }`}
          >
            {sending ? "..." : "^"}
          </Text>
        </TouchableOpacity>
      </View>
    </KeyboardAvoidingView>
  );
}

function TypingIndicator() {
  const dot0 = useRef(new Animated.Value(0)).current;
  const dot1 = useRef(new Animated.Value(0)).current;
  const dot2 = useRef(new Animated.Value(0)).current;
  const dots = [dot0, dot1, dot2];

  useEffect(() => {
    const animations = dots.map((dot, i) =>
      Animated.loop(
        Animated.sequence([
          Animated.delay(i * 150),
          Animated.timing(dot, { toValue: 1, duration: 300, useNativeDriver: true }),
          Animated.timing(dot, { toValue: 0, duration: 300, useNativeDriver: true }),
          Animated.delay((dots.length - i) * 150),
        ])
      )
    );
    animations.forEach((a) => a.start());
    return () => animations.forEach((a) => a.stop());
  }, []);

  return (
    <View style={{ alignSelf: "flex-start", backgroundColor: "#18181b", borderWidth: 1, borderColor: "#3f3f46", borderRadius: 18, paddingHorizontal: 16, paddingVertical: 12, flexDirection: "row", alignItems: "center", gap: 6 }}>
      {dots.map((dot, i) => (
        <Animated.View
          key={i}
          style={{
            width: 8, height: 8, borderRadius: 4, backgroundColor: "#a1a1aa",
            opacity: dot,
            transform: [{ translateY: dot.interpolate({ inputRange: [0, 1], outputRange: [0, -4] }) }],
          }}
        />
      ))}
    </View>
  );
}

function ChatBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";

  return (
    <View
      className={`max-w-[85%] rounded-2xl px-4 py-3 ${
        isUser
          ? "self-end bg-zinc-800"
          : "self-start bg-zinc-900 border border-zinc-800"
      }`}
    >
      <Text
        className={`text-sm leading-5 ${
          isUser ? "text-white" : "text-zinc-300"
        }`}
      >
        {message.content}
      </Text>
      <Text className="text-xs text-zinc-600 mt-1">
        {new Date(message.createdAt).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })}
      </Text>
    </View>
  );
}
