"""
Functory SDK Client - Auto-generated from OpenAPI spec.
"""

from __future__ import annotations
import httpx
from typing import Any, Optional
from .models import *


class FunctoryError(Exception):
    """Base exception for Functory SDK."""
    def __init__(self, message: str, status_code: int = 0, detail: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class FunctoryClient:
    """
    Functory API Client.

    Usage:
        client = FunctoryClient(api_key="your-api-key")
        balance = client.get_tokens_balance()
        results = client.search_functions(q="hello")
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.functory.ai",
        timeout: float = 120.0,
    ):
        """
        Initialize the Functory client.

        Args:
            api_key: Your Functory API key
            base_url: API base URL (default: https://api.functory.ai)
            timeout: Request timeout in seconds (default: 120)
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-API-Key": api_key},
            timeout=timeout,
        )

    def __enter__(self) -> "FunctoryClient":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[dict] = None,
        json: Optional[dict] = None,
    ) -> httpx.Response:
        """Make an HTTP request and handle errors."""
        response = self._client.request(method, path, params=params, json=json)
        if response.status_code >= 400:
            detail = ""
            try:
                detail = response.json().get("detail", "")
            except Exception:
                pass
            raise FunctoryError(
                f"API error: {response.status_code}",
                status_code=response.status_code,
                detail=detail,
            )
        return response


    def get_tokens_balance(self) -> TokensBalanceResponse:
        """
        Get token balance
        """
        response = self._request("GET", "/api/v0/tokens")
        data = response.json()
        # Handle both object and integer response formats
        if isinstance(data, int):
            return TokensBalanceResponse(balance=data)
        return TokensBalanceResponse(**data)

    def search_functions(self, q: Optional[str] = None, namespace: Optional[str] = None, visibility: Optional[str] = None) -> SearchResponse:
        """
        Search functions
        """
        params = {"q": q, "namespace": namespace, "visibility": visibility}
        params = {k: v for k, v in params.items() if v is not None}
        response = self._request("GET", "/api/v0/search", params=params)
        return SearchResponse(**response.json())

    def get_function_info_by_name(self, namespace: str, name: str, version: Optional[str] = None) -> FunctionInfo:
        """
        Manifest + description
        """
        params = {"version": version}
        params = {k: v for k, v in params.items() if v is not None}
        response = self._request("GET", f"/api/v0/func/{namespace}/{name}/infos", params=params)
        return FunctionInfo(**response.json())

    def run_function_by_name(self, namespace: str, name: str, inputs: dict[str, Any]) -> RunResult:
        """
        Run by namespace/name (simplified)
        """
        response = self._request("POST", f"/api/v0/func/{namespace}/{name}/run", json={"inputs": inputs})
        return RunResult(**response.json())
