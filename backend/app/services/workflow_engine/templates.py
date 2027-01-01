"""
5 Production Enterprise Business Workflow Templates for PropertyOps AI (Phase 6).
"""
from typing import Any, Dict, List

WORKFLOW_TEMPLATES: List[Dict[str, Any]] = [
    {
        "slug": "property-maintenance-management",
        "name": "Property Maintenance Management",
        "category": "Maintenance",
        "trigger_type": "ticket_created",
        "description": "Validates maintenance request, runs Maintenance Triage AI Agent, branches on urgency/cost, prepares ticket draft & approval contract.",
        "graph_json": {
            "nodes": [
                {"id": "n_input", "type": "input", "label": "Maintenance Request Input", "position": {"x": 40, "y": 140}, "config": {"required_fields": ["input.message"]}},
                {"id": "n_triage", "type": "ai_agent", "label": "Maintenance Triage AI", "position": {"x": 280, "y": 140}, "config": {"agent_slug": "maintenance-triage-agent", "prompt_template": "{{input.message}}"}},
                {"id": "n_cond", "type": "condition", "label": "Critical / High Urgency?", "position": {"x": 540, "y": 140}, "config": {"logic": "OR", "rules": [{"field": "nodes.n_triage.structured_data.urgency", "operator": "in", "value": ["critical", "high"]}, {"field": "input.estimated_cost", "operator": ">", "value": 2500}]}},
                {"id": "n_approval", "type": "approval_required", "label": "Human Approval Gate", "position": {"x": 800, "y": 50}, "config": {"title": "Approve High-Urgency Maintenance Draft", "reason": "Urgency or spend threshold exceeded."}},
                {"id": "n_notify", "type": "notification_prep", "label": "Prepare Standard Notice", "position": {"x": 800, "y": 230}, "config": {"channel": "email", "recipient": "ops@propertyops.ai", "subject": "Maintenance Triage Completed", "body": "Draft prepared for {{input.message}}"}},
                {"id": "n_end", "type": "end", "label": "Save Execution Result", "position": {"x": 1060, "y": 140}, "config": {"summary": "Maintenance workflow completed"}},
            ],
            "edges": [
                {"id": "e1", "source": "n_input", "target": "n_triage", "label": "default"},
                {"id": "e2", "source": "n_triage", "target": "n_cond", "label": "default"},
                {"id": "e3", "source": "n_cond", "target": "n_approval", "label": "true"},
                {"id": "e4", "source": "n_cond", "target": "n_notify", "label": "false"},
                {"id": "e5", "source": "n_approval", "target": "n_end", "label": "default"},
                {"id": "e6", "source": "n_notify", "target": "n_end", "label": "default"},
            ],
        },
    },
    {
        "slug": "ai-customer-support",
        "name": "AI Customer Support",
        "category": "Support",
        "trigger_type": "manual",
        "description": "Searches Knowledge Base via Phase 4 RAG, runs Customer Support Agent, checks citations, and prepares escalation payload if unresolved.",
        "graph_json": {
            "nodes": [
                {"id": "n_input", "type": "input", "label": "Customer Question", "position": {"x": 40, "y": 140}, "config": {"required_fields": ["input.message"]}},
                {"id": "n_rag", "type": "rag_retrieval", "label": "Search Knowledge Base", "position": {"x": 280, "y": 140}, "config": {"query_template": "{{input.message}}", "top_k": 3}},
                {"id": "n_support", "type": "ai_agent", "label": "Customer Support Agent", "position": {"x": 540, "y": 140}, "config": {"agent_slug": "customer-support-agent", "prompt_template": "{{input.message}}"}},
                {"id": "n_cond", "type": "condition", "label": "Citations Found?", "position": {"x": 800, "y": 140}, "config": {"logic": "AND", "rules": [{"field": "nodes.n_rag.matched_count", "operator": ">", "value": 0}]}},
                {"id": "n_notify", "type": "notification_prep", "label": "Prepare Escalation", "position": {"x": 1040, "y": 230}, "config": {"channel": "email", "recipient": "support@propertyops.ai", "subject": "Support Escalation Needed", "body": "Unresolved customer question: {{input.message}}"}},
                {"id": "n_end", "type": "end", "label": "Return Support Response", "position": {"x": 1040, "y": 60}, "config": {"summary": "Customer support workflow completed"}},
            ],
            "edges": [
                {"id": "e1", "source": "n_input", "target": "n_rag", "label": "default"},
                {"id": "e2", "source": "n_rag", "target": "n_support", "label": "default"},
                {"id": "e3", "source": "n_support", "target": "n_cond", "label": "default"},
                {"id": "e4", "source": "n_cond", "target": "n_end", "label": "true"},
                {"id": "e5", "source": "n_cond", "target": "n_notify", "label": "false"},
                {"id": "e6", "source": "n_notify", "target": "n_end", "label": "default"},
            ],
        },
    },
    {
        "slug": "document-intelligence",
        "name": "Document Intelligence Pipeline",
        "category": "Knowledge Base",
        "trigger_type": "document_uploaded",
        "description": "Verifies newly indexed Phase 4 RAG documents via hybrid vector retrieval and logs structured extraction summary.",
        "graph_json": {
            "nodes": [
                {"id": "n_input", "type": "input", "label": "Document Upload Event", "position": {"x": 40, "y": 120}, "config": {"required_fields": ["input.query"]}},
                {"id": "n_rag", "type": "rag_retrieval", "label": "Verify Vector Index", "position": {"x": 320, "y": 120}, "config": {"query_template": "{{input.query}}", "top_k": 3}},
                {"id": "n_transform", "type": "transform", "label": "Format Index Summary", "position": {"x": 600, "y": 120}, "config": {"mappings": {"verified_chunks": "nodes.n_rag.matched_count", "query": "input.query"}}},
                {"id": "n_end", "type": "end", "label": "Record Completion", "position": {"x": 880, "y": 120}, "config": {"summary": "Document intelligence verified"}},
            ],
            "edges": [
                {"id": "e1", "source": "n_input", "target": "n_rag", "label": "default"},
                {"id": "e2", "source": "n_rag", "target": "n_transform", "label": "default"},
                {"id": "e3", "source": "n_transform", "target": "n_end", "label": "default"},
            ],
        },
    },
    {
        "slug": "property-management-onboarding",
        "name": "Property Management Onboarding",
        "category": "Portfolio",
        "trigger_type": "property_created",
        "description": "Validates submitted property metadata, retrieves compliance SOPs via RAG, and prepares a structured property summary.",
        "graph_json": {
            "nodes": [
                {"id": "n_input", "type": "input", "label": "Property Submission", "position": {"x": 40, "y": 120}, "config": {"required_fields": ["input.property_name", "input.city"]}},
                {"id": "n_rag", "type": "rag_retrieval", "label": "Retrieve Compliance Docs", "position": {"x": 320, "y": 120}, "config": {"query_template": "compliance lease {{input.property_name}}", "top_k": 2}},
                {"id": "n_transform", "type": "transform", "label": "Build Property Summary", "position": {"x": 600, "y": 120}, "config": {"mappings": {"property": "{{input.property_name}} ({{input.city}})", "policy_matches": "nodes.n_rag.matched_count"}}},
                {"id": "n_end", "type": "end", "label": "Store Property Result", "position": {"x": 880, "y": 120}, "config": {"summary": "Property onboarding workflow completed"}},
            ],
            "edges": [
                {"id": "e1", "source": "n_input", "target": "n_rag", "label": "default"},
                {"id": "e2", "source": "n_rag", "target": "n_transform", "label": "default"},
                {"id": "e3", "source": "n_transform", "target": "n_end", "label": "default"},
            ],
        },
    },
    {
        "slug": "business-reporting-automation",
        "name": "Business Reporting Automation",
        "category": "Analytics",
        "trigger_type": "scheduled",
        "description": "Validates permissions, invokes Reporting Agent over authorized live portfolio metrics, and formats executive summary.",
        "graph_json": {
            "nodes": [
                {"id": "n_input", "type": "input", "label": "Reporting Request", "position": {"x": 40, "y": 120}, "config": {"required_fields": ["input.message"]}},
                {"id": "n_report", "type": "ai_agent", "label": "Reporting AI Agent", "position": {"x": 320, "y": 120}, "config": {"agent_slug": "reporting-agent", "prompt_template": "{{input.message}}"}},
                {"id": "n_transform", "type": "transform", "label": "Package Executive Brief", "position": {"x": 600, "y": 120}, "config": {"mappings": {"report_agent": "nodes.n_report.selected_agent", "tokens": "nodes.n_report.tokens"}}},
                {"id": "n_end", "type": "end", "label": "Store Execution History", "position": {"x": 880, "y": 120}, "config": {"summary": "Business reporting workflow completed"}},
            ],
            "edges": [
                {"id": "e1", "source": "n_input", "target": "n_report", "label": "default"},
                {"id": "e2", "source": "n_report", "target": "n_transform", "label": "default"},
                {"id": "e3", "source": "n_transform", "target": "n_end", "label": "default"},
            ],
        },
    },
]
