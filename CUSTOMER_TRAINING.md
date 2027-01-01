# PropertyOps AI — Customer Training & Role Guides (Phase 10)

## Role-Based Quick Start
- **Organization Administrator:** Start at `/onboarding` to verify all 7 milestones (or click **Initialize Internal Pilot**). Manage users/roles in `/settings`, connectors in `/integrations`, governance policies in `/approvals`, and system telemetry in `/observability`.
- **Property Manager:** Manage assets in `/properties`, customers in `/customers`, tickets in `/maintenance`, workflows in `/workflows`, and review assigned approvals in `/approvals`.
- **Support Agent:** Handle tenant tickets in `/maintenance`, answer policy questions with citations via `/assistant`, and review KB documents in `/knowledge`.
- **Customer / Tenant:** Submit maintenance requests in `/maintenance`, track ticket status, and manage account security in `/profile`.

## AI Assistant & Document Upload Guide
1. Navigate to `/knowledge` and upload PDF, DOCX, TXT, CSV, or XLSX files.
2. Wait until status reads `indexed` (chunked and embedded into organization-scoped vector storage).
3. Open `/assistant` (or `/agents`) to ask natural-language questions and verify source citations & page references.
4. For high-risk actions, review the proposed action JSON in `/approvals`, check the confirmation checkbox, and Approve or Reject.
