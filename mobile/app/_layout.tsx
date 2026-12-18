import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";

export default function MobileRootLayout() {
  return (
    <>
      <StatusBar style="light" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: "#061311" },
          headerTintColor: "#FFFFFF",
          contentStyle: { backgroundColor: "#061311" },
        }}
      >
        <Stack.Screen name="index" options={{ headerShown: false }} />
      </Stack>
    </>
  );
}
