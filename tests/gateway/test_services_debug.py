# tests/gateway/test_services_debug.py
"""
Tests for apis.gateway.services.debug
"""
import base64
import io
import zipfile

import pytest


class TestShortenText:
    """Tests for shorten_text function."""

    def test_returns_short_text_unchanged(self):
        """Should return short text unchanged."""
        from apis.gateway.services.debug import shorten_text

        result = shorten_text("hello", limit=100)
        assert result == "hello"

    def test_truncates_long_text(self):
        """Should truncate long text."""
        from apis.gateway.services.debug import shorten_text

        long_text = "a" * 200
        result = shorten_text(long_text, limit=100)

        assert len(result) < 200
        assert "truncated" in result
        assert "+100 chars" in result

    def test_handles_non_string(self):
        """Should convert non-string to string."""
        from apis.gateway.services.debug import shorten_text

        result = shorten_text(12345, limit=100)
        assert result == "12345"


class TestSummarizeFilesArray:
    """Tests for summarize_files_array function."""

    def test_summarizes_files(self):
        """Should summarize file list."""
        from apis.gateway.services.debug import summarize_files_array

        files = [
            {"path": "main.py", "content": "print('hello')"},
            {"path": "utils.py", "content": "def foo(): pass"}
        ]
        summary, entry_src = summarize_files_array(files, "main.py")

        assert "files.count=2" in summary
        assert "main.py" in summary
        assert "print('hello')" in entry_src

    def test_finds_entrypoint_by_hint(self):
        """Should find entrypoint by hint."""
        from apis.gateway.services.debug import summarize_files_array

        files = [
            {"path": "app.py", "content": "app code"},
            {"path": "main.py", "content": "main code"}
        ]
        summary, entry_src = summarize_files_array(files, "app.py")

        assert "app code" in entry_src

    def test_fallback_to_main_py(self):
        """Should fallback to main.py if no hint."""
        from apis.gateway.services.debug import summarize_files_array

        files = [
            {"path": "utils.py", "content": "utils"},
            {"path": "main.py", "content": "main code"}
        ]
        summary, entry_src = summarize_files_array(files, None)

        assert "main code" in entry_src

    def test_handles_empty_files(self):
        """Should handle empty file list."""
        from apis.gateway.services.debug import summarize_files_array

        summary, entry_src = summarize_files_array([], None)

        assert "files.count=0" in summary
        assert entry_src == ""


class TestSummaryFromZip:
    """Tests for summary_from_zip function."""

    def _create_zip_b64(self, files: dict) -> str:
        """Helper to create a base64-encoded ZIP."""
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, content in files.items():
                zf.writestr(name, content)
        return base64.b64encode(bio.getvalue()).decode("ascii")

    def test_summarizes_zip(self):
        """Should summarize ZIP contents."""
        from apis.gateway.services.debug import summary_from_zip

        zip_b64 = self._create_zip_b64({
            "main.py": "print('hello')",
            "utils.py": "def foo(): pass"
        })
        summary, entry_src = summary_from_zip(zip_b64, "main.py")

        assert "zip.count=2" in summary
        assert "main.py" in summary
        assert "print('hello')" in entry_src

    def test_handles_invalid_zip(self):
        """Should handle invalid ZIP data."""
        from apis.gateway.services.debug import summary_from_zip

        summary, entry_src = summary_from_zip("not valid base64!", None)

        assert "invalid" in summary.lower()
        assert entry_src == ""

    def test_finds_entrypoint(self):
        """Should find specified entrypoint."""
        from apis.gateway.services.debug import summary_from_zip

        zip_b64 = self._create_zip_b64({
            "app.py": "app code",
            "main.py": "main code"
        })
        summary, entry_src = summary_from_zip(zip_b64, "app.py")

        assert "app code" in entry_src
