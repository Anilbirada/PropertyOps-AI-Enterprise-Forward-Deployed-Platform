"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function UnauthorizedPage() {
  return (
    <div className="min-h-screen bg-slate-50/70 flex items-center justify-center p-6">
      <div className="surface-card rounded-2xl bg-white p-8 sm:p-10 max-w-md w-full text-center">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 border border-rose-100">
          <ShieldAlert className="h-8 w-8" />
        </div>
        <h1 className="text-2xl font-extrabold text-slate-900">
          Access Restricted (403)
        </h1>
        <p className="mt-2.5 text-sm text-slate-600 leading-relaxed">
          Your current enterprise role does not have permission to access this module. Contact your Organization Admin if you require elevated access.
        </p>
        <div className="mt-7 flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link href="/dashboard" className="w-full sm:w-auto">
            <Button className="w-full">
              <ArrowLeft className="h-4 w-4" />
              Return to Dashboard
            </Button>
          </Link>
          <Link href="/profile" className="w-full sm:w-auto">
            <Button variant="outline" className="w-full">
              View My Permissions
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
