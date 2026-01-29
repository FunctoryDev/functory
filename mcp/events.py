# mcp/events.py
"""
MCP Event Format Definitions.

Defines the standard event format for MCP-compatible streaming responses.
Events are emitted during function execution and can be consumed by MCP clients.

Event Types:
- status: Execution status change (queued, started, running, completed, failed)
- progress: Progress update with percentage
- log: Log output from the function
- result: Final execution result
- error: Error information
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union


class MCPEventType(str, Enum):
    """MCP event types."""
    STATUS = "status"
    PROGRESS = "progress"
    LOG = "log"
    RESULT = "result"
    ERROR = "error"
    # Additional Functory-specific types
    STAGE = "stage"  # Execution stage (install, run, etc.)
    FILE = "file"    # File output notification
    METRIC = "metric"  # Billing/usage metrics


@dataclass
class MCPEvent:
    """
    MCP-compatible event structure.

    This format is designed to be compatible with the MCP specification
    while maintaining backward compatibility with Functory's SSE format.
    """
    type: MCPEventType
    data: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    event_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "type": self.type.value if isinstance(self.type, MCPEventType) else self.type,
            "data": self.data,
            "timestamp": self.timestamp,
        }
        if self.event_id:
            result["event_id"] = self.event_id
        return result

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    def to_sse(self) -> str:
        """
        Convert to SSE (Server-Sent Events) format.

        Format: "data: {json}\n\n"
        """
        return f"data: {self.to_json()}\n\n"

    def to_sse_with_event(self) -> str:
        """
        Convert to SSE format with event type.

        Format: "event: {type}\ndata: {json}\n\n"
        """
        event_type = self.type.value if isinstance(self.type, MCPEventType) else self.type
        return f"event: {event_type}\ndata: {self.to_json()}\n\n"

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MCPEvent":
        """Create from dictionary."""
        event_type = d.get("type", "status")
        if isinstance(event_type, str):
            try:
                event_type = MCPEventType(event_type)
            except ValueError:
                event_type = event_type  # Keep as string if not in enum

        return cls(
            type=event_type,
            data=d.get("data", {}),
            timestamp=d.get("timestamp", datetime.now(timezone.utc).isoformat()),
            event_id=d.get("event_id"),
        )

    @classmethod
    def from_functory_event(cls, event: Dict[str, Any]) -> "MCPEvent":
        """
        Convert a Functory SSE event to MCP format.

        Handles the various Functory event formats:
        - {"type": "log", "line": "..."} -> MCPEvent(type="log", data={"line": "..."})
        - {"type": "stage", "stage": "running", "msg": "..."} -> MCPEvent(type="status", data={...})
        - {"type": "result", "result": {...}} -> MCPEvent(type="result", data={...})
        """
        event_type = event.get("type", "status")
        timestamp = datetime.now(timezone.utc).isoformat()

        # Map Functory event types to MCP types
        if event_type == "stage":
            stage = event.get("stage", "").lower()
            # Map stages to status
            status_map = {
                "queued": "queued",
                "install": "installing",
                "installing": "installing",
                "running": "running",
                "run": "running",
                "done": "completed",
                "complete": "completed",
                "completed": "completed",
                "error": "failed",
                "failed": "failed",
            }
            mcp_status = status_map.get(stage, stage)
            return cls(
                type=MCPEventType.STATUS,
                data={
                    "status": mcp_status,
                    "stage": stage,
                    "message": event.get("msg") or event.get("message", ""),
                },
                timestamp=timestamp,
            )

        elif event_type == "log":
            return cls(
                type=MCPEventType.LOG,
                data={
                    "line": event.get("line", ""),
                    "stream": event.get("stream", "stdout"),
                },
                timestamp=timestamp,
            )

        elif event_type in ("result", "final"):
            result_data = event.get("result") or event.get("data", {})
            return cls(
                type=MCPEventType.RESULT,
                data={
                    "ok": event.get("ok", True),
                    "result": result_data,
                    "meta": event.get("meta", {}),
                },
                timestamp=timestamp,
            )

        elif event_type == "error":
            return cls(
                type=MCPEventType.ERROR,
                data={
                    "error": event.get("error") or event.get("message", "Unknown error"),
                    "code": event.get("code"),
                    "details": event.get("details"),
                },
                timestamp=timestamp,
            )

        elif event_type == "progress":
            return cls(
                type=MCPEventType.PROGRESS,
                data={
                    "progress": event.get("progress", 0),
                    "total": event.get("total", 100),
                    "message": event.get("msg") or event.get("message", ""),
                },
                timestamp=timestamp,
            )

        else:
            # Pass through unknown types
            return cls(
                type=event_type,
                data={k: v for k, v in event.items() if k != "type"},
                timestamp=timestamp,
            )


# ============================= Factory Functions =============================


def create_status_event(
    status: str,
    message: str = "",
    stage: Optional[str] = None,
    run_id: Optional[str] = None,
) -> MCPEvent:
    """Create a status event."""
    data = {
        "status": status,
        "message": message,
    }
    if stage:
        data["stage"] = stage
    if run_id:
        data["run_id"] = run_id

    return MCPEvent(type=MCPEventType.STATUS, data=data)


def create_progress_event(
    progress: Union[int, float],
    total: Union[int, float] = 100,
    message: str = "",
) -> MCPEvent:
    """Create a progress event."""
    return MCPEvent(
        type=MCPEventType.PROGRESS,
        data={
            "progress": progress,
            "total": total,
            "percentage": round((progress / total) * 100, 1) if total > 0 else 0,
            "message": message,
        },
    )


def create_log_event(
    line: str,
    stream: str = "stdout",
    run_id: Optional[str] = None,
) -> MCPEvent:
    """Create a log event."""
    data = {
        "line": line,
        "stream": stream,
    }
    if run_id:
        data["run_id"] = run_id

    return MCPEvent(type=MCPEventType.LOG, data=data)


def create_result_event(
    result: Any,
    ok: bool = True,
    meta: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> MCPEvent:
    """Create a result event."""
    data = {
        "ok": ok,
        "result": result,
        "meta": meta or {},
    }
    if run_id:
        data["run_id"] = run_id

    return MCPEvent(type=MCPEventType.RESULT, data=data)


def create_error_event(
    error: str,
    code: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> MCPEvent:
    """Create an error event."""
    data = {
        "error": error,
    }
    if code:
        data["code"] = code
    if details:
        data["details"] = details
    if run_id:
        data["run_id"] = run_id

    return MCPEvent(type=MCPEventType.ERROR, data=data)


# ============================= SSE Helpers =============================


def events_to_sse_stream(events: List[MCPEvent]) -> str:
    """Convert a list of events to SSE stream format."""
    return "".join(event.to_sse() for event in events)


def parse_sse_line(line: str) -> Optional[MCPEvent]:
    """Parse a single SSE data line into an MCPEvent."""
    line = line.strip()
    if not line or line.startswith(":"):
        return None

    if line.startswith("data:"):
        json_str = line[5:].strip()
        try:
            data = json.loads(json_str)
            return MCPEvent.from_dict(data) if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    return None
