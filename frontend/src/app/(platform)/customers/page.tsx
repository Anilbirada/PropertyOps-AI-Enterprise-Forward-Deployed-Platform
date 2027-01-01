"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Building2, Edit3, Eye, Mail, Phone, Plus, Search, Trash2, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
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

interface Customer {
  id: number;
  name: string;
  company: string;
  email: string;
  phone: string;
  segment: string;
  status: string;
  tier: string;
  portfolio_value: number;
  properties_count: number;
  account_manager: string;
  notes: string;
  created_at: string;
}

interface PaginatedCustomers {
  items: Customer[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

const EMPTY_FORM = {
  name: "",
  company: "",
  email: "",
  phone: "",
  segment: "Enterprise",
  status: "active",
  tier: "Platinum",
  portfolio_value: 25000000,
  properties_count: 1,
  account_manager: "Sarah Jenkins",
  notes: "",
};

export default function CustomersPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("customers.manage");
  const [data, setData] = useState<PaginatedCustomers | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [segmentFilter, setSegmentFilter] = useState("all");
  const [page, setPage] = useState(1);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [viewing, setViewing] = useState<Customer | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "8",
      });
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (segmentFilter !== "all") params.set("segment", segmentFilter);
      const res = await apiRequest<PaginatedCustomers>(`/customers?${params.toString()}`);
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load customers");
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, segmentFilter]);

  useEffect(() => {
    const t = setTimeout(fetchCustomers, 200);
    return () => clearTimeout(t);
  }, [fetchCustomers]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setModalOpen(true);
  };

  const openEdit = (c: Customer) => {
    setEditing(c);
    setForm({
      name: c.name,
      company: c.company,
      email: c.email,
      phone: c.phone,
      segment: c.segment,
      status: c.status,
      tier: c.tier,
      portfolio_value: c.portfolio_value,
      properties_count: c.properties_count,
      account_manager: c.account_manager,
      notes: c.notes,
    });
    setFormError("");
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError("");
    if (form.name.trim().length < 2 || form.company.trim().length < 2 || !form.email.includes("@")) {
      setFormError("Please enter valid name, company, and email.");
      return;
    }
    setSaving(true);
    try {
      if (editing) {
        await apiRequest(`/customers/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify(form),
        });
      } else {
        await apiRequest("/customers", {
          method: "POST",
          body: JSON.stringify(form),
        });
      }
      setModalOpen(false);
      fetchCustomers();
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (c: Customer) => {
    if (!window.confirm(`Delete customer "${c.company}" (${c.name})?`)) return;
    try {
      await apiRequest(`/customers/${c.id}`, { method: "DELETE" });
      fetchCustomers();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Customer Management
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage enterprise REIT accounts, institutional profiles, and portfolio values.
          </p>
        </div>
        {canManage && (
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" />
            Add Customer
          </Button>
        )}
      </div>

      {/* Filters */}
      <div className="surface-card rounded-2xl p-4 flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <Input
            className="pl-10"
            placeholder="Search by contact name, company, email, or account manager..."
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
          <option value="active">Active</option>
          <option value="onboarding">Onboarding</option>
          <option value="at_risk">At Risk</option>
          <option value="inactive">Inactive</option>
        </Select>
        <Select
          className="md:w-48"
          value={segmentFilter}
          onChange={(e) => {
            setSegmentFilter(e.target.value);
            setPage(1);
          }}
        >
          <option value="all">All Segments</option>
          <option value="Enterprise">Enterprise</option>
          <option value="Commercial">Commercial</option>
          <option value="Residential REIT">Residential REIT</option>
          <option value="Institutional">Institutional</option>
        </Select>
      </div>

      {/* Table */}
      <div className="surface-card rounded-2xl overflow-hidden bg-white">
        {loading ? (
          <LoadingState label="Loading enterprise customers..." />
        ) : error ? (
          <div className="p-6">
            <ErrorState message={error} onRetry={fetchCustomers} />
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No matching customers"
              description="Try adjusting your search or filters, or create a new enterprise account."
              action={<Button onClick={openCreate}>Add Customer</Button>}
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Customer & Company</th>
                    <th className="px-5 py-3.5">Segment / Tier</th>
                    <th className="px-5 py-3.5">Portfolio Value</th>
                    <th className="px-5 py-3.5">Account Manager</th>
                    <th className="px-5 py-3.5">Status</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="px-5 py-4">
                        <p className="font-bold text-slate-900">{c.company}</p>
                        <p className="text-xs text-slate-500">
                          {c.name} • {c.email}
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <p className="font-medium text-slate-800">{c.segment}</p>
                        <Badge variant="indigo" className="mt-1">
                          {c.tier}
                        </Badge>
                      </td>
                      <td className="px-5 py-4">
                        <p className="font-bold text-slate-900">
                          {formatCurrency(c.portfolio_value)}
                        </p>
                        <p className="text-xs text-slate-500">
                          {c.properties_count} {c.properties_count === 1 ? "property" : "properties"}
                        </p>
                      </td>
                      <td className="px-5 py-4 text-slate-700 font-medium">
                        {c.account_manager}
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant={statusVariant(c.status)}>
                          {c.status.replace("_", " ")}
                        </Badge>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex items-center justify-end gap-1.5">
                          <Button
                            variant="ghost"
                            size="icon"
                            title="View Profile"
                            onClick={() => setViewing(c)}
                          >
                            <Eye className="h-4 w-4" />
                          </Button>
                          {canManage && (
                            <>
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Edit Customer"
                                onClick={() => openEdit(c)}
                              >
                                <Edit3 className="h-4 w-4" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Delete Customer"
                                className="text-rose-600 hover:text-rose-700 hover:bg-rose-50"
                                onClick={() => handleDelete(c)}
                              >
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </>
                          )}
                        </div>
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

      {/* Create/Edit Modal */}
      <Dialog
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Customer Account" : "Add Enterprise Customer"}
        description="All changes persist immediately to the PropertyOps AI database."
      >
        <form onSubmit={handleSave} className="space-y-4">
          {formError && (
            <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700">
              {formError}
            </p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Primary Contact Name *
              </label>
              <Input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Company / Organization *
              </label>
              <Input
                value={form.company}
                onChange={(e) => setForm({ ...form, company: e.target.value })}
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Work Email *
              </label>
              <Input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Phone
              </label>
              <Input
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Segment
              </label>
              <Select
                value={form.segment}
                onChange={(e) => setForm({ ...form, segment: e.target.value })}
              >
                <option value="Enterprise">Enterprise</option>
                <option value="Commercial">Commercial</option>
                <option value="Residential REIT">Residential REIT</option>
                <option value="Institutional">Institutional</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Tier
              </label>
              <Select
                value={form.tier}
                onChange={(e) => setForm({ ...form, tier: e.target.value })}
              >
                <option value="Platinum">Platinum</option>
                <option value="Gold">Gold</option>
                <option value="Standard">Standard</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Status
              </label>
              <Select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
              >
                <option value="active">Active</option>
                <option value="onboarding">Onboarding</option>
                <option value="at_risk">At Risk</option>
                <option value="inactive">Inactive</option>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Portfolio Value ($)
              </label>
              <Input
                type="number"
                min={0}
                value={form.portfolio_value}
                onChange={(e) =>
                  setForm({ ...form, portfolio_value: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Properties Count
              </label>
              <Input
                type="number"
                min={0}
                value={form.properties_count}
                onChange={(e) =>
                  setForm({ ...form, properties_count: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Account Manager
              </label>
              <Input
                value={form.account_manager}
                onChange={(e) =>
                  setForm({ ...form, account_manager: e.target.value })
                }
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Operational Notes
            </label>
            <Textarea
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : editing ? "Save Changes" : "Create Customer"}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Profile Modal */}
      <Dialog
        open={Boolean(viewing)}
        onClose={() => setViewing(null)}
        title={viewing?.company || "Customer Profile"}
        description="Enterprise account profile and portfolio metadata"
      >
        {viewing && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={statusVariant(viewing.status)}>{viewing.status}</Badge>
              <Badge variant="indigo">{viewing.tier} Tier</Badge>
              <Badge variant="default">{viewing.segment}</Badge>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 rounded-xl bg-slate-50 p-4 border border-slate-100 text-sm">
              <div className="flex items-center gap-2.5">
                <Users className="h-4 w-4 text-blue-600" />
                <div>
                  <p className="text-xs text-slate-500">Primary Contact</p>
                  <p className="font-semibold text-slate-900">{viewing.name}</p>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <Mail className="h-4 w-4 text-blue-600" />
                <div>
                  <p className="text-xs text-slate-500">Email</p>
                  <p className="font-semibold text-slate-900">{viewing.email}</p>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <Phone className="h-4 w-4 text-blue-600" />
                <div>
                  <p className="text-xs text-slate-500">Phone</p>
                  <p className="font-semibold text-slate-900">{viewing.phone || "—"}</p>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <Building2 className="h-4 w-4 text-blue-600" />
                <div>
                  <p className="text-xs text-slate-500">Portfolio Value</p>
                  <p className="font-semibold text-slate-900">
                    {formatCurrency(viewing.portfolio_value)} ({viewing.properties_count} properties)
                  </p>
                </div>
              </div>
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">
                Account Notes
              </p>
              <p className="text-sm text-slate-600 leading-relaxed">
                {viewing.notes || "No operational notes recorded."}
              </p>
            </div>
            <p className="text-xs text-slate-400">
              Account Manager: {viewing.account_manager} • Created {formatDateTime(viewing.created_at)}
            </p>
          </div>
        )}
      </Dialog>
    </div>
  );
}
