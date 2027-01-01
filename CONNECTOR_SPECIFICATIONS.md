# PropertyOps AI — Business Connector Specifications (Phase 7)

| # | Slug | Connector Name | Provider Adapters | Auth Type | Capabilities | Default Mode |
|---|---|---|---|---|---|---|
| 1 | `email` | Enterprise Email | SMTP / Microsoft Graph / Gmail API | `smtp` | `prepare_draft`, `send_email`, `track_delivery` | Sandbox (Simulated) |
| 2 | `whatsapp` | WhatsApp Business Platform | Meta WhatsApp Business API | `api_key` | `send_template_message`, `track_delivery`, `receive_webhook` | Sandbox (Simulated) |
| 3 | `crm` | Enterprise CRM Connector | HubSpot / Salesforce | `oauth2` | `lookup_customer`, `sync_contact`, `update_record`, `log_activity` | Sandbox (Simulated) |
| 4 | `erp` | Enterprise ERP & Work Order Sync | Yardi / SAP / NetSuite | `api_key` | `create_work_order`, `sync_property_records`, `assign_vendor` | Sandbox (Simulated) |
| 5 | `document_storage` | Cloud Document Storage | Amazon S3 / Google Drive / OneDrive | `oauth2` | `upload_document`, `retrieve_document`, `sync_metadata` | Sandbox (Simulated) |
| 6 | `calendar` | Enterprise Calendar & Scheduling | Google Calendar / Outlook | `oauth2` | `lookup_availability`, `create_appointment`, `sync_events` | Sandbox (Simulated) |
| 7 | `ticketing` | External Ticketing Platform | Jira / ServiceNow / Zendesk | `api_key` | `create_ticket`, `get_ticket_status`, `sync_ticket_updates` | Sandbox (Simulated) |

## Enabling Live Mode
Configure organization-specific credentials via `PUT /api/v1/integrations/{id}` with `mode: "live"`, `endpoint_url`, and provider credentials (`api_key` or `access_token`), then verify with `POST /api/v1/integrations/{id}/test`.
