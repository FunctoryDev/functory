#!/usr/bin/env python3
"""
Functory SDK Generator - Modern, minimal SDK generation from OpenAPI spec.

Uses native templates for each language to generate idiomatic, well-typed SDKs.
Supports: Python (httpx + Pydantic), TypeScript (fetch), Go, Rust (reqwest).
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

# Base directory
BASE_DIR = Path(__file__).parent
SDKS_DIR = BASE_DIR / "sdks"
SPEC_PATH = BASE_DIR.parent / "frontend" / "openapi.json"


def load_openapi_spec() -> dict:
    """Load and parse the OpenAPI specification."""
    with open(SPEC_PATH) as f:
        return json.load(f)


def get_type_mapping(schema: dict, lang: str) -> str:
    """Map OpenAPI types to language-specific types."""
    type_maps = {
        "python": {
            "string": "str",
            "integer": "int",
            "number": "float",
            "boolean": "bool",
            "array": "list",
            "object": "dict[str, Any]",
        },
        "typescript": {
            "string": "string",
            "integer": "number",
            "number": "number",
            "boolean": "boolean",
            "array": "Array",
            "object": "Record<string, unknown>",
        },
        "go": {
            "string": "string",
            "integer": "int64",
            "number": "float64",
            "boolean": "bool",
            "array": "[]",
            "object": "map[string]interface{}",
        },
        "rust": {
            "string": "String",
            "integer": "i64",
            "number": "f64",
            "boolean": "bool",
            "array": "Vec",
            "object": "serde_json::Value",
        },
    }

    schema_type = schema.get("type", "string")
    if isinstance(schema_type, list):
        schema_type = [t for t in schema_type if t != "null"][0] if schema_type else "string"

    return type_maps.get(lang, {}).get(schema_type, "Any")


# Reserved keywords that need escaping in different languages
RESERVED_KEYWORDS = {
    "csharp": {"namespace", "class", "interface", "struct", "enum", "event", "delegate", "object", "string", "bool", "int", "long", "float", "double", "decimal", "void", "params", "ref", "out", "in", "is", "as", "new", "this", "base", "null", "true", "false", "if", "else", "switch", "case", "default", "for", "foreach", "while", "do", "break", "continue", "return", "throw", "try", "catch", "finally", "using", "static", "const", "readonly", "volatile", "public", "private", "protected", "internal", "abstract", "virtual", "override", "sealed", "partial", "async", "await", "lock", "operator"},
    "java": {"abstract", "assert", "boolean", "break", "byte", "case", "catch", "char", "class", "const", "continue", "default", "do", "double", "else", "enum", "extends", "final", "finally", "float", "for", "goto", "if", "implements", "import", "instanceof", "int", "interface", "long", "native", "new", "package", "private", "protected", "public", "return", "short", "static", "strictfp", "super", "switch", "synchronized", "this", "throw", "throws", "transient", "try", "void", "volatile", "while", "true", "false", "null"},
    "kotlin": {"as", "break", "class", "continue", "do", "else", "false", "for", "fun", "if", "in", "interface", "is", "null", "object", "package", "return", "super", "this", "throw", "true", "try", "typealias", "typeof", "val", "var", "when", "while"},
    "swift": {"associatedtype", "class", "deinit", "enum", "extension", "fileprivate", "func", "import", "init", "inout", "internal", "let", "open", "operator", "private", "protocol", "public", "rethrows", "static", "struct", "subscript", "typealias", "var", "break", "case", "continue", "default", "defer", "do", "else", "fallthrough", "for", "guard", "if", "in", "repeat", "return", "switch", "where", "while", "as", "catch", "false", "is", "nil", "self", "Self", "super", "throw", "throws", "true", "try"},
    "php": {"__halt_compiler", "abstract", "and", "array", "as", "break", "callable", "case", "catch", "class", "clone", "const", "continue", "declare", "default", "die", "do", "echo", "else", "elseif", "empty", "enddeclare", "endfor", "endforeach", "endif", "endswitch", "endwhile", "eval", "exit", "extends", "final", "finally", "fn", "for", "foreach", "function", "global", "goto", "if", "implements", "include", "include_once", "instanceof", "insteadof", "interface", "isset", "list", "match", "namespace", "new", "or", "print", "private", "protected", "public", "readonly", "require", "require_once", "return", "static", "switch", "throw", "trait", "try", "unset", "use", "var", "while", "xor", "yield"},
    "ruby": {"__ENCODING__", "__LINE__", "__FILE__", "BEGIN", "END", "alias", "and", "begin", "break", "case", "class", "def", "defined?", "do", "else", "elsif", "end", "ensure", "false", "for", "if", "in", "module", "next", "nil", "not", "or", "redo", "rescue", "retry", "return", "self", "super", "then", "true", "undef", "unless", "until", "when", "while", "yield"},
    "dart": {"abstract", "as", "assert", "async", "await", "break", "case", "catch", "class", "const", "continue", "covariant", "default", "deferred", "do", "dynamic", "else", "enum", "export", "extends", "extension", "external", "factory", "false", "final", "finally", "for", "Function", "get", "hide", "if", "implements", "import", "in", "interface", "is", "late", "library", "mixin", "new", "null", "on", "operator", "part", "required", "rethrow", "return", "set", "show", "static", "super", "switch", "sync", "this", "throw", "true", "try", "typedef", "var", "void", "while", "with", "yield"},
    "cpp": {"alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor", "bool", "break", "case", "catch", "char", "char8_t", "char16_t", "char32_t", "class", "compl", "concept", "const", "consteval", "constexpr", "constinit", "const_cast", "continue", "co_await", "co_return", "co_yield", "decltype", "default", "delete", "do", "double", "dynamic_cast", "else", "enum", "explicit", "export", "extern", "false", "float", "for", "friend", "goto", "if", "inline", "int", "long", "mutable", "namespace", "new", "noexcept", "not", "not_eq", "nullptr", "operator", "or", "or_eq", "private", "protected", "public", "register", "reinterpret_cast", "requires", "return", "short", "signed", "sizeof", "static", "static_assert", "static_cast", "struct", "switch", "template", "this", "thread_local", "throw", "true", "try", "typedef", "typeid", "typename", "union", "unsigned", "using", "virtual", "void", "volatile", "wchar_t", "while", "xor", "xor_eq"},
    "lua": {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return", "then", "true", "until", "while"},
}


def escape_keyword(name: str, lang: str) -> str:
    """Escape reserved keywords for a specific language."""
    if name.lower() in RESERVED_KEYWORDS.get(lang, set()):
        # Append underscore suffix for most languages
        if lang in ("csharp", "java", "kotlin", "cpp"):
            return name + "_"
        elif lang == "swift":
            return "`" + name + "`"
        elif lang == "php":
            return "$" + name if not name.startswith("$") else name + "_"
        elif lang == "ruby":
            return name + "_"
        elif lang == "dart":
            return name + "_"
        elif lang == "lua":
            return name + "_"
    return name


def extract_models(spec: dict) -> list[dict]:
    """Extract model definitions from OpenAPI schemas."""
    models = []
    schemas = spec.get("components", {}).get("schemas", {})

    for name, schema in schemas.items():
        if schema.get("type") == "object":
            properties = []
            for prop_name, prop_schema in schema.get("properties", {}).items():
                prop_type = prop_schema.get("type", "string")
                is_nullable = False
                if isinstance(prop_type, list):
                    is_nullable = "null" in prop_type
                    prop_type = [t for t in prop_type if t != "null"][0] if prop_type else "string"

                ref = prop_schema.get("$ref")
                if ref:
                    prop_type = ref.split("/")[-1]

                items_ref = prop_schema.get("items", {}).get("$ref")
                if items_ref:
                    prop_type = f"array:{items_ref.split('/')[-1]}"

                properties.append({
                    "name": prop_name,
                    "type": prop_type,
                    "nullable": is_nullable,
                    "required": prop_name in schema.get("required", []),
                    "format": prop_schema.get("format"),
                    "enum": prop_schema.get("enum"),
                })

            models.append({
                "name": name,
                "properties": properties,
            })

    return models


def extract_endpoints(spec: dict) -> list[dict]:
    """Extract API endpoints from OpenAPI paths."""
    endpoints = []

    for path, methods in spec.get("paths", {}).items():
        for method, details in methods.items():
            if method not in ["get", "post", "put", "delete", "patch"]:
                continue

            params = []
            for param in details.get("parameters", []):
                params.append({
                    "name": param["name"],
                    "in": param["in"],
                    "required": param.get("required", False),
                    "type": param.get("schema", {}).get("type", "string"),
                })

            request_body = None
            if "requestBody" in details:
                content = details["requestBody"].get("content", {})
                json_content = content.get("application/json", {})
                schema = json_content.get("schema", {})
                ref = schema.get("$ref")
                if ref:
                    request_body = ref.split("/")[-1]

            response_type = None
            responses = details.get("responses", {})
            if "200" in responses:
                content = responses["200"].get("content", {})
                json_content = content.get("application/json", {})
                schema = json_content.get("schema", {})
                ref = schema.get("$ref")
                if ref:
                    response_type = ref.split("/")[-1]
                # Handle oneOf by taking the first $ref if present
                elif "oneOf" in schema:
                    for item in schema["oneOf"]:
                        if "$ref" in item:
                            response_type = item["$ref"].split("/")[-1]
                            break

            endpoints.append({
                "path": path,
                "method": method.upper(),
                "operation_id": details.get("operationId", f"{method}_{path.replace('/', '_')}"),
                "summary": details.get("summary", ""),
                "parameters": params,
                "request_body": request_body,
                "response_type": response_type,
                "tags": details.get("tags", []),
            })

    return endpoints


# =============================================================================
# PYTHON SDK GENERATOR
# =============================================================================

def generate_python_sdk(spec: dict, models: list, endpoints: list):
    """Generate Python SDK using httpx and Pydantic v2."""
    sdk_dir = SDKS_DIR / "python" / "functory_sdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate models.py
    models_code = '''"""
Functory SDK Models - Auto-generated from OpenAPI spec.
"""

from __future__ import annotations
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field
from enum import Enum


class Visibility(str, Enum):
    """Function visibility levels."""
    PRIVATE = "private"
    MONETIZED = "monetized"
    OPEN_SOURCE = "open_source"
    SOURCE_AVAILABLE = "source_available"


class RunStatus(str, Enum):
    """Run execution status."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


'''

    for model in models:
        if model["name"] == "ErrorResponse":
            continue  # Skip error response, we handle it differently

        models_code += f'class {model["name"]}(BaseModel):\n'
        models_code += f'    """{model["name"]} model."""\n'

        for prop in model["properties"]:
            py_type = _python_type(prop)
            field_name = prop["name"]

            if not prop["required"] or prop["nullable"]:
                if prop["nullable"]:
                    models_code += f'    {field_name}: Optional[{py_type}] = None\n'
                else:
                    models_code += f'    {field_name}: Optional[{py_type}] = None\n'
            else:
                models_code += f'    {field_name}: {py_type}\n'

        models_code += '\n\n'

    (sdk_dir / "models.py").write_text(models_code.strip() + '\n')

    # Generate client.py
    client_code = '''"""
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

'''

    # Generate methods for each endpoint
    for ep in endpoints:
        method_name = _snake_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        # Build signature
        sig_parts = []
        for p in path_params:
            sig_parts.append(f'{p["name"]}: str')
        for p in query_params:
            if p["required"]:
                sig_parts.append(f'{p["name"]}: str')
            else:
                sig_parts.append(f'{p["name"]}: Optional[str] = None')
        if ep["request_body"]:
            sig_parts.append(f'inputs: dict[str, Any]')

        signature = ", ".join(sig_parts)
        if signature:
            signature = ", " + signature

        # Build docstring
        docstring = ep["summary"] or f'{ep["method"]} {ep["path"]}'

        # Build path with params
        path = ep["path"]
        for p in path_params:
            path = path.replace("{" + p["name"] + "}", '"{' + p["name"] + '}"')
        if path_params:
            path = 'f"' + path.replace('"{', '{').replace('}"', '}') + '"'
        else:
            path = f'"{path}"'

        # Build query params dict
        query_dict = ""
        if query_params:
            query_parts = [f'"{p["name"]}": {p["name"]}' for p in query_params]
            query_dict = f'params = {{{", ".join(query_parts)}}}\n        params = {{k: v for k, v in params.items() if v is not None}}'

        # Build return type
        return_type = ep["response_type"] or "dict[str, Any]"
        # Special handling for TokensBalanceResponse which can return int or object
        if return_type == "TokensBalanceResponse":
            parse_response = '''data = response.json()
        # Handle both object and integer response formats
        if isinstance(data, int):
            return TokensBalanceResponse(balance=data)
        return TokensBalanceResponse(**data)'''
        elif return_type == "dict[str, Any]":
            parse_response = "return response.json()"
        else:
            parse_response = f"return {return_type}(**response.json())"

        # Generate method
        client_code += f'''
    def {method_name}(self{signature}) -> {return_type}:
        """
        {docstring}
        """
'''
        if query_dict:
            client_code += f'        {query_dict}\n'

        if ep["request_body"]:
            client_code += f'        response = self._request("{ep["method"]}", {path}, json={{"inputs": inputs}})\n'
        elif query_params:
            client_code += f'        response = self._request("{ep["method"]}", {path}, params=params)\n'
        else:
            client_code += f'        response = self._request("{ep["method"]}", {path})\n'

        client_code += f'        {parse_response}\n'

    (sdk_dir / "client.py").write_text(client_code)

    # Generate __init__.py
    init_code = '''"""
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
'''
    (sdk_dir / "__init__.py").write_text(init_code)

    # Generate pyproject.toml
    pyproject = '''[project]
name = "functory-sdk"
version = "0.1.0"
description = "Python SDK for the Functory API"
readme = "README.md"
requires-python = ">=3.10"
license = {text = "MIT"}
authors = [
    {name = "Functory", email = "support@functory.ai"}
]
keywords = ["functory", "sdk", "api", "serverless", "functions"]
classifiers = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Typing :: Typed",
]
dependencies = [
    "httpx>=0.27.0",
    "pydantic>=2.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "respx>=0.21.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["functory_sdk"]
'''
    (SDKS_DIR / "python" / "pyproject.toml").write_text(pyproject)

    # Generate README
    readme = '''# Functory Python SDK

Official Python SDK for the Functory API.

## Installation

```bash
pip install functory-sdk
```

## Quick Start

```python
from functory_sdk import FunctoryClient

# Initialize the client
client = FunctoryClient(api_key="your-api-key")

# Get your token balance
balance = client.get_tokens_balance()
print(f"Balance: {balance.balance}")

# Search for functions
results = client.search_functions(q="image processing")
for func in results.items:
    print(f"{func.namespace}/{func.name}")

# Run a function
result = client.run_function_by_name(
    namespace="demo",
    name="hello-world",
    inputs={"message": "Hello!"}
)
print(f"Status: {result.status}")
print(f"Result: {result.result}")
```

## API Reference

### FunctoryClient

- `get_tokens_balance()` - Get your current token balance
- `search_functions(q=None, namespace=None, visibility=None)` - Search for functions
- `get_function_info_by_name(namespace, name, version=None)` - Get function details
- `run_function_by_name(namespace, name, inputs)` - Execute a function

## License

MIT
'''
    (SDKS_DIR / "python" / "README.md").write_text(readme)

    print("  Python SDK generated successfully")


def _python_type(prop: dict) -> str:
    """Convert property to Python type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus"
        return "str"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"list[{inner}]"

    if prop.get("format") == "uuid":
        return "str"
    if prop.get("format") == "date-time":
        return "datetime"

    type_map = {
        "string": "str",
        "integer": "int",
        "number": "float",
        "boolean": "bool",
        "object": "dict[str, Any]",
        "array": "list[Any]",
    }

    # Handle complex types (model references)
    if ptype not in type_map:
        return ptype

    return type_map.get(ptype, "Any")


def _snake_case(name: str) -> str:
    """Convert camelCase to snake_case."""
    import re
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()


# =============================================================================
# TYPESCRIPT SDK GENERATOR
# =============================================================================

def generate_typescript_sdk(spec: dict, models: list, endpoints: list):
    """Generate TypeScript SDK using native fetch."""
    sdk_dir = SDKS_DIR / "typescript" / "src"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate types.ts
    types_code = '''/**
 * Functory SDK Types - Auto-generated from OpenAPI spec.
 */

export type Visibility = "private" | "monetized" | "open_source" | "source_available";

export type RunStatus = "queued" | "running" | "completed" | "failed" | "canceled";

'''

    for model in models:
        if model["name"] == "ErrorResponse":
            continue

        types_code += f'export interface {model["name"]} {{\n'
        for prop in model["properties"]:
            ts_type = _typescript_type(prop)
            optional = "?" if not prop["required"] or prop["nullable"] else ""
            types_code += f'  {prop["name"]}{optional}: {ts_type};\n'
        types_code += '}\n\n'

    (sdk_dir / "types.ts").write_text(types_code)

    # Generate client.ts
    client_code = '''/**
 * Functory SDK Client - Auto-generated from OpenAPI spec.
 */

import type {
  Visibility,
  RunStatus,
  TokensBalanceResponse,
  SearchResponse,
  FunctionInfo,
  RunResult,
} from "./types";

export class FunctoryError extends Error {
  constructor(
    message: string,
    public statusCode: number = 0,
    public detail: string = ""
  ) {
    super(message);
    this.name = "FunctoryError";
  }
}

export interface FunctoryClientOptions {
  apiKey: string;
  baseUrl?: string;
  timeout?: number;
}

export class FunctoryClient {
  private apiKey: string;
  private baseUrl: string;
  private timeout: number;

  constructor(options: FunctoryClientOptions) {
    this.apiKey = options.apiKey;
    this.baseUrl = (options.baseUrl || "https://api.functory.ai").replace(/\\/$/, "");
    this.timeout = options.timeout || 120000;
  }

  private async request<T>(
    method: string,
    path: string,
    options: { params?: Record<string, string | undefined>; body?: unknown } = {}
  ): Promise<T> {
    let url = `${this.baseUrl}${path}`;

    if (options.params) {
      const searchParams = new URLSearchParams();
      for (const [key, value] of Object.entries(options.params)) {
        if (value !== undefined) {
          searchParams.append(key, value);
        }
      }
      const queryString = searchParams.toString();
      if (queryString) {
        url += `?${queryString}`;
      }
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        method,
        headers: {
          "X-API-Key": this.apiKey,
          "Content-Type": "application/json",
        },
        body: options.body ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });

      if (!response.ok) {
        let detail = "";
        try {
          const errorBody = await response.json();
          detail = errorBody.detail || "";
        } catch {
          // ignore
        }
        throw new FunctoryError(
          `API error: ${response.status}`,
          response.status,
          detail
        );
      }

      return await response.json();
    } finally {
      clearTimeout(timeoutId);
    }
  }

'''

    # Generate methods
    for ep in endpoints:
        method_name = _camel_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        # Build signature
        sig_parts = []
        for p in path_params:
            sig_parts.append(f'{p["name"]}: string')
        for p in query_params:
            optional = "?" if not p["required"] else ""
            sig_parts.append(f'{p["name"]}{optional}: string')
        if ep["request_body"]:
            sig_parts.append('inputs: Record<string, unknown>')

        signature = ", ".join(sig_parts)

        # Build path
        path = ep["path"]
        for p in path_params:
            path = path.replace("{" + p["name"] + "}", '${' + p["name"] + '}')
        if path_params:
            path = f"`{path}`"
        else:
            path = f'"{path}"'

        # Return type
        return_type = ep["response_type"] or "unknown"

        # Generate method
        client_code += f'  async {method_name}({signature}): Promise<{return_type}> {{\n'

        if ep["request_body"]:
            client_code += f'    return this.request<{return_type}>("{ep["method"]}", {path}, {{ body: {{ inputs }} }});\n'
        elif query_params:
            params_obj = ", ".join([p["name"] for p in query_params])
            client_code += f'    return this.request<{return_type}>("{ep["method"]}", {path}, {{ params: {{ {params_obj} }} }});\n'
        else:
            client_code += f'    return this.request<{return_type}>("{ep["method"]}", {path});\n'

        client_code += '  }\n\n'

    client_code += '}\n'
    (sdk_dir / "client.ts").write_text(client_code)

    # Generate index.ts
    index_code = '''/**
 * Functory SDK - TypeScript/JavaScript client for the Functory API.
 *
 * @example
 * ```typescript
 * import { FunctoryClient } from "functory-sdk";
 *
 * const client = new FunctoryClient({ apiKey: "your-api-key" });
 *
 * // Get token balance
 * const balance = await client.getTokensBalance();
 *
 * // Search functions
 * const results = await client.searchFunctions({ q: "hello" });
 *
 * // Run a function
 * const result = await client.runFunctionByName("demo", "hello-world", { message: "Hi!" });
 * ```
 */

export { FunctoryClient, FunctoryError } from "./client";
export type { FunctoryClientOptions } from "./client";
export type {
  Visibility,
  RunStatus,
  TokensBalanceResponse,
  SearchResponse,
  FunctionSummary,
  FunctionInfo,
  RunByNameRequest,
  RunResult,
} from "./types";
'''
    (sdk_dir / "index.ts").write_text(index_code)

    # Generate package.json
    package_json = '''{
  "name": "functory-sdk",
  "version": "0.1.0",
  "description": "TypeScript/JavaScript SDK for the Functory API",
  "main": "dist/index.js",
  "module": "dist/index.mjs",
  "types": "dist/index.d.ts",
  "exports": {
    ".": {
      "import": "./dist/index.mjs",
      "require": "./dist/index.js",
      "types": "./dist/index.d.ts"
    }
  },
  "files": [
    "dist",
    "src"
  ],
  "scripts": {
    "build": "tsup src/index.ts --format cjs,esm --dts --clean",
    "test": "vitest run",
    "test:watch": "vitest",
    "lint": "eslint src --ext .ts",
    "typecheck": "tsc --noEmit"
  },
  "keywords": [
    "functory",
    "sdk",
    "api",
    "serverless",
    "functions"
  ],
  "author": "Functory <support@functory.ai>",
  "license": "MIT",
  "devDependencies": {
    "@types/node": "^22.0.0",
    "tsup": "^8.0.0",
    "typescript": "^5.6.0",
    "vitest": "^2.0.0"
  },
  "engines": {
    "node": ">=18"
  }
}
'''
    (SDKS_DIR / "typescript" / "package.json").write_text(package_json)

    # Generate tsconfig.json
    tsconfig = '''{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "lib": ["ES2022", "DOM"],
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "declaration": true,
    "declarationMap": true,
    "outDir": "dist",
    "rootDir": "src"
  },
  "include": ["src/**/*"],
  "exclude": ["node_modules", "dist"]
}
'''
    (SDKS_DIR / "typescript" / "tsconfig.json").write_text(tsconfig)

    # Generate README
    readme = '''# Functory TypeScript SDK

Official TypeScript/JavaScript SDK for the Functory API.

## Installation

```bash
npm install functory-sdk
# or
yarn add functory-sdk
# or
pnpm add functory-sdk
```

## Quick Start

```typescript
import { FunctoryClient } from "functory-sdk";

// Initialize the client
const client = new FunctoryClient({ apiKey: "your-api-key" });

// Get your token balance
const balance = await client.getTokensBalance();
console.log(`Balance: ${balance.balance}`);

// Search for functions
const results = await client.searchFunctions("image processing");
for (const func of results.items) {
  console.log(`${func.namespace}/${func.name}`);
}

// Run a function
const result = await client.runFunctionByName("demo", "hello-world", {
  message: "Hello!",
});
console.log(`Status: ${result.status}`);
console.log(`Result:`, result.result);
```

## API Reference

### FunctoryClient

- `getTokensBalance()` - Get your current token balance
- `searchFunctions(q?, namespace?, visibility?)` - Search for functions
- `getFunctionInfoByName(namespace, name, version?)` - Get function details
- `runFunctionByName(namespace, name, inputs)` - Execute a function

## License

MIT
'''
    (SDKS_DIR / "typescript" / "README.md").write_text(readme)

    print("  TypeScript SDK generated successfully")


def _typescript_type(prop: dict) -> str:
    """Convert property to TypeScript type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus"
        return " | ".join([f'"{v}"' for v in prop["enum"]])

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"{inner}[]"

    if prop.get("format") == "date-time":
        return "string"

    type_map = {
        "string": "string",
        "integer": "number",
        "number": "number",
        "boolean": "boolean",
        "object": "Record<string, unknown>",
        "array": "unknown[]",
    }

    if ptype not in type_map:
        return ptype

    result = type_map.get(ptype, "unknown")
    if prop["nullable"]:
        result += " | null"
    return result


def _camel_case(name: str) -> str:
    """Ensure camelCase."""
    if "_" in name:
        parts = name.split("_")
        return parts[0].lower() + "".join(p.capitalize() for p in parts[1:])
    return name[0].lower() + name[1:]


# =============================================================================
# GO SDK GENERATOR
# =============================================================================

def generate_go_sdk(spec: dict, models: list, endpoints: list):
    """Generate Go SDK."""
    sdk_dir = SDKS_DIR / "go"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate types.go
    types_code = '''// Package functory provides a Go client for the Functory API.
//
// Auto-generated from OpenAPI spec.
package functory

import (
\t"time"
)

// Visibility represents function visibility levels.
type Visibility string

const (
\tVisibilityPrivate        Visibility = "private"
\tVisibilityMonetized      Visibility = "monetized"
\tVisibilityOpenSource     Visibility = "open_source"
\tVisibilitySourceAvailable Visibility = "source_available"
)

// RunStatus represents run execution status.
type RunStatus string

const (
\tRunStatusQueued    RunStatus = "queued"
\tRunStatusRunning   RunStatus = "running"
\tRunStatusCompleted RunStatus = "completed"
\tRunStatusFailed    RunStatus = "failed"
\tRunStatusCanceled  RunStatus = "canceled"
)

'''

    for model in models:
        if model["name"] == "ErrorResponse":
            continue

        types_code += f'// {model["name"]} represents the {model["name"]} model.\n'
        types_code += f'type {model["name"]} struct {{\n'

        for prop in model["properties"]:
            go_type = _go_type(prop)
            field_name = _go_field_name(prop["name"])
            json_tag = prop["name"]
            omitempty = ",omitempty" if not prop["required"] or prop["nullable"] else ""
            types_code += f'\t{field_name} {go_type} `json:"{json_tag}{omitempty}"`\n'

        types_code += '}\n\n'

    (sdk_dir / "types.go").write_text(types_code)

    # Generate client.go
    client_code = '''package functory

import (
\t"bytes"
\t"context"
\t"encoding/json"
\t"fmt"
\t"io"
\t"net/http"
\t"net/url"
\t"time"
)

// FunctoryError represents an API error.
type FunctoryError struct {
\tStatusCode int
\tDetail     string
}

func (e *FunctoryError) Error() string {
\treturn fmt.Sprintf("API error %d: %s", e.StatusCode, e.Detail)
}

// Client is the Functory API client.
type Client struct {
\tapiKey     string
\tbaseURL    string
\thttpClient *http.Client
}

// ClientOption configures the client.
type ClientOption func(*Client)

// WithBaseURL sets a custom base URL.
func WithBaseURL(url string) ClientOption {
\treturn func(c *Client) {
\t\tc.baseURL = url
\t}
}

// WithTimeout sets the HTTP timeout.
func WithTimeout(d time.Duration) ClientOption {
\treturn func(c *Client) {
\t\tc.httpClient.Timeout = d
\t}
}

// WithHTTPClient sets a custom HTTP client.
func WithHTTPClient(client *http.Client) ClientOption {
\treturn func(c *Client) {
\t\tc.httpClient = client
\t}
}

// NewClient creates a new Functory API client.
func NewClient(apiKey string, opts ...ClientOption) *Client {
\tc := &Client{
\t\tapiKey:  apiKey,
\t\tbaseURL: "https://api.functory.ai",
\t\thttpClient: &http.Client{
\t\t\tTimeout: 120 * time.Second,
\t\t},
\t}
\tfor _, opt := range opts {
\t\topt(c)
\t}
\treturn c
}

func (c *Client) request(ctx context.Context, method, path string, query url.Values, body interface{}, result interface{}) error {
\tu := c.baseURL + path
\tif len(query) > 0 {
\t\tu += "?" + query.Encode()
\t}

\tvar bodyReader io.Reader
\tif body != nil {
\t\tdata, err := json.Marshal(body)
\t\tif err != nil {
\t\t\treturn err
\t\t}
\t\tbodyReader = bytes.NewReader(data)
\t}

\treq, err := http.NewRequestWithContext(ctx, method, u, bodyReader)
\tif err != nil {
\t\treturn err
\t}

\treq.Header.Set("X-API-Key", c.apiKey)
\treq.Header.Set("Content-Type", "application/json")

\tresp, err := c.httpClient.Do(req)
\tif err != nil {
\t\treturn err
\t}
\tdefer resp.Body.Close()

\tif resp.StatusCode >= 400 {
\t\tvar errResp struct {
\t\t\tDetail string `json:"detail"`
\t\t}
\t\tjson.NewDecoder(resp.Body).Decode(&errResp)
\t\treturn &FunctoryError{
\t\t\tStatusCode: resp.StatusCode,
\t\t\tDetail:     errResp.Detail,
\t\t}
\t}

\tif result != nil {
\t\treturn json.NewDecoder(resp.Body).Decode(result)
\t}
\treturn nil
}

'''

    # Generate methods
    for ep in endpoints:
        method_name = _go_method_name(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        # Build signature
        sig_parts = ["ctx context.Context"]
        for p in path_params:
            sig_parts.append(f'{p["name"]} string')
        for p in query_params:
            sig_parts.append(f'{p["name"]} string')
        if ep["request_body"]:
            sig_parts.append('inputs map[string]interface{}')

        signature = ", ".join(sig_parts)

        # Return type
        return_type = ep["response_type"]
        if return_type:
            return_sig = f"(*{return_type}, error)"
        else:
            return_sig = "error"

        # Build path
        path = ep["path"]
        path_format_args = []
        for p in path_params:
            path = path.replace("{" + p["name"] + "}", "%s")
            path_format_args.append(p["name"])

        # Generate method
        client_code += f'// {method_name} {ep["summary"] or ep["path"]}\n'
        client_code += f'func (c *Client) {method_name}({signature}) {return_sig} {{\n'

        # Path construction
        if path_format_args:
            client_code += f'\tpath := fmt.Sprintf("{path}", {", ".join(path_format_args)})\n'
        else:
            client_code += f'\tpath := "{path}"\n'

        # Query params
        if query_params:
            client_code += '\tquery := url.Values{}\n'
            for p in query_params:
                client_code += f'\tif {p["name"]} != "" {{\n'
                client_code += f'\t\tquery.Set("{p["name"]}", {p["name"]})\n'
                client_code += '\t}\n'
        else:
            client_code += '\tquery := url.Values{}\n'

        # Request body
        if ep["request_body"]:
            client_code += '\tbody := map[string]interface{}{"inputs": inputs}\n'
            body_arg = "body"
        else:
            body_arg = "nil"

        # Make request
        if return_type:
            client_code += f'\tvar result {return_type}\n'
            client_code += f'\terr := c.request(ctx, "{ep["method"]}", path, query, {body_arg}, &result)\n'
            client_code += '\tif err != nil {\n'
            client_code += '\t\treturn nil, err\n'
            client_code += '\t}\n'
            client_code += '\treturn &result, nil\n'
        else:
            client_code += f'\treturn c.request(ctx, "{ep["method"]}", path, query, {body_arg}, nil)\n'

        client_code += '}\n\n'

    (sdk_dir / "client.go").write_text(client_code)

    # Generate go.mod
    go_mod = '''module github.com/functory/functory-go

go 1.21
'''
    (sdk_dir / "go.mod").write_text(go_mod)

    # Generate README
    readme = '''# Functory Go SDK

Official Go SDK for the Functory API.

## Installation

```bash
go get github.com/functory/functory-go
```

## Quick Start

```go
package main

import (
    "context"
    "fmt"
    "log"

    "github.com/functory/functory-go"
)

func main() {
    // Initialize the client
    client := functory.NewClient("your-api-key")

    ctx := context.Background()

    // Get your token balance
    balance, err := client.GetTokensBalance(ctx)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Printf("Balance: %d\\n", balance.Balance)

    // Search for functions
    results, err := client.SearchFunctions(ctx, "image processing", "", "")
    if err != nil {
        log.Fatal(err)
    }
    for _, f := range results.Items {
        fmt.Printf("%s/%s\\n", f.Namespace, f.Name)
    }

    // Run a function
    result, err := client.RunFunctionByName(ctx, "demo", "hello-world", map[string]interface{}{
        "message": "Hello!",
    })
    if err != nil {
        log.Fatal(err)
    }
    fmt.Printf("Status: %s\\n", result.Status)
}
```

## API Reference

### Client Methods

- `GetTokensBalance(ctx)` - Get your current token balance
- `SearchFunctions(ctx, q, namespace, visibility)` - Search for functions
- `GetFunctionInfoByName(ctx, namespace, name, version)` - Get function details
- `RunFunctionByName(ctx, namespace, name, inputs)` - Execute a function

## License

MIT
'''
    (sdk_dir / "README.md").write_text(readme)

    print("  Go SDK generated successfully")


def _go_type(prop: dict) -> str:
    """Convert property to Go type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus"
        return "string"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"[]{inner}"

    if prop.get("format") == "uuid":
        return "string"
    if prop.get("format") == "date-time":
        if prop["nullable"]:
            return "*time.Time"
        return "time.Time"

    type_map = {
        "string": "string",
        "integer": "int64",
        "number": "float64",
        "boolean": "bool",
        "object": "map[string]interface{}",
        "array": "[]interface{}",
    }

    base_type = type_map.get(ptype, "interface{}")
    if ptype not in type_map:
        base_type = ptype

    if prop["nullable"] and base_type not in ["string", "[]interface{}", "map[string]interface{}"]:
        return "*" + base_type

    return base_type


def _go_field_name(name: str) -> str:
    """Convert to Go field name (PascalCase)."""
    # Handle special cases
    special = {"id": "ID", "url": "URL", "api": "API", "uuid": "UUID"}
    parts = name.split("_")
    result = ""
    for part in parts:
        if part.lower() in special:
            result += special[part.lower()]
        else:
            result += part.capitalize()
    return result


def _go_method_name(name: str) -> str:
    """Convert operation ID to Go method name."""
    parts = []
    current = ""
    for c in name:
        if c.isupper() and current:
            parts.append(current)
            current = c
        else:
            current += c
    if current:
        parts.append(current)

    return "".join(p.capitalize() for p in parts)


# =============================================================================
# RUST SDK GENERATOR
# =============================================================================

def generate_rust_sdk(spec: dict, models: list, endpoints: list):
    """Generate Rust SDK using reqwest."""
    sdk_dir = SDKS_DIR / "rust" / "src"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate types.rs
    types_code = '''//! Functory SDK Types - Auto-generated from OpenAPI spec.

use serde::{Deserialize, Serialize};
use chrono::{DateTime, Utc};

/// Function visibility levels.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Visibility {
    Private,
    Monetized,
    OpenSource,
    SourceAvailable,
}

/// Run execution status.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum RunStatus {
    Queued,
    Running,
    Completed,
    Failed,
    Canceled,
}

'''

    for model in models:
        if model["name"] == "ErrorResponse":
            continue

        types_code += f'/// {model["name"]} model.\n'
        types_code += '#[derive(Debug, Clone, Serialize, Deserialize)]\n'
        types_code += f'pub struct {model["name"]} {{\n'

        for prop in model["properties"]:
            rust_type = _rust_type(prop)
            field_name = _rust_field_name(prop["name"])

            if field_name != prop["name"]:
                types_code += f'    #[serde(rename = "{prop["name"]}")]\n'
            if not prop["required"]:
                types_code += '    #[serde(skip_serializing_if = "Option::is_none")]\n'

            types_code += f'    pub {field_name}: {rust_type},\n'

        types_code += '}\n\n'

    (sdk_dir / "types.rs").write_text(types_code)

    # Generate client.rs
    client_code = '''//! Functory SDK Client - Auto-generated from OpenAPI spec.

use reqwest::Client as HttpClient;
use serde::Deserialize;
use std::collections::HashMap;
use std::time::Duration;
use thiserror::Error;

use crate::types::*;

/// Functory API error.
#[derive(Error, Debug)]
pub enum FunctoryError {
    #[error("HTTP error: {0}")]
    Http(#[from] reqwest::Error),

    #[error("API error {status_code}: {detail}")]
    Api {
        status_code: u16,
        detail: String,
    },
}

/// Functory API client.
#[derive(Clone)]
pub struct FunctoryClient {
    api_key: String,
    base_url: String,
    client: HttpClient,
}

impl FunctoryClient {
    /// Create a new Functory client.
    pub fn new(api_key: impl Into<String>) -> Self {
        Self::with_base_url(api_key, "https://api.functory.ai")
    }

    /// Create a new client with a custom base URL.
    pub fn with_base_url(api_key: impl Into<String>, base_url: impl Into<String>) -> Self {
        let client = HttpClient::builder()
            .timeout(Duration::from_secs(120))
            .build()
            .expect("Failed to create HTTP client");

        Self {
            api_key: api_key.into(),
            base_url: base_url.into().trim_end_matches('/').to_string(),
            client,
        }
    }

    async fn request<T: for<'de> Deserialize<'de>>(
        &self,
        method: reqwest::Method,
        path: &str,
        query: &[(&str, &str)],
        body: Option<serde_json::Value>,
    ) -> Result<T, FunctoryError> {
        let url = format!("{}{}", self.base_url, path);

        let mut req = self.client
            .request(method, &url)
            .header("X-API-Key", &self.api_key)
            .header("Content-Type", "application/json");

        let filtered_query: Vec<_> = query.iter()
            .filter(|(_, v)| !v.is_empty())
            .copied()
            .collect();
        if !filtered_query.is_empty() {
            req = req.query(&filtered_query);
        }

        if let Some(body) = body {
            req = req.json(&body);
        }

        let response = req.send().await?;
        let status = response.status();

        if !status.is_success() {
            #[derive(Deserialize)]
            struct ErrorResponse {
                detail: Option<String>,
            }
            let error: ErrorResponse = response.json().await.unwrap_or(ErrorResponse { detail: None });
            return Err(FunctoryError::Api {
                status_code: status.as_u16(),
                detail: error.detail.unwrap_or_default(),
            });
        }

        Ok(response.json().await?)
    }

'''

    # Generate methods
    for ep in endpoints:
        method_name = _rust_method_name(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        # Build signature
        sig_parts = ["&self"]
        for p in path_params:
            sig_parts.append(f'{_rust_field_name(p["name"])}: &str')
        for p in query_params:
            sig_parts.append(f'{_rust_field_name(p["name"])}: &str')
        if ep["request_body"]:
            sig_parts.append('inputs: HashMap<String, serde_json::Value>')

        signature = ", ".join(sig_parts)

        # Return type
        return_type = ep["response_type"] or "serde_json::Value"

        # Build doc comment
        client_code += f'    /// {ep["summary"] or ep["path"]}\n'
        client_code += f'    pub async fn {method_name}({signature}) -> Result<{return_type}, FunctoryError> {{\n'

        # Path construction
        path = ep["path"]
        if path_params:
            for p in path_params:
                path = path.replace("{" + p["name"] + "}", '{' + _rust_field_name(p["name"]) + '}')
            client_code += f'        let path = format!("{path}");\n'
            path_ref = "&path"
        else:
            client_code += f'        let path = "{path}";\n'
            path_ref = "path"

        # Query params
        if query_params:
            query_pairs = ", ".join([f'("{p["name"]}", {_rust_field_name(p["name"])})' for p in query_params])
            client_code += f'        let query: &[(&str, &str)] = &[{query_pairs}];\n'
        else:
            client_code += '        let query: &[(&str, &str)] = &[];\n'

        # Request body
        if ep["request_body"]:
            client_code += '        let body = serde_json::json!({ "inputs": inputs });\n'
            body_arg = "Some(body)"
        else:
            body_arg = "None"

        # Method
        method_upper = ep["method"].upper()
        client_code += f'        self.request(reqwest::Method::{method_upper}, {path_ref}, query, {body_arg}).await\n'
        client_code += '    }\n\n'

    client_code += '}\n'
    (sdk_dir / "client.rs").write_text(client_code)

    # Generate lib.rs
    lib_code = '''//! Functory SDK - Rust client for the Functory API.
//!
//! # Example
//!
//! ```rust,no_run
//! use functory_sdk::FunctoryClient;
//! use std::collections::HashMap;
//!
//! #[tokio::main]
//! async fn main() -> Result<(), Box<dyn std::error::Error>> {
//!     let client = FunctoryClient::new("your-api-key");
//!
//!     // Get token balance
//!     let balance = client.get_tokens_balance().await?;
//!     println!("Balance: {:?}", balance.balance);
//!
//!     // Search functions
//!     let results = client.search_functions("hello", "", "").await?;
//!     for func in results.items {
//!         println!("{}/{}", func.namespace, func.name);
//!     }
//!
//!     // Run a function
//!     let mut inputs = HashMap::new();
//!     inputs.insert("message".to_string(), serde_json::json!("Hello!"));
//!     let result = client.run_function_by_name("demo", "hello-world", inputs).await?;
//!     println!("Status: {:?}", result.status);
//!
//!     Ok(())
//! }
//! ```

pub mod client;
pub mod types;

pub use client::{FunctoryClient, FunctoryError};
pub use types::*;
'''
    (sdk_dir / "lib.rs").write_text(lib_code)

    # Generate Cargo.toml
    cargo_toml = '''[package]
name = "functory-sdk"
version = "0.1.0"
edition = "2021"
description = "Rust SDK for the Functory API"
license = "MIT"
repository = "https://github.com/functory/functory-rust"
keywords = ["functory", "sdk", "api", "serverless"]
categories = ["api-bindings", "web-programming::http-client"]

[dependencies]
reqwest = { version = "0.12", features = ["json"] }
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
chrono = { version = "0.4", features = ["serde"] }
thiserror = "2.0"
tokio = { version = "1.0", features = ["rt-multi-thread", "macros"] }

[dev-dependencies]
tokio-test = "0.4"
wiremock = "0.6"
'''
    (SDKS_DIR / "rust" / "Cargo.toml").write_text(cargo_toml)

    # Generate README
    readme = '''# Functory Rust SDK

Official Rust SDK for the Functory API.

## Installation

Add to your `Cargo.toml`:

```toml
[dependencies]
functory-sdk = "0.1"
```

## Quick Start

```rust
use functory_sdk::FunctoryClient;
use std::collections::HashMap;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Initialize the client
    let client = FunctoryClient::new("your-api-key");

    // Get your token balance
    let balance = client.get_tokens_balance().await?;
    println!("Balance: {}", balance.balance);

    // Search for functions
    let results = client.search_functions("image processing", "", "").await?;
    for func in results.items {
        println!("{}/{}", func.namespace, func.name);
    }

    // Run a function
    let mut inputs = HashMap::new();
    inputs.insert("message".to_string(), serde_json::json!("Hello!"));
    let result = client.run_function_by_name("demo", "hello-world", inputs).await?;
    println!("Status: {:?}", result.status);
    println!("Result: {:?}", result.result);

    Ok(())
}
```

## API Reference

### FunctoryClient Methods

- `get_tokens_balance()` - Get your current token balance
- `search_functions(q, namespace, visibility)` - Search for functions
- `get_function_info_by_name(namespace, name, version)` - Get function details
- `run_function_by_name(namespace, name, inputs)` - Execute a function

## License

MIT
'''
    (SDKS_DIR / "rust" / "README.md").write_text(readme)

    print("  Rust SDK generated successfully")


def _rust_type(prop: dict) -> str:
    """Convert property to Rust type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility" if prop["required"] else "Option<Visibility>"
        if "status" in prop["name"].lower():
            return "RunStatus" if prop["required"] else "Option<RunStatus>"
        return "String" if prop["required"] else "Option<String>"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"Vec<{inner}>"

    if prop.get("format") == "uuid":
        base = "String"
    elif prop.get("format") == "date-time":
        base = "DateTime<Utc>"
    else:
        type_map = {
            "string": "String",
            "integer": "i64",
            "number": "f64",
            "boolean": "bool",
            "object": "serde_json::Value",
            "array": "Vec<serde_json::Value>",
        }
        base = type_map.get(ptype, ptype)

    if prop["nullable"] or not prop["required"]:
        return f"Option<{base}>"
    return base


def _rust_field_name(name: str) -> str:
    """Convert to Rust field name (snake_case)."""
    import re
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    result = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
    # Handle reserved words
    if result in ["type", "self", "fn", "impl", "mod", "pub", "use"]:
        result = result + "_"
    return result


def _rust_method_name(name: str) -> str:
    """Convert operation ID to Rust method name (snake_case)."""
    return _rust_field_name(name)


# =============================================================================
# C# SDK GENERATOR
# =============================================================================

def generate_csharp_sdk(spec: dict, models: list, endpoints: list):
    """Generate C# SDK using HttpClient."""
    sdk_dir = SDKS_DIR / "csharp" / "FunctorySdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate Models.cs
    models_code = '''// Functory SDK Models - Auto-generated from OpenAPI spec.
using System;
using System.Text.Json.Serialization;
using System.Collections.Generic;

namespace FunctorySdk
{
    public enum Visibility
    {
        [JsonPropertyName("private")] Private,
        [JsonPropertyName("monetized")] Monetized,
        [JsonPropertyName("open_source")] OpenSource,
        [JsonPropertyName("source_available")] SourceAvailable
    }

    public enum RunStatus
    {
        [JsonPropertyName("queued")] Queued,
        [JsonPropertyName("running")] Running,
        [JsonPropertyName("completed")] Completed,
        [JsonPropertyName("failed")] Failed,
        [JsonPropertyName("canceled")] Canceled
    }

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += f'    public class {model["name"]}\n    {{\n'
        for prop in model["properties"]:
            cs_type = _csharp_type(prop)
            prop_name = _pascal_case(prop["name"])
            models_code += f'        [JsonPropertyName("{prop["name"]}")]\n'
            models_code += f'        public {cs_type} {prop_name} {{ get; set; }}\n\n'
        models_code += '    }\n\n'

    models_code += '}\n'
    (sdk_dir / "Models.cs").write_text(models_code)

    # Generate Client.cs
    client_code = '''// Functory SDK Client - Auto-generated from OpenAPI spec.
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace FunctorySdk
{
    public class FunctoryException : Exception
    {
        public int StatusCode { get; }
        public string Detail { get; }

        public FunctoryException(string message, int statusCode = 0, string detail = "")
            : base(message)
        {
            StatusCode = statusCode;
            Detail = detail;
        }
    }

    public class FunctoryClient : IDisposable
    {
        private readonly HttpClient _client;
        private readonly string _baseUrl;
        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public FunctoryClient(string apiKey, string baseUrl = "https://api.functory.ai")
        {
            _baseUrl = baseUrl.TrimEnd('/');
            _client = new HttpClient { Timeout = TimeSpan.FromSeconds(120) };
            _client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            _client.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        private async Task<T> RequestAsync<T>(HttpMethod method, string path, Dictionary<string, string>? query = null, object? body = null)
        {
            var url = _baseUrl + path;
            if (query != null && query.Count > 0)
            {
                var queryString = string.Join("&", query
                    .Where(kv => !string.IsNullOrEmpty(kv.Value))
                    .Select(kv => $"{Uri.EscapeDataString(kv.Key)}={Uri.EscapeDataString(kv.Value)}"));
                if (!string.IsNullOrEmpty(queryString))
                    url += "?" + queryString;
            }

            var request = new HttpRequestMessage(method, url);
            if (body != null)
            {
                request.Content = new StringContent(
                    JsonSerializer.Serialize(body, JsonOptions),
                    Encoding.UTF8,
                    "application/json");
            }

            var response = await _client.SendAsync(request);
            var content = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                var detail = "";
                try
                {
                    var error = JsonSerializer.Deserialize<Dictionary<string, string>>(content);
                    detail = error?.GetValueOrDefault("detail", "") ?? "";
                }
                catch { }
                throw new FunctoryException($"API error: {(int)response.StatusCode}", (int)response.StatusCode, detail);
            }

            return JsonSerializer.Deserialize<T>(content, JsonOptions)!;
        }

'''
    for ep in endpoints:
        method_name = _pascal_case(ep["operation_id"]) + "Async"
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "csharp")
            sig_parts.append(f'string {param_name}')
        for p in query_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "csharp")
            default = ' = null' if not p["required"] else ''
            sig_parts.append(f'string? {param_name}{default}')
        if ep["request_body"]:
            sig_parts.append('Dictionary<string, object> inputs')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "Dictionary<string, object>"

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "csharp")
            path = path.replace("{" + p["name"] + "}", '{' + param_name + '}')

        client_code += f'        /// <summary>{ep["summary"]}</summary>\n'
        client_code += f'        public async Task<{return_type}> {method_name}({signature})\n'
        client_code += '        {\n'

        if path_params:
            client_code += f'            var path = $"{path}";\n'
        else:
            client_code += f'            var path = "{path}";\n'

        if query_params:
            client_code += '            var query = new Dictionary<string, string>\n            {\n'
            for p in query_params:
                param_name = escape_keyword(_camel_case_lower(p["name"]), "csharp")
                client_code += f'                {{ "{p["name"]}", {param_name} ?? "" }},\n'
            client_code += '            };\n'
            query_arg = 'query'
        else:
            query_arg = 'null'

        if ep["request_body"]:
            body_arg = 'new { inputs }'
        else:
            body_arg = 'null'

        method_http = ep["method"].capitalize()
        client_code += f'            return await RequestAsync<{return_type}>(HttpMethod.{method_http}, path, {query_arg}, {body_arg});\n'
        client_code += '        }\n\n'

    client_code += '''        public void Dispose()
        {
            _client.Dispose();
        }
    }
}
'''
    (sdk_dir / "Client.cs").write_text(client_code)

    # Generate .csproj
    csproj = '''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
    <PackageId>FunctorySdk</PackageId>
    <Version>0.1.0</Version>
    <Authors>Functory</Authors>
    <Description>C# SDK for the Functory API</Description>
  </PropertyGroup>
</Project>
'''
    (sdk_dir / "FunctorySdk.csproj").write_text(csproj)

    # Generate README
    readme = '''# Functory C# SDK

Official C# SDK for the Functory API.

## Installation

```bash
dotnet add package FunctorySdk
```

## Quick Start

```csharp
using FunctorySdk;

var client = new FunctoryClient("your-api-key");

// Get token balance
var balance = await client.GetTokensBalanceAsync();
Console.WriteLine($"Balance: {balance.Balance}");

// Search functions
var results = await client.SearchFunctionsAsync(q: "hello");
foreach (var func in results.Items)
{
    Console.WriteLine($"{func.Namespace}/{func.Name}");
}

// Run a function
var result = await client.RunFunctionByNameAsync(
    "demo", "hello-world",
    new Dictionary<string, object> { { "message", "Hello!" } });
Console.WriteLine($"Status: {result.Status}");
```

## License

MIT
'''
    (SDKS_DIR / "csharp" / "README.md").write_text(readme)

    print("  C# SDK generated successfully")


def _csharp_type(prop: dict) -> str:
    """Convert property to C# type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility?" if prop["nullable"] else "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus?" if prop["nullable"] else "RunStatus"
        return "string"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"List<{inner}>"

    if prop.get("format") == "date-time":
        return "DateTime?" if prop["nullable"] else "DateTime"

    type_map = {
        "string": "string",
        "integer": "long",
        "number": "double",
        "boolean": "bool",
        "object": "Dictionary<string, object>",
        "array": "List<object>",
    }

    base = type_map.get(ptype, ptype)
    if prop["nullable"] and base in ["long", "double", "bool", "DateTime"]:
        return base + "?"
    return base


# =============================================================================
# JAVA SDK GENERATOR
# =============================================================================

def generate_java_sdk(spec: dict, models: list, endpoints: list):
    """Generate Java SDK."""
    sdk_dir = SDKS_DIR / "java" / "src" / "main" / "java" / "dev" / "functory" / "sdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate enums
    visibility_enum = '''package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonValue;

public enum Visibility {
    PRIVATE("private"),
    MONETIZED("monetized"),
    OPEN_SOURCE("open_source"),
    SOURCE_AVAILABLE("source_available");

    private final String value;

    Visibility(String value) { this.value = value; }

    @JsonValue
    public String getValue() { return value; }
}
'''
    (sdk_dir / "Visibility.java").write_text(visibility_enum)

    run_status_enum = '''package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonValue;

public enum RunStatus {
    QUEUED("queued"),
    RUNNING("running"),
    COMPLETED("completed"),
    FAILED("failed"),
    CANCELED("canceled");

    private final String value;

    RunStatus(String value) { this.value = value; }

    @JsonValue
    public String getValue() { return value; }
}
'''
    (sdk_dir / "RunStatus.java").write_text(run_status_enum)

    # Generate model classes
    for model in models:
        if model["name"] == "ErrorResponse":
            continue

        model_code = f'''package dev.functory.sdk;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.*;

public class {model["name"]} {{
'''
        for prop in model["properties"]:
            java_type = _java_type(prop)
            model_code += f'    @JsonProperty("{prop["name"]}")\n'
            model_code += f'    private {java_type} {_camel_case_lower(prop["name"])};\n\n'

        # Getters and setters
        for prop in model["properties"]:
            java_type = _java_type(prop)
            field = _camel_case_lower(prop["name"])
            getter = "get" + _pascal_case(prop["name"])
            setter = "set" + _pascal_case(prop["name"])
            model_code += f'    public {java_type} {getter}() {{ return {field}; }}\n'
            model_code += f'    public void {setter}({java_type} {field}) {{ this.{field} = {field}; }}\n\n'

        model_code += '}\n'
        (sdk_dir / f'{model["name"]}.java').write_text(model_code)

    # Generate FunctoryException
    exception_code = '''package dev.functory.sdk;

public class FunctoryException extends RuntimeException {
    private final int statusCode;
    private final String detail;

    public FunctoryException(String message, int statusCode, String detail) {
        super(message);
        this.statusCode = statusCode;
        this.detail = detail;
    }

    public int getStatusCode() { return statusCode; }
    public String getDetail() { return detail; }
}
'''
    (sdk_dir / "FunctoryException.java").write_text(exception_code)

    # Generate Client
    client_code = '''package dev.functory.sdk;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.*;

public class FunctoryClient {
    private final HttpClient client;
    private final String baseUrl;
    private final String apiKey;
    private final ObjectMapper mapper;

    public FunctoryClient(String apiKey) {
        this(apiKey, "https://api.functory.ai");
    }

    public FunctoryClient(String apiKey, String baseUrl) {
        this.apiKey = apiKey;
        this.baseUrl = baseUrl.replaceAll("/$", "");
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(120))
            .build();
        this.mapper = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
    }

    private <T> T request(String method, String path, Map<String, String> query, Object body, Class<T> responseType) throws Exception {
        StringBuilder url = new StringBuilder(baseUrl + path);
        if (query != null && !query.isEmpty()) {
            url.append("?");
            query.entrySet().stream()
                .filter(e -> e.getValue() != null && !e.getValue().isEmpty())
                .forEach(e -> url.append(e.getKey()).append("=").append(e.getValue()).append("&"));
        }

        HttpRequest.Builder reqBuilder = HttpRequest.newBuilder()
            .uri(URI.create(url.toString()))
            .header("X-API-Key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(120));

        if ("POST".equals(method) && body != null) {
            reqBuilder.POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)));
        } else {
            reqBuilder.GET();
        }

        HttpResponse<String> response = client.send(reqBuilder.build(), HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() >= 400) {
            String detail = "";
            try {
                Map<?, ?> err = mapper.readValue(response.body(), Map.class);
                detail = (String) err.getOrDefault("detail", "");
            } catch (Exception ignored) {}
            throw new FunctoryException("API error: " + response.statusCode(), response.statusCode(), detail);
        }

        return mapper.readValue(response.body(), responseType);
    }

'''
    for ep in endpoints:
        method_name = _camel_case_lower(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "java")
            sig_parts.append(f'String {param_name}')
        for p in query_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "java")
            sig_parts.append(f'String {param_name}')
        if ep["request_body"]:
            sig_parts.append('Map<String, Object> inputs')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "Map"

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "java")
            path = path.replace("{" + p["name"] + "}", '" + ' + param_name + ' + "')

        client_code += f'    /** {ep["summary"]} */\n'
        client_code += f'    public {return_type} {method_name}({signature}) throws Exception {{\n'

        if path_params:
            client_code += f'        String path = "{path}";\n'
        else:
            client_code += f'        String path = "{path}";\n'

        if query_params:
            client_code += '        Map<String, String> query = new HashMap<>();\n'
            for p in query_params:
                param_name = escape_keyword(_camel_case_lower(p["name"]), "java")
                client_code += f'        query.put("{p["name"]}", {param_name});\n'
            query_arg = 'query'
        else:
            query_arg = 'null'

        if ep["request_body"]:
            body_arg = 'Map.of("inputs", inputs)'
        else:
            body_arg = 'null'

        client_code += f'        return request("{ep["method"]}", path, {query_arg}, {body_arg}, {return_type}.class);\n'
        client_code += '    }\n\n'

    client_code += '}\n'
    (sdk_dir / "FunctoryClient.java").write_text(client_code)

    # Generate pom.xml
    pom = '''<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.functory</groupId>
    <artifactId>functory-sdk</artifactId>
    <version>0.1.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.source>17</maven.compiler.source>
        <maven.compiler.target>17</maven.compiler.target>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.0</version>
        </dependency>
    </dependencies>
</project>
'''
    (SDKS_DIR / "java" / "pom.xml").write_text(pom)

    # README
    readme = '''# Functory Java SDK

Official Java SDK for the Functory API.

## Installation

Maven:
```xml
<dependency>
    <groupId>dev.functory</groupId>
    <artifactId>functory-sdk</artifactId>
    <version>0.1.0</version>
</dependency>
```

## Quick Start

```java
import dev.functory.sdk.*;

var client = new FunctoryClient("your-api-key");

// Get token balance
var balance = client.getTokensBalance();
System.out.println("Balance: " + balance.getBalance());

// Search functions
var results = client.searchFunctions("hello", null, null);
for (var func : results.getItems()) {
    System.out.println(func.getNamespace() + "/" + func.getName());
}
```

## License

MIT
'''
    (SDKS_DIR / "java" / "README.md").write_text(readme)

    print("  Java SDK generated successfully")


def _java_type(prop: dict) -> str:
    """Convert property to Java type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus"
        return "String"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"List<{inner}>"

    if prop.get("format") == "date-time":
        return "String"  # Keep as String for simplicity

    type_map = {
        "string": "String",
        "integer": "Long",
        "number": "Double",
        "boolean": "Boolean",
        "object": "Map<String, Object>",
        "array": "List<Object>",
    }
    return type_map.get(ptype, ptype)


# =============================================================================
# KOTLIN SDK GENERATOR
# =============================================================================

def generate_kotlin_sdk(spec: dict, models: list, endpoints: list):
    """Generate Kotlin SDK."""
    sdk_dir = SDKS_DIR / "kotlin" / "src" / "main" / "kotlin" / "dev" / "functory" / "sdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate Models.kt
    models_code = '''package dev.functory.sdk

import kotlinx.serialization.*
import kotlinx.serialization.json.*

@Serializable
enum class Visibility {
    @SerialName("private") PRIVATE,
    @SerialName("monetized") MONETIZED,
    @SerialName("open_source") OPEN_SOURCE,
    @SerialName("source_available") SOURCE_AVAILABLE
}

@Serializable
enum class RunStatus {
    @SerialName("queued") QUEUED,
    @SerialName("running") RUNNING,
    @SerialName("completed") COMPLETED,
    @SerialName("failed") FAILED,
    @SerialName("canceled") CANCELED
}

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += '@Serializable\n'
        models_code += f'data class {model["name"]}(\n'
        props = []
        for prop in model["properties"]:
            kt_type = _kotlin_type(prop)
            field = _camel_case_lower(prop["name"])
            default = " = null" if prop["nullable"] or not prop["required"] else ""
            props.append(f'    @SerialName("{prop["name"]}") val {field}: {kt_type}{default}')
        models_code += ",\n".join(props)
        models_code += '\n)\n\n'

    (sdk_dir / "Models.kt").write_text(models_code)

    # Generate Client.kt
    client_code = '''package dev.functory.sdk

import kotlinx.serialization.json.*
import kotlinx.serialization.encodeToString
import java.net.URI
import java.net.http.*
import java.time.Duration

class FunctoryException(
    message: String,
    val statusCode: Int = 0,
    val detail: String = ""
) : RuntimeException(message)

class FunctoryClient(
    private val apiKey: String,
    private val baseUrl: String = "https://api.functory.ai"
) {
    private val client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(120))
        .build()
    private val json = Json { ignoreUnknownKeys = true }

    private inline fun <reified T> request(
        method: String,
        path: String,
        query: Map<String, String?> = emptyMap(),
        body: Any? = null
    ): T {
        val queryString = query.filterValues { !it.isNullOrEmpty() }
            .entries.joinToString("&") { "${it.key}=${it.value}" }
        val url = baseUrl.trimEnd('/') + path + if (queryString.isNotEmpty()) "?$queryString" else ""

        val reqBuilder = HttpRequest.newBuilder()
            .uri(URI.create(url))
            .header("X-API-Key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(120))

        if (method == "POST" && body != null) {
            reqBuilder.POST(HttpRequest.BodyPublishers.ofString(json.encodeToString(body)))
        } else {
            reqBuilder.GET()
        }

        val response = client.send(reqBuilder.build(), HttpResponse.BodyHandlers.ofString())

        if (response.statusCode() >= 400) {
            val detail = try {
                json.decodeFromString<Map<String, String>>(response.body())["detail"] ?: ""
            } catch (e: Exception) { "" }
            throw FunctoryException("API error: ${response.statusCode()}", response.statusCode(), detail)
        }

        return json.decodeFromString(response.body())
    }

'''
    for ep in endpoints:
        method_name = _camel_case_lower(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "kotlin")
            sig_parts.append(f'{param_name}: String')
        for p in query_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "kotlin")
            default = " = null" if not p["required"] else ""
            sig_parts.append(f'{param_name}: String?{default}')
        if ep["request_body"]:
            sig_parts.append('inputs: Map<String, Any>')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "Map<String, Any>"

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "kotlin")
            path = path.replace("{" + p["name"] + "}", '${' + param_name + '}')

        client_code += f'    /** {ep["summary"]} */\n'
        client_code += f'    fun {method_name}({signature}): {return_type} {{\n'

        if path_params:
            client_code += f'        val path = "{path}"\n'
        else:
            client_code += f'        val path = "{path}"\n'

        if query_params:
            query_map = ", ".join([f'"{p["name"]}" to {escape_keyword(_camel_case_lower(p["name"]), "kotlin")}' for p in query_params])
            client_code += f'        val query = mapOf({query_map})\n'
            query_arg = 'query'
        else:
            query_arg = 'emptyMap()'

        if ep["request_body"]:
            body_arg = 'mapOf("inputs" to inputs)'
        else:
            body_arg = 'null'

        client_code += f'        return request("{ep["method"]}", path, {query_arg}, {body_arg})\n'
        client_code += '    }\n\n'

    client_code += '}\n'
    (sdk_dir / "FunctoryClient.kt").write_text(client_code)

    # build.gradle.kts
    gradle = '''plugins {
    kotlin("jvm") version "1.9.22"
    kotlin("plugin.serialization") version "1.9.22"
}

group = "dev.functory"
version = "0.1.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.6.3")
}

kotlin {
    jvmToolchain(17)
}
'''
    (SDKS_DIR / "kotlin" / "build.gradle.kts").write_text(gradle)

    # README
    readme = '''# Functory Kotlin SDK

Official Kotlin SDK for the Functory API.

## Installation

Gradle:
```kotlin
implementation("dev.functory:functory-sdk:0.1.0")
```

## Quick Start

```kotlin
import dev.functory.sdk.*

val client = FunctoryClient("your-api-key")

// Get token balance
val balance = client.getTokensBalance()
println("Balance: ${balance.balance}")

// Search functions
val results = client.searchFunctions(q = "hello")
results.items.forEach { println("${it.namespace}/${it.name}") }

// Run a function
val result = client.runFunctionByName("demo", "hello-world", mapOf("message" to "Hello!"))
println("Status: ${result.status}")
```

## License

MIT
'''
    (SDKS_DIR / "kotlin" / "README.md").write_text(readme)

    print("  Kotlin SDK generated successfully")


def _kotlin_type(prop: dict) -> str:
    """Convert property to Kotlin type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility?" if prop["nullable"] else "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus?" if prop["nullable"] else "RunStatus"
        return "String"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"List<{inner}>"

    type_map = {
        "string": "String",
        "integer": "Long",
        "number": "Double",
        "boolean": "Boolean",
        "object": "Map<String, Any>",
        "array": "List<Any>",
    }

    base = type_map.get(ptype, ptype)
    if prop["nullable"] or not prop["required"]:
        return base + "?"
    return base


# =============================================================================
# SWIFT SDK GENERATOR
# =============================================================================

def generate_swift_sdk(spec: dict, models: list, endpoints: list):
    """Generate Swift SDK."""
    sdk_dir = SDKS_DIR / "swift" / "Sources" / "FunctorySdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate Models.swift
    models_code = '''// Functory SDK Models - Auto-generated from OpenAPI spec.
import Foundation

public enum Visibility: String, Codable {
    case `private` = "private"
    case monetized = "monetized"
    case openSource = "open_source"
    case sourceAvailable = "source_available"
}

public enum RunStatus: String, Codable {
    case queued = "queued"
    case running = "running"
    case completed = "completed"
    case failed = "failed"
    case canceled = "canceled"
}

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += f'public struct {model["name"]}: Codable {{\n'
        for prop in model["properties"]:
            swift_type = _swift_type(prop)
            field = _camel_case_lower(prop["name"])
            models_code += f'    public let {field}: {swift_type}\n'

        # CodingKeys
        models_code += '\n    enum CodingKeys: String, CodingKey {\n'
        for prop in model["properties"]:
            field = _camel_case_lower(prop["name"])
            models_code += f'        case {field} = "{prop["name"]}"\n'
        models_code += '    }\n'
        models_code += '}\n\n'

    (sdk_dir / "Models.swift").write_text(models_code)

    # Generate Client.swift
    client_code = '''// Functory SDK Client - Auto-generated from OpenAPI spec.
import Foundation

public struct FunctoryError: Error {
    public let message: String
    public let statusCode: Int
    public let detail: String

    public init(message: String, statusCode: Int = 0, detail: String = "") {
        self.message = message
        self.statusCode = statusCode
        self.detail = detail
    }
}

public class FunctoryClient {
    private let apiKey: String
    private let baseUrl: String
    private let session: URLSession

    public init(apiKey: String, baseUrl: String = "https://api.functory.ai") {
        self.apiKey = apiKey
        self.baseUrl = baseUrl.hasSuffix("/") ? String(baseUrl.dropLast()) : baseUrl
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 120
        self.session = URLSession(configuration: config)
    }

    private func request<T: Decodable>(
        method: String,
        path: String,
        query: [String: String?] = [:],
        body: [String: Any]? = nil
    ) async throws -> T {
        var urlString = baseUrl + path
        let queryItems = query.compactMapValues { $0 }.filter { !$0.value.isEmpty }
        if !queryItems.isEmpty {
            let queryString = queryItems.map { "\\($0.key)=\\($0.value)" }.joined(separator: "&")
            urlString += "?" + queryString
        }

        guard let url = URL(string: urlString) else {
            throw FunctoryError(message: "Invalid URL")
        }

        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue(apiKey, forHTTPHeaderField: "X-API-Key")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        if let body = body {
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }

        let (data, response) = try await session.data(for: request)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw FunctoryError(message: "Invalid response")
        }

        if httpResponse.statusCode >= 400 {
            var detail = ""
            if let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                detail = json["detail"] as? String ?? ""
            }
            throw FunctoryError(message: "API error: \\(httpResponse.statusCode)", statusCode: httpResponse.statusCode, detail: detail)
        }

        let decoder = JSONDecoder()
        return try decoder.decode(T.self, from: data)
    }

'''
    for ep in endpoints:
        method_name = _camel_case_lower(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "swift")
            sig_parts.append(f'{param_name}: String')
        for p in query_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "swift")
            default = " = nil" if not p["required"] else ""
            sig_parts.append(f'{param_name}: String?{default}')
        if ep["request_body"]:
            sig_parts.append('inputs: [String: Any]')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "[String: Any]"

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "swift")
            path = path.replace("{" + p["name"] + "}", '\\(' + param_name + ')')

        client_code += f'    /// {ep["summary"]}\n'
        client_code += f'    public func {method_name}({signature}) async throws -> {return_type} {{\n'

        if path_params:
            client_code += f'        let path = "{path}"\n'
        else:
            client_code += f'        let path = "{path}"\n'

        if query_params:
            query_map = ", ".join([f'"{p["name"]}": {escape_keyword(_camel_case_lower(p["name"]), "swift")}' for p in query_params])
            client_code += f'        let query: [String: String?] = [{query_map}]\n'
            query_arg = 'query: query'
        else:
            query_arg = ''

        if ep["request_body"]:
            body_arg = ', body: ["inputs": inputs]'
        else:
            body_arg = ''

        args = f'method: "{ep["method"]}", path: path'
        if query_arg:
            args += f', {query_arg}'
        if body_arg:
            args += body_arg

        client_code += f'        return try await request({args})\n'
        client_code += '    }\n\n'

    client_code += '}\n'
    (sdk_dir / "FunctoryClient.swift").write_text(client_code)

    # Package.swift
    package = '''// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "FunctorySdk",
    platforms: [.macOS(.v12), .iOS(.v15)],
    products: [
        .library(name: "FunctorySdk", targets: ["FunctorySdk"]),
    ],
    targets: [
        .target(name: "FunctorySdk"),
    ]
)
'''
    (SDKS_DIR / "swift" / "Package.swift").write_text(package)

    # README
    readme = '''# Functory Swift SDK

Official Swift SDK for the Functory API.

## Installation

Swift Package Manager:
```swift
.package(url: "https://github.com/functory/functory-swift", from: "0.1.0")
```

## Quick Start

```swift
import FunctorySdk

let client = FunctoryClient(apiKey: "your-api-key")

// Get token balance
let balance = try await client.getTokensBalance()
print("Balance: \\(balance.balance)")

// Search functions
let results = try await client.searchFunctions(q: "hello")
for func in results.items {
    print("\\(func.namespace)/\\(func.name)")
}

// Run a function
let result = try await client.runFunctionByName(
    namespace: "demo",
    name: "hello-world",
    inputs: ["message": "Hello!"]
)
print("Status: \\(result.status)")
```

## License

MIT
'''
    (SDKS_DIR / "swift" / "README.md").write_text(readme)

    print("  Swift SDK generated successfully")


def _swift_type(prop: dict) -> str:
    """Convert property to Swift type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility?" if prop["nullable"] else "Visibility"
        if "status" in prop["name"].lower():
            return "RunStatus?" if prop["nullable"] else "RunStatus"
        return "String"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"[{inner}]"

    if prop.get("format") == "date-time":
        return "String?" if prop["nullable"] else "String"

    type_map = {
        "string": "String",
        "integer": "Int64",
        "number": "Double",
        "boolean": "Bool",
        "object": "[String: Any]",
        "array": "[Any]",
    }

    base = type_map.get(ptype, ptype)
    if prop["nullable"] or not prop["required"]:
        return base + "?"
    return base


# =============================================================================
# PHP SDK GENERATOR
# =============================================================================

def generate_php_sdk(spec: dict, models: list, endpoints: list):
    """Generate PHP SDK."""
    sdk_dir = SDKS_DIR / "php" / "src"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate Models.php
    models_code = '''<?php
// Functory SDK Models - Auto-generated from OpenAPI spec.

namespace Functory\\Sdk;

class Visibility {
    public const PRIVATE = 'private';
    public const MONETIZED = 'monetized';
    public const OPEN_SOURCE = 'open_source';
    public const SOURCE_AVAILABLE = 'source_available';
}

class RunStatus {
    public const QUEUED = 'queued';
    public const RUNNING = 'running';
    public const COMPLETED = 'completed';
    public const FAILED = 'failed';
    public const CANCELED = 'canceled';
}

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += f'class {model["name"]} {{\n'
        for prop in model["properties"]:
            php_type = _php_type(prop)
            field = _camel_case_lower(prop["name"])
            models_code += f'    public {php_type} ${field};\n'

        # Constructor
        models_code += '\n    public function __construct(array $data = []) {\n'
        for prop in model["properties"]:
            field = _camel_case_lower(prop["name"])
            models_code += f'        $this->{field} = $data["{prop["name"]}"] ?? null;\n'
        models_code += '    }\n'
        models_code += '}\n\n'

    (sdk_dir / "Models.php").write_text(models_code)

    # Generate Client.php
    client_code = '''<?php
// Functory SDK Client - Auto-generated from OpenAPI spec.

namespace Functory\\Sdk;

class FunctoryException extends \\Exception {
    public int $statusCode;
    public string $detail;

    public function __construct(string $message, int $statusCode = 0, string $detail = '') {
        parent::__construct($message);
        $this->statusCode = $statusCode;
        $this->detail = $detail;
    }
}

class FunctoryClient {
    private string $apiKey;
    private string $baseUrl;
    private int $timeout;

    public function __construct(string $apiKey, string $baseUrl = 'https://api.functory.ai', int $timeout = 120) {
        $this->apiKey = $apiKey;
        $this->baseUrl = rtrim($baseUrl, '/');
        $this->timeout = $timeout;
    }

    private function request(string $method, string $path, array $query = [], ?array $body = null): mixed {
        $url = $this->baseUrl . $path;

        $filteredQuery = array_filter($query, fn($v) => $v !== null && $v !== '');
        if (!empty($filteredQuery)) {
            $url .= '?' . http_build_query($filteredQuery);
        }

        $options = [
            'http' => [
                'method' => $method,
                'header' => [
                    'X-API-Key: ' . $this->apiKey,
                    'Content-Type: application/json',
                    'Accept: application/json',
                ],
                'timeout' => $this->timeout,
                'ignore_errors' => true,
            ],
        ];

        if ($body !== null) {
            $options['http']['content'] = json_encode($body);
        }

        $context = stream_context_create($options);
        $response = file_get_contents($url, false, $context);

        // Get status code from headers
        $statusCode = 0;
        if (isset($http_response_header[0])) {
            preg_match('/HTTP\\/\\d\\.\\d\\s+(\\d+)/', $http_response_header[0], $matches);
            $statusCode = (int)($matches[1] ?? 0);
        }

        if ($statusCode >= 400) {
            $detail = '';
            $data = json_decode($response, true);
            if (isset($data['detail'])) {
                $detail = $data['detail'];
            }
            throw new FunctoryException("API error: $statusCode", $statusCode, $detail);
        }

        return json_decode($response, true);
    }

'''
    for ep in endpoints:
        method_name = _camel_case_lower(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = _camel_case_lower(p["name"]) + "_"  # PHP always uses $, so just add underscore for reserved
            sig_parts.append(f'string ${param_name}')
        for p in query_params:
            param_name = _camel_case_lower(p["name"]) + "_"
            default = " = null" if not p["required"] else ""
            sig_parts.append(f'?string ${param_name}{default}')
        if ep["request_body"]:
            sig_parts.append('array $inputs')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "array"

        path = ep["path"]
        for p in path_params:
            param_name = _camel_case_lower(p["name"]) + "_"
            path = path.replace("{" + p["name"] + "}", '{$' + param_name + '}')

        client_code += f'    /** {ep["summary"]} */\n'
        client_code += f'    public function {method_name}({signature}): {return_type} {{\n'

        if path_params:
            client_code += f'        $path = "{path}";\n'
        else:
            client_code += f'        $path = "{path}";\n'

        if query_params:
            query_arr = ", ".join([f"'{p['name']}' => ${_camel_case_lower(p['name']) + '_'}" for p in query_params])
            client_code += f'        $query = [{query_arr}];\n'
            query_arg = '$query'
        else:
            query_arg = '[]'

        if ep["request_body"]:
            body_arg = "['inputs' => $inputs]"
        else:
            body_arg = 'null'

        client_code += f'        $data = $this->request("{ep["method"]}", $path, {query_arg}, {body_arg});\n'

        if return_type != "array":
            client_code += f'        return new {return_type}($data);\n'
        else:
            client_code += '        return $data;\n'

        client_code += '    }\n\n'

    client_code += '}\n'
    (sdk_dir / "FunctoryClient.php").write_text(client_code)

    # composer.json
    composer = '''{
    "name": "functory/sdk",
    "description": "PHP SDK for the Functory API",
    "type": "library",
    "license": "MIT",
    "autoload": {
        "psr-4": {
            "Functory\\\\Sdk\\\\": "src/"
        }
    },
    "require": {
        "php": ">=8.1"
    }
}
'''
    (SDKS_DIR / "php" / "composer.json").write_text(composer)

    # README
    readme = '''# Functory PHP SDK

Official PHP SDK for the Functory API.

## Installation

```bash
composer require functory/sdk
```

## Quick Start

```php
<?php
require 'vendor/autoload.php';

use Functory\\Sdk\\FunctoryClient;

$client = new FunctoryClient('your-api-key');

// Get token balance
$balance = $client->getTokensBalance();
echo "Balance: " . $balance->balance . "\\n";

// Search functions
$results = $client->searchFunctions(q: 'hello');
foreach ($results['items'] as $func) {
    echo $func['namespace'] . '/' . $func['name'] . "\\n";
}

// Run a function
$result = $client->runFunctionByName('demo', 'hello-world', ['message' => 'Hello!']);
echo "Status: " . $result->status . "\\n";
```

## License

MIT
'''
    (SDKS_DIR / "php" / "README.md").write_text(readme)

    print("  PHP SDK generated successfully")


def _php_type(prop: dict) -> str:
    """Convert property to PHP type."""
    ptype = prop["type"]

    if prop.get("enum"):
        return "?string"

    if ptype.startswith("array:"):
        return "?array"

    type_map = {
        "string": "?string",
        "integer": "?int",
        "number": "?float",
        "boolean": "?bool",
        "object": "?array",
        "array": "?array",
    }
    return type_map.get(ptype, "mixed")


# =============================================================================
# RUBY SDK GENERATOR
# =============================================================================

def generate_ruby_sdk(spec: dict, models: list, endpoints: list):
    """Generate Ruby SDK."""
    sdk_dir = SDKS_DIR / "ruby" / "lib" / "functory_sdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate models.rb
    models_code = '''# Functory SDK Models - Auto-generated from OpenAPI spec.
# frozen_string_literal: true

module FunctorySdk
  module Visibility
    PRIVATE = 'private'
    MONETIZED = 'monetized'
    OPEN_SOURCE = 'open_source'
    SOURCE_AVAILABLE = 'source_available'
  end

  module RunStatus
    QUEUED = 'queued'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELED = 'canceled'
  end

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += f'  class {model["name"]}\n'
        attrs = [_snake_case(prop["name"]) for prop in model["properties"]]
        models_code += f'    attr_accessor :{", :".join(attrs)}\n\n'
        models_code += '    def initialize(data = {})\n'
        for prop in model["properties"]:
            field = _snake_case(prop["name"])
            models_code += f'      @{field} = data["{prop["name"]}"] || data[:{field}]\n'
        models_code += '    end\n'
        models_code += '  end\n\n'

    models_code += 'end\n'
    (sdk_dir / "models.rb").write_text(models_code)

    # Generate client.rb
    client_code = '''# Functory SDK Client - Auto-generated from OpenAPI spec.
# frozen_string_literal: true

require 'net/http'
require 'uri'
require 'json'

module FunctorySdk
  class FunctoryError < StandardError
    attr_reader :status_code, :detail

    def initialize(message, status_code: 0, detail: '')
      super(message)
      @status_code = status_code
      @detail = detail
    end
  end

  class Client
    def initialize(api_key:, base_url: 'https://api.functory.ai', timeout: 120)
      @api_key = api_key
      @base_url = base_url.chomp('/')
      @timeout = timeout
    end

    private

    def request(method, path, query: {}, body: nil)
      uri = URI("#{@base_url}#{path}")

      filtered_query = query.compact.reject { |_, v| v.to_s.empty? }
      uri.query = URI.encode_www_form(filtered_query) unless filtered_query.empty?

      http = Net::HTTP.new(uri.host, uri.port)
      http.use_ssl = uri.scheme == 'https'
      http.read_timeout = @timeout

      req = case method.upcase
            when 'GET' then Net::HTTP::Get.new(uri)
            when 'POST' then Net::HTTP::Post.new(uri)
            else raise "Unsupported method: #{method}"
            end

      req['X-API-Key'] = @api_key
      req['Content-Type'] = 'application/json'
      req.body = body.to_json if body

      response = http.request(req)
      status = response.code.to_i

      if status >= 400
        detail = ''
        begin
          data = JSON.parse(response.body)
          detail = data['detail'] || ''
        rescue StandardError
          # ignore
        end
        raise FunctoryError.new("API error: #{status}", status_code: status, detail: detail)
      end

      JSON.parse(response.body)
    end

    public

'''
    for ep in endpoints:
        method_name = _snake_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "ruby")
            sig_parts.append(f'{param_name}:')
        for p in query_params:
            param_name = escape_keyword(_snake_case(p["name"]), "ruby")
            default = " nil" if not p["required"] else ""
            sig_parts.append(f'{param_name}:{default}')
        if ep["request_body"]:
            sig_parts.append('inputs:')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"]

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "ruby")
            path = path.replace("{" + p["name"] + "}", '#{' + param_name + '}')

        client_code += f'    # {ep["summary"]}\n'
        client_code += f'    def {method_name}({signature})\n'

        if path_params:
            client_code += f'      path = "{path}"\n'
        else:
            client_code += f'      path = "{path}"\n'

        if query_params:
            query_hash = ", ".join([f'{escape_keyword(_snake_case(p["name"]), "ruby")}: {escape_keyword(_snake_case(p["name"]), "ruby")}' for p in query_params])
            client_code += f'      query = {{ {query_hash} }}\n'
            query_arg = 'query: query'
        else:
            query_arg = ''

        if ep["request_body"]:
            body_arg = ', body: { inputs: inputs }'
        else:
            body_arg = ''

        args = f"'{ep['method']}', path"
        if query_arg:
            args += f', {query_arg}'
        if body_arg:
            args += body_arg

        client_code += f'      data = request({args})\n'

        if return_type and return_type != "dict":
            client_code += f'      {return_type}.new(data)\n'
        else:
            client_code += '      data\n'

        client_code += '    end\n\n'

    client_code += '''  end
end
'''
    (sdk_dir / "client.rb").write_text(client_code)

    # Main lib file
    lib_code = '''# frozen_string_literal: true

require_relative 'functory_sdk/models'
require_relative 'functory_sdk/client'

module FunctorySdk
  VERSION = '0.1.0'
end
'''
    (SDKS_DIR / "ruby" / "lib" / "functory_sdk.rb").write_text(lib_code)

    # Gemspec
    gemspec = '''Gem::Specification.new do |s|
  s.name        = 'functory_sdk'
  s.version     = '0.1.0'
  s.summary     = 'Functory API SDK'
  s.description = 'Official Ruby SDK for the Functory API'
  s.authors     = ['Functory']
  s.email       = 'support@functory.ai'
  s.files       = Dir['lib/**/*.rb']
  s.homepage    = 'https://github.com/functory/functory-ruby'
  s.license     = 'MIT'
  s.required_ruby_version = '>= 3.0'
end
'''
    (SDKS_DIR / "ruby" / "functory_sdk.gemspec").write_text(gemspec)

    # README
    readme = '''# Functory Ruby SDK

Official Ruby SDK for the Functory API.

## Installation

```bash
gem install functory_sdk
```

Or add to Gemfile:
```ruby
gem 'functory_sdk'
```

## Quick Start

```ruby
require 'functory_sdk'

client = FunctorySdk::Client.new(api_key: 'your-api-key')

# Get token balance
balance = client.get_tokens_balance
puts "Balance: #{balance.balance}"

# Search functions
results = client.search_functions(q: 'hello')
results['items'].each do |func|
  puts "#{func['namespace']}/#{func['name']}"
end

# Run a function
result = client.run_function_by_name(
  namespace: 'demo',
  name: 'hello-world',
  inputs: { message: 'Hello!' }
)
puts "Status: #{result.status}"
```

## License

MIT
'''
    (SDKS_DIR / "ruby" / "README.md").write_text(readme)

    print("  Ruby SDK generated successfully")


# =============================================================================
# DART SDK GENERATOR
# =============================================================================

def generate_dart_sdk(spec: dict, models: list, endpoints: list):
    """Generate Dart SDK."""
    sdk_dir = SDKS_DIR / "dart" / "lib" / "src"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate models.dart
    models_code = '''// Functory SDK Models - Auto-generated from OpenAPI spec.

enum Visibility {
  private_('private'),
  monetized('monetized'),
  openSource('open_source'),
  sourceAvailable('source_available');

  final String value;
  const Visibility(this.value);
}

enum RunStatus {
  queued('queued'),
  running('running'),
  completed('completed'),
  failed('failed'),
  canceled('canceled');

  final String value;
  const RunStatus(this.value);
}

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        models_code += f'class {model["name"]} {{\n'
        for prop in model["properties"]:
            dart_type = _dart_type(prop)
            field = _camel_case_lower(prop["name"])
            models_code += f'  final {dart_type} {field};\n'

        # Constructor
        models_code += f'\n  {model["name"]}({{\n'
        for prop in model["properties"]:
            field = _camel_case_lower(prop["name"])
            req = "required " if prop["required"] and not prop["nullable"] else ""
            models_code += f'    {req}this.{field},\n'
        models_code += '  });\n\n'

        # fromJson
        models_code += f'  factory {model["name"]}.fromJson(Map<String, dynamic> json) {{\n'
        models_code += f'    return {model["name"]}(\n'
        for prop in model["properties"]:
            field = _camel_case_lower(prop["name"])
            models_code += f'      {field}: json[\'{prop["name"]}\'],\n'
        models_code += '    );\n'
        models_code += '  }\n'
        models_code += '}\n\n'

    (sdk_dir / "models.dart").write_text(models_code)

    # Generate client.dart
    client_code = '''// Functory SDK Client - Auto-generated from OpenAPI spec.

import 'dart:convert';
import 'dart:io';
import 'models.dart';

class FunctoryException implements Exception {
  final String message;
  final int statusCode;
  final String detail;

  FunctoryException(this.message, {this.statusCode = 0, this.detail = ''});

  @override
  String toString() => 'FunctoryException: $message';
}

class FunctoryClient {
  final String apiKey;
  final String baseUrl;
  final HttpClient _client;

  FunctoryClient({
    required this.apiKey,
    this.baseUrl = 'https://api.functory.ai',
  }) : _client = HttpClient()..connectionTimeout = const Duration(seconds: 120);

  Future<T> _request<T>(
    String method,
    String path, {
    Map<String, String?> query = const {},
    Map<String, dynamic>? body,
    T Function(Map<String, dynamic>)? fromJson,
  }) async {
    final uri = Uri.parse(baseUrl + path).replace(
      queryParameters: query.entries
          .where((e) => e.value != null && e.value!.isNotEmpty)
          .fold<Map<String, String>>({}, (map, e) => map..[e.key] = e.value!),
    );

    final request = await (method == 'POST'
        ? _client.postUrl(uri)
        : _client.getUrl(uri));

    request.headers.set('X-API-Key', apiKey);
    request.headers.set('Content-Type', 'application/json');

    if (body != null) {
      request.write(jsonEncode(body));
    }

    final response = await request.close();
    final responseBody = await response.transform(utf8.decoder).join();

    if (response.statusCode >= 400) {
      String detail = '';
      try {
        final data = jsonDecode(responseBody);
        detail = data['detail'] ?? '';
      } catch (_) {}
      throw FunctoryException(
        'API error: ${response.statusCode}',
        statusCode: response.statusCode,
        detail: detail,
      );
    }

    final data = jsonDecode(responseBody) as Map<String, dynamic>;
    return fromJson != null ? fromJson(data) : data as T;
  }

'''
    for ep in endpoints:
        method_name = _camel_case_lower(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "dart")
            sig_parts.append(f'required String {param_name}')
        for p in query_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "dart")
            sig_parts.append(f'String? {param_name}')
        if ep["request_body"]:
            sig_parts.append('required Map<String, dynamic> inputs')

        signature = ", ".join(sig_parts)
        if signature:
            signature = "{" + signature + "}"

        return_type = ep["response_type"] or "Map<String, dynamic>"

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_camel_case_lower(p["name"]), "dart")
            path = path.replace("{" + p["name"] + "}", '${' + param_name + '}')

        client_code += f'  /// {ep["summary"]}\n'
        client_code += f'  Future<{return_type}> {method_name}({signature}) async {{\n'

        if path_params:
            client_code += f"    final path = '{path}';\n"
        else:
            client_code += f"    const path = '{path}';\n"

        if query_params:
            query_map = ", ".join([f"'{p['name']}': {escape_keyword(_camel_case_lower(p['name']), 'dart')}" for p in query_params])
            client_code += f'    final query = <String, String?>{{{query_map}}};\n'
            query_arg = 'query: query'
        else:
            query_arg = ''

        if ep["request_body"]:
            body_arg = ", body: {'inputs': inputs}"
        else:
            body_arg = ''

        if return_type != "Map<String, dynamic>":
            from_json = f', fromJson: {return_type}.fromJson'
        else:
            from_json = ''

        args = f"'{ep['method']}', path"
        if query_arg:
            args += f', {query_arg}'
        if body_arg:
            args += body_arg
        if from_json:
            args += from_json

        client_code += f'    return _request({args});\n'
        client_code += '  }\n\n'

    client_code += '}\n'
    (sdk_dir / "client.dart").write_text(client_code)

    # Main lib file
    lib_code = '''library functory_sdk;

export 'src/models.dart';
export 'src/client.dart';
'''
    (SDKS_DIR / "dart" / "lib" / "functory_sdk.dart").write_text(lib_code)

    # pubspec.yaml
    pubspec = '''name: functory_sdk
description: Official Dart SDK for the Functory API
version: 0.1.0
homepage: https://github.com/functory/functory-dart

environment:
  sdk: '>=3.0.0 <4.0.0'

dev_dependencies:
  lints: ^3.0.0
  test: ^1.24.0
'''
    (SDKS_DIR / "dart" / "pubspec.yaml").write_text(pubspec)

    # README
    readme = '''# Functory Dart SDK

Official Dart SDK for the Functory API.

## Installation

```yaml
dependencies:
  functory_sdk: ^0.1.0
```

## Quick Start

```dart
import 'package:functory_sdk/functory_sdk.dart';

void main() async {
  final client = FunctoryClient(apiKey: 'your-api-key');

  // Get token balance
  final balance = await client.getTokensBalance();
  print('Balance: ${balance.balance}');

  // Search functions
  final results = await client.searchFunctions(q: 'hello');
  for (final func in results.items) {
    print('${func.namespace}/${func.name}');
  }

  // Run a function
  final result = await client.runFunctionByName(
    namespace: 'demo',
    name: 'hello-world',
    inputs: {'message': 'Hello!'},
  );
  print('Status: ${result.status}');
}
```

## License

MIT
'''
    (SDKS_DIR / "dart" / "README.md").write_text(readme)

    print("  Dart SDK generated successfully")


def _dart_type(prop: dict) -> str:
    """Convert property to Dart type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "Visibility?"
        if "status" in prop["name"].lower():
            return "RunStatus?"
        return "String?"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"List<{inner}>?"

    type_map = {
        "string": "String",
        "integer": "int",
        "number": "double",
        "boolean": "bool",
        "object": "Map<String, dynamic>",
        "array": "List<dynamic>",
    }

    base = type_map.get(ptype, "dynamic")
    if prop["nullable"] or not prop["required"]:
        return base + "?"
    return base


# =============================================================================
# ELIXIR SDK GENERATOR
# =============================================================================

def generate_elixir_sdk(spec: dict, models: list, endpoints: list):
    """Generate Elixir SDK."""
    sdk_dir = SDKS_DIR / "elixir" / "lib" / "functory_sdk"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate models.ex
    models_code = '''# Functory SDK Models - Auto-generated from OpenAPI spec.

defmodule FunctorySdk.Visibility do
  @type t :: :private | :monetized | :open_source | :source_available
end

defmodule FunctorySdk.RunStatus do
  @type t :: :queued | :running | :completed | :failed | :canceled
end

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        module_name = model["name"]
        models_code += f'defmodule FunctorySdk.{module_name} do\n'
        fields = [_snake_case(prop["name"]) for prop in model["properties"]]
        models_code += f'  defstruct [{", ".join([":" + f for f in fields])}]\n\n'

        models_code += '  def from_map(map) do\n'
        models_code += f'    %__MODULE__{{\n'
        for prop in model["properties"]:
            field = _snake_case(prop["name"])
            models_code += f'      {field}: map["{prop["name"]}"],\n'
        models_code += '    }\n'
        models_code += '  end\n'
        models_code += 'end\n\n'

    (sdk_dir / "models.ex").write_text(models_code)

    # Generate client.ex
    client_code = '''# Functory SDK Client - Auto-generated from OpenAPI spec.

defmodule FunctorySdk.Error do
  defexception [:message, :status_code, :detail]

  @impl true
  def message(%{message: message, status_code: code, detail: detail}) do
    "#{message} (#{code}): #{detail}"
  end
end

defmodule FunctorySdk.Client do
  @moduledoc "Functory API Client"

  defstruct [:api_key, :base_url]

  def new(api_key, base_url \\\\ "https://api.functory.ai") do
    %__MODULE__{api_key: api_key, base_url: String.trim_trailing(base_url, "/")}
  end

  defp request(client, method, path, query \\\\ %{}, body \\\\ nil) do
    url = client.base_url <> path

    query_string =
      query
      |> Enum.filter(fn {_, v} -> v != nil and v != "" end)
      |> URI.encode_query()

    full_url = if query_string != "", do: url <> "?" <> query_string, else: url

    headers = [
      {"X-API-Key", client.api_key},
      {"Content-Type", "application/json"}
    ]

    body_data = if body, do: Jason.encode!(body), else: ""

    case :httpc.request(
           method,
           {String.to_charlist(full_url), Enum.map(headers, fn {k, v} -> {String.to_charlist(k), String.to_charlist(v)} end), 'application/json', body_data},
           [{:timeout, 120_000}],
           []
         ) do
      {:ok, {{_, status, _}, _, response_body}} when status < 400 ->
        {:ok, Jason.decode!(List.to_string(response_body))}

      {:ok, {{_, status, _}, _, response_body}} ->
        detail =
          case Jason.decode(List.to_string(response_body)) do
            {:ok, %{"detail" => d}} -> d
            _ -> ""
          end

        {:error, %FunctorySdk.Error{message: "API error", status_code: status, detail: detail}}

      {:error, reason} ->
        {:error, %FunctorySdk.Error{message: "HTTP error: #{inspect(reason)}", status_code: 0, detail: ""}}
    end
  end

'''
    for ep in endpoints:
        method_name = _snake_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = ["client"]
        for p in path_params:
            sig_parts.append(_snake_case(p["name"]))
        for p in query_params:
            default = " \\\\ nil" if not p["required"] else ""
            sig_parts.append(f'{_snake_case(p["name"])}{default}')
        if ep["request_body"]:
            sig_parts.append('inputs')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"]

        path = ep["path"]
        for p in path_params:
            path = path.replace("{" + p["name"] + "}", '#{' + _snake_case(p["name"]) + '}')

        client_code += f'  @doc "{ep["summary"]}"\n'
        client_code += f'  def {method_name}({signature}) do\n'

        if path_params:
            client_code += f'    path = "{path}"\n'
        else:
            client_code += f'    path = "{path}"\n'

        if query_params:
            query_map = ", ".join([f'"{p["name"]}" => {_snake_case(p["name"])}' for p in query_params])
            client_code += f'    query = %{{{query_map}}}\n'
            query_arg = 'query'
        else:
            query_arg = '%{}'

        if ep["request_body"]:
            body_arg = '%{"inputs" => inputs}'
        else:
            body_arg = 'nil'

        method_atom = ':get' if ep["method"] == "GET" else ':post'
        client_code += f'    case request(client, {method_atom}, path, {query_arg}, {body_arg}) do\n'
        if return_type:
            client_code += f'      {{:ok, data}} -> {{:ok, FunctorySdk.{return_type}.from_map(data)}}\n'
        else:
            client_code += '      {:ok, data} -> {:ok, data}\n'
        client_code += '      {:error, e} -> {:error, e}\n'
        client_code += '    end\n'
        client_code += '  end\n\n'

    client_code += 'end\n'
    (sdk_dir / "client.ex").write_text(client_code)

    # Main lib file
    lib_code = '''defmodule FunctorySdk do
  @moduledoc "Official Elixir SDK for the Functory API"
end
'''
    (SDKS_DIR / "elixir" / "lib" / "functory_sdk.ex").write_text(lib_code)

    # mix.exs
    mix = '''defmodule FunctorySdk.MixProject do
  use Mix.Project

  def project do
    [
      app: :functory_sdk,
      version: "0.1.0",
      elixir: "~> 1.14",
      deps: deps()
    ]
  end

  def application do
    [extra_applications: [:logger, :inets, :ssl]]
  end

  defp deps do
    [{:jason, "~> 1.4"}]
  end
end
'''
    (SDKS_DIR / "elixir" / "mix.exs").write_text(mix)

    # README
    readme = '''# Functory Elixir SDK

Official Elixir SDK for the Functory API.

## Installation

```elixir
def deps do
  [{:functory_sdk, "~> 0.1.0"}]
end
```

## Quick Start

```elixir
client = FunctorySdk.Client.new("your-api-key")

# Get token balance
{:ok, balance} = FunctorySdk.Client.get_tokens_balance(client)
IO.puts("Balance: #{balance.balance}")

# Search functions
{:ok, results} = FunctorySdk.Client.search_functions(client, "hello")
Enum.each(results["items"], fn func ->
  IO.puts("#{func["namespace"]}/#{func["name"]}")
end)

# Run a function
{:ok, result} = FunctorySdk.Client.run_function_by_name(
  client, "demo", "hello-world", %{"message" => "Hello!"}
)
IO.puts("Status: #{result.status}")
```

## License

MIT
'''
    (SDKS_DIR / "elixir" / "README.md").write_text(readme)

    print("  Elixir SDK generated successfully")


# =============================================================================
# C++ SDK GENERATOR
# =============================================================================

def generate_cpp_sdk(spec: dict, models: list, endpoints: list):
    """Generate C++ SDK using libcurl and nlohmann/json."""
    sdk_dir = SDKS_DIR / "cpp" / "include" / "functory"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate types.hpp
    types_code = '''// Functory SDK Types - Auto-generated from OpenAPI spec.
#pragma once

#include <string>
#include <vector>
#include <optional>
#include <nlohmann/json.hpp>

namespace functory {

enum class Visibility {
    Private,
    Monetized,
    OpenSource,
    SourceAvailable
};

NLOHMANN_JSON_SERIALIZE_ENUM(Visibility, {
    {Visibility::Private, "private"},
    {Visibility::Monetized, "monetized"},
    {Visibility::OpenSource, "open_source"},
    {Visibility::SourceAvailable, "source_available"},
})

enum class RunStatus {
    Queued,
    Running,
    Completed,
    Failed,
    Canceled
};

NLOHMANN_JSON_SERIALIZE_ENUM(RunStatus, {
    {RunStatus::Queued, "queued"},
    {RunStatus::Running, "running"},
    {RunStatus::Completed, "completed"},
    {RunStatus::Failed, "failed"},
    {RunStatus::Canceled, "canceled"},
})

'''
    for model in models:
        if model["name"] == "ErrorResponse":
            continue
        types_code += f'struct {model["name"]} {{\n'
        for prop in model["properties"]:
            cpp_type = _cpp_type(prop)
            field = _snake_case(prop["name"])
            types_code += f'    {cpp_type} {field};\n'
        types_code += '};\n\n'

        # JSON conversion
        types_code += f'inline void from_json(const nlohmann::json& j, {model["name"]}& o) {{\n'
        for prop in model["properties"]:
            field = _snake_case(prop["name"])
            types_code += f'    if (j.contains("{prop["name"]}")) j.at("{prop["name"]}").get_to(o.{field});\n'
        types_code += '}\n\n'

    types_code += '} // namespace functory\n'
    (sdk_dir / "types.hpp").write_text(types_code)

    # Generate client.hpp
    client_code = '''// Functory SDK Client - Auto-generated from OpenAPI spec.
#pragma once

#include <string>
#include <map>
#include <stdexcept>
#include <curl/curl.h>
#include <nlohmann/json.hpp>
#include "types.hpp"

namespace functory {

class FunctoryException : public std::runtime_error {
public:
    int status_code;
    std::string detail;

    FunctoryException(const std::string& msg, int code = 0, const std::string& det = "")
        : std::runtime_error(msg), status_code(code), detail(det) {}
};

class Client {
private:
    std::string api_key_;
    std::string base_url_;

    static size_t write_callback(char* ptr, size_t size, size_t nmemb, std::string* data) {
        data->append(ptr, size * nmemb);
        return size * nmemb;
    }

    nlohmann::json request(const std::string& method, const std::string& path,
                           const std::map<std::string, std::string>& query = {},
                           const nlohmann::json* body = nullptr) {
        CURL* curl = curl_easy_init();
        if (!curl) throw FunctoryException("Failed to init curl");

        std::string url = base_url_ + path;
        if (!query.empty()) {
            url += "?";
            for (const auto& [k, v] : query) {
                if (!v.empty()) {
                    char* escaped = curl_easy_escape(curl, v.c_str(), v.length());
                    url += k + "=" + escaped + "&";
                    curl_free(escaped);
                }
            }
        }

        std::string response_body;
        struct curl_slist* headers = nullptr;
        headers = curl_slist_append(headers, ("X-API-Key: " + api_key_).c_str());
        headers = curl_slist_append(headers, "Content-Type: application/json");

        curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
        curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
        curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
        curl_easy_setopt(curl, CURLOPT_WRITEDATA, &response_body);
        curl_easy_setopt(curl, CURLOPT_TIMEOUT, 120L);

        if (method == "POST" && body) {
            std::string body_str = body->dump();
            curl_easy_setopt(curl, CURLOPT_POSTFIELDS, body_str.c_str());
        }

        CURLcode res = curl_easy_perform(curl);
        long status_code = 0;
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status_code);

        curl_slist_free_all(headers);
        curl_easy_cleanup(curl);

        if (res != CURLE_OK) {
            throw FunctoryException("HTTP error: " + std::string(curl_easy_strerror(res)));
        }

        auto json = nlohmann::json::parse(response_body);
        if (status_code >= 400) {
            std::string detail = json.value("detail", "");
            throw FunctoryException("API error: " + std::to_string(status_code), status_code, detail);
        }

        return json;
    }

public:
    Client(const std::string& api_key, const std::string& base_url = "https://api.functory.ai")
        : api_key_(api_key), base_url_(base_url) {
        if (base_url_.back() == '/') base_url_.pop_back();
    }

'''
    for ep in endpoints:
        method_name = _snake_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "cpp")
            sig_parts.append(f'const std::string& {param_name}')
        for p in query_params:
            param_name = escape_keyword(_snake_case(p["name"]), "cpp")
            sig_parts.append(f'const std::string& {param_name} = ""')
        if ep["request_body"]:
            sig_parts.append('const nlohmann::json& inputs = {}')

        signature = ", ".join(sig_parts)
        return_type = ep["response_type"] or "nlohmann::json"

        client_code += f'    /** {ep["summary"]} */\n'
        client_code += f'    {return_type} {method_name}({signature}) {{\n'

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "cpp")
            path = path.replace("{" + p["name"] + "}", '" + ' + param_name + ' + "')

        client_code += f'        std::string path = "{path}";\n'

        if query_params:
            client_code += '        std::map<std::string, std::string> query = {\n'
            for p in query_params:
                param_name = escape_keyword(_snake_case(p["name"]), "cpp")
                client_code += f'            {{"{p["name"]}", {param_name}}},\n'
            client_code += '        };\n'
            query_arg = 'query'
        else:
            query_arg = '{}'

        if ep["request_body"]:
            client_code += '        nlohmann::json body = {{"inputs", inputs}};\n'
            body_arg = '&body'
        else:
            body_arg = 'nullptr'

        client_code += f'        auto json = request("{ep["method"]}", path, {query_arg}, {body_arg});\n'

        if return_type != "nlohmann::json":
            client_code += f'        return json.get<{return_type}>();\n'
        else:
            client_code += '        return json;\n'

        client_code += '    }\n\n'

    client_code += '''}; // class Client

} // namespace functory
'''
    (sdk_dir / "client.hpp").write_text(client_code)

    # CMakeLists.txt
    cmake = '''cmake_minimum_required(VERSION 3.14)
project(functory_sdk VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(CURL REQUIRED)
find_package(nlohmann_json 3.11.0 REQUIRED)

add_library(functory_sdk INTERFACE)
target_include_directories(functory_sdk INTERFACE include)
target_link_libraries(functory_sdk INTERFACE CURL::libcurl nlohmann_json::nlohmann_json)
'''
    (SDKS_DIR / "cpp" / "CMakeLists.txt").write_text(cmake)

    # README
    readme = '''# Functory C++ SDK

Official C++ SDK for the Functory API.

## Dependencies

- libcurl
- nlohmann/json

## Installation

```cmake
add_subdirectory(functory_sdk)
target_link_libraries(your_target PRIVATE functory_sdk)
```

## Quick Start

```cpp
#include <functory/client.hpp>
#include <iostream>

int main() {
    functory::Client client("your-api-key");

    // Get token balance
    auto balance = client.get_tokens_balance();
    std::cout << "Balance: " << balance.balance << std::endl;

    // Search functions
    auto results = client.search_functions("hello");
    for (const auto& func : results.items) {
        std::cout << func.namespace_ << "/" << func.name << std::endl;
    }

    // Run a function
    auto result = client.run_function_by_name("demo", "hello-world", {{"message", "Hello!"}});
    std::cout << "Status: " << result.status << std::endl;

    return 0;
}
```

## License

MIT
'''
    (SDKS_DIR / "cpp" / "README.md").write_text(readme)

    print("  C++ SDK generated successfully")


def _cpp_type(prop: dict) -> str:
    """Convert property to C++ type."""
    ptype = prop["type"]

    if prop.get("enum"):
        if "visibility" in prop["name"].lower():
            return "std::optional<Visibility>" if prop["nullable"] else "Visibility"
        if "status" in prop["name"].lower():
            return "std::optional<RunStatus>" if prop["nullable"] else "RunStatus"
        return "std::string"

    if ptype.startswith("array:"):
        inner = ptype.split(":")[1]
        return f"std::vector<{inner}>"

    type_map = {
        "string": "std::string",
        "integer": "int64_t",
        "number": "double",
        "boolean": "bool",
        "object": "nlohmann::json",
        "array": "std::vector<nlohmann::json>",
    }

    base = type_map.get(ptype, ptype)
    if prop["nullable"] or not prop["required"]:
        return f"std::optional<{base}>"
    return base


# =============================================================================
# LUA SDK GENERATOR
# =============================================================================

def generate_lua_sdk(spec: dict, models: list, endpoints: list):
    """Generate Lua SDK using LuaSocket and dkjson."""
    sdk_dir = SDKS_DIR / "lua"
    sdk_dir.mkdir(parents=True, exist_ok=True)

    # Generate functory.lua
    lua_code = '''-- Functory SDK - Auto-generated from OpenAPI spec.
-- Requires: LuaSocket, dkjson

local http = require("socket.http")
local ltn12 = require("ltn12")
local json = require("dkjson")

local Functory = {}
Functory.__index = Functory

-- Visibility enum
Functory.Visibility = {
    PRIVATE = "private",
    MONETIZED = "monetized",
    OPEN_SOURCE = "open_source",
    SOURCE_AVAILABLE = "source_available"
}

-- RunStatus enum
Functory.RunStatus = {
    QUEUED = "queued",
    RUNNING = "running",
    COMPLETED = "completed",
    FAILED = "failed",
    CANCELED = "canceled"
}

-- Error class
Functory.Error = {}
Functory.Error.__index = Functory.Error

function Functory.Error.new(message, status_code, detail)
    local self = setmetatable({}, Functory.Error)
    self.message = message
    self.status_code = status_code or 0
    self.detail = detail or ""
    return self
end

function Functory.Error:__tostring()
    return string.format("FunctoryError: %s (code: %d)", self.message, self.status_code)
end

-- Client class
function Functory.new(api_key, base_url)
    local self = setmetatable({}, Functory)
    self.api_key = api_key
    self.base_url = (base_url or "https://api.functory.ai"):gsub("/$", "")
    return self
end

function Functory:request(method, path, query, body)
    local url = self.base_url .. path

    -- Build query string
    if query then
        local parts = {}
        for k, v in pairs(query) do
            if v and v ~= "" then
                table.insert(parts, k .. "=" .. tostring(v))
            end
        end
        if #parts > 0 then
            url = url .. "?" .. table.concat(parts, "&")
        end
    end

    local response_body = {}
    local request_body = body and json.encode(body) or nil

    local _, status_code = http.request{
        url = url,
        method = method,
        headers = {
            ["X-API-Key"] = self.api_key,
            ["Content-Type"] = "application/json",
            ["Content-Length"] = request_body and #request_body or 0
        },
        source = request_body and ltn12.source.string(request_body) or nil,
        sink = ltn12.sink.table(response_body)
    }

    local response_str = table.concat(response_body)
    local data = json.decode(response_str)

    if status_code >= 400 then
        local detail = data and data.detail or ""
        error(Functory.Error.new("API error: " .. status_code, status_code, detail))
    end

    return data
end

'''
    for ep in endpoints:
        method_name = _snake_case(ep["operation_id"])
        path_params = [p for p in ep["parameters"] if p["in"] == "path"]
        query_params = [p for p in ep["parameters"] if p["in"] == "query"]

        sig_parts = []
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "lua")
            sig_parts.append(param_name)
        for p in query_params:
            param_name = escape_keyword(_snake_case(p["name"]), "lua")
            sig_parts.append(param_name)
        if ep["request_body"]:
            sig_parts.append('inputs')

        signature = ", ".join(sig_parts)

        lua_code += f'-- {ep["summary"]}\n'
        lua_code += f'function Functory:{method_name}({signature})\n'

        path = ep["path"]
        for p in path_params:
            param_name = escape_keyword(_snake_case(p["name"]), "lua")
            path = path.replace("{" + p["name"] + "}", '" .. ' + param_name + ' .. "')

        lua_code += f'    local path = "{path}"\n'

        if query_params:
            lua_code += '    local query = {\n'
            for p in query_params:
                param_name = escape_keyword(_snake_case(p["name"]), "lua")
                lua_code += f'        ["{p["name"]}"] = {param_name},\n'
            lua_code += '    }\n'
            query_arg = 'query'
        else:
            query_arg = 'nil'

        if ep["request_body"]:
            body_arg = '{ inputs = inputs }'
        else:
            body_arg = 'nil'

        lua_code += f'    return self:request("{ep["method"]}", path, {query_arg}, {body_arg})\n'
        lua_code += 'end\n\n'

    lua_code += 'return Functory\n'
    (sdk_dir / "functory.lua").write_text(lua_code)

    # README
    readme = '''# Functory Lua SDK

Official Lua SDK for the Functory API.

## Dependencies

- LuaSocket
- dkjson

```bash
luarocks install luasocket
luarocks install dkjson
```

## Quick Start

```lua
local Functory = require("functory")

local client = Functory.new("your-api-key")

-- Get token balance
local balance = client:get_tokens_balance()
print("Balance: " .. balance.balance)

-- Search functions
local results = client:search_functions("hello")
for _, func in ipairs(results.items) do
    print(func.namespace .. "/" .. func.name)
end

-- Run a function
local result = client:run_function_by_name("demo", "hello-world", { message = "Hello!" })
print("Status: " .. result.status)
```

## License

MIT
'''
    (sdk_dir / "README.md").write_text(readme)

    print("  Lua SDK generated successfully")


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _pascal_case(name: str) -> str:
    """Convert to PascalCase."""
    parts = name.replace("-", "_").split("_")
    return "".join(p.capitalize() for p in parts)


def _camel_case_lower(name: str) -> str:
    """Convert to camelCase (first letter lowercase)."""
    pascal = _pascal_case(name)
    return pascal[0].lower() + pascal[1:] if pascal else ""


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    print("Functory SDK Generator")
    print("=" * 50)

    print(f"\nLoading OpenAPI spec from {SPEC_PATH}")
    spec = load_openapi_spec()

    print("Extracting models and endpoints...")
    models = extract_models(spec)
    endpoints = extract_endpoints(spec)
    print(f"  Found {len(models)} models and {len(endpoints)} endpoints")

    print("\nGenerating SDKs...")

    # Original SDKs
    generate_python_sdk(spec, models, endpoints)
    generate_typescript_sdk(spec, models, endpoints)
    generate_go_sdk(spec, models, endpoints)
    generate_rust_sdk(spec, models, endpoints)

    # New SDKs
    generate_csharp_sdk(spec, models, endpoints)
    generate_java_sdk(spec, models, endpoints)
    generate_kotlin_sdk(spec, models, endpoints)
    generate_swift_sdk(spec, models, endpoints)
    generate_php_sdk(spec, models, endpoints)
    generate_ruby_sdk(spec, models, endpoints)
    generate_dart_sdk(spec, models, endpoints)
    generate_elixir_sdk(spec, models, endpoints)
    generate_cpp_sdk(spec, models, endpoints)
    generate_lua_sdk(spec, models, endpoints)

    print("\nSDK generation complete!")
    print(f"Output directory: {SDKS_DIR}")
    print(f"Generated 14 SDKs: Python, TypeScript, Go, Rust, C#, Java, Kotlin, Swift, PHP, Ruby, Dart, Elixir, C++, Lua")


if __name__ == "__main__":
    main()
