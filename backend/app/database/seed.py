"""
RBAC catalog & development seed initializer.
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
from ..services.rag_service import chunk_pages

RBAC_CATALOG = {
    "admin": {
        "label": "Platform Administrator",
        "description": "Full platform governance, RBAC administration, security settings, and audit log access.",
        "permissions": [
            "dashboard:read", "customers:read", "customers:write", "properties:read", "properties:write",
            "tickets:read", "tickets:write", "knowledge:read", "knowledge:write", "assistant:use",
            "agents:read", "agents:execute", "workflows:read", "workflows:write",
            "approvals:read", "approvals:decide", "integrations:read", "integrations:write",
            "analytics:read", "admin:manage",
        ],
    },
    "operations_manager": {
        "label": "Operations Manager",
        "description": "Portfolio oversight, workflow automation, maintenance approvals, and AI agent execution.",
        "permissions": [
            "dashboard:read", "customers:read", "customers:write", "properties:read", "properties:write",
            "tickets:read", "tickets:write", "knowledge:read", "knowledge:write", "assistant:use",
            "agents:read", "agents:execute", "workflows:read", "workflows:write",
            "approvals:read", "approvals:decide", "integrations:read", "analytics:read",
        ],
    },
    "property_manager": {
        "label": "Property Manager",
        "description": "Day-to-day property operations, tenant support, knowledge uploads, and maintenance dispatch.",
        "permissions": [
            "dashboard:read", "customers:read", "properties:read", "properties:write",
            "tickets:read", "tickets:write", "knowledge:read", "knowledge:write", "assistant:use",
            "agents:read", "workflows:read", "approvals:read", "analytics:read",
        ],
    },
    "analyst": {
        "label": "AI & Business Analyst",
        "description": "Executive analytics, report exports, RAG knowledge curation, and agent performance monitoring.",
        "permissions": [
            "dashboard:read", "customers:read", "properties:read", "tickets:read",
            "knowledge:read", "assistant:use", "agents:read", "analytics:read",
        ],
    },
    "support_agent": {
        "label": "Support Specialist",
        "description": "Ticket triage, customer communication, and AI Assistant escalation handling.",
        "permissions": [
            "dashboard:read", "customers:read", "properties:read",
            "tickets:read", "tickets:write", "knowledge:read", "assistant:use",
        ],
    },
}


def ensure_rbac_catalog(db: Session) -> dict[str, Role]:
    perm_map: dict[str, Permission] = {}
    all_codes = {code for cfg in RBAC_CATALOG.values() for code in cfg["permissions"]}
    for code in sorted(all_codes):
        existing = db.query(Permission).filter(Permission.code == code).first()
        if not existing:
            res, act = code.split(":", 1)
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
            description="Autonomously triages tenant inquiries, classifies maintenance urgency against SLAs, and drafts grounded updates.",
            status="active",
            model="LangGraph + Enterprise RAG",
            total_executions=1428,
            success_rate=98.4,
            avg_latency_ms=540,
            capabilities=["Ticket Triage", "SLA Classification", "Tenant Updates", "Escalation Routing"],
            last_run_at=now - timedelta(minutes=8),
        ),
        AIAgent(
            organization_id=org_id,
            slug="knowledge-retrieval-agent",
            name="Knowledge Retrieval Agent",
            agent_type="Knowledge Retrieval",
            description="Performs grounded RAG search across lease agreements, SOPs, and compliance manuals with exact page citations.",
            status="active",
            model="LangGraph + Hybrid RAG",
            total_executions=2194,
            success_rate=99.1,
            avg_latency_ms=410,
            capabilities=["Document RAG", "Clause Extraction", "Citation Verification", "Policy Q&A"],
            last_run_at=now - timedelta(minutes=3),
        ),
        AIAgent(
            organization_id=org_id,
            slug="workflow-automation-agent",
            name="Workflow Automation Agent",
            agent_type="Workflow Automation",
            description="Orchestrates multi-step workflows, routes spend approvals above policy limits, and assigns tasks.",
            status="active",
            model="LangGraph State Machine",
            total_executions=876,
            success_rate=97.6,
            avg_latency_ms=680,
            capabilities=["Approval Routing", "Task Assignment", "Vendor Dispatch", "Policy Gates"],
            last_run_at=now - timedelta(minutes=22),
        ),
        AIAgent(
            organization_id=org_id,
            slug="integration-agent",
            name="Integration Agent",
            agent_type="Integration",
            description="Synchronizes accounts, purchase orders, and alerts across CRM, ERP, Email, WhatsApp, and S3.",
            status="active",
            model="LangGraph + Connector Mesh",
            total_executions=3110,
            success_rate=99.5,
            avg_latency_ms=390,
            capabilities=["CRM Sync", "ERP Ledger Sync", "WhatsApp Alerts", "Webhook Recovery"],
            last_run_at=now - timedelta(minutes=5),
        ),
        AIAgent(
            organization_id=org_id,
            slug="reporting-agent",
            name="Reporting Agent",
            agent_type="Reporting",
            description="Compiles executive portfolio briefings, occupancy forecasts, SLA scorecards, and exportable CSV reports.",
            status="active",
            model="LangGraph + SQL Analytics",
            total_executions=412,
            success_rate=99.2,
            avg_latency_ms=890,
            capabilities=["Executive Briefs", "Occupancy Analytics", "SLA Audits", "CSV Export"],
            last_run_at=now - timedelta(hours=1),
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
        User(
            organization_id=org.id,
            role_id=role_map["admin"].id,
            full_name="Anil Birada",
            email="admin@propertyops.ai",
            hashed_password=hash_password("Admin@123"),
            role="admin",
            department="Executive Operations",
            is_active=True,
            mfa_enabled=True,
            last_login=now - timedelta(minutes=10),
        ),
        User(
            organization_id=org.id,
            role_id=role_map["operations_manager"].id,
            full_name="Sarah Jenkins",
            email="sarah.jenkins@propertyops.ai",
            hashed_password=hash_password("Manager@123"),
            role="operations_manager",
            department="Portfolio Operations",
            is_active=True,
            mfa_enabled=True,
            last_login=now - timedelta(hours=2),
        ),
        User(
            organization_id=org.id,
            role_id=role_map["property_manager"].id,
            full_name="Marcus Vance",
            email="marcus.vance@propertyops.ai",
            hashed_password=hash_password("Property@123"),
            role="property_manager",
            department="Commercial Assets",
            is_active=True,
            mfa_enabled=False,
            last_login=now - timedelta(hours=5),
        ),
        User(
            organization_id=org.id,
            role_id=role_map["analyst"].id,
            full_name="Elena Rostova",
            email="elena.rostova@propertyops.ai",
            hashed_password=hash_password("Analyst@123"),
            role="analyst",
            department="AI & Analytics",
            is_active=True,
            mfa_enabled=True,
            last_login=now - timedelta(days=1),
        ),
    ]
    db.add_all(users)
    db.flush()

    customers = [
        Customer(organization_id=org.id, name="Victoria Sterling", company="Apex Commercial REIT", email="v.sterling@apexreit.com", phone="+1 (212) 555-0148", segment="Residential REIT", status="active", tier="Platinum", portfolio_value=148500000.0, properties_count=2, account_manager="Sarah Jenkins", notes="Flagship institutional account with automated HVAC & lease renewal workflows."),
        Customer(organization_id=org.id, name="David Chen", company="Meridian Global Properties", email="d.chen@meridianglobal.io", phone="+1 (415) 555-0192", segment="Enterprise", status="active", tier="Platinum", portfolio_value=96200000.0, properties_count=2, account_manager="Sarah Jenkins", notes="Multi-region commercial office portfolio integrated with SAP ERP."),
        Customer(organization_id=org.id, name="Amara Okafor", company="Vanguard Logistics Parks", email="a.okafor@vanguardlogistics.com", phone="+1 (312) 555-0164", segment="Commercial", status="active", tier="Gold", portfolio_value=74000000.0, properties_count=1, account_manager="Marcus Vance", notes="Industrial distribution centers with 24/7 IoT maintenance triage."),
        Customer(organization_id=org.id, name="Jonathan Hayes", company="Harborview Institutional Trust", email="j.hayes@harborviewtrust.com", phone="+1 (617) 555-0183", segment="Institutional", status="onboarding", tier="Platinum", portfolio_value=210000000.0, properties_count=1, account_manager="Sarah Jenkins", notes="Migrating 18 mixed-use assets onto PropertyOps AI Knowledge Base."),
        Customer(organization_id=org.id, name="Claire Beaumont", company="Solstice Urban Living", email="c.beaumont@solsticeliving.com", phone="+1 (305) 555-0129", segment="Residential REIT", status="at_risk", tier="Gold", portfolio_value=52800000.0, properties_count=1, account_manager="Marcus Vance", notes="Requires accelerated SLA turnaround on Miami coastal towers."),
        Customer(organization_id=org.id, name="Rajesh Patel", company="Nexus Tech Campuses", email="r.patel@nexustechcampuses.com", phone="+1 (512) 555-0177", segment="Enterprise", status="active", tier="Standard", portfolio_value=61500000.0, properties_count=1, account_manager="Elena Rostova", notes="Expanding Austin campus; active AI Support Agent deployment."),
    ]
    db.add_all(customers)
    db.flush()

    properties = [
        Property(organization_id=org.id, customer_id=customers[0].id, name="One Hudson Financial Tower", code="PROP-NYC-001", property_type="Commercial Office", address="420 Hudson Yards Blvd, Suite 100", city="New York, NY", status="occupied", units_total=48, occupancy_rate=96.5, monthly_revenue=485000.0, owner_name="Apex Commercial REIT", owner_email="assets@apexreit.com", tenant_name="Northstar Capital Partners", tenant_email="facilities@northstarcap.com", image_url="https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=900&q=80", amenities=["24/7 Biometric Security", "LEED Platinum HVAC", "EV Charging Fleet"]),
        Property(organization_id=org.id, customer_id=customers[0].id, name="Midtown Exchange Plaza", code="PROP-NYC-002", property_type="Mixed-Use", address="880 Lexington Ave", city="New York, NY", status="under_maintenance", units_total=32, occupancy_rate=89.0, monthly_revenue=312000.0, owner_name="Apex Commercial REIT", owner_email="assets@apexreit.com", tenant_name="Lumina Retail Group", tenant_email="ops@luminaretail.com", image_url="https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=900&q=80", amenities=["Smart Metering", "Rooftop Terrace"]),
        Property(organization_id=org.id, customer_id=customers[1].id, name="Bayfront Innovation Center", code="PROP-SFO-003", property_type="Commercial Office", address="550 Mission St", city="San Francisco, CA", status="occupied", units_total=24, occupancy_rate=94.2, monthly_revenue=390000.0, owner_name="Meridian Global Properties", owner_email="sf-assets@meridianglobal.io", tenant_name="Helios Cloud Systems", tenant_email="workplace@helioscloud.io", image_url="https://images.unsplash.com/photo-1554469384-e58fac16e23a?auto=format&fit=crop&w=900&q=80", amenities=["Solar Microgrid", "Fiber Dual-Redundancy"]),
        Property(organization_id=org.id, customer_id=customers[1].id, name="Pacific Gateway Logistics Hub", code="PROP-SEA-004", property_type="Industrial", address="1900 Port Industrial Way", city="Seattle, WA", status="occupied", units_total=12, occupancy_rate=100.0, monthly_revenue=265000.0, owner_name="Meridian Global Properties", owner_email="pnw@meridianglobal.io", tenant_name="Cascade Freight Corp", tenant_email="ops@cascadefreight.com", image_url="https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=900&q=80", amenities=["Automated Loading Bays", "Cold Chain Monitoring"]),
        Property(organization_id=org.id, customer_id=customers[2].id, name="Midwest Fulfillment Park A", code="PROP-CHI-005", property_type="Industrial", address="7400 Logistics Pkwy", city="Chicago, IL", status="leasing", units_total=16, occupancy_rate=81.5, monthly_revenue=198000.0, owner_name="Vanguard Logistics Parks", owner_email="chi@vanguardlogistics.com", tenant_name="GreatLakes Distribution", tenant_email="warehouse@greatlakesdist.com", image_url="https://images.unsplash.com/photo-1565008447742-97f6f38c985c?auto=format&fit=crop&w=900&q=80", amenities=["Cross-Docking", "Fleet Telemetry"]),
        Property(organization_id=org.id, customer_id=customers[3].id, name="Seaport Commons Residences", code="PROP-BOS-006", property_type="Residential Tower", address="210 Northern Ave", city="Boston, MA", status="occupied", units_total=120, occupancy_rate=97.8, monthly_revenue=540000.0, owner_name="Harborview Institutional Trust", owner_email="trust@harborviewtrust.com", tenant_name="Multi-Tenant Residential (117 Active)", tenant_email="residentservices@seaportcommons.com", image_url="https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=900&q=80", amenities=["Smart Access", "Package Lockers", "Fitness Pavilion"]),
    ]
    db.add_all(properties)
    db.flush()

    db.add_all([
        PropertyDocument(organization_id=org.id, property_id=properties[0].id, name="Master_Lease_Agreement_2026.pdf", doc_type="Lease", file_size="2.4 MB", uploaded_by="Anil Birada"),
        PropertyDocument(organization_id=org.id, property_id=properties[0].id, name="HVAC_Preventive_Schedule.pdf", doc_type="Maintenance", file_size="1.1 MB", uploaded_by="Sarah Jenkins"),
        PropertyDocument(organization_id=org.id, property_id=properties[1].id, name="Fire_Safety_Inspection_Q4.pdf", doc_type="Compliance", file_size="890 KB", uploaded_by="Marcus Vance"),
        PropertyDocument(organization_id=org.id, property_id=properties[2].id, name="Seismic_Compliance_Cert.pdf", doc_type="Compliance", file_size="3.2 MB", uploaded_by="Sarah Jenkins"),
    ])

    db.add_all([
        MaintenanceTicket(organization_id=org.id, ticket_number="MNT-2026-1041", property_id=properties[0].id, property_name=properties[0].name, customer_name="Apex Commercial REIT", title="Chiller Plant #2 Pressure Variance on Floor 18", description="BMS telemetry detected a 14% drop in chilled water differential pressure during peak load.", category="HVAC", priority="critical", status="in_progress", assigned_to="Marcus Vance", estimated_cost=4850.0, sla_due="4h", messages=[{"sender": "Customer Support Agent", "role": "ai", "text": "Ticket auto-triaged from BMS alert against SOP-HVAC-04.", "timestamp": (now - timedelta(hours=3)).isoformat()}]),
        MaintenanceTicket(organization_id=org.id, ticket_number="MNT-2026-1042", property_id=properties[1].id, property_name=properties[1].name, customer_name="Apex Commercial REIT", title="Freight Elevator B Door Sensor Recalibration", description="Intermittent safety edge fault delaying vendor deliveries.", category="Elevator", priority="high", status="pending_approval", assigned_to="Sarah Jenkins", estimated_cost=3200.0, sla_due="8h", messages=[]),
        MaintenanceTicket(organization_id=org.id, ticket_number="MNT-2026-1043", property_id=properties[2].id, property_name=properties[2].name, customer_name="Meridian Global Properties", title="Badge Access Controller Firmware Upgrade", description="Scheduled security controller patch for NFC mobile credentials.", category="Security", priority="medium", status="assigned", assigned_to="Elena Rostova", estimated_cost=950.0, sla_due="24h", messages=[]),
        MaintenanceTicket(organization_id=org.id, ticket_number="MNT-2026-1044", property_id=properties[5].id, property_name=properties[5].name, customer_name="Harborview Institutional Trust", title="Domestic Hot Water Booster Pump Seal Replacement", description="Preventive replacement recommended after vibration alert.", category="Plumbing", priority="high", status="open", assigned_to="Unassigned", estimated_cost=2750.0, sla_due="12h", messages=[]),
        MaintenanceTicket(organization_id=org.id, ticket_number="MNT-2026-1045", property_id=properties[3].id, property_name=properties[3].name, customer_name="Meridian Global Properties", title="Dock Bay 4 LED High-Bay Ballast Replacement", description="Overhead fixtures flickering in Zone C.", category="Electrical", priority="low", status="resolved", assigned_to="Marcus Vance", estimated_cost=420.0, sla_due="48h", messages=[]),
    ])

    seed_docs = [
        ("Enterprise Maintenance SLA & Escalation Policy 2026", "Maintenance_SLA_Policy_2026.pdf", "SOP & Operations", 482300, "Maintenance triage, response SLAs, and spending approval thresholds.", "Critical maintenance incidents (HVAC chiller failures, life-safety alarms, power outages, active water leaks) require a 4-hour on-site response SLA and immediate notification to the Operations Manager. High priority incidents require an 8 to 12-hour SLA. Any repair estimated above $2,500 requires formal review in the Approval Centre before vendor dispatch."),
        ("Commercial Master Lease Renewal & Notice Guidelines", "Master_Lease_Renewal_Guidelines.pdf", "Lease Agreements", 615400, "Lease renewal notice periods, escalation clauses, and TI allowance rules.", "Commercial enterprise tenants must submit written lease renewal intent at least 180 days prior to expiration. Annual base rent escalations default to 3.25% or CPI-U, capped at 4.5% for Platinum tier REIT accounts. Tenant Improvement allowances exceeding $50/sq ft require dual sign-off via the Approval Centre."),
        ("HVAC Preventive Maintenance & Energy Compliance Manual", "HVAC_Compliance_Manual_v4.pdf", "Maintenance Manuals", 924100, "Quarterly chiller plant calibration and LEED Platinum energy compliance.", "Chiller plants in LEED Platinum towers must undergo differential pressure calibration every 90 days. A variance exceeding 10% triggers a Critical Maintenance Ticket. MERV-14 filters must be replaced semi-annually."),
        ("AI Governance, Security & Human-in-the-Loop Policy", "AI_Governance_HITL_Policy.pdf", "Compliance", 341200, "Guardrails for autonomous AI agents, RBAC, and human escalation rules.", "All PropertyOps AI agents operate under strict RBAC and full audit logging. AI Assistant responses must cite verified Knowledge Base documents. If confidence falls below 80% or legal review is needed, escalate using the Human Escalation workflow."),
    ]
    for title, fname, cat, fsize, summary, full_text in seed_docs:
        doc = KnowledgeDocument(organization_id=org.id, title=title, filename=fname, file_type="pdf", file_size=fsize, category=cat, status="indexed", uploaded_by="Anil Birada", summary=summary)
        db.add(doc)
        db.flush()
        chunks = chunk_pages([(1, full_text)])
        for ch in chunks:
            db.add(DocumentChunk(organization_id=org.id, document_id=doc.id, chunk_index=ch["chunk_index"], content=ch["content"], page_number=ch["page_number"], token_count=ch["token_count"]))
        doc.chunk_count = len(chunks)

    agents = seed_default_agents_for_org(db, org.id, now)

    db.add_all([
        AgentExecution(organization_id=org.id, agent_id=agents[0].id, agent_name=agents[0].name, trigger_input="BMS alert: Chiller Plant #2 pressure drop", output_summary="Classified Critical (4h SLA). Created MNT-2026-1041.", steps_trace=[{"node": "intake_validator", "status": "completed", "detail": "Parsed BMS telemetry"}, {"node": "ticket_triage", "status": "completed", "detail": "Matched 4h HVAC SLA"}], status="completed", latency_ms=512, triggered_by="BMS Webhook"),
        AgentExecution(organization_id=org.id, agent_id=agents[1].id, agent_name=agents[1].name, trigger_input="Verify lease renewal notice window", output_summary="Retrieved 180-day written notice requirement and 3.25% CPI cap.", steps_trace=[{"node": "rag_retrieval", "status": "completed", "detail": "Matched 2 high-relevance chunks"}], status="completed", latency_ms=388, triggered_by="Sarah Jenkins"),
    ])

    conv = AIConversation(organization_id=org.id, user_id=users[0].id, title="Maintenance SLA & Spend Approval Thresholds", status="active")
    db.add(conv)
    db.flush()
    db.add_all([
        AIMessage(conversation_id=conv.id, role="user", content="What is our SLA for critical HVAC incidents and when is approval required?", citations=[], agent_used="User", confidence=1.0),
        AIMessage(conversation_id=conv.id, role="assistant", content="Per **Enterprise Maintenance SLA & Escalation Policy 2026**, critical HVAC incidents require a **4-hour on-site response SLA**, and any repair above **$2,500** requires review in the **Approval Centre**.", citations=[{"doc_id": 1, "title": "Enterprise Maintenance SLA & Escalation Policy 2026", "category": "SOP & Operations", "page": 1, "snippet": "Critical maintenance incidents require a 4-hour on-site response SLA...", "score": 0.96}], agent_used="Knowledge Retrieval Agent", confidence=0.96),
    ])

    wfs = [
        Workflow(organization_id=org.id, name="High-Value Maintenance Spend Approval", description="Routes repair estimates exceeding $2,500 to Operations & Finance reviewers.", trigger_type="event", assigned_role="Operations Manager", requires_approval=True, status="active", steps=[{"step": 1, "action": "Validate vendor quote", "agent": "Customer Support Agent"}, {"step": 2, "action": "Verify SLA spend policy", "agent": "Knowledge Retrieval Agent"}, {"step": 3, "action": "Route to Approval Centre", "agent": "Workflow Automation Agent"}], run_count=64, success_rate=98.4, created_by="Anil Birada"),
        Workflow(organization_id=org.id, name="180-Day Enterprise Lease Renewal Pipeline", description="Detects expiring leases, extracts CPI escalation clauses, and opens renewal review.", trigger_type="schedule", assigned_role="Property Manager", requires_approval=True, status="active", steps=[{"step": 1, "action": "Scan expiring leases", "agent": "Reporting Agent"}, {"step": 2, "action": "Extract renewal terms", "agent": "Knowledge Retrieval Agent"}], run_count=29, success_rate=96.5, created_by="Sarah Jenkins"),
        Workflow(organization_id=org.id, name="Tenant WhatsApp & Email SLA Escalation", description="Sends proactive updates when ticket SLA reaches 75% elapsed time.", trigger_type="event", assigned_role="Support Lead", requires_approval=False, status="active", steps=[{"step": 1, "action": "Monitor SLA timers", "agent": "Customer Support Agent"}, {"step": 2, "action": "Dispatch alert", "agent": "Integration Agent"}], run_count=182, success_rate=99.4, created_by="Anil Birada"),
    ]
    db.add_all(wfs)
    db.flush()

    approvals = [
        ApprovalRequest(organization_id=org.id, title="Approve $4,850 Emergency Chiller Plant #2 Valve Repair", category="Maintenance Spend", description="Ticket MNT-2026-1041 exceeds $2,500 threshold.", requested_by="Workflow Automation Agent", priority="critical", amount=4850.0, status="pending", audit_trail=[{"action": "created", "actor": "Workflow Automation Agent", "note": "Exceeded $2,500 spend policy", "timestamp": (now - timedelta(hours=2)).isoformat()}]),
        ApprovalRequest(organization_id=org.id, title="Approve $3,200 Freight Elevator B Sensor Kit", category="Maintenance Spend", description="Ticket MNT-2026-1042 at Midtown Exchange Plaza.", requested_by="Sarah Jenkins", priority="high", amount=3200.0, status="pending", audit_trail=[{"action": "created", "actor": "Sarah Jenkins", "note": "OEM parts required", "timestamp": (now - timedelta(hours=5)).isoformat()}]),
        ApprovalRequest(organization_id=org.id, title="Renewal Term Sheet — Northstar Capital Partners", category="Lease Renewal", description="5-year commercial renewal with 3.25% CPI escalation.", requested_by="Marcus Vance", priority="high", amount=5820000.0, status="pending", audit_trail=[{"action": "created", "actor": "Marcus Vance", "note": "Verified clauses via RAG", "timestamp": (now - timedelta(days=1)).isoformat()}]),
        ApprovalRequest(organization_id=org.id, title="Solar Microgrid Preventive Maintenance Contract", category="Vendor Contract", description="Annual maintenance contract for Bayfront Innovation Center.", requested_by="Elena Rostova", reviewer_name="Anil Birada", priority="medium", amount=14500.0, status="approved", decision_notes="Approved per Q4 sustainability budget.", reviewed_at=now - timedelta(days=2), audit_trail=[{"action": "approved", "actor": "Anil Birada", "note": "Approved per Q4 sustainability budget.", "timestamp": (now - timedelta(days=2)).isoformat()}]),
    ]
    db.add_all(approvals)
    db.flush()

    db.add_all([
        WorkflowExecution(organization_id=org.id, workflow_id=wfs[0].id, workflow_name=wfs[0].name, status="awaiting_approval", triggered_by="BMS Alert Engine", assigned_to="Anil Birada", context_summary="Chiller Plant #2 repair ($4,850) awaiting approval", approval_id=approvals[0].id, started_at=now - timedelta(hours=2)),
        WorkflowExecution(organization_id=org.id, workflow_id=wfs[2].id, workflow_name=wfs[2].name, status="completed", triggered_by="SLA Monitor", assigned_to="Support Lead", context_summary="Notified Lumina Retail Group on MNT-2026-1042", started_at=now - timedelta(hours=4), completed_at=now - timedelta(hours=4) + timedelta(seconds=9)),
    ])

    db.add_all([
        Integration(organization_id=org.id, slug="salesforce-crm", name="Salesforce Enterprise CRM", category="CRM", provider="Salesforce", description="Bi-directional sync of accounts, contacts, and lease renewal opportunities.", status="connected", endpoint_url="https://api.salesforce.com/services/data/v61.0", sync_frequency="Every 15 mins", records_synced=14280, last_sync_at=now - timedelta(minutes=7)),
        Integration(organization_id=org.id, slug="sap-s4hana-erp", name="SAP S/4HANA Finance ERP", category="ERP", provider="SAP", description="Automated PO creation, invoice matching, and rent ledger reconciliation.", status="connected", endpoint_url="https://erp.propertyops.internal/sap/opu/odata", sync_frequency="Every 30 mins", records_synced=8940, last_sync_at=now - timedelta(minutes=19)),
        Integration(organization_id=org.id, slug="microsoft-365-email", name="Microsoft 365 & SMTP Relay", category="Email", provider="Microsoft Graph", description="Ingests tenant support emails into tickets and dispatches SLA notifications.", status="connected", endpoint_url="https://graph.microsoft.com/v1.0/me/mailFolders", sync_frequency="Real-time webhook", records_synced=24610, last_sync_at=now - timedelta(minutes=2)),
        Integration(organization_id=org.id, slug="whatsapp-business-api", name="WhatsApp Business Enterprise", category="WhatsApp", provider="Meta Cloud API", description="Instant tenant maintenance updates and approval alerts.", status="connected", endpoint_url="https://graph.facebook.com/v20.0/messages", sync_frequency="Real-time webhook", records_synced=6320, last_sync_at=now - timedelta(minutes=11)),
        Integration(organization_id=org.id, slug="aws-s3-document-vault", name="Enterprise Document Storage (S3)", category="Document Storage", provider="Amazon S3 / SharePoint", description="Encrypted storage for lease PDFs, schematics, and RAG ingestion.", status="connected", endpoint_url="s3://propertyops-enterprise-vault-prod", sync_frequency="On upload", records_synced=3842, last_sync_at=now - timedelta(minutes=34)),
        Integration(organization_id=org.id, slug="bms-iot-gateway", name="Building BMS & IoT Telemetry API", category="External API", provider="Honeywell / Niagara API", description="Streams HVAC and elevator telemetry into PropertyOps AI.", status="disconnected", endpoint_url="https://iot-gateway.propertyops.ai/v2/telemetry", sync_frequency="Every 5 mins", records_synced=112400, last_sync_at=now - timedelta(hours=6)),
    ])

    db.add_all([
        Notification(organization_id=org.id, user_id=users[0].id, title="Critical HVAC Approval Required", message="Chiller Plant #2 repair ($4,850) is awaiting sign-off in Approval Centre.", severity="critical", link_path="/approvals"),
        Notification(organization_id=org.id, user_id=users[0].id, title="4 Policy Documents Indexed", message="Enterprise RAG store updated and verified for AI Assistant.", severity="success", link_path="/knowledge"),
    ])

    db.add_all([
        AuditLog(organization_id=org.id, actor="Anil Birada", actor_role="admin", action="APPROVAL_GRANTED", resource="Approval #4 (Solar Microgrid Contract)", details="Approved $14,500 preventive maintenance contract.", ip_address="10.24.0.14"),
        AuditLog(organization_id=org.id, actor="Sarah Jenkins", actor_role="operations_manager", action="DOCUMENT_INDEXED", resource="Knowledge Base (Maintenance_SLA_Policy_2026.pdf)", details="Indexed SOP into organization RAG store.", ip_address="10.24.0.29"),
        AuditLog(organization_id=org.id, actor="Workflow Automation Agent", actor_role="system", action="WORKFLOW_ROUTED", resource="Approval #1 (Chiller Plant #2 Repair)", details="Escalated $4,850 repair quote to Approval Centre.", ip_address="127.0.0.1"),
    ])

    db.commit()
