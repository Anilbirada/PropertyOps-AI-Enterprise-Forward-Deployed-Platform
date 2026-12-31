"use client";

import React, { useCallback, useEffect, useState } from "react";
import { GitBranch, Pause, Play, Plus, ShieldAlert } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState } from "@/components/common/states";

interface WorkflowItem {
  id: number;
  name: string;
  description: string;
  trigger_type: string;
  assigned_role: string;
  requires_approval: boolean;
  status: string;
  steps: Array<{ step: number; action: string; agent: string }>;
  run_count: number;
  success_rate: number;
  created_by: string;
}

interface WorkflowRunItem {
  id: number;
  workflow_id: number;
  workflow_name: string;
  status: string;
  triggered_by: string;
  assigned_to: string;
  context_summary: string;
  approval_id?: number | null;
  started_at: string;
}

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [triggerType, setTriggerType] = useState("event");
  const [assignedRole, setAssignedRole] = useState("Operations Manager");
  const [requiresApproval, setRequiresApproval] = useState(true);
  const [saving, setSaving] = useState(false);

  const [runModal, setRunModal] = useState<WorkflowItem | null>(null);
  const [runContext, setRunContext] = useState("");
  const [runAssignee, setRunAssignee] = useState("Sarah Jenkins");
  const [running, setRunning] = useState(false);

  const loadWorkflows = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<{ workflows: WorkflowItem[]; runs: WorkflowRunItem[] }>("/workflows");
      setWorkflows(res.workflows);
      setRuns(res.runs);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load workflows");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorkflows();
  }, [loadWorkflows]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 3) return;
    setSaving(true);
    try {
      await apiRequest("/workflows", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          description: description.trim(),
          trigger_type: triggerType,
          assigned_role: assignedRole,
          requires_approval: requiresApproval,
        }),
      });
      setCreateOpen(false);
      setName("");
      setDescription("");
      loadWorkflows();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to create workflow");
    } finally {
      setSaving(false);
    }
  };

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!runModal) return;
    setRunning(true);
    try {
      await apiRequest(`/workflows/${runModal.id}/run`, {
        method: "POST",
        body: JSON.stringify({
          context_summary: runContext.trim() || `Executed ${runModal.name}`,
          assigned_to: runAssignee.trim() || runModal.assigned_role,
        }),
      });
      setRunModal(null);
      setRunContext("");
      loadWorkflows();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Workflow run failed");
    } finally {
      setRunning(false);
    }
  };

  const toggleWorkflow = async (id: number) => {
    await apiRequest(`/workflows/${id}/toggle`, { method: "PATCH" });
    loadWorkflows();
  };

  if (loading) return <LoadingState label="Loading enterprise workflows..." />;
  if (error) return <ErrorState message={error} onRetry={loadWorkflows} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Workflow Automation
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Design multi-agent operational pipelines with task assignment and human approval gates.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          Create Workflow
        </Button>
      </div>

      {/* Workflow Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {workflows.map((wf) => (
          <div
            key={wf.id}
            className="surface-card rounded-2xl bg-white p-6 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                    <GitBranch className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-slate-900">{wf.name}</h3>
                    <p className="text-xs text-slate-500 capitalize">
                      Trigger: {wf.trigger_type} • Role: {wf.assigned_role}
                    </p>
                  </div>
                </div>
                <Badge variant={statusVariant(wf.status)}>{wf.status}</Badge>
              </div>

              <p className="mt-3 text-sm text-slate-600">{wf.description}</p>

              <div className="mt-4 space-y-1.5">
                {wf.steps.map((s) => (
                    <div
                    key={s.step}
                    className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-xs border border-slate-100"
                  >
                    <span className="font-semibold text-slate-800">
                      {s.step}. {s.action}
                    </span>
                    <span className="text-blue-600 font-medium shrink-0">{s.agent}</span>
                  </div>
                ))}
              </div>

              <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
                <span>
                  <strong className="text-slate-900">{wf.run_count}</strong> runs ({wf.success_rate}%)
                </span>
                {wf.requires_approval && (
                  <span className="inline-flex items-center gap-1 font-semibold text-amber-700">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Approval Required
                  </span>
                )}
              </div>
            </div>

            <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
              <Button variant="outline" size="sm" onClick={() => toggleWorkflow(wf.id)}>
                {wf.status === "active" ? (
                  <>
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" /> Activate
                  </>
                )}
              </Button>
              <Button
                size="sm"
                disabled={wf.status !== "active"}
                onClick={() => {
                  setRunModal(wf);
                  setRunContext("");
                }}
              >
                <Play className="h-3.5 w-3.5" />
                Run Workflow
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Execution History */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="text-lg font-bold text-slate-900">Workflow Execution History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-5 py-3">Workflow</th>
                <th className="px-5 py-3">Context</th>
                <th className="px-5 py-3">Assigned To</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/60">
                  <td className="px-5 py-3.5 font-bold text-slate-900">{r.workflow_name}</td>
                  <td className="px-5 py-3.5 text-slate-600">{r.context_summary}</td>
                  <td className="px-5 py-3.5 text-slate-700 font-medium">{r.assigned_to}</td>
                  <td className="px-5 py-3.5">
                    <Badge variant={statusVariant(r.status)}>
                      {r.status.replace("_", " ")}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5 text-xs text-slate-500">
                    {formatDateTime(r.started_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Workflow Dialog */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Enterprise Workflow"
        description="Define trigger rules, assigned owner role, and human approval requirements."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Workflow Name *
            </label>
            <Input
              placeholder="Vendor Invoice Auto-Reconciliation"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Description
            </label>
            <Textarea
              placeholder="Describe what operational events trigger this workflow..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Trigger Type
              </label>
              <Select value={triggerType} onChange={(e) => setTriggerType(e.target.value)}>
                <option value="event">Event-Driven</option>
                <option value="schedule">Scheduled Cron</option>
                <option value="webhook">External Webhook</option>
                <option value="manual">Manual On-Demand</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Assigned Role
              </label>
              <Input
                value={assignedRole}
                onChange={(e) => setAssignedRole(e.target.value)}
              />
            </div>
          </div>
          <label className="flex items-center gap-2.5 text-sm font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={requiresApproval}
              onChange={(e) => setRequiresApproval(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-600"
            />
            Require human sign-off in Approval Centre before completion
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Creating..." : "Create Workflow"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Run Workflow Dialog */}
      <Dialog
        open={Boolean(runModal)}
        onClose={() => setRunModal(null)}
        title={`Execute: ${runModal?.name || ""}`}
        description={
          runModal?.requires_approval
            ? "This workflow includes an Approval Gate and will automatically create a review item in the Approval Centre."
            : "This workflow executes autonomously and logs completion."
        }
      >
        <form onSubmit={handleRun} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Assign Task To
            </label>
            <Input
              value={runAssignee}
              onChange={(e) => setRunAssignee(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Execution Context
            </label>
            <Textarea
              placeholder="e.g., Q4 chiller upgrade vendor quote for One Hudson Tower"
              value={runContext}
              onChange={(e) => setRunContext(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRunModal(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={running}>
              {running ? "Running..." : "Trigger Execution"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
