"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Building2,
  CheckCircle2,
  Cpu,
  RefreshCw,
  Sparkles,
  Users,
  Wrench,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "@/lib/api";
import { formatCurrency, formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, statusVariant } from "@/components/ui/badge";
import { DevDataNotice, ErrorState, LoadingState, StatCard } from "@/components/common/states";

interface DashboardData {
  kpis: {
    total_customers: number;
    active_customers: number;
    total_properties: number;
    avg_occupancy: number;
    monthly_revenue: number;
    active_maintenance: number;
    critical_maintenance: number;
    pending_approvals: number;
    approved_count: number;
    ai_tasks_total: number;
    ai_success_rate: number;
    indexed_documents: number;
    active_workflows: number;
  };
  charts: {
    performance_series: Array<{ month: string; revenue: number; ai_tasks: number; sla_rate: number }>;
    portfolio_by_type: Array<{ type: string; count: number; revenue: number }>;
    agent_performance: Array<{ name: string; executions: number; success_rate: number; latency_ms: number }>;
  };
  recent_activity: Array<{
    id: number;
    actor: string;
    action: string;
    resource: string;
    details: string;
    created_at: string;
  }>;
  recent_agent_executions: Array<{
    id: number;
    agent_name: string;
    status: string;
    latency_ms: number;
    output_summary: string;
    created_at: string;
  }>;
  dev_seed_active: boolean;
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<DashboardData>("/dashboard/overview");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load executive dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) return <LoadingState label="Loading live executive telemetry..." />;
  if (error || !data) return <ErrorState message={error || "No data returned"} onRetry={loadDashboard} />;

  const { kpis, charts, recent_activity, recent_agent_executions } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Executive Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Real-time portfolio operations, AI agent throughput, and governance status from FastAPI.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Button variant="outline" size="sm" onClick={loadDashboard}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Link href="/assistant">
            <Button size="sm">
              <Sparkles className="h-4 w-4" />
              Open AI Assistant
            </Button>
          </Link>
        </div>
      </div>

      <DevDataNotice visible={data.dev_seed_active} />

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <StatCard
          title="Total Customers"
          value={kpis.total_customers}
          subtitle={`${kpis.active_customers} active enterprise accounts`}
          icon={Users}
          accent="blue"
        />
        <StatCard
          title="Total Properties"
          value={kpis.total_properties}
          subtitle={`${kpis.avg_occupancy}% avg occupancy • ${formatCurrency(kpis.monthly_revenue)}/mo`}
          icon={Building2}
          accent="indigo"
        />
        <StatCard
          title="Active Maintenance"
          value={kpis.active_maintenance}
          subtitle={`${kpis.critical_maintenance} critical SLA priority`}
          icon={Wrench}
          accent="amber"
        />
        <StatCard
          title="Pending Approvals"
          value={kpis.pending_approvals}
          subtitle={`${kpis.approved_count} approved in audit log`}
          icon={CheckCircle2}
          accent="rose"
        />
        <StatCard
          title="AI Tasks Executed"
          value={kpis.ai_tasks_total.toLocaleString()}
          subtitle={`${kpis.ai_success_rate}% success • ${kpis.indexed_documents} RAG docs`}
          icon={Cpu}
          accent="emerald"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Portfolio Monthly Revenue by Property</CardTitle>
              <CardDescription>
                Live database-aggregated monthly recurring revenue across managed assets
              </CardDescription>
            </div>
            <Badge variant="default">Live API</Badge>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={charts.performance_series}>
                  <defs>
                    <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#2563eb" stopOpacity={0.22} />
                      <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.01} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="month" stroke="#64748b" fontSize={12} />
                  <YAxis
                    stroke="#64748b"
                    fontSize={12}
                    tickFormatter={(v) => `$${(v / 1_000_000).toFixed(1)}M`}
                  />
                  <Tooltip
                    formatter={(val: number) => [formatCurrency(val), "Monthly Revenue"]}
                    contentStyle={{
                      borderRadius: "12px",
                      border: "1px solid #e2e8f0",
                      boxShadow: "0 8px 24px rgba(15,23,42,0.08)",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="revenue"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    fill="url(#revGrad)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>AI Agent Executions</CardTitle>
            <CardDescription>Volume across all 5 enterprise agents</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.agent_performance} layout="vertical" margin={{ left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis type="number" stroke="#64748b" fontSize={11} />
                  <YAxis dataKey="name" type="category" width={92} stroke="#475569" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "12px",
                      border: "1px solid #e2e8f0",
                    }}
                  />
                  <Bar dataKey="executions" fill="#4f46e5" radius={[0, 6, 6, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Activity & AI Executions Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Platform Activities</CardTitle>
              <CardDescription>Audited operational actions across teams</CardDescription>
            </div>
            <Link
              href="/settings"
              className="text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
            >
              Audit Logs
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {recent_activity.map((act) => (
              <div
                key={act.id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/50 p-3.5"
              >
                <div className="flex items-start gap-3 min-w-0">
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                    <Activity className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">
                      {act.resource}
                    </p>
                    <p className="text-xs text-slate-600 mt-0.5">{act.details}</p>
                    <p className="text-[11px] text-slate-400 mt-1">
                      {act.actor} • {formatDateTime(act.created_at)}
                    </p>
                  </div>
                </div>
                <Badge variant="default" className="shrink-0">
                  {act.action}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent AI Agent Runs</CardTitle>
              <CardDescription>Latest LangGraph multi-agent executions</CardDescription>
            </div>
            <Link
              href="/agents"
              className="text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
            >
              Manage Agents
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {recent_agent_executions.map((ex) => (
              <div
                key={ex.id}
                className="rounded-xl border border-slate-100 bg-slate-50/50 p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-bold text-slate-900">{ex.agent_name}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-slate-400">
                      {ex.latency_ms}ms
                    </span>
                    <Badge variant={statusVariant(ex.status)}>{ex.status}</Badge>
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">
                  {ex.output_summary}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {formatDateTime(ex.created_at)}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
