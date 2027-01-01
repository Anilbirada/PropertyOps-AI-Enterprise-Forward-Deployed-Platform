from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Authentication ---
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="operations_manager")
    department: str = Field(default="Operations")
    organization_name: Optional[str] = Field(default=None, max_length=200)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(..., min_length=4, max_length=64)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserOut(ORMModel):
    id: int
    organization_id: int
    full_name: str
    email: str
    role: str
    department: str
    is_active: bool
    mfa_enabled: bool
    permissions: List[str] = Field(default_factory=list)
    last_login: Optional[datetime] = None
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    session_id: str = ""
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    department: Optional[str] = Field(default=None, max_length=100)
    mfa_enabled: Optional[bool] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class OrgPermissionOverrideRequest(BaseModel):
    role_name: str
    permission_code: str
    granted: bool = True


# --- Customers ---
class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    company: str = Field(..., min_length=2, max_length=180)
    email: EmailStr
    phone: str = ""
    segment: str = "Enterprise"
    status: str = "active"
    tier: str = "Platinum"
    portfolio_value: float = Field(default=0.0, ge=0)
    properties_count: int = Field(default=0, ge=0)
    account_manager: str = "Sarah Jenkins"
    notes: str = ""


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    company: Optional[str] = Field(default=None, min_length=2, max_length=180)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    segment: Optional[str] = None
    status: Optional[str] = None
    tier: Optional[str] = None
    portfolio_value: Optional[float] = Field(default=None, ge=0)
    properties_count: Optional[int] = Field(default=None, ge=0)
    account_manager: Optional[str] = None
    notes: Optional[str] = None


class CustomerOut(ORMModel):
    id: int
    organization_id: int
    name: str
    company: str
    email: str
    phone: str
    segment: str
    status: str
    tier: str
    portfolio_value: float
    properties_count: int
    account_manager: str
    notes: str
    created_at: datetime
    updated_at: datetime


# --- Properties ---
class PropertyDocumentOut(ORMModel):
    id: int
    name: str
    doc_type: str
    file_size: str
    uploaded_by: str
    created_at: datetime


class PropertyCreate(BaseModel):
    customer_id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=200)
    code: str = Field(..., min_length=2, max_length=50)
    property_type: str = "Commercial Office"
    address: str = Field(..., min_length=3, max_length=300)
    city: str = Field(..., min_length=2, max_length=100)
    country: str = "United States"
    status: str = "occupied"
    units_total: int = Field(default=1, ge=1)
    occupancy_rate: float = Field(default=92.0, ge=0, le=100)
    monthly_revenue: float = Field(default=0.0, ge=0)
    owner_name: str = ""
    owner_email: str = ""
    tenant_name: str = ""
    tenant_email: str = ""
    image_url: str = ""
    amenities: List[str] = Field(default_factory=list)


class PropertyUpdate(BaseModel):
    customer_id: Optional[int] = None
    name: Optional[str] = None
    property_type: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    status: Optional[str] = None
    units_total: Optional[int] = Field(default=None, ge=1)
    occupancy_rate: Optional[float] = Field(default=None, ge=0, le=100)
    monthly_revenue: Optional[float] = Field(default=None, ge=0)
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    tenant_name: Optional[str] = None
    tenant_email: Optional[str] = None
    image_url: Optional[str] = None
    amenities: Optional[List[str]] = None


class PropertyOut(ORMModel):
    id: int
    organization_id: int
    customer_id: Optional[int]
    name: str
    code: str
    property_type: str
    address: str
    city: str
    country: str
    status: str
    units_total: int
    occupancy_rate: float
    monthly_revenue: float
    owner_name: str
    owner_email: str
    tenant_name: str
    tenant_email: str
    image_url: str
    amenities: List[str]
    documents: List[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# --- Maintenance Tickets ---
class TicketCreate(BaseModel):
    property_id: Optional[int] = None
    property_name: str = ""
    customer_name: str = ""
    title: str = Field(..., min_length=3, max_length=250)
    description: str = ""
    category: str = "HVAC"
    priority: str = Field(default="medium", pattern="^(critical|high|medium|low)$")
    assigned_to: str = "Unassigned"
    estimated_cost: float = Field(default=0.0, ge=0)
    sla_due: str = "24h"


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=250)
    description: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = Field(default=None, pattern="^(critical|high|medium|low)$")
    status: Optional[str] = Field(
        default=None,
        pattern="^(open|assigned|in_progress|pending_approval|resolved|closed)$",
    )
    assigned_to: Optional[str] = None
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    sla_due: Optional[str] = None


class TicketMessageCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class TicketOut(ORMModel):
    id: int
    organization_id: int
    ticket_number: str
    property_id: Optional[int]
    property_name: str
    customer_name: str
    title: str
    description: str
    category: str
    priority: str
    status: str
    assigned_to: str
    estimated_cost: float
    sla_due: str
    messages: List[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


# --- Knowledge Base ---
class KnowledgeDocumentOut(ORMModel):
    id: int
    organization_id: int
    title: str
    filename: str
    file_type: str
    mime_type: str = "application/pdf"
    file_size: int
    content_hash: str = ""
    version: int = 1
    category: str
    status: str
    chunk_count: int
    uploaded_by: str
    summary: str
    embedding_model: str = "propertyops-dense-v1"
    embedding_dimensions: int = 384
    processing_error: str = ""
    retry_count: int = 0
    processed_at: Optional[datetime] = None
    created_at: datetime


class MessageFeedbackRequest(BaseModel):
    feedback: str = Field(..., pattern="^(up|down)$")


# --- AI Assistant ---
class ChatRequest(BaseModel):
    conversation_id: Optional[int] = None
    message: str = Field(..., min_length=1, max_length=4000)


class EscalateRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)
    escalate_to: str = "Senior Operations Specialist"


# --- Agents ---
class AgentExecuteRequest(BaseModel):
    task_input: str = Field(..., min_length=3, max_length=2000)


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: Optional[str] = Field(default=None, max_length=100)
    agent_slug: Optional[str] = Field(default=None, max_length=80)
    provider: Optional[str] = Field(default=None, max_length=60)
    model: Optional[str] = Field(default=None, max_length=100)


class AgentTestRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=2000)
    provider: Optional[str] = None
    model: Optional[str] = None


class AgentStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(active|paused)$")


# --- Workflows ---
class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    description: str = ""
    category: str = "operations"
    trigger_type: str = "manual"
    trigger_config: dict[str, Any] = Field(default_factory=dict)
    assigned_role: str = "Operations Manager"
    requires_approval: bool = False
    status: str = Field(default="active", pattern="^(active|draft|paused)$")
    steps: List[dict[str, Any]] = Field(default_factory=list)
    graph_json: Optional[dict[str, Any]] = None
    change_notes: str = "Initial workflow version"


class WorkflowUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    trigger_type: Optional[str] = None
    trigger_config: Optional[dict[str, Any]] = None
    assigned_role: Optional[str] = None
    requires_approval: Optional[bool] = None
    status: Optional[str] = Field(default=None, pattern="^(active|draft|paused)$")
    steps: Optional[List[dict[str, Any]]] = None
    graph_json: Optional[dict[str, Any]] = None
    change_notes: str = "Updated workflow definition"


class WorkflowValidateRequest(BaseModel):
    graph_json: Optional[dict[str, Any]] = None
    trigger_type: Optional[str] = None


class WorkflowExecuteRequest(BaseModel):
    input_data: dict[str, Any] = Field(default_factory=dict)
    trigger_type: str = "manual"
    idempotency_key: str = ""
    event_key: str = ""
    async_mode: bool = False
    max_retries: int = Field(default=1, ge=0, le=5)
    timeout_seconds: int = Field(default=30, ge=1, le=300)
    scheduled_for: Optional[datetime] = None


class WorkflowRunRequest(BaseModel):
    context_summary: str = Field(default="Manual enterprise workflow execution")
    assigned_to: str = Field(default="Operations Team")


# --- Approvals ---
class ApprovalCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=250)
    category: str = "maintenance_work_orders"
    description: str = ""
    risk_level: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    priority: str = "high"
    amount: float = Field(default=0.0, ge=0)
    proposed_action: dict[str, Any] = Field(default_factory=dict)
    ai_explanation: str = ""
    supporting_documents: List[dict[str, Any]] = Field(default_factory=list)
    business_impact: str = ""
    assigned_approver_id: Optional[int] = None
    workflow_execution_id: Optional[int] = None
    expiry_hours: Optional[int] = Field(default=None, ge=-24, le=720)


class ApprovalActionNotes(BaseModel):
    notes: str = Field(default="", max_length=2000)


class ApprovalInfoRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)


class ApprovalCommentCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)


# --- Integrations ---
class IntegrationCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=80)
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(..., min_length=2, max_length=60)
    provider: str = Field(..., min_length=2, max_length=100)
    description: str = ""
    mode: str = Field(default="sandbox", pattern="^(sandbox|live)$")
    auth_type: str = "api_key"
    endpoint_url: str = ""
    sync_frequency: str = "Every 15 mins"
    capabilities: List[str] = Field(default_factory=list)
    permissions_scope: List[str] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)
    credentials: dict[str, str] = Field(default_factory=dict)


class IntegrationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(connected|disconnected|degraded)$")
    mode: Optional[str] = Field(default=None, pattern="^(sandbox|live)$")
    endpoint_url: Optional[str] = None
    sync_frequency: Optional[str] = None
    capabilities: Optional[List[str]] = None
    permissions_scope: Optional[List[str]] = None
    config: Optional[dict[str, Any]] = None
    credentials: Optional[dict[str, str]] = None


class IntegrationExecuteRequest(BaseModel):
    operation: str = Field(..., min_length=2, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str = Field(..., min_length=3, max_length=120)
    max_retries: int = Field(default=2, ge=0, le=5)


# --- Admin ---
class AdminUserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = "operations_manager"
    department: str = "Operations"


class AdminUserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    is_active: Optional[bool] = None
    mfa_enabled: Optional[bool] = None


class OrgSettingsUpdate(BaseModel):
    org_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    domain: Optional[str] = None
    timezone: Optional[str] = None
    support_email: Optional[EmailStr] = None
    sso_enabled: Optional[bool] = None
    mfa_required: Optional[bool] = None
    session_timeout_mins: Optional[int] = Field(default=None, ge=15, le=1440)
    ai_auto_approve_threshold: Optional[float] = Field(default=None, ge=0)
    data_retention_days: Optional[int] = Field(default=None, ge=30, le=3650)
