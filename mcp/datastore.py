# mcp/datastore.py
"""
MCP Datastore Provider.

Provides key-value storage operations for MCP resources.
Backed by PostgreSQL via SQLAlchemy.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Union

from sqlalchemy import select, delete, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from core.models.datastore import DatastoreEntry


class MCPDatastore:
    """
    MCP-compatible datastore provider.

    Provides CRUD operations for key-value storage with namespace isolation.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(
        self,
        namespace: str,
        key: str,
        user_id: str,
        *,
        default: Any = None,
        parse_json: bool = True,
    ) -> Any:
        """
        Get a value from the datastore.

        Args:
            namespace: The namespace (e.g., "user:abc123:settings")
            key: The key within the namespace
            user_id: The requesting user's ID (for permission checks)
            default: Default value if key not found
            parse_json: Whether to parse JSON values automatically

        Returns:
            The stored value or default
        """
        entry = await self._get_entry(namespace, key)

        if entry is None:
            return default

        # Check expiration
        if entry.is_expired:
            # Clean up expired entry
            await self.session.delete(entry)
            await self.session.flush()
            return default

        value = entry.value

        # Parse JSON if requested and content type suggests it
        if parse_json and entry.content_type == "application/json":
            try:
                value = json.loads(value) if value else None
            except json.JSONDecodeError:
                pass

        return value

    async def set(
        self,
        namespace: str,
        key: str,
        value: Any,
        user_id: str,
        tenant_id: str,
        *,
        ttl_seconds: Optional[int] = None,
        content_type: Optional[str] = None,
    ) -> bool:
        """
        Set a value in the datastore.

        Args:
            namespace: The namespace
            key: The key
            value: The value to store (will be JSON-serialized if dict/list)
            user_id: The user performing the operation
            tenant_id: The tenant ID
            ttl_seconds: Optional TTL in seconds
            content_type: Optional content type (defaults to application/json for objects)

        Returns:
            True if successful
        """
        # Serialize value
        if isinstance(value, (dict, list)):
            serialized = json.dumps(value, ensure_ascii=False)
            content_type = content_type or "application/json"
        elif isinstance(value, (int, float, bool)):
            serialized = json.dumps(value)
            content_type = content_type or "application/json"
        else:
            serialized = str(value) if value is not None else ""
            content_type = content_type or "text/plain"

        size_bytes = len(serialized.encode("utf-8"))

        # Calculate expiration
        expires_at = None
        if ttl_seconds:
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)

        # Check if entry exists
        entry = await self._get_entry(namespace, key)

        if entry:
            # Update existing entry
            entry.value = serialized
            entry.content_type = content_type
            entry.size_bytes = size_bytes
            entry.expires_at = expires_at
            entry.updated_at = datetime.now(timezone.utc)
        else:
            # Create new entry
            entry = DatastoreEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                namespace=namespace,
                key=key,
                value=serialized,
                content_type=content_type,
                size_bytes=size_bytes,
                expires_at=expires_at,
            )
            self.session.add(entry)

        await self.session.flush()
        return True

    async def delete(
        self,
        namespace: str,
        key: str,
        user_id: str,
    ) -> bool:
        """
        Delete a value from the datastore.

        Returns:
            True if key was deleted, False if not found
        """
        entry = await self._get_entry(namespace, key)

        if entry is None:
            return False

        await self.session.delete(entry)
        await self.session.flush()
        return True

    async def exists(
        self,
        namespace: str,
        key: str,
    ) -> bool:
        """Check if a key exists in the datastore."""
        entry = await self._get_entry(namespace, key)
        return entry is not None and not entry.is_expired

    async def list_keys(
        self,
        namespace: str,
        user_id: str,
        *,
        prefix: Optional[str] = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> List[str]:
        """
        List keys in a namespace.

        Args:
            namespace: The namespace to list
            user_id: The requesting user's ID
            prefix: Optional key prefix filter
            limit: Maximum number of keys to return
            offset: Number of keys to skip

        Returns:
            List of key names
        """
        query = select(DatastoreEntry.key).where(
            DatastoreEntry.namespace == namespace,
            # Exclude expired entries
            (DatastoreEntry.expires_at == None) | (DatastoreEntry.expires_at > datetime.now(timezone.utc))
        )

        if prefix:
            query = query.where(DatastoreEntry.key.startswith(prefix))

        query = query.order_by(DatastoreEntry.key).offset(offset).limit(limit)

        result = await self.session.execute(query)
        return [row[0] for row in result.fetchall()]

    async def list_all(
        self,
        namespace: str,
        user_id: str,
        *,
        prefix: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        parse_json: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        List all key-value pairs in a namespace.

        Returns:
            List of {key, value, created_at, updated_at, expires_at} dicts
        """
        query = select(DatastoreEntry).where(
            DatastoreEntry.namespace == namespace,
            (DatastoreEntry.expires_at == None) | (DatastoreEntry.expires_at > datetime.now(timezone.utc))
        )

        if prefix:
            query = query.where(DatastoreEntry.key.startswith(prefix))

        query = query.order_by(DatastoreEntry.key).offset(offset).limit(limit)

        result = await self.session.execute(query)
        entries = result.scalars().all()

        items = []
        for entry in entries:
            value = entry.value
            if parse_json and entry.content_type == "application/json":
                try:
                    value = json.loads(value) if value else None
                except json.JSONDecodeError:
                    pass

            items.append({
                "key": entry.key,
                "value": value,
                "content_type": entry.content_type,
                "size_bytes": entry.size_bytes,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
                "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
                "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
            })

        return items

    async def count(
        self,
        namespace: str,
        *,
        prefix: Optional[str] = None,
    ) -> int:
        """Count entries in a namespace."""
        query = select(func.count(DatastoreEntry.id)).where(
            DatastoreEntry.namespace == namespace,
            (DatastoreEntry.expires_at == None) | (DatastoreEntry.expires_at > datetime.now(timezone.utc))
        )

        if prefix:
            query = query.where(DatastoreEntry.key.startswith(prefix))

        result = await self.session.execute(query)
        return result.scalar_one()

    async def clear_namespace(
        self,
        namespace: str,
        user_id: str,
    ) -> int:
        """
        Delete all entries in a namespace.

        Returns:
            Number of entries deleted
        """
        count = await self.count(namespace)

        await self.session.execute(
            delete(DatastoreEntry).where(DatastoreEntry.namespace == namespace)
        )
        await self.session.flush()

        return count

    async def cleanup_expired(self) -> int:
        """
        Remove all expired entries.

        Returns:
            Number of entries deleted
        """
        now = datetime.now(timezone.utc)

        # Count first
        count_query = select(func.count(DatastoreEntry.id)).where(
            DatastoreEntry.expires_at != None,
            DatastoreEntry.expires_at <= now
        )
        count = (await self.session.execute(count_query)).scalar_one()

        # Delete
        await self.session.execute(
            delete(DatastoreEntry).where(
                DatastoreEntry.expires_at != None,
                DatastoreEntry.expires_at <= now
            )
        )
        await self.session.flush()

        return count

    async def _get_entry(
        self,
        namespace: str,
        key: str,
    ) -> Optional[DatastoreEntry]:
        """Get a datastore entry by namespace and key."""
        result = await self.session.execute(
            select(DatastoreEntry).where(
                DatastoreEntry.namespace == namespace,
                DatastoreEntry.key == key,
            )
        )
        return result.scalars().first()


# ============================= Convenience Functions =============================


async def datastore_get(
    session: AsyncSession,
    namespace: str,
    key: str,
    user_id: str,
    default: Any = None,
) -> Any:
    """Convenience function for getting a value."""
    ds = MCPDatastore(session)
    return await ds.get(namespace, key, user_id, default=default)


async def datastore_set(
    session: AsyncSession,
    namespace: str,
    key: str,
    value: Any,
    user_id: str,
    tenant_id: str,
    ttl_seconds: Optional[int] = None,
) -> bool:
    """Convenience function for setting a value."""
    ds = MCPDatastore(session)
    return await ds.set(namespace, key, value, user_id, tenant_id, ttl_seconds=ttl_seconds)


async def datastore_delete(
    session: AsyncSession,
    namespace: str,
    key: str,
    user_id: str,
) -> bool:
    """Convenience function for deleting a value."""
    ds = MCPDatastore(session)
    return await ds.delete(namespace, key, user_id)


async def datastore_list(
    session: AsyncSession,
    namespace: str,
    user_id: str,
    prefix: Optional[str] = None,
) -> List[str]:
    """Convenience function for listing keys."""
    ds = MCPDatastore(session)
    return await ds.list_keys(namespace, user_id, prefix=prefix)
