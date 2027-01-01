"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Building2, FileText, MapPin, Plus, Search, Trash2, UserCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatCurrency } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PaginationControls,
} from "@/components/common/states";

interface PropertyItem {
  id: number;
  name: string;
  code: string;
  property_type: string;
  address: string;
  city: string;
  country: string;
  status: string;
  units_total: number;
  occupancy_rate: number;
  monthly_revenue: number;
  owner_name: string;
  owner_email: string;
  tenant_name: string;
  tenant_email: string;
  image_url: string;
  documents: Array<{ name: string; type: string; uploaded_at: string; size: string }>;
  amenities: string[];
}

interface PaginatedProperties {
  items: PropertyItem[];
  total: number;
  page: number;
  total_pages: number;
}

const INITIAL_PROP = {
  name: "",
  code: "",
  property_type: "Commercial Office",
  address: "",
  city: "",
  country: "United States",
  status: "occupied",
  units_total: 20,
  occupancy_rate: 95,
  monthly_revenue: 180000,
  owner_name: "",
  owner_email: "",
  tenant_name: "",
  tenant_email: "",
  image_url: "",
};

export default function PropertiesPage() {
  const { hasPermission } = useAuth();
  const canCreate = hasPermission("properties.create");
  const canDelete = hasPermission("properties.delete");
  const [data, setData] = useState<PaginatedProperties | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("all");
  const [page, setPage] = useState(1);

  const [selected, setSelected] = useState<PropertyItem | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(INITIAL_PROP);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const loadProperties = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "6" });
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (typeFilter !== "all") params.set("property_type", typeFilter);
      const res = await apiRequest<PaginatedProperties>(`/properties?${params.toString()}`);
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load properties");
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, typeFilter]);

  useEffect(() => {
    const t = setTimeout(loadProperties, 200);
    return () => clearTimeout(t);
  }, [loadProperties]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError("");
    if (form.name.trim().length < 2 || form.code.trim().length < 2) {
      setFormError("Property name and unique code are required.");
      return;
    }
    setSaving(true);
    try {
      await apiRequest("/properties", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setCreateOpen(false);
      setForm(INITIAL_PROP);
      loadProperties();
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Failed to create property");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (p: PropertyItem) => {
    if (!window.confirm(`Remove property "${p.name}" (${p.code})?`)) return;
    try {
      await apiRequest(`/properties/${p.id}`, { method: "DELETE" });
      setSelected(null);
      loadProperties();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Property Management
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Portfolio asset directory with occupancy telemetry, owner/tenant details, and document vaults.
          </p>
        </div>
        {canCreate && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Property
          </Button>
        )}
      </div>

      {/* Filters */}
      <div className="surface-card rounded-2xl p-4 flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <Input
            className="pl-10"
            placeholder="Search by property name, code, city, owner, or tenant..."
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
          <option value="occupied">Occupied</option>
          <option value="leasing">Leasing</option>
          <option value="under_maintenance">Under Maintenance</option>
          <option value="available">Available</option>
        </Select>
        <Select
          className="md:w-48"
          value={typeFilter}
          onChange={(e) => {
            setTypeFilter(e.target.value);
            setPage(1);
          }}
        >
          <option value="all">All Asset Types</option>
          <option value="Commercial Office">Commercial Office</option>
          <option value="Mixed-Use">Mixed-Use</option>
          <option value="Industrial">Industrial</option>
          <option value="Residential Tower">Residential Tower</option>
        </Select>
      </div>

      {loading ? (
        <LoadingState label="Loading property portfolio..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadProperties} />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No properties found"
          description="Add a property asset or broaden your filter selection."
          action={<Button onClick={() => setCreateOpen(true)}>Add Property</Button>}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
            {data.items.map((p) => (
              <div
                key={p.id}
                className="surface-card rounded-2xl overflow-hidden bg-white flex flex-col"
              >
                <div className="relative h-44 bg-slate-100 overflow-hidden">
                  {p.image_url ? (
                    <img
                      src={p.image_url}
                      alt={p.name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center text-slate-400">
                      <Building2 className="h-10 w-10" />
                    </div>
                  )}
                  <div className="absolute top-3 left-3 flex items-center gap-2">
                    <Badge variant={statusVariant(p.status)} className="bg-white/95 backdrop-blur-xs">
                      {p.status.replace("_", " ")}
                    </Badge>
                  </div>
                  <span className="absolute top-3 right-3 rounded-lg bg-white/95 px-2.5 py-1 text-xs font-bold text-slate-800 shadow-xs">
                    {p.code}
                  </span>
                </div>

                <div className="p-5 flex-1 flex flex-col justify-between">
                  <div>
                    <p className="text-xs font-semibold text-blue-600">
                      {p.property_type}
                    </p>
                    <h3 className="mt-1 text-lg font-bold text-slate-900">
                      {p.name}
                    </h3>
                    <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                      <MapPin className="h-3.5 w-3.5 shrink-0" />
                      {p.address}, {p.city}
                    </p>

                    <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center border border-slate-100">
                      <div>
                        <p className="text-[10px] font-semibold uppercase text-slate-400">
                          Occupancy
                        </p>
                        <p className="text-sm font-extrabold text-slate-900">
                          {p.occupancy_rate}%
                        </p>
                      </div>
                      <div>
                        <p className="text-[10px] font-semibold uppercase text-slate-400">
                          Units
                        </p>
                        <p className="text-sm font-extrabold text-slate-900">
                          {p.units_total}
                        </p>
                      </div>
                      <div>
                        <p className="text-[10px] font-semibold uppercase text-slate-400">
                          Rev / Mo
                        </p>
                        <p className="text-sm font-extrabold text-blue-600">
                          {formatCurrency(p.monthly_revenue)}
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
                    <span className="text-xs text-slate-500 truncate">
                      Owner: <strong className="text-slate-700">{p.owner_name || "—"}</strong>
                    </span>
                    <Button size="sm" variant="outline" onClick={() => setSelected(p)}>
                      Inspect Asset
                    </Button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="surface-card rounded-2xl bg-white">
            <PaginationControls
              page={data.page}
              totalPages={data.total_pages}
              total={data.total}
              onPageChange={setPage}
            />
          </div>
        </>
      )}

      {/* Property Details Modal */}
      <Dialog
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.name || "Property Details"}
        description={selected ? `${selected.code} • ${selected.address}, ${selected.city}` : ""}
        maxWidthClass="max-w-2xl"
      >
        {selected && (
          <div className="space-y-5">
            {selected.image_url && (
              <img
                src={selected.image_url}
                alt={selected.name}
                className="h-52 w-full rounded-xl object-cover border border-slate-200"
              />
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-100 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-slate-400 flex items-center gap-1.5">
                  <UserCheck className="h-3.5 w-3.5 text-blue-600" />
                  Owner Information
                </p>
                <p className="mt-1.5 font-bold text-slate-900">{selected.owner_name || "Not assigned"}</p>
                <p className="text-xs text-slate-500">{selected.owner_email || "—"}</p>
              </div>
              <div className="rounded-xl border border-slate-100 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase text-slate-400 flex items-center gap-1.5">
                  <Building2 className="h-3.5 w-3.5 text-indigo-600" />
                  Primary Tenant
                </p>
                <p className="mt-1.5 font-bold text-slate-900">{selected.tenant_name || "Available"}</p>
                <p className="text-xs text-slate-500">{selected.tenant_email || "—"}</p>
              </div>
            </div>

            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                Attached Property Documents ({selected.documents?.length || 0})
              </p>
              {selected.documents && selected.documents.length > 0 ? (
                <div className="space-y-2">
                  {selected.documents.map((doc, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between rounded-xl border border-slate-200/80 px-3.5 py-2.5 text-sm"
                    >
                      <div className="flex items-center gap-2.5">
                        <FileText className="h-4 w-4 text-blue-600" />
                        <span className="font-semibold text-slate-800">{doc.name}</span>
                      </div>
                      <span className="text-xs text-slate-500">
                        {doc.type} • {doc.size}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">No documents attached yet.</p>
              )}
            </div>

            <div className="flex justify-between items-center pt-3 border-t border-slate-100">
              {canDelete ? (
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={() => handleDelete(selected)}
                >
                  <Trash2 className="h-4 w-4" />
                  Delete Property
                </Button>
              ) : (
                <span />
              )}
              <Button variant="outline" onClick={() => setSelected(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Dialog>

      {/* Create Property Modal */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Register Enterprise Property"
        description="Add a commercial, industrial, or residential asset to your portfolio."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700">
              {formError}
            </p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Property Name *
              </label>
              <Input
                placeholder="Vanguard Tower West"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Asset Code *
              </label>
              <Input
                placeholder="PROP-AUS-009"
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })}
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Street Address *
              </label>
              <Input
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                City *
              </label>
              <Input
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Property Type
              </label>
              <Select
                value={form.property_type}
                onChange={(e) => setForm({ ...form, property_type: e.target.value })}
              >
                <option value="Commercial Office">Commercial Office</option>
                <option value="Mixed-Use">Mixed-Use</option>
                <option value="Industrial">Industrial</option>
                <option value="Residential Tower">Residential Tower</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Occupancy (%)
              </label>
              <Input
                type="number"
                min={0}
                max={100}
                value={form.occupancy_rate}
                onChange={(e) => setForm({ ...form, occupancy_rate: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Monthly Revenue ($)
              </label>
              <Input
                type="number"
                min={0}
                value={form.monthly_revenue}
                onChange={(e) => setForm({ ...form, monthly_revenue: Number(e.target.value) })}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Owner Name
              </label>
              <Input
                value={form.owner_name}
                onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Tenant Name
              </label>
              <Input
                value={form.tenant_name}
                onChange={(e) => setForm({ ...form, tenant_name: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Registering..." : "Create Property"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
