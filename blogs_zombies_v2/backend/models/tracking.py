"""
API call tracking model.
Tracks all external API calls for rate limiting and cost management.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, JSON, Enum as SQLEnum
import enum

from .database import Base


class ServiceType(enum.Enum):
    CLAUDE_HAIKU = "claude_haiku"
    CLAUDE_SONNET = "claude_sonnet"
    GITHUB_API = "github_api"
    REDDIT_API = "reddit_api"
    PRODUCT_HUNT_API = "product_hunt_api"
    HACKER_NEWS_API = "hacker_news_api"
    STACK_OVERFLOW_API = "stack_overflow_api"
    RSS_FETCH = "rss_fetch"


class APICallLog(Base):
    """Logs all external API calls for tracking and rate limiting."""
    __tablename__ = "zombie_api_call_logs"

    id = Column(Integer, primary_key=True, index=True)

    # Service info
    service = Column(SQLEnum(ServiceType), nullable=False)
    endpoint = Column(String(500), nullable=True)
    method = Column(String(10), default="GET")

    # Request/Response
    request_data = Column(JSON, default={})
    response_status = Column(Integer, nullable=True)
    response_data = Column(JSON, default={})

    # Tokens (for Claude)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)

    # Cost (USD)
    cost_usd = Column(Float, default=0)

    # Performance
    latency_ms = Column(Integer, default=0)

    # Error tracking
    success = Column(Integer, default=1)  # 1 = success, 0 = failure
    error_message = Column(Text, nullable=True)

    # Context
    context = Column(String(255), nullable=True)  # e.g., "classification", "generation"

    # Timestamps
    called_at = Column(DateTime, default=datetime.utcnow)


# Pricing constants (per 1M tokens)
CLAUDE_PRICING = {
    "haiku": {"input": 0.25, "output": 1.25},
    "sonnet": {"input": 3.0, "output": 15.0},
}


def calculate_claude_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost for Claude API call."""
    if model not in CLAUDE_PRICING:
        return 0.0

    pricing = CLAUDE_PRICING[model]
    input_cost = (input_tokens / 1_000_000) * pricing["input"]
    output_cost = (output_tokens / 1_000_000) * pricing["output"]

    return input_cost + output_cost
