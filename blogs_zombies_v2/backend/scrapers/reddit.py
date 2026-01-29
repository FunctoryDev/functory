"""
Reddit scraper.
Fetches popular posts from configured subreddits.
"""

import logging
from datetime import datetime
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

REDDIT_BASE_URL = "https://www.reddit.com"


class RedditScraper(BaseScraper):
    """Scraper for Reddit posts."""

    def __init__(
        self,
        config: dict = None,
        client_id: str = None,
        client_secret: str = None,
    ):
        super().__init__(
            name="Reddit",
            source_type="reddit",
            config=config or {},
            rate_limit_per_minute=30,
        )
        self.client_id = client_id
        self.client_secret = client_secret
        self.subreddits = self.config.get("subreddits", [
            "Python",
            "django",
            "FastAPI",
            "MachineLearning",
            "LocalLLaMA",
            "SaaS",
            "startups",
            "indiehackers",
        ])
        self.max_posts_per_sub = self.config.get("max_posts_per_sub", 10)
        self.min_score = self.config.get("min_score", 50)

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch popular posts from all configured subreddits."""
        logger.info(f"{self.name}: Scraping {len(self.subreddits)} subreddits")

        events = []
        for subreddit in self.subreddits:
            sub_events = await self._scrape_subreddit(subreddit)
            events.extend(sub_events)

        logger.info(f"{self.name}: Scraped {len(events)} posts total")
        return events

    async def _scrape_subreddit(self, subreddit: str) -> List[ScrapedEventData]:
        """Fetch hot posts from a subreddit using JSON API."""
        # Use Reddit's public JSON API (no auth required)
        url = f"{REDDIT_BASE_URL}/r/{subreddit}/hot.json"

        data = await self._fetch(
            url,
            headers={"User-Agent": "blogs-zombies-scraper/1.0"},
            params={"limit": self.max_posts_per_sub * 2},  # Fetch more to filter
        )

        if not data or "data" not in data:
            logger.warning(f"{self.name}: Failed to fetch r/{subreddit}")
            return []

        events = []
        for child in data["data"].get("children", []):
            post = child.get("data", {})
            event = self._parse_post(post, subreddit)
            if event and len(events) < self.max_posts_per_sub:
                events.append(event)

        return events

    def _parse_post(self, post: dict, subreddit: str) -> Optional[ScrapedEventData]:
        """Parse a Reddit post into ScrapedEventData."""
        try:
            # Skip stickied/pinned posts
            if post.get("stickied"):
                return None

            # Check minimum score
            score = post.get("score", 0)
            if score < self.min_score:
                return None

            # Skip non-content posts
            if post.get("is_video") and not post.get("media"):
                return None

            title = post.get("title", "")
            if not title:
                return None

            # Get selftext for self posts
            selftext = post.get("selftext", "")
            if selftext == "[removed]" or selftext == "[deleted]":
                selftext = ""

            # Build external URL
            if post.get("is_self"):
                external_url = f"https://reddit.com{post.get('permalink', '')}"
            else:
                external_url = post.get("url")

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=f"reddit_{post['id']}",
                title=title,
                summary=self._truncate(selftext, 500) if selftext else None,
                content=selftext if selftext else None,
                external_url=external_url,
                author=post.get("author"),
                source_score=float(score),
                tags=self._generate_tags(subreddit, post),
                extra_data={
                    "subreddit": subreddit,
                    "permalink": f"https://reddit.com{post.get('permalink', '')}",
                    "num_comments": post.get("num_comments", 0),
                    "upvote_ratio": post.get("upvote_ratio", 0),
                    "is_self": post.get("is_self", False),
                    "link_flair_text": post.get("link_flair_text"),
                    "domain": post.get("domain"),
                },
                event_date=datetime.fromtimestamp(post.get("created_utc", 0)) if post.get("created_utc") else None,
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing post: {e}")
            return None

    def _truncate(self, text: str, max_length: int) -> str:
        """Truncate text to max length."""
        if len(text) <= max_length:
            return text
        return text[:max_length].rsplit(" ", 1)[0] + "..."

    def _generate_tags(self, subreddit: str, post: dict) -> List[str]:
        """Generate tags for a post."""
        tags = ["reddit", subreddit.lower()]

        # Add flair if present
        flair = post.get("link_flair_text")
        if flair:
            tags.append(flair.lower().replace(" ", "-"))

        # Detect common topics from title
        title_lower = post.get("title", "").lower()
        topic_keywords = {
            "question": ["how to", "how do", "?", "help", "need help"],
            "tutorial": ["tutorial", "guide", "how i", "walkthrough"],
            "project": ["built", "made", "created", "launched", "released"],
            "discussion": ["what do you think", "opinions on", "thoughts on"],
            "news": ["announced", "releases", "new version", "update"],
        }

        for tag, keywords in topic_keywords.items():
            if any(kw in title_lower for kw in keywords):
                tags.append(tag)
                break

        return tags
