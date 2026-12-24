"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Building2,
  CheckCircle2,
  CreditCard,
  Download,
  Eye,
  EyeOff,
  FileText,
  GraduationCap,
  HeartPulse,
  LogOut,
  Receipt,
  Shield,
  Wifi,
  Zap,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { ShawnLogo } from "@/components/ShawnLogo";
import { downloadPdfReceipt, VoiceAssistantPanel } from "@/components/VoiceAssistantPanel";

interface UserInfo {
  id: string;
  email: string;
  username?: string | null;
  phone_number: string;
  role: string;
  first_name: string;
  last_name: string;
  mfa_enabled: boolean;
  preferred_language: string;
  consent_ai_training: boolean;
}

interface Bill {
  institution_id: string;
  institution_name: string;
  biller_id: string;
  category: string;
  account_reference: string;
  account_label: string;
  amount_due: string;
  currency: string;
  outstanding_bill_id: string | null;
}

interface CatalogBiller {
  biller_id: string;
  biller_code: string;
  display_name: string;
  category: string;
  institution_id: string;
  institution_name: string;
  institution_type: string;
  city: string;
  supports_partial: boolean;
}

interface TxItem {
  id: string;
  transaction_reference: string;
  category: string;
  account_reference: string;
  amount: string;
  platform_fee: string;
  total_payable: string;
  currency: string;
  status: string;
  created_at: string;
}

interface ReceiptItem {
  id: string;
  receipt_number: string;
  amount: string;
  currency: string;
  utility_token: string | null;
  verification_hash: string;
  created_at: string;
}

interface ReminderItem {
  id: string;
  title: string;
  category: string;
  expected_amount: string | null;
  currency: string;
  remind_at: string;
  status: string;
  cancellation_policy: string;
}

interface Insights {
  completed_transaction_count: number;
  spend_by_currency: Record<string, string>;
  upcoming_obligations_by_currency: Record<string, string>;
  projected_30d_outflow_by_currency: Record<string, string>;
  outstanding_bill_count: number;
  overdue_bill_count: number;
}

export default function CitizenDashboardPage() {
  const [token, setToken] = useState<string>("");
  const [user, setUser] = useState<UserInfo | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [loginIdentifier, setLoginIdentifier] = useState("");
  const [loginPin, setLoginPin] = useState("");
  const [showLoginPin, setShowLoginPin] = useState(false);
  const [email, setEmail] = useState("");
  const [regUsername, setRegUsername] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [regPin, setRegPin] = useState("");
  const [showRegPin, setShowRegPin] = useState(false);
  const [showPayPin, setShowPayPin] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const [bills, setBills] = useState<Bill[]>([]);
  const [catalog, setCatalog] = useState<CatalogBiller[]>([]);
  const [catalogFilter, setCatalogFilter] = useState<
    "school_fees" | "council_rates" | "wifi_internet" | "insurance" | "electricity"
  >("school_fees");
  const [manualAccountRef, setManualAccountRef] = useState("");
  const [txs, setTxs] = useState<TxItem[]>([]);
  const [receipts, setReceipts] = useState<ReceiptItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [newRemTitle, setNewRemTitle] = useState("");
  const [newRemCategory, setNewRemCategory] = useState("insurance");
  const [newRemAmount, setNewRemAmount] = useState("25.00");
  const [newRemDate, setNewRemDate] = useState(() => {
    const d = new Date(Date.now() + 30 * 86400000);
    return d.toISOString().slice(0, 10);
  });
  const [activeTab, setActiveTab] = useState<"bills" | "history" | "receipts" | "reminders" | "security">("bills");

  const [selectedBill, setSelectedBill] = useState<Bill | null>(null);
  const [payAmount, setPayAmount] = useState("");
  const [providerCode, setProviderCode] = useState("ecocash_sandbox");
  const [payPin, setPayPin] = useState("");
  const [initiatedTx, setInitiatedTx] = useState<{
    transaction_id: string;
    transaction_reference: string;
    total_payable: string;
    platform_fee: string;
    currency: string;
  } | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const refreshDashboard = useCallback(async (authToken: string) => {
    const [b, cat, h, r, rem, me] = await Promise.all([
      apiFetch<{ bills: Bill[] }>("/api/v1/bills/outstanding", { token: authToken }),
      apiFetch<{ billers: CatalogBiller[] }>("/api/v1/bills/catalog", { token: authToken }),
      apiFetch<{ transactions: TxItem[] }>("/api/v1/payments/history", { token: authToken }),
      apiFetch<{ receipts: ReceiptItem[] }>("/api/v1/receipts", { token: authToken }),
      apiFetch<{ reminders: ReminderItem[] }>("/api/v1/reminders", { token: authToken }),
      apiFetch<UserInfo>("/api/v1/auth/me", { token: authToken }),
    ]);
    setBills(b.bills);
    setCatalog(cat.billers);
    setTxs(h.transactions);
    setReceipts(r.receipts);
    setReminders(rem.reminders);
    setUser(me);
  }, []);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("shawn_token") : null;
    if (saved) {
      setToken(saved);
      refreshDashboard(saved).catch(() => {
        localStorage.removeItem("shawn_token");
        setToken("");
      });
    }
  }, [refreshDashboard]);

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    try {
      const endpoint = authMode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        authMode === "login"
          ? { identifier: loginIdentifier.trim(), pin: loginPin.trim(), platform: "web" }
          : {
              email: email.trim(),
              username: regUsername.trim() || undefined,
              password: password || undefined,
              phone_number: phone.trim(),
              first_name: firstName.trim(),
              last_name: lastName.trim(),
              pin: regPin.trim(),
            };
      const res = await apiFetch<{ access_token: string; user: UserInfo }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      localStorage.setItem("shawn_token", res.access_token);
      setToken(res.access_token);
      setUser(res.user);
      await refreshDashboard(res.access_token);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed.");
    }
  };

  const logout = () => {
    localStorage.removeItem("shawn_token");
    setToken("");
    setUser(null);
  };

  const initiateDirectBillPay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBill) return;
    setStatusMsg(null);
    try {
      const amt = payAmount || (Number(selectedBill.amount_due) > 0 ? selectedBill.amount_due : "20.00");
      const res = await apiFetch<{
        transaction_id: string;
        transaction_reference: string;
        total_payable: string;
        platform_fee: string;
        currency: string;
      }>("/api/v1/payments/initiate", {
        method: "POST",
        token,
        body: JSON.stringify({
          institution_id: selectedBill.institution_id,
          biller_id: selectedBill.biller_id,
          category: selectedBill.category,
          account_reference: manualAccountRef.trim() || selectedBill.account_reference,
          amount: amt,
          currency: selectedBill.currency,
          idempotency_key: `web-${manualAccountRef.trim() || selectedBill.account_reference}-${Date.now()}`,
          provider_code: providerCode,
          outstanding_bill_id: selectedBill.outstanding_bill_id,
        }),
      });
      setInitiatedTx(res);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Could not initiate payment.");
    }
  };

  const executeDirectAuthorization = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!initiatedTx) return;
    try {
      const res = await apiFetch<{
        transaction_reference: string;
        status: string;
        receipt?: { receipt_number: string; utility_token?: string | null } | null;
      }>(`/api/v1/payments/${initiatedTx.transaction_id}/authorize`, {
        method: "POST",
        token,
        body: JSON.stringify({ pin: payPin, confirmed: true }),
      });
      setStatusMsg(
        `Payment ${res.status}: ${res.transaction_reference}` +
          (res.receipt?.utility_token ? ` • ZETDC Token: ${res.receipt.utility_token}` : "")
      );
      setInitiatedTx(null);
      setSelectedBill(null);
      setPayPin("");
      await refreshDashboard(token);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "PIN authorization failed.");
    }
  };

  const toggleAiConsent = async () => {
    if (!user) return;
    const updated = await apiFetch<UserInfo>("/api/v1/auth/consent", {
      method: "PUT",
      token,
      body: JSON.stringify({ consent_ai_training: !user.consent_ai_training }),
    });
    setUser(updated);
  };

  const cancelReminder = async (id: string) => {
    await apiFetch(`/api/v1/reminders/${id}`, { method: "DELETE", token });
    await refreshDashboard(token);
  };

  const createReminderSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRemTitle.trim()) return;
    await apiFetch("/api/v1/reminders", {
      method: "POST",
      token,
      body: JSON.stringify({
        title: newRemTitle.trim(),
        category: newRemCategory,
        expected_amount: newRemAmount || null,
        currency: "USD",
        remind_at: new Date(`${newRemDate}T09:00:00Z`).toISOString(),
        recurrence_rule: "monthly",
      }),
    });
    setNewRemTitle("");
    setStatusMsg("Reminder scheduled and saved to your account.");
    await refreshDashboard(token);
  };

  const selectCatalogBiller = (cb: CatalogBiller) => {
    const linked = bills.find((b) => b.biller_id === cb.biller_id);
    if (linked) {
      setSelectedBill(linked);
      setManualAccountRef(linked.account_reference);
      setPayAmount(Number(linked.amount_due) > 0 ? linked.amount_due : "25.00");
    } else {
      setSelectedBill({
        institution_id: cb.institution_id,
        institution_name: cb.institution_name,
        biller_id: cb.biller_id,
        category: cb.category,
        account_reference: "",
        account_label: cb.display_name,
        amount_due: "0.00",
        currency: "USD",
        outstanding_bill_id: null,
      });
      setManualAccountRef("");
      setPayAmount("25.00");
    }
    setInitiatedTx(null);
  };

  if (!token || !user) {
    return (
      <div className="mx-auto mt-10 max-w-md rounded-2xl border border-emerald-800/60 bg-[#0b1f1c] p-7 shadow-2xl">
        <div className="mb-6 flex justify-center">
          <ShawnLogo size="lg" showSubtitle />
        </div>
        <div className="mb-4 flex rounded-xl bg-[#061311] p-1 text-sm">
          <button
            type="button"
            onClick={() => setAuthMode("login")}
            className={`flex-1 rounded-lg py-2 font-semibold ${authMode === "login" ? "bg-emerald-500 text-slate-950" : "text-slate-400"}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setAuthMode("register")}
            className={`flex-1 rounded-lg py-2 font-semibold ${authMode === "register" ? "bg-emerald-500 text-slate-950" : "text-slate-400"}`}
          >
            Create Account
          </button>
        </div>
        <form onSubmit={handleAuth} className="space-y-3">
          {authMode === "register" && (
            <>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  placeholder="First name"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
                />
                <input
                  required
                  placeholder="Last name"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
                />
              </div>
              <input
                required
                placeholder="Username (e.g. tendai.moyo)"
                value={regUsername}
                onChange={(e) => setRegUsername(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
              <input
                type="email"
                required
                placeholder="Email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
              <input
                required
                placeholder="Phone (+263...)"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
              <input
                type="password"
                required
                minLength={6}
                placeholder="Password (min 6 characters)"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
            </>
          )}
          {authMode === "login" && (
            <>
              <input
                type="text"
                required
                placeholder="Username or phone number"
                value={loginIdentifier}
                onChange={(e) => setLoginIdentifier(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
              <div className="relative">
                <input
                  type={showLoginPin ? "text" : "password"}
                  inputMode="numeric"
                  required
                  maxLength={6}
                  placeholder="Enter PIN (4-6 digits)"
                  value={loginPin}
                  onChange={(e) => setLoginPin(e.target.value)}
                  className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 pr-10 text-sm text-white"
                />
                <button
                  type="button"
                  onClick={() => setShowLoginPin((v) => !v)}
                  aria-label={showLoginPin ? "Hide PIN" : "View PIN"}
                  className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-emerald-300"
                >
                  {showLoginPin ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </>
          )}
          {authMode === "register" && (
            <div className="relative">
              <input
                type={showRegPin ? "text" : "password"}
                inputMode="numeric"
                required
                minLength={4}
                maxLength={6}
                pattern="[0-9]{4,6}"
                placeholder="PIN (4-6 digits)"
                value={regPin}
                onChange={(e) => setRegPin(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 pr-10 text-sm text-white"
              />
              <button
                type="button"
                onClick={() => setShowRegPin((v) => !v)}
                aria-label={showRegPin ? "Hide PIN" : "View PIN"}
                className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-emerald-300"
              >
                {showRegPin ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          )}
          {authError && <p className="text-xs text-rose-400">{authError}</p>}
          <button
            type="submit"
            className="w-full rounded-xl bg-gradient-to-r from-emerald-500 to-emerald-400 py-2.5 text-sm font-bold text-slate-950 hover:opacity-95"
          >
            {authMode === "login" ? "Sign In to $hawn" : "Register $hawn Account"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top User Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-800/50 bg-[#0b1f1c] p-5">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Welcome, {user.first_name} {user.last_name}
          </h1>
          <p className="text-xs text-slate-400">{user.phone_number}</p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-800 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-emerald-900/40"
          >
            <LogOut className="h-4 w-4" /> Sign Out
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-emerald-500/60 bg-emerald-950/60 p-3 text-sm text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          {statusMsg}
        </div>
      )}

      {/* Voice-First AI Assistant */}
      <VoiceAssistantPanel token={token} catalog={catalog} onPaymentCompleted={() => refreshDashboard(token)} />

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-emerald-900/60 pb-2">
        {[
          { id: "bills", label: `Bills & Accounts (${bills.length})`, icon: CreditCard },
          { id: "history", label: `Transactions (${txs.length})`, icon: FileText },
          { id: "receipts", label: `Receipts & Tokens (${receipts.length})`, icon: Receipt },
          { id: "reminders", label: `Reminders (${reminders.length})`, icon: Bell },
          { id: "security", label: "Security & Privacy", icon: Shield },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as typeof activeTab)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                activeTab === tab.id
                  ? "bg-emerald-500 text-slate-950"
                  : "bg-[#0b1f1c] text-slate-300 hover:bg-emerald-900/40"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === "bills" && (
        <div className="space-y-6">
          {/* Interactive Pay Bills Directory (Schools, Councils, WiFi, Insurance, Utilities) */}
          <div className="rounded-2xl border border-emerald-800/60 bg-[#0b1f1c] p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-white">Pay Bills Directory — Pick a Biller</h2>
                <p className="text-xs text-slate-400">
                  Choose any School, City Council, WiFi provider (TelOne, Liquid Home, ZOL), or Insurance (CIMAS, Moonlight, Nyaradzo, Doves)
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {[
                  { id: "school_fees", label: "Schools", icon: GraduationCap },
                  { id: "council_rates", label: "Councils", icon: Building2 },
                  { id: "wifi_internet", label: "WiFi", icon: Wifi },
                  { id: "insurance", label: "Insurance", icon: HeartPulse },
                  { id: "electricity", label: "Utilities", icon: Zap },
                ].map((cat) => {
                  const Icon = cat.icon;
                  return (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() => setCatalogFilter(cat.id as typeof catalogFilter)}
                      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                        catalogFilter === cat.id
                          ? "bg-amber-400 text-slate-950"
                          : "bg-[#061311] text-emerald-200 border border-emerald-800 hover:border-emerald-500"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {cat.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {catalog
                .filter((cb) => cb.category === catalogFilter || (catalogFilter === "electricity" && cb.category === "water"))
                .map((cb) => {
                  const linked = bills.find((b) => b.biller_id === cb.biller_id);
                  return (
                    <button
                      key={cb.biller_id}
                      type="button"
                      onClick={() => selectCatalogBiller(cb)}
                      className="text-left rounded-xl border border-emerald-900/70 bg-[#061311] p-3.5 hover:border-amber-400/70 transition space-y-1"
                    >
                      <div className="font-bold text-sm text-white">{cb.display_name}</div>
                      <div className="text-[11px] text-slate-400">{cb.city}</div>
                      {linked ? (
                        <div className="text-xs font-semibold text-amber-300">
                          Due: {linked.amount_due} {linked.currency} ({linked.account_reference})
                        </div>
                      ) : (
                        <div className="text-[11px] text-emerald-300">Tap to pay with account/student #</div>
                      )}
                    </button>
                  );
                })}
            </div>
          </div>

          <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400">Your Linked Outstanding Bills</h3>
          <div className="grid gap-4 md:grid-cols-2">
            {bills.map((bill) => (
              <div
                key={`${bill.category}-${bill.account_reference}`}
                className="rounded-2xl border border-emerald-900/70 bg-[#0b1f1c] p-4 flex flex-col justify-between gap-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-950 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-emerald-300">
                      {bill.category === "school_fees" && <GraduationCap className="h-3 w-3" />}
                      {bill.category === "electricity" && <Zap className="h-3 w-3 text-amber-400" />}
                      {bill.category === "council_rates" && <Building2 className="h-3 w-3" />}
                      {bill.category === "wifi_internet" && <Wifi className="h-3 w-3 text-emerald-300" />}
                      {bill.category === "insurance" && <HeartPulse className="h-3 w-3 text-amber-300" />}
                      {bill.category.replace("_", " ")}
                    </span>
                    <h3 className="mt-2 font-bold text-white">{bill.account_label}</h3>
                    <p className="text-xs text-slate-400">Account Ref: {bill.account_reference}</p>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-extrabold text-amber-300">
                      {bill.amount_due} {bill.currency}
                    </div>
                    <div className="text-[11px] text-slate-400">Verified Balance</div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedBill(bill);
                    setManualAccountRef(bill.account_reference);
                    setPayAmount(Number(bill.amount_due) > 0 ? bill.amount_due : "20.00");
                    setInitiatedTx(null);
                  }}
                  className="w-full rounded-xl bg-emerald-500/90 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400 transition"
                >
                  Prepare Payment
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Direct Payment Modal */}
      {selectedBill && (
        <div className="rounded-2xl border-2 border-amber-400/70 bg-[#0b1f1c] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-amber-300">Pay {selectedBill.account_label}</h3>
            <button
              type="button"
              onClick={() => {
                setSelectedBill(null);
                setInitiatedTx(null);
              }}
              className="text-xs text-slate-400 hover:text-white"
            >
              Close
            </button>
          </div>
          {!initiatedTx ? (
            <form onSubmit={initiateDirectBillPay} className="flex flex-wrap gap-3 items-end">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Account / Student / Policy #</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. AR-2026-101"
                  value={manualAccountRef}
                  onChange={(e) => setManualAccountRef(e.target.value)}
                  className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Amount ({selectedBill.currency})</label>
                <input
                  type="text"
                  required
                  value={payAmount}
                  onChange={(e) => setPayAmount(e.target.value)}
                  className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Payment Provider</label>
                <select
                  value={providerCode}
                  onChange={(e) => setProviderCode(e.target.value)}
                  className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white"
                >
                  <option value="ecocash_sandbox">EcoCash (Sandbox)</option>
                  <option value="paynow_sandbox">Paynow Zimbabwe (Sandbox)</option>
                  <option value="zimswitch_sandbox">ZimSwitch Bank Rail (Sandbox)</option>
                </select>
              </div>
              <button
                type="submit"
                className="rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
              >
                Review Summary
              </button>
            </form>
          ) : (
            <form onSubmit={executeDirectAuthorization} className="space-y-3">
              <div className="text-sm text-slate-200">
                Reference <span className="font-mono text-amber-300">{initiatedTx.transaction_reference}</span> • Fee:{" "}
                {initiatedTx.platform_fee} {initiatedTx.currency} • Total Payable:{" "}
                <strong className="text-amber-300">
                  {initiatedTx.total_payable} {initiatedTx.currency}
                </strong>
              </div>
              <div className="flex gap-3">
                <div className="relative">
                  <input
                    type={showPayPin ? "text" : "password"}
                    inputMode="numeric"
                    required
                    maxLength={6}
                    placeholder="Enter PIN"
                    value={payPin}
                    onChange={(e) => setPayPin(e.target.value)}
                    className="rounded-xl border border-amber-500/60 bg-[#061311] px-3 py-2 pr-9 text-sm text-white"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPayPin((v) => !v)}
                    aria-label={showPayPin ? "Hide PIN" : "View PIN"}
                    className="absolute inset-y-0 right-0 flex items-center px-2.5 text-slate-400 hover:text-amber-300"
                  >
                    {showPayPin ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                <button
                  type="submit"
                  className="rounded-xl bg-amber-400 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-amber-300"
                >
                  Confirm &amp; Pay
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      {activeTab === "history" && (
        <div className="overflow-x-auto rounded-2xl border border-emerald-900/60 bg-[#0b1f1c]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-emerald-900/60 text-xs uppercase text-slate-400">
              <tr>
                <th className="p-3">Reference</th>
                <th className="p-3">Category</th>
                <th className="p-3">Account</th>
                <th className="p-3">Amount</th>
                <th className="p-3">Fee</th>
                <th className="p-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-emerald-900/40">
              {txs.map((t) => (
                <tr key={t.id}>
                  <td className="p-3 font-mono text-xs text-emerald-300">{t.transaction_reference}</td>
                  <td className="p-3">{t.category}</td>
                  <td className="p-3">{t.account_reference}</td>
                  <td className="p-3 font-semibold">{t.amount} {t.currency}</td>
                  <td className="p-3 text-slate-400">{t.platform_fee}</td>
                  <td className="p-3">
                    <span className="rounded-full bg-emerald-950 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
                      {t.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === "receipts" && (
        <div className="grid gap-4 md:grid-cols-2">
          {receipts.map((r) => (
            <div key={r.id} className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4 space-y-2">
              <div className="flex justify-between items-center">
                <span className="font-mono text-xs font-bold text-emerald-300">{r.receipt_number}</span>
                <span className="font-bold text-amber-300">{r.amount} {r.currency}</span>
              </div>
              {r.utility_token && (
                <div className="rounded-lg bg-[#061311] p-2 font-mono text-sm font-bold text-amber-300">
                  ZESA Prepaid Token: {r.utility_token}
                </div>
              )}
              <p className="text-[11px] text-slate-400 truncate">Verification Hash: {r.verification_hash}</p>
              <button
                type="button"
                onClick={() => downloadPdfReceipt(token, r.id, r.receipt_number)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/50 px-3 py-1.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30"
              >
                <Download className="h-3.5 w-3.5" />
                Download PDF Receipt
              </button>
            </div>
          ))}
        </div>
      )}

      {activeTab === "reminders" && (
        <div className="space-y-4">
          <form
            onSubmit={createReminderSubmit}
            className="rounded-2xl border border-emerald-800/60 bg-[#0b1f1c] p-4 grid gap-3 sm:grid-cols-5 items-end"
          >
            <div>
              <label className="block text-xs text-slate-400 mb-1">Reminder Title</label>
              <input
                required
                placeholder="e.g. Nyaradzo Monthly Policy"
                value={newRemTitle}
                onChange={(e) => setNewRemTitle(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Category</label>
              <select
                value={newRemCategory}
                onChange={(e) => setNewRemCategory(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              >
                <option value="school_fees">School Fees</option>
                <option value="council_rates">Council Rates</option>
                <option value="wifi_internet">WiFi / Internet</option>
                <option value="insurance">Insurance</option>
                <option value="electricity">Electricity</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Expected Amount (USD)</label>
              <input
                type="text"
                value={newRemAmount}
                onChange={(e) => setNewRemAmount(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Due Date</label>
              <input
                type="date"
                required
                value={newRemDate}
                onChange={(e) => setNewRemDate(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
            </div>
            <button type="submit" className="rounded-xl bg-emerald-500 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400">
              Schedule Reminder
            </button>
          </form>

          {reminders.map((rem) => (
            <div
              key={rem.id}
              className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4 flex flex-wrap justify-between items-center gap-3"
            >
              <div>
                <h4 className="font-bold text-white">{rem.title}</h4>
                <p className="text-xs text-slate-400">
                  Due: {new Date(rem.remind_at).toLocaleDateString()} • Status: {rem.status}
                </p>
                <p className="text-[11px] text-emerald-300/80 mt-1">{rem.cancellation_policy}</p>
              </div>
              {rem.status === "scheduled" && (
                <button
                  type="button"
                  onClick={() => cancelReminder(rem.id)}
                  className="rounded-lg border border-rose-500/50 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-950/40"
                >
                  Cancel Reminder
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {activeTab === "security" && (
        <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 space-y-4">
          <h3 className="font-bold text-white">Security, Consent &amp; AI Privacy Controls</h3>
          <div className="flex items-center justify-between rounded-xl bg-[#061311] p-4">
            <div>
              <div className="text-sm font-semibold text-white">Consented Anonymized AI Training</div>
              <div className="text-xs text-slate-400">
                Allow PII-scrubbed utterances to improve English, ChiShona &amp; isiNdebele accuracy.
              </div>
            </div>
            <button
              type="button"
              onClick={toggleAiConsent}
              className={`rounded-full px-4 py-1.5 text-xs font-bold ${
                user.consent_ai_training ? "bg-emerald-500 text-slate-950" : "bg-slate-700 text-slate-200"
              }`}
            >
              {user.consent_ai_training ? "Opted In" : "Opted Out"}
            </button>
          </div>
          <p className="text-xs text-slate-400">
            MFA Status: <strong className="text-emerald-300">{user.mfa_enabled ? "Enabled (TOTP)" : "Not Enabled"}</strong> •
            Payment PINs are hashed with salted scrypt and never stored in plaintext. Voice biometrics never authorize transactions.
          </p>
        </div>
      )}
    </div>
  );
}
