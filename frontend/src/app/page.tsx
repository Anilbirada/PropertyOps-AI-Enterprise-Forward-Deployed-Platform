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
  Play,
  Plug,
  ShieldCheck,
  Sparkles,
  Wrench,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Textarea } from "@/components/ui/input";
import { Hero3DCanvas } from "@/components/explainer/Hero3DCanvas";
import { ExplainerPlayerModal } from "@/components/explainer/ExplainerPlayer";

const AI_AGENTS = [
  {
    name: "Customer Support Agent",
    tag: "SLA Triage",
    problem: "High-volume tenant questions & delayed replies",
    desc: "Understands tenant intent, retrieves policy context, and prepares grounded answers or escalations.",
  },
  {
    name: "Knowledge Retrieval Agent",
    tag: "Cited RAG",
    problem: "Scattered leases, SOPs & compliance manuals",
    desc: "Searches indexed PDF, DOCX, TXT, CSV, and XLSX documents to return exact page-level citations.",
  },
  {
    name: "Maintenance Triage Agent",
    tag: "Urgency & Drafts",
    problem: "Unstructured repair complaints & slow dispatch",
    desc: "Classifies urgency and category, extracts property references, and prepares structured ticket drafts.",
  },
  {
    name: "Reporting Agent",
    tag: "Live Metrics",
    problem: "Manual spreadsheet consolidation for leaders",
    desc: "Aggregates authorized database KPIs into structured executive summaries without arbitrary SQL.",
  },
  {
    name: "Integration Assistant",
    tag: "Connector Sync",
    problem: "Disconnected CRM, ERP & messaging tools",
    desc: "Validates connector capabilities and prepares approved integration actions across 7 business systems.",
  },
];

const HOW_IT_WORKS_CHAIN = [
  "Customer Request",
  "AI Supervisor",
  "Specialized Agents",
  "Knowledge Retrieval",
  "Workflow Engine",
  "Human Approval",
  "Business Integration",
  "Final Result",
];

const BUSINESS_PROBLEMS = [
  { icon: Wrench, title: "Slow Maintenance Management", solution: "Automated triage classifies urgency and prepares vendor-ready ticket drafts." },
  { icon: BookOpen, title: "Unorganized Business Documents", solution: "Hybrid RAG turns PDFs, DOCX, CSV, and XLSX files into instant cited answers." },
  { icon: Bot, title: "Manual Customer Support", solution: "AI Assistant answers policy questions and escalates unresolved issues cleanly." },
  { icon: Plug, title: "Disconnected Software Systems", solution: "7 sandbox-ready connectors link Email, WhatsApp, CRM, ERP, Storage, Calendar, and Ticketing." },
  { icon: GitBranch, title: "Repetitive Admin Work", solution: "Visual React Flow DAG workflows automate routing, conditions, and follow-ups." },
  { icon: BarChart3, title: "Lack of Process Visibility", solution: "Observability Centre tracks traces, token costs, RAG evaluations, and alerts." },
];

const BUSINESS_VALUE = [
  "Faster access to verified business knowledge with source citations",
  "Structured, auditable workflows from complaint to approved resolution",
  "Reduced repetitive manual triage across property and support teams",
  "Complete visibility into AI agent performance, latency, and costs",
  "Human-in-the-loop governance blocking unauthorized self-approval",
  "Isolated multi-tenant SaaS architecture ready for enterprise rollout",
];

export default function LandingPage() {
  const [explainerOpen, setExplainerOpen] = useState(false);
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
            <a href="#product-tour" className="hover:text-blue-600 transition-colors">
              Product Tour
            </a>
            <a href="#how-it-works" className="hover:text-blue-600 transition-colors">
              How It Works
            </a>
            <a href="#ai-capabilities" className="hover:text-blue-600 transition-colors">
              AI Agents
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

      {/* SECTION 1 — HERO WITH LIVE 3D WEBGL LOOP */}
      <section className="relative overflow-hidden pt-12 pb-16 lg:pt-20 lg:pb-24">
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[620px] bg-[radial-gradient(ellipse_at_top,_rgba(37,99,235,0.10),_rgba(79,70,229,0.04)_45%,_transparent_75%)]" />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-6 text-center lg:text-left">
              <Badge variant="indigo" className="mb-5 px-4 py-1.5 text-xs">
                <Sparkles className="h-3.5 w-3.5" />
                Enterprise Forward-Deployed AI Platform
              </Badge>

              <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl leading-[1.1]">
                Turn Complex Business Operations Into{" "}
                <span className="enterprise-text-gradient">
                  Intelligent AI Workflows.
                </span>
              </h1>

              <p className="mt-5 text-base sm:text-lg text-slate-600 leading-relaxed max-w-xl mx-auto lg:mx-0">
                Connect business knowledge, specialized AI agents, workflow automation, and enterprise systems through one governed platform.
              </p>

              <div className="mt-8 flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-3.5">
                <Link href="/login" className="w-full sm:w-auto">
                  <Button size="lg" className="w-full px-7">
                    Explore Platform
                    <ArrowRight className="h-5 w-5" />
                  </Button>
                </Link>
                <Button
                  variant="outline"
                  size="lg"
                  className="w-full sm:w-auto px-7 border-blue-200 text-blue-700 hover:bg-blue-50"
                  onClick={() => setExplainerOpen(true)}
                >
                  <Play className="h-4 w-4 fill-blue-600 text-blue-600" />
                  Watch 90-Second Product Tour
                </Button>
              </div>

              <div className="mt-8 flex flex-wrap items-center justify-center lg:justify-start gap-x-6 gap-y-2.5 text-xs sm:text-sm font-semibold text-slate-500">
                <span className="flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-emerald-600" />
                  RBAC & Human Approvals
                </span>
                <span className="flex items-center gap-1.5">
                  <Zap className="h-4 w-4 text-blue-600" />
                  FastAPI + PostgreSQL + RLS
                </span>
                <span className="flex items-center gap-1.5">
                  <Cpu className="h-4 w-4 text-indigo-600" />
                  5 LangGraph AI Agents
                </span>
              </div>
            </div>

            {/* Live Seamless 3D WebGL Hero Visual */}
            <div className="lg:col-span-6">
              <div className="relative h-[340px] sm:h-[420px] rounded-3xl border border-slate-200/90 bg-gradient-to-br from-white via-blue-50/40 to-indigo-50/50 shadow-2xl shadow-blue-900/10 overflow-hidden">
                <Hero3DCanvas mode="hero" className="h-full w-full" />
                <div className="pointer-events-none absolute bottom-4 left-4 right-4 flex items-center justify-between rounded-2xl border border-white/80 bg-white/85 px-4 py-2.5 backdrop-blur-md shadow-sm">
                  <div className="text-xs font-semibold text-slate-700">
                    Interactive 3D Orchestration Loop · 5 Agents · Amber Approval Ring
                  </div>
                  <Badge variant="success">Live WebGL</Badge>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 2 — 90-SECOND CINEMATIC 3D PRODUCT EXPLAINER */}
      <section id="product-tour" className="py-16 bg-slate-50/70 border-y border-slate-100">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <Badge variant="indigo" className="mb-3">
              Interactive 3D Product Explainer · 1:30
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              See How PropertyOps AI Works in 90 Seconds
            </h2>
            <p className="mt-3 text-sm sm:text-base text-slate-600">
              Explore all 9 animated 3D scenes—from disconnected operations to RAG document intelligence, LangGraph agents, human approvals, and observability. Includes English narration, synced captions, and transcript.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setExplainerOpen(true)}
            className="group relative block w-full overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl shadow-blue-900/10 focus:outline-none focus:ring-4 focus:ring-blue-500/30"
            aria-label="Play 90-Second PropertyOps AI 3D Product Explainer"
          >
            <div className="relative aspect-video w-full overflow-hidden">
              <img
                src="/media/propertyops-3d-poster.jpg"
                alt="PropertyOps AI 3D Product Explainer Poster"
                className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.02]"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-slate-900/55 via-slate-900/10 to-transparent" />
              <div className="absolute inset-0 flex items-center justify-center">
                <span className="flex h-20 w-20 items-center justify-center rounded-full bg-white/95 text-blue-600 shadow-2xl transition-transform duration-300 group-hover:scale-110">
                  <Play className="h-8 w-8 ml-1 fill-blue-600" />
                </span>
              </div>
              <div className="absolute bottom-5 left-5 right-5 flex flex-wrap items-center justify-between gap-3 text-left text-white">
                <div>
                  <p className="text-xs font-bold uppercase tracking-widest text-cyan-200">
                    9 Animated 3D Scenes · Voiceover · CC Captions
                  </p>
                  <p className="text-lg sm:text-xl font-extrabold">
                    PropertyOps AI — Complete Platform Launch Tour
                  </p>
                </div>
                <span className="rounded-full bg-white/20 px-3.5 py-1.5 text-xs font-bold backdrop-blur-md">
                  1:30 · Interactive 3D
                </span>
              </div>
            </div>
          </button>
        </div>
      </section>

      {/* SECTION 3 — HOW IT WORKS (END-TO-END ARCHITECTURE) */}
      <section id="how-it-works" className="py-20 bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <Badge variant="default" className="mb-3">
              End-to-End Architecture
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              From Customer Request to Verified Business Outcome
            </h2>
          </div>

          <div className="mt-12 flex flex-wrap items-center justify-center gap-3">
            {HOW_IT_WORKS_CHAIN.map((step, idx) => (
              <React.Fragment key={step}>
                <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-center shadow-xs hover:border-blue-300 transition-colors">
                  <span className="text-[10px] font-bold text-blue-600">0{idx + 1}</span>
                  <p className="text-xs sm:text-sm font-bold text-slate-900">{step}</p>
                </div>
                {idx < HOW_IT_WORKS_CHAIN.length - 1 && (
                  <ArrowRight className="h-4 w-4 text-blue-400 hidden sm:block" />
                )}
              </React.Fragment>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 4 — AI AGENTS */}
      <section id="ai-capabilities" className="py-20 bg-slate-50/70 border-y border-slate-100">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <div className="max-w-2xl">
              <Badge variant="indigo" className="mb-3">
                LangGraph + RAG Multi-Agent Fleet
              </Badge>
              <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
                Five Specialized AI Agents Working in Concert
              </h2>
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
              <div key={a.name} className="surface-card rounded-2xl p-5 flex flex-col justify-between bg-white">
                <div>
                  <Badge variant="default" className="mb-3">
                    {a.tag}
                  </Badge>
                  <h3 className="text-base font-bold text-slate-900">{a.name}</h3>
                  <p className="mt-1.5 text-[11px] font-semibold text-amber-700">Solves: {a.problem}</p>
                  <p className="mt-2 text-xs text-slate-600 leading-relaxed">{a.desc}</p>
                </div>
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Implemented & Verified
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 5 — BUSINESS PROBLEMS WE SOLVE */}
      <section id="features" className="py-20 bg-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <Badge variant="default" className="mb-3">
              Business Problems We Solve
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Replacing Manual Bottlenecks with Governed Automation
            </h2>
          </div>

          <div className="mt-12 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {BUSINESS_PROBLEMS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="surface-card rounded-2xl p-6 bg-white">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-50 to-indigo-50 text-blue-600 border border-blue-100">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 text-lg font-bold text-slate-900">{item.title}</h3>
                  <p className="mt-2 text-sm text-slate-600 leading-relaxed">{item.solution}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* SECTION 6 — BUSINESS VALUE */}
      <section className="py-16 bg-slate-50/70 border-y border-slate-100">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-10">
            <Badge variant="success" className="mb-3">
              Enterprise Business Value
            </Badge>
            <h2 className="text-3xl font-extrabold tracking-tight text-slate-900">
              Built for Speed, Visibility, and Governance
            </h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {BUSINESS_VALUE.map((v) => (
              <div key={v} className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
                <span className="text-sm font-semibold text-slate-800">{v}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 7 — FINAL CTA */}
      <section className="py-20 bg-white">
        <div className="mx-auto max-w-4xl px-4 text-center">
          <div className="rounded-3xl enterprise-gradient p-10 sm:p-14 text-white shadow-xl">
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
              Ready to Make Your Business More Intelligent?
            </h2>
            <p className="mt-4 text-blue-100 text-base max-w-xl mx-auto">
              Launch your isolated workspace, run the internal pilot setup, or explore the 90-second 3D tour.
            </p>
            <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-4">
              <Link href="/register">
                <Button size="lg" className="bg-white text-blue-700 hover:bg-blue-50 px-8">
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline" className="border-white/40 text-white hover:bg-white/10 px-8">
                  Explore Platform
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Contact Section */}
      <section id="contact" className="py-20 bg-slate-50/60 border-t border-slate-100">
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
                Speak directly with our solutions engineering team to connect PropertyOps AI to your existing ERP, CRM, and enterprise document stores.
              </p>
              <div className="mt-8 space-y-4">
                {[
                  { icon: Mail, label: "Enterprise Desk", val: "enterprise-ops@propertyops.ai" },
                  { icon: Lock, label: "Security & Compliance", val: "Argon2id • RBAC • PostgreSQL RLS • Audit Logs" },
                  { icon: Globe, label: "Deployment Options", val: "Docker • AWS ECS Fargate Terraform • Hybrid" },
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
                  <h3 className="text-xl font-bold text-slate-900">Inquiry Received</h3>
                  <p className="mt-2 text-sm text-slate-600">
                    Our forward-deployed engineering team will reach out within 1 business day.
                  </p>
                  <Button variant="outline" className="mt-6" onClick={() => setContactSubmitted(false)}>
                    Send Another Inquiry
                  </Button>
                </div>
              ) : (
                <form onSubmit={handleContactSubmit} className="space-y-4">
                  <h3 className="text-lg font-bold text-slate-900">Request Enterprise Access</h3>
                  {contactError && (
                    <p className="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs font-semibold text-rose-700">
                      {contactError}
                    </p>
                  )}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1.5">Full Name *</label>
                      <Input placeholder="Victoria Sterling" value={contactName} onChange={(e) => setContactName(e.target.value)} required />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1.5">Work Email *</label>
                      <Input type="email" placeholder="name@company.com" value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} required />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Organization / REIT</label>
                    <Input placeholder="Apex Commercial REIT" value={contactCompany} onChange={(e) => setContactCompany(e.target.value)} />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Portfolio & Integration Goals *</label>
                    <Textarea placeholder="Tell us about your property portfolio, ERP/CRM stack, and AI automation goals..." value={contactMessage} onChange={(e) => setContactMessage(e.target.value)} required />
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
      <footer className="border-t border-slate-200 bg-white py-10">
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
            <Link href="/login" className="hover:text-blue-600">Sign In</Link>
            <Link href="/register" className="hover:text-blue-600">Register</Link>
            <a href="#product-tour" className="hover:text-blue-600">Product Tour</a>
            <a href="#ai-capabilities" className="hover:text-blue-600">AI Agents</a>
          </div>
          <p className="text-xs text-slate-400">
            © {new Date().getFullYear()} PropertyOps AI. All rights reserved.
          </p>
        </div>
      </footer>

      {/* Interactive 90-Second 3D Product Explainer Modal */}
      <ExplainerPlayerModal open={explainerOpen} onClose={() => setExplainerOpen(false)} />
    </div>
  );
}
