"""
Article models.
Generated articles, validations, and code snippets.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, Boolean, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from .database import Base


class ArticleStatus(enum.Enum):
    DRAFT = "draft"
    VALIDATING = "validating"
    VALIDATED = "validated"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    FAILED = "failed"
    REJECTED = "rejected"


class GeneratedArticle(Base):
    """Generated articles from Claude Sonnet."""
    __tablename__ = "zombie_generated_articles"

    id = Column(Integer, primary_key=True, index=True)
    classification_id = Column(Integer, ForeignKey("zombie_classifications.id"), unique=True, nullable=False)

    # Article identity
    blog_domain = Column(String(255), nullable=False)
    slug = Column(String(300), nullable=False)
    article_format = Column(String(100), nullable=False)

    # Content
    title = Column(String(500), nullable=False)
    content_md = Column(Text, nullable=False)  # Markdown version
    content_html = Column(Text, nullable=False)  # HTML version
    outline = Column(Text, nullable=True)  # Generated outline

    # SEO metadata
    meta_title = Column(String(70), nullable=True)  # Max 60 chars recommended
    meta_description = Column(String(170), nullable=True)  # Max 160 chars recommended
    keywords = Column(JSON, default=[])
    category = Column(String(100), nullable=True)
    tags = Column(JSON, default=[])

    # FAQ for schema.org
    faq = Column(JSON, default=[])  # List of {question, answer}

    # Statistics
    word_count = Column(Integer, default=0)
    reading_time_minutes = Column(Integer, default=0)

    # Featured image
    featured_image_url = Column(String(1000), nullable=True)
    featured_image_alt = Column(String(255), nullable=True)

    # Generation tracking
    outline_tokens = Column(Integer, default=0)
    content_input_tokens = Column(Integer, default=0)
    content_output_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Float, default=0)
    generation_time_seconds = Column(Float, default=0)

    # Status
    status = Column(SQLEnum(ArticleStatus), default=ArticleStatus.DRAFT)

    # Timestamps
    generated_at = Column(DateTime, default=datetime.utcnow)
    validated_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)

    # Relationships
    classification = relationship("Classification", back_populates="generated_article")
    validations = relationship("ArticleValidation", back_populates="article")
    code_snippets = relationship("ArticleCode", back_populates="article")
    publication_log = relationship("PublicationLog", back_populates="article", uselist=False)


class ArticleValidation(Base):
    """Validation results for articles."""
    __tablename__ = "zombie_article_validations"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("zombie_generated_articles.id"), nullable=False)

    # Validation type
    validation_type = Column(String(50), nullable=False)  # seo, content, code, structure, links, functory_cta

    # Results
    passed = Column(Boolean, default=False)
    score = Column(Float, nullable=True)  # 0-100 for SEO
    issues = Column(JSON, default=[])  # List of issues found
    suggestions = Column(JSON, default=[])  # Improvement suggestions

    # Details
    details = Column(JSON, default={})  # Type-specific validation data

    # Timestamps
    validated_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    article = relationship("GeneratedArticle", back_populates="validations")


class ArticleCode(Base):
    """Code snippets from articles with test results."""
    __tablename__ = "zombie_article_codes"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("zombie_generated_articles.id"), nullable=False)

    # Code info
    language = Column(String(50), default="python")
    code = Column(Text, nullable=False)
    description = Column(Text, nullable=True)

    # Testing
    tested = Column(Boolean, default=False)
    test_passed = Column(Boolean, nullable=True)
    test_output = Column(Text, nullable=True)
    test_error = Column(Text, nullable=True)

    # Position in article
    position = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    tested_at = Column(DateTime, nullable=True)

    # Relationships
    article = relationship("GeneratedArticle", back_populates="code_snippets")
