# services/saas/stripe_api.py
"""
Stripe integration for SaaS subscriptions.
Handles checkout sessions and subscription management.
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_jwt_user, User, UTC
from core.models.saas import (
    SaasProduct,
    SaasPlan,
    SaasSubscription,
)
from core.models.base import new_uuid
from core.config import utcnow

from services.saas.subscription_service import (
    get_user_subscription,
    create_subscription,
    update_subscription_from_stripe,
)

router = APIRouter(prefix="/api/saas", tags=["saas-stripe"])

# Stripe configuration
STRIPE_ENABLED = os.getenv("STRIPE_ENABLED", "false").lower() in ("true", "1", "yes")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_SAAS_WEBHOOK_SECRET", os.getenv("STRIPE_WEBHOOK_SECRET", ""))

stripe.api_key = STRIPE_SECRET_KEY


# ======================== Pydantic Schemas ========================


class CheckoutSessionRequest(BaseModel):
    plan_id: str
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
    session_id: str


class PortalSessionResponse(BaseModel):
    portal_url: str


# ======================== Helper Functions ========================


def _get_base_url(request: Request) -> str:
    """Extract the base URL from the request."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.url.netloc)
    return f"{proto}://{host}"


async def _ensure_stripe_product(
    session: AsyncSession,
    plan: SaasPlan,
    saas: SaasProduct,
) -> str:
    """
    Ensure Stripe product exists for a plan, create if needed.
    Returns Stripe product ID.
    """
    if plan.stripe_product_id:
        return plan.stripe_product_id

    # Create Stripe product
    product = stripe.Product.create(
        name=f"{saas.name} - {plan.name}",
        description=plan.description or f"Subscription to {saas.name}",
        metadata={
            "saas_id": saas.id,
            "plan_id": plan.id,
            "saas_slug": saas.slug,
        },
    )

    plan.stripe_product_id = product.id
    return product.id


async def _ensure_stripe_price(
    session: AsyncSession,
    plan: SaasPlan,
    product_id: str,
) -> str:
    """
    Ensure Stripe price exists for a plan, create if needed.
    Returns Stripe price ID.
    """
    if plan.stripe_price_id:
        return plan.stripe_price_id

    # Create Stripe price (monthly subscription)
    price = stripe.Price.create(
        product=product_id,
        unit_amount=plan.price_monthly_cents,
        currency="eur",
        recurring={"interval": "month"},
        metadata={
            "plan_id": plan.id,
        },
    )

    plan.stripe_price_id = price.id
    return price.id


async def _get_or_create_stripe_customer(
    session: AsyncSession,
    user: User,
    saas_id: str,
) -> str:
    """
    Get or create a Stripe customer for a user.
    Returns Stripe customer ID.
    """
    # Check if user already has a subscription with a customer ID
    existing = await get_user_subscription(session, user.id, saas_id)
    if existing and existing.stripe_customer_id:
        return existing.stripe_customer_id

    # Create new Stripe customer
    customer = stripe.Customer.create(
        email=user.email,
        metadata={
            "user_id": user.id,
            "saas_id": saas_id,
        },
    )

    return customer.id


# ======================== Endpoints ========================


@router.post("/{saas_id}/stripe/create-checkout-session", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    saas_id: str,
    body: CheckoutSessionRequest,
    request: Request,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Create a Stripe Checkout session for subscribing to a SaaS plan.
    """
    if not STRIPE_SECRET_KEY:
        raise HTTPException(503, "Stripe not configured")

    # Get the SaaS product
    saas = await session.get(SaasProduct, saas_id)
    if not saas:
        raise HTTPException(404, "SaaS product not found")

    if not saas.is_published:
        raise HTTPException(400, "SaaS product is not published")

    # Get the plan
    plan = await session.get(SaasPlan, body.plan_id)
    if not plan or plan.saas_id != saas_id:
        raise HTTPException(404, "Plan not found")

    if not plan.is_active:
        raise HTTPException(400, "Plan is not available")

    if plan.price_monthly_cents == 0:
        raise HTTPException(400, "Cannot create checkout for free plan")

    # Check if user already has an active subscription
    existing = await get_user_subscription(session, current.id, saas_id)
    if existing and existing.status == "active" and existing.plan_id == plan.id:
        raise HTTPException(400, "Already subscribed to this plan")

    # Ensure Stripe product and price exist
    product_id = await _ensure_stripe_product(session, plan, saas)
    price_id = await _ensure_stripe_price(session, plan, product_id)
    await session.commit()

    # Get or create Stripe customer
    customer_id = await _get_or_create_stripe_customer(session, current, saas_id)

    # Build URLs
    base_url = _get_base_url(request)
    success_url = body.success_url or f"{base_url}/s/{saas.slug}?subscription=success"
    cancel_url = body.cancel_url or f"{base_url}/s/{saas.slug}?subscription=cancelled"

    try:
        checkout_session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[
                {
                    "price": price_id,
                    "quantity": 1,
                }
            ],
            mode="subscription",
            success_url=success_url + "&session_id={CHECKOUT_SESSION_ID}",
            cancel_url=cancel_url,
            metadata={
                "user_id": current.id,
                "saas_id": saas_id,
                "plan_id": plan.id,
                "type": "saas_subscription",
            },
            subscription_data={
                "metadata": {
                    "user_id": current.id,
                    "saas_id": saas_id,
                    "plan_id": plan.id,
                },
            },
        )

        return CheckoutSessionResponse(
            checkout_url=checkout_session.url,
            session_id=checkout_session.id,
        )

    except stripe.error.StripeError as e:
        raise HTTPException(502, f"Stripe error: {str(e)}")


@router.post("/{saas_id}/stripe/create-portal-session", response_model=PortalSessionResponse)
async def create_portal_session(
    saas_id: str,
    request: Request,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Create a Stripe Customer Portal session for managing subscription.
    """
    if not STRIPE_SECRET_KEY:
        raise HTTPException(503, "Stripe not configured")

    # Get user's subscription
    subscription = await get_user_subscription(session, current.id, saas_id)
    if not subscription or not subscription.stripe_customer_id:
        raise HTTPException(404, "No subscription found")

    # Get the SaaS for return URL
    saas = await session.get(SaasProduct, saas_id)
    if not saas:
        raise HTTPException(404, "SaaS product not found")

    base_url = _get_base_url(request)
    return_url = f"{base_url}/s/{saas.slug}"

    try:
        portal_session = stripe.billing_portal.Session.create(
            customer=subscription.stripe_customer_id,
            return_url=return_url,
        )

        return PortalSessionResponse(portal_url=portal_session.url)

    except stripe.error.StripeError as e:
        raise HTTPException(502, f"Stripe error: {str(e)}")


# ======================== Webhook Handler ========================


webhook_router = APIRouter(tags=["saas-webhooks"])


@webhook_router.post("/webhooks/saas-stripe")
async def saas_stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """
    Handle Stripe webhook events for SaaS subscriptions.

    Events handled:
    - checkout.session.completed: Create or update subscription
    - customer.subscription.updated: Update subscription status
    - customer.subscription.deleted: Cancel subscription
    - invoice.payment_failed: Mark subscription as past_due
    """
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(503, "Webhook secret not configured")

    # Verify signature
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        raise HTTPException(400, "Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(400, "Invalid signature")

    event_type = event["type"]
    data = event["data"]["object"]

    print(f"[saas-stripe-webhook] Received event: {event_type}")

    if event_type == "checkout.session.completed":
        await _handle_checkout_completed(session, data)

    elif event_type == "customer.subscription.updated":
        await _handle_subscription_updated(session, data)

    elif event_type == "customer.subscription.deleted":
        await _handle_subscription_deleted(session, data)

    elif event_type == "invoice.payment_failed":
        await _handle_payment_failed(session, data)

    await session.commit()
    return {"status": "ok"}


async def _handle_checkout_completed(session: AsyncSession, checkout_session: dict):
    """Handle successful checkout - create or update subscription."""
    metadata = checkout_session.get("metadata", {})

    # Only handle SaaS subscriptions
    if metadata.get("type") != "saas_subscription":
        return

    user_id = metadata.get("user_id")
    saas_id = metadata.get("saas_id")
    plan_id = metadata.get("plan_id")
    customer_id = checkout_session.get("customer")
    subscription_id = checkout_session.get("subscription")

    if not all([user_id, saas_id, plan_id]):
        print(f"[saas-webhook] Missing metadata in checkout session")
        return

    # Check for existing subscription
    existing = await get_user_subscription(session, user_id, saas_id)

    if existing:
        # Update existing subscription
        existing.plan_id = plan_id
        existing.stripe_customer_id = customer_id
        existing.stripe_subscription_id = subscription_id
        existing.status = "active"
        existing.updated_at = utcnow()
    else:
        # Create new subscription
        await create_subscription(
            session=session,
            user_id=user_id,
            saas_id=saas_id,
            plan_id=plan_id,
            stripe_customer_id=customer_id,
            stripe_subscription_id=subscription_id,
            status="active",
        )

    print(f"[saas-webhook] Subscription created/updated for user {user_id} to plan {plan_id}")


async def _handle_subscription_updated(session: AsyncSession, subscription_data: dict):
    """Handle subscription update from Stripe."""
    subscription_id = subscription_data.get("id")
    status = subscription_data.get("status")
    current_period_start = subscription_data.get("current_period_start")
    current_period_end = subscription_data.get("current_period_end")

    # Convert timestamps
    period_start = datetime.fromtimestamp(current_period_start, tz=UTC) if current_period_start else None
    period_end = datetime.fromtimestamp(current_period_end, tz=UTC) if current_period_end else None

    # Get plan from items
    items = subscription_data.get("items", {}).get("data", [])
    plan_id = None
    if items:
        price_id = items[0].get("price", {}).get("id")
        if price_id:
            # Find plan by stripe_price_id
            result = await session.execute(
                select(SaasPlan).where(SaasPlan.stripe_price_id == price_id)
            )
            plan = result.scalars().first()
            if plan:
                plan_id = plan.id

    await update_subscription_from_stripe(
        session=session,
        stripe_subscription_id=subscription_id,
        status=status,
        current_period_start=period_start,
        current_period_end=period_end,
        plan_id=plan_id,
    )

    print(f"[saas-webhook] Subscription {subscription_id} updated to status: {status}")


async def _handle_subscription_deleted(session: AsyncSession, subscription_data: dict):
    """Handle subscription cancellation from Stripe."""
    subscription_id = subscription_data.get("id")

    await update_subscription_from_stripe(
        session=session,
        stripe_subscription_id=subscription_id,
        status="canceled",
    )

    print(f"[saas-webhook] Subscription {subscription_id} canceled")


async def _handle_payment_failed(session: AsyncSession, invoice: dict):
    """Handle failed payment."""
    subscription_id = invoice.get("subscription")

    if subscription_id:
        await update_subscription_from_stripe(
            session=session,
            stripe_subscription_id=subscription_id,
            status="past_due",
        )

        print(f"[saas-webhook] Subscription {subscription_id} marked as past_due")
