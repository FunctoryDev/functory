"""
Event source and scraped event models.
Stores events scraped from various sources (GitHub, HackerNews, Reddit, etc.)
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, Boolean, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from .database import Base


class SourceType(enum.Enum):
    HACKER_NEWS = "hacker_news"
    GITHUB_TRENDING = "github_trending"
    GITHUB_RELEASES = "github_releases"
    PRODUCT_HUNT = "product_hunt"
    REDDIT = "reddit"
    STACK_OVERFLOW = "stack_overflow"
    RSS_FEED = "rss_feed"


class EventSource(Base):
    """Configuration for event sources (scrapers)."""
    __tablename__ = "zombie_event_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    source_type = Column(SQLEnum(SourceType), nullable=False)
    config = Column(JSON, default={})  # Source-specific configuration
    enabled = Column(Boolean, default=True)
    last_scraped_at = Column(DateTime, nullable=True)
    scrape_interval_hours = Column(Integer, default=4)
    max_items_per_scrape = Column(Integer, default=30)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    events = relationship("ScrapedEvent", back_populates="source")


class ScrapedEvent(Base):
    """Raw events scraped from sources."""
    __tablename__ = "zombie_scraped_events"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("zombie_event_sources.id"), nullable=False)
    external_id = Column(String(255), nullable=False)  # Unique ID from source

    # Event content
    title = Column(String(500), nullable=False)
    summary = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    external_url = Column(String(1000), nullable=True)

    # Metadata
    author = Column(String(255), nullable=True)
    source_score = Column(Float, default=0)  # Upvotes, stars, etc.
    tags = Column(JSON, default=[])
    extra_data = Column(JSON, default={})  # Source-specific data

    # Timestamps
    event_date = Column(DateTime, nullable=True)  # When the event occurred
    scraped_at = Column(DateTime, default=datetime.utcnow)

    # Processing status
    processed = Column(Boolean, default=False)
    classified = Column(Boolean, default=False)

    # Relationships
    source = relationship("EventSource", back_populates="events")
    classification = relationship("Classification", back_populates="event", uselist=False)

    class Config:
        # Unique constraint on source + external_id
        __table_args__ = (
            {"sqlite_autoincrement": True},
        )
