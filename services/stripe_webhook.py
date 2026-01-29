# services/stripe_webhook.py
"""
Stripe webhook handler for payment events.
Credits tokens to user accounts upon successful checkout.
"""
from __future__ import annotations

import os

import stripe
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session
from core.models import TokenTransaction
from core.billing import add_token_transaction

router = APIRouter(tags=["webhooks"])

STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """
    Handle Stripe webhook events.
    Security is handled via webhook signature verification (no JWT needed).

    Events handled:
    - checkout.session.completed: Credits tokens to user after successful payment
    """
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(503, "Webhook secret not configured")

    # Verify webhook signature
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        raise HTTPException(400, "Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(400, "Invalid signature")

    # Handle events
    if event["type"] == "checkout.session.completed":
        checkout_session = event["data"]["object"]
        await _handle_checkout_completed(session, checkout_session)

    return {"status": "ok"}


async def _handle_checkout_completed(session: AsyncSession, checkout_session: dict):
    """
    Process a completed checkout session.
    Credits tokens to the user based on metadata stored in the session.
    """
    metadata = checkout_session.get("metadata", {})

    # Only process token top-ups
    if metadata.get("type") != "token_topup":
        print(f"[stripe-webhook] Ignoring non-topup session: {checkout_session.get('id')}")
        return

    user_id = metadata.get("user_id")
    tenant_id = metadata.get("tenant_id")
    tokens_str = metadata.get("tokens")

    if not all([user_id, tenant_id, tokens_str]):
        print(f"[stripe-webhook] Missing metadata in session {checkout_session.get('id')}")
        return

    tokens = int(tokens_str)
    session_id = checkout_session.get("id", "unknown")
    amount_total = checkout_session.get("amount_total", 0)

    # Idempotency check: prevent double-crediting
    existing = await session.scalar(
        select(TokenTransaction.id).where(
            TokenTransaction.note.contains(session_id)
        )
    )
    if existing:
        print(f"[stripe-webhook] Session {session_id} already processed, skipping")
        return

    # Credit tokens using existing billing function
    txn = await add_token_transaction(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        api_key_id=None,
        run_id=None,
        kind="credit",
        amount=tokens,
        note=f"stripe:checkout:{session_id} ({amount_total / 100:.2f} EUR)",
    )
    session.add(txn)

    await session.commit()
    print(f"[stripe-webhook] Credited {tokens:,} tokens to user {user_id} (session: {session_id})")
