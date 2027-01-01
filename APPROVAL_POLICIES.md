# PropertyOps AI — Approval Policies & Risk Matrix (Phase 7)

All 10 enterprise approval categories are automatically provisioned per organization in `approval_policies` (`GET /api/v1/approvals/policies`):

| # | Category | Default Risk | Allowed Approver Roles | Self-Approval Blocked | Expiry (Hours) | Escalation Role |
|---|---|---|---|---|---|---|
| 1 | `property_management_changes` | Medium | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 48h | `org_admin` |
| 2 | `maintenance_work_orders` | High | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 24h | `org_admin` |
| 3 | `vendor_assignment` | High | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 24h | `org_admin` |
| 4 | `customer_communications` | Low | `platform_super_admin`, `org_admin`, `property_manager`, `support_agent` | No | 24h | `property_manager` |
| 5 | `rental_agreement_processing` | High | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 72h | `org_admin` |
| 6 | `document_publication` | Medium | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 48h | `org_admin` |
| 7 | `external_api_operations` | High | `platform_super_admin`, `org_admin` | Yes | 24h | `platform_super_admin` |
| 8 | `financial_actions` | Critical | `platform_super_admin`, `org_admin` | Yes | 12h | `platform_super_admin` |
| 9 | `admin_configuration_changes` | Critical | `platform_super_admin`, `org_admin` | Yes | 12h | `platform_super_admin` |
| 10 | `ai_business_recommendations` | Medium | `platform_super_admin`, `org_admin`, `property_manager` | Yes | 48h | `org_admin` |

Critical-risk operations (`financial_actions`, `admin_configuration_changes`) require explicit confirmation in the UI and backend authorization by `org_admin` or `platform_super_admin`.
