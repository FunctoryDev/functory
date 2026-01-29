# apis/gateway/helpers/__init__.py
"""
Helper modules for gateway API.
"""

from .auth import (
    extract_api_key,
    lookup_api_key,
    ip_allowed,
    enforce_trusted_clients,
)
from .s3 import (
    s3_client_internal,
    list_objects_all,
    get_object_bytes,
    load_bundle_from_function_ref,
    put_bytes_to_s3,
    download_url_bytes,
)
from .http import (
    http_request,
    forward_json,
    forward_stream,
    forward_external_json,
    forward_external_stream,
)
from .url import (
    rewrite_output_urls_for_client,
    presign_from_logical_path,
    inject_presigned_urls_into_args,
    is_logical_path,
    xsk_headers_for,
    sanitize_logical_path,
    mint_dl_token,
)
from .pyshim import (
    SHIM_FILEPATH,
    maybe_inject_pyshim,
    maybe_inject_pyshim_zip,
    maybe_inject_pyshim_code,
)

__all__ = [
    # auth
    "extract_api_key",
    "lookup_api_key",
    "ip_allowed",
    "enforce_trusted_clients",
    # s3
    "s3_client_internal",
    "list_objects_all",
    "get_object_bytes",
    "load_bundle_from_function_ref",
    "put_bytes_to_s3",
    "download_url_bytes",
    # http
    "http_request",
    "forward_json",
    "forward_stream",
    "forward_external_json",
    "forward_external_stream",
    # url
    "rewrite_output_urls_for_client",
    "presign_from_logical_path",
    "inject_presigned_urls_into_args",
    "is_logical_path",
    "xsk_headers_for",
    "sanitize_logical_path",
    "mint_dl_token",
    # pyshim
    "SHIM_FILEPATH",
    "maybe_inject_pyshim",
    "maybe_inject_pyshim_zip",
    "maybe_inject_pyshim_code",
]
