# tests/gateway/test_services_bundle.py
"""
Tests for apis.gateway.services.bundle
"""
import base64
import io
import zipfile

import pytest


class TestParsePyprojectToml:
    """Tests for parse_pyproject_toml function."""

    def test_parses_pep621_project(self):
        """Should parse PEP 621 [project] section."""
        from apis.gateway.services.bundle import parse_pyproject_toml

        toml = '''
[project]
name = "myproject"
requires-python = ">=3.10"
dependencies = [
    "requests>=2.28.0",
    "fastapi",
]
'''
        spec, deps = parse_pyproject_toml(toml)

        assert spec == ">=3.10"
        assert "requests>=2.28.0" in deps
        assert "fastapi" in deps

    def test_parses_poetry_dependencies(self):
        """Should parse Poetry [tool.poetry.dependencies] section."""
        from apis.gateway.services.bundle import parse_pyproject_toml

        toml = '''
[tool.poetry.dependencies]
python = "^3.10"
requests = ">=2.28.0"
fastapi = "0.100.0"
'''
        spec, deps = parse_pyproject_toml(toml)

        assert spec == "^3.10"
        assert "requests>=2.28.0" in deps
        assert "fastapi==0.100.0" in deps

    def test_handles_invalid_toml(self):
        """Should return empty results for invalid TOML."""
        from apis.gateway.services.bundle import parse_pyproject_toml

        spec, deps = parse_pyproject_toml("not valid toml [[[")

        assert spec is None
        assert deps == []

    def test_handles_empty_toml(self):
        """Should return empty results for empty TOML."""
        from apis.gateway.services.bundle import parse_pyproject_toml

        spec, deps = parse_pyproject_toml("")

        assert spec is None
        assert deps == []


class TestExtractEnvFromZipB64:
    """Tests for extract_env_from_zip_b64 function."""

    def _create_zip_b64(self, files: dict) -> str:
        """Helper to create a base64-encoded ZIP."""
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, content in files.items():
                zf.writestr(name, content)
        return base64.b64encode(bio.getvalue()).decode("ascii")

    def test_extracts_from_pyproject_toml(self):
        """Should extract env from pyproject.toml."""
        from apis.gateway.services.bundle import extract_env_from_zip_b64

        zip_b64 = self._create_zip_b64({
            "pyproject.toml": '''
[project]
requires-python = "==3.11.0"
dependencies = ["requests"]
''',
            "main.py": "print('hello')"
        })

        result = extract_env_from_zip_b64(zip_b64)

        assert "pyproject" in result
        assert result.get("requires_python") == "==3.11.0"
        assert result.get("python") == "3.11.0"
        assert "requests" in result.get("requirements", [])

    def test_extracts_from_requirements_txt(self):
        """Should extract env from requirements.txt if no pyproject."""
        from apis.gateway.services.bundle import extract_env_from_zip_b64

        zip_b64 = self._create_zip_b64({
            "requirements.txt": "requests>=2.28.0\nfastapi\n# comment\n",
            "main.py": "print('hello')"
        })

        result = extract_env_from_zip_b64(zip_b64)

        assert "requirements_txt" in result
        assert "requests>=2.28.0" in result.get("requirements", [])
        assert "fastapi" in result.get("requirements", [])

    def test_returns_empty_for_no_env_files(self):
        """Should return empty dict if no env files."""
        from apis.gateway.services.bundle import extract_env_from_zip_b64

        zip_b64 = self._create_zip_b64({
            "main.py": "print('hello')"
        })

        result = extract_env_from_zip_b64(zip_b64)

        assert result == {}


class TestHydrateEnvFromBundleZipInBody:
    """Tests for hydrate_env_from_bundle_zip_in_body function."""

    def _create_zip_b64(self, files: dict) -> str:
        """Helper to create a base64-encoded ZIP."""
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, content in files.items():
                zf.writestr(name, content)
        return base64.b64encode(bio.getvalue()).decode("ascii")

    def test_hydrates_body_with_env(self):
        """Should add env info to body."""
        from apis.gateway.services.bundle import hydrate_env_from_bundle_zip_in_body

        zip_b64 = self._create_zip_b64({
            "pyproject.toml": '[project]\nrequires-python = "==3.11.0"\ndependencies = ["requests"]',
            "main.py": "print('hello')"
        })
        body = {"bundle_zip_b64": zip_b64}

        result = hydrate_env_from_bundle_zip_in_body(body)

        assert "pyproject" in result
        assert result.get("python") == "3.11.0"

    def test_does_not_overwrite_existing_env(self):
        """Should not overwrite existing env fields."""
        from apis.gateway.services.bundle import hydrate_env_from_bundle_zip_in_body

        zip_b64 = self._create_zip_b64({
            "pyproject.toml": '[project]\nrequires-python = "==3.11.0"',
            "main.py": "print('hello')"
        })
        body = {"bundle_zip_b64": zip_b64, "python": "3.10.0"}

        result = hydrate_env_from_bundle_zip_in_body(body)

        # Should keep original value
        assert result.get("python") == "3.10.0"

    def test_handles_no_bundle_zip(self):
        """Should return body unchanged if no bundle_zip_b64."""
        from apis.gateway.services.bundle import hydrate_env_from_bundle_zip_in_body

        body = {"code": "print('hello')"}

        result = hydrate_env_from_bundle_zip_in_body(body)

        assert result == body
