# apis/gateway/__init__.py
"""
Gateway API - Modular architecture

This package contains the refactored gateway API, split into logical modules:
- config: Configuration and constants
- helpers: Utility functions (auth, s3, http, url, pyshim)
- services: Business logic (run, files, logs, bundle)
- routes: API endpoints
"""

from .routes import router

__all__ = ["router"]
