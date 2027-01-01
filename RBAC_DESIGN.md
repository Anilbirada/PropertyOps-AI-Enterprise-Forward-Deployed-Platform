# RBAC Design — PropertyOps AI (Phase 3)

## 1. Enterprise Roles (5 Roles)

| Role Key | Display Label | Scope & Responsibilities |
|---|---|---|
| `platform_super_admin` | Platform Super Admin | Full platform administration, cross-organization management (`/api/v1/admin/organizations`), platform config, system monitoring. |
| `org_admin` | Organization Admin | Manage own organization, users, role permissions & org overrides, properties, customers, workflows, approvals, integrations, analytics. |
| `property_manager` | Property Manager | Manage assigned properties (view/create/update), customers, maintenance tickets, knowledge base, AI assistant, analytics. Cannot delete properties or manage org users/settings. |
| `support_agent` | Support Agent | View permitted customers & properties, create/assign/manage support tickets, view knowledge base, use AI assistant & escalate issues. |
| `customer` | Customer / Tenant | Access own profile & security settings, view permitted properties, create maintenance requests, track and message **only their own tickets** (strict IDOR enforcement). |

## 2. Granular Permission Matrix

Permissions are stored in `permissions`, mapped to roles in `role_permissions`, and optionally overridden per tenant in `organization_role_permissions` (`POST /api/v1/admin/permissions/override`).

| Permission Code | Super Admin | Org Admin | Property Mgr | Support Agent | Customer |
|---|:---:|:---:|:---:|:---:|:---:|
| `platform.manage` | ✅ | ❌ | ❌ | ❌ | ❌ |
| `users.view` / `create` / `update` / `delete` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `settings.manage` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `properties.view` | ✅ | ✅ | ✅ | ✅ | ✅ |
| `properties.create` / `properties.update` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `properties.delete` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `customers.view` | ✅ | ✅ | ✅ | ✅ | ❌ |
| `customers.manage` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `tickets.view` / `tickets.create` | ✅ | ✅ | ✅ | ✅ | ✅ (own only) |
| `tickets.assign` / `tickets.manage` | ✅ | ✅ | ✅ | ✅ | ❌ |
| `approvals.view` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `approvals.manage` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `agents.view` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `agents.manage` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `analytics.view` | ✅ | ✅ | ✅ | ❌ | ❌ |
| `assistant.use` | ✅ | ✅ | ✅ | ✅ | ❌ |

## 3. Security Boundary Enforcement
- **Backend (Authoritative):** Every endpoint enforces `require_permissions(...)` and `TenantRepository` (`organization_id`) + customer ownership checks on `/api/v1/tickets`.
- **Frontend (UX Only):** `useAuth().hasPermission(code)` hides unauthorized sidebar modules, disables/hides restricted action buttons, and redirects unauthorized route navigation to `/unauthorized`.
