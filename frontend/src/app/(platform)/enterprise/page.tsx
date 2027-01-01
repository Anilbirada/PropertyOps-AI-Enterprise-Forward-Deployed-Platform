"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Briefcase,
  Cpu,
  Flag,
  RefreshCw,
  Save,
  ShieldCheck,
  SlidersHorizontal,
  ToggleLeft,
  ToggleRight,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/states";

interface TenantConfig {
  organization_id: number;
  brand_primary_color: string;
  brand_display_name: string;
  llm_provider: string;
  llm_model: string;
  embedding_model: string;
  rag_top_k: number;
  rag_min_score: number;
  prompt_version: string;
  custom_agent_instructions: string;
  eval_pass_threshold: number;
  monthly_token_budget: number;
  monthly_ai_request_limit: number;
  max_documents: number;
  config_version: number;
}

interface UsageData {
  tokens_used: number;
  monthly_token_budget: number;
  token_utilization_pct: number;
  ai_requests_used: number;
  monthly_ai_request_limit: number;
  documents_used: number;
  max_documents: number;
  estimated_cost_usd: number;
  quota_status: string;
}

interface FlagItem {
  id: number;
  flag_key: string;
  display_name: string;
  description: string;
  is_enabled: boolean;
  rollout_pct: number;
  version: number;
}

interface BreakerItem {
  name: string;
  state: string;
  failure_count: number;
  success_count: number;
  failure_threshold: number;
}

interface ToolkitItem {
  key: string;
  title: string;
  phase: string;
}

export default function EnterpriseConfigPage() {
  const [tab, setTab] = useState<"config" | "flags" | "resilience" | "toolkit">("config");
  const [config, setConfig] = useState<TenantConfig | null>(null);
  const [usage, setUsage] = useState<UsageData | null>(null);
  const [flags, setFlags] = useState<FlagItem[]>([]);
  const [breakers, setBreakers] = useState<BreakerItem[]>([]);
  const [toolkit, setToolkit] = useState<ToolkitItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [cfg, usg, flg, brk, tlk] = await Promise.all([
        apiRequest<TenantConfig>("/enterprise/config"),
        apiRequest<UsageData>("/enterprise/usage"),
        apiRequest<{ flags: FlagItem[] }>("/enterprise/feature-flags"),
        apiRequest<{ breakers: BreakerItem[] }>("/enterprise/resilience/breakers"),
        apiRequest<{ templates: ToolkitItem[] }>("/enterprise/toolkit"),
      ]);
      setConfig(cfg);
      setUsage(usg);
      setFlags(flg.flags);
      setBreakers(brk.breakers);
      setToolkit(tlk.templates);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load enterprise configuration");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSaving(true);
    setBanner(null);
    try {
      const updated = await apiRequest<TenantConfig>("/enterprise/config", {
        method: "PUT",
        body: JSON.stringify({
          brand_display_name: config.brand_display_name,
          brand_primary_color: config.brand_primary_color,
          llm_provider: config.llm_provider,
          llm_model: config.llm_model,
          rag_top_k: Number(config.rag_top_k),
          rag_min_score: Number(config.rag_min_score),
          prompt_version: config.prompt_version,
          custom_agent_instructions: config.custom_agent_instructions,
          eval_pass_threshold: Number(config.eval_pass_threshold),
          monthly_token_budget: Number(config.monthly_token_budget),
          monthly_ai_request_limit: Number(config.monthly_ai_request_limit),
          max_documents: Number(config.max_documents),
        }),
      });
      setConfig(updated);
      setBanner({ type: "success", text: `Saved organization configuration v${updated.config_version}.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to save configuration" });
    } finally {
      setSaving(false);
    }
  };

  const toggleFlag = async (f: FlagItem) => {
    try {
      await apiRequest(`/enterprise/feature-flags/${f.flag_key}`, {
        method: "PUT",
        body: JSON.stringify({
          is_enabled: !f.is_enabled,
          rollout_pct: !f.is_enabled ? 100 : 0,
          note: `Toggled from Enterprise Config UI`,
        }),
      });
      setBanner({ type: "success", text: `Feature flag '${f.flag_key}' ${!f.is_enabled ? "enabled" : "disabled"}.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to update feature flag" });
    }
  };

  if (loading && !config) return <LoadingState label="Loading Enterprise Configuration & Resilience Console..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-xs font-semibold text-indigo-700 mb-2">
            <SlidersHorizontal className="h-3.5 w-3.5" /> Phase 11 · Multi-Tenant Customization & Resilience
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Enterprise Configuration Console</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Customize tenant branding, AI provider policies, token quotas, feature rollout flags, and circuit-breaker health.
          </p>
        </div>
        <Button variant="outline" onClick={loadAll}>
          <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
        </Button>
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

      {/* Usage & Quota Strip */}
      {usage && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
            <div className="text-xs font-semibold text-slate-500">Token Quota Used</div>
            <div className="text-xl font-extrabold text-slate-900 mt-1">{usage.token_utilization_pct}%</div>
            <div className="text-[11px] text-slate-400">{usage.tokens_used.toLocaleString()} / {usage.monthly_token_budget.toLocaleString()}</div>
          </div>
          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
            <div className="text-xs font-semibold text-slate-500">AI Requests Used</div>
            <div className="text-xl font-extrabold text-slate-900 mt-1">{usage.ai_requests_used}</div>
            <div className="text-[11px] text-slate-400">Limit: {usage.monthly_ai_request_limit.toLocaleString()}/mo</div>
          </div>
          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
            <div className="text-xs font-semibold text-slate-500">Documents Stored</div>
            <div className="text-xl font-extrabold text-slate-900 mt-1">{usage.documents_used}</div>
            <div className="text-[11px] text-slate-400">Quota: {usage.max_documents} docs</div>
          </div>
          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
            <div className="text-xs font-semibold text-slate-500">Quota Health</div>
            <div className="mt-2"><Badge variant={statusVariant(usage.quota_status)}>{usage.quota_status}</Badge></div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { key: "config", label: "Tenant & AI Config" },
          { key: "flags", label: `Feature Flags (${flags.length})` },
          { key: "resilience", label: `Circuit Breakers (${breakers.length})` },
          { key: "toolkit", label: `Implementation Toolkit (${toolkit.length})` },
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

      {/* TENANT & AI CONFIG */}
      {tab === "config" && config && (
        <form onSubmit={handleSaveConfig} className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-blue-600" /> Organization Branding & AI Policies (v{config.config_version})
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="text-xs font-semibold text-slate-600">Brand Display Name</label>
              <Input
                value={config.brand_display_name}
                onChange={(e) => setConfig({ ...config, brand_display_name: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Brand Primary Color (Hex)</label>
              <Input
                value={config.brand_primary_color}
                onChange={(e) => setConfig({ ...config, brand_primary_color: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Prompt Version</label>
              <Input
                value={config.prompt_version}
                onChange={(e) => setConfig({ ...config, prompt_version: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">LLM Provider</label>
              <Select
                value={config.llm_provider}
                onChange={(e) => setConfig({ ...config, llm_provider: e.target.value })}
              >
                <option value="local_enterprise">local_enterprise (Default)</option>
                <option value="openai">openai</option>
                <option value="gemini">gemini</option>
                <option value="anthropic">anthropic</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">LLM Model</label>
              <Input value={config.llm_model} onChange={(e) => setConfig({ ...config, llm_model: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">RAG Top-K</label>
              <Input
                type="number"
                value={config.rag_top_k}
                onChange={(e) => setConfig({ ...config, rag_top_k: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Monthly Token Budget</label>
              <Input
                type="number"
                value={config.monthly_token_budget}
                onChange={(e) => setConfig({ ...config, monthly_token_budget: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Monthly AI Request Limit</label>
              <Input
                type="number"
                value={config.monthly_ai_request_limit}
                onChange={(e) => setConfig({ ...config, monthly_ai_request_limit: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Max Documents Quota</label>
              <Input
                type="number"
                value={config.max_documents}
                onChange={(e) => setConfig({ ...config, max_documents: Number(e.target.value) })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">
              Custom Agent Instructions (Validated — cannot bypass RBAC or approvals)
            </label>
            <Textarea
              rows={3}
              value={config.custom_agent_instructions}
              onChange={(e) => setConfig({ ...config, custom_agent_instructions: e.target.value })}
              placeholder="e.g., Always include property code and SLA window in maintenance summaries."
            />
          </div>
          <div className="flex justify-end">
            <Button type="submit" disabled={saving}>
              <Save className="h-4 w-4 mr-1.5" /> {saving ? "Saving..." : "Save Configuration"}
            </Button>
          </div>
        </form>
      )}

      {/* FEATURE FLAGS */}
      {tab === "flags" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {flags.map((f) => (
            <div key={f.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <Flag className="h-4 w-4 text-indigo-600" />
                  <h3 className="font-bold text-slate-900 text-sm">{f.display_name}</h3>
                  <Badge variant="indigo">v{f.version}</Badge>
                </div>
                <p className="text-xs text-slate-600 mt-1">{f.description}</p>
                <div className="text-[11px] font-mono text-slate-400 mt-1">
                  {f.flag_key} · Rollout: {f.rollout_pct}%
                </div>
              </div>
              <button
                onClick={() => toggleFlag(f)}
                className="text-blue-600 hover:text-indigo-700 transition-colors shrink-0"
                title={f.is_enabled ? "Disable Flag" : "Enable Flag"}
              >
                {f.is_enabled ? <ToggleRight className="h-8 w-8 text-emerald-600" /> : <ToggleLeft className="h-8 w-8 text-slate-400" />}
              </button>
            </div>
          ))}
        </div>
      )}

      {/* CIRCUIT BREAKERS */}
      {tab === "resilience" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {breakers.map((b) => (
            <div key={b.name} className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  <Activity className="h-3.5 w-3.5 text-blue-600" /> {b.name}
                </span>
                <Badge variant={b.state === "closed" ? "success" : "danger"}>{b.state}</Badge>
              </div>
              <div className="text-xs text-slate-500">
                Failures: {b.failure_count}/{b.failure_threshold} · Successes: {b.success_count}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* IMPLEMENTATION TOOLKIT */}
      {tab === "toolkit" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {toolkit.map((item) => (
            <div key={item.key} className="rounded-xl bg-white border border-slate-200 p-4 shadow-sm flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Briefcase className="h-4 w-4 text-blue-600" />
                <div>
                  <div className="text-sm font-bold text-slate-900">{item.title}</div>
                  <div className="text-xs text-slate-500">Phase: {item.phase}</div>
                </div>
              </div>
              <Badge variant="indigo">Ready</Badge>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
