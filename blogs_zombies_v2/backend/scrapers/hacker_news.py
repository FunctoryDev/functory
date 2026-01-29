"""
Hacker News scraper.
Fetches top stories from Hacker News.
"""

import logging
from datetime import datetime
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

HN_API_BASE = "https://hacker-news.firebaseio.com/v0"


class HackerNewsScraper(BaseScraper):
    """Scraper for Hacker News top stories."""

    def __init__(self, config: dict = None):
        super().__init__(
            name="HackerNews",
            source_type="hacker_news",
            config=config or {},
            rate_limit_per_minute=60,
        )
        self.max_items = self.config.get("max_items", 30)
        self.min_score = self.config.get("min_score", 10)

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch top stories from Hacker News."""
        logger.info(f"{self.name}: Starting scrape (max {self.max_items} items)")

        # Get top story IDs
        top_ids = await self._fetch(f"{HN_API_BASE}/topstories.json")
        if not top_ids:
            logger.error(f"{self.name}: Failed to fetch top stories")
            return []

        # Limit to max items
        story_ids = top_ids[: self.max_items * 2]  # Fetch more in case some are filtered

        events = []
        for story_id in story_ids:
            if len(events) >= self.max_items:
                break

            event = await self._fetch_story(story_id)
            if event:
                events.append(event)

        logger.info(f"{self.name}: Scraped {len(events)} stories")
        return events

    async def _fetch_story(self, story_id: int) -> Optional[ScrapedEventData]:
        """Fetch a single story by ID."""
        data = await self._fetch(f"{HN_API_BASE}/item/{story_id}.json")
        if not data:
            return None

        # Skip if below minimum score
        score = data.get("score", 0)
        if score < self.min_score:
            return None

        # Skip if it's not a story (could be comment, poll, etc.)
        if data.get("type") != "story":
            return None

        # Extract data
        title = data.get("title", "")
        if not title:
            return None

        return ScrapedEventData(
            source_type=self.source_type,
            external_id=str(story_id),
            title=title,
            summary=data.get("text"),  # Only for "Ask HN" type posts
            external_url=data.get("url"),
            author=data.get("by"),
            source_score=float(score),
            tags=self._extract_tags(title),
            extra_data={
                "descendants": data.get("descendants", 0),  # Comment count
                "hn_url": f"https://news.ycombinator.com/item?id={story_id}",
            },
            event_date=datetime.fromtimestamp(data.get("time", 0)) if data.get("time") else None,
        )

    def _extract_tags(self, title: str) -> List[str]:
        """Extract tags from title based on common patterns."""
        tags = []
        title_lower = title.lower()

        # Common tech tags
        tag_keywords = {
            "python": ["python", "django", "flask", "fastapi"],
            "javascript": ["javascript", "js", "node", "react", "vue", "angular"],
            "ai": ["ai", "ml", "machine learning", "gpt", "llm", "claude", "openai"],
            "rust": ["rust", "cargo"],
            "go": ["golang", "go "],
            "database": ["sql", "postgres", "mysql", "mongodb", "redis"],
            "devops": ["docker", "kubernetes", "k8s", "aws", "gcp", "azure"],
            "startup": ["startup", "vc", "funding", "yc", "y combinator"],
            "security": ["security", "hack", "vulnerability", "cve"],
            "open-source": ["open source", "open-source", "github", "gitlab"],
        }

        for tag, keywords in tag_keywords.items():
            if any(kw in title_lower for kw in keywords):
                tags.append(tag)

        # Special patterns
        if title.startswith("Show HN:"):
            tags.append("show-hn")
        if title.startswith("Ask HN:"):
            tags.append("ask-hn")
        if title.startswith("Tell HN:"):
            tags.append("tell-hn")

        return tags
