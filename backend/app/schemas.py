from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="operations_manager")
    department: str = Field(default="Operations")


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    department: str
    is_active: bool
    mfa_enabled: bool
    last_login: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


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


class CustomerOut(BaseModel):
    id: int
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

    class Config:
        from_attributes = True


# --- Properties ---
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
    documents: List[dict[str, Any]] = Field(default_factory=list)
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
    documents: Optional[List[dict[str, Any]]] = None
    amenities: Optional[List[str]] = None


class PropertyOut(BaseModel):
    id: int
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
    documents: List[dict[str, Any]]
    amenities: List[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Maintenance Tickets ---
class TicketCreate(BaseModel):
    property_id: Optional[int] = None
    property_name: str = ""
    customer_name: str = ""
    title: str = Field(..., min_length=3, max_length=250)
    description: str = ""
    category: str = "HVAC"
    priority: str = "medium"
    assigned_to: str = "Unassigned"
    estimated_cost: float = Field(default=0.0, ge=0)
    sla_due: str = "24h"


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    sla_due: Optional[str] = None


class TicketMessageCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class TicketOut(BaseModel):
    id: int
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

    class Config:
        from_attributes = True


# --- Knowledge Base ---
class KnowledgeDocumentOut(BaseModel):
    id: int
    title: str
    filename: str
    file_type: str
    file_size: int
    category: str
    status: str
    chunk_count: int
    uploaded_by: str
    summary: str
    created_at: datetime

    class Config:
        from_attributes = True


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


class AgentStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(active|paused)$")


# --- Workflows ---
class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    description: str = ""
    trigger_type: str = "event"
    assigned_role: str = "Operations Manager"
    requires_approval: bool = True
    steps: List[dict[str, Any]] = Field(default_factory=list)


class WorkflowRunRequest(BaseModel):
    context_summary: str = Field(default="Manual enterprise workflow execution")
    assigned_to: str = Field(default="Operations Team")


# --- Approvals ---
class ApprovalDecision(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected)$")
    notes: str = Field(default="")


# --- Integrations ---
class IntegrationUpdate(BaseModel):
    status: Optional[str] = None
    endpoint_url: Optional[str] = None
    sync_frequency: Optional[str] = None
    config: Optional[dict[str, Any]] = None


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
    org_name: Optional[str] = None
    domain: Optional[str] = None
    timezone: Optional[str] = None
    support_email: Optional[str] = None
    sso_enabled: Optional[bool] = None
    mfa_required: Optional[bool] = None
    session_timeout_mins: Optional[int] = Field(default=None, ge=15, le=1440)
    ai_auto_approve_threshold: Optional[float] = Field(default=None, ge=0)
    data_retention_days: Optional[int] = Field(default=None, ge=30, le=3650)
