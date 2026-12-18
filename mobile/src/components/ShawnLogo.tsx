import React from "react";
import { StyleSheet, Text, View } from "react-native";

export function ShawnLogo() {
  return (
    <View style={styles.row} accessibilityLabel="$hawn Smart Payments">
      <View style={styles.textWrap}>
        <Text style={styles.wordmark}>
          <Text style={styles.dollar}>$</Text>hawn
        </Text>
        <Text style={styles.subtitle}>SMART PAYMENTS</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center" },
  textWrap: { flexDirection: "column" },
  wordmark: { fontSize: 24, fontWeight: "800", color: "#FFFFFF" },
  dollar: { color: "#F59E0B" },
  subtitle: { fontSize: 10, fontWeight: "700", color: "#6EE7B7", letterSpacing: 1.4 },
});
