from __future__ import annotations
from typing import Optional
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select, func
from uuid import uuid4

# Utilise les modèles déclarés dans core.py
from core import TokenTransaction, ApiKey  # table: token_transactions

async def get_token_balance(session, user_id: str, tenant_id: Optional[str] = None) -> int:
    stmt = select(func.coalesce(func.sum(TokenTransaction.amount), 0)).where(TokenTransaction.user_id == user_id)
    if tenant_id:
        stmt = stmt.where(TokenTransaction.tenant_id == tenant_id)
    return int((await session.execute(stmt)).scalar_one())

async def grant_tokens(
    session,
    user_id: str,
    tenant_id: str,
    amount: int,
    note: Optional[str] = None,
    api_key_id: Optional[str] = None,
) -> int:
    if amount <= 0:
        raise HTTPException(400, "Grant amount must be > 0")
    txn = TokenTransaction(
        id=uuid4().hex,
        at=datetime.now(timezone.utc),
        kind="credit",
        amount=int(amount),
        note=note,
        api_key_id=api_key_id,
        run_id=None,
        user_id=user_id,
        tenant_id=tenant_id,
    )
    session.add(txn)
    await session.commit()
    return await get_token_balance(session, user_id, tenant_id)

async def spend_tokens(
    session,
    key: ApiKey,
    amount: int,
    note: Optional[str] = None,
    run_id: Optional[str] = None,
) -> int:
    """
    Débite `amount` tokens au nom du user de la clé API.
    - Insère une transaction négative (kind='debit_run') pour éviter le double débit avec charge_run_tokens_if_needed.
    - Vérifie le solde (HTTP 402 sinon).
    - Retourne le solde après débit.
    """
    amount = int(amount)
    # Rien à débiter => retourne le solde courant
    if amount <= 0:
        return await get_token_balance(session, key.user_id, key.tenant_id)

    # Solde courant
    balance = await get_token_balance(session, key.user_id, key.tenant_id)
    if balance < amount:
        raise HTTPException(402, f"Insufficient token balance: have {balance}, need {amount}")

    # Insère le débit (montant négatif, kind aligné sur le reste de l'app)
    txn = TokenTransaction(
        tenant_id=key.tenant_id,
        user_id=key.user_id,
        api_key_id=key.id,
        run_id=run_id,
        kind="debit_run",
        amount=-amount,
        note=note,
        at=datetime.now(timezone.utc),
    )
    session.add(txn)
    await session.commit()

    # Recalcule et renvoie le solde après débit
    return await get_token_balance(session, key.user_id, key.tenant_id)
