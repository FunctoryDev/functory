# apis/gateway_api.py
"""
Gateway API - Main entry point.

This file serves as a backward-compatible entry point that imports the refactored
modular gateway API from apis/gateway/.

The API has been refactored into the following structure:
    apis/gateway/
    ├── __init__.py          # Main router export
    ├── config.py            # Configuration and constants
    ├── helpers/
    │   ├── auth.py          # Authentication helpers
    │   ├── s3.py            # S3/MinIO helpers
    │   ├── http.py          # HTTP forwarding helpers
    │   ├── url.py           # URL rewriting and presigning
    │   └── pyshim.py        # Python shim injection
    ├── services/
    │   ├── run.py           # Run management
    │   ├── files.py         # File ingestion
    │   ├── logs.py          # Log recording
    │   ├── bundle.py        # Bundle/env extraction
    │   └── debug.py         # Debug helpers
    └── routes/
        ├── health.py        # Health check routes
        ├── submit.py        # Submit routes
        ├── func.py          # Legacy func run routes
        ├── metrics.py       # Ray metrics routes
        ├── download.py      # Download routes
        └── modal.py         # Modal streaming routes
"""
from __future__ import annotations

# Re-export the main router for backward compatibility
from apis.gateway import router

# Also export commonly used items for backward compatibility
from apis.gateway.config import (
    SERVER_BASE,
    SERVER_MODE,
    TRUSTED_CIDRS,
    HTTP_TIMEOUT,
    HTTP_RETRIES,
    EXECUTOR_DEFAULT,
    MODAL_ENDPOINT_URL,
    DOWNLOAD_JWT_SECRET,
    DOWNLOAD_JWT_TTL_SECONDS,
    PRESIGN_TTL_MINUTES,
    DEMO_ENABLED,
    DEMO_UPSTREAM_API_KEY,
    MINIO_ENDPOINT,
    MINIO_SECURE,
    MINIO_ACCESS_KEY,
    MINIO_SECRET_KEY,
    MINIO_BUCKET,
    BUCKET_PUBLIC,
    BUCKET_PRIVATE,
    BUCKET_TMP,
    # Stream tunables (used by modal_executor)
    STREAM_FILTER_ENABLED,
    STREAM_ASYNC_LOGS_ENABLED,
    STREAM_YIELD_EVERY_BYTES,
)

from apis.gateway.helpers import (
    # auth
    extract_api_key,
    lookup_api_key,
    ip_allowed,
    enforce_trusted_clients,
    # s3
    s3_client_internal,
    load_bundle_from_function_ref,
    put_bytes_to_s3,
    download_url_bytes,
    # http
    http_request,
    forward_json,
    forward_stream,
    forward_external_json,
    forward_external_stream,
    # url
    rewrite_output_urls_for_client,
    presign_from_logical_path,
    inject_presigned_urls_into_args,
    is_logical_path,
    xsk_headers_for,
    sanitize_logical_path,
    mint_dl_token,
    # pyshim
    SHIM_FILEPATH,
    maybe_inject_pyshim,
    maybe_inject_pyshim_zip,
    maybe_inject_pyshim_code,
)

from apis.gateway.services import (
    # run
    create_run,
    mark_started,
    mark_finished,
    current_parent_run_id,
    affinity_for_parent,
    resolve_executor,
    # files
    ingest_files_from_result,
    extract_file_candidates,
    parse_bucket_key_from_desc,
    visibility_to_bucket,
    safe_filename,
    output_object_key,
    # logs
    RunLogRecorder,
    # bundle
    parse_pyproject_toml,
    extract_env_from_zip_b64,
    hydrate_env_from_bundle_zip_in_body,
    # debug
    shorten_text,
    summarize_files_array,
    summary_from_zip,
    debug_print_submit_payload,
)

# Filter rules for modal_executor compatibility
from apis.filter_rules import filter_text_async, filter_json_async

# Legacy aliases for backward compatibility
_extract_api_key = extract_api_key
_lookup_api_key = lookup_api_key
_ip_allowed = ip_allowed
_enforce_trusted_clients = enforce_trusted_clients
_s3_client_internal = s3_client_internal
_load_bundle_from_function_ref = load_bundle_from_function_ref
_put_bytes_to_s3 = put_bytes_to_s3
_download_url_bytes = download_url_bytes
_http_request = http_request
_forward_json = forward_json
_forward_stream = forward_stream
_forward_external_json = forward_external_json
_forward_external_stream = forward_external_stream
_rewrite_output_urls_for_client = rewrite_output_urls_for_client
_presign_from_logical_path = presign_from_logical_path
_inject_presigned_urls_into_args = inject_presigned_urls_into_args
_is_logical_path = is_logical_path
_xsk_headers_for = xsk_headers_for
_sanitize_logical_path = sanitize_logical_path
_mint_dl_token = mint_dl_token
_maybe_inject_pyshim = maybe_inject_pyshim
_maybe_inject_pyshim_zip = maybe_inject_pyshim_zip
_maybe_inject_pyshim_code = maybe_inject_pyshim_code
_create_run = create_run
_mark_started = mark_started
_mark_finished = mark_finished
_current_parent_run_id = current_parent_run_id
_affinity_for_parent = affinity_for_parent
_resolve_executor = resolve_executor
_ingest_files_from_result = ingest_files_from_result
_extract_file_candidates = extract_file_candidates
_parse_bucket_key_from_desc = parse_bucket_key_from_desc
_visibility_to_bucket = visibility_to_bucket
_safe_filename = safe_filename
_output_object_key = output_object_key
_RunLogRecorder = RunLogRecorder
_parse_pyproject_toml = parse_pyproject_toml
_extract_env_from_zip_b64 = extract_env_from_zip_b64
_hydrate_env_from_bundle_zip_in_body = hydrate_env_from_bundle_zip_in_body
_shorten_text = shorten_text
_summarize_files_array = summarize_files_array
_summary_from_zip = summary_from_zip
_debug_print_submit_payload = debug_print_submit_payload
_filter_text_async = filter_text_async
_filter_json_async = filter_json_async

__all__ = [
    "router",
    # Config
    "SERVER_BASE",
    "SERVER_MODE",
    "TRUSTED_CIDRS",
    "HTTP_TIMEOUT",
    "HTTP_RETRIES",
    "EXECUTOR_DEFAULT",
    "MODAL_ENDPOINT_URL",
    "DOWNLOAD_JWT_SECRET",
    "DOWNLOAD_JWT_TTL_SECONDS",
    "PRESIGN_TTL_MINUTES",
    "DEMO_ENABLED",
    "DEMO_UPSTREAM_API_KEY",
    "MINIO_ENDPOINT",
    "MINIO_SECURE",
    "MINIO_ACCESS_KEY",
    "MINIO_SECRET_KEY",
    "MINIO_BUCKET",
    "BUCKET_PUBLIC",
    "BUCKET_PRIVATE",
    "BUCKET_TMP",
    # Stream tunables
    "STREAM_FILTER_ENABLED",
    "STREAM_ASYNC_LOGS_ENABLED",
    "STREAM_YIELD_EVERY_BYTES",
    # Filter rules
    "filter_text_async",
    "filter_json_async",
    "_filter_text_async",
    "_filter_json_async",
    # Helpers
    "extract_api_key",
    "lookup_api_key",
    "ip_allowed",
    "enforce_trusted_clients",
    "s3_client_internal",
    "load_bundle_from_function_ref",
    "put_bytes_to_s3",
    "download_url_bytes",
    "http_request",
    "forward_json",
    "forward_stream",
    "forward_external_json",
    "forward_external_stream",
    "rewrite_output_urls_for_client",
    "presign_from_logical_path",
    "inject_presigned_urls_into_args",
    "is_logical_path",
    "xsk_headers_for",
    "sanitize_logical_path",
    "mint_dl_token",
    "SHIM_FILEPATH",
    "maybe_inject_pyshim",
    "maybe_inject_pyshim_zip",
    "maybe_inject_pyshim_code",
    # Services
    "create_run",
    "mark_started",
    "mark_finished",
    "current_parent_run_id",
    "affinity_for_parent",
    "resolve_executor",
    "ingest_files_from_result",
    "extract_file_candidates",
    "parse_bucket_key_from_desc",
    "visibility_to_bucket",
    "safe_filename",
    "output_object_key",
    "RunLogRecorder",
    "parse_pyproject_toml",
    "extract_env_from_zip_b64",
    "hydrate_env_from_bundle_zip_in_body",
    "shorten_text",
    "summarize_files_array",
    "summary_from_zip",
    "debug_print_submit_payload",
]
