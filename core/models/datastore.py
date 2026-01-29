# core/models/datastore.py
"""
Datastore Model for MCP Key-Value Storage.

Provides persistent key-value storage for Functory users and functions.
Each entry is namespaced by user/function and supports TTL.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    Integer,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from core.models.base import Base, new_uuid, utcnow


class DatastoreEntry(Base):
    """
    Key-value datastore entry.

    Namespace format:
    - "user:{user_id}:{scope}" - User's private data
    - "function:{function_id}:{scope}" - Function's data
    - "public:{scope}" - Public data (read by anyone, write by owner)

    Examples:
    - "user:abc123:settings" -> User's settings
    - "function:xyz789:cache" -> Function's cache data
    - "public:shared" -> Shared public data
    """
    __tablename__ = "datastore_entries"

    id = Column(String(36), primary_key=True, default=new_uuid)

    # Ownership
    tenant_id = Column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    # Key structure
    namespace = Column(String(255), nullable=False, index=True)
    key = Column(String(255), nullable=False, index=True)

    # Value (stored as text, can be JSON)
    value = Column(Text, nullable=True)

    # Metadata
    content_type = Column(String(100), default="application/json")
    size_bytes = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Optional TTL (null = never expires)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User", backref="datastore_entries", lazy="select")

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "namespace", "key", name="uq_datastore_namespace_key"),
        Index("ix_datastore_namespace_key", "namespace", "key"),
        Index("ix_datastore_user_namespace", "user_id", "namespace"),
        Index("ix_datastore_expires", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<DatastoreEntry {self.namespace}:{self.key}>"

    @property
    def is_expired(self) -> bool:
        """Check if entry has expired."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    @property
    def full_key(self) -> str:
        """Get full namespaced key."""
        return f"{self.namespace}:{self.key}"

    @classmethod
    def parse_namespace(cls, namespace: str) -> tuple[str, str, Optional[str]]:
        """
        Parse namespace into (type, id, scope).

        Examples:
        - "user:abc123:settings" -> ("user", "abc123", "settings")
        - "function:xyz:cache" -> ("function", "xyz", "cache")
        - "public:shared" -> ("public", "shared", None)
        """
        parts = namespace.split(":", 2)
        if len(parts) == 3:
            return parts[0], parts[1], parts[2]
        elif len(parts) == 2:
            return parts[0], parts[1], None
        else:
            return "default", parts[0] if parts else "", None

    @classmethod
    def make_user_namespace(cls, user_id: str, scope: str = "default") -> str:
        """Create a user namespace."""
        return f"user:{user_id}:{scope}"

    @classmethod
    def make_function_namespace(cls, function_id: str, scope: str = "default") -> str:
        """Create a function namespace."""
        return f"function:{function_id}:{scope}"

    @classmethod
    def make_public_namespace(cls, scope: str) -> str:
        """Create a public namespace."""
        return f"public:{scope}"
