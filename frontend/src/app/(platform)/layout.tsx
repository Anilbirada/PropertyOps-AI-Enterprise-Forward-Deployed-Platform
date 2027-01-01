"use client";

import React, { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { LoadingState } from "@/components/common/states";

const ROUTE_PERMISSIONS: Record<string, string> = {
  "/dashboard": "dashboard.view",
  "/customers": "customers.view",
  "/properties": "properties.view",
  "/maintenance": "tickets.view",
  "/assistant": "assistant.use",
  "/agents": "agents.view",
  "/knowledge": "knowledge.view",
  "/workflows": "workflows.view",
  "/approvals": "approvals.view",
  "/integrations": "integrations.view",
  "/analytics": "analytics.view",
  "/settings": "users.view",
};

export default function PlatformLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, loading, hasPermission } = useAuth();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login?reason=session_expired");
      return;
    }
    if (!loading && user) {
      const matchedPrefix = Object.keys(ROUTE_PERMISSIONS).find(
        (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
      );
      if (matchedPrefix && !hasPermission(ROUTE_PERMISSIONS[matchedPrefix])) {
        router.replace("/unauthorized");
      }
    }
  }, [loading, user, pathname, hasPermission, router]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-white flex items-center justify-center">
        <LoadingState label="Verifying enterprise session & RBAC permissions..." />
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}
