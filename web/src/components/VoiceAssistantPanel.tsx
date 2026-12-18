"use client";

import React, { useRef, useState } from "react";
import { Mic, MicOff, Send, ShieldCheck, Volume2, XCircle } from "lucide-react";
import { apiFetch, encodeFloat32ToWavBlob } from "@/lib/api";

export interface PendingAuthSummary {
  transaction_id: string;
  transaction_reference: string;
  recipient_institution: string;
  account_reference: string;
  category: string;
  amount: string;
  currency: string;
  platform_fee: string;
  total_payable: string;
  status: string;
  requires_pin: boolean;
}

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  intent?: string;
  confidence?: number;
  language?: string;
}

interface VoiceAssistantPanelProps {
  token: string;
  onPaymentCompleted: () => void;
}

type LangCode = "en" | "sn" | "nd";

const UI_COPY: Record<
  LangCode,
  {
    subtitle: string;
    welcome: string;
    micIdle: string;
    micListening: string;
    placeholder: string;
    send: string;
    authTitle: string;
    institution: string;
    account: string;
    amount: string;
    fee: string;
    total: string;
    pinPlaceholder: string;
    mfaPlaceholder: string;
    authorizeBtn: string;
    cancel: string;
    samples: string[];
  }
> = {
  en: {
    subtitle: "Self-hosted multilingual NLU (English, ChiShona, isiNdebele) — zero OpenAI dependency",
    welcome:
      "Hello! I am $hawn. Tap the microphone or type a command — e.g. 'Check my council rates', 'Pay my child's school fees', or 'Purchase electricity worth $20'.",
    micIdle: "Tap to speak naturally to $hawn",
    micListening: "Listening... Tap microphone again to send",
    placeholder: "Type a natural command (e.g., Pay $100 towards my school fees)...",
    send: "Send",
    authTitle: "Explicit Payment Authorization Required",
    institution: "Institution",
    account: "Account",
    amount: "Amount",
    fee: "Fee",
    total: "Total Payable",
    pinPlaceholder: "Enter Payment PIN",
    mfaPlaceholder: "MFA Code (if enabled)",
    authorizeBtn: "Authorize & Pay",
    cancel: "Cancel",
    samples: [
      "Show me all my outstanding bills",
      "Check my council rates",
      "Purchase electricity worth $20",
      "Remind me to pay my rates next month",
    ],
  },
  sn: {
    subtitle: "AI yemuno yemitauro mitatu (English, ChiShona, isiNdebele) — isina OpenAI",
    welcome:
      "Mhoro! Ndini $hawn. Bayai maikorofoni kana kunyora chikumbiro — semuenzaniso 'Tarisa mari yekanzuru', 'Bhadhara mari yechikoro', kana 'Tenga magetsi e$20 pamita 14253647586'.",
    micIdle: "Bayai mutaure neChiShona kuna $hawn",
    micListening: "Ndiri kuteerera... Bayai zvakare kuti mutumire",
    placeholder: "Nyorai chikumbiro chenyu (semuenzaniso: Bhadhara madhora 50)...",
    send: "Tumira",
    authTitle: "Mvumo yePIN Inodiwa Kuti Mubhadhare",
    institution: "Sangano",
    account: "Akaunti",
    amount: "Mari",
    fee: "Muripo",
    total: "Mari Yose",
    pinPlaceholder: "Isai PIN Yekubhadhara",
    mfaPlaceholder: "MFA Code (kana iripo)",
    authorizeBtn: "Tendera & Bhadhara",
    cancel: "Kanzura",
    samples: [
      "Ndiratidze mabhiri angu ose asina kubhadharwa",
      "Tarisa mari yekanzuru",
      "Tenga magetsi e$20 pamita 14253647586",
      "Bhadhara mari yechikoro yemwana wangu",
    ],
  },
  nd: {
    subtitle: "I-AI ezimeleyo yezilimi ezintathu (English, ChiShona, isiNdebele) — ngaphandle kwe-OpenAI",
    welcome:
      "Salibonani! Ngingu-$hawn. Cindezela umbhobho noma ubhale isicelo — isibonelo 'Ngikweleda malini ekhansilini?', 'Bhadala imali yesikolo', noma 'Thenga ugesi we$20 kumitha 14253647586'.",
    micIdle: "Cindezela ukhulume ngesiNdebele lo-$hawn",
    micListening: "Ngilalele... Cindezela futhi ukuthumela",
    placeholder: "Bhala isicelo sakho (isibonelo: Bhadala amadola angu 50)...",
    send: "Thumela",
    authTitle: "Imvumo ye-PIN Iyadingeka Ukubhadala",
    institution: "Inhlangano",
    account: "I-akhawunti",
    amount: "Imali",
    fee: "Imali yesevisi",
    total: "Isamba",
    pinPlaceholder: "Faka i-PIN Yokubhadala",
    mfaPlaceholder: "MFA Code (uma ikhona)",
    authorizeBtn: "Vuma & Bhadala",
    cancel: "Khansela",
    samples: [
      "Ngikhombise wonke amabhili ami",
      "Ngikweleda malini ekhansilini?",
      "Thenga ugesi we$20 kumitha 14253647586",
      "Bhadala imali yesikolo somntwana wami",
    ],
  },
};

export function VoiceAssistantPanel({ token, onPaymentCompleted }: VoiceAssistantPanelProps) {
  const [language, setLanguage] = useState<LangCode>("en");
  const [inputText, setInputText] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      role: "assistant",
      text: UI_COPY.en.welcome,
    },
  ]);
  const [isRecording, setIsRecording] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [pendingAuth, setPendingAuth] = useState<PendingAuthSummary | null>(null);
  const [pin, setPin] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const audioCtxRef = useRef<AudioContext | null>(null);
  const chunksRef = useRef<Float32Array[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const speechTranscriptRef = useRef<string>("");
  const recognitionRef = useRef<unknown>(null);

  const copy = UI_COPY[language];

  const handleLanguageChange = (code: LangCode) => {
    setLanguage(code);
    setTurns((prev) => {
      if (prev.length === 1 && prev[0].role === "assistant") {
        return [{ role: "assistant", text: UI_COPY[code].welcome, language: code }];
      }
      return [...prev, { role: "assistant", text: UI_COPY[code].welcome, language: code }];
    });
  };

  const speakAudioBase64 = (b64?: string, fallbackText?: string) => {
    if (b64) {
      const audio = new Audio(`data:audio/wav;base64,${b64}`);
      audio.play().catch(() => {});
    } else if (fallbackText && typeof window !== "undefined" && "speechSynthesis" in window) {
      const utt = new SpeechSynthesisUtterance(fallbackText);
      window.speechSynthesis.speak(utt);
    }
  };

  const handleSendText = async (textToSend?: string) => {
    const message = (textToSend ?? inputText).trim();
    if (!message || isBusy) return;
    setInputText("");
    setTurns((prev) => [...prev, { role: "user", text: message }]);
    setIsBusy(true);
    try {
      const res = await apiFetch<{
        conversation_id: string;
        reply: string;
        intent: string;
        confidence: number;
        language: string;
        pending_authorization?: PendingAuthSummary | null;
      }>("/api/v1/ai/chat", {
        method: "POST",
        token,
        body: JSON.stringify({
          message,
          conversation_id: conversationId,
          channel: "web",
          language,
        }),
      });
      setConversationId(res.conversation_id);
      if (res.language === "en" || res.language === "sn" || res.language === "nd") {
        setLanguage(res.language);
      }
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          intent: res.intent,
          confidence: res.confidence,
          language: res.language,
        },
      ]);
      if (res.pending_authorization) {
        setPendingAuth(res.pending_authorization);
        setAuthError(null);
      }
      speakAudioBase64(undefined, res.reply);
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        { role: "assistant", text: err instanceof Error ? err.message : "Failed to reach $hawn AI." },
      ]);
    } finally {
      setIsBusy(false);
    }
  };

  const toggleRecording = async () => {
    if (!isRecording) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        streamRef.current = stream;
        const AudioCtx =
          window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx({ sampleRate: 16000 });
        audioCtxRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const processor = ctx.createScriptProcessor(4096, 1, 1);
        chunksRef.current = [];
        processor.onaudioprocess = (ev) => {
          chunksRef.current.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
        };
        source.connect(processor);
        processor.connect(ctx.destination);

        speechTranscriptRef.current = "";
        const SpeechRec =
          (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
            .SpeechRecognition ||
          (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
        if (SpeechRec) {
          const rec = new SpeechRec() as {
            lang: string;
            continuous: boolean;
            onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
            start: () => void;
          };
          rec.lang = language === "sn" ? "sn-ZW" : language === "nd" ? "nd-ZW" : "en-US";
          rec.continuous = true;
          rec.onresult = (event) => {
            const parts: string[] = [];
            for (let i = 0; i < event.results.length; i++) {
              parts.push(event.results[i][0].transcript);
            }
            speechTranscriptRef.current = parts.join(" ");
          };
          rec.start();
          recognitionRef.current = rec;
        }
        setIsRecording(true);
      } catch {
        setTurns((prev) => [
          ...prev,
          { role: "assistant", text: "Microphone access was denied. You can type your payment command below." },
        ]);
      }
      return;
    }

    setIsRecording(false);
    setIsBusy(true);
    try {
      (recognitionRef.current as { stop?: () => void } | null)?.stop?.();
      streamRef.current?.getTracks().forEach((t) => t.stop());
      await audioCtxRef.current?.close();

      const totalLen = chunksRef.current.reduce((acc, c) => acc + c.length, 0);
      const merged = new Float32Array(totalLen);
      let offset = 0;
      for (const c of chunksRef.current) {
        merged.set(c, offset);
        offset += c.length;
      }
      const wavBlob = encodeFloat32ToWavBlob(merged, 16000);
      const form = new FormData();
      form.append("audio", wavBlob, "voice-command.wav");
      form.append("language", language);
      if (conversationId) form.append("conversation_id", conversationId);
      if (speechTranscriptRef.current) form.append("transcript_hint", speechTranscriptRef.current);

      const res = await apiFetch<{
        conversation_id?: string;
        transcript: string;
        speech_confidence: number;
        reply: string;
        intent?: string;
        confidence?: number;
        language?: string;
        tts_audio_base64?: string;
        pending_authorization?: PendingAuthSummary | null;
      }>("/api/v1/voice/interact", {
        method: "POST",
        token,
        body: form,
      });

      if (res.conversation_id) setConversationId(res.conversation_id);
      if (res.transcript) {
        setTurns((prev) => [...prev, { role: "user", text: `🎤 "${res.transcript}"` }]);
      }
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          intent: res.intent,
          confidence: res.confidence,
          language: res.language,
        },
      ]);
      if (res.pending_authorization) {
        setPendingAuth(res.pending_authorization);
      }
      speakAudioBase64(res.tts_audio_base64, res.reply);
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        { role: "assistant", text: err instanceof Error ? err.message : "Voice processing failed." },
      ]);
    } finally {
      setIsBusy(false);
    }
  };

  const confirmAndAuthorizePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pendingAuth) return;
    setAuthError(null);
    setIsBusy(true);
    try {
      const res = await apiFetch<{
        transaction_reference: string;
        status: string;
        receipt?: { receipt_number: string; utility_token?: string | null } | null;
      }>(`/api/v1/payments/${pendingAuth.transaction_id}/authorize`, {
        method: "POST",
        token,
        body: JSON.stringify({
          pin,
          confirmed: true,
          mfa_code: mfaCode || null,
        }),
      });
      const rcpNum = res.receipt?.receipt_number || "Issued";
      const tokenPart = res.receipt?.utility_token ? ` • Token: ${res.receipt.utility_token}` : "";
      const confirmMsg =
        res.status === "SUCCESSFUL"
          ? language === "sn"
            ? `Kubhadhara kwabudirira! Reference: ${res.transaction_reference}. Risiti: ${rcpNum}.${tokenPart}`
            : language === "nd"
            ? `Ukubhadala kuphumelele! I-Reference: ${res.transaction_reference}. Irisithi: ${rcpNum}.${tokenPart}`
            : `Payment confirmed! Reference ${res.transaction_reference}. Receipt: ${rcpNum}.${tokenPart}`
          : `Payment status updated to ${res.status} (${res.transaction_reference}).`;

      setTurns((prev) => [...prev, { role: "assistant", text: confirmMsg }]);
      setPendingAuth(null);
      setPin("");
      setMfaCode("");
      onPaymentCompleted();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authorization failed.");
    } finally {
      setIsBusy(false);
    }
  };

  const cancelPending = async () => {
    if (!pendingAuth) return;
    try {
      await apiFetch(`/api/v1/payments/${pendingAuth.transaction_id}/cancel`, {
        method: "POST",
        token,
      });
      const msg =
        language === "sn"
          ? `Chikumbiro chekubhadhara ${pendingAuth.transaction_reference} chakanzurwa.`
          : language === "nd"
          ? `Isicelo sokubhadala ${pendingAuth.transaction_reference} sesikhanseliwe.`
          : `Payment request ${pendingAuth.transaction_reference} cancelled.`;
      setTurns((prev) => [...prev, { role: "assistant", text: msg }]);
    } finally {
      setPendingAuth(null);
      setPin("");
    }
  };

  return (
    <section className="rounded-2xl border border-emerald-800/60 bg-[#0b1f1c] p-5 shadow-xl">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-900/60 pb-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Volume2 className="h-5 w-5 text-emerald-400" />
            $hawn Voice &amp; Smart Payment Assistant
          </h2>
          <p className="text-xs text-slate-400">{copy.subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          {(["en", "sn", "nd"] as const).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => handleLanguageChange(code)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                language === code
                  ? "bg-emerald-500 text-slate-950"
                  : "bg-emerald-950 text-emerald-200 hover:bg-emerald-900"
              }`}
            >
              {code === "en" ? "English" : code === "sn" ? "ChiShona" : "isiNdebele"}
            </button>
          ))}
        </div>
      </div>

      {/* Prominent Voice Microphone Button */}
      <div className="my-5 flex flex-col items-center justify-center rounded-xl bg-[#071714] p-5 border border-emerald-900/50">
        <button
          type="button"
          onClick={toggleRecording}
          disabled={isBusy}
          aria-label={isRecording ? "Stop voice recording" : "Start speaking to Shawn"}
          className={`flex h-20 w-20 items-center justify-center rounded-full shadow-lg transition-all ${
            isRecording
              ? "bg-rose-500 animate-pulse ring-4 ring-rose-400/40"
              : "bg-gradient-to-br from-emerald-400 to-emerald-600 hover:scale-105 ring-4 ring-emerald-500/25"
          }`}
        >
          {isRecording ? <MicOff className="h-9 w-9 text-white" /> : <Mic className="h-9 w-9 text-slate-950" />}
        </button>
        <p className="mt-3 text-sm font-semibold text-emerald-200">
          {isRecording ? copy.micListening : copy.micIdle}
        </p>
        <div className="mt-3 flex flex-wrap justify-center gap-2">
          {copy.samples.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => handleSendText(sample)}
              className="rounded-full border border-emerald-800/80 bg-[#102925] px-3 py-1 text-xs text-emerald-200 hover:border-amber-400/70 transition"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation Log */}
      <div className="max-h-72 space-y-3 overflow-y-auto pr-1">
        {turns.map((turn, idx) => (
          <div
            key={idx}
            className={`rounded-xl p-3 text-sm whitespace-pre-line ${
              turn.role === "user"
                ? "ml-8 bg-emerald-900/50 text-emerald-50 border border-emerald-700/40"
                : "mr-8 bg-[#102925] text-slate-100 border border-emerald-900/60"
            }`}
          >
            <div>{turn.text}</div>
            {turn.intent && (
              <div className="mt-1.5 flex items-center gap-2 text-[11px] text-amber-300/90">
                <span>Intent: {turn.intent}</span>
                {typeof turn.confidence === "number" && (
                  <span>• Confidence: {(turn.confidence * 100).toFixed(0)}%</span>
                )}
                {turn.language && <span>• Lang: {turn.language.toUpperCase()}</span>}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Explicit Authorization Summary Card */}
      {pendingAuth && (
        <form
          onSubmit={confirmAndAuthorizePayment}
          className="mt-4 rounded-xl border-2 border-amber-400/70 bg-amber-950/30 p-4 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-amber-300 flex items-center gap-2">
              <ShieldCheck className="h-4 w-4" />
              {copy.authTitle} ({pendingAuth.transaction_reference})
            </h3>
            <button type="button" onClick={cancelPending} className="text-xs text-rose-300 hover:underline flex items-center gap-1">
              <XCircle className="h-3.5 w-3.5" /> {copy.cancel}
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs text-slate-200 sm:grid-cols-3">
            <div><span className="text-slate-400">{copy.institution}:</span> {pendingAuth.recipient_institution}</div>
            <div><span className="text-slate-400">{copy.account}:</span> {pendingAuth.account_reference}</div>
            <div><span className="text-slate-400">{copy.amount}:</span> {pendingAuth.amount} {pendingAuth.currency}</div>
            <div><span className="text-slate-400">{copy.fee}:</span> {pendingAuth.platform_fee} {pendingAuth.currency}</div>
            <div className="font-bold text-amber-300">
              {copy.total}: {pendingAuth.total_payable} {pendingAuth.currency}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="password"
              inputMode="numeric"
              required
              maxLength={6}
              placeholder={copy.pinPlaceholder}
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              className="rounded-lg border border-amber-500/50 bg-[#061311] px-3 py-2 text-sm text-white placeholder-slate-400"
            />
            <input
              type="text"
              maxLength={6}
              placeholder={copy.mfaPlaceholder}
              value={mfaCode}
              onChange={(e) => setMfaCode(e.target.value)}
              className="rounded-lg border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white placeholder-slate-400"
            />
            <button
              type="submit"
              disabled={isBusy}
              className="rounded-lg bg-amber-400 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-amber-300 transition"
            >
              {copy.authorizeBtn}
            </button>
          </div>
          {authError && <p className="text-xs text-rose-400">{authError}</p>}
        </form>
      )}

      {/* Text Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSendText();
        }}
        className="mt-4 flex gap-2"
      >
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder={copy.placeholder}
          className="flex-1 rounded-xl border border-emerald-800 bg-[#061311] px-4 py-2.5 text-sm text-white placeholder-slate-400 focus:border-emerald-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={isBusy}
          className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-slate-950 hover:bg-emerald-400 transition"
        >
          <Send className="h-4 w-4" />
          {copy.send}
        </button>
      </form>
    </section>
  );
}
