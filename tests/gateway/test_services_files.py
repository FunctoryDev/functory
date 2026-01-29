# tests/gateway/test_services_files.py
"""
Tests for apis.gateway.services.files
"""
import pytest


class TestVisibilityToBucket:
    """Tests for visibility_to_bucket function."""

    def test_public_visibility(self):
        """Should map 'public' to BUCKET_PUBLIC."""
        from apis.gateway.services.files import visibility_to_bucket
        from apis.gateway.config import BUCKET_PUBLIC

        result = visibility_to_bucket("public")
        assert result == BUCKET_PUBLIC

    def test_tmp_visibility(self):
        """Should map 'tmp' to BUCKET_TMP."""
        from apis.gateway.services.files import visibility_to_bucket
        from apis.gateway.config import BUCKET_TMP

        result = visibility_to_bucket("tmp")
        assert result == BUCKET_TMP

    def test_private_visibility(self):
        """Should map 'private' to BUCKET_PRIVATE."""
        from apis.gateway.services.files import visibility_to_bucket
        from apis.gateway.config import BUCKET_PRIVATE

        result = visibility_to_bucket("private")
        assert result == BUCKET_PRIVATE

    def test_default_to_private(self):
        """Should default to BUCKET_PRIVATE for unknown values."""
        from apis.gateway.services.files import visibility_to_bucket
        from apis.gateway.config import BUCKET_PRIVATE

        result = visibility_to_bucket("unknown")
        assert result == BUCKET_PRIVATE

        result = visibility_to_bucket("")
        assert result == BUCKET_PRIVATE


class TestSafeFilename:
    """Tests for safe_filename function."""

    def test_returns_filename_as_is(self):
        """Should return valid filename unchanged."""
        from apis.gateway.services.files import safe_filename

        result = safe_filename("myfile.txt")
        assert result == "myfile.txt"

    def test_strips_path(self):
        """Should strip path components."""
        from apis.gateway.services.files import safe_filename

        result = safe_filename("/path/to/myfile.txt")
        assert result == "myfile.txt"

        result = safe_filename("path/to/myfile.txt")
        assert result == "myfile.txt"

    def test_default_for_none(self):
        """Should return default for None."""
        from apis.gateway.services.files import safe_filename

        result = safe_filename(None)
        assert result == "file.bin"

    def test_default_for_empty(self):
        """Should return default for empty string."""
        from apis.gateway.services.files import safe_filename

        result = safe_filename("")
        assert result == "file.bin"

    def test_truncates_long_names(self):
        """Should truncate long filenames."""
        from apis.gateway.services.files import safe_filename

        long_name = "a" * 300 + ".txt"
        result = safe_filename(long_name)
        assert len(result) <= 180


class TestExtractFileCandidates:
    """Tests for extract_file_candidates function."""

    def test_extracts_from_uploaded(self):
        """Should extract from 'uploaded' key."""
        from apis.gateway.services.files import extract_file_candidates

        payload = {
            "uploaded": [
                {"filename": "file1.txt", "size": 100},
                {"filename": "file2.txt", "size": 200}
            ]
        }
        result = extract_file_candidates(payload)

        assert len(result) == 2
        assert result[0]["filename"] == "file1.txt"

    def test_extracts_from_files(self):
        """Should extract from 'files' key."""
        from apis.gateway.services.files import extract_file_candidates

        payload = {
            "files": [
                {"filename": "file1.txt"}
            ]
        }
        result = extract_file_candidates(payload)

        assert len(result) == 1

    def test_extracts_from_nested_value(self):
        """Should extract from nested 'value' key."""
        from apis.gateway.services.files import extract_file_candidates

        payload = {
            "value": {
                "uploads": [
                    {"filename": "file1.txt"}
                ]
            }
        }
        result = extract_file_candidates(payload)

        assert len(result) == 1

    def test_returns_empty_for_no_files(self):
        """Should return empty list if no files found."""
        from apis.gateway.services.files import extract_file_candidates

        payload = {"other_key": "value"}
        result = extract_file_candidates(payload)

        assert result == []

    def test_returns_empty_for_non_dict(self):
        """Should return empty list for non-dict payload."""
        from apis.gateway.services.files import extract_file_candidates

        result = extract_file_candidates("not a dict")
        assert result == []


class TestParseBucketKeyFromDesc:
    """Tests for parse_bucket_key_from_desc function."""

    def test_parses_s3_bucket_and_key(self):
        """Should parse s3_bucket and s3_key."""
        from apis.gateway.services.files import parse_bucket_key_from_desc

        desc = {"s3_bucket": "mybucket", "s3_key": "path/to/file.txt"}
        bucket, key = parse_bucket_key_from_desc(desc)

        assert bucket == "mybucket"
        assert key == "path/to/file.txt"

    def test_parses_bucket_and_object_key(self):
        """Should parse bucket and object_key."""
        from apis.gateway.services.files import parse_bucket_key_from_desc

        desc = {"bucket": "mybucket", "object_key": "path/to/file.txt"}
        bucket, key = parse_bucket_key_from_desc(desc)

        assert bucket == "mybucket"
        assert key == "path/to/file.txt"

    def test_parses_s3_url(self):
        """Should parse s3:// URL."""
        from apis.gateway.services.files import parse_bucket_key_from_desc

        desc = {"url": "s3://mybucket/path/to/file.txt"}
        bucket, key = parse_bucket_key_from_desc(desc)

        assert bucket == "mybucket"
        assert key == "path/to/file.txt"

    def test_returns_none_for_empty_desc(self):
        """Should return None, None for empty descriptor."""
        from apis.gateway.services.files import parse_bucket_key_from_desc

        bucket, key = parse_bucket_key_from_desc({})

        assert bucket is None
        assert key is None
