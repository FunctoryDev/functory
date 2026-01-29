# tests/gateway/test_helpers_url.py
"""
Tests for apis.gateway.helpers.url
"""
import pytest
from fastapi import HTTPException


class TestIsLogicalPath:
    """Tests for is_logical_path function."""

    def test_recognizes_tmp_path(self):
        """Should recognize tmp/ paths."""
        from apis.gateway.helpers.url import is_logical_path

        assert is_logical_path("tmp/file.txt") is True
        assert is_logical_path("tmp/subdir/file.txt") is True

    def test_recognizes_public_path(self):
        """Should recognize public/ paths."""
        from apis.gateway.helpers.url import is_logical_path

        assert is_logical_path("public/file.txt") is True

    def test_recognizes_private_path(self):
        """Should recognize private/ paths."""
        from apis.gateway.helpers.url import is_logical_path

        assert is_logical_path("private/file.txt") is True

    def test_rejects_other_paths(self):
        """Should reject non-logical paths."""
        from apis.gateway.helpers.url import is_logical_path

        assert is_logical_path("other/file.txt") is False
        assert is_logical_path("/absolute/path") is False
        assert is_logical_path("file.txt") is False

    def test_handles_empty_and_none(self):
        """Should handle empty and None values."""
        from apis.gateway.helpers.url import is_logical_path

        assert is_logical_path("") is False
        assert is_logical_path(None) is False


class TestSanitizeLogicalPath:
    """Tests for sanitize_logical_path function."""

    def test_accepts_valid_paths(self):
        """Should accept valid logical paths."""
        from apis.gateway.helpers.url import sanitize_logical_path

        assert sanitize_logical_path("tmp/file.txt") == "tmp/file.txt"
        assert sanitize_logical_path("public/file.txt") == "public/file.txt"
        assert sanitize_logical_path("private/file.txt") == "private/file.txt"

    def test_strips_leading_slash(self):
        """Should strip leading slashes."""
        from apis.gateway.helpers.url import sanitize_logical_path

        assert sanitize_logical_path("/tmp/file.txt") == "tmp/file.txt"

    def test_normalizes_backslashes(self):
        """Should normalize backslashes to forward slashes."""
        from apis.gateway.helpers.url import sanitize_logical_path

        assert sanitize_logical_path("tmp\\file.txt") == "tmp/file.txt"

    def test_rejects_path_traversal(self):
        """Should reject path traversal attempts."""
        from apis.gateway.helpers.url import sanitize_logical_path

        with pytest.raises(HTTPException) as exc:
            sanitize_logical_path("tmp/../etc/passwd")
        assert exc.value.status_code == 400

    def test_rejects_invalid_root(self):
        """Should reject paths with invalid root."""
        from apis.gateway.helpers.url import sanitize_logical_path

        with pytest.raises(HTTPException) as exc:
            sanitize_logical_path("other/file.txt")
        assert exc.value.status_code == 400


class TestMintDlToken:
    """Tests for mint_dl_token function."""

    def test_creates_valid_token(self):
        """Should create a valid JWT token."""
        from apis.gateway.helpers.url import mint_dl_token
        from jose import jwt
        from apis.gateway.config import DOWNLOAD_JWT_SECRET

        token = mint_dl_token("tmp", "tmp/file.txt", ttl_seconds=3600)

        # Should be decodable
        claims = jwt.decode(token, DOWNLOAD_JWT_SECRET, algorithms=["HS256"])
        assert claims["b"] == "tmp"
        assert claims["k"] == "tmp/file.txt"
        assert "exp" in claims

    def test_includes_expiration(self):
        """Should include expiration time."""
        from apis.gateway.helpers.url import mint_dl_token
        from jose import jwt
        import time
        from apis.gateway.config import DOWNLOAD_JWT_SECRET

        before = int(time.time())
        token = mint_dl_token("public", "public/file.txt", ttl_seconds=3600)
        after = int(time.time())

        claims = jwt.decode(token, DOWNLOAD_JWT_SECRET, algorithms=["HS256"])
        assert claims["exp"] >= before + 3600
        assert claims["exp"] <= after + 3600 + 1


class TestXskHeadersFor:
    """Tests for xsk_headers_for function."""

    def test_includes_tenant_id(self):
        """Should include X-SK-Tenant-Id header."""
        from apis.gateway.helpers.url import xsk_headers_for
        from unittest.mock import MagicMock

        key = MagicMock()
        key.tenant_id = "tenant-123"
        key.user_id = None

        headers = xsk_headers_for(key, {})

        assert headers.get("X-SK-Tenant-Id") == "tenant-123"

    def test_includes_user_id(self):
        """Should include X-SK-User-Id header."""
        from apis.gateway.helpers.url import xsk_headers_for
        from unittest.mock import MagicMock

        key = MagicMock()
        key.tenant_id = None
        key.user_id = "user-456"

        headers = xsk_headers_for(key, {})

        assert headers.get("X-SK-User-Id") == "user-456"

    def test_includes_output_target(self):
        """Should include X-SK-Output-Target from body."""
        from apis.gateway.helpers.url import xsk_headers_for
        from unittest.mock import MagicMock

        key = MagicMock()
        key.tenant_id = None
        key.user_id = None

        body = {"output": {"target": "public"}}
        headers = xsk_headers_for(key, body)

        assert headers.get("X-SK-Output-Target") == "public"

    def test_handles_none_body(self):
        """Should handle None body."""
        from apis.gateway.helpers.url import xsk_headers_for
        from unittest.mock import MagicMock

        key = MagicMock()
        key.tenant_id = "tenant-123"
        key.user_id = None

        headers = xsk_headers_for(key, None)

        assert headers.get("X-SK-Tenant-Id") == "tenant-123"
