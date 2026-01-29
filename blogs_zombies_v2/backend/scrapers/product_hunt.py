"""
Product Hunt scraper.
Fetches trending products from Product Hunt.
"""

import logging
from datetime import datetime
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

# Product Hunt GraphQL API
PH_API_URL = "https://api.producthunt.com/v2/api/graphql"


class ProductHuntScraper(BaseScraper):
    """Scraper for Product Hunt products."""

    def __init__(self, config: dict = None, api_token: str = None):
        super().__init__(
            name="ProductHunt",
            source_type="product_hunt",
            config=config or {},
            rate_limit_per_minute=50,
        )
        self.api_token = api_token
        self.max_items = self.config.get("max_items", 20)
        self.categories = self.config.get("categories", [
            "developer-tools",
            "artificial-intelligence",
            "productivity",
        ])

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch trending products from Product Hunt."""
        logger.info(f"{self.name}: Starting scrape (max {self.max_items} items)")

        if not self.api_token:
            logger.warning(f"{self.name}: No API token configured, using public scraping")
            return await self._scrape_public()

        return await self._scrape_api()

    async def _scrape_api(self) -> List[ScrapedEventData]:
        """Scrape using Product Hunt GraphQL API."""
        query = """
        query {
            posts(first: %d, order: VOTES) {
                edges {
                    node {
                        id
                        name
                        tagline
                        description
                        url
                        votesCount
                        commentsCount
                        createdAt
                        website
                        topics {
                            edges {
                                node {
                                    name
                                    slug
                                }
                            }
                        }
                        makers {
                            name
                            username
                        }
                    }
                }
            }
        }
        """ % self.max_items

        import httpx

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    PH_API_URL,
                    json={"query": query},
                    headers={
                        "Authorization": f"Bearer {self.api_token}",
                        "Content-Type": "application/json",
                    },
                    timeout=30,
                )
                response.raise_for_status()
                data = response.json()
        except Exception as e:
            logger.error(f"{self.name}: API error: {e}")
            return []

        if "errors" in data:
            logger.error(f"{self.name}: GraphQL errors: {data['errors']}")
            return []

        events = []
        posts = data.get("data", {}).get("posts", {}).get("edges", [])

        for edge in posts:
            post = edge.get("node", {})
            event = self._parse_post(post)
            if event:
                events.append(event)

        logger.info(f"{self.name}: Scraped {len(events)} products")
        return events

    async def _scrape_public(self) -> List[ScrapedEventData]:
        """Fallback scraping without API token (limited)."""
        # Product Hunt doesn't have a public API, so we return empty
        # In production, you'd use a web scraping approach here
        logger.warning(f"{self.name}: Public scraping not implemented, need API token")
        return []

    def _parse_post(self, post: dict) -> Optional[ScrapedEventData]:
        """Parse a Product Hunt post into ScrapedEventData."""
        try:
            # Extract topics/tags
            topics = []
            for edge in post.get("topics", {}).get("edges", []):
                topic = edge.get("node", {})
                if topic.get("slug"):
                    topics.append(topic["slug"])

            # Filter by categories if configured
            if self.categories:
                if not any(cat in topics for cat in self.categories):
                    return None

            # Get maker name
            makers = post.get("makers", [])
            author = makers[0].get("name") if makers else None

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=f"ph_{post['id']}",
                title=f"{post['name']}: {post.get('tagline', '')}",
                summary=post.get("description", post.get("tagline", "")),
                external_url=post.get("website") or post.get("url"),
                author=author,
                source_score=float(post.get("votesCount", 0)),
                tags=["product-hunt"] + topics[:5],
                extra_data={
                    "ph_url": post.get("url"),
                    "votes": post.get("votesCount", 0),
                    "comments": post.get("commentsCount", 0),
                    "topics": topics,
                    "makers": [m.get("username") for m in makers],
                },
                event_date=datetime.fromisoformat(post["createdAt"].replace("Z", "+00:00")) if post.get("createdAt") else None,
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing post: {e}")
            return None
