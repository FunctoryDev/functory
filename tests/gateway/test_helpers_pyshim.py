# tests/gateway/test_helpers_pyshim.py
"""
Tests for apis.gateway.helpers.pyshim
"""
import base64
import io
import zipfile

import pytest


class TestInjectShimIntoSource:
    """Tests for shim injection into source code."""

    def test_injects_shim_into_clean_source(self):
        """Should inject shim into source without FilePath."""
        from apis.gateway.helpers.pyshim import _inject_shim_into_source, SHIM_FILEPATH

        source = "print('hello')"
        result = _inject_shim_into_source(source)

        assert SHIM_FILEPATH in result
        assert "print('hello')" in result
        assert result.startswith(SHIM_FILEPATH)

    def test_does_not_double_inject(self):
        """Should not inject shim if already present."""
        from apis.gateway.helpers.pyshim import _inject_shim_into_source, SHIM_FILEPATH

        source = f"{SHIM_FILEPATH}\n\nprint('hello')"
        result = _inject_shim_into_source(source)

        # Count occurrences of "class FilePath("
        assert result.count("class FilePath(") == 1


class TestMaybeInjectPyshim:
    """Tests for maybe_inject_pyshim function."""

    def test_injects_into_single_file_content(self):
        """Should inject into single file with content."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim, SHIM_FILEPATH

        body = {
            "filename": "main.py",
            "content": "print('hello')"
        }
        result = maybe_inject_pyshim(body)

        assert SHIM_FILEPATH in result["content"]

    def test_injects_into_single_file_code(self):
        """Should inject into single file with code."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim, SHIM_FILEPATH

        body = {
            "filename": "main.py",
            "code": "print('hello')"
        }
        result = maybe_inject_pyshim(body)

        assert SHIM_FILEPATH in result["code"]

    def test_injects_into_bundle_files(self):
        """Should inject into bundle files."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim, SHIM_FILEPATH

        body = {
            "files": [
                {"path": "main.py", "content": "print('hello')"},
                {"path": "utils.py", "content": "def foo(): pass"}
            ],
            "entrypoint": "main.py"
        }
        result = maybe_inject_pyshim(body)

        # Only main.py should be injected
        assert SHIM_FILEPATH in result["files"][0]["content"]

    def test_skips_non_python_files(self):
        """Should not inject into non-Python files."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim, SHIM_FILEPATH

        body = {
            "filename": "data.txt",
            "content": "some text data"
        }
        result = maybe_inject_pyshim(body)

        assert SHIM_FILEPATH not in result.get("content", "")

    def test_handles_non_dict_body(self):
        """Should return body unchanged if not a dict."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim

        result = maybe_inject_pyshim("not a dict")
        assert result == "not a dict"


class TestMaybeInjectPyshimZip:
    """Tests for maybe_inject_pyshim_zip function."""

    def _create_zip_b64(self, files: dict) -> str:
        """Helper to create a base64-encoded ZIP."""
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, content in files.items():
                zf.writestr(name, content)
        return base64.b64encode(bio.getvalue()).decode("ascii")

    def test_injects_into_main_py(self):
        """Should inject shim into main.py in ZIP."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_zip, SHIM_FILEPATH

        zip_b64 = self._create_zip_b64({
            "main.py": "print('hello')",
            "utils.py": "def foo(): pass"
        })
        body = {"bundle_zip_b64": zip_b64}
        result = maybe_inject_pyshim_zip(body)

        # Verify the ZIP was modified
        result_zip = base64.b64decode(result["bundle_zip_b64"])
        with zipfile.ZipFile(io.BytesIO(result_zip)) as zf:
            main_content = zf.read("main.py").decode("utf-8")
            assert SHIM_FILEPATH in main_content

    def test_uses_explicit_entrypoint(self):
        """Should inject into explicit entrypoint."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_zip, SHIM_FILEPATH

        zip_b64 = self._create_zip_b64({
            "main.py": "print('main')",
            "app.py": "print('app')"
        })
        body = {"bundle_zip_b64": zip_b64, "entrypoint": "app.py"}
        result = maybe_inject_pyshim_zip(body)

        result_zip = base64.b64decode(result["bundle_zip_b64"])
        with zipfile.ZipFile(io.BytesIO(result_zip)) as zf:
            app_content = zf.read("app.py").decode("utf-8")
            main_content = zf.read("main.py").decode("utf-8")
            assert SHIM_FILEPATH in app_content
            # main.py should not be modified since app.py was specified
            assert "print('main')" in main_content

    def test_handles_no_bundle_zip(self):
        """Should return body unchanged if no bundle_zip_b64."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_zip

        body = {"code": "print('hello')"}
        result = maybe_inject_pyshim_zip(body)

        assert result == body


class TestMaybeInjectPyshimCode:
    """Tests for maybe_inject_pyshim_code function."""

    def test_injects_into_code_field(self):
        """Should inject shim into code field."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_code, SHIM_FILEPATH

        body = {"code": "print('hello')"}
        result = maybe_inject_pyshim_code(body)

        assert SHIM_FILEPATH in result["code"]

    def test_handles_empty_code(self):
        """Should not inject into empty code."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_code, SHIM_FILEPATH

        body = {"code": ""}
        result = maybe_inject_pyshim_code(body)

        assert result["code"] == ""

    def test_handles_non_string_code(self):
        """Should not inject into non-string code."""
        from apis.gateway.helpers.pyshim import maybe_inject_pyshim_code

        body = {"code": 123}
        result = maybe_inject_pyshim_code(body)

        assert result["code"] == 123
