"""
Article Publisher.
Publishes articles to the database (no WordPress).
Articles are served directly via the React frontend.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

import yaml
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


@dataclass
class PublishResult:
    """Result of publishing an article."""
    success: bool
    article_id: int
    blog_domain: str
    slug: str
    published_url: Optional[str] = None
    error: Optional[str] = None


class ArticlePublisher:
    """
    Publisher for articles.
    Instead of WordPress, articles are stored in the database
    and served via the React frontend.
    """

    def __init__(self, config_path: str = None, db_session: Session = None):
        self.config = self._load_config(config_path)
        self.db_session = db_session

        # Publication settings
        self.auto_publish = self.config.get("auto_publish", False)
        self.max_posts_per_day = self.config.get("max_posts_per_day", 2)
        self.max_posts_per_week = self.config.get("max_posts_per_week", 7)
        self.min_hours_between_posts = self.config.get("min_hours_between_posts", 4)
        self.preferred_hours = self.config.get("preferred_hours", [9, 14, 18])
        self.preferred_days = self.config.get("preferred_days", [0, 1, 2, 3, 4])

        # Base URL for published articles
        self.base_url = os.getenv("FRONTEND_URL", "http://localhost:5173")

    def _load_config(self, config_path: str = None) -> dict:
        """Load publication configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                return config.get("publication", {})
        except FileNotFoundError:
            return {}

    def publish_article(
        self,
        article_id: int,
        blog_domain: str,
        slug: str,
        schedule_time: Optional[datetime] = None,
    ) -> PublishResult:
        """
        Publish an article.

        If schedule_time is provided, schedule for later.
        Otherwise, publish immediately.

        Args:
            article_id: Database ID of the article
            blog_domain: Target blog domain
            slug: Article URL slug
            schedule_time: Optional scheduled publish time

        Returns:
            PublishResult with success status
        """
        from ..models import GeneratedArticle, ArticleStatus, PublicationLog, PublicationStatus

        if not self.db_session:
            return PublishResult(
                success=False,
                article_id=article_id,
                blog_domain=blog_domain,
                slug=slug,
                error="No database session"
            )

        try:
            # Get the article
            article = self.db_session.query(GeneratedArticle).filter(
                GeneratedArticle.id == article_id
            ).first()

            if not article:
                return PublishResult(
                    success=False,
                    article_id=article_id,
                    blog_domain=blog_domain,
                    slug=slug,
                    error="Article not found"
                )

            # Check schedule limits
            can_publish, reason = self._can_publish(blog_domain, schedule_time)
            if not can_publish:
                return PublishResult(
                    success=False,
                    article_id=article_id,
                    blog_domain=blog_domain,
                    slug=slug,
                    error=reason
                )

            # Build published URL
            published_url = f"{self.base_url}/blog/{blog_domain}/{slug}"

            # Create or update publication log
            pub_log = self.db_session.query(PublicationLog).filter(
                PublicationLog.article_id == article_id
            ).first()

            if not pub_log:
                pub_log = PublicationLog(
                    article_id=article_id,
                    blog_domain=blog_domain,
                )
                self.db_session.add(pub_log)

            if schedule_time:
                # Schedule for later
                pub_log.status = PublicationStatus.PENDING
                pub_log.scheduled_at = schedule_time
                article.status = ArticleStatus.SCHEDULED
            else:
                # Publish immediately
                pub_log.status = PublicationStatus.PUBLISHED
                pub_log.published_at = datetime.utcnow()
                pub_log.published_url = published_url
                article.status = ArticleStatus.PUBLISHED
                article.published_at = datetime.utcnow()

            self.db_session.commit()

            logger.info(f"Published article {article_id} to {blog_domain}/{slug}")

            return PublishResult(
                success=True,
                article_id=article_id,
                blog_domain=blog_domain,
                slug=slug,
                published_url=published_url,
            )

        except Exception as e:
            logger.error(f"Failed to publish article {article_id}: {e}")
            self.db_session.rollback()
            return PublishResult(
                success=False,
                article_id=article_id,
                blog_domain=blog_domain,
                slug=slug,
                error=str(e)
            )

    def _can_publish(
        self,
        blog_domain: str,
        schedule_time: Optional[datetime] = None,
    ) -> tuple[bool, Optional[str]]:
        """Check if we can publish to this blog."""
        from ..models import PublicationLog, PublicationStatus

        if not self.db_session:
            return True, None

        now = datetime.utcnow()
        publish_time = schedule_time or now

        # Get recent publications for this blog
        one_day_ago = now - timedelta(days=1)
        one_week_ago = now - timedelta(days=7)

        # Count posts in last 24 hours
        posts_today = self.db_session.query(PublicationLog).filter(
            PublicationLog.blog_domain == blog_domain,
            PublicationLog.status == PublicationStatus.PUBLISHED,
            PublicationLog.published_at >= one_day_ago,
        ).count()

        if posts_today >= self.max_posts_per_day:
            return False, f"Daily limit reached ({posts_today}/{self.max_posts_per_day})"

        # Count posts in last 7 days
        posts_week = self.db_session.query(PublicationLog).filter(
            PublicationLog.blog_domain == blog_domain,
            PublicationLog.status == PublicationStatus.PUBLISHED,
            PublicationLog.published_at >= one_week_ago,
        ).count()

        if posts_week >= self.max_posts_per_week:
            return False, f"Weekly limit reached ({posts_week}/{self.max_posts_per_week})"

        # Check minimum hours between posts
        last_post = self.db_session.query(PublicationLog).filter(
            PublicationLog.blog_domain == blog_domain,
            PublicationLog.status == PublicationStatus.PUBLISHED,
        ).order_by(PublicationLog.published_at.desc()).first()

        if last_post and last_post.published_at:
            hours_since = (now - last_post.published_at).total_seconds() / 3600
            if hours_since < self.min_hours_between_posts:
                return False, f"Too soon since last post ({hours_since:.1f}h < {self.min_hours_between_posts}h)"

        return True, None

    def get_next_publish_slot(self, blog_domain: str) -> Optional[datetime]:
        """Calculate the next available publish time slot."""
        from ..models import PublicationLog, PublicationStatus

        now = datetime.utcnow()

        # Check if we can publish now
        can_publish, _ = self._can_publish(blog_domain)
        if can_publish:
            # Find next preferred hour
            current_hour = now.hour
            for hour in self.preferred_hours:
                if hour > current_hour:
                    return now.replace(hour=hour, minute=0, second=0, microsecond=0)

        # If not today, check tomorrow
        tomorrow = now + timedelta(days=1)
        for day_offset in range(7):
            check_date = tomorrow + timedelta(days=day_offset)
            if check_date.weekday() in self.preferred_days:
                for hour in self.preferred_hours:
                    slot = check_date.replace(hour=hour, minute=0, second=0, microsecond=0)
                    if slot > now:
                        return slot

        # Fallback: next day at first preferred hour
        return tomorrow.replace(hour=self.preferred_hours[0], minute=0, second=0, microsecond=0)

    def unpublish_article(self, article_id: int) -> bool:
        """Unpublish an article (set back to draft)."""
        from ..models import GeneratedArticle, ArticleStatus, PublicationLog

        if not self.db_session:
            return False

        try:
            article = self.db_session.query(GeneratedArticle).filter(
                GeneratedArticle.id == article_id
            ).first()

            if article:
                article.status = ArticleStatus.DRAFT
                article.published_at = None

            # Delete publication log
            self.db_session.query(PublicationLog).filter(
                PublicationLog.article_id == article_id
            ).delete()

            self.db_session.commit()
            logger.info(f"Unpublished article {article_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to unpublish article {article_id}: {e}")
            self.db_session.rollback()
            return False

    def get_published_articles(
        self,
        blog_domain: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Get list of published articles."""
        from ..models import GeneratedArticle, ArticleStatus, PublicationLog

        if not self.db_session:
            return []

        query = self.db_session.query(
            GeneratedArticle,
            PublicationLog.published_url,
            PublicationLog.published_at.label("publish_date"),
        ).join(
            PublicationLog, GeneratedArticle.id == PublicationLog.article_id
        ).filter(
            GeneratedArticle.status == ArticleStatus.PUBLISHED
        )

        if blog_domain:
            query = query.filter(GeneratedArticle.blog_domain == blog_domain)

        query = query.order_by(PublicationLog.published_at.desc())
        query = query.offset(offset).limit(limit)

        results = []
        for article, url, pub_date in query.all():
            results.append({
                "id": article.id,
                "blog_domain": article.blog_domain,
                "title": article.title,
                "slug": article.slug,
                "meta_description": article.meta_description,
                "category": article.category,
                "tags": article.tags,
                "word_count": article.word_count,
                "reading_time": article.reading_time_minutes,
                "published_url": url,
                "published_at": pub_date.isoformat() if pub_date else None,
            })

        return results

    def get_scheduled_articles(
        self,
        blog_domain: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get list of scheduled articles."""
        from ..models import GeneratedArticle, ArticleStatus, PublicationLog, PublicationStatus

        if not self.db_session:
            return []

        query = self.db_session.query(
            GeneratedArticle,
            PublicationLog.scheduled_at,
        ).join(
            PublicationLog, GeneratedArticle.id == PublicationLog.article_id
        ).filter(
            PublicationLog.status == PublicationStatus.PENDING,
            PublicationLog.scheduled_at.isnot(None),
        )

        if blog_domain:
            query = query.filter(GeneratedArticle.blog_domain == blog_domain)

        query = query.order_by(PublicationLog.scheduled_at.asc())

        results = []
        for article, scheduled_at in query.all():
            results.append({
                "id": article.id,
                "blog_domain": article.blog_domain,
                "title": article.title,
                "slug": article.slug,
                "scheduled_at": scheduled_at.isoformat() if scheduled_at else None,
            })

        return results
