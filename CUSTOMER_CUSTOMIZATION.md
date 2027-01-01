# PropertyOps AI — Customer-Specific Customization Framework (Phase 11)

Administrators customize their organization at `/enterprise` (`PUT /api/v1/enterprise/config`) without modifying core code:
- Brand display name & primary hex color (`^#[0-9a-fA-F]{6}$`).
- Business terminology mappings (e.g., `property`, `ticket`, `customer`).
- Dashboard & notification preferences.
- Custom AI agent instructions validated against prohibited patterns (`ignore previous`, `bypass rbac`, `reveal secret`, `disable approval` -> rejected with `422 Unprocessable Entity`).
- Versioned configuration tracking (`config_version`) with full audit log entries.
