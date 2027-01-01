"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Bot,
  Building2,
  CheckCircle2,
  Cpu,
  GitBranch,
  Globe,
  Lock,
  Mail,
  Plug,
  ShieldCheck,
  Sparkles,
  Wrench,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Textarea } from "@/components/ui/input";

const FEATURES = [
  {
    icon: Building2,
    title: "Unified Portfolio Command",
    desc: "Manage commercial towers, industrial hubs, and residential REIT portfolios with real-time occupancy, lease vaults, and owner/tenant visibility.",
  },
  {
    icon: Wrench,
    title: "Autonomous Maintenance Triage",
    desc: "Auto-classify incoming BMS alerts and tenant tickets against SLA policies, dispatch vendors, and track communication end-to-end.",
  },
  {
    icon: GitBranch,
    title: "Human-in-the-Loop Workflows",
    desc: "Automate lease renewals and repair approvals with configurable spend thresholds, reviewer queues, and immutable audit trails.",
  },
  {
    icon: BookOpen,
    title: "Verified Enterprise RAG",
    desc: "Upload PDF leases, SOPs, and compliance manuals for instant grounded question answering with exact document and page citations.",
  },
  {
    icon: Plug,
    title: "ERP, CRM & Messaging Mesh",
    desc: "Bi-directional integrations with Salesforce CRM, SAP S/4HANA ERP, Microsoft 365 Email, WhatsApp Business, and S3 Document Storage.",
  },
  {
    icon: BarChart3,
    title: "Executive Intelligence & Exports",
    desc: "Live API-backed KPI dashboards covering portfolio revenue, AI agent latency, workflow throughput, and one-click CSV reporting.",
  },
];

const AI_AGENTS = [
  {
    name: "Customer Support Agent",
    tag: "SLA Triage",
    desc: "Triages tenant requests, classifies urgency against policy SLAs, and drafts grounded responses.",
  },
  {
    name: "Knowledge Retrieval Agent",
    tag: "Cited RAG",
    desc: "Searches indexed lease agreements and SOP PDFs to return exact clause citations.",
  },
  {
    name: "Workflow Automation Agent",
    tag: "Orchestration",
    desc: "Routes high-value maintenance spend to the Approval Centre and assigns operational tasks.",
  },
  {
    name: "Integration Agent",
    tag: "Connector Sync",
    desc: "Synchronizes accounts, purchase orders, and alerts across CRM, ERP, Email, and WhatsApp.",
  },
  {
    name: "Reporting Agent",
    tag: "Board Briefs",
    desc: "Aggregates occupancy, maintenance cost, and AI performance into executive summaries.",
  },
];

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Connect Portfolios & Knowledge",
    desc: "Sync your CRM/ERP data and upload master leases, HVAC manuals, and SLA policies into the encrypted Knowledge Base.",
  },
  {
    step: "02",
    title: "Deploy 5 Specialized AI Agents",
    desc: "Activate LangGraph-orchestrated agents that monitor tickets, answer policy questions with citations, and execute workflows.",
  },
  {
    step: "03",
    title: "Govern with Approval Centre",
    desc: "Keep humans in control of high-value spend and escalations with role-based approvals and SOC 2-ready audit logs.",
  },
];

export default function LandingPage() {
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactCompany, setContactCompany] = useState("");
  const [contactMessage, setContactMessage] = useState("");
  const [contactSubmitted, setContactSubmitted] = useState(false);
  const [contactError, setContactError] = useState("");

  const handleContactSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setContactError("");
    if (!contactName.trim() || !contactEmail.includes("@") || !contactMessage.trim()) {
      setContactError("Please enter your name, a valid work email, and your inquiry.");
      return;
    }
    setContactSubmitted(true);
    setContactName("");
    setContactEmail("");
    setContactCompany("");
    setContactMessage("");
  };

  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Top Navigation */}
      <header className="sticky top-0 z-40 border-b border-slate-100 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-18 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl enterprise-gradient text-white shadow-sm">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-extrabold tracking-tight text-slate-900 whitespace-nowrap">
                PropertyOps <span className="text-blue-600">AI</span>
              </span>
              <span className="hidden sm:block text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                Forward Deployed Platform
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-8 text-sm font-semibold text-slate-600">
            <a href="#features" className="hover:text-blue-600 transition-colors">
              Features
            </a>
            <a href="#ai-capabilities" className="hover:text-blue-600 transition-colors">
              AI Agents
            </a>
            <a href="#how-it-works" className="hover:text-blue-600 transition-colors">
              How It Works
            </a>
            <a href="#contact" className="hover:text-blue-600 transition-colors">
              Contact
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <Link href="/login">
              <Button variant="ghost" size="sm">
                Sign In
              </Button>
            </Link>
            <Link href="/register">
              <Button size="sm">
                Launch Platform
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-16 pb-24 lg:pt-24 lg:pb-32">
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[540px] bg-[radial-gradient(ellipse_at_top,_rgba(37,99,235,0.10),_rgba(79,70,229,0.04)_45%,_transparent_75%)]" />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-4xl text-center">
            <Badge variant="indigo" className="mb-6 px-4 py-1.5 text-xs">
              <Sparkles className="h-3.5 w-3.5" />
              Enterprise Forward-Deployed AI for Real Estate & Property Operations
            </Badge>

            <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl leading-[1.1]">
              Autonomous Property Operations,{" "}
              <span className="enterprise-text-gradient">
                Governed for the Enterprise
              </span>
            </h1>

            <p className="mx-auto mt-6 max-w-2xl text-lg text-slate-600 leading-relaxed">
              PropertyOps AI unifies portfolio management, RAG document intelligence, five specialized LangGraph AI agents, and human-in-the-loop approval workflows into one modern command center.
            </p>

            <div className="mt-9 flex flex-col sm:flex-row items-center justify-center gap-4">
              <Link href="/login">
                <Button size="lg" className="w-full sm:w-auto px-8">
                  Open Executive Platform
                  <ArrowRight className="h-5 w-5" />
                </Button>
              </Link>
              <Link href="/register">
                <Button variant="outline" size="lg" className="w-full sm:w-auto px-8">
                  Create Enterprise Account
                </Button>
              </Link>
            </div>

            <div className="mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 text-sm font-semibold text-slate-500">
              <span className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
                Role-Based Access & Audit Trails
              </span>
              <span className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-blue-600" />
                Real-Time FastAPI + PostgreSQL
              </span>
              <span className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-indigo-600" />
                5 Production LangGraph AI Agents
              </span>
            </div>
          </div>

          {/* Enterprise Platform Visual Preview Card */}
          <div className="mt-16 rounded-3xl border border-slate-200/90 bg-white p-3 sm:p-5 shadow-2xl shadow-blue-900/5">
            <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-5 sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-4 pb-6 border-b border-slate-200/80">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
                    Live Operational Architecture
                  </p>
                  <h2 className="text-xl font-bold text-slate-900 mt-1">
                    End-to-End Forward-Deployed Command Center
                  </h2>
                </div>
                <Badge variant="success">All 14 Enterprise Modules Operational</Badge>
              </div>
              <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  { label: "Portfolio & CRM", val: "Multi-REIT", sub: "Customers, Assets & Leases", color: "text-blue-600 bg-blue-50" },
                  { label: "AI Agent Fleet", val: "5 Agents", sub: "Support, RAG, Workflow, Sync, Reports", color: "text-indigo-600 bg-indigo-50" },
                  { label: "Approval Centre", val: "HITL Gates", sub: "Spend Policies & Full Audit Logs", color: "text-emerald-600 bg-emerald-50" },
                  { label: "Integrations", val: "6 Connectors", sub: "CRM, ERP, Email, WhatsApp, S3, BMS", color: "text-violet-600 bg-violet-50" },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs"
                  >
                    <span className={`inline-block rounded-lg px-2.5 py-1 text-xs font-bold ${item.color}`}>
                      {item.label}
                    </span>
                    <p className="mt-3 text-2xl font-extrabold text-slate-900">
                      {item.val}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">{item.sub}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features & Benefits */}
      <section id="features" className="py-20 bg-slate-50/60 border-y border-slate-100">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <Badge variant="default" className="mb-3">
              Enterprise Capabilities
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Built for Modern Real Estate & Facility Teams
            </h2>
            <p className="mt-4 text-base text-slate-600">
              Every module is engineered with clean workflows, validated forms, real API telemetry, and zero operational clutter.
            </p>
          </div>

          <div className="mt-14 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="surface-card rounded-2xl p-6 bg-white"
                >
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-blue-50 to-indigo-50 text-blue-600 border border-blue-100">
                    <Icon className="h-6 w-6" />
                  </div>
                  <h3 className="mt-5 text-lg font-bold text-slate-900">
                    {f.title}
                  </h3>
                  <p className="mt-2 text-sm text-slate-600 leading-relaxed">
                    {f.desc}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* AI Capabilities Section */}
      <section id="ai-capabilities" className="py-20 bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <div className="max-w-2xl">
              <Badge variant="indigo" className="mb-3">
                LangGraph + RAG Multi-Agent Fleet
              </Badge>
              <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
                Five Specialized AI Agents Working in Concert
              </h2>
              <p className="mt-3 text-base text-slate-600">
                Execute agents on demand, inspect step-by-step execution traces, and escalate sensitive conversations to human specialists at any time.
              </p>
            </div>
            <Link href="/login">
              <Button variant="outline">
                Explore Agent Console
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>

          <div className="mt-12 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-5">
            {AI_AGENTS.map((a) => (
              <div
                key={a.name}
                className="surface-card rounded-2xl p-5 flex flex-col justify-between bg-white"
              >
                <div>
                  <Badge variant="default" className="mb-3">
                    {a.tag}
                  </Badge>
                  <h3 className="text-base font-bold text-slate-900">
                    {a.name}
                  </h3>
                  <p className="mt-2 text-xs text-slate-600 leading-relaxed">
                    {a.desc}
                  </p>
                </div>
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Production Ready
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-20 bg-slate-50/70 border-y border-slate-100">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <Badge variant="default" className="mb-3">
              Forward-Deployed Methodology
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              From Onboarding to Autonomous Operations in 3 Steps
            </h2>
          </div>

          <div className="mt-14 grid grid-cols-1 md:grid-cols-3 gap-8">
            {HOW_IT_WORKS.map((item) => (
              <div key={item.step} className="surface-card rounded-2xl p-7 bg-white">
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl enterprise-gradient text-white text-sm font-extrabold shadow-sm">
                  {item.step}
                </span>
                <h3 className="mt-5 text-xl font-bold text-slate-900">
                  {item.title}
                </h3>
                <p className="mt-2.5 text-sm text-slate-600 leading-relaxed">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Contact Section */}
      <section id="contact" className="py-20 bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
            <div>
              <Badge variant="indigo" className="mb-3">
                Enterprise Deployment Team
              </Badge>
              <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
                Schedule a Forward-Deployed Architecture Review
              </h2>
              <p className="mt-4 text-base text-slate-600 leading-relaxed">
                Speak directly with our solutions engineering team to connect PropertyOps AI to your existing ERP, CRM, BMS telemetry, and enterprise document stores.
              </p>

              <div className="mt-8 space-y-4">
                {[
                  { icon: Mail, label: "Enterprise Desk", val: "enterprise-ops@propertyops.ai" },
                  { icon: Lock, label: "Security & Compliance", val: "SOC 2 Type II • RBAC • Immutable Audit Logs" },
                  { icon: Globe, label: "Deployment Options", val: "Dedicated Cloud, VPC, or Hybrid On-Premise" },
                ].map((row) => {
                  const Icon = row.icon;
                  return (
                    <div key={row.label} className="flex items-start gap-3.5">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="text-sm font-bold text-slate-900">{row.label}</p>
                        <p className="text-sm text-slate-500">{row.val}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="surface-card rounded-2xl p-6 sm:p-8 bg-white">
              {contactSubmitted ? (
                <div className="py-10 text-center">
                  <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                    <CheckCircle2 className="h-7 w-7" />
                  </div>
                  <h3 className="text-xl font-bold text-slate-900">
                    Inquiry Received
                  </h3>
                  <p className="mt-2 text-sm text-slate-600">
                    Our forward-deployed engineering team will reach out within 1 business day.
                  </p>
                  <Button
                    variant="outline"
                    className="mt-6"
                    onClick={() => setContactSubmitted(false)}
                  >
                    Send Another Inquiry
                  </Button>
                </div>
              ) : (
                <form onSubmit={handleContactSubmit} className="space-y-4">
                  <h3 className="text-lg font-bold text-slate-900">
                    Request Enterprise Access
                  </h3>
                  {contactError && (
                    <p className="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs font-semibold text-rose-700">
                      {contactError}
                    </p>
                  )}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                        Full Name *
                      </label>
                      <Input
                        placeholder="Victoria Sterling"
                        value={contactName}
                        onChange={(e) => setContactName(e.target.value)}
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                        Work Email *
                      </label>
                      <Input
                        type="email"
                        placeholder="name@company.com"
                        value={contactEmail}
                        onChange={(e) => setContactEmail(e.target.value)}
                        required
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Organization / REIT
                    </label>
                    <Input
                      placeholder="Apex Commercial REIT"
                      value={contactCompany}
                      onChange={(e) => setContactCompany(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                      Portfolio & Integration Goals *
                    </label>
                    <Textarea
                      placeholder="Tell us about your property portfolio, ERP/CRM stack, and AI automation goals..."
                      value={contactMessage}
                      onChange={(e) => setContactMessage(e.target.value)}
                      required
                    />
                  </div>
                  <Button type="submit" className="w-full" size="lg">
                    Request Architecture Briefing
                  </Button>
                </form>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-slate-50/70 py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg enterprise-gradient text-white">
              <Bot className="h-4 w-4" />
            </div>
            <span className="text-sm font-bold text-slate-900">
              PropertyOps AI – Enterprise Forward Deployed Platform
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-6 text-xs font-semibold text-slate-500">
            <Link href="/login" className="hover:text-blue-600">
              Sign In
            </Link>
            <Link href="/register" className="hover:text-blue-600">
              Register
            </Link>
            <a href="#features" className="hover:text-blue-600">
              Platform Modules
            </a>
            <a href="#ai-capabilities" className="hover:text-blue-600">
              AI Architecture
            </a>
          </div>
          <p className="text-xs text-slate-400">
            © {new Date().getFullYear()} PropertyOps AI. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}
