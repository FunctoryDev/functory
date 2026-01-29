"""
Main Pipeline.
Orchestrates the full article generation workflow:
SCRAPING → CLASSIFICATION → GENERATION → VALIDATION → PUBLICATION
"""

import asyncio
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional

import yaml
from sqlalchemy.orm import Session

from .models import (
    SessionLocal, init_db,
    ScrapedEvent, Classification, GeneratedArticle, ArticleStatus,
    ArticleValidation, PublicationLog, APICallLog, ServiceType,
)
from .scrapers import ScraperManager
from .classifier import ClaudeClassifier
from .generator import ArticleGenerator
from .validator import ArticleValidator
from .publisher import ArticlePublisher

logger = logging.getLogger(__name__)


@dataclass
class PipelineStats:
    """Statistics from a pipeline run."""
    run_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None

    # Scraping
    events_scraped: int = 0
    events_by_source: Dict[str, int] = field(default_factory=dict)

    # Classification
    events_classified: int = 0
    events_relevant: int = 0

    # Generation
    articles_generated: int = 0
    generation_cost_usd: float = 0

    # Validation
    articles_validated: int = 0
    articles_passed: int = 0

    # Publication
    articles_published: int = 0
    articles_scheduled: int = 0

    # Errors
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "events_scraped": self.events_scraped,
            "events_by_source": self.events_by_source,
            "events_classified": self.events_classified,
            "events_relevant": self.events_relevant,
            "articles_generated": self.articles_generated,
            "generation_cost_usd": self.generation_cost_usd,
            "articles_validated": self.articles_validated,
            "articles_passed": self.articles_passed,
            "articles_published": self.articles_published,
            "articles_scheduled": self.articles_scheduled,
            "errors": self.errors,
        }


class ZombieBlogPipeline:
    """
    Main orchestration pipeline for blogs-zombies-v2.
    Coordinates all stages of content generation.
    """

    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)
        self._db_session: Optional[Session] = None

        # Lazy-loaded components
        self._scraper_manager: Optional[ScraperManager] = None
        self._classifier: Optional[ClaudeClassifier] = None
        self._generator: Optional[ArticleGenerator] = None
        self._validator: Optional[ArticleValidator] = None
        self._publisher: Optional[ArticlePublisher] = None

    def _load_config(self, config_path: str = None) -> dict:
        """Load pipeline configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config not found: {config_path}")
            return {}

    @property
    def db_session(self) -> Session:
        """Get database session."""
        if self._db_session is None:
            init_db()
            self._db_session = SessionLocal()
        return self._db_session

    @property
    def scraper_manager(self) -> ScraperManager:
        """Get scraper manager."""
        if self._scraper_manager is None:
            self._scraper_manager = ScraperManager(db_session=self.db_session)
        return self._scraper_manager

    @property
    def classifier(self) -> ClaudeClassifier:
        """Get classifier."""
        if self._classifier is None:
            self._classifier = ClaudeClassifier()
        return self._classifier

    @property
    def generator(self) -> ArticleGenerator:
        """Get generator."""
        if self._generator is None:
            self._generator = ArticleGenerator()
        return self._generator

    @property
    def validator(self) -> ArticleValidator:
        """Get validator."""
        if self._validator is None:
            self._validator = ArticleValidator()
        return self._validator

    @property
    def publisher(self) -> ArticlePublisher:
        """Get publisher."""
        if self._publisher is None:
            self._publisher = ArticlePublisher(db_session=self.db_session)
        return self._publisher

    async def run_full_pipeline(
        self,
        max_articles: int = 5,
        auto_publish: bool = False,
    ) -> PipelineStats:
        """
        Run the complete pipeline.

        Args:
            max_articles: Maximum articles to generate per run
            auto_publish: If True, automatically publish validated articles

        Returns:
            PipelineStats with run statistics
        """
        run_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        stats = PipelineStats(
            run_id=run_id,
            started_at=datetime.utcnow(),
        )

        logger.info(f"Starting pipeline run {run_id}")

        try:
            # Stage 1: Scraping
            await self._run_scraping(stats)

            # Stage 2: Classification
            await self._run_classification(stats)

            # Stage 3: Generation
            await self._run_generation(stats, max_articles)

            # Stage 4: Validation
            await self._run_validation(stats)

            # Stage 5: Publication (if enabled)
            if auto_publish:
                await self._run_publication(stats)

        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            stats.errors.append(str(e))

        stats.completed_at = datetime.utcnow()
        logger.info(f"Pipeline run {run_id} completed: {stats.to_dict()}")

        return stats

    async def _run_scraping(self, stats: PipelineStats):
        """Run scraping stage."""
        logger.info("Stage 1: Scraping")

        scraping_config = self.config.get("scraping", {})
        if not scraping_config.get("enabled", True):
            logger.info("Scraping disabled, skipping")
            return

        try:
            results = await self.scraper_manager.scrape_all(save_to_db=True)
            stats.events_by_source = {k: len(v) for k, v in results.items()}
            stats.events_scraped = sum(len(v) for v in results.values())
            logger.info(f"Scraped {stats.events_scraped} events")
        except Exception as e:
            logger.error(f"Scraping error: {e}")
            stats.errors.append(f"Scraping: {e}")

    async def _run_classification(self, stats: PipelineStats):
        """Run classification stage."""
        logger.info("Stage 2: Classification")

        classification_config = self.config.get("classification", {})
        if not classification_config.get("enabled", True):
            logger.info("Classification disabled, skipping")
            return

        # Get unclassified events
        unclassified = self.db_session.query(ScrapedEvent).filter(
            ScrapedEvent.classified == False
        ).limit(classification_config.get("batch_size", 20)).all()

        logger.info(f"Classifying {len(unclassified)} events")

        for event in unclassified:
            try:
                result = self.classifier.classify_event(
                    event_id=event.id,
                    title=event.title,
                    summary=event.summary,
                    source_type=event.source.source_type.value if event.source else "unknown",
                    tags=event.tags or [],
                    extra_data=event.extra_data,
                )

                if result:
                    # Save classification
                    classification = Classification(
                        event_id=event.id,
                        blog_domain=result.blog_domain,
                        article_format=result.article_format,
                        relevance_score=result.relevance_score,
                        urgency_score=result.urgency_score,
                        suggested_angle=result.suggested_angle,
                        suggested_title=result.suggested_title,
                        keywords=result.keywords,
                        reasoning=result.reasoning,
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        cost_usd=result.cost_usd,
                    )
                    self.db_session.add(classification)
                    event.classified = True
                    stats.events_classified += 1

                    if self.classifier.is_relevant(result):
                        stats.events_relevant += 1

                    # Log API call
                    self._log_api_call(
                        service=ServiceType.CLAUDE_HAIKU,
                        context="classification",
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        cost_usd=result.cost_usd,
                    )

            except Exception as e:
                logger.error(f"Classification error for event {event.id}: {e}")
                stats.errors.append(f"Classification {event.id}: {e}")

        self.db_session.commit()
        logger.info(f"Classified {stats.events_classified} events, {stats.events_relevant} relevant")

    async def _run_generation(self, stats: PipelineStats, max_articles: int):
        """Run generation stage."""
        logger.info("Stage 3: Generation")

        generation_config = self.config.get("generation", {})
        if not generation_config.get("enabled", True):
            logger.info("Generation disabled, skipping")
            return

        # Get relevant classifications without articles
        min_relevance = self.config.get("classification", {}).get("min_relevance_score", 0.4)

        classifications = self.db_session.query(Classification).filter(
            Classification.relevance_score >= min_relevance,
            Classification.approved == False,
            Classification.rejected == False,
        ).outerjoin(GeneratedArticle).filter(
            GeneratedArticle.id == None
        ).order_by(
            Classification.urgency_score.desc(),
            Classification.relevance_score.desc(),
        ).limit(max_articles).all()

        logger.info(f"Generating articles for {len(classifications)} classifications")

        for classification in classifications:
            event = classification.event
            if not event:
                continue

            try:
                result = self.generator.generate_article(
                    classification_id=classification.id,
                    blog_domain=classification.blog_domain,
                    article_format=classification.article_format,
                    event_title=event.title,
                    event_summary=event.summary or "",
                    suggested_angle=classification.suggested_angle,
                    suggested_title=classification.suggested_title,
                    keywords=classification.keywords or [],
                    event_url=event.external_url,
                    extra_data=event.extra_data,
                )

                if result:
                    # Save article
                    article = GeneratedArticle(
                        classification_id=classification.id,
                        blog_domain=result.blog_domain,
                        slug=result.slug,
                        article_format=result.article_format,
                        title=result.title,
                        content_md=result.content_md,
                        content_html=result.content_html,
                        outline=result.outline,
                        meta_title=result.meta_title,
                        meta_description=result.meta_description,
                        keywords=result.keywords,
                        category=result.category,
                        tags=result.tags,
                        faq=result.faq,
                        word_count=result.word_count,
                        reading_time_minutes=result.reading_time_minutes,
                        outline_tokens=result.outline_tokens,
                        content_input_tokens=result.content_input_tokens,
                        content_output_tokens=result.content_output_tokens,
                        total_cost_usd=result.total_cost_usd,
                        generation_time_seconds=result.generation_time_seconds,
                        status=ArticleStatus.DRAFT,
                    )
                    self.db_session.add(article)
                    stats.articles_generated += 1
                    stats.generation_cost_usd += result.total_cost_usd

                    # Log API call
                    self._log_api_call(
                        service=ServiceType.CLAUDE_SONNET,
                        context="generation",
                        input_tokens=result.content_input_tokens,
                        output_tokens=result.content_output_tokens,
                        cost_usd=result.total_cost_usd,
                    )

            except Exception as e:
                logger.error(f"Generation error for classification {classification.id}: {e}")
                stats.errors.append(f"Generation {classification.id}: {e}")

        self.db_session.commit()
        logger.info(f"Generated {stats.articles_generated} articles (${stats.generation_cost_usd:.2f})")

    async def _run_validation(self, stats: PipelineStats):
        """Run validation stage."""
        logger.info("Stage 4: Validation")

        validation_config = self.config.get("validation", {})
        if not validation_config.get("enabled", True):
            logger.info("Validation disabled, skipping")
            return

        # Get draft articles needing validation
        drafts = self.db_session.query(GeneratedArticle).filter(
            GeneratedArticle.status == ArticleStatus.DRAFT
        ).all()

        logger.info(f"Validating {len(drafts)} articles")

        for article in drafts:
            try:
                article.status = ArticleStatus.VALIDATING
                self.db_session.commit()

                report = self.validator.validate_article(
                    article_id=article.id,
                    title=article.title,
                    content_md=article.content_md,
                    content_html=article.content_html,
                    meta_title=article.meta_title,
                    meta_description=article.meta_description,
                    keywords=article.keywords or [],
                    faq=article.faq or [],
                    word_count=article.word_count,
                )

                # Save validation results
                for validation in report.validations:
                    av = ArticleValidation(
                        article_id=article.id,
                        validation_type=validation.validation_type,
                        passed=validation.passed,
                        score=validation.score,
                        issues=validation.issues,
                        suggestions=validation.suggestions,
                        details=validation.details,
                    )
                    self.db_session.add(av)

                # Update article status
                stats.articles_validated += 1
                if report.overall_passed:
                    article.status = ArticleStatus.VALIDATED
                    article.validated_at = datetime.utcnow()
                    stats.articles_passed += 1
                else:
                    article.status = ArticleStatus.FAILED

            except Exception as e:
                logger.error(f"Validation error for article {article.id}: {e}")
                stats.errors.append(f"Validation {article.id}: {e}")

        self.db_session.commit()
        logger.info(f"Validated {stats.articles_validated} articles, {stats.articles_passed} passed")

    async def _run_publication(self, stats: PipelineStats):
        """Run publication stage."""
        logger.info("Stage 5: Publication")

        publication_config = self.config.get("publication", {})
        if not publication_config.get("enabled", True):
            logger.info("Publication disabled, skipping")
            return

        # Get validated articles
        validated = self.db_session.query(GeneratedArticle).filter(
            GeneratedArticle.status == ArticleStatus.VALIDATED
        ).all()

        logger.info(f"Publishing {len(validated)} articles")

        for article in validated:
            try:
                result = self.publisher.publish_article(
                    article_id=article.id,
                    blog_domain=article.blog_domain,
                    slug=article.slug,
                )

                if result.success:
                    stats.articles_published += 1
                else:
                    logger.warning(f"Publication failed for {article.id}: {result.error}")

            except Exception as e:
                logger.error(f"Publication error for article {article.id}: {e}")
                stats.errors.append(f"Publication {article.id}: {e}")

        logger.info(f"Published {stats.articles_published} articles")

    def _log_api_call(
        self,
        service: ServiceType,
        context: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: float = 0,
    ):
        """Log an API call."""
        log = APICallLog(
            service=service,
            context=context,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
            success=1,
        )
        self.db_session.add(log)

    def close(self):
        """Close database session."""
        if self._db_session:
            self._db_session.close()
            self._db_session = None


async def run_pipeline(
    max_articles: int = 5,
    auto_publish: bool = False,
) -> PipelineStats:
    """Convenience function to run pipeline."""
    pipeline = ZombieBlogPipeline()
    try:
        return await pipeline.run_full_pipeline(
            max_articles=max_articles,
            auto_publish=auto_publish,
        )
    finally:
        pipeline.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    stats = asyncio.run(run_pipeline(max_articles=3, auto_publish=False))
    print(f"\nPipeline completed: {stats.to_dict()}")
