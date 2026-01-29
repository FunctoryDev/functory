# core/models/saas.py
"""
Modeles SQLAlchemy pour le systeme SaaS.
- SaasProduct: Definition d'un produit SaaS
- SaasFunction: Mapping SaaS -> fonctions Functory
- SaasPlan: Plans tarifaires (Stripe-based)
- SaasPlanLimit: Limites d'usage par plan/fonction
- SaasSubscription: Abonnements utilisateurs
- SaasUsage: Suivi de consommation mensuelle
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = [
    "SaasProduct",
    "SaasFunction",
    "SaasPlan",
    "SaasPlanLimit",
    "SaasSubscription",
    "SaasUsage",
]


class SaasProduct(Base):
    """A SaaS product created by a Functory user."""

    __tablename__ = "saas_products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text, default=None)

    # Branding configuration (colors, logo URL, hero image, etc.)
    branding_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Gemini prompt for template generation
    gemini_prompt: Mapped[Optional[str]] = mapped_column(Text, default=None)

    # Generated HTML/JS/CSS template
    template_html: Mapped[Optional[str]] = mapped_column(Text, default=None)

    # Publication status
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    functions: Mapped[list["SaasFunction"]] = relationship(
        "SaasFunction", back_populates="saas", cascade="all, delete-orphan"
    )
    plans: Mapped[list["SaasPlan"]] = relationship(
        "SaasPlan", back_populates="saas", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[list["SaasSubscription"]] = relationship(
        "SaasSubscription", back_populates="saas", cascade="all, delete-orphan"
    )


class SaasFunction(Base):
    """Mapping between a SaaS product and a Functory function."""

    __tablename__ = "saas_functions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    saas_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_products.id", ondelete="CASCADE"), index=True
    )
    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE"), index=True
    )

    # Optional alias for the function in SaaS context
    alias: Mapped[Optional[str]] = mapped_column(String(100), default=None)

    # Whether this function is dynamically invoked
    is_dynamic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )

    # Display order
    display_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        UniqueConstraint("saas_id", "function_id", name="uq_saas_function"),
    )

    # Relationships
    saas: Mapped["SaasProduct"] = relationship("SaasProduct", back_populates="functions")


class SaasPlan(Base):
    """A pricing plan for a SaaS product (Stripe-based)."""

    __tablename__ = "saas_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    saas_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_products.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[Optional[str]] = mapped_column(Text, default=None)

    # Pricing (in cents, 0 for free tier)
    price_monthly_cents: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )

    # Stripe integration
    stripe_product_id: Mapped[Optional[str]] = mapped_column(String(100), default=None)
    stripe_price_id: Mapped[Optional[str]] = mapped_column(String(100), default=None, index=True)

    # Plan flags
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )

    # Display order
    display_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )

    # Feature descriptions for display
    features_json: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    saas: Mapped["SaasProduct"] = relationship("SaasProduct", back_populates="plans")
    limits: Mapped[list["SaasPlanLimit"]] = relationship(
        "SaasPlanLimit", back_populates="plan", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[list["SaasSubscription"]] = relationship(
        "SaasSubscription", back_populates="plan"
    )


class SaasPlanLimit(Base):
    """Per-plan per-function usage limits."""

    __tablename__ = "saas_plan_limits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_plans.id", ondelete="CASCADE"), index=True
    )
    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE")
    )

    # Maximum calls per month (-1 for unlimited)
    max_calls_per_month: Mapped[int] = mapped_column(
        Integer, default=100, server_default=text("100")
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        UniqueConstraint("plan_id", "function_id", name="uq_saas_plan_function_limit"),
    )

    # Relationships
    plan: Mapped["SaasPlan"] = relationship("SaasPlan", back_populates="limits")


class SaasSubscription(Base):
    """User subscription to a SaaS plan."""

    __tablename__ = "saas_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    saas_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_products.id", ondelete="CASCADE"), index=True
    )
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_plans.id", ondelete="SET NULL")
    )

    # Stripe integration
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(100), default=None)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), default=None, index=True)

    # Subscription status: active, canceled, past_due, etc.
    status: Mapped[str] = mapped_column(
        String(50), default="active", server_default=text("'active'")
    )

    # Billing period
    current_period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )
    current_period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "saas_id", name="uq_user_saas_subscription"),
    )

    # Relationships
    saas: Mapped["SaasProduct"] = relationship("SaasProduct", back_populates="subscriptions")
    plan: Mapped["SaasPlan"] = relationship("SaasPlan", back_populates="subscriptions")
    usage: Mapped[list["SaasUsage"]] = relationship(
        "SaasUsage", back_populates="subscription", cascade="all, delete-orphan"
    )


class SaasUsage(Base):
    """Monthly usage tracking per subscription per function."""

    __tablename__ = "saas_usage"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    subscription_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("saas_subscriptions.id", ondelete="CASCADE"), index=True
    )
    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE")
    )

    # Usage period
    period_year: Mapped[int] = mapped_column(Integer)
    period_month: Mapped[int] = mapped_column(Integer)

    # Call count
    call_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )

    # Last call timestamp
    last_call_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )

    __table_args__ = (
        UniqueConstraint(
            "subscription_id", "function_id", "period_year", "period_month",
            name="uq_saas_usage_period"
        ),
    )

    # Relationships
    subscription: Mapped["SaasSubscription"] = relationship("SaasSubscription", back_populates="usage")
