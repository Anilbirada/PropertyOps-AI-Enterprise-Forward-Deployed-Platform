"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  addEdge,
  useNodesState,
  useEdgesState,
  type Connection,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Activity,
  CheckCircle2,
  Clock,
  Copy,
  Eye,
  FileCode2,
  GitBranch,
  History,
  Layers,
  Pause,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldAlert,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState } from "@/components/common/states";

interface WorkflowGraphNode {
  id: string;
  type: string;
  label?: string;
  position?: { x: number; y: number };
  config?: Record<string, unknown>;
}

interface WorkflowGraphEdge {
  id?: string;
  source: string;
  target: string;
  label?: string;
}

interface WorkflowItem {
  id: number;
  name: string;
  description: string;
  category: string;
  trigger_type: string;
  trigger_config: Record<string, unknown>;
  assigned_role: string;
  requires_approval: boolean;
  status: string;
  current_version: number;
  steps: Array<{ step: number; action: string; type?: string }>;
  graph_json: { nodes: WorkflowGraphNode[]; edges: WorkflowGraphEdge[] };
  run_count: number;
  success_rate: number;
  created_by: string;
  created_at?: string;
  updated_at?: string;
}

interface WorkflowTemplate {
  slug: string;
  name: string;
  description: string;
  category: string;
  trigger_type: string;
  requires_approval?: boolean;
  graph_json: { nodes: WorkflowGraphNode[]; edges: WorkflowGraphEdge[] };
}

interface WorkflowStats {
  total_workflows: number;
  active_workflows: number;
  draft_workflows: number;
  paused_workflows: number;
  running_executions: number;
  completed_executions: number;
  failed_executions: number;
  total_executions: number;
}

interface WorkflowRunItem {
  id: number;
  workflow_id: number;
  workflow_name: string;
  version_number?: number;
  trigger_type?: string;
  current_node_id?: string;
  status: string;
  triggered_by: string;
  assigned_to: string;
  context_summary: string;
  duration_ms?: number;
  retry_count?: number;
  error_message?: string;
  approval_id?: number | null;
  started_at: string;
  completed_at?: string | null;
}

interface ExecutionDetail extends WorkflowRunItem {
  input_json: Record<string, unknown>;
  output_json: Record<string, unknown>;
  steps: Array<{
    id: number;
    step_order: number;
    node_key: string;
    node_type: string;
    status: string;
    output_json: Record<string, unknown>;
    duration_ms: number;
    retry_attempt: number;
    agent_execution_id?: number | null;
    error_message: string;
    created_at?: string;
  }>;
  logs: Array<{
    id: number;
    level: string;
    node_key: string;
    message: string;
    created_at?: string;
  }>;
}

interface VersionItem {
  id: number;
  version_number: number;
  change_notes: string;
  created_by: string;
  node_count: number;
  created_at?: string;
}

const NODE_PALETTE = [
  { type: "input", label: "Input Node", color: "#2563eb", bg: "#eff6ff" },
  { type: "ai_agent", label: "AI Agent Node", color: "#4f46e5", bg: "#eef2ff" },
  { type: "rag_retrieval", label: "RAG Retrieval", color: "#0284c7", bg: "#f0f9ff" },
  { type: "condition", label: "Condition Gate", color: "#d97706", bg: "#fffbeb" },
  { type: "transform", label: "Data Transform", color: "#0d9488", bg: "#f0fdfa" },
  { type: "delay", label: "Delay / Schedule", color: "#64748b", bg: "#f8fafc" },
  { type: "notification_prep", label: "Notification Prep", color: "#7c3aed", bg: "#f5f3ff" },
  { type: "approval_required", label: "Human Approval", color: "#dc2626", bg: "#fef2f2" },
  { type: "end", label: "End Node", color: "#059669", bg: "#ecfdf5" },
];

const TRIGGER_OPTIONS = [
  "manual",
  "scheduled",
  "customer_created",
  "property_created",
  "ticket_created",
  "ticket_status_changed",
  "document_uploaded",
  "agent_task_completed",
  "business_rule_matched",
];

function nodeStyleForType(nodeType: string): React.CSSProperties {
  const item = NODE_PALETTE.find((n) => n.type === nodeType);
  return {
    background: item?.bg || "#ffffff",
    border: `2px solid ${item?.color || "#2563eb"}`,
    borderRadius: "12px",
    padding: "10px 14px",
    fontSize: "12px",
    fontWeight: 600,
    color: "#0f172a",
    minWidth: "170px",
    boxShadow: "0 2px 8px rgba(15, 23, 42, 0.06)",
  };
}

function toFlowNodes(rawNodes: WorkflowGraphNode[]): Node[] {
  return (rawNodes || []).map((n, idx) => ({
    id: n.id,
    type: "default",
    position: n.position || { x: 60 + idx * 240, y: 120 },
    data: {
      label: `${n.label || n.id} (${n.type})`,
      rawLabel: n.label || n.id,
      nodeType: n.type,
      config: n.config || {},
    },
    style: nodeStyleForType(n.type),
  }));
}

function toFlowEdges(rawEdges: WorkflowGraphEdge[]): Edge[] {
  return (rawEdges || []).map((e, idx) => ({
    id: e.id || `e_${e.source}_${e.target}_${idx}`,
    source: e.source,
    target: e.target,
    label: e.label && e.label !== "default" ? e.label : undefined,
    animated: true,
    style: { stroke: "#3b82f6", strokeWidth: 2 },
  }));
}

export default function WorkflowsPage() {
  const [activeTab, setActiveTab] = useState<"library" | "builder" | "executions" | "templates">("library");
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [stats, setStats] = useState<WorkflowStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Builder state
  const [editingWorkflowId, setEditingWorkflowId] = useState<number | null>(null);
  const [wfName, setWfName] = useState("New Enterprise Workflow");
  const [wfDesc, setWfDesc] = useState("Automated multi-step PropertyOps workflow");
  const [wfTrigger, setWfTrigger] = useState("manual");
  const [wfRole, setWfRole] = useState("Operations Manager");
  const [wfStatus, setWfStatus] = useState("active");
  const [wfNotes, setWfNotes] = useState("Visual builder update");
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [nodeLabelDraft, setNodeLabelDraft] = useState("");
  const [nodeTypeDraft, setNodeTypeDraft] = useState("ai_agent");
  const [nodeConfigDraft, setNodeConfigDraft] = useState("{}");
  const [validationResult, setValidationResult] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [saving, setSaving] = useState(false);

  // Modals
  const [executeModal, setExecuteModal] = useState<WorkflowItem | null>(null);
  const [executeInputJson, setExecuteInputJson] = useState(
    JSON.stringify({ message: "Urgent water leak in Unit 402 at Skyline Tower", property_id: 1, urgency: "high" }, null, 2)
  );
  const [running, setRunning] = useState(false);
  const [detailModal, setDetailModal] = useState<ExecutionDetail | null>(null);
  const [versionsModal, setVersionsModal] = useState<{ name: string; versions: VersionItem[] } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [wfRes, statRes, tplRes] = await Promise.all([
        apiRequest<{ workflows: WorkflowItem[]; runs: WorkflowRunItem[] }>("/workflows"),
        apiRequest<WorkflowStats>("/workflows/stats"),
        apiRequest<{ templates: WorkflowTemplate[] }>("/workflows/templates"),
      ]);
      setWorkflows(wfRes.workflows);
      setRuns(wfRes.runs);
      setStats(statRes);
      setTemplates(tplRes.templates);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load workflow engine data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const onConnect = useCallback(
    (connection: Connection) => {
      setEdges((eds) =>
        addEdge(
          {
            ...connection,
            animated: true,
            style: { stroke: "#3b82f6", strokeWidth: 2 },
          },
          eds
        )
      );
    },
    [setEdges]
  );

  const openWorkflowInBuilder = (wf: WorkflowItem) => {
    setEditingWorkflowId(wf.id);
    setWfName(wf.name);
    setWfDesc(wf.description || "");
    setWfTrigger(wf.trigger_type || "manual");
    setWfRole(wf.assigned_role || "Operations Manager");
    setWfStatus(wf.status || "active");
    setWfNotes(`Updated from v${wf.current_version}`);
    setNodes(toFlowNodes(wf.graph_json?.nodes || []));
    setEdges(toFlowEdges(wf.graph_json?.edges || []));
    setSelectedNodeId(null);
    setValidationResult(null);
    setActiveTab("builder");
  };

  const openTemplateInBuilder = (tpl: WorkflowTemplate) => {
    setEditingWorkflowId(null);
    setWfName(tpl.name);
    setWfDesc(tpl.description);
    setWfTrigger(tpl.trigger_type);
    setWfRole("Operations Manager");
    setWfStatus("active");
    setWfNotes(`Created from template: ${tpl.slug}`);
    setNodes(toFlowNodes(tpl.graph_json.nodes));
    setEdges(toFlowEdges(tpl.graph_json.edges));
    setSelectedNodeId(null);
    setValidationResult(null);
    setActiveTab("builder");
  };

  const startBlankWorkflow = () => {
    setEditingWorkflowId(null);
    setWfName("Custom Enterprise Workflow");
    setWfDesc("Describe workflow purpose and business rules");
    setWfTrigger("manual");
    setWfRole("Operations Manager");
    setWfStatus("draft");
    setWfNotes("Initial visual draft");
    setNodes(
      toFlowNodes([
        { id: "n_input", type: "input", label: "Workflow Input", position: { x: 60, y: 140 }, config: {} },
        { id: "n_end", type: "end", label: "Complete", position: { x: 420, y: 140 }, config: {} },
      ])
    );
    setEdges(toFlowEdges([{ id: "e_init", source: "n_input", target: "n_end", label: "default" }]));
    setSelectedNodeId(null);
    setValidationResult(null);
    setActiveTab("builder");
  };

  const addPaletteNode = (nodeType: string, label: string) => {
    const id = `n_${nodeType}_${Date.now().toString().slice(-4)}`;
    const newNode: Node = {
      id,
      type: "default",
      position: { x: 140 + (nodes.length % 4) * 210, y: 90 + Math.floor(nodes.length / 4) * 120 },
      data: { label: `${label} (${nodeType})`, rawLabel: label, nodeType, config: {} },
      style: nodeStyleForType(nodeType),
    };
    setNodes((nds) => [...nds, newNode]);
  };

  const handleNodeClick = (_: React.MouseEvent, node: Node) => {
    setSelectedNodeId(node.id);
    const d = node.data as { rawLabel?: string; nodeType?: string; config?: Record<string, unknown> };
    setNodeLabelDraft(d.rawLabel || node.id);
    setNodeTypeDraft(d.nodeType || "ai_agent");
    setNodeConfigDraft(JSON.stringify(d.config || {}, null, 2));
  };

  const applyNodeConfig = () => {
    if (!selectedNodeId) return;
    let parsedCfg: Record<string, unknown> = {};
    try {
      parsedCfg = JSON.parse(nodeConfigDraft || "{}");
    } catch {
      setBanner({ type: "error", text: "Node configuration must be valid JSON." });
      return;
    }
    setNodes((nds) =>
      nds.map((n) =>
        n.id === selectedNodeId
          ? {
              ...n,
              data: {
                ...n.data,
                label: `${nodeLabelDraft} (${nodeTypeDraft})`,
                rawLabel: nodeLabelDraft,
                nodeType: nodeTypeDraft,
                config: parsedCfg,
              },
              style: nodeStyleForType(nodeTypeDraft),
            }
          : n
      )
    );
    setBanner({ type: "success", text: `Updated node '${selectedNodeId}' configuration.` });
  };

  const removeSelectedNode = () => {
    if (!selectedNodeId) return;
    setNodes((nds) => nds.filter((n) => n.id !== selectedNodeId));
    setEdges((eds) => eds.filter((e) => e.source !== selectedNodeId && e.target !== selectedNodeId));
    setSelectedNodeId(null);
  };

  const buildGraphPayload = () => ({
    nodes: nodes.map((n) => {
      const d = n.data as { rawLabel?: string; nodeType?: string; config?: Record<string, unknown> };
      return {
        id: n.id,
        type: d.nodeType || "ai_agent",
        label: d.rawLabel || n.id,
        position: n.position,
        config: d.config || {},
      };
    }),
    edges: edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: typeof e.label === "string" ? e.label : "default",
    })),
  });

  const handleSaveWorkflow = async (statusOverride?: string) => {
    setSaving(true);
    setBanner(null);
    const graph_json = buildGraphPayload();
    const targetStatus = statusOverride || wfStatus;
    try {
      if (editingWorkflowId) {
        const updated = await apiRequest<WorkflowItem>(`/workflows/${editingWorkflowId}`, {
          method: "PUT",
          body: JSON.stringify({
            name: wfName.trim(),
            description: wfDesc.trim(),
            trigger_type: wfTrigger,
            assigned_role: wfRole,
            status: targetStatus,
            graph_json,
            change_notes: wfNotes.trim() || "Updated via Visual Workflow Builder",
          }),
        });
        setBanner({ type: "success", text: `Saved '${updated.name}' as v${updated.current_version}.` });
      } else {
        const created = await apiRequest<WorkflowItem>("/workflows", {
          method: "POST",
          body: JSON.stringify({
            name: wfName.trim(),
            description: wfDesc.trim(),
            trigger_type: wfTrigger,
            assigned_role: wfRole,
            status: targetStatus,
            graph_json,
            change_notes: wfNotes.trim() || "Created via Visual Workflow Builder",
          }),
        });
        setEditingWorkflowId(created.id);
        setBanner({ type: "success", text: `Created workflow '${created.name}' (ID #${created.id}).` });
      }
      setValidationResult({ valid: true, errors: [] });
      await loadAll();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to save workflow";
      setValidationResult({ valid: false, errors: [msg] });
      setBanner({ type: "error", text: msg });
    } finally {
      setSaving(false);
    }
  };

  const handleValidate = async () => {
    const graph_json = buildGraphPayload();
    if (editingWorkflowId) {
      try {
        const res = await apiRequest<{ valid: boolean; errors: string[] }>(`/workflows/${editingWorkflowId}/validate`, {
          method: "POST",
          body: JSON.stringify({ graph_json, trigger_type: wfTrigger }),
        });
        setValidationResult(res);
      } catch (err: unknown) {
        setValidationResult({ valid: false, errors: [err instanceof Error ? err.message : "Validation failed"] });
      }
    } else {
      const types = new Set(graph_json.nodes.map((n) => n.type));
      const errs: string[] = [];
      if (!types.has("input")) errs.push("Workflow must include an 'input' entry node.");
      if (!types.has("end")) errs.push("Workflow must include an 'end' completion node.");
      setValidationResult({ valid: errs.length === 0, errors: errs });
    }
  };

  const handleExecute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!executeModal) return;
    let parsed: Record<string, unknown> = {};
    try {
      parsed = JSON.parse(executeInputJson || "{}");
    } catch {
      setBanner({ type: "error", text: "Execution input must be valid JSON." });
      return;
    }
    setRunning(true);
    try {
      const res = await apiRequest<WorkflowRunItem>(`/workflows/${executeModal.id}/execute`, {
        method: "POST",
        body: JSON.stringify({ input_data: parsed, trigger_type: "manual" }),
      });
      setExecuteModal(null);
      setBanner({ type: "success", text: `Workflow execution #${res.id} finished with status '${res.status}'.` });
      await loadAll();
      setActiveTab("executions");
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Workflow execution failed" });
    } finally {
      setRunning(false);
    }
  };

  const inspectExecution = async (executionId: number) => {
    try {
      const detail = await apiRequest<ExecutionDetail>(`/workflow-executions/${executionId}`);
      setDetailModal(detail);
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to load execution details" });
    }
  };

  const handleCancelExecution = async (executionId: number) => {
    try {
      await apiRequest(`/workflow-executions/${executionId}/cancel`, { method: "POST" });
      setBanner({ type: "success", text: `Execution #${executionId} cancelled.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Cancel failed" });
    }
  };

  const handleRetryExecution = async (executionId: number) => {
    try {
      const res = await apiRequest<WorkflowRunItem>(`/workflow-executions/${executionId}/retry`, { method: "POST" });
      setBanner({ type: "success", text: `Execution #${res.id} retried -> ${res.status}.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Retry failed" });
    }
  };

  const handleLifecycle = async (wf: WorkflowItem, action: "activate" | "deactivate" | "duplicate" | "delete") => {
    try {
      if (action === "delete") {
        await apiRequest(`/workflows/${wf.id}`, { method: "DELETE" });
        setBanner({ type: "success", text: `Deleted workflow '${wf.name}'.` });
      } else {
        await apiRequest(`/workflows/${wf.id}/${action}`, { method: "POST" });
        setBanner({ type: "success", text: `Workflow '${wf.name}' ${action}d successfully.` });
      }
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : `Failed to ${action} workflow` });
    }
  };

  const openVersions = async (wf: WorkflowItem) => {
    try {
      const res = await apiRequest<{ versions: VersionItem[] }>(`/workflows/${wf.id}/versions`);
      setVersionsModal({ name: wf.name, versions: res.versions });
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to fetch versions" });
    }
  };

  if (loading && !stats) return <LoadingState label="Loading Enterprise Workflow Automation Engine..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-700 mb-2">
            <GitBranch className="h-3.5 w-3.5" /> Phase 6 · Enterprise Workflow Automation Engine
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Workflow Automation Studio</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Orchestrate LangGraph AI agents, RAG document retrieval, business rules, and human approval gates.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
          </Button>
          <Button onClick={startBlankWorkflow}>
            <Plus className="h-4 w-4 mr-1.5" /> New Workflow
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

      {/* A. Workflow Dashboard KPIs */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
          {[
            { label: "Total Workflows", value: stats.total_workflows, icon: Layers, accent: "text-blue-600 bg-blue-50" },
            { label: "Active", value: stats.active_workflows, icon: CheckCircle2, accent: "text-emerald-600 bg-emerald-50" },
            { label: "Drafts", value: stats.draft_workflows, icon: FileCode2, accent: "text-amber-600 bg-amber-50" },
            { label: "Running / Pending", value: stats.running_executions, icon: Clock, accent: "text-indigo-600 bg-indigo-50" },
            { label: "Completed Runs", value: stats.completed_executions, icon: Activity, accent: "text-sky-600 bg-sky-50" },
            { label: "Failed Runs", value: stats.failed_executions, icon: XCircle, accent: "text-rose-600 bg-rose-50" },
          ].map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div
                key={kpi.label}
                className="rounded-2xl bg-white border border-slate-200/80 p-4 shadow-sm hover:shadow-md transition-shadow"
              >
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

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { key: "library", label: `Workflow Library (${workflows.length})` },
          { key: "builder", label: "Visual Workflow Builder" },
          { key: "executions", label: `Execution Monitor (${runs.length})` },
          { key: "templates", label: `Business Templates (${templates.length})` },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key as typeof activeTab)}
            className={`px-4 py-2 rounded-xl text-sm font-semibold transition-all ${
              activeTab === tab.key
                ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-sm"
                : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* B. VISUAL WORKFLOW BUILDER */}
      {activeTab === "builder" && (
        <div className="space-y-4">
          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
            <div className="md:col-span-2">
              <label className="text-xs font-semibold text-slate-600">Workflow Name</label>
              <Input value={wfName} onChange={(e) => setWfName(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Trigger Type</label>
              <Select value={wfTrigger} onChange={(e) => setWfTrigger(e.target.value)}>
                {TRIGGER_OPTIONS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Status</label>
              <Select value={wfStatus} onChange={(e) => setWfStatus(e.target.value)}>
                <option value="active">active</option>
                <option value="draft">draft</option>
                <option value="paused">paused</option>
              </Select>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={handleValidate} className="flex-1">
                Validate
              </Button>
              <Button onClick={() => handleSaveWorkflow()} disabled={saving} className="flex-1">
                <Save className="h-4 w-4 mr-1" /> {saving ? "Saving..." : "Save"}
              </Button>
            </div>
          </div>

          {validationResult && (
            <div
              className={`rounded-xl border px-4 py-2.5 text-xs font-semibold ${
                validationResult.valid
                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                  : "bg-red-50 border-red-200 text-red-800"
              }`}
            >
              {validationResult.valid
                ? "Graph validation passed: all nodes, edges, and triggers are valid."
                : `Validation errors: ${validationResult.errors.join(" | ")}`}
            </div>
          )}

          {/* Node Palette */}
          <div className="flex flex-wrap items-center gap-2 rounded-2xl bg-slate-50 border border-slate-200 p-3">
            <span className="text-xs font-bold text-slate-600 mr-1">Add Node:</span>
            {NODE_PALETTE.map((item) => (
              <button
                key={item.type}
                type="button"
                onClick={() => addPaletteNode(item.type, item.label)}
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-white border border-slate-200 hover:border-blue-400 hover:text-blue-700 transition-colors shadow-xs"
              >
                + {item.label}
              </button>
            ))}
          </div>

          {/* React Flow Canvas + Node Inspector */}
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
            <div className="lg:col-span-3 h-[500px] rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
              <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onConnect={onConnect}
                onNodeClick={handleNodeClick}
                fitView
              >
                <Background gap={16} color="#e2e8f0" />
                <Controls />
                <MiniMap />
              </ReactFlow>
            </div>

            <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Node Inspector</h3>
              {selectedNodeId ? (
                <>
                  <div className="text-xs text-slate-500 font-mono">ID: {selectedNodeId}</div>
                  <div>
                    <label className="text-xs font-semibold text-slate-600">Node Label</label>
                    <Input value={nodeLabelDraft} onChange={(e) => setNodeLabelDraft(e.target.value)} />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-600">Node Type</label>
                    <Select value={nodeTypeDraft} onChange={(e) => setNodeTypeDraft(e.target.value)}>
                      {NODE_PALETTE.map((p) => (
                        <option key={p.type} value={p.type}>
                          {p.type}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-600">Config JSON</label>
                    <Textarea
                      rows={6}
                      value={nodeConfigDraft}
                      onChange={(e) => setNodeConfigDraft(e.target.value)}
                      className="font-mono text-xs"
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button onClick={applyNodeConfig} className="flex-1" size="sm">
                      Apply
                    </Button>
                    <Button variant="outline" onClick={removeSelectedNode} size="sm">
                      <Trash2 className="h-4 w-4 text-rose-600" />
                    </Button>
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-500">
                  Click any node on the canvas to inspect or edit its label, type, and JSON configuration. Drag from a
                  node handle to connect branches.
                </p>
              )}
              <div className="pt-3 border-t border-slate-100 space-y-2">
                <label className="text-xs font-semibold text-slate-600">Version Notes</label>
                <Input value={wfNotes} onChange={(e) => setWfNotes(e.target.value)} />
                <Button variant="outline" size="sm" className="w-full" onClick={() => handleSaveWorkflow("draft")}>
                  Save as Draft
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* C. WORKFLOW LIBRARY */}
      {activeTab === "library" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {workflows.map((wf) => (
            <div
              key={wf.id}
              className="rounded-2xl bg-white border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-all flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-bold text-slate-900">{wf.name}</h3>
                      <Badge variant="indigo">v{wf.current_version || 1}</Badge>
                    </div>
                    <p className="text-sm text-slate-600 mt-1">{wf.description}</p>
                  </div>
                  <Badge variant={statusVariant(wf.status)}>{wf.status}</Badge>
                </div>

                <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-500">
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-medium">Trigger: {wf.trigger_type}</span>
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-medium">
                    Nodes: {wf.graph_json?.nodes?.length || wf.steps?.length || 0}
                  </span>
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-medium">Runs: {wf.run_count}</span>
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-medium">By: {wf.created_by}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
                <Button size="sm" onClick={() => setExecuteModal(wf)}>
                  <Play className="h-3.5 w-3.5 mr-1" /> Execute
                </Button>
                <Button size="sm" variant="outline" onClick={() => openWorkflowInBuilder(wf)}>
                  <GitBranch className="h-3.5 w-3.5 mr-1" /> Builder
                </Button>
                <Button size="sm" variant="outline" onClick={() => openVersions(wf)}>
                  <History className="h-3.5 w-3.5 mr-1" /> Versions
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleLifecycle(wf, wf.status === "active" ? "deactivate" : "activate")}
                >
                  {wf.status === "active" ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                </Button>
                <Button size="sm" variant="outline" onClick={() => handleLifecycle(wf, "duplicate")}>
                  <Copy className="h-3.5 w-3.5" />
                </Button>
                <Button size="sm" variant="outline" onClick={() => handleLifecycle(wf, "delete")}>
                  <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* BUSINESS TEMPLATES */}
      {activeTab === "templates" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {templates.map((tpl) => (
            <div
              key={tpl.slug}
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4"
            >
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700 bg-indigo-50 px-2.5 py-1 rounded-full mb-2">
                  <Sparkles className="h-3.5 w-3.5" /> {tpl.category}
                </div>
                <h3 className="text-base font-bold text-slate-900">{tpl.name}</h3>
                <p className="text-xs text-slate-600 mt-1">{tpl.description}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <span className="text-[11px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded-md font-medium">
                    Trigger: {tpl.trigger_type}
                  </span>
                  <span className="text-[11px] bg-blue-50 text-blue-700 px-2 py-0.5 rounded-md font-medium">
                    {tpl.graph_json.nodes.length} Nodes
                  </span>
                  {tpl.requires_approval && (
                    <span className="text-[11px] bg-amber-50 text-amber-700 px-2 py-0.5 rounded-md font-medium inline-flex items-center gap-1">
                      <ShieldAlert className="h-3 w-3" /> Approval Gate
                    </span>
                  )}
                </div>
              </div>
              <Button size="sm" onClick={() => openTemplateInBuilder(tpl)}>
                Load into Visual Builder
              </Button>
            </div>
          ))}
        </div>
      )}

      {/* D. EXECUTION MONITOR */}
      {activeTab === "executions" && (
        <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Exec ID</th>
                <th className="px-4 py-3">Workflow</th>
                <th className="px-4 py-3">Trigger</th>
                <th className="px-4 py-3">Current Node</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Started</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">#{r.id}</td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{r.workflow_name}</div>
                    {r.error_message && <div className="text-xs text-rose-600 mt-0.5">{r.error_message}</div>}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{r.trigger_type || "manual"}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{r.current_node_id || "-"}</td>
                  <td className="px-4 py-3">
                    <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{r.duration_ms ? `${r.duration_ms} ms` : "-"}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(r.started_at)}</td>
                  <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                    <Button size="sm" variant="outline" onClick={() => inspectExecution(r.id)}>
                      <Eye className="h-3.5 w-3.5 mr-1" /> Details
                    </Button>
                    {["running", "queued", "scheduled", "awaiting_approval"].includes(r.status) && (
                      <Button size="sm" variant="outline" onClick={() => handleCancelExecution(r.id)}>
                        Cancel
                      </Button>
                    )}
                    {["failed", "cancelled"].includes(r.status) && (
                      <Button size="sm" variant="outline" onClick={() => handleRetryExecution(r.id)}>
                        <RotateCcw className="h-3.5 w-3.5 mr-1" /> Retry
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Execute Workflow Modal */}
      <Dialog
        open={!!executeModal}
        onClose={() => setExecuteModal(null)}
        title={`Execute Workflow: ${executeModal?.name || ""}`}
      >
        <form onSubmit={handleExecute} className="space-y-4">
          <div>
            <label className="text-xs font-semibold text-slate-600">Input Payload (JSON)</label>
            <Textarea
              rows={7}
              value={executeInputJson}
              onChange={(e) => setExecuteInputJson(e.target.value)}
              className="font-mono text-xs mt-1"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setExecuteModal(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={running}>
              {running ? "Executing..." : "Run Workflow"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* E. Execution Details Modal */}
      <Dialog
        open={!!detailModal}
        onClose={() => setDetailModal(null)}
        title={`Execution #${detailModal?.id || ""} — ${detailModal?.workflow_name || ""}`}
      >
        {detailModal && (
          <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
            <div className="flex flex-wrap gap-2 items-center text-xs">
              <Badge variant={statusVariant(detailModal.status)}>{detailModal.status}</Badge>
              <span className="bg-slate-100 px-2 py-1 rounded">Version: v{detailModal.version_number || 1}</span>
              <span className="bg-slate-100 px-2 py-1 rounded">Duration: {detailModal.duration_ms || 0} ms</span>
              <span className="bg-slate-100 px-2 py-1 rounded">Retries: {detailModal.retry_count || 0}</span>
            </div>

            {detailModal.error_message && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
                {detailModal.error_message}
              </div>
            )}

            <div>
              <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Node Execution Timeline</h4>
              <div className="space-y-2">
                {detailModal.steps.map((s) => (
                  <div key={s.id} className="rounded-xl border border-slate-200 p-3 bg-slate-50/50">
                    <div className="flex items-center justify-between text-xs font-semibold">
                      <span>
                        #{s.step_order} · {s.node_key} ({s.node_type})
                      </span>
                      <div className="flex items-center gap-2">
                        {s.agent_execution_id && (
                          <span className="text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                            Agent Run #{s.agent_execution_id}
                          </span>
                        )}
                        <Badge variant={statusVariant(s.status)}>{s.status}</Badge>
                        <span className="text-slate-500">{s.duration_ms} ms</span>
                      </div>
                    </div>
                    <pre className="mt-2 text-[11px] bg-white border border-slate-200 rounded-lg p-2 overflow-x-auto text-slate-700">
                      {JSON.stringify(s.output_json, null, 2)}
                    </pre>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Execution Logs</h4>
              <div className="rounded-xl bg-slate-900 text-slate-100 p-3 font-mono text-[11px] space-y-1 max-h-40 overflow-y-auto">
                {detailModal.logs.map((l) => (
                  <div key={l.id}>
                    [{l.level}] ({l.node_key || "engine"}) {l.message}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Dialog>

      {/* Version History Modal */}
      <Dialog
        open={!!versionsModal}
        onClose={() => setVersionsModal(null)}
        title={`Version History — ${versionsModal?.name || ""}`}
      >
        <div className="space-y-2 max-h-80 overflow-y-auto">
          {versionsModal?.versions.map((v) => (
            <div key={v.id} className="rounded-xl border border-slate-200 p-3 flex items-center justify-between">
              <div>
                <div className="text-sm font-bold text-slate-900">Version {v.version_number}</div>
                <div className="text-xs text-slate-600">{v.change_notes}</div>
                <div className="text-[11px] text-slate-400 mt-0.5">
                  By {v.created_by} · {v.node_count} nodes
                </div>
              </div>
              <div className="text-xs text-slate-500">{v.created_at ? formatDateTime(v.created_at) : ""}</div>
            </div>
          ))}
        </div>
      </Dialog>
    </div>
  );
}
