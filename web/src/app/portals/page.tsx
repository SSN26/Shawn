"use client";

import React, { useState } from "react";
import { Building2, Download, GraduationCap, RefreshCw, Store } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function InstitutionPortalsPage() {
  const [portalTab, setPortalTab] = useState<"school" | "council" | "business">("school");
  const [email, setEmail] = useState("bursar@stgeorges.shawn.local");
  const [password, setPassword] = useState("ShawnSchool2026!");
  const [token, setToken] = useState("");
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // School form
  const [stuNum, setStuNum] = useState("");
  const [stuFirst, setStuFirst] = useState("");
  const [stuLast, setStuLast] = useState("");
  const [stuGrade, setStuGrade] = useState("Form 2A");
  const [stuBalance, setStuBalance] = useState("350.00");

  // Business invoice form
  const [invNum, setInvNum] = useState("");
  const [invRef, setInvRef] = useState("");
  const [invDesc, setInvDesc] = useState("");
  const [invAmt, setInvAmt] = useState("150.00");

  const switchPortalPreset = (tab: "school" | "council" | "business") => {
    setPortalTab(tab);
    setToken("");
    setData(null);
    setMessage(null);
    if (tab === "school") {
      setEmail("bursar@stgeorges.shawn.local");
      setPassword("ShawnSchool2026!");
    } else if (tab === "council") {
      setEmail("billing@hararecouncil.shawn.local");
      setPassword("ShawnCouncil2026!");
    } else {
      setEmail("finance@techserve.shawn.local");
      setPassword("ShawnBusiness2026!");
    }
  };

  const loadPortal = async (authToken: string, tab = portalTab) => {
    const res = await apiFetch<Record<string, unknown>>(`/api/v1/portals/${tab}/overview`, { token: authToken });
    setData(res);
  };

  const loginPortal = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    try {
      const res = await apiFetch<{ access_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password, platform: "web_portal" }),
      });
      setToken(res.access_token);
      await loadPortal(res.access_token);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Login failed.");
    }
  };

  const registerStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/portals/school/students", {
        method: "POST",
        token,
        body: JSON.stringify({
          student_number: stuNum,
          first_name: stuFirst,
          last_name: stuLast,
          grade_or_form: stuGrade,
          fee_balance: stuBalance,
          currency: "USD",
        }),
      });
      setMessage(`Registered student ${stuNum}.`);
      setStuNum("");
      setStuFirst("");
      setStuLast("");
      await loadPortal(token);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to register student.");
    }
  };

  const reconcile = async () => {
    const res = await apiFetch<{ matched_count: number; total_matched_amount: string }>(
      `/api/v1/portals/${portalTab}/reconcile`,
      { method: "POST", token }
    );
    setMessage(`Reconciled ${res.matched_count} transactions totaling ${res.total_matched_amount} USD.`);
  };

  const downloadSchoolCsv = async () => {
    const csv = await apiFetch<string>("/api/v1/portals/school/report.csv", { token });
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "shawn-school-reconciliation.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const createBusinessInvoice = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/portals/business/invoices", {
        method: "POST",
        token,
        body: JSON.stringify({
          invoice_number: invNum,
          account_reference: invRef,
          description: invDesc,
          amount: invAmt,
          currency: "USD",
          due_date: new Date(Date.now() + 14 * 86400000).toISOString(),
        }),
      });
      setMessage(`Created invoice ${invNum}.`);
      setInvNum("");
      await loadPortal(token);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to create invoice.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">$hawn Enterprise Institution Portals</h1>
          <p className="text-xs text-slate-400">
            Role-based management portals for Schools, City Councils, and Business Suppliers
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => switchPortalPreset("school")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold ${
              portalTab === "school" ? "bg-emerald-500 text-slate-950" : "bg-[#0b1f1c] text-slate-200"
            }`}
          >
            <GraduationCap className="h-4 w-4" /> Schools
          </button>
          <button
            type="button"
            onClick={() => switchPortalPreset("council")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold ${
              portalTab === "council" ? "bg-emerald-500 text-slate-950" : "bg-[#0b1f1c] text-slate-200"
            }`}
          >
            <Building2 className="h-4 w-4" /> Councils
          </button>
          <button
            type="button"
            onClick={() => switchPortalPreset("business")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold ${
              portalTab === "business" ? "bg-emerald-500 text-slate-950" : "bg-[#0b1f1c] text-slate-200"
            }`}
          >
            <Store className="h-4 w-4" /> Businesses
          </button>
        </div>
      </div>

      {message && (
        <div className="rounded-xl border border-amber-400/50 bg-amber-950/30 p-3 text-sm text-amber-200">
          {message}
        </div>
      )}

      {!token || !data ? (
        <form
          onSubmit={loginPortal}
          className="max-w-md rounded-2xl border border-emerald-800/60 bg-[#0b1f1c] p-6 space-y-3"
        >
          <h2 className="font-bold text-white capitalize">{portalTab} Portal Sign-In</h2>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-sm text-white"
          />
          <button
            type="submit"
            className="w-full rounded-xl bg-emerald-500 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
          >
            Access {portalTab} Portal
          </button>
        </form>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-3">
            {portalTab !== "business" && (
              <button
                type="button"
                onClick={reconcile}
                className="inline-flex items-center gap-1.5 rounded-xl bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-amber-300"
              >
                <RefreshCw className="h-4 w-4" /> Run Reconciliation
              </button>
            )}
            {portalTab === "school" && (
              <button
                type="button"
                onClick={downloadSchoolCsv}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-700 bg-[#0b1f1c] px-4 py-2 text-xs font-semibold text-emerald-300"
              >
                <Download className="h-4 w-4" /> Export CSV Report
              </button>
            )}
          </div>

          {portalTab === "school" && (
            <form
              onSubmit={registerStudent}
              className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 grid gap-3 sm:grid-cols-6 items-end"
            >
              <input
                required
                placeholder="STU-2026-010"
                value={stuNum}
                onChange={(e) => setStuNum(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="First Name"
                value={stuFirst}
                onChange={(e) => setStuFirst(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Last Name"
                value={stuLast}
                onChange={(e) => setStuLast(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Grade/Form"
                value={stuGrade}
                onChange={(e) => setStuGrade(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Balance"
                value={stuBalance}
                onChange={(e) => setStuBalance(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <button type="submit" className="rounded-xl bg-emerald-500 py-2 text-xs font-bold text-slate-950">
                Register Student
              </button>
            </form>
          )}

          {portalTab === "business" && (
            <form
              onSubmit={createBusinessInvoice}
              className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 grid gap-3 sm:grid-cols-5 items-end"
            >
              <input
                required
                placeholder="INV-2026-900"
                value={invNum}
                onChange={(e) => setInvNum(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Customer Ref"
                value={invRef}
                onChange={(e) => setInvRef(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Description"
                value={invDesc}
                onChange={(e) => setInvDesc(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <input
                required
                placeholder="Amount USD"
                value={invAmt}
                onChange={(e) => setInvAmt(e.target.value)}
                className="rounded-xl border border-emerald-800 bg-[#061311] px-3 py-2 text-xs text-white"
              />
              <button type="submit" className="rounded-xl bg-emerald-500 py-2 text-xs font-bold text-slate-950">
                Issue Invoice
              </button>
            </form>
          )}

          <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 overflow-x-auto">
            <h3 className="text-sm font-bold text-emerald-300 mb-3">Live Institutional Ledger Data</h3>
            <pre className="text-xs text-slate-200 whitespace-pre-wrap">{JSON.stringify(data, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
