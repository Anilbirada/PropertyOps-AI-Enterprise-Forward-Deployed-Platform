"""
Development seed data for PropertyOps AI – Enterprise Forward Deployed Platform.
NOTE: This module populates realistic development/demo data ONLY when the database
is empty and SEED_DEV_DATA=true. Production deployments should set SEED_DEV_DATA=false.
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from .auth import hash_password
from .ai.rag import chunk_pages
from .models import (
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
    OrganizationSettings,
    Property,
    User,
    Workflow,
    WorkflowRun,
)


def seed_database(db: Session) -> None:
    if db.query(User).first() is not None:
        return  # Already seeded

    now = datetime.now(timezone.utc)

    # 1. Users (RBAC accounts for development testing)
    users = [
        User(
            full_name="Anil Birada",
            email="admin@propertyops.ai",
            hashed_password=hash_password("Admin@123"),
            role="admin",
            department="Executive Operations",
            is_active=True,
            mfa_enabled=True,
            last_login=now - timedelta(minutes=12),
        ),
        User(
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

    # 2. Organization Settings
    db.add(
        OrganizationSettings(
            org_name="PropertyOps AI Enterprise Holdings",
            domain="propertyops.ai",
            timezone="America/New_York",
            support_email="enterprise-ops@propertyops.ai",
            sso_enabled=True,
            mfa_required=True,
            session_timeout_mins=480,
            ai_auto_approve_threshold=2500.0,
            data_retention_days=365,
        )
    )

    # 3. Customers
    customers = [
        Customer(
            name="Victoria Sterling",
            company="Apex Commercial REIT",
            email="v.sterling@apexreit.com",
            phone="+1 (212) 555-0148",
            segment="Residential REIT",
            status="active",
            tier="Platinum",
            portfolio_value=148500000.0,
            properties_count=2,
            account_manager="Sarah Jenkins",
            notes="Flagship institutional account with automated HVAC & lease renewal workflows.",
        ),
        Customer(
            name="David Chen",
            company="Meridian Global Properties",
            email="d.chen@meridianglobal.io",
            phone="+1 (415) 555-0192",
            segment="Enterprise",
            status="active",
            tier="Platinum",
            portfolio_value=96200000.0,
            properties_count=2,
            account_manager="Sarah Jenkins",
            notes="Multi-region commercial office portfolio integrated with SAP ERP.",
        ),
        Customer(
            name="Amara Okafor",
            company="Vanguard Logistics Parks",
            email="a.okafor@vanguardlogistics.com",
            phone="+1 (312) 555-0164",
            segment="Commercial",
            status="active",
            tier="Gold",
            portfolio_value=74000000.0,
            properties_count=1,
            account_manager="Marcus Vance",
            notes="Industrial distribution centers with 24/7 IoT maintenance triage.",
        ),
        Customer(
            name="Jonathan Hayes",
            company="Harborview Institutional Trust",
            email="j.hayes@harborviewtrust.com",
            phone="+1 (617) 555-0183",
            segment="Institutional",
            status="onboarding",
            tier="Platinum",
            portfolio_value=210000000.0,
            properties_count=1,
            account_manager="Sarah Jenkins",
            notes="Migrating 18 mixed-use assets onto PropertyOps AI Knowledge Base.",
        ),
        Customer(
            name="Claire Beaumont",
            company="Solstice Urban Living",
            email="c.beaumont@solsticeliving.com",
            phone="+1 (305) 555-0129",
            segment="Residential REIT",
            status="at_risk",
            tier="Gold",
            portfolio_value=52800000.0,
            properties_count=1,
            account_manager="Marcus Vance",
            notes="Requires accelerated SLA turnaround on Miami coastal towers.",
        ),
        Customer(
            name="Rajesh Patel",
            company="Nexus Tech Campuses",
            email="r.patel@nexustechcampuses.com",
            phone="+1 (512) 555-0177",
            segment="Enterprise",
            status="active",
            tier="Standard",
            portfolio_value=61500000.0,
            properties_count=1,
            account_manager="Elena Rostova",
            notes="Expanding Austin campus; active AI Support Agent deployment.",
        ),
    ]
    db.add_all(customers)
    db.flush()

    # 4. Properties
    properties = [
        Property(
            customer_id=customers[0].id,
            name="One Hudson Financial Tower",
            code="PROP-NYC-001",
            property_type="Commercial Office",
            address="420 Hudson Yards Blvd, Suite 100",
            city="New York, NY",
            country="United States",
            status="occupied",
            units_total=48,
            occupancy_rate=96.5,
            monthly_revenue=485000.0,
            owner_name="Apex Commercial REIT",
            owner_email="assets@apexreit.com",
            tenant_name="Northstar Capital Partners",
            tenant_email="facilities@northstarcap.com",
            image_url="https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Master_Lease_Agreement_2026.pdf", "type": "Lease", "uploaded_at": "2026-09-14", "size": "2.4 MB"},
                {"name": "HVAC_Preventive_Schedule.pdf", "type": "Maintenance", "uploaded_at": "2026-10-02", "size": "1.1 MB"},
            ],
            amenities=["24/7 Biometric Security", "LEED Platinum HVAC", "EV Charging Fleet", "Conference Center"],
        ),
        Property(
            customer_id=customers[0].id,
            name="Midtown Exchange Plaza",
            code="PROP-NYC-002",
            property_type="Mixed-Use",
            address="880 Lexington Ave",
            city="New York, NY",
            country="United States",
            status="under_maintenance",
            units_total=32,
            occupancy_rate=89.0,
            monthly_revenue=312000.0,
            owner_name="Apex Commercial REIT",
            owner_email="assets@apexreit.com",
            tenant_name="Lumina Retail Group",
            tenant_email="ops@luminaretail.com",
            image_url="https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Fire_Safety_Inspection_Q4.pdf", "type": "Compliance", "uploaded_at": "2026-11-18", "size": "890 KB"},
            ],
            amenities=["Smart Metering", "Rooftop Terrace", "Concierge Desk"],
        ),
        Property(
            customer_id=customers[1].id,
            name="Bayfront Innovation Center",
            code="PROP-SFO-003",
            property_type="Commercial Office",
            address="550 Mission St",
            city="San Francisco, CA",
            country="United States",
            status="occupied",
            units_total=24,
            occupancy_rate=94.2,
            monthly_revenue=390000.0,
            owner_name="Meridian Global Properties",
            owner_email="sf-assets@meridianglobal.io",
            tenant_name="Helios Cloud Systems",
            tenant_email="workplace@helioscloud.io",
            image_url="https://images.unsplash.com/photo-1554469384-e58fac16e23a?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Seismic_Compliance_Cert.pdf", "type": "Compliance", "uploaded_at": "2026-08-22", "size": "3.2 MB"},
            ],
            amenities=["Solar Microgrid", "Fiber Dual-Redundancy", "Wellness Studio"],
        ),
        Property(
            customer_id=customers[1].id,
            name="Pacific Gateway Logistics Hub",
            code="PROP-SEA-004",
            property_type="Industrial",
            address="1900 Port Industrial Way",
            city="Seattle, WA",
            country="United States",
            status="occupied",
            units_total=12,
            occupancy_rate=100.0,
            monthly_revenue=265000.0,
            owner_name="Meridian Global Properties",
            owner_email="pnw@meridianglobal.io",
            tenant_name="Cascade Freight Corp",
            tenant_email="ops@cascadefreight.com",
            image_url="https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Cold_Storage_Specs.pdf", "type": "Technical", "uploaded_at": "2026-10-12", "size": "1.8 MB"},
            ],
            amenities=["Automated Loading Bays", "Cold Chain Monitoring", "24/7 Perimeter AI"],
        ),
        Property(
            customer_id=customers[2].id,
            name="Midwest Fulfillment Park A",
            code="PROP-CHI-005",
            property_type="Industrial",
            address="7400 Logistics Pkwy",
            city="Chicago, IL",
            country="United States",
            status="leasing",
            units_total=16,
            occupancy_rate=81.5,
            monthly_revenue=198000.0,
            owner_name="Vanguard Logistics Parks",
            owner_email="chi@vanguardlogistics.com",
            tenant_name="GreatLakes Distribution",
            tenant_email="warehouse@greatlakesdist.com",
            image_url="https://images.unsplash.com/photo-1565008447742-97f6f38c985c?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Environmental_Audit_2026.pdf", "type": "Compliance", "uploaded_at": "2026-11-01", "size": "1.5 MB"},
            ],
            amenities=["Cross-Docking", "Fleet Telemetry", "High-Bay LED"],
        ),
        Property(
            customer_id=customers[3].id,
            name="Seaport Commons Residences",
            code="PROP-BOS-006",
            property_type="Residential Tower",
            address="210 Northern Ave",
            city="Boston, MA",
            country="United States",
            status="occupied",
            units_total=120,
            occupancy_rate=97.8,
            monthly_revenue=540000.0,
            owner_name="Harborview Institutional Trust",
            owner_email="trust@harborviewtrust.com",
            tenant_name="Multi-Tenant Residential (117 Active)",
            tenant_email="residentservices@seaportcommons.com",
            image_url="https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=900&q=80",
            documents=[
                {"name": "Resident_Handbook_2026.pdf", "type": "SOP", "uploaded_at": "2026-07-05", "size": "4.1 MB"},
            ],
            amenities=["Smart Access", "Package Lockers", "Fitness Pavilion", "Harbor Lounge"],
        ),
    ]
    db.add_all(properties)
    db.flush()

    # 5. Maintenance Tickets
    tickets = [
        MaintenanceTicket(
            ticket_number="MNT-2026-1041",
            property_id=properties[0].id,
            property_name=properties[0].name,
            customer_name="Apex Commercial REIT",
            title="Chiller Plant #2 Pressure Variance on Floor 18",
            description="BMS telemetry detected a 14% drop in chilled water differential pressure during peak load. Requires immediate HVAC engineering inspection.",
            category="HVAC",
            priority="critical",
            status="in_progress",
            assigned_to="Marcus Vance",
            estimated_cost=4850.0,
            sla_due="4h",
            messages=[
                {"sender": "Customer Support Agent", "role": "ai", "text": "Ticket auto-triaged from BMS alert. Matched SOP-HVAC-04 and notified on-call mechanical vendor.", "timestamp": (now - timedelta(hours=3)).isoformat()},
                {"sender": "Marcus Vance", "role": "staff", "text": "Technician on site inspecting pressure transducer and bypass valve.", "timestamp": (now - timedelta(hours=1)).isoformat()},
            ],
        ),
        MaintenanceTicket(
            ticket_number="MNT-2026-1042",
            property_id=properties[1].id,
            property_name=properties[1].name,
            customer_name="Apex Commercial REIT",
            title="Freight Elevator B Door Sensor Recalibration",
            description="Intermittent safety edge fault delaying vendor deliveries on loading dock level.",
            category="Elevator",
            priority="high",
            status="pending_approval",
            assigned_to="Sarah Jenkins",
            estimated_cost=3200.0,
            sla_due="8h",
            messages=[
                {"sender": "Lumina Retail Group", "role": "customer", "text": "Freight elevator paused twice during morning inventory drop.", "timestamp": (now - timedelta(hours=6)).isoformat()},
            ],
        ),
        MaintenanceTicket(
            ticket_number="MNT-2026-1043",
            property_id=properties[2].id,
            property_name=properties[2].name,
            customer_name="Meridian Global Properties",
            title="Badge Access Controller Firmware Upgrade - East Lobby",
            description="Scheduled security controller patch to support NFC mobile credentials.",
            category="Security",
            priority="medium",
            status="assigned",
            assigned_to="Elena Rostova",
            estimated_cost=950.0,
            sla_due="24h",
            messages=[],
        ),
        MaintenanceTicket(
            ticket_number="MNT-2026-1044",
            property_id=properties[5].id,
            property_name=properties[5].name,
            customer_name="Harborview Institutional Trust",
            title="Domestic Hot Water Booster Pump Seal Replacement",
            description="Preventive replacement recommended after vibration sensor crossed threshold.",
            category="Plumbing",
            priority="high",
            status="open",
            assigned_to="Unassigned",
            estimated_cost=2750.0,
            sla_due="12h",
            messages=[],
        ),
        MaintenanceTicket(
            ticket_number="MNT-2026-1045",
            property_id=properties[3].id,
            property_name=properties[3].name,
            customer_name="Meridian Global Properties",
            title="Dock Bay 4 LED High-Bay Ballast Replacement",
            description="Two overhead fixtures flickering in Zone C staging area.",
            category="Electrical",
            priority="low",
            status="resolved",
            assigned_to="Marcus Vance",
            estimated_cost=420.0,
            sla_due="48h",
            messages=[
                {"sender": "Marcus Vance", "role": "staff", "text": "Replaced both LED drivers and verified lux levels.", "timestamp": (now - timedelta(days=1)).isoformat()},
            ],
        ),
    ]
    db.add_all(tickets)
    db.flush()

    # 6. Knowledge Base Documents & Real Indexed Chunks for RAG
    seed_docs = [
        (
            "Enterprise Maintenance SLA & Escalation Policy 2026",
            "Maintenance_SLA_Policy_2026.pdf",
            "SOP & Operations",
            482300,
            "Standard operating procedures for maintenance triage, response SLAs, and spending approval thresholds.",
            "Critical maintenance incidents (HVAC chiller failures, life-safety alarms, power outages, active water leaks) require a 4-hour on-site response SLA and immediate notification to the Operations Manager. High priority incidents (elevators, hot water boosters, security access) require an 8 to 12-hour SLA. Any repair estimated above $2,500 requires formal review in the Approval Centre before vendor dispatch, unless classified as an emergency life-safety mitigation. Standard and low priority repairs under $2,500 may be auto-approved by the Workflow Automation Agent.",
        ),
        (
            "Commercial Master Lease Renewal & Notice Guidelines",
            "Master_Lease_Renewal_Guidelines.pdf",
            "Lease Agreements",
            615400,
            "Lease renewal notice periods, escalation clauses, and tenant improvement allowance rules.",
            "Commercial enterprise tenants must submit written lease renewal intent at least 180 days prior to expiration. Annual base rent escalations default to 3.25% or CPI-U, whichever is lower, capped at 4.5% for Platinum tier REIT accounts. Tenant Improvement (TI) allowances exceeding $50 per square foot require dual sign-off from the Portfolio Operations Director and Legal Counsel via the Approval Centre. Early termination requests trigger a mandatory financial impact brief generated by the Reporting Agent.",
        ),
        (
            "HVAC Preventive Maintenance & Energy Compliance Manual",
            "HVAC_Compliance_Manual_v4.pdf",
            "Maintenance Manuals",
            924100,
            "Quarterly chiller plant calibration, filter schedules, and LEED Platinum energy compliance rules.",
            "Chiller plants and air handling units in LEED Platinum commercial towers must undergo differential pressure calibration every 90 days. A variance exceeding 10% in chilled water differential pressure triggers an automated BMS warning and creates a Critical Maintenance Ticket. MERV-14 filtration banks must be replaced semi-annually, and all vendor service logs must be uploaded to the Property Management document vault within 48 hours of work completion.",
        ),
        (
            "AI Governance, Security & Human-in-the-Loop Policy",
            "AI_Governance_HITL_Policy.pdf",
            "Compliance",
            341200,
            "Enterprise guardrails for autonomous AI agents, PII handling, and human escalation rules.",
            "All PropertyOps AI agents operate under strict Role-Based Access Control (RBAC) and full audit logging. AI Assistant responses must cite verified Knowledge Base documents whenever referencing lease terms, SLA timelines, or financial policies. If confidence falls below 80%, or if a tenant requests legal interpretation or contract modification, the conversation must be escalated to a Senior Operations Specialist using the Human Escalation workflow. SOC 2 Type II audit logs are retained for a minimum of 365 days.",
        ),
    ]

    for title, fname, cat, fsize, summary, full_text in seed_docs:
        doc = KnowledgeDocument(
            title=title,
            filename=fname,
            file_type="pdf",
            file_size=fsize,
            category=cat,
            status="indexed",
            uploaded_by="Anil Birada",
            summary=summary,
        )
        db.add(doc)
        db.flush()
        chunks = chunk_pages([(1, full_text)])
        for ch in chunks:
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=ch["chunk_index"],
                    content=ch["content"],
                    page_number=ch["page_number"],
                    token_count=ch["token_count"],
                )
            )
        doc.chunk_count = len(chunks)

    # 7. AI Agents (5 specialized enterprise agents)
    agents = [
        AIAgent(
            slug="customer-support-agent",
            name="Customer Support Agent",
            agent_type="Customer Support",
            description="Autonomously triages tenant inquiries, classifies maintenance urgency against SLAs, drafts empathetic updates, and escalates high-risk tickets.",
            status="active",
            model="LangGraph + Enterprise RAG",
            total_executions=1428,
            success_rate=98.4,
            avg_latency_ms=540,
            capabilities=["Ticket Triage", "SLA Classification", "Tenant Updates", "Escalation Routing"],
            last_run_at=now - timedelta(minutes=8),
        ),
        AIAgent(
            slug="knowledge-retrieval-agent",
            name="Knowledge Retrieval Agent",
            agent_type="Knowledge Retrieval",
            description="Performs grounded RAG search across lease agreements, SOPs, compliance manuals, and vendor contracts with exact page-level citations.",
            status="active",
            model="LangGraph + Hybrid RAG",
            total_executions=2194,
            success_rate=99.1,
            avg_latency_ms=410,
            capabilities=["Document RAG", "Clause Extraction", "Citation Verification", "Policy Q&A"],
            last_run_at=now - timedelta(minutes=3),
        ),
        AIAgent(
            slug="workflow-automation-agent",
            name="Workflow Automation Agent",
            agent_type="Workflow Automation",
            description="Orchestrates multi-step operational workflows, routes spend approvals above policy limits, and assigns field tasks automatically.",
            status="active",
            model="LangGraph State Machine",
            total_executions=876,
            success_rate=97.6,
            avg_latency_ms=680,
            capabilities=["Approval Routing", "Task Assignment", "Vendor Dispatch", "Policy Gates"],
            last_run_at=now - timedelta(minutes=22),
        ),
        AIAgent(
            slug="integration-agent",
            name="Integration Agent",
            agent_type="Integration",
            description="Synchronizes property, tenant, and financial records across Salesforce CRM, SAP ERP, Email, WhatsApp Business, and cloud storage.",
            status="active",
            model="LangGraph + Connector Mesh",
            total_executions=3110,
            success_rate=99.5,
            avg_latency_ms=390,
            capabilities=["CRM Sync", "ERP Ledger Sync", "WhatsApp Alerts", "Webhook Recovery"],
            last_run_at=now - timedelta(minutes=5),
        ),
        AIAgent(
            slug="reporting-agent",
            name="Reporting Agent",
            agent_type="Reporting",
            description="Compiles executive portfolio briefings, occupancy trend forecasts, SLA compliance scorecards, and exportable board reports.",
            status="active",
            model="LangGraph + SQL Analytics",
            total_executions=412,
            success_rate=99.2,
            avg_latency_ms=890,
            capabilities=["Executive Briefs", "Occupancy Analytics", "SLA Audits", "CSV/JSON Export"],
            last_run_at=now - timedelta(hours=1),
        ),
    ]
    db.add_all(agents)
    db.flush()

    db.add_all([
        AgentExecution(
            agent_id=agents[0].id,
            agent_name=agents[0].name,
            trigger_input="BMS alert: Chiller Plant #2 pressure drop at One Hudson Financial Tower",
            output_summary="Classified as Critical (4h SLA). Created MNT-2026-1041 and assigned Marcus Vance.",
            steps_trace=[
                {"node": "intake_validator", "status": "completed", "detail": "Parsed BMS telemetry payload"},
                {"node": "ticket_triage", "status": "completed", "detail": "Matched Critical HVAC SLA policy"},
                {"node": "audit_logger", "status": "completed", "detail": "Logged dispatch decision"},
            ],
            status="completed",
            latency_ms=512,
            triggered_by="BMS Webhook",
            created_at=now - timedelta(hours=3),
        ),
        AgentExecution(
            agent_id=agents[1].id,
            agent_name=agents[1].name,
            trigger_input="Verify lease renewal notice window for Apex Commercial REIT",
            output_summary="Retrieved 180-day written notice requirement and 3.25% CPI cap from Master Lease Renewal Guidelines.",
            steps_trace=[
                {"node": "intake_validator", "status": "completed", "detail": "Parsed policy query"},
                {"node": "vector_tfidf_retrieval", "status": "completed", "detail": "Matched 2 high-relevance chunks"},
                {"node": "citation_grounding", "status": "completed", "detail": "Attached page 1 citations"},
            ],
            status="completed",
            latency_ms=388,
            triggered_by="Sarah Jenkins",
            created_at=now - timedelta(hours=2),
        ),
        AgentExecution(
            agent_id=agents[2].id,
            agent_name=agents[2].name,
            trigger_input="Evaluate vendor quote $4,850 for Chiller Plant #2 repair",
            output_summary="Spend exceeds $2,500 threshold; routed to Approval Centre for Operations Manager review.",
            steps_trace=[
                {"node": "workflow_graph_eval", "status": "completed", "detail": "Loaded Maintenance Spend Approval graph"},
                {"node": "approval_gate_check", "status": "completed", "detail": "Threshold exceeded ($4,850 > $2,500)"},
            ],
            status="completed",
            latency_ms=645,
            triggered_by="Workflow Engine",
            created_at=now - timedelta(hours=1),
        ),
    ])

    # 8. Initial AI Conversation
    conv = AIConversation(
        user_id=users[0].id,
        title="Maintenance SLA & Spend Approval Thresholds",
        status="active",
    )
    db.add(conv)
    db.flush()
    db.add_all([
        AIMessage(
            conversation_id=conv.id,
            role="user",
            content="What is our SLA for critical HVAC incidents and when is human approval required?",
            citations=[],
            agent_used="Knowledge Retrieval Agent",
            confidence=1.0,
        ),
        AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=(
                "Per the **Enterprise Maintenance SLA & Escalation Policy 2026**, critical maintenance incidents "
                "(including HVAC chiller failures) require a **4-hour on-site response SLA** and immediate notification to the Operations Manager.\n\n"
                "Any repair estimated **above $2,500** requires formal review in the **Approval Centre** before vendor dispatch, "
                "unless classified as an emergency life-safety mitigation."
            ),
            citations=[
                {
                    "doc_id": 1,
                    "title": "Enterprise Maintenance SLA & Escalation Policy 2026",
                    "category": "SOP & Operations",
                    "page": 1,
                    "snippet": "Critical maintenance incidents (HVAC chiller failures, life-safety alarms...) require a 4-hour on-site response SLA...",
                    "score": 0.96,
                }
            ],
            agent_used="Knowledge Retrieval Agent",
            confidence=0.96,
        ),
    ])

    # 9. Workflows & Runs
    workflows = [
        Workflow(
            name="High-Value Maintenance Spend Approval",
            description="Automatically routes repair estimates exceeding $2,500 to Operations & Finance reviewers before issuing vendor POs.",
            trigger_type="event",
            assigned_role="Operations Manager",
            requires_approval=True,
            status="active",
            steps=[
                {"step": 1, "action": "Validate ticket & vendor quote", "agent": "Customer Support Agent"},
                {"step": 2, "action": "Verify SLA & spend cap policy", "agent": "Knowledge Retrieval Agent"},
                {"step": 3, "action": "Route to Approval Centre", "agent": "Workflow Automation Agent"},
                {"step": 4, "action": "Sync approved PO to SAP ERP", "agent": "Integration Agent"},
            ],
            run_count=64,
            success_rate=98.4,
            created_by="Anil Birada",
        ),
        Workflow(
            name="180-Day Enterprise Lease Renewal Pipeline",
            description="Detects upcoming commercial lease expirations, extracts escalation terms via RAG, and schedules account review.",
            trigger_type="schedule",
            assigned_role="Property Manager",
            requires_approval=True,
            status="active",
            steps=[
                {"step": 1, "action": "Scan leases expiring in 180 days", "agent": "Reporting Agent"},
                {"step": 2, "action": "Extract renewal & CPI clauses", "agent": "Knowledge Retrieval Agent"},
                {"step": 3, "action": "Draft renewal proposal & seek approval", "agent": "Workflow Automation Agent"},
            ],
            run_count=29,
            success_rate=96.5,
            created_by="Sarah Jenkins",
        ),
        Workflow(
            name="Tenant WhatsApp & Email SLA Escalation",
            description="Sends proactive status updates to enterprise tenants when ticket SLA reaches 75% elapsed time.",
            trigger_type="event",
            assigned_role="Support Lead",
            requires_approval=False,
            status="active",
            steps=[
                {"step": 1, "action": "Monitor active SLA timers", "agent": "Customer Support Agent"},
                {"step": 2, "action": "Dispatch WhatsApp & Email notification", "agent": "Integration Agent"},
            ],
            run_count=182,
            success_rate=99.4,
            created_by="Anil Birada",
        ),
    ]
    db.add_all(workflows)
    db.flush()

    # 10. Approvals
    approvals = [
        ApprovalRequest(
            title="Approve $4,850 Emergency Chiller Plant #2 Valve & Transducer Repair",
            category="Maintenance Spend",
            description="Ticket MNT-2026-1041 at One Hudson Financial Tower exceeds the $2,500 auto-approval threshold. Certified mechanical vendor quote attached.",
            requested_by="Workflow Automation Agent",
            reviewer_name="Pending Review",
            priority="critical",
            amount=4850.0,
            status="pending",
            audit_trail=[
                {"action": "created", "actor": "Workflow Automation Agent", "note": "Auto-routed per Maintenance SLA Policy 2026", "timestamp": (now - timedelta(hours=2)).isoformat()},
            ],
        ),
        ApprovalRequest(
            title="Approve $3,200 Freight Elevator B Safety Edge Sensor Kit",
            category="Maintenance Spend",
            description="Ticket MNT-2026-1042 at Midtown Exchange Plaza. OEM elevator parts required to restore full loading dock operations.",
            requested_by="Sarah Jenkins",
            reviewer_name="Pending Review",
            priority="high",
            amount=3200.0,
            status="pending",
            audit_trail=[
                {"action": "created", "actor": "Sarah Jenkins", "note": "Submitted with vendor SLA guarantee", "timestamp": (now - timedelta(hours=5)).isoformat()},
            ],
        ),
        ApprovalRequest(
            title="Renewal Term Sheet — Northstar Capital Partners (3.25% Escalation)",
            category="Lease Renewal",
            description="5-year renewal at One Hudson Financial Tower with $45/sq ft TI allowance, within enterprise policy bounds.",
            requested_by="Marcus Vance",
            reviewer_name="Pending Review",
            priority="high",
            amount=5820000.0,
            status="pending",
            audit_trail=[
                {"action": "created", "actor": "Marcus Vance", "note": "Verified clauses via Knowledge Retrieval Agent", "timestamp": (now - timedelta(days=1)).isoformat()},
            ],
        ),
        ApprovalRequest(
            title="Solar Microgrid Inverter Preventive Maintenance Contract",
            category="Vendor Contract",
            description="Annual preventive maintenance contract for Bayfront Innovation Center.",
            requested_by="Elena Rostova",
            reviewer_name="Anil Birada",
            priority="medium",
            amount=14500.0,
            status="approved",
            decision_notes="Approved — aligns with Q4 sustainability budget.",
            reviewed_at=now - timedelta(days=2),
            audit_trail=[
                {"action": "created", "actor": "Elena Rostova", "note": "Annual renewal", "timestamp": (now - timedelta(days=3)).isoformat()},
                {"action": "approved", "actor": "Anil Birada", "note": "Approved — aligns with Q4 sustainability budget.", "timestamp": (now - timedelta(days=2)).isoformat()},
            ],
        ),
    ]
    db.add_all(approvals)
    db.flush()

    db.add_all([
        WorkflowRun(
            workflow_id=workflows[0].id,
            workflow_name=workflows[0].name,
            status="awaiting_approval",
            triggered_by="BMS Alert Engine",
            assigned_to="Anil Birada",
            context_summary="Chiller Plant #2 repair ($4,850) awaiting approval",
            approval_id=approvals[0].id,
            started_at=now - timedelta(hours=2),
        ),
        WorkflowRun(
            workflow_id=workflows[2].id,
            workflow_name=workflows[2].name,
            status="completed",
            triggered_by="SLA Monitor",
            assigned_to="Support Lead",
            context_summary="Notified Lumina Retail Group via WhatsApp & Email on MNT-2026-1042",
            started_at=now - timedelta(hours=4),
            completed_at=now - timedelta(hours=4) + timedelta(seconds=12),
        ),
    ])

    # 11. Integrations (CRM, ERP, Email, WhatsApp, Document Storage, External APIs)
    integrations = [
        Integration(
            slug="salesforce-crm",
            name="Salesforce Enterprise CRM",
            category="CRM",
            provider="Salesforce",
            description="Bi-directional sync of enterprise accounts, contacts, and lease renewal opportunities.",
            status="connected",
            endpoint_url="https://api.salesforce.com/services/data/v61.0",
            sync_frequency="Every 15 mins",
            records_synced=14280,
            last_sync_at=now - timedelta(minutes=7),
            config={"bidirectional": True, "objects": ["Account", "Contact", "Opportunity"]},
        ),
        Integration(
            slug="sap-s4hana-erp",
            name="SAP S/4HANA Finance ERP",
            category="ERP",
            provider="SAP",
            description="Automated purchase order creation, vendor invoice matching, and rent ledger reconciliation.",
            status="connected",
            endpoint_url="https://erp.propertyops.internal/sap/opu/odata",
            sync_frequency="Every 30 mins",
            records_synced=8940,
            last_sync_at=now - timedelta(minutes=19),
            config={"company_code": "1000", "auto_po_sync": True},
        ),
        Integration(
            slug="microsoft-365-email",
            name="Microsoft 365 & SMTP Relay",
            category="Email",
            provider="Microsoft Graph",
            description="Ingests tenant support emails into tickets and dispatches SLA & approval notifications.",
            status="connected",
            endpoint_url="https://graph.microsoft.com/v1.0/me/mailFolders",
            sync_frequency="Real-time webhook",
            records_synced=24610,
            last_sync_at=now - timedelta(minutes=2),
            config={"mailbox": "enterprise-ops@propertyops.ai", "inbound_triage": True},
        ),
        Integration(
            slug="whatsapp-business-api",
            name="WhatsApp Business Enterprise",
            category="WhatsApp",
            provider="Meta Cloud API",
            description="Instant tenant maintenance updates, technician ETA alerts, and interactive approval pings.",
            status="connected",
            endpoint_url="https://graph.facebook.com/v20.0/messages",
            sync_frequency="Real-time webhook",
            records_synced=6320,
            last_sync_at=now - timedelta(minutes=11),
            config={"templates_verified": 12, "escalation_channel": True},
        ),
        Integration(
            slug="aws-s3-document-vault",
            name="Enterprise Document Storage (S3)",
            category="Document Storage",
            provider="Amazon S3 / SharePoint",
            description="Encrypted storage for lease PDFs, building schematics, inspection reports, and RAG ingestion.",
            status="connected",
            endpoint_url="s3://propertyops-enterprise-vault-prod",
            sync_frequency="On upload",
            records_synced=3842,
            last_sync_at=now - timedelta(minutes=34),
            config={"encryption": "AES-256-KMS", "auto_rag_index": True},
        ),
        Integration(
            slug="bms-iot-gateway",
            name="Building BMS & IoT Telemetry API",
            category="External API",
            provider="Honeywell / Niagara API",
            description="Streams HVAC, elevator, and energy telemetry into PropertyOps AI for predictive maintenance.",
            status="disconnected",
            endpoint_url="https://iot-gateway.propertyops.ai/v2/telemetry",
            sync_frequency="Every 5 mins",
            records_synced=112400,
            last_sync_at=now - timedelta(hours=6),
            config={"protocol": "REST + MQTT", "alert_threshold": "10%"},
        ),
    ]
    db.add_all(integrations)

    # 12. Audit Logs
    db.add_all([
        AuditLog(
            actor="Anil Birada",
            actor_role="admin",
            action="APPROVAL_GRANTED",
            resource="Approval #4 (Solar Microgrid Contract)",
            details="Approved $14,500 annual preventive maintenance contract.",
            ip_address="10.24.0.14",
            status="success",
            created_at=now - timedelta(days=2),
        ),
        AuditLog(
            actor="Sarah Jenkins",
            actor_role="operations_manager",
            action="DOCUMENT_INDEXED",
            resource="Knowledge Base (Maintenance_SLA_Policy_2026.pdf)",
            details="Indexed 1 chunk into RAG retrieval store.",
            ip_address="10.24.0.29",
            status="success",
            created_at=now - timedelta(days=1),
        ),
        AuditLog(
            actor="Workflow Automation Agent",
            actor_role="system",
            action="WORKFLOW_ROUTED",
            resource="Approval #1 (Chiller Plant #2 Repair)",
            details="Escalated $4,850 repair quote to Approval Centre.",
            ip_address="127.0.0.1",
            status="success",
            created_at=now - timedelta(hours=2),
        ),
        AuditLog(
            actor="Marcus Vance",
            actor_role="property_manager",
            action="TICKET_UPDATED",
            resource="Maintenance MNT-2026-1041",
            details="Updated status to in_progress and dispatched HVAC engineer.",
            ip_address="10.24.0.41",
            status="success",
            created_at=now - timedelta(hours=1),
        ),
    ])

    db.commit()
