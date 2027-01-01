"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  CreditCard,
  Download,
  FlaskConical,
  FileText,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, statusVariant } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/states";

interface PlanItem {
  id: number;
  slug: string;
  name: string;
  description: string;
  monthly_price_usd: number;
  annual_price_usd: number;
  currency: string;
  is_custom: boolean;
  entitlements: Record<string, { limit: number; enabled: boolean }>;
}

interface SubscriptionInfo {
  plan_slug: string;
  plan_name: string;
  monthly_price_usd: number;
  billing_cycle: string;
  status: string;
  provider: string;
  mode: string;
  simulated: boolean;
  trial_ends_at?: string | null;
  current_period_end?: string | null;
}

interface UsageInfo {
  period_month: string;
  active_users: number;
  properties: number;
  documents: number;
  workflow_executions: number;
  metered_metrics: Array<{
    metric_name: string;
    total_quantity: number;
    provider_cost_usd: number;
    commercial_charge_usd: number;
  }>;
}

interface InvoiceItem {
  id: number;
  invoice_number: string;
  plan_slug: string;
  total_usd: number;
  currency: string;
  status: string;
  mode: string;
  created_at?: string;
}

interface PaymentItem {
  id: number;
  provider: string;
  mode: string;
  provider_tx_id: string;
  amount_usd: number;
  status: string;
  failure_reason: string;
  created_at?: string;
}

export default function BillingPage() {
  const [tab, setTab] = useState<"overview" | "plans" | "invoices">("overview");
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [sub, setSub] = useState<SubscriptionInfo | null>(null);
  const [usage, setUsage] = useState<UsageInfo | null>(null);
  const [invoices, setInvoices] = useState<InvoiceItem[]>([]);
  const [payments, setPayments] = useState<PaymentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [pRes, sRes, uRes, iRes, payRes] = await Promise.all([
        apiRequest<{ plans: PlanItem[] }>("/billing/plans"),
        apiRequest<SubscriptionInfo>("/billing/subscription"),
        apiRequest<UsageInfo>("/billing/usage"),
        apiRequest<{ invoices: InvoiceItem[] }>("/billing/invoices"),
        apiRequest<{ payments: PaymentItem[] }>("/billing/payments"),
      ]);
      setPlans(pRes.plans);
      setSub(sRes);
      setUsage(uRes);
      setInvoices(iRes.invoices);
      setPayments(payRes.payments);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load billing dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handlePlanChange = async (planSlug: string, action: "upgrade" | "downgrade") => {
    setBusy(true);
    setBanner(null);
    try {
      await apiRequest(`/billing/subscriptions/${action}`, {
        method: "POST",
        body: JSON.stringify({ plan_slug: planSlug, billing_cycle: "monthly", provider: "stripe" }),
      });
      setBanner({ type: "success", text: `Subscription ${action}d to '${planSlug}' (Sandbox Mode).` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : `Failed to ${action}` });
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    setBusy(true);
    setBanner(null);
    try {
      await apiRequest("/billing/subscriptions/cancel", { method: "POST" });
      setBanner({ type: "success", text: "Subscription cancelled." });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Cancel failed" });
    } finally {
      setBusy(false);
    }
  };

  if (loading && !sub) return <LoadingState label="Loading SaaS Billing & Subscriptions..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-700 mb-2">
            <CreditCard className="h-3.5 w-3.5" /> Phase 12 · Commercial SaaS Billing & Metering
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Billing & Subscription</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Manage subscription plans, metered AI usage, invoices, and sandbox payment records.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="indigo">
            <FlaskConical className="h-3 w-3 mr-1 inline" /> Sandbox Billing Mode (Simulated)
          </Badge>
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
          </Button>
        </div>
      </div>

      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm font-medium flex items-center justify-between ${
            banner.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-red-50 border-red-200 text-red-800"
          }`}
        >
          <span>{banner.text}</span>
          <button onClick={() => setBanner(null)} className="text-xs underline ml-4">
            Dismiss
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { key: "overview", label: "Subscription & Usage" },
          { key: "plans", label: `Plans & Upgrades (${plans.length})` },
          { key: "invoices", label: `Invoices & Payments (${invoices.length})` },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key as typeof tab)}
            className={`px-4 py-2 rounded-xl text-sm font-semibold transition-all ${
              tab === t.key
                ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-sm"
                : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* OVERVIEW */}
      {tab === "overview" && sub && usage && (
        <div className="space-y-5">
          <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-extrabold text-slate-900">{sub.plan_name} Plan</h2>
                <Badge variant={statusVariant(sub.status)}>{sub.status}</Badge>
              </div>
              <p className="text-sm text-slate-600">
                ${sub.monthly_price_usd}/month · Billing cycle: {sub.billing_cycle} · Provider: {sub.provider}
              </p>
              {sub.current_period_end && (
                <p className="text-xs text-slate-500">Current period ends: {formatDateTime(sub.current_period_end)}</p>
              )}
            </div>
            <div className="flex gap-2">
              <Button onClick={() => setTab("plans")}>
                <Sparkles className="h-4 w-4 mr-1.5" /> Change Plan
              </Button>
              {sub.status !== "cancelled" && (
                <Button variant="outline" onClick={handleCancel} disabled={busy}>
                  Cancel Subscription
                </Button>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: "Active Users", value: usage.active_users },
              { label: "Properties", value: usage.properties },
              { label: "Documents Indexed", value: usage.documents },
              { label: "Workflow Runs", value: usage.workflow_executions },
            ].map((k) => (
              <div key={k.label} className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">{k.label}</div>
                <div className="text-2xl font-extrabold text-slate-900 mt-1">{k.value}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* PLANS */}
      {tab === "plans" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {plans.map((p) => {
            const isCurrent = sub?.plan_slug === p.slug;
            return (
              <div
                key={p.id}
                className={`rounded-2xl bg-white border p-5 shadow-sm flex flex-col justify-between gap-4 ${
                  isCurrent ? "border-blue-600 ring-2 ring-blue-100" : "border-slate-200"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-extrabold text-slate-900">{p.name}</h3>
                    {isCurrent && <Badge variant="success">Current</Badge>}
                  </div>
                  <div className="mt-2 text-3xl font-extrabold text-slate-900">
                    ${p.monthly_price_usd}
                    <span className="text-xs font-medium text-slate-500"> / mo</span>
                  </div>
                  <p className="text-xs text-slate-600 mt-2">{p.description}</p>
                  <ul className="mt-4 space-y-1.5 text-xs text-slate-700">
                    {["max_users", "max_properties", "max_documents", "monthly_ai_requests"].map((ek) => {
                      const val = p.entitlements[ek]?.limit;
                      return (
                        <li key={ek} className="flex items-center gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                          <span>
                            {ek.replace(/_/g, " ")}: <strong>{val === -1 ? "Unlimited" : val}</strong>
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
                {!isCurrent && (
                  <Button
                    size="sm"
                    disabled={busy}
                    onClick={() =>
                      handlePlanChange(p.slug, p.monthly_price_usd >= (sub?.monthly_price_usd || 0) ? "upgrade" : "downgrade")
                    }
                  >
                    {p.monthly_price_usd >= (sub?.monthly_price_usd || 0) ? `Upgrade to ${p.name}` : `Switch to ${p.name}`}
                  </Button>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* INVOICES & PAYMENTS */}
      {tab === "invoices" && (
        <div className="space-y-5">
          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <div className="px-4 py-3 border-b border-slate-200 font-bold text-sm flex items-center gap-2">
              <FileText className="h-4 w-4 text-blue-600" /> Invoices
            </div>
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Invoice #</th>
                  <th className="px-4 py-3">Plan</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Mode</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold">{inv.invoice_number}</td>
                    <td className="px-4 py-3 text-xs capitalize">{inv.plan_slug}</td>
                    <td className="px-4 py-3 text-xs font-semibold">${inv.total_usd.toFixed(2)}</td>
                    <td className="px-4 py-3"><Badge variant="indigo">{inv.mode}</Badge></td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(inv.status)}>{inv.status}</Badge></td>
                    <td className="px-4 py-3 text-right">
                      <span className="inline-flex items-center text-xs text-blue-700 font-semibold">
                        <Download className="h-3.5 w-3.5 mr-1" /> /billing/invoices/{inv.id}/download
                      </span>
                    </td>
                  </tr>
                ))}
                {invoices.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">
                      No invoices generated yet. Upgrade or activate a plan in sandbox mode to generate one.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <div className="px-4 py-3 border-b border-slate-200 font-bold text-sm flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-indigo-600" /> Payment History (Sandbox)
            </div>
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Transaction ID</th>
                  <th className="px-4 py-3">Provider</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-mono text-xs">{p.provider_tx_id}</td>
                    <td className="px-4 py-3 text-xs">{p.provider} ({p.mode})</td>
                    <td className="px-4 py-3 text-xs font-semibold">${p.amount_usd.toFixed(2)}</td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(p.status)}>{p.status}</Badge></td>
                    <td className="px-4 py-3 text-xs text-slate-500">{p.created_at ? formatDateTime(p.created_at) : "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
