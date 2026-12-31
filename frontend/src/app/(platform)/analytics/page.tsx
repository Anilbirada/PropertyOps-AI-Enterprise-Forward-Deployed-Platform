"use client";

import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, Building2, Cpu, Download, GitBranch, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, downloadCsvReport } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, statusVariant } from "@/components/ui/badge";
import { ErrorState, LoadingState, StatCard } from "@/components/common/states";

interface AnalyticsData {
  ai_performance: {
    total_executions: number;
    avg_success_rate: number;
    avg_latency_ms: number;
    agents: Array<{ name: string; executions: number; success_rate: number; latency_ms: number }>;
  };
  business_metrics: {
    total_portfolio_value: number;
    monthly_revenue: number;
    avg_occupancy: number;
    total_properties: number;
    by_segment: Array<{ segment: string; customers: number; portfolio_value: number }>;
    maintenance_by_category: Array<{ category: string; count: number; cost: number }>;
  };
  workflow_performance: {
    active_workflows: number;
    total_runs: number;
    avg_success_rate: number;
    approvals_pending: number;
    workflows: Array<{ name: string; runs: number; success_rate: number }>;
  };
  customer_activity: Array<{
    id: number;
    company: string;
    name: string;
    tier: string;
    status: string;
    portfolio_value: number;
    properties_count: number;
  }>;
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<AnalyticsData>("/analytics/overview");
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const handleExport = async (type: string) => {
    setExporting(type);
    try {
      await downloadCsvReport(type);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Export failed");
    } finally {
      setExporting(null);
    }
  };

  if (loading) return <LoadingState label="Aggregating enterprise analytics..." />;
  if (error || !data) return <ErrorState message={error} onRetry={loadAnalytics} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Analytics & Reports
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            AI performance, portfolio business metrics, workflow throughput, and exportable CSV reports.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "portfolio", label: "Portfolio CSV" },
            { id: "customers", label: "Customers CSV" },
            { id: "maintenance", label: "Maintenance CSV" },
            { id: "agents", label: "AI Agents CSV" },
          ].map((btn) => (
            <Button
              key={btn.id}
              variant="outline"
              size="sm"
              disabled={exporting === btn.id}
              onClick={() => handleExport(btn.id)}
            >
              <Download className="h-3.5 w-3.5" />
              {exporting === btn.id ? "Exporting..." : btn.label}
            </Button>
          ))}
        </div>
      </div>

      {/* Executive Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Total Portfolio Value"
          value={formatCurrency(data.business_metrics.total_portfolio_value)}
          subtitle={`${formatCurrency(data.business_metrics.monthly_revenue)}/mo recurring revenue`}
          icon={TrendingUp}
          accent="blue"
        />
        <StatCard
          title="Portfolio Occupancy"
          value={`${data.business_metrics.avg_occupancy}%`}
          subtitle={`Across ${data.business_metrics.total_properties} managed properties`}
          icon={Building2}
          accent="indigo"
        />
        <StatCard
          title="AI Fleet Performance"
          value={`${data.ai_performance.avg_success_rate}%`}
          subtitle={`${data.ai_performance.total_executions.toLocaleString()} runs • ${data.ai_performance.avg_latency_ms}ms avg`}
          icon={Cpu}
          accent="emerald"
        />
        <StatCard
          title="Workflow Automation"
          value={data.workflow_performance.total_runs}
          subtitle={`${data.workflow_performance.avg_success_rate}% success • ${data.workflow_performance.approvals_pending} pending`}
          icon={GitBranch}
          accent="amber"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Portfolio Value by Customer Segment</CardTitle>
            <CardDescription>Aggregated real estate AUM across segments</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.business_metrics.by_segment}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="segment" stroke="#64748b" fontSize={12} />
                  <YAxis
                    stroke="#64748b"
                    fontSize={12}
                    tickFormatter={(v) => `$${(v / 1_000_000).toFixed(0)}M`}
                  />
                  <Tooltip formatter={(val: number) => [formatCurrency(val), "Portfolio Value"]} />
                  <Bar dataKey="portfolio_value" fill="#2563eb" radius={[8, 8, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Maintenance Cost by Category</CardTitle>
            <CardDescription>Estimated spend across HVAC, Elevator, Plumbing & Security</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.business_metrics.maintenance_by_category}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="category" stroke="#64748b" fontSize={12} />
                  <YAxis stroke="#64748b" fontSize={12} tickFormatter={(v) => `$${v}`} />
                  <Tooltip formatter={(val: number) => [formatCurrency(val), "Est. Cost"]} />
                  <Bar dataKey="cost" fill="#4f46e5" radius={[8, 8, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Customer Activity Breakdown */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Customer Activity & Portfolio Matrix</CardTitle>
            <CardDescription>Live account health and asset distribution</CardDescription>
          </div>
          <BarChart3 className="h-5 w-5 text-blue-600" />
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-100 text-xs font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="py-3 pr-4">Company</th>
                  <th className="py-3 px-4">Primary Contact</th>
                  <th className="py-3 px-4">Tier</th>
                  <th className="py-3 px-4">Properties</th>
                  <th className="py-3 px-4">Portfolio Value</th>
                  <th className="py-3 pl-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.customer_activity.map((c) => (
                  <tr key={c.id}>
                    <td className="py-3.5 pr-4 font-bold text-slate-900">{c.company}</td>
                    <td className="py-3.5 px-4 text-slate-600">{c.name}</td>
                    <td className="py-3.5 px-4">
                      <Badge variant="indigo">{c.tier}</Badge>
                    </td>
                    <td className="py-3.5 px-4 font-semibold text-slate-800">{c.properties_count}</td>
                    <td className="py-3.5 px-4 font-bold text-blue-600">
                      {formatCurrency(c.portfolio_value)}
                    </td>
                    <td className="py-3.5 pl-4">
                      <Badge variant={statusVariant(c.status)}>{c.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
