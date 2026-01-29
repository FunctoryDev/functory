"""
GitHub Trending scraper.
Fetches trending repositories from GitHub.
"""

import logging
import re
from datetime import datetime, timedelta
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubTrendingScraper(BaseScraper):
    """Scraper for GitHub trending repositories using search API."""

    def __init__(self, config: dict = None, github_token: str = None):
        super().__init__(
            name="GitHubTrending",
            source_type="github_trending",
            config=config or {},
            rate_limit_per_minute=30,
        )
        self.github_token = github_token
        self.languages = self.config.get("languages", ["python", "typescript", "go"])
        self.max_repos_per_language = self.config.get("max_repos_per_language", 10)

    def _get_headers(self) -> dict:
        """Get headers for GitHub API requests."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "blogs-zombies-scraper",
        }
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"
        return headers

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch trending repos for each configured language."""
        logger.info(f"{self.name}: Starting scrape for languages: {self.languages}")

        events = []
        for language in self.languages:
            lang_events = await self._scrape_language(language)
            events.extend(lang_events)

        logger.info(f"{self.name}: Scraped {len(events)} trending repos")
        return events

    async def _scrape_language(self, language: str) -> List[ScrapedEventData]:
        """Fetch trending repos for a specific language."""
        # Get repos created in the last 7 days with high stars
        date_threshold = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")

        params = {
            "q": f"language:{language} created:>{date_threshold}",
            "sort": "stars",
            "order": "desc",
            "per_page": self.max_repos_per_language,
        }

        data = await self._fetch(
            f"{GITHUB_API_BASE}/search/repositories",
            headers=self._get_headers(),
            params=params,
        )

        if not data or "items" not in data:
            logger.warning(f"{self.name}: No results for language {language}")
            return []

        events = []
        for repo in data["items"]:
            event = self._parse_repo(repo, language)
            if event:
                events.append(event)

        return events

    def _parse_repo(self, repo: dict, language: str) -> Optional[ScrapedEventData]:
        """Parse a repository into a ScrapedEventData."""
        try:
            full_name = repo.get("full_name", "")
            description = repo.get("description", "")

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=f"gh_trending_{repo['id']}",
                title=f"{full_name}: {description[:100]}" if description else full_name,
                summary=description,
                external_url=repo.get("html_url"),
                author=repo.get("owner", {}).get("login"),
                source_score=float(repo.get("stargazers_count", 0)),
                tags=[language, "github", "trending"] + self._extract_topics(repo),
                extra_data={
                    "full_name": full_name,
                    "stars": repo.get("stargazers_count", 0),
                    "forks": repo.get("forks_count", 0),
                    "watchers": repo.get("watchers_count", 0),
                    "language": repo.get("language"),
                    "topics": repo.get("topics", []),
                    "license": repo.get("license", {}).get("spdx_id") if repo.get("license") else None,
                    "open_issues": repo.get("open_issues_count", 0),
                },
                event_date=datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00")) if repo.get("created_at") else None,
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing repo: {e}")
            return None

    def _extract_topics(self, repo: dict) -> List[str]:
        """Extract relevant topics from repo."""
        topics = repo.get("topics", [])
        # Filter to keep only relevant topics
        relevant_topics = []
        for topic in topics[:5]:  # Limit to 5 topics
            if len(topic) > 2 and not topic.startswith("hacktoberfest"):
                relevant_topics.append(topic)
        return relevant_topics
