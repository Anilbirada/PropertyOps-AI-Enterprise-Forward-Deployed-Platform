"""
RBAC catalog (5 enterprise roles + 20+ granular permissions) & development seed initializer.
- RBAC roles and permissions are always ensured so authorization works in every environment.
- Sample operational records are seeded ONLY when SEED_DEV_DATA=true and no organizations exist yet.
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from ..core.security import hash_password
from ..models import (
    AIAgent,
    AIConversation,
    AIMessage,
    AgentExecution,
    ApprovalRequest,
    AuditLog,
    Customer,
    DocumentChunk,
    Integration,
    KnowledgeDocument,
    MaintenanceTicket,
    Notification,
    Organization,
    Permission,
    Property,
    PropertyDocument,
    Role,
    RolePermission,
    User,
    Workflow,
    WorkflowExecution,
)
from ..services.rag.embeddings import get_embedding_service
from ..services.rag_service import chunk_pages

ALL_PERMISSIONS = [
    # Core 20 enterprise permissions
    "users.view", "users.create", "users.update", "users.delete",
    "properties.view", "properties.create", "properties.update", "properties.delete",
    "customers.view", "customers.manage",
    "tickets.view", "tickets.create", "tickets.assign", "tickets.manage",
    "approvals.view", "approvals.manage",
    "agents.view", "agents.manage",
    "analytics.view", "settings.manage",
    # Module-specific operational permissions
    "dashboard.view",
    "knowledge.view", "knowledge.manage",
    "assistant.use",
    "workflows.view", "workflows.manage",
    "integrations.view", "integrations.manage",
    "platform.manage",
]

RBAC_CATALOG = {
    "platform_super_admin": {
        "label": "Platform Super Admin",
        "description": "Full platform-level administration, multi-organization management, platform configuration, and system monitoring.",
        "permissions": ALL_PERMISSIONS,
    },
    "org_admin": {
        "label": "Organization Admin",
        "description": "Full administration within their own organization: users, RBAC permissions, properties, customers, reports, and integrations.",
        "permissions": [p for p in ALL_PERMISSIONS if p != "platform.manage"],
    },
    "property_manager": {
        "label": "Property Manager",
        "description": "Manage assigned properties, tenants and customers, maintenance requests, knowledge base, and assigned tasks.",
        "permissions": [
            "dashboard.view",
            "properties.view", "properties.create", "properties.update",
            "customers.view", "customers.manage",
            "tickets.view", "tickets.create", "tickets.assign", "tickets.manage",
            "approvals.view",
            "knowledge.view", "knowledge.manage",
            "assistant.use",
            "agents.view",
            "workflows.view",
            "analytics.view",
        ],
    },
    "support_agent": {
        "label": "Support Agent",
        "description": "View permitted customer records, manage support tickets, use the AI assistant, and escalate customer issues.",
        "permissions": [
            "dashboard.view",
            "customers.view",
            "properties.view",
            "tickets.view", "tickets.create", "tickets.assign", "tickets.manage",
            "knowledge.view",
            "assistant.use",
        ],
    },
    "customer": {
        "label": "Customer / Tenant",
        "description": "Access own profile, view permitted property information, create and track own maintenance tickets, and communicate with support.",
        "permissions": [
            "dashboard.view",
            "properties.view",
            "tickets.view", "tickets.create",
        ],
    },
}


def ensure_rbac_catalog(db: Session) -> dict[str, Role]:
    perm_map: dict[str, Permission] = {}
    for code in sorted(set(ALL_PERMISSIONS)):
        existing = db.query(Permission).filter(Permission.code == code).first()
        if not existing:
            res, act = code.split(".", 1)
            existing = Permission(code=code, resource=res, action=act, description=f"Allow {act} on {res}")
            db.add(existing)
            db.flush()
        perm_map[code] = existing

    role_map: dict[str, Role] = {}
    for role_name, cfg in RBAC_CATALOG.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name, label=cfg["label"], description=cfg["description"])
            db.add(role)
            db.flush()
        else:
            role.label = cfg["label"]
            role.description = cfg["description"]
        role_map[role_name] = role
        existing_links = {
            rp.permission_id for rp in db.query(RolePermission).filter(RolePermission.role_id == role.id).all()
        }
        for code in cfg["permissions"]:
            pid = perm_map[code].id
            if pid not in existing_links:
                db.add(RolePermission(role_id=role.id, permission_id=pid))
    db.commit()
    return role_map


def seed_default_agents_for_org(db: Session, org_id: int, now: datetime) -> list[AIAgent]:
    agents = [
        AIAgent(
            organization_id=org_id,
            slug="customer-support-agent",
            name="Customer Support Agent",
            agent_type="Customer Support",
            description="Understands customer inquiries, retrieves authorized property context & knowledge, recommends escalation, and hands off complaints to Maintenance Triage.",
            status="active",
            provider="local_enterprise",
            model="propertyops-grounded-v1",
            responsibilities=["Identify customer intent", "Retrieve property context", "Recommend escalation", "Generate support summaries"],
            required_permissions=["properties.view", "knowledge.view", "tickets.view"],
            total_executions=1428,
            success_rate=98.4,
            avg_latency_ms=540,
            capabilities=["Intent Triage", "Property Context", "Escalation Routing", "Support Summaries"],
            last_run_at=now - timedelta(minutes=8),
        ),
        AIAgent(
            organization_id=org_id,
            slug="knowledge-retrieval-agent",
            name="Knowledge Retrieval Agent",
            agent_type="Knowledge Retrieval",
            description="Connects to the Phase 4 Enterprise RAG engine with strict organization isolation, returning grounded answers with document & page citations.",
            status="active",
            provider="local_enterprise",
            model="propertyops-grounded-v1",
            responsibilities=["Hybrid RAG search", "Enforce org access filters", "Cite pages & sections", "Flag insufficient evidence"],
            required_permissions=["knowledge.view"],
            total_executions=2194,
            success_rate=99.1,
            avg_latency_ms=410,
            capabilities=["Hybrid RAG", "Citation Grounding", "Policy Q&A", "Uncertainty Detection"],
            last_run_at=now - timedelta(minutes=3),
        ),
        AIAgent(
            organization_id=org_id,
            slug="maintenance-triage-agent",
            name="Maintenance Triage Agent",
            agent_type="Maintenance Triage",
            description="Classifies maintenance complaints by category and urgency, extracts property/customer references, and prepares structured ticket drafts without auto-dispatch.",
            status="active",
            provider="local_enterprise",
            model="propertyops-grounded-v1",
            responsibilities=["Classify issue category", "Assess urgency", "Extract property/customer refs", "Prepare ticket draft (no auto-write)"],
            required_permissions=["tickets.view", "tickets.create", "properties.view"],
            total_executions=876,
            success_rate=97.6,
            avg_latency_ms=680,
            capabilities=["Issue Classification", "Urgency Scoring", "Ticket Drafts", "Safe Triage"],
            last_run_at=now - timedelta(minutes=22),
        ),
        AIAgent(
            organization_id=org_id,
            slug="reporting-agent",
            name="Reporting Agent",
            agent_type="Reporting",
            description="Retrieves authorized business metrics without arbitrary SQL, separating verified database facts from AI-generated interpretations.",
            status="active",
            provider="local_enterprise",
            model="propertyops-grounded-v1",
            responsibilities=["Aggregate permitted KPIs", "Identify trends", "Separate data from interpretation", "Block arbitrary SQL"],
            required_permissions=["analytics.view"],
            total_executions=412,
            success_rate=99.2,
            avg_latency_ms=890,
            capabilities=["Executive Briefs", "Occupancy Analytics", "Revenue Summaries", "Safe Aggregation"],
            last_run_at=now - timedelta(hours=1),
        ),
        AIAgent(
            organization_id=org_id,
            slug="integration-agent",
            name="Integration Assistant",
            agent_type="Integration Assistant",
            description="Validates available CRM, ERP, Email, WhatsApp, S3, and BMS connectors and prepares safe integration guidance without executing unrestricted external calls.",
            status="active",
            provider="local_enterprise",
            model="propertyops-grounded-v1",
            responsibilities=["Identify external systems", "Validate connector status", "Prepare integration steps", "Report unavailable connectors"],
            required_permissions=["integrations.view"],
            total_executions=610,
            success_rate=99.5,
            avg_latency_ms=390,
            capabilities=["Connector Validation", "Capability Discovery", "Integration Guidance", "Read-Only Safety"],
            last_run_at=now - timedelta(minutes=5),
        ),
    ]
    db.add_all(agents)
    db.flush()
    return agents


def seed_dev_data(db: Session) -> None:
    role_map = ensure_rbac_catalog(db)
    if db.query(Organization).first() is not None:
        return

    now = datetime.now(timezone.utc)

    org = Organization(
        name="PropertyOps AI Enterprise Holdings",
        slug="propertyops-enterprise",
        domain="propertyops.ai",
        timezone="America/New_York",
        support_email="enterprise-ops@propertyops.ai",
        sso_enabled=True,
        mfa_required=True,
        session_timeout_mins=480,
        ai_auto_approve_threshold=2500.0,
        data_retention_days=365,
    )
    db.add(org)
    db.flush()

    users = [
        User(organization_id=org.id, role_id=role_map["platform_super_admin"].id, full_name="Anil Birada", email="admin@propertyops.ai", hashed_password=hash_password("Admin@123"), role="platform_super_admin", department="Platform Security", is_active=True, mfa_enabled=True, last_login=now - timedelta(minutes=10)),
        User(organization_id=org.id, role_id=role_map["org_admin"].id, full_name="Sarah Jenkins", email="sarah.jenkins@propertyops.ai", hashed_password=hash_password("Manager@123"), role="org_admin", department="Portfolio Operations", is_active=True, mfa_enabled=True, last_login=now - timedelta(hours=2)),
        User(organization_id=org.id, role_id=role_map["property_manager"].id, full_name="Marcus Vance", email="marcus.vance@propertyops.ai", hashed_password=hash_password("Property@123"), role="property_manager", department="Commercial Assets", is_active=True, mfa_enabled=False, last_login=now - timedelta(hours=5)),
        User(organization_id=org.id, role_id=role_map["support_agent"].id, full_name="Elena Rostova", email="elena.rostova@propertyops.ai", hashed_password=hash_password("Support@123"), role="support_agent", department="Tenant Support", is_active=True, mfa_enabled=True, last_login=now - timedelta(days=1)),
        User(organization_id=org.id, role_id=role_map["customer"].id, full_name="Victoria Sterling", email="tenant@apexreit.com", hashed_password=hash_password("Tenant@123"), role="customer", department="Tenant Portal", is_active=True, mfa_enabled=False, last_login=now - timedelta(days=2)),
    ]
    db.add_all(users)
    db.flush()

    customers = [
        Customer(organization_id=org.id, name="Victoria Sterling", company="Apex Commercial REIT", email="v.sterling@apexreit.com", phone="+1 (212) 555-0148", segment="Residential REIT", status="active", tier="Platinum", portfolio_value=148500000.0, properties_count=2, account_manager="Sarah Jenkins", notes="Flagship institutional account."),
        Customer(organization_id=org.id, name="David Chen", company="Meridian Global Properties", email="d.chen@meridianglobal.io", phone="+1 (415) 555-0192", segment="Enterprise", status="active", tier="Platinum", portfolio_value=96200000.0, properties_count=2, account_manager="Sarah Jenkins", notes="Multi-region commercial office portfolio."),
        Customer(organization_id=org.id, name="Amara Okafor", company="Vanguard Logistics Parks", email="a.okafor@vanguardlogistics.com", phone="+1 (312) 555-0164", segment="Commercial", status="active", tier="Gold", portfolio_value=74000000.0, properties_count=1, account_manager="Marcus Vance", notes="Industrial distribution centers."),
        Customer(organization_id=org.id, name="Jonathan Hayes", company="Harborview Institutional Trust", email="j.hayes@harborviewtrust.com", phone="+1 (617) 555-0183", segment="Institutional", status="onboarding", tier="Platinum", portfolio_value=210000000.0, properties_count=1, account_manager="Sarah Jenkins", notes="Onboarding 18 mixed-use assets."),
    ]
    db.add_all(customers)
    db.flush()

    properties = [
        Property(organization_id=org.id, customer_id=customers[0].id, name="One Hudson Financial Tower", code="PROP-NYC-001", property_type="Commercial Office", address="420 Hudson Yards Blvd", city="New York, NY", status="occupied", units_total=48, occupancy_rate=96.5, monthly_revenue=485000.0, owner_name="Apex Commercial REIT", owner_email="assets@apexreit.com", tenant_name="Northstar Capital Partners", tenant_email="tenant@apexreit.com", image_url="https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=900&q=80", amenities=["24/7 Biometric Security", "LEED Platinum HVAC"]),
        Property(organization_id=org.id, customer_id=customers[0].id, name="Midtown Exchange Plaza", code="PROP-NYC-002", property_type="Mixed-Use", address="880 Lexington Ave", city="New York, NY", status="under_maintenance", units_total=32, occupancy_rate=89.0, monthly_revenue=312000.0, owner_name="Apex Commercial REIT", owner_email="assets@apexreit.com", tenant_name="Lumina Retail Group", tenant_email="ops@luminaretail.com", image_url="https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=900&q=80", amenities=["Smart Metering", "Rooftop Terrace"]),
        Property(organization_id=org.id, customer_id=customers[1].id, name="Bayfront Innovation Center", code="PROP-SFO-003", property_type="Commercial Office", address="550 Mission St", city="San Francisco, CA", status="occupied", units_total=24, occupancy_rate=94.2, monthly_revenue=390000.0, owner_name="Meridian Global Properties", owner_email="sf-assets@meridianglobal.io", tenant_name="Helios Cloud Systems", tenant_email="workplace@helioscloud.io", image_url="https://images.unsplash.com/photo-1554469384-e58fac16e23a?auto=format&fit=crop&w=900&q=80", amenities=["Solar Microgrid", "Fiber Dual-Redundancy"]),
        Property(organization_id=org.id, customer_id=customers[2].id, name="Midwest Fulfillment Park A", code="PROP-CHI-005", property_type="Industrial", address="7400 Logistics Pkwy", city="Chicago, IL", status="leasing", units_total=16, occupancy_rate=81.5, monthly_revenue=198000.0, owner_name="Vanguard Logistics Parks", owner_email="chi@vanguardlogistics.com", tenant_name="GreatLakes Distribution", tenant_email="warehouse@greatlakesdist.com", image_url="https://images.unsplash.com/photo-1565008447742-97f6f38c985c?auto=format&fit=crop&w=900&q=80", amenities=["Cross-Docking", "Fleet Telemetry"]),
    ]
    db.add_all(properties)
    db.flush()

    db.add_all([
        PropertyDocument(organization_id=org.id, property_id=properties[0].id, name="Master_Lease_Agreement_2026.pdf", doc_type="Lease", file_size="2.4 MB", uploaded_by="Anil Birada"),
        PropertyDocument(organization_id=org.id, property_id=properties[1].id, name="Fire_Safety_Inspection_Q4.pdf", doc_type="Compliance", file_size="890 KB", uploaded_by="Marcus Vance"),
    ])

    db.add_all([
        MaintenanceTicket(organization_id=org.id, created_by_user_id=users[4].id, ticket_number="MNT-2026-1041", property_id=properties[0].id, property_name=properties[0].name, customer_name="Apex Commercial REIT", title="Chiller Plant #2 Pressure Variance on Floor 18", description="BMS telemetry detected a 14% drop in chilled water differential pressure.", category="HVAC", priority="critical", status="in_progress", assigned_to="Marcus Vance", estimated_cost=4850.0, sla_due="4h", messages=[{"sender": "Customer Support Agent", "role": "ai", "text": "Ticket auto-triaged against SOP-HVAC-04.", "timestamp": (now - timedelta(hours=3)).isoformat()}]),
        MaintenanceTicket(organization_id=org.id, created_by_user_id=users[2].id, ticket_number="MNT-2026-1042", property_id=properties[1].id, property_name=properties[1].name, customer_name="Apex Commercial REIT", title="Freight Elevator B Door Sensor Recalibration", description="Intermittent safety edge fault delaying deliveries.", category="Elevator", priority="high", status="pending_approval", assigned_to="Sarah Jenkins", estimated_cost=3200.0, sla_due="8h", messages=[]),
    ])

    seed_docs = [
        ("Enterprise Maintenance SLA & Escalation Policy 2026", "Maintenance_SLA_Policy_2026.pdf", "SOP & Operations", 482300, "Maintenance triage, response SLAs, and spending approval thresholds.", "Critical maintenance incidents (HVAC chiller failures, life-safety alarms, power outages) require a 4-hour on-site response SLA. Repairs estimated above $2,500 require review in the Approval Centre."),
        ("Commercial Master Lease Renewal & Notice Guidelines", "Master_Lease_Renewal_Guidelines.pdf", "Lease Agreements", 615400, "Lease renewal notice periods and escalation clauses.", "Commercial enterprise tenants must submit written lease renewal intent at least 180 days prior to expiration. Annual base rent escalations default to 3.25% or CPI-U."),
    ]
    embedder = get_embedding_service()
    for title, fname, cat, fsize, summary, full_text in seed_docs:
        doc = KnowledgeDocument(organization_id=org.id, title=title, filename=fname, file_type="pdf", file_size=fsize, category=cat, status="indexed", uploaded_by="Anil Birada", summary=summary, embedding_model=embedder.model, embedding_dimensions=embedder.dimensions, processed_at=now)
        db.add(doc)
        db.flush()
        chunks = chunk_pages([(1, full_text)])
        vecs = embedder.embed_texts([c["content"] for c in chunks])
        for ch, vec in zip(chunks, vecs):
            db.add(DocumentChunk(organization_id=org.id, document_id=doc.id, chunk_index=ch["chunk_index"], content=ch["content"], section_title=ch["section_title"], source_location=ch["source_location"], page_number=ch["page_number"], token_count=ch["token_count"], content_hash=ch["content_hash"], embedding_model=embedder.model, embedding_dimensions=embedder.dimensions, embedding_vector=vec))
        doc.chunk_count = len(chunks)

    agents = seed_default_agents_for_org(db, org.id, now)
    db.add(AgentExecution(organization_id=org.id, agent_id=agents[0].id, agent_name=agents[0].name, trigger_input="BMS alert: Chiller Plant #2 pressure drop", output_summary="Classified Critical (4h SLA). Created MNT-2026-1041.", steps_trace=[{"node": "intake_validator", "status": "completed", "detail": "Parsed BMS telemetry"}], status="completed", latency_ms=512, triggered_by="BMS Webhook"))

    conv = AIConversation(organization_id=org.id, user_id=users[0].id, title="Maintenance SLA & Spend Approval Thresholds", status="active")
    db.add(conv)
    db.flush()
    db.add(AIMessage(conversation_id=conv.id, role="assistant", content="Per **Enterprise Maintenance SLA & Escalation Policy 2026**, critical HVAC incidents require a **4-hour on-site response SLA**.", citations=[{"doc_id": 1, "title": "Enterprise Maintenance SLA & Escalation Policy 2026", "category": "SOP & Operations", "page": 1, "snippet": "Critical maintenance incidents require a 4-hour on-site response SLA.", "score": 0.96}], agent_used="Knowledge Retrieval Agent", confidence=0.96))

    wf = Workflow(organization_id=org.id, name="High-Value Maintenance Spend Approval", description="Routes repair estimates exceeding $2,500 to Operations & Finance reviewers.", trigger_type="event", assigned_role="Organization Admin", requires_approval=True, status="active", steps=[{"step": 1, "action": "Validate vendor quote", "agent": "Customer Support Agent"}, {"step": 2, "action": "Route to Approval Centre", "agent": "Workflow Automation Agent"}], run_count=64, success_rate=98.4, created_by="Anil Birada")
    db.add(wf)
    db.flush()

    appr = ApprovalRequest(organization_id=org.id, title="Approve $4,850 Emergency Chiller Plant #2 Valve Repair", category="Maintenance Spend", description="Ticket MNT-2026-1041 exceeds $2,500 threshold.", requested_by="Workflow Automation Agent", priority="critical", amount=4850.0, status="pending", audit_trail=[{"action": "created", "actor": "Workflow Automation Agent", "note": "Exceeded $2,500 spend policy", "timestamp": (now - timedelta(hours=2)).isoformat()}])
    db.add(appr)
    db.flush()
    db.add(WorkflowExecution(organization_id=org.id, workflow_id=wf.id, workflow_name=wf.name, status="awaiting_approval", triggered_by="BMS Alert Engine", assigned_to="Anil Birada", context_summary="Chiller Plant #2 repair ($4,850) awaiting approval", approval_id=appr.id, started_at=now - timedelta(hours=2)))

    db.add_all([
        Integration(organization_id=org.id, slug="salesforce-crm", name="Salesforce Enterprise CRM", category="CRM", provider="Salesforce", description="Bi-directional sync of accounts and contacts.", status="connected", endpoint_url="https://api.salesforce.com/services/data/v61.0", sync_frequency="Every 15 mins", records_synced=14280, last_sync_at=now - timedelta(minutes=7)),
        Integration(organization_id=org.id, slug="sap-s4hana-erp", name="SAP S/4HANA Finance ERP", category="ERP", provider="SAP", description="Automated PO creation and rent ledger sync.", status="connected", endpoint_url="https://erp.propertyops.internal/sap/opu/odata", sync_frequency="Every 30 mins", records_synced=8940, last_sync_at=now - timedelta(minutes=19)),
    ])

    db.add(Notification(organization_id=org.id, user_id=users[0].id, title="Critical HVAC Approval Required", message="Chiller Plant #2 repair ($4,850) awaits sign-off.", severity="critical", link_path="/approvals"))
    db.add(AuditLog(organization_id=org.id, actor="Anil Birada", actor_role="platform_super_admin", action="RBAC_INITIALIZED", resource="Enterprise RBAC Catalog", details="Initialized 5 enterprise roles and 29 granular permissions."))
    db.commit()
