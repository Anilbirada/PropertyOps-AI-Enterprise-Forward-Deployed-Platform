"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Building, CheckCircle2, FileClock, Plus, Shield, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import {
  ErrorState,
  LoadingState,
  PaginationControls,
} from "@/components/common/states";

interface AdminUser {
  id: number;
  full_name: string;
  email: string;
  role: string;
  department: string;
  is_active: boolean;
  mfa_enabled: boolean;
  last_login?: string | null;
}

interface RoleDef {
  role: string;
  label: string;
  description: string;
  permissions: string[];
}

interface OrgSettings {
  org_name: string;
  domain: string;
  timezone: string;
  support_email: string;
  sso_enabled: boolean;
  mfa_required: boolean;
  session_timeout_mins: number;
  ai_auto_approve_threshold: number;
  data_retention_days: number;
}

interface AuditLogEntry {
  id: number;
  actor: string;
  actor_role: string;
  action: string;
  resource: string;
  details: string;
  ip_address: string;
  status: string;
  created_at: string;
}

export default function AdminSettingsPage() {
  const [tab, setTab] = useState<"users" | "roles" | "org" | "audit">("users");
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [roles, setRoles] = useState<RoleDef[]>([]);
  const [org, setOrg] = useState<OrgSettings | null>(null);
  const [audit, setAudit] = useState<{ items: AuditLogEntry[]; total: number; page: number; total_pages: number } | null>(null);
  const [auditPage, setAuditPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saveMessage, setSaveMessage] = useState("");

  const [createUserOpen, setCreateUserOpen] = useState(false);
  const [newUser, setNewUser] = useState({
    full_name: "",
    email: "",
    password: "",
    role: "operations_manager",
    department: "Operations",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [uRes, rRes, oRes, aRes] = await Promise.all([
        apiRequest<AdminUser[]>("/admin/users"),
        apiRequest<RoleDef[]>("/admin/roles"),
        apiRequest<OrgSettings>("/admin/organization"),
        apiRequest<{ items: AuditLogEntry[]; total: number; page: number; total_pages: number }>(
          `/admin/audit-logs?page=${auditPage}&page_size=12`
        ),
      ]);
      setUsers(uRes);
      setRoles(rRes);
      setOrg(oRes);
      setAudit(aRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load admin settings");
    } finally {
      setLoading(false);
    }
  }, [auditPage]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/admin/users", { method: "POST", body: JSON.stringify(newUser) });
      setCreateUserOpen(false);
      setNewUser({ full_name: "", email: "", password: "", role: "operations_manager", department: "Operations" });
      loadAll();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to create user");
    }
  };

  const toggleUserActive = async (u: AdminUser) => {
    await apiRequest(`/admin/users/${u.id}`, {
      method: "PUT",
      body: JSON.stringify({ is_active: !u.is_active }),
    });
    loadAll();
  };

  const saveOrgSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!org) return;
    setSaveMessage("");
    try {
      await apiRequest("/admin/organization", {
        method: "PUT",
        body: JSON.stringify(org),
      });
      setSaveMessage("Organization and security settings saved successfully.");
      loadAll();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to save settings");
    }
  };

  if (loading) return <LoadingState label="Loading enterprise administration..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Admin Settings
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage enterprise users, RBAC permissions, organization security policies, and immutable audit logs.
          </p>
        </div>
        {tab === "users" && (
          <Button onClick={() => setCreateUserOpen(true)}>
            <Plus className="h-4 w-4" />
            Provision User
          </Button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: "users", label: "User Management", icon: Users },
          { id: "roles", label: "Roles & Permissions", icon: Shield },
          { id: "org", label: "Organization & Security", icon: Building },
          { id: "audit", label: "Audit Logs", icon: FileClock },
        ].map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as typeof tab)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-all cursor-pointer ${
                active
                  ? "enterprise-gradient text-white shadow-sm"
                  : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-4 w-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* Tab 1: Users */}
      {tab === "users" && (
        <div className="surface-card rounded-2xl bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">User</th>
                  <th className="px-5 py-3.5">Role</th>
                  <th className="px-5 py-3.5">Department</th>
                  <th className="px-5 py-3.5">MFA</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/60">
                    <td className="px-5 py-4">
                      <p className="font-bold text-slate-900">{u.full_name}</p>
                      <p className="text-xs text-slate-500">{u.email}</p>
                    </td>
                    <td className="px-5 py-4">
                      <Badge variant="indigo" className="capitalize">
                        {u.role.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-5 py-4 text-slate-700">{u.department}</td>
                    <td className="px-5 py-4">
                      <Badge variant={u.mfa_enabled ? "success" : "neutral"}>
                        {u.mfa_enabled ? "Enabled" : "Not Set"}
                      </Badge>
                    </td>
                    <td className="px-5 py-4">
                      <Badge variant={u.is_active ? "success" : "danger"}>
                        {u.is_active ? "Active" : "Suspended"}
                      </Badge>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Button variant="outline" size="sm" onClick={() => toggleUserActive(u)}>
                        {u.is_active ? "Deactivate" : "Reactivate"}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 2: Roles */}
      {tab === "roles" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {roles.map((r) => (
            <div key={r.role} className="surface-card rounded-2xl bg-white p-6">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-base font-bold text-slate-900">{r.label}</h3>
                <Badge variant="indigo">{r.role}</Badge>
              </div>
              <p className="mt-2 text-sm text-slate-600">{r.description}</p>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {r.permissions.map((p) => (
                  <Badge key={p} variant="default">
                    {p}
                  </Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Tab 3: Organization & Security */}
      {tab === "org" && org && (
        <form onSubmit={saveOrgSettings} className="surface-card rounded-2xl bg-white p-6 space-y-5 max-w-3xl">
          {saveMessage && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              {saveMessage}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Organization Name
              </label>
              <Input
                value={org.org_name}
                onChange={(e) => setOrg({ ...org, org_name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Primary Domain
              </label>
              <Input
                value={org.domain}
                onChange={(e) => setOrg({ ...org, domain: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Support Email
              </label>
              <Input
                value={org.support_email}
                onChange={(e) => setOrg({ ...org, support_email: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                AI Auto-Approve Spend Threshold ($)
              </label>
              <Input
                type="number"
                value={org.ai_auto_approve_threshold}
                onChange={(e) =>
                  setOrg({ ...org, ai_auto_approve_threshold: Number(e.target.value) })
                }
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Session Timeout (minutes)
              </label>
              <Input
                type="number"
                value={org.session_timeout_mins}
                onChange={(e) =>
                  setOrg({ ...org, session_timeout_mins: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Audit Log Retention (days)
              </label>
              <Input
                type="number"
                value={org.data_retention_days}
                onChange={(e) =>
                  setOrg({ ...org, data_retention_days: Number(e.target.value) })
                }
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-6 pt-2">
            <label className="flex items-center gap-2 text-sm font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={org.sso_enabled}
                onChange={(e) => setOrg({ ...org, sso_enabled: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-blue-600"
              />
              Enforce Enterprise SAML SSO
            </label>
            <label className="flex items-center gap-2 text-sm font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={org.mfa_required}
                onChange={(e) => setOrg({ ...org, mfa_required: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-blue-600"
              />
              Require Multi-Factor Authentication (MFA)
            </label>
          </div>
          <div className="pt-2">
            <Button type="submit">Save Organization & Security Policies</Button>
          </div>
        </form>
      )}

      {/* Tab 4: Audit Logs */}
      {tab === "audit" && audit && (
        <div className="surface-card rounded-2xl bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Timestamp</th>
                  <th className="px-5 py-3.5">Actor</th>
                  <th className="px-5 py-3.5">Action</th>
                  <th className="px-5 py-3.5">Resource</th>
                  <th className="px-5 py-3.5">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {audit.items.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/60">
                    <td className="px-5 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {formatDateTime(l.created_at)}
                    </td>
                    <td className="px-5 py-3.5 font-semibold text-slate-900">
                      {l.actor}
                      <span className="block text-[11px] font-normal text-slate-400">
                        {l.actor_role}
                      </span>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge variant={statusVariant(l.status)}>{l.action}</Badge>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-slate-800">{l.resource}</td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">{l.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationControls
            page={audit.page}
            totalPages={audit.total_pages}
            total={audit.total}
            onPageChange={setAuditPage}
          />
        </div>
      )}

      {/* Provision User Modal */}
      <Dialog
        open={createUserOpen}
        onClose={() => setCreateUserOpen(false)}
        title="Provision Enterprise User"
        description="Create a new user account with assigned RBAC permissions."
      >
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
            <Input
              value={newUser.full_name}
              onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email *</label>
            <Input
              type="email"
              value={newUser.email}
              onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Temporary Password (min 8 chars) *
            </label>
            <Input
              type="password"
              value={newUser.password}
              onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
              required
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Role</label>
              <Select
                value={newUser.role}
                onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
              >
                <option value="admin">Platform Admin</option>
                <option value="operations_manager">Operations Manager</option>
                <option value="property_manager">Property Manager</option>
                <option value="analyst">AI & Business Analyst</option>
                <option value="support_agent">Support Specialist</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <Input
                value={newUser.department}
                onChange={(e) => setNewUser({ ...newUser, department: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateUserOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
