"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileText,
  HelpCircle,
  History,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState } from "@/components/common/states";

interface ApprovalItem {
  id: number;
  title: string;
  category: string;
  description: string;
  requested_by: string;
  reviewer_name: string;
  priority: string;
  risk_level: string;
  amount: number;
  status: string;
  proposed_action: Record<string, unknown>;
  ai_explanation: string;
  supporting_documents: Array<Record<string, unknown>>;
  business_impact: string;
  workflow_execution_id?: number | null;
  expires_at?: string | null;
  execution_verified: boolean;
  external_operation_id: string;
  decision_notes: string;
  created_at: string;
  reviewed_at?: string | null;
}

interface ApprovalDetail extends ApprovalItem {
  comments: Array<{ id: number; author_name: string; comment_type: string; body: string; created_at?: string }>;
  history: Array<{ id: number; actor_name: string; actor_role: string; action: string; details: string; created_at?: string }>;
}

interface ApprovalStats {
  total: number;
  pending: number;
  approved: number;
  rejected: number;
  expired: number;
  average_approval_minutes: number;
}

interface ApprovalPolicyItem {
  id: number;
  category: string;
  display_name: string;
  default_risk_level: string;
  allowed_roles: string[];
  prevent_self_approval: boolean;
  require_confirmation: boolean;
  expiry_hours: number;
  escalation_role: string;
}

const RISK_BADGE: Record<string, "neutral" | "indigo" | "warning" | "danger"> = {
  low: "neutral",
  medium: "indigo",
  high: "warning",
  critical: "danger",
};

export default function ApprovalsPage() {
  const [tab, setTab] = useState<"queue" | "history" | "policies">("queue");
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [stats, setStats] = useState<ApprovalStats | null>(null);
  const [policies, setPolicies] = useState<ApprovalPolicyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Filters
  const [searchQ, setSearchQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");

  // Detail & Decision Modal
  const [detail, setDetail] = useState<ApprovalDetail | null>(null);
  const [decisionNotes, setDecisionNotes] = useState("");
  const [infoQuestion, setInfoQuestion] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [confirmSensitive, setConfirmSensitive] = useState(false);
  const [acting, setActing] = useState(false);

  // New Request Modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newCategory, setNewCategory] = useState("maintenance_work_orders");
  const [newRisk, setNewRisk] = useState("high");
  const [newAmount, setNewAmount] = useState("1500");
  const [newDesc, setNewDesc] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (riskFilter !== "all") params.set("risk_level", riskFilter);
      if (searchQ.trim()) params.set("q", searchQ.trim());

      const [listRes, statsRes, polRes] = await Promise.all([
        apiRequest<{ items: ApprovalItem[] }>(`/approvals?${params.toString()}`),
        apiRequest<ApprovalStats>("/approvals/stats"),
        apiRequest<{ policies: ApprovalPolicyItem[] }>("/approvals/policies"),
      ]);
      setItems(listRes.items);
      setStats(statsRes);
      setPolicies(polRes.policies);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load Approval Centre");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, riskFilter, searchQ]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openDetail = async (id: number) => {
    try {
      const d = await apiRequest<ApprovalDetail>(`/approvals/${id}`);
      setDetail(d);
      setDecisionNotes("");
      setInfoQuestion("");
      setCommentBody("");
      setConfirmSensitive(false);
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to load approval details" });
    }
  };

  const handleDecision = async (action: "approve" | "reject") => {
    if (!detail) return;
    const isSensitive = detail.risk_level === "high" || detail.risk_level === "critical";
    if (action === "approve" && isSensitive && !confirmSensitive) {
      setBanner({ type: "error", text: "Please confirm sensitive action authorization before approving." });
      return;
    }
    setActing(true);
    try {
      const res = await apiRequest<{ status: string; external_operation_id?: string; workflow_resumed?: boolean }>(
        `/approvals/${detail.id}/${action}`,
        {
          method: "POST",
          body: JSON.stringify({ notes: decisionNotes }),
        }
      );
      setBanner({
        type: "success",
        text: `Approval #${detail.id} ${res.status}${res.external_operation_id ? ` (External Ref: ${res.external_operation_id})` : ""}${res.workflow_resumed ? " · Workflow resumed." : "."}`,
      });
      setDetail(null);
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : `Failed to ${action}` });
    } finally {
      setActing(false);
    }
  };

  const handleRequestInfo = async () => {
    if (!detail || infoQuestion.trim().length < 3) return;
    setActing(true);
    try {
      await apiRequest(`/approvals/${detail.id}/request-information`, {
        method: "POST",
        body: JSON.stringify({ question: infoQuestion.trim() }),
      });
      setBanner({ type: "success", text: `Requested additional information on Approval #${detail.id}.` });
      await openDetail(detail.id);
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to request information" });
    } finally {
      setActing(false);
    }
  };

  const handleAddComment = async () => {
    if (!detail || !commentBody.trim()) return;
    setActing(true);
    try {
      await apiRequest(`/approvals/${detail.id}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentBody.trim() }),
      });
      setCommentBody("");
      await openDetail(detail.id);
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to add comment" });
    } finally {
      setActing(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newTitle.trim().length < 3) return;
    setActing(true);
    try {
      await apiRequest("/approvals", {
        method: "POST",
        body: JSON.stringify({
          title: newTitle.trim(),
          category: newCategory,
          risk_level: newRisk,
          amount: Number(newAmount) || 0,
          description: newDesc.trim(),
          ai_explanation: "Prepared for human-in-the-loop governance review.",
          proposed_action: { integration_slug: "erp", operation: "create_work_order", payload: { title: newTitle.trim() } },
        }),
      });
      setCreateOpen(false);
      setNewTitle("");
      setNewDesc("");
      setBanner({ type: "success", text: "Approval request created and routed to authorized approvers." });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to create approval" });
    } finally {
      setActing(false);
    }
  };

  if (loading && !stats) return <LoadingState label="Loading Enterprise Approval Centre..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  const visibleItems =
    tab === "queue"
      ? items.filter((i) => i.status === "pending" || i.status === "info_requested")
      : items;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-700 mb-2">
            <ShieldCheck className="h-3.5 w-3.5" /> Phase 7 · Human-in-the-Loop Governance
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Approval Centre</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Review AI-proposed actions, enforce separation of duties, and authorize controlled external operations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
          </Button>
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4 mr-1.5" /> New Approval Request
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

      {/* A. Approval Dashboard KPIs */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
          {[
            { label: "Total Requests", value: stats.total, icon: FileText, accent: "text-blue-600 bg-blue-50" },
            { label: "Pending Review", value: stats.pending, icon: Clock, accent: "text-amber-600 bg-amber-50" },
            { label: "Approved", value: stats.approved, icon: CheckCircle2, accent: "text-emerald-600 bg-emerald-50" },
            { label: "Rejected", value: stats.rejected, icon: XCircle, accent: "text-rose-600 bg-rose-50" },
            { label: "Expired", value: stats.expired, icon: AlertTriangle, accent: "text-slate-600 bg-slate-100" },
            { label: "Avg Time (min)", value: stats.average_approval_minutes, icon: History, accent: "text-indigo-600 bg-indigo-50" },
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
                <div className="text-2xl font-extrabold text-slate-900">{kpi.value}</div>
              </div>
            );
          })}
        </div>
      )}

      {/* Tabs & Filters */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div className="flex gap-2">
          {[
            { key: "queue", label: `Pending Queue (${stats?.pending ?? 0})` },
            { key: "history", label: `All & History (${items.length})` },
            { key: "policies", label: `Approval Policies (${policies.length})` },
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

        {tab !== "policies" && (
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <Input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search approvals..."
                className="pl-9 w-48"
              />
            </div>
            <Select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)} className="w-36">
              <option value="all">All Risks</option>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </Select>
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-40">
              <option value="all">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="info_requested">Info Requested</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="expired">Expired</option>
            </Select>
          </div>
        )}
      </div>

      {/* B. Request List / History */}
      {tab !== "policies" ? (
        <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Request & Category</th>
                <th className="px-4 py-3">Requested By</th>
                <th className="px-4 py-3">Approver</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">Expires</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleItems.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">#{item.id}</td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{item.title}</div>
                    <div className="text-xs text-slate-500">{item.category}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">{item.requested_by}</td>
                  <td className="px-4 py-3 text-xs text-slate-700">{item.reviewer_name}</td>
                  <td className="px-4 py-3">
                    <Badge variant={RISK_BADGE[item.risk_level] || "indigo"}>{item.risk_level}</Badge>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {item.expires_at ? formatDateTime(item.expires_at) : "-"}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button size="sm" variant="outline" onClick={() => openDetail(item.id)}>
                      Inspect
                    </Button>
                  </td>
                </tr>
              ))}
              {visibleItems.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-sm text-slate-500">
                    No approval requests match the current filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {policies.map((p) => (
            <div key={p.id} className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-slate-900">{p.display_name}</h3>
                <Badge variant={RISK_BADGE[p.default_risk_level] || "indigo"}>{p.default_risk_level} risk</Badge>
              </div>
              <div className="text-xs text-slate-500 font-mono">{p.category}</div>
              <div className="flex flex-wrap gap-1.5 text-xs">
                <span className="bg-slate-100 px-2 py-0.5 rounded">Expiry: {p.expiry_hours}h</span>
                <span className="bg-slate-100 px-2 py-0.5 rounded">
                  Self-Approval: {p.prevent_self_approval ? "Blocked" : "Allowed"}
                </span>
                <span className="bg-blue-50 text-blue-700 px-2 py-0.5 rounded">
                  Roles: {p.allowed_roles.join(", ")}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* C & D. Approval Details & Decision Modal */}
      <Dialog
        open={!!detail}
        onClose={() => setDetail(null)}
        title={`Approval #${detail?.id || ""} — ${detail?.title || ""}`}
      >
        {detail && (
          <div className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant={statusVariant(detail.status)}>{detail.status}</Badge>
              <Badge variant={RISK_BADGE[detail.risk_level] || "indigo"}>{detail.risk_level} risk</Badge>
              <span className="bg-slate-100 px-2 py-1 rounded">Category: {detail.category}</span>
              {detail.amount > 0 && (
                <span className="bg-slate-100 px-2 py-1 rounded">Amount: ${detail.amount.toLocaleString()}</span>
              )}
              {detail.external_operation_id && (
                <span className="bg-emerald-50 text-emerald-700 px-2 py-1 rounded font-mono">
                  External Ref: {detail.external_operation_id}
                </span>
              )}
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs space-y-1.5">
              <div className="font-bold text-slate-700">AI Explanation & Business Impact</div>
              <p className="text-slate-600">{detail.ai_explanation || detail.description || "No explanation provided."}</p>
              {detail.business_impact && <p className="text-slate-500 italic">{detail.business_impact}</p>}
            </div>

            <div>
              <div className="text-xs font-bold text-slate-600 mb-1">Proposed Action Payload</div>
              <pre className="rounded-xl bg-slate-900 text-slate-100 p-3 text-[11px] font-mono overflow-x-auto">
                {JSON.stringify(detail.proposed_action || {}, null, 2)}
              </pre>
            </div>

            {(detail.status === "pending" || detail.status === "info_requested") && (
              <div className="rounded-xl border border-blue-200 bg-blue-50/40 p-3 space-y-3">
                <div className="text-xs font-bold text-slate-800">Approver Decision</div>
                <Textarea
                  rows={2}
                  value={decisionNotes}
                  onChange={(e) => setDecisionNotes(e.target.value)}
                  placeholder="Add decision notes or rejection reason..."
                />
                {(detail.risk_level === "high" || detail.risk_level === "critical") && (
                  <label className="flex items-center gap-2 text-xs font-semibold text-rose-700">
                    <input
                      type="checkbox"
                      checked={confirmSensitive}
                      onChange={(e) => setConfirmSensitive(e.target.checked)}
                    />
                    I confirm I am authorized to approve this {detail.risk_level}-risk operation.
                  </label>
                )}
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" onClick={() => handleDecision("approve")} disabled={acting}>
                    <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Approve & Execute
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => handleDecision("reject")} disabled={acting}>
                    <XCircle className="h-3.5 w-3.5 mr-1 text-rose-600" /> Reject
                  </Button>
                </div>

                <div className="pt-2 border-t border-blue-200/70 flex gap-2">
                  <Input
                    value={infoQuestion}
                    onChange={(e) => setInfoQuestion(e.target.value)}
                    placeholder="Ask requester for more information..."
                  />
                  <Button size="sm" variant="outline" onClick={handleRequestInfo} disabled={acting}>
                    <HelpCircle className="h-3.5 w-3.5 mr-1" /> Request Info
                  </Button>
                </div>
              </div>
            )}

            {/* Comments */}
            <div className="space-y-2">
              <div className="text-xs font-bold text-slate-600 flex items-center gap-1">
                <MessageSquare className="h-3.5 w-3.5" /> Comments ({detail.comments.length})
              </div>
              {detail.comments.map((c) => (
                <div key={c.id} className="rounded-lg bg-slate-50 border border-slate-200 p-2 text-xs">
                  <span className="font-bold text-slate-800">{c.author_name}</span> ({c.comment_type}): {c.body}
                </div>
              ))}
              <div className="flex gap-2">
                <Input
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                  placeholder="Add an audit comment..."
                />
                <Button size="sm" variant="outline" onClick={handleAddComment} disabled={acting}>
                  Post
                </Button>
              </div>
            </div>

            {/* Audit History */}
            <div className="space-y-1.5">
              <div className="text-xs font-bold text-slate-600">Audit History</div>
              {detail.history.map((h) => (
                <div key={h.id} className="text-[11px] text-slate-600 flex justify-between border-b border-slate-100 pb-1">
                  <span>
                    <strong className="uppercase text-slate-800">{h.action}</strong> by {h.actor_name} — {h.details}
                  </span>
                  <span className="text-slate-400 ml-2 whitespace-nowrap">
                    {h.created_at ? formatDateTime(h.created_at) : ""}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </Dialog>

      {/* New Approval Request Modal */}
      <Dialog open={createOpen} onClose={() => setCreateOpen(false)} title="Create Approval Request">
        <form onSubmit={handleCreate} className="space-y-3">
          <div>
            <label className="text-xs font-semibold text-slate-600">Title</label>
            <Input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600">Category</label>
              <Select value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
                {policies.map((p) => (
                  <option key={p.category} value={p.category}>
                    {p.display_name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Risk Level</label>
              <Select value={newRisk} onChange={(e) => setNewRisk(e.target.value)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </Select>
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Estimated Amount ($)</label>
            <Input type="number" value={newAmount} onChange={(e) => setNewAmount(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Description</label>
            <Textarea rows={3} value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={acting}>
              Submit for Approval
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
