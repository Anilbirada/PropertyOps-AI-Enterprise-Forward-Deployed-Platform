"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Circle,
  FlaskConical,
  MessageSquareHeart,
  RefreshCw,
  Rocket,
  Send,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/states";

interface OnboardingStep {
  key: string;
  title: string;
  completed: boolean;
  detail: string;
  href: string;
}

interface OnboardingStatus {
  organization_id: number;
  organization_name: string;
  completed_steps: number;
  total_steps: number;
  progress_pct: number;
  workflows_configured: number;
  steps: OnboardingStep[];
}

interface PilotFeedbackItem {
  id: number;
  user_name: string;
  ease_of_use: number;
  ai_usefulness: number;
  retrieval_quality: number;
  workflow_effectiveness: number;
  integration_reliability: number;
  performance_rating: number;
  issues_reported?: string;
  improvement_suggestions?: string;
  created_at?: string;
}

export default function OnboardingPage() {
  const [status, setStatus] = useState<OnboardingStatus | null>(null);
  const [feedbackList, setFeedbackList] = useState<PilotFeedbackItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [seeding, setSeeding] = useState(false);

  // Feedback form
  const [easeOfUse, setEaseOfUse] = useState("4");
  const [aiUsefulness, setAiUsefulness] = useState("4");
  const [retrievalQuality, setRetrievalQuality] = useState("4");
  const [workflowEffectiveness, setWorkflowEffectiveness] = useState("4");
  const [integrationReliability, setIntegrationReliability] = useState("4");
  const [performanceRating, setPerformanceRating] = useState("4");
  const [issues, setIssues] = useState("");
  const [suggestions, setSuggestions] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [st, fb] = await Promise.all([
        apiRequest<OnboardingStatus>("/onboarding/status"),
        apiRequest<{ feedback: PilotFeedbackItem[] }>("/onboarding/feedback"),
      ]);
      setStatus(st);
      setFeedbackList(fb.feedback);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load onboarding status");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleInitPilot = async () => {
    setSeeding(true);
    setBanner(null);
    try {
      const res = await apiRequest<{
        internal_pilot: boolean;
        simulated_integrations: boolean;
        resources_created: string[];
        integrations_seeded: number;
      }>("/onboarding/pilot-seed", { method: "POST" });
      setBanner({
        type: "success",
        text: `Internal pilot environment ready (${res.resources_created.length} new resource(s), ${res.integrations_seeded} sandbox connectors). Simulated integrations are clearly labeled.`,
      });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to initialize internal pilot" });
    } finally {
      setSeeding(false);
    }
  };

  const handleSubmitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setBanner(null);
    try {
      await apiRequest("/onboarding/feedback", {
        method: "POST",
        body: JSON.stringify({
          ease_of_use: Number(easeOfUse),
          ai_usefulness: Number(aiUsefulness),
          retrieval_quality: Number(retrievalQuality),
          workflow_effectiveness: Number(workflowEffectiveness),
          integration_reliability: Number(integrationReliability),
          performance_rating: Number(performanceRating),
          issues_reported: issues.trim(),
          improvement_suggestions: suggestions.trim(),
        }),
      });
      setIssues("");
      setSuggestions("");
      setBanner({ type: "success", text: "Pilot & UAT feedback recorded securely." });
      await loadAll();
    } catch (err: unknown) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to submit feedback" });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !status) return <LoadingState label="Loading Organization Onboarding & Pilot Workspace..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 border border-blue-200 px-3 py-1 text-xs font-semibold text-blue-700 mb-2">
            <Rocket className="h-3.5 w-3.5" /> Phase 10 · Customer Onboarding, Internal Pilot & UAT
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">Onboarding & Pilot Launchpad</h1>
          <p className="text-slate-600 mt-1 text-sm">
            Guided organization setup, isolated internal pilot provisioning (sandbox connectors), and structured UAT feedback.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={loadAll}>
            <RefreshCw className="h-4 w-4 mr-1.5" /> Refresh
          </Button>
          <Button onClick={handleInitPilot} disabled={seeding}>
            <FlaskConical className="h-4 w-4 mr-1.5" /> {seeding ? "Provisioning Pilot..." : "Initialize Internal Pilot"}
          </Button>
        </div>
      </div>

      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm font-medium flex items-center justify-between ${
            banner.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-red-50 border-red-200 text-red-800"
          }`}
        >
          <span>{banner.text}</span>
          <button onClick={() => setBanner(null)} className="text-xs underline ml-4">
            Dismiss
          </button>
        </div>
      )}

      {/* Progress Bar Card */}
      {status && (
        <div className="rounded-2xl bg-white border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold text-slate-900">{status.organization_name}</h2>
              <p className="text-xs text-slate-500">
                Completed {status.completed_steps} of {status.total_steps} onboarding milestones · {status.workflows_configured} workflow(s) configured
              </p>
            </div>
            <Badge variant={status.progress_pct >= 100 ? "success" : "indigo"}>{status.progress_pct}% Complete</Badge>
          </div>

          <div className="w-full h-3 rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-blue-600 to-indigo-600 transition-all duration-500"
              style={{ width: `${status.progress_pct}%` }}
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
            {status.steps.map((step) => (
              <Link
                key={step.key}
                href={step.href}
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 hover:border-blue-300 hover:bg-blue-50/30 transition-colors"
              >
                <div className="flex items-center gap-3">
                  {step.completed ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" />
                  ) : (
                    <Circle className="h-5 w-5 text-slate-300 shrink-0" />
                  )}
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{step.title}</div>
                    <div className="text-xs text-slate-500">{step.detail}</div>
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400" />
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Pilot & UAT Feedback Form */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form onSubmit={handleSubmitFeedback} className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <MessageSquareHeart className="h-5 w-5 text-blue-600" />
            <h3 className="text-base font-bold text-slate-900">Submit Internal Pilot / UAT Feedback</h3>
          </div>
          <p className="text-xs text-slate-500">
            Feedback is stored securely per organization and is never used for model training without authorization.
          </p>

          <div className="grid grid-cols-2 gap-3">
            {[
              { label: "Ease of Use (1-5)", val: easeOfUse, set: setEaseOfUse },
              { label: "AI Usefulness (1-5)", val: aiUsefulness, set: setAiUsefulness },
              { label: "RAG Retrieval Quality (1-5)", val: retrievalQuality, set: setRetrievalQuality },
              { label: "Workflow Effectiveness (1-5)", val: workflowEffectiveness, set: setWorkflowEffectiveness },
              { label: "Integration Reliability (1-5)", val: integrationReliability, set: setIntegrationReliability },
              { label: "Performance Rating (1-5)", val: performanceRating, set: setPerformanceRating },
            ].map((field) => (
              <div key={field.label}>
                <label className="text-xs font-semibold text-slate-600">{field.label}</label>
                <Select value={field.val} onChange={(e) => field.set(e.target.value)}>
                  {["1", "2", "3", "4", "5"].map((n) => (
                    <option key={n} value={n}>
                      {n} / 5
                    </option>
                  ))}
                </Select>
              </div>
            ))}
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-600">Reported Issues / Defects</label>
            <Textarea
              rows={2}
              value={issues}
              onChange={(e) => setIssues(e.target.value)}
              placeholder="Describe any broken button, slow screen, or incorrect citation..."
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-600">Improvement Suggestions</label>
            <Textarea
              rows={2}
              value={suggestions}
              onChange={(e) => setSuggestions(e.target.value)}
              placeholder="Share prioritization feedback for post-launch iterations..."
            />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            <Send className="h-4 w-4 mr-1.5" /> {submitting ? "Submitting..." : "Submit UAT Feedback"}
          </Button>
        </form>

        <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-3">
          <h3 className="text-base font-bold text-slate-900">Recorded Pilot Feedback ({feedbackList.length})</h3>
          <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
            {feedbackList.map((f) => (
              <div key={f.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900">{f.user_name}</span>
                  <span className="text-slate-400">{f.created_at ? formatDateTime(f.created_at) : ""}</span>
                </div>
                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  <span className="bg-white border border-slate-200 px-2 py-0.5 rounded">UX: {f.ease_of_use}/5</span>
                  <span className="bg-white border border-slate-200 px-2 py-0.5 rounded">AI: {f.ai_usefulness}/5</span>
                  <span className="bg-white border border-slate-200 px-2 py-0.5 rounded">RAG: {f.retrieval_quality}/5</span>
                  <span className="bg-white border border-slate-200 px-2 py-0.5 rounded">WF: {f.workflow_effectiveness}/5</span>
                </div>
                {f.issues_reported && <div className="text-rose-700">Issue: {f.issues_reported}</div>}
                {f.improvement_suggestions && <div className="text-slate-600">Suggestion: {f.improvement_suggestions}</div>}
              </div>
            ))}
            {feedbackList.length === 0 && (
              <div className="text-center text-xs text-slate-500 py-10">
                No pilot feedback submitted yet for this organization.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
