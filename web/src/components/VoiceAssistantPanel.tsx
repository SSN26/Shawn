"use client";

import React, { useRef, useState } from "react";
import { Building2, CheckCircle2, Download, Eye, EyeOff, Globe, GraduationCap, Mic, MicOff, Send, ShieldCheck, Volume2, XCircle, Zap } from "lucide-react";
import { apiFetch, API_BASE, encodeFloat32ToWavBlob } from "@/lib/api";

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

export interface CatalogBillerItem {
  biller_id: string;
  biller_code: string;
  display_name: string;
  category: string;
  institution_id: string;
  institution_name: string;
  city: string;
}

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  intent?: string;
  confidence?: number;
  language?: string;
  receiptId?: string;
  receiptNumber?: string;
  zesaToken?: string | null;
}

interface VoiceAssistantPanelProps {
  token: string;
  catalog: CatalogBillerItem[];
  onPaymentCompleted: () => void;
}

type LangCode = "en" | "sn" | "nd" | "sw" | "fr" | "pt" | "de";
type GuidedFlowType = "council" | "school" | "zesa" | null;

const LANGUAGE_OPTIONS: Array<{ code: LangCode; label: string; speechLocale: string }> = [
  { code: "en", label: "English", speechLocale: "en-US" },
  { code: "sn", label: "ChiShona", speechLocale: "en-ZA" },
  { code: "nd", label: "isiNdebele", speechLocale: "en-ZA" },
  { code: "sw", label: "Kiswahili", speechLocale: "sw-KE" },
  { code: "fr", label: "Français", speechLocale: "fr-FR" },
  { code: "pt", label: "Português", speechLocale: "pt-PT" },
  { code: "de", label: "Deutsch", speechLocale: "de-DE" },
];

const SPEECH_LOCALE_BY_LANG: Record<LangCode, string> = {
  en: "en-US",
  sn: "en-ZA",
  nd: "en-ZA",
  sw: "sw-KE",
  fr: "fr-FR",
  pt: "pt-PT",
  de: "de-DE",
};

const UI_COPY: Record<
  LangCode,
  {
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
    payCouncilBtn: string;
    paySchoolBtn: string;
    buyZesaBtn: string;
    councilHeading: string;
    schoolHeading: string;
    zesaHeading: string;
    councilAcctLabel: string;
    studentNumLabel: string;
    zesaMeterLabel: string;
    validateBtn: string;
    proceedBtn: string;
    closeBtn: string;
    preparedTemplate: string;
    pdfBtn: string;
  }
> = {
  en: {
    welcome:
      "Hello! I am $hawn. Choose Pay Council, Pay School Fees, Buy / Pay ZESA below, or speak/type any payment instruction.",
    micIdle: "Tap to speak naturally to $hawn",
    micListening: "Listening... Tap microphone again to send",
    placeholder: "Type a natural command (e.g., Pay NUST fees $200, Pay Bulawayo council $50, Buy ZESA $20)...",
    send: "Send",
    authTitle: "Explicit Payment Authorization Required",
    institution: "Institution",
    account: "Account",
    amount: "Amount",
    fee: "Fee",
    total: "Total Payable",
    pinPlaceholder: "Enter PIN",
    mfaPlaceholder: "MFA Code (if enabled)",
    authorizeBtn: "Authorize & Pay",
    cancel: "Cancel",
    payCouncilBtn: "Pay Council",
    paySchoolBtn: "Pay School Fees",
    buyZesaBtn: "Buy / Pay ZESA",
    councilHeading: "Pay Council — Select Council & Validate Account",
    schoolHeading: "Pay School Fees — Select School & Validate Student #",
    zesaHeading: "Buy / Pay ZESA — Validate Meter & Generate Token",
    councilAcctLabel: "Council Account Number",
    studentNumLabel: "Student Number",
    zesaMeterLabel: "ZESA Account / Meter Number (e.g. 14253647586)",
    validateBtn: "Validate",
    proceedBtn: "Proceed to Pay",
    closeBtn: "Close",
    preparedTemplate: "Prepared payment {ref} for {inst} ({acct}): {amt} {ccy} + Fee {fee} = {tot} {ccy}. Enter your PIN below to authorize.",
    pdfBtn: "Download PDF Receipt",
  },
  sn: {
    welcome:
      "Mhoro! Ndini $hawn. Sarudzai Bhadhara Kanzuru, Bhadhara Chikoro, kana Tenga / Bhadhara ZESA pasi apa, kana kutaura nemaikorofoni.",
    micIdle: "Bayai mutaure neChiShona kuna $hawn",
    micListening: "Ndiri kuteerera... Bayai zvakare kuti mutumire",
    placeholder: "Nyorai chikumbiro chenyu (semuenzaniso: Bhadhara NUST $200, Bhadhara kanzuru $50, Tenga ZESA $20)...",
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
    payCouncilBtn: "Bhadhara Kanzuru",
    paySchoolBtn: "Bhadhara Chikoro",
    buyZesaBtn: "Tenga / Bhadhara ZESA",
    councilHeading: "Bhadhara Kanzuru — Sarudzai Kanzuru & Simbisai Akaunti",
    schoolHeading: "Bhadhara Chikoro — Sarudzai Chikoro & Simbisai Nhamba yeMwana",
    zesaHeading: "Tenga / Bhadhara ZESA — Simbisai Mita & Tora Token",
    councilAcctLabel: "Nhamba yeAkaunti yeKanzuru",
    studentNumLabel: "Nhamba yeMwana (Student #)",
    zesaMeterLabel: "Nhamba yeMita yeZESA (sa 14253647586)",
    validateBtn: "Simbisa",
    proceedBtn: "Enderera Kuti Ubhadhare",
    closeBtn: "Vhara",
    preparedTemplate: "Bhadharo {ref} re {inst} ({acct}) ragadzirwa: {amt} {ccy} + Muripo {fee} = {tot} {ccy}. Isai PIN yenyu pasi apa kuti mutendere.",
    pdfBtn: "Dhaunirodha Risiti yePDF",
  },
  nd: {
    welcome:
      "Salibonani! Ngingu-$hawn. Khetha i-Bhadala Ikhansili, Bhadala Isikolo, noma Thenga / Bhadala i-ZESA ngezansi, noma ukhulume ngombhobho.",
    micIdle: "Cindezela ukhulume ngesiNdebele lo-$hawn",
    micListening: "Ngilalele... Cindezela futhi ukuthumela",
    placeholder: "Bhala isicelo sakho (isibonelo: Bhadala i-NUST $200, Bhadala ikhansili $50, Thenga i-ZESA $20)...",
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
    payCouncilBtn: "Bhadala Ikhansili",
    paySchoolBtn: "Bhadala Isikolo",
    buyZesaBtn: "Thenga / Bhadala i-ZESA",
    councilHeading: "Bhadala Ikhansili — Khetha Ikhansili & Uqinisekise I-akhawunti",
    schoolHeading: "Bhadala Isikolo — Khetha Isikolo & Uqinisekise Inombolo Yomfundi",
    zesaHeading: "Thenga / Bhadala i-ZESA — Qinisekisa Imitha & Thola Itokheni",
    councilAcctLabel: "Inombolo Ye-akhawunti Yekhansili",
    studentNumLabel: "Inombolo Yomfundi (Student #)",
    zesaMeterLabel: "Inombolo Yemitha Ye-ZESA (isibonelo 14253647586)",
    validateBtn: "Qinisekisa",
    proceedBtn: "Qhubeka Ukubhadala",
    closeBtn: "Vala",
    preparedTemplate: "Ukubhadala {ref} kwe-{inst} ({acct}) sekulungile: {amt} {ccy} + Imali yesevisi {fee} = {tot} {ccy}. Faka i-PIN yakho ngezansi ukuze uvume.",
    pdfBtn: "Landa Irisithi ye-PDF",
  },
  sw: {
    welcome:
      "Habari! Mimi ni $hawn. Chagua Lipa Baraza, Lipa Ada ya Shule, au Nunua / Lipa ZESA hapa chini, au zungumza/andika agizo lolote la malipo.",
    micIdle: "Bonyeza kuzungumza na $hawn kwa Kiswahili",
    micListening: "Ninasikiliza... Bonyeza tena kutuma",
    placeholder: "Andika ombi lako (k.m. Lipa NUST $200, Lipa baraza la Harare $50, Nunua ZESA $20)...",
    send: "Tuma",
    authTitle: "Idhini ya PIN Inahitajika Ili Kulipa",
    institution: "Taasisi",
    account: "Akaunti",
    amount: "Kiasi",
    fee: "Ada",
    total: "Jumla",
    pinPlaceholder: "Weka PIN ya Malipo",
    mfaPlaceholder: "Nambari ya MFA (ikiwa imewashwa)",
    authorizeBtn: "Idhinisha & Lipa",
    cancel: "Ghairi",
    payCouncilBtn: "Lipa Baraza",
    paySchoolBtn: "Lipa Ada ya Shule",
    buyZesaBtn: "Nunua / Lipa ZESA",
    councilHeading: "Lipa Baraza — Chagua Baraza & Thibitisha Akaunti",
    schoolHeading: "Lipa Ada ya Shule — Chagua Shule & Thibitisha Mwanafunzi",
    zesaHeading: "Nunua / Lipa ZESA — Thibitisha Mita & Pata Tokeni",
    councilAcctLabel: "Nambari ya Akaunti ya Baraza",
    studentNumLabel: "Nambari ya Mwanafunzi",
    zesaMeterLabel: "Nambari ya Mita ya ZESA (k.m. 14253647586)",
    validateBtn: "Thibitisha",
    proceedBtn: "Endelea Kulipa",
    closeBtn: "Funga",
    preparedTemplate: "Malipo {ref} kwa {inst} ({acct}) yako tayari: {amt} {ccy} + Ada {fee} = {tot} {ccy}. Weka PIN yako hapa chini kuidhinisha.",
    pdfBtn: "Pakua Risiti ya PDF",
  },
  fr: {
    welcome:
      "Bonjour ! Je suis $hawn. Choisissez Payer la Mairie, Payer Frais Scolaires, ou Acheter / Payer ZESA ci-dessous, ou parlez/tapez toute instruction de paiement.",
    micIdle: "Appuyez pour parler en français à $hawn",
    micListening: "À l'écoute... Appuyez à nouveau pour envoyer",
    placeholder: "Tapez une commande (ex. Payer NUST 200 $, Payer mairie Harare 50 $, Acheter ZESA 20 $)...",
    send: "Envoyer",
    authTitle: "Autorisation par code PIN requise",
    institution: "Institution",
    account: "Compte",
    amount: "Montant",
    fee: "Frais",
    total: "Total à payer",
    pinPlaceholder: "Saisir le code PIN",
    mfaPlaceholder: "Code MFA (si activé)",
    authorizeBtn: "Autoriser & Payer",
    cancel: "Annuler",
    payCouncilBtn: "Payer la Mairie",
    paySchoolBtn: "Payer Frais Scolaires",
    buyZesaBtn: "Acheter / Payer ZESA",
    councilHeading: "Payer la Mairie — Choisir & Valider le Compte",
    schoolHeading: "Payer Frais Scolaires — Choisir l'École & Valider l'Élève",
    zesaHeading: "Acheter / Payer ZESA — Valider le Compteur & Jeton",
    councilAcctLabel: "Numéro de compte municipal",
    studentNumLabel: "Numéro d'étudiant",
    zesaMeterLabel: "Numéro de compteur ZESA (ex. 14253647586)",
    validateBtn: "Valider",
    proceedBtn: "Continuer le paiement",
    closeBtn: "Fermer",
    preparedTemplate: "Paiement {ref} pour {inst} ({acct}) prêt : {amt} {ccy} + Frais {fee} = {tot} {ccy}. Saisissez votre PIN ci-dessous pour autoriser.",
    pdfBtn: "Télécharger le reçu PDF",
  },
  pt: {
    welcome:
      "Olá! Eu sou o $hawn. Escolha Pagar Município, Pagar Propinas ou Comprar / Pagar ZESA abaixo, ou fale/escreva qualquer instrução de pagamento.",
    micIdle: "Toque para falar em português com o $hawn",
    micListening: "A ouvir... Toque novamente para enviar",
    placeholder: "Escreva um pedido (ex. Pagar NUST $200, Pagar município Harare $50, Comprar ZESA $20)...",
    send: "Enviar",
    authTitle: "Autorização Explícita por PIN Necessária",
    institution: "Instituição",
    account: "Conta",
    amount: "Valor",
    fee: "Taxa",
    total: "Total a Pagar",
    pinPlaceholder: "Introduza o PIN de Pagamento",
    mfaPlaceholder: "Código MFA (se ativo)",
    authorizeBtn: "Autorizar & Pagar",
    cancel: "Cancelar",
    payCouncilBtn: "Pagar Município",
    paySchoolBtn: "Pagar Propinas",
    buyZesaBtn: "Comprar / Pagar ZESA",
    councilHeading: "Pagar Município — Selecionar & Validar Conta",
    schoolHeading: "Pagar Propinas — Selecionar Escola & Validar Aluno",
    zesaHeading: "Comprar / Pagar ZESA — Validar Contador & Gerar Token",
    councilAcctLabel: "Número da Conta Municipal",
    studentNumLabel: "Número de Estudante",
    zesaMeterLabel: "Número do Contador ZESA (ex. 14253647586)",
    validateBtn: "Validar",
    proceedBtn: "Prosseguir para Pagar",
    closeBtn: "Fechar",
    preparedTemplate: "Pagamento {ref} para {inst} ({acct}) preparado: {amt} {ccy} + Taxa {fee} = {tot} {ccy}. Introduza o seu PIN abaixo para autorizar.",
    pdfBtn: "Baixar Recibo em PDF",
  },
  de: {
    welcome:
      "Hallo! Ich bin $hawn. Wählen Sie unten Gemeinde bezahlen, Schulgebühren bezahlen oder ZESA kaufen / bezahlen, oder sprechen/tippen Sie eine Zahlungsanweisung.",
    micIdle: "Tippen Sie, um auf Deutsch mit $hawn zu sprechen",
    micListening: "Ich höre zu... Zum Senden erneut tippen",
    placeholder: "Befehl eingeben (z. B. NUST $200 bezahlen, Harare Gemeinde $50, ZESA $20 kaufen)...",
    send: "Senden",
    authTitle: "Explizite PIN-Autorisierung erforderlich",
    institution: "Institution",
    account: "Konto",
    amount: "Betrag",
    fee: "Gebühr",
    total: "Gesamtbetrag",
    pinPlaceholder: "Zahlungs-PIN eingeben",
    mfaPlaceholder: "MFA-Code (falls aktiviert)",
    authorizeBtn: "Autorisieren & Bezahlen",
    cancel: "Abbrechen",
    payCouncilBtn: "Gemeinde bezahlen",
    paySchoolBtn: "Schulgebühren bezahlen",
    buyZesaBtn: "ZESA kaufen / bezahlen",
    councilHeading: "Gemeinde bezahlen — Auswählen & Konto prüfen",
    schoolHeading: "Schulgebühren — Schule wählen & Schülernummer prüfen",
    zesaHeading: "ZESA kaufen / bezahlen — Zähler prüfen & Token abrufen",
    councilAcctLabel: "Gemeindekontonummer",
    studentNumLabel: "Schülernummer",
    zesaMeterLabel: "ZESA Zählernummer (z. B. 14253647586)",
    validateBtn: "Prüfen",
    proceedBtn: "Weiter zur Zahlung",
    closeBtn: "Schließen",
    preparedTemplate: "Zahlung {ref} für {inst} ({acct}) vorbereitet: {amt} {ccy} + Gebühr {fee} = {tot} {ccy}. Geben Sie unten Ihre PIN zur Freigabe ein.",
    pdfBtn: "PDF-Quittung herunterladen",
  },
};

export async function downloadPdfReceipt(token: string, receiptId: string, receiptNumber: string) {
  const res = await fetch(`${API_BASE}/api/v1/receipts/${receiptId}/pdf`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    throw new Error("Could not download PDF receipt.");
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `shawn-receipt-${receiptNumber}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function VoiceAssistantPanel({ token, catalog, onPaymentCompleted }: VoiceAssistantPanelProps) {
  const [language, setLanguage] = useState<LangCode>("en");
  const [inputText, setInputText] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([{ role: "assistant", text: UI_COPY.en.welcome }]);
  const [isRecording, setIsRecording] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [voiceOutputEnabled, setVoiceOutputEnabled] = useState(true);
  const [pendingAuth, setPendingAuth] = useState<PendingAuthSummary | null>(null);
  const [pin, setPin] = useState("");
  const [showAuthPin, setShowAuthPin] = useState(false);
  const [mfaCode, setMfaCode] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  // Guided workflow state for: 1. Pay Council, 2. Pay School Fees, 3. Buy / Pay ZESA
  const [guidedFlow, setGuidedFlow] = useState<GuidedFlowType>(null);
  const [selectedBiller, setSelectedBiller] = useState<CatalogBillerItem | null>(null);
  const [guidedAccount, setGuidedAccount] = useState("");
  const [guidedValidated, setGuidedValidated] = useState<{
    account_reference: string;
    account_holder: string;
    balance: string;
    currency: string;
    message: string;
    biller_id: string;
    institution_id: string;
    category: string;
  } | null>(null);
  const [guidedAmount, setGuidedAmount] = useState("");
  const [guidedError, setGuidedError] = useState<string | null>(null);

  const audioCtxRef = useRef<AudioContext | null>(null);
  const captureSampleRateRef = useRef<number>(16000);
  const chunksRef = useRef<Float32Array[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const speechTranscriptRef = useRef<string>("");
  const recognitionRef = useRef<unknown>(null);
  const activeAudioRef = useRef<HTMLAudioElement | null>(null);

  const copy = UI_COPY[language];

  const councilOptions = catalog.filter(
    (b) =>
      b.category === "council_rates" &&
      ["harare", "bulawayo", "mutare", "bindura"].some((city) => b.display_name.toLowerCase().includes(city))
  );

  const schoolOptions = catalog.filter(
    (b) =>
      b.category === "school_fees" &&
      ["nust", "uz", "bindura", "msu", "arundel"].some((name) => b.display_name.toLowerCase().includes(name))
  );

  const zesaBiller = catalog.find((b) => b.category === "electricity") || null;

  const startGuidedFlow = (flow: GuidedFlowType) => {
    setGuidedFlow(flow);
    setGuidedAccount("");
    setGuidedValidated(null);
    setGuidedAmount("");
    setGuidedError(null);
    setSelectedBiller(flow === "zesa" ? zesaBiller : null);
  };

  const handleValidateGuidedAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBiller || !guidedAccount.trim()) return;
    setGuidedError(null);
    setIsBusy(true);
    try {
      const res = await apiFetch<{
        valid: boolean;
        institution_id: string;
        biller_id: string;
        category: string;
        account_reference: string;
        account_holder: string;
        balance: string;
        currency: string;
        message: string;
      }>("/api/v1/bills/validate", {
        method: "POST",
        token,
        body: JSON.stringify({
          institution_id: selectedBiller.institution_id,
          category: selectedBiller.category,
          account_reference: guidedAccount.trim(),
          language,
        }),
      });
      setGuidedValidated(res);
      setGuidedAmount(Number(res.balance) > 0 ? res.balance : "20.00");
    } catch (err) {
      setGuidedError(err instanceof Error ? err.message : "Validation failed.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleGuidedProceedToPay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!guidedValidated || !guidedAmount.trim()) return;
    setGuidedError(null);
    setIsBusy(true);
    try {
      const res = await apiFetch<{
        transaction_id: string;
        transaction_reference: string;
        recipient_institution: string;
        account_reference: string;
        category: string;
        amount: string;
        platform_fee: string;
        total_payable: string;
        currency: string;
        status: string;
      }>("/api/v1/payments/initiate", {
        method: "POST",
        token,
        body: JSON.stringify({
          institution_id: guidedValidated.institution_id,
          biller_id: guidedValidated.biller_id,
          category: guidedValidated.category,
          account_reference: guidedValidated.account_reference,
          amount: guidedAmount.trim(),
          currency: guidedValidated.currency,
          idempotency_key: `guided-${guidedValidated.account_reference}-${Date.now()}`,
          provider_code: "paynow_sandbox",
        }),
      });
      setPendingAuth({ ...res, requires_pin: true });
      setGuidedFlow(null);
      const summaryLine = copy.preparedTemplate
        .replace("{ref}", res.transaction_reference)
        .replace("{inst}", res.recipient_institution)
        .replace("{acct}", res.account_reference)
        .replace("{amt}", res.amount)
        .replace(/{ccy}/g, res.currency)
        .replace("{fee}", res.platform_fee)
        .replace("{tot}", res.total_payable);
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text: summaryLine,
        },
      ]);
    } catch (err) {
      setGuidedError(err instanceof Error ? err.message : "Could not initiate payment.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleLanguageChange = (code: LangCode) => {
    setLanguage(code);
    setTurns((prev) => {
      if (prev.length === 1 && prev[0].role === "assistant") {
        return [{ role: "assistant", text: UI_COPY[code].welcome, language: code }];
      }
      return [...prev, { role: "assistant", text: UI_COPY[code].welcome, language: code }];
    });
  };

  const stopSpeechPlayback = () => {
    if (activeAudioRef.current) {
      activeAudioRef.current.pause();
      activeAudioRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  };

  const speakResponse = (fallbackText?: string, b64?: string, ttsBackend?: string, responseLang?: string) => {
    if (!voiceOutputEnabled) return;
    stopSpeechPlayback();
    const activeLang = (responseLang && responseLang in UI_COPY ? responseLang : language) as LangCode;
    const isRealServerSpeech = (ttsBackend === "windows_sapi_tts" || ttsBackend === "piper_tts") && activeLang === "en";
    if (b64 && isRealServerSpeech) {
      const audio = new Audio(`data:audio/wav;base64,${b64}`);
      activeAudioRef.current = audio;
      audio.play().catch(() => {
        if (fallbackText && typeof window !== "undefined" && "speechSynthesis" in window) {
          const utt = new SpeechSynthesisUtterance(fallbackText);
          utt.lang = SPEECH_LOCALE_BY_LANG[activeLang];
          window.speechSynthesis.speak(utt);
        }
      });
      return;
    }
    if (fallbackText && typeof window !== "undefined" && "speechSynthesis" in window) {
      const utt = new SpeechSynthesisUtterance(fallbackText);
      utt.lang = SPEECH_LOCALE_BY_LANG[activeLang];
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
        workflow_state?: string;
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
      if (res.language && res.language in UI_COPY) {
        setLanguage(res.language as LangCode);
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
      } else if (res.workflow_state === "CANCELLED") {
        setPendingAuth(null);
        setPin("");
      }
      speakResponse(res.reply, undefined, undefined, res.language);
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
        // Barge-in: stop assistant audio playback immediately when user taps mic
        stopSpeechPlayback();
        setLiveTranscript("");

        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        streamRef.current = stream;
        const AudioCtx =
          window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx();
        if (ctx.state === "suspended") {
          await ctx.resume();
        }
        audioCtxRef.current = ctx;
        captureSampleRateRef.current = ctx.sampleRate || 16000;
        const source = ctx.createMediaStreamSource(stream);
        const processor = ctx.createScriptProcessor(4096, 1, 1);
        const silentGain = ctx.createGain();
        silentGain.gain.value = 0;
        chunksRef.current = [];
        processor.onaudioprocess = (ev) => {
          chunksRef.current.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
        };
        source.connect(processor);
        processor.connect(silentGain);
        silentGain.connect(ctx.destination);

        speechTranscriptRef.current = "";
        type SpeechRecInstance = {
          lang: string;
          continuous: boolean;
          interimResults: boolean;
          onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
          onerror: ((e: { error?: string }) => void) | null;
          onend: (() => void) | null;
          start: () => void;
          stop: () => void;
        };
        const SpeechRec =
          (window as unknown as { SpeechRecognition?: new () => SpeechRecInstance; webkitSpeechRecognition?: new () => SpeechRecInstance })
            .SpeechRecognition ||
          (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecInstance }).webkitSpeechRecognition;

        if (SpeechRec) {
          const rec = new SpeechRec();
          // Use Southern African English (en-ZA) for sn/nd so browser WebSpeech stays active instead of failing language-not-supported,
          // while Shawn's backend multilingual NLU classifies English, ChiShona, and isiNdebele cleanly.
          rec.lang = SPEECH_LOCALE_BY_LANG[language] || "en-US";
          rec.continuous = true;
          rec.interimResults = true;
          rec.onresult = (event) => {
            const parts: string[] = [];
            for (let i = 0; i < event.results.length; i++) {
              parts.push(event.results[i][0].transcript);
            }
            const combined = parts.join(" ").trim();
            speechTranscriptRef.current = combined;
            setLiveTranscript(combined);
          };
          rec.onerror = (ev) => {
            if (ev?.error === "language-not-supported" && rec.lang !== "en-US") {
              rec.lang = "en-US";
              try {
                rec.start();
              } catch {
                // Backend offline Vosk STT still transcribes the captured WAV audio
              }
            }
          };
          try {
            rec.start();
            recognitionRef.current = rec;
          } catch {
            recognitionRef.current = null;
          }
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
      const activeRec = recognitionRef.current as {
        onend?: (() => void) | null;
        stop?: () => void;
      } | null;
      if (activeRec?.stop) {
        await new Promise<void>((resolve) => {
          const timer = setTimeout(resolve, 600);
          activeRec.onend = () => {
            clearTimeout(timer);
            resolve();
          };
          try {
            activeRec.stop?.();
          } catch {
            clearTimeout(timer);
            resolve();
          }
        });
      }
      recognitionRef.current = null;

      streamRef.current?.getTracks().forEach((t) => t.stop());
      await audioCtxRef.current?.close();

      const totalLen = chunksRef.current.reduce((acc, c) => acc + c.length, 0);
      const merged = new Float32Array(totalLen);
      let offset = 0;
      for (const c of chunksRef.current) {
        merged.set(c, offset);
        offset += c.length;
      }
      const wavBlob = encodeFloat32ToWavBlob(merged, captureSampleRateRef.current, 16000);
      const form = new FormData();
      form.append("audio", wavBlob, "voice-command.wav");
      form.append("language", language);
      if (conversationId) form.append("conversation_id", conversationId);
      if (speechTranscriptRef.current.trim()) {
        form.append("transcript_hint", speechTranscriptRef.current.trim());
      }

      const res = await apiFetch<{
        conversation_id?: string;
        workflow_state?: string;
        transcript: string;
        speech_confidence: number;
        stt_backend?: string;
        tts_backend?: string;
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

      setLiveTranscript("");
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
        setAuthError(null);
      } else if (res.workflow_state === "CANCELLED") {
        setPendingAuth(null);
        setPin("");
      }
      speakResponse(res.reply, res.tts_audio_base64, res.tts_backend, res.language);
    } catch (err) {
      setLiveTranscript("");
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
        receipt?: { id: string; receipt_number: string; utility_token?: string | null } | null;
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
      const tokenPart = res.receipt?.utility_token ? ` • ZESA Token: ${res.receipt.utility_token}` : "";
      const confirmMsg =
        res.status === "SUCCESSFUL"
          ? language === "sn"
            ? `Kubhadhara kwabudirira! Reference: ${res.transaction_reference}. Risiti: ${rcpNum}.${tokenPart}`
            : language === "nd"
            ? `Ukubhadala kuphumelele! I-Reference: ${res.transaction_reference}. Irisithi: ${rcpNum}.${tokenPart}`
            : language === "sw"
            ? `Malipo yamethibitishwa! Kumbukumbu: ${res.transaction_reference}. Risiti: ${rcpNum}.${tokenPart}`
            : language === "fr"
            ? `Paiement confirmé ! Référence : ${res.transaction_reference}. Reçu : ${rcpNum}.${tokenPart}`
            : language === "pt"
            ? `Pagamento confirmado! Referência: ${res.transaction_reference}. Recibo: ${rcpNum}.${tokenPart}`
            : language === "de"
            ? `Zahlung bestätigt! Referenz: ${res.transaction_reference}. Quittung: ${rcpNum}.${tokenPart}`
            : `Payment confirmed! Reference ${res.transaction_reference}. Receipt: ${rcpNum}.${tokenPart}`
          : `Payment status updated to ${res.status} (${res.transaction_reference}).`;

      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text: confirmMsg,
          receiptId: res.receipt?.id,
          receiptNumber: res.receipt?.receipt_number,
          zesaToken: res.receipt?.utility_token,
        },
      ]);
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
          : language === "sw"
          ? `Ombi la malipo ${pendingAuth.transaction_reference} limeghairiwa.`
          : language === "fr"
          ? `Demande de paiement ${pendingAuth.transaction_reference} annulée.`
          : language === "pt"
          ? `Pedido de pagamento ${pendingAuth.transaction_reference} cancelado.`
          : language === "de"
          ? `Zahlungsanfrage ${pendingAuth.transaction_reference} storniert.`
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
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Volume2 className="h-5 w-5 text-emerald-400" />
          $hawn Assistant
        </h2>
        <div className="flex items-center gap-2">
          <Globe className="h-4 w-4 text-emerald-400" />
          <select
            aria-label="Select language"
            value={language}
            onChange={(e) => handleLanguageChange(e.target.value as LangCode)}
            className="rounded-xl border border-emerald-700 bg-[#061311] px-3 py-1.5 text-xs font-semibold text-emerald-100 focus:border-emerald-400 focus:outline-none"
          >
            {LANGUAGE_OPTIONS.map(({ code, label }) => (
              <option key={code} value={code} className="bg-[#061311] text-emerald-100">
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Prominent Voice Microphone Button + 3 Guided Quick Options */}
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
        {isRecording && liveTranscript && (
          <p className="mt-1.5 max-w-md rounded-lg bg-[#0d2722] px-3 py-1 text-center text-xs text-amber-200">
            &ldquo;{liveTranscript}&rdquo;
          </p>
        )}
        <button
          type="button"
          onClick={() => {
            if (voiceOutputEnabled) stopSpeechPlayback();
            setVoiceOutputEnabled((v) => !v);
          }}
          className="mt-1.5 text-[11px] text-emerald-400/80 hover:text-emerald-300 underline"
        >
          {voiceOutputEnabled ? "Voice replies: On (click to mute)" : "Voice replies: Muted (click to unmute)"}
        </button>

        {/* Guided Payment Option Pills */}
        <div className="mt-4 flex flex-wrap justify-center gap-2.5">
          <button
            type="button"
            onClick={() => startGuidedFlow("council")}
            className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-1.5 text-xs font-semibold transition ${
              guidedFlow === "council"
                ? "border-amber-400 bg-amber-400 text-slate-950"
                : "border-emerald-700 bg-[#102925] text-emerald-200 hover:border-amber-400/80"
            }`}
          >
            <Building2 className="h-3.5 w-3.5" />
            {copy.payCouncilBtn}
          </button>
          <button
            type="button"
            onClick={() => startGuidedFlow("school")}
            className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-1.5 text-xs font-semibold transition ${
              guidedFlow === "school"
                ? "border-amber-400 bg-amber-400 text-slate-950"
                : "border-emerald-700 bg-[#102925] text-emerald-200 hover:border-amber-400/80"
            }`}
          >
            <GraduationCap className="h-3.5 w-3.5" />
            {copy.paySchoolBtn}
          </button>
          <button
            type="button"
            onClick={() => startGuidedFlow("zesa")}
            className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-1.5 text-xs font-semibold transition ${
              guidedFlow === "zesa"
                ? "border-amber-400 bg-amber-400 text-slate-950"
                : "border-emerald-700 bg-[#102925] text-emerald-200 hover:border-amber-400/80"
            }`}
          >
            <Zap className="h-3.5 w-3.5" />
            {copy.buyZesaBtn}
          </button>
        </div>

        {/* Interactive Guided Workflow Drawer */}
        {guidedFlow && (
          <div className="mt-4 w-full max-w-2xl rounded-xl border border-emerald-700/80 bg-[#0b1f1c] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-amber-300">
                {guidedFlow === "council"
                  ? copy.councilHeading
                  : guidedFlow === "school"
                  ? copy.schoolHeading
                  : copy.zesaHeading}
              </h3>
              <button type="button" onClick={() => setGuidedFlow(null)} className="text-xs text-slate-400 hover:text-white">
                {copy.closeBtn}
              </button>
            </div>

            {guidedFlow === "council" && (
              <div className="flex flex-wrap gap-2">
                {councilOptions.map((c) => (
                  <button
                    key={c.biller_id}
                    type="button"
                    onClick={() => {
                      setSelectedBiller(c);
                      setGuidedValidated(null);
                      setGuidedError(null);
                    }}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                      selectedBiller?.biller_id === c.biller_id
                        ? "border-emerald-400 bg-emerald-500 text-slate-950"
                        : "border-emerald-800 bg-[#061311] text-slate-200 hover:border-emerald-500"
                    }`}
                  >
                    {c.display_name.replace(" City Council", "").replace(" Municipality", "")} ({c.city})
                  </button>
                ))}
              </div>
            )}

            {guidedFlow === "school" && (
              <div className="flex flex-wrap gap-2">
                {schoolOptions.map((s) => (
                  <button
                    key={s.biller_id}
                    type="button"
                    onClick={() => {
                      setSelectedBiller(s);
                      setGuidedValidated(null);
                      setGuidedError(null);
                    }}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                      selectedBiller?.biller_id === s.biller_id
                        ? "border-emerald-400 bg-emerald-500 text-slate-950"
                        : "border-emerald-800 bg-[#061311] text-slate-200 hover:border-emerald-500"
                    }`}
                  >
                    {s.display_name}
                  </button>
                ))}
              </div>
            )}

            {selectedBiller && (
              <form onSubmit={handleValidateGuidedAccount} className="flex flex-wrap gap-2 items-end">
                <div className="flex-1 min-w-[200px]">
                  <label className="block text-[11px] text-slate-400 mb-1">
                    {guidedFlow === "council"
                      ? `${copy.councilAcctLabel} (${selectedBiller.display_name})`
                      : guidedFlow === "school"
                      ? `${copy.studentNumLabel} (${selectedBiller.display_name})`
                      : copy.zesaMeterLabel}
                  </label>
                  <input
                    type="text"
                    required
                    value={guidedAccount}
                    onChange={(e) => {
                      setGuidedAccount(e.target.value);
                      setGuidedValidated(null);
                    }}
                    placeholder={
                      guidedFlow === "council"
                        ? "e.g. HCC-992014 or BCC-100100"
                        : guidedFlow === "school"
                        ? "e.g. NUST-2026-001 or UZ-2026-001"
                        : "e.g. 14253647586"
                    }
                    className="w-full rounded-lg border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
                  />
                </div>
                <button
                  type="submit"
                  disabled={isBusy}
                  className="rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400"
                >
                  {copy.validateBtn}
                </button>
              </form>
            )}

            {guidedError && <p className="text-xs text-rose-400">{guidedError}</p>}

            {guidedValidated && (
              <form onSubmit={handleGuidedProceedToPay} className="rounded-lg border border-emerald-600/50 bg-[#061311] p-3 space-y-2.5">
                <div className="flex items-start gap-2 text-xs text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{guidedValidated.message}</span>
                </div>
                <div className="flex flex-wrap gap-2 items-end">
                  <div>
                    <label className="block text-[11px] text-slate-400 mb-1">{copy.amount} ({guidedValidated.currency})</label>
                    <input
                      type="text"
                      required
                      value={guidedAmount}
                      onChange={(e) => setGuidedAmount(e.target.value)}
                      className="rounded-lg border border-emerald-800 bg-[#0b1f1c] px-3 py-1.5 text-xs text-white"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={isBusy}
                    className="rounded-lg bg-amber-400 px-4 py-1.5 text-xs font-bold text-slate-950 hover:bg-amber-300"
                  >
                    {copy.proceedBtn}
                  </button>
                </div>
              </form>
            )}
          </div>
        )}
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
            {turn.zesaToken && (
              <div className="mt-2 rounded-lg bg-[#061311] p-2 font-mono text-xs font-bold text-amber-300">
                ZESA Prepaid Token: {turn.zesaToken}
              </div>
            )}
            {turn.receiptId && turn.receiptNumber && (
              <button
                type="button"
                onClick={() => downloadPdfReceipt(token, turn.receiptId!, turn.receiptNumber!)}
                className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/50 px-3 py-1 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30"
              >
                <Download className="h-3.5 w-3.5" />
                {copy.pdfBtn} ({turn.receiptNumber})
              </button>
            )}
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
            <div className="relative">
              <input
                type={showAuthPin ? "text" : "password"}
                inputMode="numeric"
                required
                maxLength={6}
                placeholder={copy.pinPlaceholder}
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                className="rounded-lg border border-amber-500/50 bg-[#061311] px-3 py-2 pr-9 text-sm text-white placeholder-slate-400"
              />
              <button
                type="button"
                onClick={() => setShowAuthPin((v) => !v)}
                aria-label={showAuthPin ? "Hide PIN" : "View PIN"}
                className="absolute inset-y-0 right-0 flex items-center px-2.5 text-slate-400 hover:text-amber-300"
              >
                {showAuthPin ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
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
