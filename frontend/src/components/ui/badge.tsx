import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold transition-colors",
  {
    variants: {
      variant: {
        default: "bg-blue-50 text-blue-700 border border-blue-200/80",
        indigo: "bg-indigo-50 text-indigo-700 border border-indigo-200/80",
        success: "bg-emerald-50 text-emerald-700 border border-emerald-200/80",
        warning: "bg-amber-50 text-amber-700 border border-amber-200/80",
        danger: "bg-rose-50 text-rose-700 border border-rose-200/80",
        neutral: "bg-slate-100 text-slate-700 border border-slate-200/80",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export function statusVariant(status: string): BadgeProps["variant"] {
  const s = status.toLowerCase();
  if (["active", "occupied", "connected", "indexed", "approved", "completed", "resolved", "success"].includes(s)) {
    return "success";
  }
  if (["pending", "pending_approval", "awaiting_approval", "onboarding", "leasing", "in_progress", "assigned", "medium", "processing"].includes(s)) {
    return "warning";
  }
  if (["critical", "high", "at_risk", "rejected", "failed", "disconnected", "escalated"].includes(s)) {
    return "danger";
  }
  if (["paused", "inactive", "closed", "low", "draft"].includes(s)) {
    return "neutral";
  }
  return "default";
}
