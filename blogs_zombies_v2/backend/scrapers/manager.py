"""
Scraper Manager.
Orchestrates all scrapers and handles parallel execution.
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

import yaml
from sqlalchemy.orm import Session

from .base import BaseScraper, ScrapedEventData
from .hacker_news import HackerNewsScraper
from .github_trending import GitHubTrendingScraper
from .github_releases import GitHubReleasesScraper
from .product_hunt import ProductHuntScraper
from .reddit import RedditScraper
from .stack_overflow import StackOverflowScraper
from .rss_feeds import RSSFeedScraper

logger = logging.getLogger(__name__)


class ScraperManager:
    """
    Orchestrates all scrapers and saves results to database.
    """

    def __init__(self, config_path: str = None, db_session: Session = None):
        self.config = self._load_config(config_path)
        self.db_session = db_session
        self.scrapers: Dict[str, BaseScraper] = {}
        self._init_scrapers()

    def _load_config(self, config_path: str = None) -> dict:
        """Load scraping configuration."""
        if config_path is None:
            # Default config path relative to this file
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                return config.get("scraping", {})
        except FileNotFoundError:
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return {"enabled": True, "sources": {}}

    def _init_scrapers(self):
        """Initialize all configured scrapers."""
        sources_config = self.config.get("sources", {})

        # Environment variables for API keys
        github_token = os.getenv("GITHUB_TOKEN")
        reddit_client_id = os.getenv("REDDIT_CLIENT_ID")
        reddit_client_secret = os.getenv("REDDIT_CLIENT_SECRET")
        product_hunt_token = os.getenv("PRODUCT_HUNT_TOKEN")

        # Hacker News
        hn_config = sources_config.get("hacker_news", {})
        if hn_config.get("enabled", True):
            self.scrapers["hacker_news"] = HackerNewsScraper(config=hn_config)

        # GitHub Trending
        gh_trending_config = sources_config.get("github_trending", {})
        if gh_trending_config.get("enabled", True):
            self.scrapers["github_trending"] = GitHubTrendingScraper(
                config=gh_trending_config,
                github_token=github_token,
            )

        # GitHub Releases
        gh_releases_config = sources_config.get("github_releases", {})
        if gh_releases_config.get("enabled", True):
            self.scrapers["github_releases"] = GitHubReleasesScraper(
                config=gh_releases_config,
                github_token=github_token,
            )

        # Product Hunt
        ph_config = sources_config.get("product_hunt", {})
        if ph_config.get("enabled", True):
            self.scrapers["product_hunt"] = ProductHuntScraper(
                config=ph_config,
                api_token=product_hunt_token,
            )

        # Reddit
        reddit_config = sources_config.get("reddit", {})
        if reddit_config.get("enabled", True):
            self.scrapers["reddit"] = RedditScraper(
                config=reddit_config,
                client_id=reddit_client_id,
                client_secret=reddit_client_secret,
            )

        # Stack Overflow
        so_config = sources_config.get("stack_overflow", {})
        if so_config.get("enabled", True):
            self.scrapers["stack_overflow"] = StackOverflowScraper(config=so_config)

        # RSS Feeds
        rss_config = sources_config.get("rss_feeds", {})
        if rss_config.get("enabled", True):
            self.scrapers["rss_feeds"] = RSSFeedScraper(config=rss_config)

        logger.info(f"Initialized {len(self.scrapers)} scrapers: {list(self.scrapers.keys())}")

    async def scrape_all(self, save_to_db: bool = True) -> Dict[str, List[ScrapedEventData]]:
        """
        Run all scrapers in parallel and collect results.

        Args:
            save_to_db: If True and db_session is available, save events to database

        Returns:
            Dictionary mapping source name to list of scraped events
        """
        if not self.config.get("enabled", True):
            logger.info("Scraping is disabled in config")
            return {}

        logger.info("Starting scrape cycle for all sources")
        start_time = datetime.utcnow()

        # Run all scrapers in parallel
        tasks = {
            name: scraper.scrape()
            for name, scraper in self.scrapers.items()
        }

        results = {}
        for name, task in tasks.items():
            try:
                events = await task
                results[name] = events
                logger.info(f"Scraper {name}: {len(events)} events")
            except Exception as e:
                logger.error(f"Scraper {name} failed: {e}")
                results[name] = []

        # Calculate totals
        total_events = sum(len(events) for events in results.values())
        elapsed = (datetime.utcnow() - start_time).total_seconds()
        logger.info(f"Scrape cycle completed: {total_events} events in {elapsed:.1f}s")

        # Save to database if requested
        if save_to_db and self.db_session:
            await self._save_events(results)

        return results

    async def scrape_source(self, source_name: str, save_to_db: bool = True) -> List[ScrapedEventData]:
        """
        Run a single scraper by name.

        Args:
            source_name: Name of the scraper (e.g., "hacker_news")
            save_to_db: If True and db_session is available, save events to database

        Returns:
            List of scraped events
        """
        if source_name not in self.scrapers:
            logger.error(f"Unknown scraper: {source_name}")
            return []

        scraper = self.scrapers[source_name]
        try:
            events = await scraper.scrape()
            logger.info(f"Scraper {source_name}: {len(events)} events")

            # Save to database if requested
            if save_to_db and self.db_session and events:
                await self._save_events({source_name: events})

            return events
        except Exception as e:
            logger.error(f"Scraper {source_name} failed: {e}")
            raise

    async def _save_events(self, results: Dict[str, List[ScrapedEventData]]):
        """Save scraped events to database."""
        from ..models import ScrapedEvent, EventSource, SourceType

        saved_count = 0
        skipped_count = 0

        for source_name, events in results.items():
            # Get or create event source
            source = self.db_session.query(EventSource).filter(
                EventSource.name == source_name
            ).first()

            if not source:
                source_type = getattr(SourceType, source_name.upper(), SourceType.RSS_FEED)
                source = EventSource(
                    name=source_name,
                    source_type=source_type,
                    enabled=True,
                )
                self.db_session.add(source)
                self.db_session.flush()

            for event_data in events:
                # Check if event already exists
                existing = self.db_session.query(ScrapedEvent).filter(
                    ScrapedEvent.source_id == source.id,
                    ScrapedEvent.external_id == event_data.external_id,
                ).first()

                if existing:
                    skipped_count += 1
                    continue

                # Create new event
                event = ScrapedEvent(
                    source_id=source.id,
                    external_id=event_data.external_id,
                    title=event_data.title,
                    summary=event_data.summary,
                    content=event_data.content,
                    external_url=event_data.external_url,
                    author=event_data.author,
                    source_score=event_data.source_score,
                    tags=event_data.tags,
                    extra_data=event_data.extra_data,
                    event_date=event_data.event_date,
                )
                self.db_session.add(event)
                saved_count += 1

            # Update source last_scraped_at
            source.last_scraped_at = datetime.utcnow()

        self.db_session.commit()
        logger.info(f"Saved {saved_count} new events, skipped {skipped_count} duplicates")

    def get_scraper_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all scrapers."""
        return {
            name: {
                "source_type": scraper.source_type,
                "enabled": True,
                "config": scraper.config,
            }
            for name, scraper in self.scrapers.items()
        }
