"""
Database models for Function Ideas Scanner
SQLite database to store discovered function opportunities
"""
import json
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Boolean,
    DateTime, Text, ForeignKey, JSON, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

from config import DB_PATH

logger = logging.getLogger(__name__)

# Ensure data directory exists
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Database setup
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Base = declarative_base()
Session = sessionmaker(bind=engine)


class FunctionOpportunity(Base):
    """
    A detected function opportunity from GitHub analysis.
    Represents a potential serverless function that users are asking for.
    """
    __tablename__ = "function_opportunities"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Basic info
    title = Column(String(500), nullable=False)
    slug = Column(String(200), unique=True, nullable=False)
    description = Column(Text)
    category = Column(String(100), nullable=False)

    # Demand scoring
    demand_score = Column(Float, default=0.0)
    priority_level = Column(String(20), default="low")  # hot, high, medium, low

    # Evidence metrics
    github_stars_total = Column(Integer, default=0)
    github_issues_count = Column(Integer, default=0)
    github_discussions_count = Column(Integer, default=0)
    api_request_mentions = Column(Integer, default=0)
    friction_mentions = Column(Integer, default=0)

    # Technical details
    gpu_intensive = Column(Boolean, default=True)
    estimated_compute_type = Column(String(50))  # gpu_heavy, gpu_medium, cpu_only
    typical_frameworks = Column(JSON, default=list)
    typical_use_cases = Column(JSON, default=list)

    # Evidence links
    source_repos = Column(JSON, default=list)  # List of {repo, stars, url}
    source_issues = Column(JSON, default=list)  # List of {title, url, repo}
    source_discussions = Column(JSON, default=list)  # List of {title, url}

    # Sample quotes/requests from GitHub
    sample_requests = Column(JSON, default=list)  # List of actual user requests

    # Keywords and tags
    keywords = Column(JSON, default=list)
    tags = Column(JSON, default=list)

    # Functory status
    exists_on_functory = Column(Boolean, default=False)
    functory_function_ids = Column(JSON, default=list)
    functory_gap_analysis = Column(Text)

    # Metadata
    first_detected_at = Column(DateTime, default=datetime.utcnow)
    last_updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_scanned_at = Column(DateTime)
    scan_count = Column(Integer, default=1)

    __table_args__ = (
        Index('idx_category', 'category'),
        Index('idx_demand_score', 'demand_score'),
        Index('idx_priority_level', 'priority_level'),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "slug": self.slug,
            "description": self.description,
            "category": self.category,
            "demand_score": self.demand_score,
            "priority_level": self.priority_level,
            "github_stars_total": self.github_stars_total,
            "github_issues_count": self.github_issues_count,
            "github_discussions_count": self.github_discussions_count,
            "api_request_mentions": self.api_request_mentions,
            "friction_mentions": self.friction_mentions,
            "gpu_intensive": self.gpu_intensive,
            "estimated_compute_type": self.estimated_compute_type,
            "typical_frameworks": self.typical_frameworks or [],
            "typical_use_cases": self.typical_use_cases or [],
            "source_repos": self.source_repos or [],
            "source_issues": self.source_issues or [],
            "source_discussions": self.source_discussions or [],
            "sample_requests": self.sample_requests or [],
            "keywords": self.keywords or [],
            "tags": self.tags or [],
            "exists_on_functory": self.exists_on_functory,
            "functory_function_ids": self.functory_function_ids or [],
            "functory_gap_analysis": self.functory_gap_analysis,
            "first_detected_at": self.first_detected_at.isoformat() if self.first_detected_at else None,
            "last_updated_at": self.last_updated_at.isoformat() if self.last_updated_at else None,
            "last_scanned_at": self.last_scanned_at.isoformat() if self.last_scanned_at else None,
            "scan_count": self.scan_count,
        }


class GitHubEvidence(Base):
    """
    Individual evidence items from GitHub (repos, issues, discussions).
    """
    __tablename__ = "github_evidence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    opportunity_id = Column(Integer, ForeignKey("function_opportunities.id"), nullable=False)

    # Evidence type
    evidence_type = Column(String(50), nullable=False)  # repo, issue, discussion, comment

    # GitHub data
    github_id = Column(String(100))
    github_url = Column(String(500), nullable=False)
    title = Column(String(500))
    body = Column(Text)
    author = Column(String(100))

    # Repo specific
    repo_full_name = Column(String(200))
    repo_stars = Column(Integer)
    repo_language = Column(String(50))

    # Issue/Discussion specific
    state = Column(String(20))  # open, closed
    comments_count = Column(Integer, default=0)
    reactions_count = Column(Integer, default=0)

    # Relevance scoring
    relevance_score = Column(Float, default=0.0)
    demand_keywords_found = Column(JSON, default=list)
    friction_keywords_found = Column(JSON, default=list)

    # Metadata
    github_created_at = Column(DateTime)
    github_updated_at = Column(DateTime)
    scraped_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_opportunity_id', 'opportunity_id'),
        Index('idx_evidence_type', 'evidence_type'),
        Index('idx_repo_stars', 'repo_stars'),
    )


class ScanLog(Base):
    """
    Log of scan executions for tracking and debugging.
    """
    __tablename__ = "scan_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scan_type = Column(String(50), nullable=False)  # full, incremental, category
    query_name = Column(String(100))
    query_string = Column(Text)

    # Results
    items_found = Column(Integer, default=0)
    opportunities_created = Column(Integer, default=0)
    opportunities_updated = Column(Integer, default=0)
    evidence_added = Column(Integer, default=0)

    # Status
    success = Column(Boolean, default=True)
    error_message = Column(Text)
    duration_seconds = Column(Float)

    # Timestamp
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)


class DemandTrend(Base):
    """
    Historical tracking of demand trends for each opportunity.
    """
    __tablename__ = "demand_trends"

    id = Column(Integer, primary_key=True, autoincrement=True)
    opportunity_id = Column(Integer, ForeignKey("function_opportunities.id"), nullable=False)

    # Snapshot data
    date = Column(DateTime, default=datetime.utcnow)
    demand_score = Column(Float)
    github_stars_total = Column(Integer)
    github_issues_count = Column(Integer)
    api_request_mentions = Column(Integer)

    __table_args__ = (
        Index('idx_trend_opportunity', 'opportunity_id'),
        Index('idx_trend_date', 'date'),
    )


class FunctionIdeaDatabase:
    """
    Database operations for Function Ideas Scanner.
    """

    def __init__(self):
        Base.metadata.create_all(engine)
        self._session = None

    @property
    def session(self):
        if self._session is None:
            self._session = Session()
        return self._session

    def close(self):
        if self._session:
            self._session.close()
            self._session = None

    # =========================================================================
    # OPPORTUNITIES CRUD
    # =========================================================================

    def get_opportunity_by_slug(self, slug: str) -> Optional[FunctionOpportunity]:
        return self.session.query(FunctionOpportunity).filter_by(slug=slug).first()

    def get_opportunity_by_id(self, opportunity_id: int) -> Optional[FunctionOpportunity]:
        return self.session.query(FunctionOpportunity).get(opportunity_id)

    def upsert_opportunity(self, data: Dict[str, Any]) -> FunctionOpportunity:
        """Insert or update an opportunity."""
        slug = data.get("slug")
        existing = self.get_opportunity_by_slug(slug)

        if existing:
            # Update existing
            for key, value in data.items():
                if hasattr(existing, key) and key not in ["id", "first_detected_at"]:
                    setattr(existing, key, value)
            existing.last_updated_at = datetime.utcnow()
            existing.scan_count = (existing.scan_count or 0) + 1
        else:
            # Create new
            existing = FunctionOpportunity(**data)
            self.session.add(existing)

        self.session.commit()
        return existing

    def get_opportunities(
        self,
        category: Optional[str] = None,
        priority_level: Optional[str] = None,
        min_score: Optional[float] = None,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "demand_score"
    ) -> List[FunctionOpportunity]:
        """Get opportunities with filters."""
        query = self.session.query(FunctionOpportunity)

        if category:
            query = query.filter(FunctionOpportunity.category == category)
        if priority_level:
            query = query.filter(FunctionOpportunity.priority_level == priority_level)
        if min_score is not None:
            query = query.filter(FunctionOpportunity.demand_score >= min_score)

        if order_by == "demand_score":
            query = query.order_by(FunctionOpportunity.demand_score.desc())
        elif order_by == "stars":
            query = query.order_by(FunctionOpportunity.github_stars_total.desc())
        elif order_by == "issues":
            query = query.order_by(FunctionOpportunity.github_issues_count.desc())
        elif order_by == "recent":
            query = query.order_by(FunctionOpportunity.last_updated_at.desc())

        return query.offset(offset).limit(limit).all()

    def get_top_opportunities(self, limit: int = 20) -> List[FunctionOpportunity]:
        """Get top opportunities by demand score."""
        return self.get_opportunities(order_by="demand_score", limit=limit)

    def get_hot_opportunities(self) -> List[FunctionOpportunity]:
        """Get all 'hot' priority opportunities."""
        return self.get_opportunities(priority_level="hot", limit=100)

    def search_opportunities(self, query: str, limit: int = 50) -> List[FunctionOpportunity]:
        """Search opportunities by title, description, or keywords."""
        like_pattern = f"%{query}%"
        return self.session.query(FunctionOpportunity).filter(
            (FunctionOpportunity.title.ilike(like_pattern)) |
            (FunctionOpportunity.description.ilike(like_pattern))
        ).order_by(FunctionOpportunity.demand_score.desc()).limit(limit).all()

    def get_categories_summary(self) -> List[Dict]:
        """Get summary statistics by category."""
        from sqlalchemy import func
        results = self.session.query(
            FunctionOpportunity.category,
            func.count(FunctionOpportunity.id).label("count"),
            func.avg(FunctionOpportunity.demand_score).label("avg_score"),
            func.max(FunctionOpportunity.demand_score).label("max_score"),
            func.sum(FunctionOpportunity.github_stars_total).label("total_stars")
        ).group_by(FunctionOpportunity.category).all()

        return [
            {
                "category": r.category,
                "count": r.count,
                "avg_score": round(r.avg_score or 0, 1),
                "max_score": round(r.max_score or 0, 1),
                "total_stars": r.total_stars or 0
            }
            for r in results
        ]

    # =========================================================================
    # EVIDENCE CRUD
    # =========================================================================

    def add_evidence(self, opportunity_id: int, evidence_data: Dict[str, Any]) -> GitHubEvidence:
        """Add evidence for an opportunity."""
        evidence = GitHubEvidence(opportunity_id=opportunity_id, **evidence_data)
        self.session.add(evidence)
        self.session.commit()
        return evidence

    def get_evidence_for_opportunity(
        self,
        opportunity_id: int,
        evidence_type: Optional[str] = None,
        limit: int = 50
    ) -> List[GitHubEvidence]:
        """Get evidence items for an opportunity."""
        query = self.session.query(GitHubEvidence).filter_by(opportunity_id=opportunity_id)
        if evidence_type:
            query = query.filter_by(evidence_type=evidence_type)
        return query.order_by(GitHubEvidence.relevance_score.desc()).limit(limit).all()

    def evidence_exists(self, github_url: str) -> bool:
        """Check if evidence already exists."""
        return self.session.query(GitHubEvidence).filter_by(github_url=github_url).first() is not None

    # =========================================================================
    # SCAN LOGS
    # =========================================================================

    def log_scan(
        self,
        scan_type: str,
        query_name: str = None,
        query_string: str = None,
        items_found: int = 0,
        opportunities_created: int = 0,
        opportunities_updated: int = 0,
        evidence_added: int = 0,
        success: bool = True,
        error: str = None,
        duration: float = None
    ):
        """Log a scan execution."""
        log = ScanLog(
            scan_type=scan_type,
            query_name=query_name,
            query_string=query_string,
            items_found=items_found,
            opportunities_created=opportunities_created,
            opportunities_updated=opportunities_updated,
            evidence_added=evidence_added,
            success=success,
            error_message=error,
            duration_seconds=duration,
            completed_at=datetime.utcnow() if success else None
        )
        self.session.add(log)
        self.session.commit()

    def get_recent_scans(self, limit: int = 20) -> List[ScanLog]:
        """Get recent scan logs."""
        return self.session.query(ScanLog).order_by(
            ScanLog.started_at.desc()
        ).limit(limit).all()

    # =========================================================================
    # TRENDS
    # =========================================================================

    def record_trend(self, opportunity_id: int):
        """Record current state as a trend point."""
        opp = self.get_opportunity_by_id(opportunity_id)
        if not opp:
            return

        trend = DemandTrend(
            opportunity_id=opportunity_id,
            demand_score=opp.demand_score,
            github_stars_total=opp.github_stars_total,
            github_issues_count=opp.github_issues_count,
            api_request_mentions=opp.api_request_mentions
        )
        self.session.add(trend)
        self.session.commit()

    def get_trends(self, opportunity_id: int, days: int = 30) -> List[DemandTrend]:
        """Get trend history for an opportunity."""
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self.session.query(DemandTrend).filter(
            DemandTrend.opportunity_id == opportunity_id,
            DemandTrend.date >= cutoff
        ).order_by(DemandTrend.date).all()

    # =========================================================================
    # RESET / CLEANUP
    # =========================================================================

    def clear_sample_requests(self) -> int:
        """Clear all sample_requests from opportunities (to remove fake data)."""
        count = self.session.query(FunctionOpportunity).update(
            {FunctionOpportunity.sample_requests: []},
            synchronize_session=False
        )
        self.session.commit()
        logger.info(f"Cleared sample_requests from {count} opportunities")
        return count

    def delete_all_opportunities(self) -> int:
        """Delete all opportunities and related data (full reset)."""
        # Delete trends
        self.session.query(DemandTrend).delete()
        # Delete evidence
        self.session.query(GitHubEvidence).delete()
        # Delete opportunities
        count = self.session.query(FunctionOpportunity).delete()
        self.session.commit()
        logger.info(f"Deleted {count} opportunities and all related data")
        return count

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def get_stats(self) -> Dict[str, Any]:
        """Get overall statistics."""
        from sqlalchemy import func

        total = self.session.query(func.count(FunctionOpportunity.id)).scalar() or 0
        hot = self.session.query(func.count(FunctionOpportunity.id)).filter(
            FunctionOpportunity.priority_level == "hot"
        ).scalar() or 0
        high = self.session.query(func.count(FunctionOpportunity.id)).filter(
            FunctionOpportunity.priority_level == "high"
        ).scalar() or 0

        evidence_count = self.session.query(func.count(GitHubEvidence.id)).scalar() or 0
        total_stars = self.session.query(func.sum(FunctionOpportunity.github_stars_total)).scalar() or 0

        last_scan = self.session.query(ScanLog).order_by(ScanLog.started_at.desc()).first()

        return {
            "total_opportunities": total,
            "hot_opportunities": hot,
            "high_priority": high,
            "total_evidence": evidence_count,
            "total_github_stars": total_stars,
            "last_scan": last_scan.started_at.isoformat() if last_scan else None,
            "categories": self.get_categories_summary()
        }


# Global instance
db = FunctionIdeaDatabase()
