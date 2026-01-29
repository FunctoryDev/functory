"""
Classification model.
Stores results from Claude classifier that matches events to blogs.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship

from .database import Base


class Classification(Base):
    """Classification results from Claude Haiku."""
    __tablename__ = "zombie_classifications"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("zombie_scraped_events.id"), unique=True, nullable=False)

    # Classification results
    blog_domain = Column(String(255), nullable=False)  # Which blog this fits
    article_format = Column(String(100), nullable=False)  # Which format template

    # Scores
    relevance_score = Column(Float, default=0)  # 0-1, threshold: 0.4
    urgency_score = Column(Integer, default=5)  # 1-10

    # Suggestions from Claude
    suggested_angle = Column(Text, nullable=True)
    suggested_title = Column(String(500), nullable=True)
    keywords = Column(JSON, default=[])  # Primary keywords for SEO

    # Reasoning
    reasoning = Column(Text, nullable=True)  # Why this classification

    # Status
    approved = Column(Boolean, default=False)  # Manual approval flag
    rejected = Column(Boolean, default=False)
    rejection_reason = Column(Text, nullable=True)

    # Cost tracking
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    cost_usd = Column(Float, default=0)

    # Timestamps
    classified_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    event = relationship("ScrapedEvent", back_populates="classification")
    generated_article = relationship("GeneratedArticle", back_populates="classification", uselist=False)
