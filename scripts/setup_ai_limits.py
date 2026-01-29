#!/usr/bin/env python3
"""
Script pour initialiser les limites d'utilisation IA par défaut.
À exécuter une seule fois pour configurer les limites.
"""
import asyncio
import sys
import os

# Ajouter le répertoire parent au path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from core import SessionLocal, AIUsageLimit
from services.ai_usage import create_limit


async def setup_publish_pricing_limit():
    """Crée la limite de 5 requêtes/jour par utilisateur pour publish_pricing."""
    async with SessionLocal() as session:
        # Vérifier si la limite existe déjà
        existing = await session.execute(
            select(AIUsageLimit).where(
                AIUsageLimit.scope == "user",
                AIUsageLimit.feature_key == "publish_pricing",
                AIUsageLimit.limit_type == "requests",
                AIUsageLimit.period == "day",
            )
        )
        if existing.scalars().first():
            print("✓ La limite publish_pricing (5 req/jour/user) existe déjà.")
            return

        # Créer la limite
        limit = await create_limit(
            session,
            scope="user",
            limit_type="requests",
            period="day",
            limit_value=5,
            feature_key="publish_pricing",
            alert_threshold_pct=60,
            action_on_limit="block",
            description="Limite de génération de pricing IA par utilisateur (5/jour)",
        )
        await session.commit()
        print(f"✓ Limite créée: {limit.id}")
        print(f"  - Scope: user (tous les utilisateurs)")
        print(f"  - Feature: publish_pricing")
        print(f"  - Limite: 5 requêtes/jour")
        print(f"  - Action: block (bloque quand limite atteinte)")


async def main():
    print("=" * 50)
    print("Configuration des limites d'utilisation IA")
    print("=" * 50)

    await setup_publish_pricing_limit()

    print("\n✅ Configuration terminée!")


if __name__ == "__main__":
    asyncio.run(main())
