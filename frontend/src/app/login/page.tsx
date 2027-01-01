"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Bot, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [sessionNotice, setSessionNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      if (params.get("reason") === "session_expired") {
        setSessionNotice("Your session has expired or requires authentication. Please sign in again.");
      }
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!email.includes("@") || password.length < 6) {
      setError("Please enter a valid enterprise email and password.");
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDevAdmin = () => {
    setEmail("admin@propertyops.ai");
    setPassword("Admin@123");
    setError("");
  };

  return (
    <div className="min-h-screen bg-slate-50/70 flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md">
        <Link href="/" className="flex items-center justify-center gap-2.5 mb-8">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl enterprise-gradient text-white shadow-md">
            <Bot className="h-6 w-6" />
          </div>
          <div>
            <p className="text-xl font-extrabold text-slate-900 leading-none">
              PropertyOps <span className="text-blue-600">AI</span>
            </p>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mt-0.5">
              Enterprise Platform
            </p>
          </div>
        </Link>

        <div className="surface-card rounded-2xl bg-white p-7 sm:p-8">
          <div className="text-center mb-6">
            <Badge variant="default" className="mb-3">
              <ShieldCheck className="h-3.5 w-3.5" />
              JWT Role-Based Access
            </Badge>
            <h1 className="text-2xl font-extrabold text-slate-900">
              Sign in to your workspace
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">
              Authenticate against the PropertyOps AI FastAPI backend.
            </p>
          </div>

          {sessionNotice && (
            <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-800">
              {sessionNotice}
            </div>
          )}

          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Enterprise Email
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <Input
                  type="email"
                  className="pl-10"
                  placeholder="admin@propertyops.ai"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-semibold text-slate-700">
                  Password
                </label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-semibold text-blue-600 hover:text-blue-700"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <Input
                  type="password"
                  className="pl-10"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
            </div>

            <Button type="submit" className="w-full" size="lg" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign In"}
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          <div className="mt-6 rounded-xl border border-blue-100 bg-blue-50/60 p-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-xs font-bold text-blue-900">
                  Development Seed Account
                </p>
                <p className="text-xs text-blue-700 mt-0.5">
                  admin@propertyops.ai / Admin@123
                </p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={fillDevAdmin}>
                Fill Credentials
              </Button>
            </div>
          </div>

          <p className="mt-6 text-center text-sm text-slate-500">
            Need an enterprise account?{" "}
            <Link href="/register" className="font-bold text-blue-600 hover:text-blue-700">
              Register here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
