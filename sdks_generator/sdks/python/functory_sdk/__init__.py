"""
Functory SDK - Python client for the Functory API.

Usage:
    from functory_sdk import FunctoryClient

    client = FunctoryClient(api_key="your-api-key")

    # Get token balance
    balance = client.get_tokens_balance()

    # Search functions
    results = client.search_functions(q="hello world")

    # Run a function
    result = client.run_function_by_name(
        namespace="demo",
        name="hello-world",
        inputs={"message": "Hello!"}
    )
"""

from .client import FunctoryClient, FunctoryError
from .models import (
    Visibility,
    RunStatus,
    TokensBalanceResponse,
    SearchResponse,
    FunctionSummary,
    FunctionInfo,
    RunByNameRequest,
    RunResult,
)

__version__ = "0.1.0"
__all__ = [
    "FunctoryClient",
    "FunctoryError",
    "Visibility",
    "RunStatus",
    "TokensBalanceResponse",
    "SearchResponse",
    "FunctionSummary",
    "FunctionInfo",
    "RunByNameRequest",
    "RunResult",
]
