"""
Publication models.
Handles article publication and cross-posting tracking.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from .database import Base


class PublicationStatus(enum.Enum):
    PENDING = "pending"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


class CrossPostPlatform(enum.Enum):
    DEV_TO = "dev_to"
    MEDIUM = "medium"
    HASHNODE = "hashnode"


class PublicationLog(Base):
    """Publication logs for articles."""
    __tablename__ = "zombie_publication_logs"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("zombie_generated_articles.id"), unique=True, nullable=False)

    # Blog info
    blog_domain = Column(String(255), nullable=False)

    # Publication status
    status = Column(SQLEnum(PublicationStatus), default=PublicationStatus.PENDING)

    # Published info (no WordPress - direct to our system)
    published_url = Column(String(1000), nullable=True)

    # Retry logic
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    last_error = Column(Text, nullable=True)

    # Timestamps
    scheduled_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    article = relationship("GeneratedArticle", back_populates="publication_log")
    cross_posts = relationship("CrossPostLog", back_populates="publication")


class CrossPostLog(Base):
    """Cross-posting to external platforms."""
    __tablename__ = "zombie_crosspost_logs"

    id = Column(Integer, primary_key=True, index=True)
    publication_id = Column(Integer, ForeignKey("zombie_publication_logs.id"), nullable=False)

    # Platform
    platform = Column(SQLEnum(CrossPostPlatform), nullable=False)

    # Status
    status = Column(SQLEnum(PublicationStatus), default=PublicationStatus.PENDING)
    external_url = Column(String(1000), nullable=True)
    external_id = Column(String(255), nullable=True)

    # Canonical link back to main blog
    canonical_url = Column(String(1000), nullable=True)

    # Retry logic
    retry_count = Column(Integer, default=0)
    last_error = Column(Text, nullable=True)

    # Timestamps
    scheduled_at = Column(DateTime, nullable=True)
    posted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    publication = relationship("PublicationLog", back_populates="cross_posts")


class PublicationSchedule(Base):
    """Publication schedule per blog."""
    __tablename__ = "zombie_publication_schedules"

    id = Column(Integer, primary_key=True, index=True)
    blog_domain = Column(String(255), unique=True, nullable=False)

    # Limits
    max_posts_per_day = Column(Integer, default=2)
    max_posts_per_week = Column(Integer, default=7)
    min_hours_between_posts = Column(Integer, default=4)

    # Preferred times (UTC)
    preferred_hours = Column(JSON, default=[9, 14, 18])
    preferred_days = Column(JSON, default=[0, 1, 2, 3, 4])  # Mon-Fri

    # Statistics
    posts_today = Column(Integer, default=0)
    posts_this_week = Column(Integer, default=0)
    last_post_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
