"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plug, RefreshCw, Settings2 } from "lucide-react";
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
  endpoint_url: string;
  sync_frequency: string;
  records_synced: number;
  last_sync_at?: string | null;
}

export default function IntegrationsPage() {
  const [items, setItems] = useState<IntegrationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [syncingId, setSyncingId] = useState<number | null>(null);
  const [editing, setEditing] = useState<IntegrationItem | null>(null);
  const [endpointUrl, setEndpointUrl] = useState("");
  const [syncFreq, setSyncFreq] = useState("Every 15 mins");
  const [statusVal, setStatusVal] = useState("connected");
  const [saving, setSaving] = useState(false);

  const loadIntegrations = useCallback(async () => {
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
    loadIntegrations();
  }, [loadIntegrations]);

  const handleSync = async (id: number) => {
    setSyncingId(id);
    try {
      await apiRequest(`/integrations/${id}/sync`, { method: "POST" });
      await loadIntegrations();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncingId(null);
    }
  };

  const openConfig = (item: IntegrationItem) => {
    setEditing(item);
    setEndpointUrl(item.endpoint_url);
    setSyncFreq(item.sync_frequency);
    setStatusVal(item.status);
  };

  const saveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      await apiRequest(`/integrations/${editing.id}`, {
        method: "PUT",
        body: JSON.stringify({
          endpoint_url: endpointUrl.trim(),
          sync_frequency: syncFreq,
          status: statusVal,
        }),
      });
      setEditing(null);
      loadIntegrations();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading enterprise connector mesh..." />;
  if (error) return <ErrorState message={error} onRetry={loadIntegrations} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
          Enterprise Integrations
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Connect and synchronize CRM, ERP, Email, WhatsApp Business, Document Storage, and BMS APIs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {items.map((item) => (
          <div
            key={item.id}
            className="surface-card rounded-2xl bg-white p-6 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-600 border border-blue-100">
                    <Plug className="h-5 w-5" />
                  </div>
                  <div>
                    <Badge variant="indigo" className="mb-1">
                      {item.category}
                    </Badge>
                    <h3 className="text-base font-bold text-slate-900">{item.name}</h3>
                  </div>
                </div>
                <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
              </div>

              <p className="mt-3 text-sm text-slate-600 leading-relaxed">
                {item.description}
              </p>

              <div className="mt-4 rounded-xl bg-slate-50 p-3.5 border border-slate-100 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-500">Provider</span>
                  <span className="font-bold text-slate-800">{item.provider}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Sync Cadence</span>
                  <span className="font-semibold text-slate-800">{item.sync_frequency}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Records Synced</span>
                  <span className="font-bold text-blue-600">
                    {item.records_synced.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Last Sync</span>
                  <span className="text-slate-700">{formatDateTime(item.last_sync_at)}</span>
                </div>
              </div>
            </div>

            <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
              <Button variant="outline" size="sm" onClick={() => openConfig(item)}>
                <Settings2 className="h-3.5 w-3.5" />
                Configure
              </Button>
              <Button
                size="sm"
                disabled={syncingId === item.id}
                onClick={() => handleSync(item.id)}
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${syncingId === item.id ? "animate-spin" : ""}`}
                />
                {syncingId === item.id ? "Syncing..." : "Sync Now"}
              </Button>
            </div>
          </div>
        ))}
      </div>

      <Dialog
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={`Configure ${editing?.name || ""}`}
        description="Update connector endpoint, sync cadence, and connection state."
      >
        <form onSubmit={saveConfig} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Endpoint URL / Bucket URI
            </label>
            <Input
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              required
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Sync Frequency
              </label>
              <Select value={syncFreq} onChange={(e) => setSyncFreq(e.target.value)}>
                <option value="Real-time webhook">Real-time webhook</option>
                <option value="Every 5 mins">Every 5 mins</option>
                <option value="Every 15 mins">Every 15 mins</option>
                <option value="Every 30 mins">Every 30 mins</option>
                <option value="Hourly">Hourly</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Status
              </label>
              <Select value={statusVal} onChange={(e) => setStatusVal(e.target.value)}>
                <option value="connected">Connected</option>
                <option value="disconnected">Disconnected</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Configuration"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
