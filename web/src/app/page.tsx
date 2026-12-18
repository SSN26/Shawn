"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Building2,
  CheckCircle2,
  CreditCard,
  FileText,
  GraduationCap,
  LogOut,
  Receipt,
  Shield,
  TrendingUp,
  Zap,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { ShawnLogo } from "@/components/ShawnLogo";
import { VoiceAssistantPanel } from "@/components/VoiceAssistantPanel";

interface UserInfo {
  id: string;
  email: string;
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
  const [email, setEmail] = useState("tendai.moyo@shawn.local");
  const [password, setPassword] = useState("ShawnCitizen2026!");
  const [phone, setPhone] = useState("+263771234567");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [regPin, setRegPin] = useState("1234");
  const [authError, setAuthError] = useState<string | null>(null);

  const [bills, setBills] = useState<Bill[]>([]);
  const [txs, setTxs] = useState<TxItem[]>([]);
  const [receipts, setReceipts] = useState<ReceiptItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [insights, setInsights] = useState<Insights | null>(null);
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
    const [b, h, r, rem, ins, me] = await Promise.all([
      apiFetch<{ bills: Bill[] }>("/api/v1/bills/outstanding", { token: authToken }),
      apiFetch<{ transactions: TxItem[] }>("/api/v1/payments/history", { token: authToken }),
      apiFetch<{ receipts: ReceiptItem[] }>("/api/v1/receipts", { token: authToken }),
      apiFetch<{ reminders: ReminderItem[] }>("/api/v1/reminders", { token: authToken }),
      apiFetch<Insights>("/api/v1/analytics/insights", { token: authToken }),
      apiFetch<UserInfo>("/api/v1/auth/me", { token: authToken }),
    ]);
    setBills(b.bills);
    setTxs(h.transactions);
    setReceipts(r.receipts);
    setReminders(rem.reminders);
    setInsights(ins);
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
          ? { email, password, platform: "web" }
          : {
              email,
              password,
              phone_number: phone,
              first_name: firstName,
              last_name: lastName,
              pin: regPin,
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
          account_reference: selectedBill.account_reference,
          amount: amt,
          currency: selectedBill.currency,
          idempotency_key: `web-${selectedBill.account_reference}-${Date.now()}`,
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
                placeholder="Phone (+263...)"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
              />
            </>
          )}
          <input
            type="email"
            required
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
          />
          <input
            type="password"
            required
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
          />
          {authMode === "register" && (
            <input
              type="password"
              required
              maxLength={6}
              placeholder="Payment PIN (4-6 digits)"
              value={regPin}
              onChange={(e) => setRegPin(e.target.value)}
              className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2.5 text-sm text-white"
            />
          )}
          {authError && <p className="text-xs text-rose-400">{authError}</p>}
          <button
            type="submit"
            className="w-full rounded-xl bg-gradient-to-r from-emerald-500 to-emerald-400 py-2.5 text-sm font-bold text-slate-950 hover:opacity-95"
          >
            {authMode === "login" ? "Sign In to $hawn" : "Register $hawn Account"}
          </button>
        </form>
        <div className="mt-4 rounded-xl bg-[#061311] p-3 text-xs text-slate-400">
          Sandbox Demo Citizen: <span className="text-emerald-300">tendai.moyo@shawn.local</span> • Pass:{" "}
          <span className="text-emerald-300">ShawnCitizen2026!</span> • PIN: <span className="text-amber-300">1234</span>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top User Banner + Cash-Flow Summary */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-800/50 bg-[#0b1f1c] p-5">
        <div>
          <p className="text-xs uppercase tracking-wider text-emerald-400 font-semibold">Verified $hawn Account</p>
          <h1 className="text-2xl font-bold text-white">
            Welcome, {user.first_name} {user.last_name}
          </h1>
          <p className="text-xs text-slate-400">
            {user.email} • {user.phone_number} • Role: {user.role}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          {insights && (
            <div className="flex items-center gap-3 rounded-xl bg-[#061311] px-4 py-2.5 border border-emerald-900/60">
              <TrendingUp className="h-5 w-5 text-amber-400" />
              <div className="text-xs">
                <div className="text-slate-400">30-Day Projected Outflow</div>
                <div className="font-bold text-white">
                  {Object.entries(insights.projected_30d_outflow_by_currency)
                    .map(([k, v]) => `${v} ${k}`)
                    .join(" • ") || "0.00 USD"}
                </div>
              </div>
            </div>
          )}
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
      <VoiceAssistantPanel token={token} onPaymentCompleted={() => refreshDashboard(token)} />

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
                <input
                  type="password"
                  required
                  maxLength={6}
                  placeholder="Enter Payment PIN"
                  value={payPin}
                  onChange={(e) => setPayPin(e.target.value)}
                  className="rounded-xl border border-amber-500/60 bg-[#061311] px-3 py-2 text-sm text-white"
                />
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
            <div key={r.id} className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4 space-y-1.5">
              <div className="flex justify-between items-center">
                <span className="font-mono text-xs font-bold text-emerald-300">{r.receipt_number}</span>
                <span className="font-bold text-amber-300">{r.amount} {r.currency}</span>
              </div>
              {r.utility_token && (
                <div className="rounded-lg bg-[#061311] p-2 font-mono text-sm font-bold text-amber-300">
                  Prepaid Electricity Token: {r.utility_token}
                </div>
              )}
              <p className="text-[11px] text-slate-400 truncate">Verification Hash: {r.verification_hash}</p>
            </div>
          ))}
        </div>
      )}

      {activeTab === "reminders" && (
        <div className="space-y-3">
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
