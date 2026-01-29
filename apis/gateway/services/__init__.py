# apis/gateway/services/__init__.py
"""
Service modules for gateway API business logic.
"""

from .run import (
    create_run,
    mark_started,
    mark_finished,
    current_parent_run_id,
    affinity_for_parent,
    resolve_executor,
)
from .files import (
    ingest_files_from_result,
    extract_file_candidates,
    parse_bucket_key_from_desc,
    visibility_to_bucket,
    safe_filename,
    output_object_key,
)
from .logs import RunLogRecorder
from .bundle import (
    parse_pyproject_toml,
    extract_env_from_zip_b64,
    hydrate_env_from_bundle_zip_in_body,
)
from .debug import (
    shorten_text,
    summarize_files_array,
    summary_from_zip,
    debug_print_submit_payload,
)

__all__ = [
    # run
    "create_run",
    "mark_started",
    "mark_finished",
    "current_parent_run_id",
    "affinity_for_parent",
    "resolve_executor",
    # files
    "ingest_files_from_result",
    "extract_file_candidates",
    "parse_bucket_key_from_desc",
    "visibility_to_bucket",
    "safe_filename",
    "output_object_key",
    # logs
    "RunLogRecorder",
    # bundle
    "parse_pyproject_toml",
    "extract_env_from_zip_b64",
    "hydrate_env_from_bundle_zip_in_body",
    # debug
    "shorten_text",
    "summarize_files_array",
    "summary_from_zip",
    "debug_print_submit_payload",
]
