# services/saas/__init__.py
"""
SaaS generation and management services.
"""
from services.saas.gemini_generator import generate_saas_template
from services.saas.subscription_service import (
    get_user_subscription,
    create_subscription,
    update_subscription_from_stripe,
    check_usage_limit,
    increment_usage,
    get_usage_stats,
)
from services.saas.saas_service import (
    create_saas_product,
    get_saas_by_slug,
    get_saas_by_id,
    get_user_saas_products,
    update_saas_product,
    delete_saas_product,
    regenerate_template,
)

__all__ = [
    # Gemini
    "generate_saas_template",
    # Subscription
    "get_user_subscription",
    "create_subscription",
    "update_subscription_from_stripe",
    "check_usage_limit",
    "increment_usage",
    "get_usage_stats",
    # SaaS
    "create_saas_product",
    "get_saas_by_slug",
    "get_saas_by_id",
    "get_user_saas_products",
    "update_saas_product",
    "delete_saas_product",
    "regenerate_template",
]
