"use client";

import React, { useCallback, useEffect, useState } from "react";
import { MessageSquare, Plus, Search, Send, Wrench } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatCurrency, formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PaginationControls,
} from "@/components/common/states";

interface TicketItem {
  id: number;
  ticket_number: string;
  property_name: string;
  customer_name: string;
  title: string;
  description: string;
  category: string;
  priority: string;
  status: string;
  assigned_to: string;
  estimated_cost: number;
  sla_due: string;
  messages: Array<{ sender: string; role: string; text: string; timestamp: string }>;
  created_at: string;
}

export default function MaintenancePage() {
  const [data, setData] = useState<{ items: TicketItem[]; total: number; page: number; total_pages: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    property_name: "One Hudson Financial Tower",
    customer_name: "Apex Commercial REIT",
    category: "HVAC",
    priority: "high",
    assigned_to: "Marcus Vance",
    estimated_cost: 1200,
    sla_due: "8h",
    description: "",
  });
  const [saving, setSaving] = useState(false);

  const [selected, setSelected] = useState<TicketItem | null>(null);
  const [replyText, setReplyText] = useState("");
  const [sendingReply, setSendingReply] = useState(false);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "8" });
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (priorityFilter !== "all") params.set("priority", priorityFilter);
      const res = await apiRequest<{ items: TicketItem[]; total: number; page: number; total_pages: number }>(
        `/maintenance?${params.toString()}`
      );
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load maintenance tickets");
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, priorityFilter]);

  useEffect(() => {
    const t = setTimeout(loadTickets, 200);
    return () => clearTimeout(t);
  }, [loadTickets]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.title.trim().length < 3) return;
    setSaving(true);
    try {
      await apiRequest("/maintenance", { method: "POST", body: JSON.stringify(form) });
      setCreateOpen(false);
      setForm({ ...form, title: "", description: "" });
      loadTickets();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to create ticket");
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (ticketId: number, status: string) => {
    const updated = await apiRequest<TicketItem>(`/maintenance/${ticketId}`, {
      method: "PUT",
      body: JSON.stringify({ status }),
    });
    if (selected?.id === ticketId) setSelected(updated);
    loadTickets();
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !replyText.trim()) return;
    setSendingReply(true);
    try {
      const updated = await apiRequest<TicketItem>(`/maintenance/${selected.id}/messages`, {
        method: "POST",
        body: JSON.stringify({ text: replyText.trim() }),
      });
      setSelected(updated);
      setReplyText("");
      loadTickets();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to post message");
    } finally {
      setSendingReply(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Maintenance & Support
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Create support tickets, assign field engineers, track SLAs, and communicate with tenants.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          New Support Ticket
        </Button>
      </div>

      {/* Filters */}
      <div className="surface-card rounded-2xl p-4 flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <Input
            className="pl-10"
            placeholder="Search by ticket #, title, property, or assignee..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <Select
          className="md:w-44"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
        >
          <option value="all">All Statuses</option>
          <option value="open">Open</option>
          <option value="assigned">Assigned</option>
          <option value="in_progress">In Progress</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="resolved">Resolved</option>
        </Select>
        <Select
          className="md:w-44"
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value);
            setPage(1);
          }}
        >
          <option value="all">All Priorities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </Select>
      </div>

      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        {loading ? (
          <LoadingState label="Loading maintenance requests..." />
        ) : error ? (
          <div className="p-6">
            <ErrorState message={error} onRetry={loadTickets} />
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No maintenance tickets found"
              description="Create a new maintenance or support ticket to dispatch technicians."
              action={<Button onClick={() => setCreateOpen(true)}>Create Ticket</Button>}
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Ticket & Issue</th>
                    <th className="px-5 py-3.5">Property</th>
                    <th className="px-5 py-3.5">Priority / SLA</th>
                    <th className="px-5 py-3.5">Assigned To</th>
                    <th className="px-5 py-3.5">Status</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((t) => (
                    <tr key={t.id} className="hover:bg-slate-50/60">
                      <td className="px-5 py-4">
                        <p className="text-xs font-bold text-blue-600">{t.ticket_number}</p>
                        <p className="font-bold text-slate-900">{t.title}</p>
                        <p className="text-xs text-slate-500">
                          {t.category} • Est. {formatCurrency(t.estimated_cost)}
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-800">{t.property_name || "—"}</p>
                        <p className="text-xs text-slate-500">{t.customer_name}</p>
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant={statusVariant(t.priority)}>{t.priority}</Badge>
                        <p className="text-xs text-slate-500 mt-1">SLA: {t.sla_due}</p>
                      </td>
                      <td className="px-5 py-4 font-medium text-slate-700">{t.assigned_to}</td>
                      <td className="px-5 py-4">
                        <Select
                          className="h-8 text-xs w-36"
                          value={t.status}
                          onChange={(e) => handleStatusChange(t.id, e.target.value)}
                        >
                          <option value="open">Open</option>
                          <option value="assigned">Assigned</option>
                          <option value="in_progress">In Progress</option>
                          <option value="pending_approval">Pending Approval</option>
                          <option value="resolved">Resolved</option>
                          <option value="closed">Closed</option>
                        </Select>
                      </td>
                      <td className="px-5 py-4 text-right">
                        <Button variant="outline" size="sm" onClick={() => setSelected(t)}>
                          <MessageSquare className="h-3.5 w-3.5" />
                          Thread ({t.messages?.length || 0})
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationControls
              page={data.page}
              totalPages={data.total_pages}
              total={data.total}
              onPageChange={setPage}
            />
          </>
        )}
      </div>

      {/* Create Ticket Modal */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Maintenance & Support Ticket"
        description="Tickets exceeding $2,500 automatically create a spend request in the Approval Centre."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Issue Title *
            </label>
            <Input
              placeholder="Chiller pump vibration alert on Floor 14"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              required
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Property Name
              </label>
              <Input
                value={form.property_name}
                onChange={(e) => setForm({ ...form, property_name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Assigned Engineer
              </label>
              <Input
                value={form.assigned_to}
                onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Category
              </label>
              <Select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              >
                <option value="HVAC">HVAC</option>
                <option value="Electrical">Electrical</option>
                <option value="Plumbing">Plumbing</option>
                <option value="Elevator">Elevator</option>
                <option value="Security">Security</option>
                <option value="General">General</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Priority
              </label>
              <Select
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: e.target.value })}
              >
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Est. Cost ($)
              </label>
              <Input
                type="number"
                min={0}
                value={form.estimated_cost}
                onChange={(e) => setForm({ ...form, estimated_cost: Number(e.target.value) })}
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Details
            </label>
            <Textarea
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Creating..." : "Create Ticket"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Communication Thread Modal */}
      <Dialog
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? `${selected.ticket_number}: ${selected.title}` : "Ticket Communication"}
        description={selected ? `${selected.property_name} • Assigned to ${selected.assigned_to}` : ""}
        maxWidthClass="max-w-2xl"
      >
        {selected && (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-50 p-4 border border-slate-100 text-sm text-slate-700">
              <div className="flex items-center gap-2 mb-2">
                <Wrench className="h-4 w-4 text-blue-600" />
                <Badge variant={statusVariant(selected.priority)}>{selected.priority}</Badge>
                <Badge variant={statusVariant(selected.status)}>{selected.status}</Badge>
                <span className="text-xs font-semibold text-slate-500">
                  Est. {formatCurrency(selected.estimated_cost)}
                </span>
              </div>
              {selected.description || "No additional description."}
            </div>

            <div className="space-y-2.5 max-h-64 overflow-y-auto">
              {(selected.messages || []).map((msg, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-slate-200/80 bg-white p-3 text-sm"
                >
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="font-bold text-slate-900">{msg.sender}</span>
                    <span className="text-slate-400">{formatDateTime(msg.timestamp)}</span>
                  </div>
                  <p className="text-slate-600">{msg.text}</p>
                </div>
              ))}
            </div>

            <form onSubmit={handleSendMessage} className="flex gap-2">
              <Input
                placeholder="Post an update for the customer or field technician..."
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
              />
              <Button type="submit" disabled={sendingReply || !replyText.trim()}>
                <Send className="h-4 w-4" />
                Post
              </Button>
            </form>
          </div>
        )}
      </Dialog>
    </div>
  );
}
