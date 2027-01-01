"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Building2,
  CheckCircle2,
  Cpu,
  CreditCard,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Plug,
  Rocket,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserCircle,
  Users,
  Wrench,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

const NAV_GROUPS = [
  {
    label: "Operations",
    items: [
      { href: "/dashboard", label: "Executive Dashboard", icon: LayoutDashboard, perm: "dashboard.view" },
      { href: "/customers", label: "Customers", icon: Users, perm: "customers.view" },
      { href: "/properties", label: "Properties", icon: Building2, perm: "properties.view" },
      { href: "/maintenance", label: "Maintenance & Support", icon: Wrench, perm: "tickets.view" },
    ],
  },
  {
    label: "AI & Knowledge",
    items: [
      { href: "/assistant", label: "AI Assistant", icon: Sparkles, perm: "assistant.use" },
      { href: "/agents", label: "AI Agent Management", icon: Cpu, perm: "agents.view" },
      { href: "/knowledge", label: "Knowledge Base", icon: BookOpen, perm: "knowledge.view" },
    ],
  },
  {
    label: "Automation & Governance",
    items: [
      { href: "/workflows", label: "Workflow Automation", icon: GitBranch, perm: "workflows.view" },
      { href: "/approvals", label: "Approval Centre", icon: CheckCircle2, perm: "approvals.view" },
      { href: "/integrations", label: "Integrations", icon: Plug, perm: "integrations.view" },
      { href: "/observability", label: "Observability & Evals", icon: Activity, perm: "analytics.view" },
      { href: "/enterprise", label: "Enterprise Config & Flags", icon: SlidersHorizontal, perm: "settings.manage" },
      { href: "/billing", label: "Billing & Subscription", icon: CreditCard, perm: "settings.manage" },
      { href: "/analytics", label: "Analytics & Reports", icon: BarChart3, perm: "analytics.view" },
      { href: "/settings", label: "Admin Settings", icon: Settings, perm: "users.view" },
    ],
  },
  {
    label: "Account",
    items: [
      { href: "/onboarding", label: "Onboarding & Pilot", icon: Rocket, perm: "" },
      { href: "/profile", label: "Profile & Security", icon: UserCircle, perm: "" },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout, hasPermission } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const SidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200">
      <div className="flex h-16 items-center justify-between px-5 border-b border-slate-100">
        <Link href="/dashboard" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl enterprise-gradient text-white shadow-sm">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-extrabold tracking-tight text-slate-900 leading-none">
              PropertyOps <span className="text-blue-600">AI</span>
            </p>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mt-0.5">
              Enterprise Platform
            </p>
          </div>
        </Link>
        <button
          type="button"
          className="lg:hidden rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
          onClick={() => setMobileOpen(false)}
          aria-label="Close menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        {NAV_GROUPS.map((group) => {
          const visibleItems = group.items.filter(
            (item) => !item.perm || hasPermission(item.perm)
          );
          if (visibleItems.length === 0) return null;
          return (
            <div key={group.label}>
              <p className="px-3 mb-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                {group.label}
              </p>
              <div className="space-y-1">
                {visibleItems.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={cn(
                        "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-all",
                        active
                          ? "bg-gradient-to-r from-blue-50 to-indigo-50 text-blue-700 border border-blue-200/70 shadow-xs"
                          : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                      )}
                    >
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          active ? "text-blue-600" : "text-slate-400"
                        )}
                      />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="border-t border-slate-100 p-4">
        <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-3 border border-slate-200/70">
          <Link href="/profile" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full enterprise-gradient text-white text-xs font-bold">
            {(user?.full_name || "U")
              .split(" ")
              .map((n) => n[0])
              .join("")
              .slice(0, 2)
              .toUpperCase()}
          </Link>
          <Link href="/profile" className="min-w-0 flex-1">
            <p className="text-sm font-bold text-slate-900 truncate">
              {user?.full_name || "Enterprise User"}
            </p>
            <p className="text-xs text-slate-500 truncate capitalize">
              {(user?.role || "member").replaceAll("_", " ")}
            </p>
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white hover:text-rose-600 transition-colors cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-50/70 flex">
      <aside className="hidden lg:block w-68 shrink-0 sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/35 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] h-full">
            {SidebarContent}
          </div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 backdrop-blur-md px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs font-semibold text-slate-500">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              <span>Tenant Isolated • RBAC Active</span>
              <span className="text-slate-300">•</span>
              <Badge variant="indigo" className="capitalize">
                {(user?.role || "member").replaceAll("_", " ")}
              </Badge>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {hasPermission("assistant.use") && (
              <Link
                href="/assistant"
                className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100/80 transition-colors"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Ask AI Assistant
              </Link>
            )}
            {hasPermission("approvals.view") && (
              <Link
                href="/approvals"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              >
                <CheckCircle2 className="h-3.5 w-3.5 text-indigo-600" />
                Approvals
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1600px] w-full mx-auto animate-fade-in">
          {children}
        </main>
      </div>
    </div>
  );
}
