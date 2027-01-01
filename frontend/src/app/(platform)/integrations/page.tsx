"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  FlaskConical,
  History,
  KeyRound,
  Plug,
  Plus,
  Power,
  RefreshCw,
  ShieldAlert,
  Wrench,
  XCircle,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState } from "@/components/common/states";

interface IntegrationItem {
  id: number;
  slug: string;
  name: string;
  category: string;
  provider: string;
  description: string;
  status: string;
  mode: string;
  simulated: boolean;
  auth_type: string;
  auth_status: string;
  is_active: boolean;
  endpoint_url: string;
  sync_frequency: string;
  records_synced: number;
  last_sync_at?: string | null;
  last_error: string;
  capabilities: string[];
  permissions_scope: string[];
  credentials_configured: Array<{ key_name: string; masked_preview: string; key_version: number }>;
}

interface IntegrationExecItem {
  id: number;
  operation: string;
  mode: string;
  simulated: boolean;
  status: string;
  external_ref_id: string;
  retry_count: number;
  duration_ms: number;
  error_message: string;
  created_at?: string;
}

export default function IntegrationsPage() {
  const [items, setItems] = useState<IntegrationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Configure modal
  const [configItem, setConfigItem] = useState<IntegrationItem | null>(null);
  const [modeDraft, setModeDraft] = useState("sandbox");
  const [endpointDraft, setEndpointDraft] = useState("");
  const [syncFreqDraft, setSyncFreqDraft] = useState("Every 15 mins");
  const [apiKeyDraft, setApiKeyDraft] = useState("");
  const [saving, setSaving] = useState(false);

  // Add integration modal
  const [addOpen, setAddOpen] = useState(false);
  const [newSlug, setNewSlug] = useState("");
  const [newName, setNewName] = useState("");
  const [newCategory, setNewCategory] = useState("crm");
  const [newProvider, setNewProvider] = useState("");

  // Executions modal
  const [execModal, setExecModal] = useState<{ name: string; rows: IntegrationExecItem[] } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<IntegrationItem[]>("/integrations");
      setItems(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load integrations");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openConfig = (item: IntegrationItem) => {
    setConfigItem(item);
    setModeDraft(item.mode || "sandbox");
    setEndpointDraft(item.endpoint_url || "");
    setSyncFreqDraft(item.sync_frequency || "Every 15 mins");
    setApiKeyDraft(""); // Never prefill saved secrets
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!configItem) return;
    setSaving(true);
    try {
      const body: Record<string, unknown> = {
        mode: modeDraft,
        endpoint_url: endpointDraft.trim(),
        sync_frequency: syncFreqDraft,
      };
      if (apiKeyDraft.trim()) {
        body.credentials = { api_key: apiKeyDraft.trim() };
      }
      await apiRequest(`/integrations/${configItem.id}`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      setConfigItem(null);
      setApiKeyDraft("");
      setBanner({ type: "success", text: `Updated '${configItem.name}' configuration securely.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to update integration" });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (item: IntegrationItem) => {
    try {
      const res = await apiRequest<{ ok: boolean; message?: string; error?: string; simulated?: boolean }>(
        `/integrations/${item.id}/test`,
        { method: "POST" }
      );
      setBanner({
        type: res.ok ? "success" : "error",
        text: res.ok ? res.message || `Connection verified for ${item.name}` : res.error || "Connection test failed",
      });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Test connection failed" });
    }
  };

  const handleToggle = async (item: IntegrationItem) => {
    const action = item.is_active && item.status !== "disconnected" ? "deactivate" : "activate";
    try {
      await apiRequest(`/integrations/${item.id}/${action}`, { method: "POST" });
      setBanner({ type: "success", text: `${item.name} ${action}d.` });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : `Failed to ${action}` });
    }
  };

  const openExecutions = async (item: IntegrationItem) => {
    try {
      const res = await apiRequest<{ executions: IntegrationExecItem[] }>(`/integrations/${item.id}/executions`);
      setExecModal({ name: item.name, rows: res.executions });
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to load execution logs" });
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSlug.trim() || !newName.trim() || !newProvider.trim()) return;
    setSaving(true);
    try {
      await apiRequest("/integrations", {
        method: "POST",
        body: JSON.stringify({
          slug: newSlug.trim().toLowerCase().replace(/\s+/g, "_"),
          name: newName.trim(),
          category: newCategory,
          provider: newProvider.trim(),
          mode: "sandbox",
        }),
      });
      setAddOpen(false);
      setNewSlug("");
      setNewName("");
      setNewProvider("");
      setBanner({ type: "success", text: "New integration connector registered in sandbox mode." });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to add integration" });
    } finally {
      setSaving(false);
    }
  };

  if (loading && items.length === 0) return <LoadingState label="Loading Enterprise Integrations..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  const connectedCount = items.filter((i) => i.status === "connected").length;
  const disconnectedCount = items.filter((i) => i.status === "disconnected").length;
  const errorCount = items.filter((i) => i.status === "degraded" || !!i.last_error).length;
  const sandboxCount = items.filter((i) => i.simulated).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-xs font-semibold text-indigo-700 mb-2">
            <Plug className="h-3.5 w-3.5" /> Phase 7 · Enterprise Integration Framework
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Integrations & Connectors</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Configure encrypted credentials, verify connector health, and monitor approval-gated external operations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
          </Button>
          <Button onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4 mr-1.5" /> Add Connector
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

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {[
          { label: "Available Connectors", value: items.length, icon: Plug, accent: "text-blue-600 bg-blue-50" },
          { label: "Connected", value: connectedCount, icon: CheckCircle2, accent: "text-emerald-600 bg-emerald-50" },
          { label: "Disconnected", value: disconnectedCount, icon: XCircle, accent: "text-slate-600 bg-slate-100" },
          { label: "Sandbox (Simulated)", value: sandboxCount, icon: FlaskConical, accent: "text-indigo-600 bg-indigo-50" },
          { label: "Errors / Degraded", value: errorCount, icon: ShieldAlert, accent: "text-rose-600 bg-rose-50" },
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

      {/* Connector Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {items.map((item) => (
          <div
            key={item.id}
            className="rounded-2xl bg-white border border-slate-200/80 p-5 shadow-sm flex flex-col justify-between gap-4"
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900">{item.name}</h3>
                    <Badge variant={item.simulated ? "indigo" : "success"}>
                      {item.simulated ? "Sandbox (Simulated)" : "Live"}
                    </Badge>
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {item.provider} · Auth: {item.auth_status}
                  </p>
                </div>
                <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
              </div>

              <p className="text-xs text-slate-600">{item.description}</p>

              <div className="flex flex-wrap gap-1.5 text-[11px]">
                {item.capabilities.map((cap) => (
                  <span key={cap} className="bg-slate-100 text-slate-700 px-2 py-0.5 rounded-md font-medium">
                    {cap}
                  </span>
                ))}
              </div>

              {item.credentials_configured.length > 0 && (
                <div className="flex flex-wrap gap-2 text-[11px] text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-2.5 py-1.5">
                  <KeyRound className="h-3.5 w-3.5 shrink-0" />
                  {item.credentials_configured.map((c) => (
                    <span key={c.key_name} className="font-mono">
                      {c.key_name}: {c.masked_preview}
                    </span>
                  ))}
                </div>
              )}

              {item.last_error && (
                <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-2.5 py-1.5">
                  {item.last_error}
                </div>
              )}

              <div className="text-[11px] text-slate-500 flex items-center justify-between">
                <span>Operations Synced: {item.records_synced}</span>
                <span>Last Sync: {item.last_sync_at ? formatDateTime(item.last_sync_at) : "Never"}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
              <Button size="sm" variant="outline" onClick={() => openConfig(item)}>
                <Wrench className="h-3.5 w-3.5 mr-1" /> Configure
              </Button>
              <Button size="sm" variant="outline" onClick={() => handleTest(item)}>
                <Activity className="h-3.5 w-3.5 mr-1" /> Test Connection
              </Button>
              <Button size="sm" variant="outline" onClick={() => handleToggle(item)}>
                <Power className="h-3.5 w-3.5 mr-1" />
                {item.is_active && item.status !== "disconnected" ? "Deactivate" : "Activate"}
              </Button>
              <Button size="sm" variant="outline" onClick={() => openExecutions(item)}>
                <History className="h-3.5 w-3.5 mr-1" /> Logs
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Configure Credentials Modal */}
      <Dialog
        open={!!configItem}
        onClose={() => setConfigItem(null)}
        title={`Configure ${configItem?.name || ""}`}
      >
        <form onSubmit={handleSaveConfig} className="space-y-3">
          <div>
            <label className="text-xs font-semibold text-slate-600">Execution Mode</label>
            <Select value={modeDraft} onChange={(e) => setModeDraft(e.target.value)}>
              <option value="sandbox">Sandbox (Simulated Adapter)</option>
              <option value="live">Live (Requires Verified Production Credentials)</option>
            </Select>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Endpoint URL (Optional for Sandbox)</label>
            <Input value={endpointDraft} onChange={(e) => setEndpointDraft(e.target.value)} placeholder="https://api.provider.com/v1" />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Sync Frequency</label>
            <Input value={syncFreqDraft} onChange={(e) => setSyncFreqDraft(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">
              API Key / Access Token (Encrypted at rest — never displayed after saving)
            </label>
            <Input
              type="password"
              value={apiKeyDraft}
              onChange={(e) => setApiKeyDraft(e.target.value)}
              placeholder="Leave blank to keep existing encrypted credential"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setConfigItem(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Encrypting & Saving..." : "Save Securely"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Add Connector Modal */}
      <Dialog open={addOpen} onClose={() => setAddOpen(false)} title="Add Enterprise Connector">
        <form onSubmit={handleAdd} className="space-y-3">
          <div>
            <label className="text-xs font-semibold text-slate-600">Slug</label>
            <Input value={newSlug} onChange={(e) => setNewSlug(e.target.value)} placeholder="e.g. yardi_erp" required />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Connector Name</label>
            <Input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Yardi Voyager ERP" required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600">Category</label>
              <Select value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
                <option value="email">Email</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="crm">CRM</option>
                <option value="erp">ERP</option>
                <option value="document_storage">Document Storage</option>
                <option value="calendar">Calendar</option>
                <option value="ticketing">Ticketing</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Provider</label>
              <Input value={newProvider} onChange={(e) => setNewProvider(e.target.value)} placeholder="Yardi Systems" required />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              Register Connector
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Execution History Modal */}
      <Dialog
        open={!!execModal}
        onClose={() => setExecModal(null)}
        title={`Execution Logs — ${execModal?.name || ""}`}
      >
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {execModal?.rows.map((r) => (
            <div key={r.id} className="rounded-xl border border-slate-200 p-3 text-xs space-y-1">
              <div className="flex items-center justify-between font-semibold">
                <span>
                  #{r.id} · {r.operation} ({r.simulated ? "sandbox" : "live"})
                </span>
                <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
              </div>
              {r.external_ref_id && <div className="font-mono text-emerald-700">External Ref: {r.external_ref_id}</div>}
              {r.error_message && <div className="text-rose-600">{r.error_message}</div>}
              <div className="text-[11px] text-slate-400">
                Duration: {r.duration_ms}ms · Retries: {r.retry_count} · {r.created_at ? formatDateTime(r.created_at) : ""}
              </div>
            </div>
          ))}
          {execModal && execModal.rows.length === 0 && (
            <div className="text-center text-xs text-slate-500 py-8">No integration executions recorded yet.</div>
          )}
        </div>
      </Dialog>
    </div>
  );
}
