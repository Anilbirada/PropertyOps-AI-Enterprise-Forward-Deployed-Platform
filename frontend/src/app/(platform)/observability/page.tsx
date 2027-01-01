"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Cpu,
  DollarSign,
  FlaskConical,
  GitBranch,
  Play,
  Plug,
  RefreshCw,
  Search,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/states";

interface OverviewData {
  system_health: string;
  availability_pct: number;
  database_healthy: boolean;
  langfuse: { provider: string; configured: boolean; mode: string; host: string };
  active_alerts: number;
  active_incidents: number;
  total_traces: number;
  api_metrics: {
    uptime_seconds: number;
    total_api_requests: number;
    server_error_count: number;
    error_rate_pct: number;
    avg_api_latency_ms: number;
    llm_requests_total: number;
    llm_tokens_input_total: number;
    llm_tokens_output_total: number;
    llm_estimated_cost_usd_total: number;
  };
}

interface AgentProfile {
  agent_id: number;
  slug: string;
  name: string;
  status: string;
  model: string;
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  success_rate_pct: number;
  avg_latency_ms: number;
  avg_tokens: number;
  total_tokens: number;
  tool_calls_succeeded: number;
  tool_calls_failed: number;
  human_escalation_rate_pct: number;
}

interface EvalRun {
  id: number;
  run_type: string;
  status: string;
  total_cases: number;
  passed_cases: number;
  avg_context_precision: number;
  avg_context_recall: number;
  avg_citation_accuracy: number;
  avg_groundedness: number;
  avg_relevance: number;
  avg_latency_ms: number;
  triggered_by: string;
  created_at?: string;
}

interface WorkflowReliability {
  total_executions: number;
  completed: number;
  failed: number;
  running_or_paused: number;
  cancelled: number;
  timeouts: number;
  total_retries: number;
  avg_duration_ms: number;
  success_rate_pct: number;
  frequently_failing_nodes: Array<{ node_key: string; failures: number }>;
}

interface IntegrationHealth {
  total_integrations: number;
  connected: number;
  disconnected: number;
  degraded: number;
  total_operations: number;
  failed_operations: number;
  failure_rate_pct: number;
  avg_external_latency_ms: number;
}

interface CostReport {
  is_estimated: boolean;
  billing_disclaimer: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  total_llm_calls: number;
  estimated_cost_usd: number;
  monthly_warning_usd: number;
  monthly_budget_usd: number;
  budget_status: string;
  by_model: Array<{ provider: string; model: string; calls: number; tokens: number; estimated_cost_usd: number }>;
}

interface TraceItem {
  id: number;
  trace_id: string;
  span_type: string;
  name: string;
  agent_slug: string;
  provider: string;
  model_name: string;
  status: string;
  duration_ms: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
  masked_metadata: Record<string, unknown>;
  error_message: string;
  created_at?: string;
}

interface AlertItem {
  id: number;
  severity: string;
  category: string;
  service: string;
  trace_id: string;
  title: string;
  message: string;
  status: string;
  occurrence_count: number;
  acknowledged_by: string;
  resolution_notes: string;
  created_at?: string;
}

export default function ObservabilityPage() {
  const [tab, setTab] = useState<"overview" | "ai" | "rag" | "workflows" | "traces" | "alerts">("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [agents, setAgents] = useState<AgentProfile[]>([]);
  const [evalRuns, setEvalRuns] = useState<EvalRun[]>([]);
  const [wfRel, setWfRel] = useState<WorkflowReliability | null>(null);
  const [integHealth, setIntegHealth] = useState<IntegrationHealth | null>(null);
  const [costs, setCosts] = useState<CostReport | null>(null);
  const [traces, setTraces] = useState<TraceItem[]>([]);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  // Trace filters
  const [traceQ, setTraceQ] = useState("");
  const [traceType, setTraceType] = useState("all");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ov, ag, ev, wf, ih, co, tr, al] = await Promise.all([
        apiRequest<OverviewData>("/observability/overview"),
        apiRequest<{ agents: AgentProfile[] }>("/observability/agents"),
        apiRequest<{ runs: EvalRun[] }>("/observability/evaluations"),
        apiRequest<WorkflowReliability>("/observability/workflows"),
        apiRequest<IntegrationHealth>("/observability/integrations"),
        apiRequest<CostReport>("/observability/costs"),
        apiRequest<{ traces: TraceItem[] }>(
          `/observability/traces?span_type=${encodeURIComponent(traceType)}&q=${encodeURIComponent(traceQ)}`
        ),
        apiRequest<{ alerts: AlertItem[] }>("/observability/alerts"),
      ]);
      setOverview(ov);
      setAgents(ag.agents);
      setEvalRuns(ev.runs);
      setWfRel(wf);
      setIntegHealth(ih);
      setCosts(co);
      setTraces(tr.traces);
      setAlerts(al.alerts);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load observability telemetry");
    } finally {
      setLoading(false);
    }
  }, [traceQ, traceType]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRunEvaluation = async () => {
    setRunningEval(true);
    setBanner(null);
    try {
      const res = await apiRequest<{ run_id: number; passed_cases: number; total_cases: number; avg_groundedness: number }>(
        "/observability/evaluations/run",
        { method: "POST" }
      );
      setBanner({
        type: "success",
        text: `Evaluation Run #${res.run_id} completed: ${res.passed_cases}/${res.total_cases} passed (Avg Groundedness ${(res.avg_groundedness * 100).toFixed(1)}%).`,
      });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Evaluation run failed" });
    } finally {
      setRunningEval(false);
    }
  };

  const handleAlertAction = async (id: number, action: "acknowledge" | "resolve") => {
    try {
      await apiRequest(`/observability/alerts/${id}/${action}`, {
        method: "POST",
        body: action === "resolve" ? JSON.stringify({ notes: "Resolved from Observability Alerts Centre" }) : undefined,
      });
      setBanner({ type: "success", text: `Alert #${id} ${action}d.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : `Failed to ${action} alert` });
    }
  };

  if (loading && !overview) return <LoadingState label="Loading Enterprise Observability & AI Evaluation..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-700 mb-2">
            <Activity className="h-3.5 w-3.5" /> Phase 8 · AI Evaluation, Observability & Reliability
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Observability & Reliability Centre</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Live OpenTelemetry correlation, Prometheus metrics, Langfuse-ready AI tracing, RAG evaluation benchmarks, and incident alerting.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh Telemetry
          </Button>
          <Button onClick={handleRunEvaluation} disabled={runningEval}>
            <Play className="h-4 w-4 mr-1.5" /> {runningEval ? "Running Benchmark..." : "Run RAG Evaluation"}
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

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { key: "overview", label: "System Overview" },
          { key: "ai", label: `AI & Cost (${agents.length} Agents)` },
          { key: "rag", label: `RAG Evaluations (${evalRuns.length})` },
          { key: "workflows", label: "Workflow & Integration Health" },
          { key: "traces", label: `Trace Explorer (${traces.length})` },
          { key: "alerts", label: `Alerts Centre (${alerts.filter((a) => a.status !== "resolved").length})` },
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

      {/* A. SYSTEM OVERVIEW */}
      {tab === "overview" && overview && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
            {[
              { label: "System Health", value: overview.system_health.toUpperCase(), icon: ShieldCheck, accent: "text-emerald-600 bg-emerald-50" },
              { label: "Availability", value: `${overview.availability_pct}%`, icon: CheckCircle2, accent: "text-blue-600 bg-blue-50" },
              { label: "API Requests", value: overview.api_metrics.total_api_requests, icon: Activity, accent: "text-indigo-600 bg-indigo-50" },
              { label: "Avg API Latency", value: `${overview.api_metrics.avg_api_latency_ms} ms`, icon: Terminal, accent: "text-sky-600 bg-sky-50" },
              { label: "Error Rate", value: `${overview.api_metrics.error_rate_pct}%`, icon: AlertTriangle, accent: "text-amber-600 bg-amber-50" },
              { label: "Active Incidents", value: overview.active_incidents, icon: Bell, accent: "text-rose-600 bg-rose-50" },
            ].map((kpi) => {
              const Icon = kpi.icon;
              return (
                <div key={kpi.label} className="rounded-2xl bg-white border border-slate-200/80 p-4 shadow-sm">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold text-slate-500">{kpi.label}</span>
                    <div className={`p-1.5 rounded-lg ${kpi.accent}`}>
                      <Icon className="h-4 w-4" />
                    </div>
                  </div>
                  <div className="text-xl font-extrabold text-slate-900">{kpi.value}</div>
                </div>
              );
            })}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-2">
              <h3 className="font-bold text-slate-900 text-sm">Observability Stack Status</h3>
              <div className="text-xs text-slate-600 space-y-1.5">
                <div>Database Connectivity: <strong className="text-emerald-700">{overview.database_healthy ? "Healthy" : "Degraded"}</strong></div>
                <div>Langfuse Bridge Mode: <strong className="text-indigo-700">{overview.langfuse.mode}</strong> ({overview.langfuse.configured ? "Cloud/Self-Hosted Live" : "Local Trace Store"})</div>
                <div>Prometheus Scrape Endpoint: <code className="bg-slate-100 px-1.5 py-0.5 rounded">/metrics</code></div>
                <div>Correlated Traces Recorded: <strong>{overview.total_traces}</strong></div>
              </div>
            </div>
            {costs && (
              <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-2">
                <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                  <DollarSign className="h-4 w-4 text-emerald-600" /> AI Cost & Budget Guardrail
                </h3>
                <div className="text-xs text-slate-600 space-y-1.5">
                  <div>Estimated Spend: <strong>${costs.estimated_cost_usd.toFixed(6)}</strong> / ${costs.monthly_budget_usd} monthly budget</div>
                  <div>Tokens Tracked: <strong>{costs.total_tokens.toLocaleString()}</strong> ({costs.input_tokens.toLocaleString()} in / {costs.output_tokens.toLocaleString()} out)</div>
                  <div>Budget Status: <Badge variant={statusVariant(costs.budget_status)}>{costs.budget_status}</Badge></div>
                  <div className="text-[11px] text-slate-400">{costs.billing_disclaimer}</div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* B. AI AGENT PERFORMANCE & COST */}
      {tab === "ai" && (
        <div className="space-y-4">
          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Agent</th>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">Executions</th>
                  <th className="px-4 py-3">Success Rate</th>
                  <th className="px-4 py-3">Avg Latency</th>
                  <th className="px-4 py-3">Avg Tokens</th>
                  <th className="px-4 py-3">Tool Calls (OK/Fail)</th>
                  <th className="px-4 py-3">Escalation Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {agents.map((a) => (
                  <tr key={a.agent_id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold text-slate-900 flex items-center gap-2">
                      <Cpu className="h-4 w-4 text-indigo-600" /> {a.name}
                    </td>
                    <td className="px-4 py-3 text-xs font-mono text-slate-600">{a.model}</td>
                    <td className="px-4 py-3 text-xs">{a.total_executions}</td>
                    <td className="px-4 py-3 text-xs font-semibold text-emerald-700">{a.success_rate_pct}%</td>
                    <td className="px-4 py-3 text-xs">{a.avg_latency_ms} ms</td>
                    <td className="px-4 py-3 text-xs">{a.avg_tokens}</td>
                    <td className="px-4 py-3 text-xs">{a.tool_calls_succeeded} / {a.tool_calls_failed}</td>
                    <td className="px-4 py-3 text-xs">{a.human_escalation_rate_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* C. RAG EVALUATIONS */}
      {tab === "rag" && (
        <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Run #</th>
                <th className="px-4 py-3">Passed</th>
                <th className="px-4 py-3">Context Precision</th>
                <th className="px-4 py-3">Context Recall</th>
                <th className="px-4 py-3">Citation Accuracy</th>
                <th className="px-4 py-3">Groundedness</th>
                <th className="px-4 py-3">Avg Latency</th>
                <th className="px-4 py-3">Run Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {evalRuns.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold">#{r.id}</td>
                  <td className="px-4 py-3 text-xs font-bold text-emerald-700">{r.passed_cases} / {r.total_cases}</td>
                  <td className="px-4 py-3 text-xs">{(r.avg_context_precision * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 text-xs">{(r.avg_context_recall * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 text-xs">{(r.avg_citation_accuracy * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 text-xs font-semibold text-blue-700">{(r.avg_groundedness * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 text-xs">{r.avg_latency_ms} ms</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{r.created_at ? formatDateTime(r.created_at) : "-"}</td>
                </tr>
              ))}
              {evalRuns.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-xs text-slate-500">
                    <FlaskConical className="h-5 w-5 mx-auto mb-1 text-slate-400" />
                    No evaluation runs yet. Click &ldquo;Run RAG Evaluation&rdquo; to execute the live benchmark suite.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* D & E. WORKFLOW & INTEGRATION HEALTH */}
      {tab === "workflows" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {wfRel && (
            <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <GitBranch className="h-4 w-4 text-blue-600" /> Workflow Engine Reliability
              </h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-slate-50 p-3">Total Runs: <strong>{wfRel.total_executions}</strong></div>
                <div className="rounded-xl bg-emerald-50 p-3">Success Rate: <strong>{wfRel.success_rate_pct}%</strong></div>
                <div className="rounded-xl bg-rose-50 p-3">Failed / Timeouts: <strong>{wfRel.failed} / {wfRel.timeouts}</strong></div>
                <div className="rounded-xl bg-indigo-50 p-3">Avg Duration: <strong>{wfRel.avg_duration_ms} ms</strong></div>
              </div>
            </div>
          )}
          {integHealth && (
            <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="font-bold text-slate-900 flex items-center gap-2">
                <Plug className="h-4 w-4 text-indigo-600" /> Enterprise Integration Health
              </h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-slate-50 p-3">Connectors: <strong>{integHealth.total_integrations}</strong></div>
                <div className="rounded-xl bg-emerald-50 p-3">Connected: <strong>{integHealth.connected}</strong></div>
                <div className="rounded-xl bg-rose-50 p-3">Failure Rate: <strong>{integHealth.failure_rate_pct}%</strong></div>
                <div className="rounded-xl bg-sky-50 p-3">Avg Latency: <strong>{integHealth.avg_external_latency_ms} ms</strong></div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* F. TRACE EXPLORER */}
      {tab === "traces" && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <Input value={traceQ} onChange={(e) => setTraceQ(e.target.value)} placeholder="Search trace ID or name..." className="pl-9 w-64" />
            </div>
            <Select value={traceType} onChange={(e) => setTraceType(e.target.value)} className="w-40">
              <option value="all">All Spans</option>
              <option value="llm">LLM</option>
              <option value="langgraph">LangGraph</option>
              <option value="rag">RAG</option>
              <option value="workflow">Workflow</option>
              <option value="integration">Integration</option>
            </Select>
          </div>
          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Trace ID</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Span Name</th>
                  <th className="px-4 py-3">Model / Agent</th>
                  <th className="px-4 py-3">Tokens</th>
                  <th className="px-4 py-3">Duration</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {traces.map((t) => (
                  <tr key={t.id}>
                    <td className="px-4 py-3 font-mono text-xs text-blue-700">{t.trace_id}</td>
                    <td className="px-4 py-3 text-xs uppercase font-semibold">{t.span_type}</td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-900">{t.name}</td>
                    <td className="px-4 py-3 text-xs font-mono text-slate-600">{t.model_name || t.agent_slug || "-"}</td>
                    <td className="px-4 py-3 text-xs">{t.input_tokens + t.output_tokens}</td>
                    <td className="px-4 py-3 text-xs">{t.duration_ms} ms</td>
                    <td className="px-4 py-3"><Badge variant={t.status === "ok" ? "success" : "danger"}>{t.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* G. ALERTS CENTRE */}
      {tab === "alerts" && (
        <div className="space-y-3">
          {alerts.map((a) => (
            <div key={a.id} className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={a.severity === "critical" || a.severity === "high" ? "danger" : "warning"}>{a.severity}</Badge>
                  <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
                  <span className="font-bold text-slate-900 text-sm">{a.title}</span>
                  <span className="text-xs bg-slate-100 px-2 py-0.5 rounded">Occurrences: {a.occurrence_count}</span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{a.message}</p>
                <div className="text-[11px] text-slate-400 mt-1">
                  Category: {a.category} · Service: {a.service} {a.trace_id ? `· Trace: ${a.trace_id}` : ""}
                </div>
              </div>
              {a.status !== "resolved" && (
                <div className="flex gap-2">
                  {a.status === "open" && (
                    <Button size="sm" variant="outline" onClick={() => handleAlertAction(a.id, "acknowledge")}>
                      Acknowledge
                    </Button>
                  )}
                  <Button size="sm" onClick={() => handleAlertAction(a.id, "resolve")}>
                    Resolve
                  </Button>
                </div>
              )}
            </div>
          ))}
          {alerts.length === 0 && (
            <div className="rounded-2xl bg-white border border-slate-200 p-10 text-center text-sm text-slate-500">
              No active application or AI alerts.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
