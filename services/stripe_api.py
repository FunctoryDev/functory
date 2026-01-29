# services/stripe_api.py
"""
Stripe integration for token top-ups.
Provides endpoints for creating Stripe Checkout sessions.
"""
from __future__ import annotations

import os
from typing import Optional, Dict, Any, List

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_jwt_user, User

router = APIRouter(prefix="/stripe", tags=["stripe"])

# Configuration from environment
STRIPE_ENABLED = os.getenv("STRIPE_ENABLED", "false").lower() in ("true", "1", "yes")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PUBLIC_KEY = os.getenv("STRIPE_PUBLIC_KEY", "")

# Initialize Stripe
stripe.api_key = STRIPE_SECRET_KEY

# Pricing configuration
# $1 = 1000 tokens (10 tokens per cent)
TOKENS_PER_CENT = 10

# Predefined packs (amounts in USD cents)
TOKEN_PACKS: List[Dict[str, Any]] = [
    {
        "id": "pack_100k",
        "tokens": 100_000,
        "price_cents": 500,
        "label": "100K tokens",
        "popular": False,
    },
    {
        "id": "pack_500k",
        "tokens": 500_000,
        "price_cents": 2000,
        "label": "500K tokens",
        "popular": True,
    },
    {
        "id": "pack_1m",
        "tokens": 1_000_000,
        "price_cents": 3500,
        "label": "1M tokens",
        "popular": False,
    },
]


# ======================== Pydantic Schemas ========================


class CheckoutSessionRequest(BaseModel):
    pack_id: Optional[str] = None
    custom_amount_cents: Optional[int] = None
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
    session_id: str


class StripeConfigResponse(BaseModel):
    public_key: str
    packs: List[Dict[str, Any]]
    tokens_per_cent: int
    min_custom_cents: int
    max_custom_cents: int


# ======================== Endpoints ========================


@router.get("/config", response_model=StripeConfigResponse)
async def get_stripe_config() -> StripeConfigResponse:
    """
    Public endpoint returning Stripe public key and available token packs.
    No authentication required.
    """
    return StripeConfigResponse(
        public_key=STRIPE_PUBLIC_KEY,
        packs=[
            {
                **pack,
                "price_display": f"${pack['price_cents'] / 100:.2f}",
            }
            for pack in TOKEN_PACKS
        ],
        tokens_per_cent=TOKENS_PER_CENT,
        min_custom_cents=100,  # Minimum $1
        max_custom_cents=100000,  # Maximum $1000
    )


@router.post("/checkout-session", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    body: CheckoutSessionRequest,
    request: Request,
    current: User = Depends(dep_jwt_user),
):
    """
    Create a Stripe Checkout session for token purchase.
    Requires authentication.
    """
    if not STRIPE_SECRET_KEY:
        raise HTTPException(503, "Stripe not configured on this server")

    # Determine amount and tokens based on pack or custom amount
    if body.pack_id:
        pack = next((p for p in TOKEN_PACKS if p["id"] == body.pack_id), None)
        if not pack:
            raise HTTPException(400, f"Invalid pack_id: {body.pack_id}")
        amount_cents = pack["price_cents"]
        tokens = pack["tokens"]
        description = f"Functory Token Pack: {pack['label']}"
    elif body.custom_amount_cents:
        if body.custom_amount_cents < 100:
            raise HTTPException(400, "Minimum amount is $1 (100 cents)")
        if body.custom_amount_cents > 100000:
            raise HTTPException(400, "Maximum amount is $1000")
        amount_cents = body.custom_amount_cents
        tokens = amount_cents * TOKENS_PER_CENT
        description = f"Functory Tokens: {tokens:,} tokens"
    else:
        raise HTTPException(400, "Either pack_id or custom_amount_cents required")

    # Build success/cancel URLs
    base_url = _get_base_url(request)
    success_url = body.success_url or f"{base_url}/account/transactions?payment=success"
    cancel_url = body.cancel_url or f"{base_url}/pricing?payment=cancelled"

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": description,
                            "description": f"{tokens:,} tokens for your Functory account",
                        },
                        "unit_amount": amount_cents,
                    },
                    "quantity": 1,
                }
            ],
            mode="payment",
            success_url=success_url + "&session_id={CHECKOUT_SESSION_ID}",
            cancel_url=cancel_url,
            customer_email=current.email,
            metadata={
                "user_id": current.id,
                "tenant_id": current.tenant_id,
                "tokens": str(tokens),
                "type": "token_topup",
            },
            expires_after_completion={"enabled": False},
        )

        return CheckoutSessionResponse(
            checkout_url=checkout_session.url,
            session_id=checkout_session.id,
        )
    except stripe.error.StripeError as e:
        raise HTTPException(502, f"Stripe error: {str(e)}")


# ======================== Helpers ========================


def _get_base_url(request: Request) -> str:
    """
    Extract the base URL from the request, respecting proxy headers.
    """
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.url.netloc)
    return f"{proto}://{host}"
