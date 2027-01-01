from sqlalchemy import (
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from ..database.base import Base, TimestampMixin


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("organization_id", "email", name="uq_customers_org_email"),
        CheckConstraint("portfolio_value >= 0", name="ck_customers_portfolio_non_negative"),
        CheckConstraint("properties_count >= 0", name="ck_customers_props_non_negative"),
        Index("ix_customers_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(180), nullable=False, index=True)
    company = Column(String(180), nullable=False, index=True)
    email = Column(String(200), nullable=False)
    phone = Column(String(50), default="", nullable=False)
    segment = Column(String(60), default="Enterprise", nullable=False)
    status = Column(String(40), default="active", nullable=False)
    tier = Column(String(40), default="Platinum", nullable=False)
    portfolio_value = Column(Float, default=0.0, nullable=False)
    properties_count = Column(Integer, default=0, nullable=False)
    account_manager = Column(String(120), default="Sarah Jenkins", nullable=False)
    notes = Column(Text, default="", nullable=False)

    properties = relationship("Property", back_populates="customer", cascade="all, delete-orphan")


class Property(Base, TimestampMixin):
    __tablename__ = "properties"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_properties_org_code"),
        CheckConstraint("units_total >= 1", name="ck_properties_units_positive"),
        CheckConstraint("occupancy_rate >= 0 AND occupancy_rate <= 100", name="ck_properties_occupancy_range"),
        CheckConstraint("monthly_revenue >= 0", name="ck_properties_revenue_non_negative"),
        Index("ix_properties_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    code = Column(String(50), nullable=False)
    property_type = Column(String(80), default="Commercial Office", nullable=False)
    address = Column(String(300), nullable=False)
    city = Column(String(100), nullable=False)
    country = Column(String(100), default="United States", nullable=False)
    status = Column(String(40), default="occupied", nullable=False)
    units_total = Column(Integer, default=1, nullable=False)
    occupancy_rate = Column(Float, default=92.0, nullable=False)
    monthly_revenue = Column(Float, default=0.0, nullable=False)
    owner_name = Column(String(150), default="", nullable=False)
    owner_email = Column(String(200), default="", nullable=False)
    tenant_name = Column(String(150), default="", nullable=False)
    tenant_email = Column(String(200), default="", nullable=False)
    image_url = Column(String(500), default="", nullable=False)
    amenities = Column(JSON, default=list, nullable=False)

    customer = relationship("Customer", back_populates="properties")
    property_documents = relationship("PropertyDocument", back_populates="property", cascade="all, delete-orphan")
    tickets = relationship("MaintenanceTicket", back_populates="property", cascade="all, delete-orphan")


class PropertyDocument(Base, TimestampMixin):
    __tablename__ = "property_documents"
    __table_args__ = (
        Index("ix_prop_docs_org_prop", "organization_id", "property_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    doc_type = Column(String(60), default="Lease", nullable=False)
    file_size = Column(String(40), default="1.0 MB", nullable=False)
    storage_uri = Column(String(500), default="", nullable=False)
    uploaded_by = Column(String(150), default="System", nullable=False)

    property = relationship("Property", back_populates="property_documents")


class MaintenanceTicket(Base, TimestampMixin):
    __tablename__ = "maintenance_tickets"
    __table_args__ = (
        UniqueConstraint("organization_id", "ticket_number", name="uq_tickets_org_number"),
        CheckConstraint("estimated_cost >= 0", name="ck_tickets_cost_non_negative"),
        Index("ix_tickets_org_status_priority", "organization_id", "status", "priority"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    ticket_number = Column(String(40), nullable=False, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    property_name = Column(String(200), default="", nullable=False)
    customer_name = Column(String(180), default="", nullable=False)
    title = Column(String(250), nullable=False)
    description = Column(Text, default="", nullable=False)
    category = Column(String(80), default="HVAC", nullable=False)
    priority = Column(String(40), default="medium", nullable=False)
    status = Column(String(40), default="open", nullable=False)
    assigned_to = Column(String(150), default="Unassigned", nullable=False)
    estimated_cost = Column(Float, default=0.0, nullable=False)
    sla_due = Column(String(60), default="24h", nullable=False)
    messages = Column(JSON, default=list, nullable=False)

    property = relationship("Property", back_populates="tickets")
