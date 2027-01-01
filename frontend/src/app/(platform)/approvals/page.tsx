"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, History, XCircle } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatCurrency, formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState, ErrorState, LoadingState, StatCard } from "@/components/common/states";

interface ApprovalItem {
  id: number;
  title: string;
  category: string;
  description: string;
  requested_by: string;
  reviewer_name: string;
  priority: string;
  amount: number;
  status: string;
  decision_notes: string;
  audit_trail: Array<{ action: string; actor: string; note: string; timestamp: string }>;
  created_at: string;
  reviewed_at?: string | null;
}

export default function ApprovalsPage() {
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [summary, setSummary] = useState({ pending: 0, approved: 0, rejected: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const [decisionTarget, setDecisionTarget] = useState<{
    item: ApprovalItem;
    decision: "approved" | "rejected";
  } | null>(null);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadApprovals = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const qs = statusFilter !== "all" ? `?status=${statusFilter}` : "";
      const res = await apiRequest<{
        items: ApprovalItem[];
        summary: { pending: number; approved: number; rejected: number };
      }>(`/approvals${qs}`);
      setItems(res.items);
      setSummary(res.summary);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load approvals");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals]);

  const submitDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!decisionTarget) return;
    setSubmitting(true);
    try {
      const endpoint =
        decisionTarget.decision === "approved"
          ? `/approvals/${decisionTarget.item.id}/approve`
          : `/approvals/${decisionTarget.item.id}/reject`;
      await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify({
          notes: notes.trim(),
        }),
      });
      setDecisionTarget(null);
      setNotes("");
      loadApprovals();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Decision failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Approval Centre
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Human-in-the-loop governance for maintenance spend, lease renewals, workflows, and AI escalations.
          </p>
        </div>
        <Select
          className="w-48"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="all">All Requests</option>
          <option value="pending">Pending Review</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </Select>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Pending Approvals" value={summary.pending} icon={Clock} accent="amber" />
        <StatCard title="Approved Requests" value={summary.approved} icon={CheckCircle2} accent="emerald" />
        <StatCard title="Rejected Requests" value={summary.rejected} icon={XCircle} accent="rose" />
      </div>

      {loading ? (
        <LoadingState label="Loading approval queue..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadApprovals} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No approval requests"
          description="All governance items in this filter have been processed."
        />
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="surface-card rounded-2xl bg-white p-6 space-y-4"
            >
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                    <Badge variant={statusVariant(item.priority)}>{item.priority} priority</Badge>
                    <Badge variant="default">{item.category}</Badge>
                    {item.amount > 0 && (
                      <Badge variant="indigo">{formatCurrency(item.amount)}</Badge>
                    )}
                  </div>
                  <h3 className="text-lg font-bold text-slate-900">{item.title}</h3>
                  <p className="text-sm text-slate-600">{item.description}</p>
                  <p className="text-xs text-slate-500">
                    Requested by <strong className="text-slate-800">{item.requested_by}</strong> •
                    Reviewer: <strong className="text-slate-800">{item.reviewer_name}</strong> •{" "}
                    {formatDateTime(item.created_at)}
                  </p>
                </div>

                {item.status === "pending" && (
                  <div className="flex items-center gap-2.5 shrink-0">
                    <Button
                      variant="success"
                      size="sm"
                      onClick={() => {
                        setDecisionTarget({ item, decision: "approved" });
                        setNotes("");
                      }}
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      Approve
                    </Button>
                    <Button
                      variant="destructive"
                      size="sm"
                      onClick={() => {
                        setDecisionTarget({ item, decision: "rejected" });
                        setNotes("");
                      }}
                    >
                      <XCircle className="h-4 w-4" />
                      Reject
                    </Button>
                  </div>
                )}
              </div>

              {/* Audit History */}
              {item.audit_trail && item.audit_trail.length > 0 && (
                <div className="pt-3 border-t border-slate-100">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5 mb-2">
                    <History className="h-3.5 w-3.5" />
                    Audit History
                  </p>
                  <div className="space-y-1.5">
                    {item.audit_trail.map((entry, idx) => (
                      <div
                        key={idx}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600"
                      >
                        <span>
                          <strong className="uppercase text-slate-800">{entry.action}</strong> by{" "}
                          <strong>{entry.actor}</strong> — {entry.note}
                        </span>
                        <span className="text-slate-400">{formatDateTime(entry.timestamp)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Decision Dialog */}
      <Dialog
        open={Boolean(decisionTarget)}
        onClose={() => setDecisionTarget(null)}
        title={
          decisionTarget?.decision === "approved"
            ? "Confirm Enterprise Approval"
            : "Confirm Request Rejection"
        }
        description={decisionTarget?.item.title}
      >
        <form onSubmit={submitDecision} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Reviewer Audit Notes
            </label>
            <Textarea
              placeholder="Enter rationale for the permanent enterprise audit log..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setDecisionTarget(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant={decisionTarget?.decision === "approved" ? "success" : "destructive"}
              disabled={submitting}
            >
              {submitting
                ? "Recording..."
                : decisionTarget?.decision === "approved"
                ? "Confirm Approval"
                : "Confirm Rejection"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
