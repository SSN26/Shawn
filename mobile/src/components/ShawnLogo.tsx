import React from "react";
import { StyleSheet, Text, View } from "react-native";
import Svg, { Defs, LinearGradient, Path, Rect, Stop } from "react-native-svg";

export function ShawnLogo({ size = 40 }: { size?: number }) {
  return (
    <View style={styles.row} accessibilityLabel="$hawn Intelligent AI Payments">
      <Svg width={size} height={size} viewBox="0 0 64 64">
        <Defs>
          <LinearGradient id="mBg" x1="0" y1="0" x2="64" y2="64">
            <Stop offset="0%" stopColor="#10B981" />
            <Stop offset="100%" stopColor="#047857" />
          </LinearGradient>
        </Defs>
        <Rect x="2" y="2" width="60" height="60" rx="16" fill="url(#mBg)" />
        <Path d="M32 10V54" stroke="#F59E0B" strokeWidth="4.2" strokeLinecap="round" />
        <Path
          d="M42 20.5C42 16.5 37.5 14 32 14C26 14 21.5 17 21.5 21.5C21.5 26.5 26.8 28.5 32.5 30C38.5 31.6 43 33.8 43 39.2C43 44.2 38.2 47.5 32 47.5C25.8 47.5 21.2 44.8 20.5 40.5"
          stroke="#FFFFFF"
          strokeWidth="4.8"
          strokeLinecap="round"
          fill="none"
        />
      </Svg>
      <View style={styles.textWrap}>
        <Text style={styles.wordmark}>
          <Text style={styles.dollar}>$</Text>hawn
        </Text>
        <Text style={styles.subtitle}>AI PAYMENTS</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 10 },
  textWrap: { flexDirection: "column" },
  wordmark: { fontSize: 22, fontWeight: "800", color: "#FFFFFF" },
  dollar: { color: "#F59E0B" },
  subtitle: { fontSize: 10, fontWeight: "700", color: "#6EE7B7", letterSpacing: 1.4 },
});
