"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, History, KeyRound, MonitorSmartphone, ShieldCheck, Trash2, User } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/states";

interface SessionItem {
  id: number;
  session_id: string;
  ip_address: string;
  user_agent: string;
  is_revoked: boolean;
  expires_at: string;
  last_active_at: string;
}

interface LoginHistoryItem {
  id: number;
  email: string;
  ip_address: string;
  success: boolean;
  failure_reason: string;
  created_at: string;
}

export default function ProfileSecurityPage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [department, setDepartment] = useState(user?.department || "");
  const [mfaEnabled, setMfaEnabled] = useState(user?.mfa_enabled || false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [history, setHistory] = useState<LoginHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadSecurityData = useCallback(async () => {
    setLoading(true);
    try {
      const [sRes, hRes] = await Promise.all([
        apiRequest<SessionItem[]>("/auth/sessions"),
        apiRequest<LoginHistoryItem[]>("/auth/login-history"),
      ]);
      setSessions(sRes);
      setHistory(hRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load security records");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSecurityData();
  }, [loadSecurityData]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      await apiRequest("/auth/profile", {
        method: "PUT",
        body: JSON.stringify({ full_name: fullName, department, mfa_enabled: mfaEnabled }),
      });
      await refreshUser();
      setMessage("Profile and security preferences updated.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage("");
    setError("");
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    try {
      await apiRequest("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setMessage("Password changed and re-hashed with Argon2id.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Password change failed");
    }
  };

  const revokeSession = async (sessionId: string) => {
    await apiRequest(`/auth/sessions/${sessionId}`, { method: "DELETE" });
    loadSecurityData();
  };

  if (loading) return <LoadingState label="Loading account security & active sessions..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
          Profile & Account Security
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Manage your profile, Argon2id password, active JWT sessions, login history, and RBAC permissions.
        </p>
      </div>

      {message && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-700">
          <CheckCircle2 className="h-4 w-4" />
          {message}
        </div>
      )}
      {error && <ErrorState message={error} onRetry={loadSecurityData} />}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Profile Details */}
        <form onSubmit={handleSaveProfile} className="surface-card rounded-2xl bg-white p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <User className="h-5 w-5 text-blue-600" />
            <h2 className="text-lg font-bold text-slate-900">Account Profile</h2>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
            <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
            <Input value={department} onChange={(e) => setDepartment(e.target.value)} />
          </div>
          <label className="flex items-center gap-2.5 text-sm font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={mfaEnabled}
              onChange={(e) => setMfaEnabled(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-600"
            />
            Enable Multi-Factor Authentication (MFA)
          </label>
          <Button type="submit">Save Profile</Button>
        </form>

        {/* Change Password */}
        <form onSubmit={handleChangePassword} className="surface-card rounded-2xl bg-white p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <KeyRound className="h-5 w-5 text-indigo-600" />
            <h2 className="text-lg font-bold text-slate-900">Change Password</h2>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Current Password</label>
            <Input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              New Password (min 8 characters)
            </label>
            <Input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>
          <Button type="submit" variant="outline">Update Password</Button>
        </form>
      </div>

      {/* Role & Effective Permissions */}
      <div className="surface-card rounded-2xl bg-white p-6">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-600" />
            <h2 className="text-lg font-bold text-slate-900">Assigned Role & Effective Permissions</h2>
          </div>
          <Badge variant="indigo" className="capitalize">
            {(user?.role || "").replaceAll("_", " ")}
          </Badge>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(user?.permissions || []).map((p) => (
            <Badge key={p} variant="default">
              {p}
            </Badge>
          ))}
        </div>
      </div>

      {/* Active Sessions */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center gap-2">
          <MonitorSmartphone className="h-5 w-5 text-blue-600" />
          <h2 className="text-lg font-bold text-slate-900">Active & Recent Sessions</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Session ID</th>
                <th className="px-5 py-3">IP Address</th>
                <th className="px-5 py-3">Last Active</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td className="px-5 py-3 font-mono text-xs text-slate-700">{s.session_id.slice(0, 12)}…</td>
                  <td className="px-5 py-3 text-slate-700">{s.ip_address}</td>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatDateTime(s.last_active_at)}</td>
                  <td className="px-5 py-3">
                    <Badge variant={s.is_revoked ? "danger" : "success"}>
                      {s.is_revoked ? "Revoked" : "Active"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3 text-right">
                    {!s.is_revoked && (
                      <Button variant="ghost" size="sm" className="text-rose-600" onClick={() => revokeSession(s.session_id)}>
                        <Trash2 className="h-3.5 w-3.5" />
                        Revoke
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Login History */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center gap-2">
          <History className="h-5 w-5 text-indigo-600" />
          <h2 className="text-lg font-bold text-slate-900">Login History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Timestamp</th>
                <th className="px-5 py-3">IP Address</th>
                <th className="px-5 py-3">Outcome</th>
                <th className="px-5 py-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatDateTime(h.created_at)}</td>
                  <td className="px-5 py-3 text-slate-700">{h.ip_address}</td>
                  <td className="px-5 py-3">
                    <Badge variant={statusVariant(h.success ? "success" : "failed")}>
                      {h.success ? "Success" : "Failed"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-600">
                    {h.failure_reason || "Authenticated"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
