"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Cpu,
  Pause,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Terminal,
  Wrench,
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
  model: string;
  total_executions: number;
  success_rate: number;
  avg_latency_ms: number;
  capabilities: string[];
  last_run_at?: string | null;
}

interface AgentExecution {
  id: number;
  agent_id: number;
  agent_name: string;
  trigger_input: string;
  output_summary: string;
  steps_trace: Array<{ node: string; status: string; detail: string }>;
  status: string;
  latency_ms: number;
  triggered_by: string;
  created_at: string;
}

interface AgentMetrics {
  total_agents: number;
  active_agents: number;
  total_executions: number;
  avg_success_rate: number;
  avg_latency_ms: number;
  registered_tools: number;
}

interface OrchestrationResult {
  execution_id: number | null;
  goal: string;
  status: string;
  selected_agents: string[];
  tool_calls: Array<{ agent: string; tool: string; result: Record<string, unknown> }>;
  steps_trace: Array<{ node: string; status: string; detail: string }>;
  requires_approval: boolean;
  approval_id?: number | null;
  final_output: string;
  latency_ms: number;
}

const SAMPLE_GOALS = [
  "Triage critical HVAC maintenance tickets, verify 4-hour SLA policy, and route $4,850 repair for approval",
  "Check CRM and ERP integration health and compile an executive portfolio KPI report",
  "Search commercial lease renewal policy and summarize active workflow approval gates",
];

export default function AgentsPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("agents.manage");

  const [agents, setAgents] = useState<AgentItem[]>([]);
  const [executions, setExecutions] = useState<AgentExecution[]>([]);
  const [metrics, setMetrics] = useState<AgentMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [goal, setGoal] = useState("");
  const [orchestrating, setOrchestrating] = useState(false);
  const [orchResult, setOrchResult] = useState<OrchestrationResult | null>(null);

  const [runTarget, setRunTarget] = useState<AgentItem | null>(null);
  const [taskInput, setTaskInput] = useState("");
  const [running, setRunning] = useState(false);
  const [selectedTrace, setSelectedTrace] = useState<AgentExecution | null>(null);

  const loadAgents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [aRes, mRes] = await Promise.all([
        apiRequest<{ agents: AgentItem[]; executions: AgentExecution[] }>("/agents"),
        apiRequest<AgentMetrics>("/agents/metrics"),
      ]);
      setAgents(aRes.agents);
      setExecutions(aRes.executions);
      setMetrics(mRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load AI agents");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAgents();
  }, [loadAgents]);

  const handleOrchestrate = async (e?: React.FormEvent, overrideGoal?: string) => {
    if (e) e.preventDefault();
    const targetGoal = (overrideGoal ?? goal).trim();
    if (targetGoal.length < 3 || orchestrating) return;
    setOrchestrating(true);
    setGoal(targetGoal);
    try {
      const res = await apiRequest<OrchestrationResult>("/agents/orchestrate", {
        method: "POST",
        body: JSON.stringify({ goal: targetGoal }),
      });
      setOrchResult(res);
      loadAgents();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Orchestration failed");
    } finally {
      setOrchestrating(false);
    }
  };

  const toggleStatus = async (agent: AgentItem) => {
    const nextStatus = agent.status === "active" ? "paused" : "active";
    try {
      await apiRequest(`/agents/${agent.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      loadAgents();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Status update failed");
    }
  };

  const handleRunAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!runTarget || taskInput.trim().length < 3) return;
    setRunning(true);
    try {
      const res = await apiRequest<{ execution: AgentExecution }>(`/agents/${runTarget.id}/execute`, {
        method: "POST",
        body: JSON.stringify({ task_input: taskInput.trim() }),
      });
      setRunTarget(null);
      setTaskInput("");
      setSelectedTrace(res.execution);
      loadAgents();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingState label="Loading enterprise AI agent fleet..." />;
  if (error) return <ErrorState message={error} onRetry={loadAgents} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            AI Agent Management & Orchestration
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Coordinate multi-agent LangGraph workflows, live tenant-scoped tool calls, and HITL approval gates.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={loadAgents}>
          <RefreshCw className="h-4 w-4" />
          Refresh Fleet
        </Button>
      </div>

      {/* Observability KPI Strip */}
      {metrics && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <StatCard title="Active Agents" value={`${metrics.active_agents} / ${metrics.total_agents}`} subtitle="Specialist LangGraph fleet" icon={Cpu} accent="blue" />
          <StatCard title="Total Executions" value={metrics.total_executions.toLocaleString()} subtitle={`${metrics.avg_success_rate}% avg success rate`} icon={Activity} accent="emerald" />
          <StatCard title="Avg Latency" value={`${metrics.avg_latency_ms}ms`} subtitle="End-to-end graph execution" icon={Sparkles} accent="indigo" />
          <StatCard title="Registered Tools" value={metrics.registered_tools} subtitle="Tenant-scoped live DB tools" icon={Wrench} accent="amber" />
        </div>
      )}

      {/* Phase 5 Multi-Agent Supervisor Orchestrator Console */}
      {canManage && (
        <div className="surface-card rounded-2xl bg-gradient-to-br from-blue-50/80 via-white to-indigo-50/70 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-blue-600" />
              <h2 className="text-base font-extrabold text-slate-900">
                Multi-Agent Supervisor Orchestrator
              </h2>
            </div>
            <Badge variant="indigo">Supervisor → Specialist Agents → Live Tools → HITL Gate</Badge>
          </div>

          <form onSubmit={handleOrchestrate} className="flex flex-col sm:flex-row gap-3">
            <Input
              className="bg-white flex-1"
              placeholder="Enter a cross-functional enterprise directive (e.g., triage critical tickets, verify SLA policy, route $4,850 for approval)..."
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              disabled={orchestrating}
            />
            <Button type="submit" disabled={orchestrating || goal.trim().length < 3}>
              <Terminal className="h-4 w-4" />
              {orchestrating ? "Orchestrating..." : "Orchestrate Agents"}
            </Button>
          </form>

          <div className="flex flex-wrap gap-2">
            {SAMPLE_GOALS.map((sg) => (
              <button
                key={sg}
                type="button"
                onClick={() => handleOrchestrate(undefined, sg)}
                className="rounded-lg border border-blue-200/80 bg-white px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50 transition-colors cursor-pointer text-left"
              >
                {sg}
              </button>
            ))}
          </div>

          {orchResult && (
            <div className="rounded-2xl border border-blue-200 bg-white p-5 space-y-4 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={statusVariant(orchResult.status)}>{orchResult.status.replace("_", " ")}</Badge>
                  <span className="text-xs font-semibold text-slate-500">
                    {orchResult.selected_agents.length} agent(s) • {orchResult.tool_calls.length} tool call(s) • {orchResult.latency_ms}ms
                  </span>
                </div>
                {orchResult.requires_approval && orchResult.approval_id && (
                  <Link
                    href="/approvals"
                    className="inline-flex items-center gap-1 rounded-lg bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-bold text-amber-800 hover:bg-amber-100"
                  >
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Approval #{orchResult.approval_id} Created
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                )}
              </div>

              <p className="text-sm text-slate-800 leading-relaxed font-medium">
                {orchResult.final_output}
              </p>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {orchResult.steps_trace.map((st, idx) => (
                  <div key={idx} className="flex items-start gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold text-slate-900">{st.node}</p>
                      <p className="text-slate-600 mt-0.5">{st.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5 Enterprise Agents Grid */}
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
                    <p className="text-xs font-medium text-slate-500">{a.model}</p>
                  </div>
                </div>
                <Badge variant={statusVariant(a.status)}>{a.status}</Badge>
              </div>

              <p className="mt-3.5 text-sm text-slate-600 leading-relaxed">{a.description}</p>

              <div className="mt-4 flex flex-wrap gap-1.5">
                {a.capabilities.map((cap) => (
                  <Badge key={cap} variant="neutral">{cap}</Badge>
                ))}
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center border border-slate-100">
                <div>
                  <p className="text-[10px] font-semibold uppercase text-slate-400">Runs</p>
                  <p className="text-sm font-extrabold text-slate-900">{a.total_executions.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold uppercase text-slate-400">Success</p>
                  <p className="text-sm font-extrabold text-emerald-600">{a.success_rate}%</p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold uppercase text-slate-400">Latency</p>
                  <p className="text-sm font-extrabold text-blue-600">{a.avg_latency_ms}ms</p>
                </div>
              </div>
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
                    setRunTarget(a);
                    setTaskInput("");
                  }}
                >
                  <Terminal className="h-3.5 w-3.5" />
                  Run Agent
                </Button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Execution History Table */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="text-lg font-bold text-slate-900">Agent & Orchestrator Execution History</h2>
          <p className="text-xs text-slate-500">Click any run to inspect its LangGraph node execution trace.</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-5 py-3">Agent / Supervisor</th>
                <th className="px-5 py-3">Directive</th>
                <th className="px-5 py-3">Output Summary</th>
                <th className="px-5 py-3">Latency</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {executions.map((ex) => (
                <tr key={ex.id} className="hover:bg-slate-50/60">
                  <td className="px-5 py-3.5 font-bold text-slate-900 whitespace-nowrap">
                    {ex.agent_name}
                    <p className="text-[11px] font-normal text-slate-400">{formatDateTime(ex.created_at)}</p>
                  </td>
                  <td className="px-5 py-3.5 text-slate-700 max-w-xs truncate">{ex.trigger_input}</td>
                  <td className="px-5 py-3.5 text-slate-600 max-w-sm truncate">{ex.output_summary}</td>
                  <td className="px-5 py-3.5 font-semibold text-slate-700">{ex.latency_ms}ms</td>
                  <td className="px-5 py-3.5"><Badge variant={statusVariant(ex.status)}>{ex.status}</Badge></td>
                  <td className="px-5 py-3.5 text-right">
                    <Button variant="outline" size="sm" onClick={() => setSelectedTrace(ex)}>View Trace</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Run Single Agent Dialog */}
      <Dialog
        open={Boolean(runTarget)}
        onClose={() => setRunTarget(null)}
        title={`Execute ${runTarget?.name || ""}`}
        description="Provide an operational directive to run through the agent's live tool-calling graph."
      >
        <form onSubmit={handleRunAgent} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">Task Directive *</label>
            <Textarea
              placeholder="e.g., Audit all critical HVAC tickets against 4-hour SLA policy..."
              value={taskInput}
              onChange={(e) => setTaskInput(e.target.value)}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRunTarget(null)}>Cancel</Button>
            <Button type="submit" disabled={running || taskInput.trim().length < 3}>
              {running ? "Executing..." : "Run Agent Now"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Trace Inspector Dialog */}
      <Dialog
        open={Boolean(selectedTrace)}
        onClose={() => setSelectedTrace(null)}
        title={selectedTrace?.agent_name || "Execution Trace"}
        description={selectedTrace ? `Triggered by ${selectedTrace.triggered_by} • ${selectedTrace.latency_ms}ms` : ""}
      >
        {selectedTrace && (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-50 p-4 border border-slate-100">
              <p className="text-xs font-bold uppercase text-slate-400">Directive</p>
              <p className="mt-1 text-sm font-medium text-slate-800">{selectedTrace.trigger_input}</p>
            </div>
            <div className="rounded-xl bg-blue-50/60 p-4 border border-blue-100">
              <p className="text-xs font-bold uppercase text-blue-600">Agent Output</p>
              <p className="mt-1 text-sm text-slate-800 leading-relaxed">{selectedTrace.output_summary}</p>
            </div>
            <div>
              <p className="text-xs font-bold uppercase text-slate-400 mb-2">Execution Nodes</p>
              <div className="space-y-2">
                {selectedTrace.steps_trace.map((st, idx) => (
                  <div key={idx} className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 p-3 text-xs">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold text-slate-900">{st.node}</p>
                      <p className="text-slate-600 mt-0.5">{st.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
