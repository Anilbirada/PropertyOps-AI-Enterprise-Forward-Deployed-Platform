# Agent Specifications — PropertyOps AI (Phase 5)

| Agent Slug | Display Name | Primary Responsibilities | Required RBAC Permissions |
|---|---|---|---|
| `customer-support-agent` | Customer Support Agent | Identify intent, retrieve property context & knowledge, recommend escalation, generate support summary, hand off faults to Maintenance Triage. | `properties.view`, `knowledge.view`, `tickets.view` |
| `knowledge-retrieval-agent` | Knowledge Retrieval Agent | Query Phase 4 Hybrid RAG with org isolation, return source & page citations, flag insufficient evidence without fabricating. | `knowledge.view` |
| `maintenance-triage-agent` | Maintenance Triage Agent | Classify category & urgency, extract property/customer refs, prepare structured ticket draft (NO auto-write or vendor dispatch). | `tickets.view`, `tickets.create`, `properties.view` |
| `reporting-agent` | Reporting Agent | Aggregate authorized business KPIs without arbitrary SQL; separate verified database data from AI-generated interpretations. | `analytics.view` |
| `integration-agent` | Integration Assistant | Validate CRM, ERP, Email, WhatsApp, S3, and BMS connector availability and provide safe guidance (NO unrestricted external calls). | `integrations.view` |
