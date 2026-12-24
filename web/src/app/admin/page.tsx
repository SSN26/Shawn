"use client";

import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function HQAdminPortalPage() {
  const [email, setEmail] = useState("hq.admin");
  const [password, setPassword] = useState("ShawnHQAdmin2026!");
  const [token, setToken] = useState("");
  const [dashboard, setDashboard] = useState<Record<string, unknown> | null>(null);
  const [mcRequests, setMcRequests] = useState<Array<{ id: string; action_type: string; status: string; payload: Record<string, unknown> }>>([]);
  const [alerts, setAlerts] = useState<Array<{ id: string; alert_type: string; severity: string; reason: string; status: string }>>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const loadHQ = async (authToken: string) => {
    const [d, mc, fa] = await Promise.all([
      apiFetch<Record<string, unknown>>("/api/v1/admin/dashboard", { token: authToken }),
      apiFetch<{ requests: Array<{ id: string; action_type: string; status: string; payload: Record<string, unknown> }> }>(
        "/api/v1/admin/maker-checker/requests",
        { token: authToken }
      ),
      apiFetch<{ alerts: Array<{ id: string; alert_type: string; severity: string; reason: string; status: string }> }>(
        "/api/v1/admin/fraud-alerts",
        { token: authToken }
      ),
    ]);
    setDashboard(d);
    setMcRequests(mc.requests);
    setAlerts(fa.alerts);
  };

  const loginHQ = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await apiFetch<{ access_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ identifier: email, password, platform: "web_hq" }),
      });
      setToken(res.access_token);
      await loadHQ(res.access_token);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "HQ Login failed.");
    }
  };

  const decideMC = async (id: string, approve: boolean) => {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/admin/maker-checker/requests/${id}/decide`, {
        method: "POST",
        token,
        body: JSON.stringify({ approve, notes: approve ? "Approved in HQ Console" : "Rejected in HQ Console" }),
      });
      setMsg(`Maker-checker request ${approve ? "approved" : "rejected"}.`);
      await loadHQ(token);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Maker-checker action rejected.");
    }
  };

  if (!token || !dashboard) {
    return (
      <div className="mx-auto mt-8 max-w-md rounded-2xl border border-amber-500/40 bg-[#0b1f1c] p-6 space-y-4">
        <h1 className="text-xl font-bold text-amber-300 flex items-center gap-2">
          <ShieldAlert className="h-5 w-5" /> $hawn HQ Administration Portal
        </h1>
        <form onSubmit={loginHQ} className="space-y-3">
          <input
            type="text"
            required
            placeholder="Username or email (e.g. hq.admin)"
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
          <button type="submit" className="w-full rounded-xl bg-amber-400 py-2 text-sm font-bold text-slate-950">
            Sign In to HQ Console
          </button>
        </form>
        <div className="text-xs text-slate-400 space-y-1">
          <div>Maker Admin: <span className="text-emerald-300">hq.admin</span> (or hq.admin@shawn.local) / ShawnHQAdmin2026!</div>
          <div>Checker Admin: <span className="text-emerald-300">hq.checker</span> (or hq.checker@shawn.local) / ShawnHQChecker2026!</div>
        </div>
        {msg && <p className="text-xs text-rose-400">{msg}</p>}
      </div>
    );
  }

  const metrics = (dashboard.metrics || {}) as Record<string, string | number>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">$hawn Headquarters Operations</h1>
          <p className="text-xs text-slate-400">
            Maker-Checker Governance, Fraud Monitoring, AI Model Telemetry &amp; Audit Oversight
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setToken("");
            setDashboard(null);
          }}
          className="rounded-xl border border-emerald-800 px-3 py-1.5 text-xs text-slate-300"
        >
          Switch Admin Account
        </button>
      </div>

      {msg && (
        <div className="rounded-xl border border-amber-400/50 bg-amber-950/30 p-3 text-sm text-amber-200">{msg}</div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1"><Users className="h-3.5 w-3.5" /> Users &amp; Institutions</div>
          <div className="mt-1 text-2xl font-bold text-white">{metrics.total_users} / {metrics.total_institutions}</div>
        </div>
        <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4">
          <div className="text-xs text-slate-400">Settled Volume / Fees</div>
          <div className="mt-1 text-2xl font-bold text-emerald-400">
            ${metrics.settled_volume_usd} <span className="text-xs text-amber-300">(Fee: ${metrics.platform_fee_revenue_usd})</span>
          </div>
        </div>
        <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1"><AlertTriangle className="h-3.5 w-3.5 text-rose-400" /> Open Fraud Alerts</div>
          <div className="mt-1 text-2xl font-bold text-rose-300">{metrics.open_fraud_alerts}</div>
        </div>
        <div className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1"><CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> Active AI Model</div>
          <div className="mt-1 text-lg font-bold text-amber-300">{metrics.active_ai_model}</div>
          <div className="text-[11px] text-slate-400">Review queue: {metrics.ai_low_confidence_review_count} items</div>
        </div>
      </div>

      {/* Maker-Checker Requests */}
      <section className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 space-y-3">
        <h2 className="text-base font-bold text-amber-300">Maker-Checker Dual-Control Queue</h2>
        {mcRequests.length === 0 ? (
          <p className="text-xs text-slate-400">No maker-checker requests recorded yet.</p>
        ) : (
          mcRequests.map((mc) => (
            <div key={mc.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#061311] p-3 text-xs">
              <div>
                <div className="font-bold text-white">{mc.action_type} — <span className="text-amber-300">{mc.status}</span></div>
                <div className="text-slate-400">{JSON.stringify(mc.payload)}</div>
              </div>
              {mc.status === "pending" && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => decideMC(mc.id, true)}
                    className="rounded-lg bg-emerald-500 px-3 py-1 font-bold text-slate-950"
                  >
                    Approve (Checker)
                  </button>
                  <button
                    type="button"
                    onClick={() => decideMC(mc.id, false)}
                    className="rounded-lg bg-rose-500 px-3 py-1 font-bold text-white"
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
          ))
        )}
      </section>

      {/* Fraud Alerts */}
      <section className="rounded-2xl border border-emerald-900/60 bg-[#0b1f1c] p-5 space-y-3">
        <h2 className="text-base font-bold text-rose-300">Real-Time Fraud &amp; Anomaly Alerts</h2>
        {alerts.length === 0 ? (
          <p className="text-xs text-slate-400">No fraud alerts triggered.</p>
        ) : (
          alerts.map((a) => (
            <div key={a.id} className="rounded-xl bg-[#061311] p-3 text-xs flex justify-between">
              <div>
                <span className="font-bold uppercase text-rose-300">{a.alert_type} ({a.severity})</span>
                <p className="text-slate-300 mt-0.5">{a.reason}</p>
              </div>
              <span className="text-amber-300">{a.status}</span>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
