"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Cpu,
  Pause,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Terminal,
  Zap,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState, StatCard } from "@/components/common/states";

interface AgentItem {
  id: number;
  slug: string;
  name: string;
  agent_type: string;
  description: string;
  status: string;
  provider: string;
  model: string;
  responsibilities: string[];
  required_permissions: string[];
  total_executions: number;
  success_rate: number;
  avg_latency_ms: number;
  capabilities: string[];
}

interface ExecutionItem {
  id: number;
  agent_name: string;
  selected_agent_slug: string;
  request_category: string;
  trigger_input: string;
  output_summary: string;
  status: string;
  error_message: string;
  latency_ms: number;
  total_tokens: number;
  triggered_by: string;
  created_at: string;
}

interface UsageData {
  summary: {
    total_agents: number;
    active_agents: number;
    total_executions: number;
    successful_executions: number;
    failed_executions: number;
    success_rate: number;
    avg_latency_ms: number;
    total_tokens: number;
    estimated_cost_usd: number;
  };
  by_category: Array<{ category: string; count: number }>;
  by_agent: Array<{ agent: string; runs: number; tokens: number; failures: number }>;
}

interface HealthData {
  status: string;
  langgraph_engine: string;
  llm_providers: { active_provider: string; active_model: string };
}

interface ChatResult {
  execution_id: number | null;
  thread_id: string;
  selected_agent: string;
  handoff_agent?: string | null;
  request_category: string;
  status: string;
  response: string;
  citations: Array<{ title: string; source_location: string; score: number }>;
  tool_calls: Array<{ tool: string; status: string; permission_checked: string }>;
  steps: Array<{ step_order: number; node_name: string; status: string; detail: string; duration_ms: number }>;
  usage: { provider: string; model: string; total_tokens: number };
  latency_ms: number;
}

interface StepDetail {
  id: number;
  step_order: number;
  node_name: string;
  agent_slug: string;
  status: string;
  output_summary: string;
  duration_ms: number;
}

const SAMPLE_PROMPTS = [
  "Chiller plant #2 is leaking water and overheating at One Hudson Financial Tower — triage urgency and prepare a ticket draft",
  "What is our commercial lease renewal notice period according to policy documents?",
  "Generate an executive portfolio KPI report with occupancy and monthly recurring revenue",
  "Check which CRM, ERP, and BMS integrations are currently connected or unavailable",
];

export default function AgentsPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("agents.manage");

  const [agents, setAgents] = useState<AgentItem[]>([]);
  const [executions, setExecutions] = useState<ExecutionItem[]>([]);
  const [usage, setUsage] = useState<UsageData | null>(null);
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [chatInput, setChatInput] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [chatting, setChatting] = useState(false);
  const [chatResult, setChatResult] = useState<ChatResult | null>(null);

  const [testTarget, setTestTarget] = useState<AgentItem | null>(null);
  const [testPrompt, setTestPrompt] = useState("");
  const [testing, setTesting] = useState(false);

  const [inspectExec, setInspectExec] = useState<ExecutionItem | null>(null);
  const [inspectSteps, setInspectSteps] = useState<StepDetail[]>([]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [aRes, eRes, uRes, hRes] = await Promise.all([
        apiRequest<{ agents: AgentItem[] }>("/agents"),
        apiRequest<{ items: ExecutionItem[] }>("/agents/executions?limit=20"),
        apiRequest<UsageData>("/agents/usage"),
        apiRequest<HealthData>("/agents/health"),
      ]);
      setAgents(aRes.agents);
      setExecutions(eRes.items);
      setUsage(uRes);
      setHealth(hRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load AI Agent Management");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleAgentChat = async (e?: React.FormEvent, overrideMsg?: string) => {
    if (e) e.preventDefault();
    const msg = (overrideMsg ?? chatInput).trim();
    if (!msg || chatting) return;
    setChatting(true);
    setChatInput(msg);
    try {
      const res = await apiRequest<ChatResult>("/agents/chat", {
        method: "POST",
        body: JSON.stringify({ message: msg, thread_id: threadId }),
      });
      setChatResult(res);
      setThreadId(res.thread_id);
      loadAll();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Agent chat failed");
    } finally {
      setChatting(false);
    }
  };

  const handleInspectSteps = async (ex: ExecutionItem) => {
    setInspectExec(ex);
    try {
      const res = await apiRequest<{ steps: StepDetail[] }>(`/agents/executions/${ex.id}/steps`);
      setInspectSteps(res.steps);
    } catch {
      setInspectSteps([]);
    }
  };

  const toggleStatus = async (agent: AgentItem) => {
    const nextStatus = agent.status === "active" ? "paused" : "active";
    await apiRequest(`/agents/${agent.id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    loadAll();
  };

  const handleTestAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testTarget || testPrompt.trim().length < 3) return;
    setTesting(true);
    try {
      const res = await apiRequest<ChatResult>(`/agents/${testTarget.id}/test`, {
        method: "POST",
        body: JSON.stringify({ prompt: testPrompt.trim() }),
      });
      setTestTarget(null);
      setTestPrompt("");
      setChatResult(res);
      loadAll();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Test execution failed");
    } finally {
      setTesting(false);
    }
  };

  if (loading) return <LoadingState label="Loading LangGraph Multi-Agent Fleet..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            AI Agent Management & LangGraph Monitor
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Controlled multi-agent StateGraph routing, read-only RBAC tools, persistent checkpoints, and live token analytics.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {health && (
            <Badge variant={health.status === "healthy" ? "success" : "warning"}>
              <ShieldCheck className="h-3.5 w-3.5" />
              {health.langgraph_engine} • {health.llm_providers.active_provider}
            </Badge>
          )}
          <Button variant="outline" size="sm" onClick={loadAll}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
        </div>
      </div>

      {/* A. Agent Dashboard KPIs */}
      {usage && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
          <StatCard title="Active Agents" value={`${usage.summary.active_agents} / ${usage.summary.total_agents}`} subtitle="Specialist LangGraph nodes" icon={Cpu} accent="blue" />
          <StatCard title="Executions" value={usage.summary.total_executions} subtitle={`${usage.summary.successful_executions} succeeded`} icon={Activity} accent="emerald" />
          <StatCard title="Failed Runs" value={usage.summary.failed_executions} subtitle={`${usage.summary.success_rate}% success rate`} icon={AlertCircle} accent="rose" />
          <StatCard title="Token Usage" value={usage.summary.total_tokens.toLocaleString()} subtitle={`Est. $${usage.summary.estimated_cost_usd.toFixed(4)}`} icon={Zap} accent="indigo" />
          <StatCard title="Avg Latency" value={`${usage.summary.avg_latency_ms}ms`} subtitle="Supervisor → Validation" icon={Sparkles} accent="amber" />
        </div>
      )}

      {/* D. Live LangGraph Supervisor Routing Console */}
      <div className="surface-card rounded-2xl bg-gradient-to-br from-blue-50/80 via-white to-indigo-50/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-blue-600" />
            <h2 className="text-base font-extrabold text-slate-900">
              LangGraph Multi-Agent Router Console
            </h2>
          </div>
          <Badge variant="indigo">Read-Only / Draft-Only Safety • RBAC Enforced</Badge>
        </div>

        <form onSubmit={handleAgentChat} className="flex flex-col sm:flex-row gap-3">
          <Input
            className="bg-white flex-1"
            placeholder="Ask a support, policy, maintenance triage, reporting, or integration question..."
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            disabled={chatting}
          />
          <Button type="submit" disabled={chatting || !chatInput.trim()}>
            <Terminal className="h-4 w-4" />
            {chatting ? "Routing..." : "Route via LangGraph"}
          </Button>
        </form>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((sp) => (
            <button
              key={sp}
              type="button"
              onClick={() => handleAgentChat(undefined, sp)}
              className="rounded-lg border border-blue-200/80 bg-white px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50 transition-colors cursor-pointer text-left"
            >
              {sp}
            </button>
          ))}
        </div>

        {chatResult && (
          <div className="rounded-2xl border border-blue-200 bg-white p-5 space-y-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={statusVariant(chatResult.status)}>{chatResult.status}</Badge>
                <Badge variant="indigo">Routed: {chatResult.selected_agent}</Badge>
                {chatResult.handoff_agent && (
                  <Badge variant="warning">Handoff → {chatResult.handoff_agent}</Badge>
                )}
                <span className="text-xs font-semibold text-slate-500">
                  {chatResult.latency_ms}ms • {chatResult.usage.total_tokens} tokens • {chatResult.tool_calls.length} tool(s)
                </span>
              </div>
              <span className="text-[11px] font-mono text-slate-400">Thread: {chatResult.thread_id}</span>
            </div>

            <div className="whitespace-pre-line text-sm text-slate-800 leading-relaxed">
              {chatResult.response}
            </div>

            {chatResult.steps.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {chatResult.steps.map((st) => (
                  <div key={st.step_order} className="flex items-start gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold text-slate-900">
                        {st.step_order}. {st.node_name} ({st.duration_ms}ms)
                      </p>
                      <p className="text-slate-600 mt-0.5">{st.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* B. Agent Management Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {agents.map((a) => (
          <div key={a.id} className="surface-card rounded-2xl bg-white p-6 flex flex-col justify-between">
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-50 to-indigo-50 text-blue-600 border border-blue-100">
                    <Cpu className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-slate-900">{a.name}</h3>
                    <p className="text-xs font-medium text-slate-500">
                      {a.provider} • {a.model}
                    </p>
                  </div>
                </div>
                <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
              </div>

              <p className="mt-3 text-sm text-slate-600 leading-relaxed">{a.description}</p>

              {a.responsibilities && a.responsibilities.length > 0 && (
                <ul className="mt-3 space-y-1 text-xs text-slate-600 list-disc pl-4">
                  {a.responsibilities.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              )}

              {a.required_permissions && a.required_permissions.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1">
                  {a.required_permissions.map((perm) => (
                    <Badge key={perm} variant="default" className="text-[10px]">
                      {perm}
                    </Badge>
                  ))}
                </div>
              )}
            </div>

            {canManage && (
              <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
                <Button variant="outline" size="sm" onClick={() => toggleStatus(a)}>
                  {a.status === "active" ? (
                    <><Pause className="h-3.5 w-3.5" /> Pause</>
                  ) : (
                    <><Play className="h-3.5 w-3.5" /> Resume</>
                  )}
                </Button>
                <Button
                  size="sm"
                  disabled={a.status !== "active"}
                  onClick={() => {
                    setTestTarget(a);
                    setTestPrompt("");
                  }}
                >
                  <Terminal className="h-3.5 w-3.5" />
                  Test Agent
                </Button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* E. Agent Analytics Summary */}
      {usage && usage.by_category.length > 0 && (
        <div className="surface-card rounded-2xl bg-white p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3">
            Live Request Category Distribution
          </h2>
          <div className="flex flex-wrap gap-2.5">
            {usage.by_category.map((c) => (
              <div key={c.category} className="rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-2 text-xs">
                <span className="font-bold text-slate-800 capitalize">{c.category.replace("_", " ")}</span>
                <span className="ml-2 font-extrabold text-blue-600">{c.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* C. Execution Monitor */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="text-lg font-bold text-slate-900">Execution Monitor</h2>
          <p className="text-xs text-slate-500">
            Live LangGraph executions persisted with normalized steps, tool calls, and checkpoints.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-5 py-3">Exec ID / Agent</th>
                <th className="px-5 py-3">User Request</th>
                <th className="px-5 py-3">Duration / Tokens</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Steps</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {executions.map((ex) => (
                <tr key={ex.id} className="hover:bg-slate-50/60">
                  <td className="px-5 py-3.5 whitespace-nowrap">
                    <p className="font-bold text-slate-900">#{ex.id} • {ex.agent_name}</p>
                    <p className="text-[11px] text-slate-400">{formatDateTime(ex.created_at)}</p>
                  </td>
                  <td className="px-5 py-3.5 text-slate-700 max-w-sm truncate">
                    {ex.trigger_input}
                    {ex.error_message && (
                      <p className="text-xs text-rose-600 truncate mt-0.5">{ex.error_message}</p>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-xs font-semibold text-slate-700">
                    {ex.latency_ms}ms • {ex.total_tokens} tok
                  </td>
                  <td className="px-5 py-3.5">
                    <Badge variant={statusVariant(ex.status)}>{ex.status}</Badge>
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    <Button variant="outline" size="sm" onClick={() => handleInspectSteps(ex)}>
                      Inspect Steps
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Test Specific Agent Modal */}
      <Dialog
        open={Boolean(testTarget)}
        onClose={() => setTestTarget(null)}
        title={`Test ${testTarget?.name || ""}`}
        description="Executes this specialist agent directly through LangGraph with RBAC tool validation."
      >
        <form onSubmit={handleTestAgent} className="space-y-4">
          <Textarea
            placeholder="Enter a test prompt for this specialist agent..."
            value={testPrompt}
            onChange={(e) => setTestPrompt(e.target.value)}
            required
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setTestTarget(null)}>Cancel</Button>
            <Button type="submit" disabled={testing || testPrompt.trim().length < 3}>
              {testing ? "Testing..." : "Run Test"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Step Inspector Modal */}
      <Dialog
        open={Boolean(inspectExec)}
        onClose={() => setInspectExec(null)}
        title={inspectExec ? `Execution #${inspectExec.id} — ${inspectExec.agent_name}` : "Execution Steps"}
        description={inspectExec ? `${inspectExec.latency_ms}ms • ${inspectExec.total_tokens} tokens • Status: ${inspectExec.status}` : ""}
      >
        {inspectExec && (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-100 text-xs">
              <p className="font-bold text-slate-500 uppercase">User Request</p>
              <p className="mt-1 text-slate-800">{inspectExec.trigger_input}</p>
            </div>
            <div className="space-y-2">
              {inspectSteps.length === 0 ? (
                <p className="text-xs text-slate-500">No normalized step records for this execution.</p>
              ) : (
                inspectSteps.map((s) => (
                  <div key={s.id} className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 p-3 text-xs">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold text-slate-900">
                        {s.step_order}. {s.node_name} ({s.duration_ms}ms)
                      </p>
                      <p className="text-slate-600 mt-0.5">{s.output_summary}</p>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
