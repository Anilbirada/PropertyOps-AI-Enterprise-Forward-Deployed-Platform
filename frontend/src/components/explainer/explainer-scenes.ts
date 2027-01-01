export interface ExplainerScene {
  id: number;
  startSec: number;
  endSec: number;
  label: string;
  headline: string;
  subline: string;
  voiceover: string;
  accentColor: string;
  mode:
    | "problem"
    | "platform"
    | "agents"
    | "rag"
    | "workflow"
    | "approval"
    | "integrations"
    | "monitoring"
    | "reveal";
  calloutTags: string[];
}

export const EXPLAINER_DURATION_SEC = 90;

export const EXPLAINER_SCENES: ExplainerScene[] = [
  {
    id: 1,
    startSec: 0,
    endSec: 10,
    label: "01 · The Problem",
    headline: "Business Operations Are More Complex Than Ever.",
    subline: "Disconnected tools, scattered leases, and manual triage slow down every decision.",
    voiceover:
      "Businesses manage customers, properties, documents and daily operations across disconnected systems. Manual processes slow down decisions and create operational challenges.",
    accentColor: "#64748b",
    mode: "problem",
    calloutTags: ["Scattered Documents", "Manual Triage", "Delayed Responses"],
  },
  {
    id: 2,
    startSec: 10,
    endSec: 19,
    label: "02 · PropertyOps AI",
    headline: "Meet PropertyOps AI.",
    subline: "One unified, multi-tenant command center for modern enterprise operations.",
    voiceover:
      "PropertyOps AI brings business information, intelligent automation and AI-powered operations together in one platform.",
    accentColor: "#2563eb",
    mode: "platform",
    calloutTags: ["Next.js 15 + FastAPI", "PostgreSQL + RLS", "Unified Platform"],
  },
  {
    id: 3,
    startSec: 19,
    endSec: 34,
    label: "03 · AI Agent Fleet",
    headline: "Specialized AI Agents. One Intelligent Platform.",
    subline: "LangGraph supervisor coordinates five specialized agents with RBAC tool checks.",
    voiceover:
      "Specialized AI agents understand customer requests, retrieve business knowledge, classify maintenance issues, prepare reports and coordinate integrations.",
    accentColor: "#4f46e5",
    mode: "agents",
    calloutTags: [
      "Customer Support Agent",
      "Knowledge Retrieval Agent",
      "Maintenance Triage Agent",
      "Reporting Agent",
      "Integration Assistant",
    ],
  },
  {
    id: 4,
    startSec: 34,
    endSec: 44,
    label: "04 · RAG Intelligence",
    headline: "Your Business Knowledge. Instantly Searchable.",
    subline: "Upload PDF, DOCX, TXT, CSV, or XLSX → Extract → Chunk → Embed → Cited Answer.",
    voiceover:
      "Our document intelligence engine transforms business documents into searchable knowledge, enabling accurate, source-grounded AI responses.",
    accentColor: "#06b6d4",
    mode: "rag",
    calloutTags: ["Hybrid Retrieval", "384-Dim Embeddings", "Page-Level Citations"],
  },
  {
    id: 5,
    startSec: 44,
    endSec: 55,
    label: "05 · Workflow Engine",
    headline: "From Manual Tasks to Intelligent Automation.",
    subline: "Visual React Flow DAG turns complaints into triaged, auditable workflows.",
    voiceover:
      "PropertyOps AI transforms business requests into structured workflows, connecting intelligent decisions with real operational processes.",
    accentColor: "#2563eb",
    mode: "workflow",
    calloutTags: ["9 Node Types", "Conditional Branching", "Retries & Timeouts"],
  },
  {
    id: 6,
    startSec: 55,
    endSec: 64,
    label: "06 · Human Approval",
    headline: "Human Control. AI-Powered Execution.",
    subline: "High-risk actions pause for authorized review with separation of duties.",
    voiceover:
      "Human approval keeps people in control of important business decisions while AI handles the repetitive work.",
    accentColor: "#f59e0b",
    mode: "approval",
    calloutTags: ["10 Risk Policies", "Anti-Self-Approval", "Workflow Resume"],
  },
  {
    id: 7,
    startSec: 64,
    endSec: 73,
    label: "07 · Integrations",
    headline: "Connect Your Existing Business Systems.",
    subline: "Encrypted vault + idempotent adapters (Sandbox mode ready for live OAuth).",
    voiceover:
      "Connect your business applications and systems through controlled integrations, allowing information and approved operations to flow across your organization.",
    accentColor: "#0ea5e9",
    mode: "integrations",
    calloutTags: ["Email & WhatsApp", "CRM & ERP", "Storage, Calendar & Tickets"],
  },
  {
    id: 8,
    startSec: 73,
    endSec: 82,
    label: "08 · Observability",
    headline: "Complete Visibility. Better Business Decisions.",
    subline: "Correlated traces, Prometheus metrics, RAG evaluations, cost & alerts.",
    voiceover:
      "Monitor AI performance, workflows, integrations and business operations from a centralized management dashboard.",
    accentColor: "#4f46e5",
    mode: "monitoring",
    calloutTags: ["Langfuse Bridge", "Prometheus + Grafana", "Deduplicated Alerts"],
  },
  {
    id: 9,
    startSec: 82,
    endSec: 90,
    label: "09 · PropertyOps AI",
    headline: "PropertyOps AI",
    subline: "Intelligence. Automation. Enterprise Operations.",
    voiceover:
      "PropertyOps AI. Turning complex business operations into intelligent, connected workflows.",
    accentColor: "#2563eb",
    mode: "reveal",
    calloutTags: ["Multi-Tenant SaaS", "Role-Based Governance", "Launch Ready"],
  },
];

export function getSceneAtTime(timeSec: number): ExplainerScene {
  for (const scene of EXPLAINER_SCENES) {
    if (timeSec >= scene.startSec && timeSec < scene.endSec) {
      return scene;
    }
  }
  return EXPLAINER_SCENES[EXPLAINER_SCENES.length - 1];
}
