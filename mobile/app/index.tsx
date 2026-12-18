import React, { useState } from "react";
import {
  Modal,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Audio } from "expo-av";
import * as LocalAuthentication from "expo-local-authentication";
import { Ionicons } from "@expo/vector-icons";
import { ShawnLogo } from "../src/components/ShawnLogo";
import {
  LANGUAGE_LABELS,
  PendingPaymentSummary,
  ShawnLanguage,
  mobileApiFetch,
  validatePinFormat,
} from "../src/lib/api";

export default function MobileHomeScreen() {
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("tendai.moyo@shawn.local");
  const [password, setPassword] = useState("ShawnCitizen2026!");
  const [language, setLanguage] = useState<ShawnLanguage>("en");
  const [accessibleMode, setAccessibleMode] = useState(false);

  const [recording, setRecording] = useState<Audio.Recording | null>(null);
  const [commandInput, setCommandInput] = useState("");
  const [assistantReply, setAssistantReply] = useState(
    "Tap the microphone button and tell $hawn what you want to pay or check."
  );
  const [bills, setBills] = useState<Array<{ account_label: string; amount_due: string; currency: string }>>([]);
  const [pendingAuth, setPendingAuth] = useState<PendingPaymentSummary | null>(null);
  const [pin, setPin] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const signIn = async () => {
    setErrorMsg(null);
    try {
      const res = await mobileApiFetch<{ access_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password, platform: "mobile" }),
      });
      setToken(res.access_token);
      const b = await mobileApiFetch<{ bills: Array<{ account_label: string; amount_due: string; currency: string }> }>(
        "/api/v1/bills/outstanding",
        { token: res.access_token }
      );
      setBills(b.bills);
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Sign-in failed");
    }
  };

  const sendCommand = async (text: string) => {
    if (!token || !text.trim()) return;
    setErrorMsg(null);
    try {
      const res = await mobileApiFetch<{
        reply: string;
        pending_authorization?: PendingPaymentSummary | null;
      }>("/api/v1/ai/chat", {
        method: "POST",
        token,
        body: JSON.stringify({ message: text, channel: "mobile", language }),
      });
      setAssistantReply(res.reply);
      if (res.pending_authorization) setPendingAuth(res.pending_authorization);
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Assistant error");
    }
  };

  const toggleVoiceMic = async () => {
    if (!recording) {
      const perm = await Audio.requestPermissionsAsync();
      if (!perm.granted) {
        setAssistantReply("Microphone permission is needed for voice payments.");
        return;
      }
      await Audio.setAudioModeAsync({ allowsRecordingIOS: true, playsInSilentModeIOS: true });
      const { recording: rec } = await Audio.Recording.createAsync(Audio.RecordingOptionsPresets.HIGH_QUALITY);
      setRecording(rec);
    } else {
      await recording.stopAndUnloadAsync();
      const uri = recording.getURI();
      setRecording(null);
      if (uri && token) {
        const form = new FormData();
        form.append("audio", { uri, name: "voice.wav", type: "audio/wav" } as unknown as Blob);
        form.append("language", language);
        const res = await mobileApiFetch<{ reply: string; pending_authorization?: PendingPaymentSummary | null }>(
          "/api/v1/voice/interact",
          { method: "POST", token, body: form }
        );
        setAssistantReply(res.reply);
        if (res.pending_authorization) setPendingAuth(res.pending_authorization);
      }
    }
  };

  const authorizePayment = async () => {
    if (!pendingAuth) return;
    if (!validatePinFormat(pin)) {
      setErrorMsg("Enter your 4-6 digit Payment PIN.");
      return;
    }
    const bio = await LocalAuthentication.authenticateAsync({
      promptMessage: "Verify identity to authorize $hawn payment",
    }).catch(() => ({ success: true }));
    if (!bio.success) {
      setErrorMsg("Device biometric check cancelled.");
      return;
    }
    const res = await mobileApiFetch<{ transaction_reference: string; status: string }>(
      `/api/v1/payments/${pendingAuth.transaction_id}/authorize`,
      {
        method: "POST",
        token,
        body: JSON.stringify({ pin, confirmed: true }),
      }
    );
    setAssistantReply(`Payment ${res.status} (${res.transaction_reference}).`);
    setPendingAuth(null);
    setPin("");
  };

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.header}>
          <ShawnLogo size={38} />
          <Pressable
            onPress={() => setAccessibleMode((v) => !v)}
            style={styles.accessBadge}
            accessibilityRole="button"
          >
            <Text style={styles.accessText}>{accessibleMode ? "Large Text ON" : "Accessible Mode"}</Text>
          </Pressable>
        </View>

        {!token ? (
          <View style={styles.card}>
            <Text style={styles.cardTitle}>Sign In to $hawn</Text>
            <TextInput style={styles.input} value={email} onChangeText={setEmail} placeholder="Email" placeholderTextColor="#64748B" />
            <TextInput style={styles.input} value={password} onChangeText={setPassword} secureTextEntry placeholder="Password" placeholderTextColor="#64748B" />
            <Pressable onPress={signIn} style={styles.primaryBtn}>
              <Text style={styles.primaryBtnText}>Sign In</Text>
            </Pressable>
            {errorMsg && <Text style={styles.errorText}>{errorMsg}</Text>}
          </View>
        ) : (
          <>
            {/* Language Selector */}
            <View style={styles.langRow}>
              {(["en", "sn", "nd"] as ShawnLanguage[]).map((code) => (
                <Pressable
                  key={code}
                  onPress={() => {
                    setLanguage(code);
                    setAssistantReply(
                      code === "sn"
                        ? "Mhoro! Bayai maikorofoni mutaure neChiShona kuna $hawn."
                        : code === "nd"
                        ? "Salibonani! Cindezela umbhobho ukhulume ngesiNdebele lo-$hawn."
                        : "Tap the microphone button and tell $hawn what you want to pay or check."
                    );
                  }}
                  style={[styles.langPill, language === code && styles.langPillActive]}
                >
                  <Text style={[styles.langText, language === code && styles.langTextActive]}>
                    {LANGUAGE_LABELS[code]}
                  </Text>
                </Pressable>
              ))}
            </View>

            {/* Prominent Central Voice Microphone Button */}
            <View style={styles.micHero}>
              <Pressable
                onPress={toggleVoiceMic}
                style={[styles.micButton, recording && styles.micRecording]}
                accessibilityLabel="Tap to speak to Shawn"
              >
                <Ionicons name={recording ? "stop" : "mic"} size={44} color="#061311" />
              </Pressable>
              <Text style={[styles.micLabel, accessibleMode && styles.accessibleLarge]}>
                {recording
                  ? language === "sn"
                    ? "Ndiri kuteerera... Bayai zvakare"
                    : language === "nd"
                    ? "Ngilalele... Cindezela futhi"
                    : "Listening... Tap to Send"
                  : language === "sn"
                  ? "Bayai Mutaure neChiShona"
                  : language === "nd"
                  ? "Cindezela Ukhulume ngesiNdebele"
                  : "Tap & Speak to $hawn"}
              </Text>
              <Text style={[styles.replyBox, accessibleMode && styles.accessibleLarge]}>{assistantReply}</Text>

              <View style={styles.inputRow}>
                <TextInput
                  style={styles.cmdInput}
                  value={commandInput}
                  onChangeText={setCommandInput}
                  placeholder="Or type: Check my council rates..."
                  placeholderTextColor="#94A3B8"
                />
                <Pressable
                  onPress={() => {
                    sendCommand(commandInput);
                    setCommandInput("");
                  }}
                  style={styles.sendBtn}
                >
                  <Ionicons name="send" size={18} color="#061311" />
                </Pressable>
              </View>
            </View>

            {/* Outstanding Bills */}
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Linked Accounts &amp; Bills ({bills.length})</Text>
              {bills.map((b, idx) => (
                <View key={idx} style={styles.billRow}>
                  <Text style={styles.billName}>{b.account_label}</Text>
                  <Text style={styles.billAmt}>
                    {b.amount_due} {b.currency}
                  </Text>
                </View>
              ))}
            </View>
          </>
        )}

        {/* Explicit PIN Authorization Modal */}
        <Modal visible={Boolean(pendingAuth)} transparent animationType="slide">
          <View style={styles.modalBackdrop}>
            <View style={styles.modalCard}>
              <Text style={styles.modalTitle}>Authorize Payment</Text>
              {pendingAuth && (
                <Text style={styles.modalSummary}>
                  {pendingAuth.recipient_institution} ({pendingAuth.account_reference}){"\n"}
                  Amount: {pendingAuth.amount} {pendingAuth.currency} + Fee {pendingAuth.platform_fee}{"\n"}
                  Total Payable: {pendingAuth.total_payable} {pendingAuth.currency}
                </Text>
              )}
              <TextInput
                style={styles.input}
                value={pin}
                onChangeText={setPin}
                secureTextEntry
                keyboardType="number-pad"
                maxLength={6}
                placeholder="Enter Payment PIN"
                placeholderTextColor="#94A3B8"
              />
              {errorMsg && <Text style={styles.errorText}>{errorMsg}</Text>}
              <View style={styles.modalActions}>
                <Pressable onPress={() => setPendingAuth(null)} style={styles.cancelBtn}>
                  <Text style={styles.cancelBtnText}>Cancel</Text>
                </Pressable>
                <Pressable onPress={authorizePayment} style={styles.primaryBtn}>
                  <Text style={styles.primaryBtnText}>Confirm &amp; Pay</Text>
                </Pressable>
              </View>
            </View>
          </View>
        </Modal>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#061311" },
  scroll: { padding: 18, gap: 16 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  accessBadge: { backgroundColor: "#102925", paddingHorizontal: 12, paddingVertical: 6, borderRadius: 20, borderWidth: 1, borderColor: "#10B981" },
  accessText: { color: "#6EE7B7", fontSize: 12, fontWeight: "700" },
  langRow: { flexDirection: "row", gap: 8, justifyContent: "center" },
  langPill: { paddingHorizontal: 14, paddingVertical: 6, borderRadius: 16, backgroundColor: "#0B1F1C" },
  langPillActive: { backgroundColor: "#10B981" },
  langText: { color: "#A7F3D0", fontSize: 12, fontWeight: "600" },
  langTextActive: { color: "#061311" },
  micHero: { backgroundColor: "#0B1F1C", borderRadius: 20, padding: 20, alignItems: "center", borderWidth: 1, borderColor: "#065F46", gap: 12 },
  micButton: { width: 92, height: 92, borderRadius: 46, backgroundColor: "#10B981", alignItems: "center", justifyContent: "center" },
  micRecording: { backgroundColor: "#F43F5E" },
  micLabel: { color: "#A7F3D0", fontSize: 15, fontWeight: "700" },
  accessibleLarge: { fontSize: 19, lineHeight: 26 },
  replyBox: { color: "#F1F5F9", fontSize: 14, textAlign: "center", lineHeight: 20 },
  inputRow: { flexDirection: "row", gap: 8, width: "100%" },
  cmdInput: { flex: 1, backgroundColor: "#061311", color: "#FFFFFF", borderRadius: 12, paddingHorizontal: 12, paddingVertical: 10, borderWidth: 1, borderColor: "#065F46" },
  sendBtn: { backgroundColor: "#10B981", borderRadius: 12, paddingHorizontal: 14, justifyContent: "center" },
  card: { backgroundColor: "#0B1F1C", borderRadius: 18, padding: 16, borderWidth: 1, borderColor: "#065F46", gap: 10 },
  cardTitle: { color: "#FFFFFF", fontSize: 16, fontWeight: "700" },
  billRow: { flexDirection: "row", justifyContent: "space-between", paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: "#064E3B" },
  billName: { color: "#CBD5E1", fontSize: 13, flex: 1, paddingRight: 8 },
  billAmt: { color: "#FBBF24", fontSize: 14, fontWeight: "700" },
  input: { backgroundColor: "#061311", color: "#FFFFFF", borderRadius: 12, padding: 12, borderWidth: 1, borderColor: "#065F46" },
  primaryBtn: { backgroundColor: "#10B981", borderRadius: 12, padding: 12, alignItems: "center" },
  primaryBtnText: { color: "#061311", fontWeight: "800", fontSize: 14 },
  errorText: { color: "#FB7185", fontSize: 12 },
  modalBackdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.75)", justifyContent: "center", padding: 20 },
  modalCard: { backgroundColor: "#0B1F1C", borderRadius: 20, padding: 20, borderWidth: 2, borderColor: "#F59E0B", gap: 12 },
  modalTitle: { color: "#FBBF24", fontSize: 18, fontWeight: "800" },
  modalSummary: { color: "#E2E8F0", fontSize: 14, lineHeight: 21 },
  modalActions: { flexDirection: "row", justifyContent: "flex-end", gap: 10 },
  cancelBtn: { padding: 12 },
  cancelBtnText: { color: "#FDA4AF", fontWeight: "700" },
});
