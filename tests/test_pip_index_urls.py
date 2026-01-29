# tests/test_pip_index_urls.py
"""
Test pip_index_urls extraction from pyproject.toml and bundle ZIP.
"""
import base64
import io
import zipfile

from apis.gateway.services.bundle import (
    parse_pyproject_toml,
    extract_env_from_zip_b64,
    hydrate_env_from_bundle_zip_in_body,
)


def test_parse_pyproject_toml_with_pip_index_urls():
    """Test that pip_index_urls are extracted from [tool.functory] section."""
    toml_content = '''
[project]
name = "test-project"
requires-python = "==3.11"
dependencies = [
    "torch==2.1.0",
    "numpy>=1.24.0"
]

[tool.functory]
pip_index_urls = [
    "https://download.pytorch.org/whl/cu121"
]
'''
    spec, deps, pip_index_urls = parse_pyproject_toml(toml_content)

    assert spec == "==3.11", f"Expected '==3.11', got {spec!r}"
    assert "torch==2.1.0" in deps, f"Expected torch in deps, got {deps}"
    assert "numpy>=1.24.0" in deps, f"Expected numpy in deps, got {deps}"
    assert pip_index_urls == ["https://download.pytorch.org/whl/cu121"], f"Got {pip_index_urls!r}"

    print("✅ test_parse_pyproject_toml_with_pip_index_urls PASSED")


def test_parse_pyproject_toml_multiple_index_urls():
    """Test multiple pip index URLs."""
    toml_content = '''
[project]
name = "test-project"
dependencies = ["torch", "torchvision"]

[tool.functory]
pip_index_urls = [
    "https://download.pytorch.org/whl/cu121",
    "https://download.pytorch.org/whl/cu118"
]
'''
    spec, deps, pip_index_urls = parse_pyproject_toml(toml_content)

    assert len(pip_index_urls) == 2, f"Expected 2 URLs, got {pip_index_urls!r}"
    assert "https://download.pytorch.org/whl/cu121" in pip_index_urls
    assert "https://download.pytorch.org/whl/cu118" in pip_index_urls

    print("✅ test_parse_pyproject_toml_multiple_index_urls PASSED")


def test_parse_pyproject_toml_no_index_urls():
    """Test that empty list is returned when no pip_index_urls."""
    toml_content = '''
[project]
name = "test-project"
dependencies = ["requests"]
'''
    spec, deps, pip_index_urls = parse_pyproject_toml(toml_content)

    assert pip_index_urls == [], f"Expected empty list, got {pip_index_urls!r}"
    assert "requests" in deps

    print("✅ test_parse_pyproject_toml_no_index_urls PASSED")


def test_extract_env_from_zip_b64_with_pip_index_urls():
    """Test extraction from a ZIP bundle containing pyproject.toml with pip_index_urls."""
    toml_content = '''
[project]
name = "cuda-test"
requires-python = "==3.11"
dependencies = [
    "torch==2.1.0+cu121",
    "torchvision==0.16.0+cu121"
]

[tool.functory]
pip_index_urls = [
    "https://download.pytorch.org/whl/cu121"
]
'''

    # Create a ZIP bundle with pyproject.toml
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pyproject.toml", toml_content)
        zf.writestr("main.py", "def main(): pass")

    bundle_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    env = extract_env_from_zip_b64(bundle_b64)

    assert "pip_index_urls" in env, f"pip_index_urls not in env: {env.keys()}"
    assert env["pip_index_urls"] == ["https://download.pytorch.org/whl/cu121"]
    assert "torch==2.1.0+cu121" in env["requirements"]
    assert env["pyver"] == "3.11"

    print("✅ test_extract_env_from_zip_b64_with_pip_index_urls PASSED")


def test_hydrate_env_from_bundle_with_pip_index_urls():
    """Test that hydrate_env_from_bundle_zip_in_body includes pip_index_urls."""
    toml_content = '''
[project]
name = "hydrate-test"
dependencies = ["torch==2.1.0"]

[tool.functory]
pip_index_urls = [
    "https://download.pytorch.org/whl/cu121"
]
'''

    # Create a ZIP bundle
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pyproject.toml", toml_content)
        zf.writestr("main.py", "def main(): pass")

    bundle_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    body = {"bundle_zip_b64": bundle_b64}
    hydrated = hydrate_env_from_bundle_zip_in_body(body)

    assert "pip_index_urls" in hydrated, f"pip_index_urls not in hydrated: {hydrated.keys()}"
    assert hydrated["pip_index_urls"] == ["https://download.pytorch.org/whl/cu121"]
    assert "torch==2.1.0" in hydrated["requirements"]

    print("✅ test_hydrate_env_from_bundle_with_pip_index_urls PASSED")


def test_hydrate_does_not_overwrite_existing_pip_index_urls():
    """Test that hydrate doesn't overwrite pip_index_urls if already present."""
    toml_content = '''
[project]
dependencies = ["torch"]

[tool.functory]
pip_index_urls = ["https://pypi.org/simple"]
'''

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pyproject.toml", toml_content)

    bundle_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    # Body already has pip_index_urls
    body = {
        "bundle_zip_b64": bundle_b64,
        "pip_index_urls": ["https://download.pytorch.org/whl/cu121"]
    }
    hydrated = hydrate_env_from_bundle_zip_in_body(body)

    # Should not be overwritten
    assert hydrated["pip_index_urls"] == ["https://download.pytorch.org/whl/cu121"]

    print("✅ test_hydrate_does_not_overwrite_existing_pip_index_urls PASSED")


if __name__ == "__main__":
    test_parse_pyproject_toml_with_pip_index_urls()
    test_parse_pyproject_toml_multiple_index_urls()
    test_parse_pyproject_toml_no_index_urls()
    test_extract_env_from_zip_b64_with_pip_index_urls()
    test_hydrate_env_from_bundle_with_pip_index_urls()
    test_hydrate_does_not_overwrite_existing_pip_index_urls()

    print("\n🎉 All pip_index_urls tests PASSED!")
