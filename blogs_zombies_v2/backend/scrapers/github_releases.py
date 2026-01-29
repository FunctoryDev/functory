"""
GitHub Releases scraper.
Fetches releases from watched repositories.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubReleasesScraper(BaseScraper):
    """Scraper for GitHub releases from watched repositories."""

    def __init__(self, config: dict = None, github_token: str = None):
        super().__init__(
            name="GitHubReleases",
            source_type="github_releases",
            config=config or {},
            rate_limit_per_minute=30,
        )
        self.github_token = github_token
        self.watched_repos = self.config.get("watched_repos", [
            "openai/openai-python",
            "anthropics/anthropic-sdk-python",
            "langchain-ai/langchain",
            "tiangolo/fastapi",
            "pola-rs/polars",
            "astral-sh/ruff",
            "astral-sh/uv",
        ])
        # Only get releases from the last 7 days
        self.max_age_days = self.config.get("max_age_days", 7)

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
        """Fetch recent releases from all watched repos."""
        logger.info(f"{self.name}: Checking releases for {len(self.watched_repos)} repos")

        events = []
        cutoff_date = datetime.utcnow() - timedelta(days=self.max_age_days)

        for repo in self.watched_repos:
            repo_events = await self._scrape_repo_releases(repo, cutoff_date)
            events.extend(repo_events)

        logger.info(f"{self.name}: Found {len(events)} recent releases")
        return events

    async def _scrape_repo_releases(
        self, repo: str, cutoff_date: datetime
    ) -> List[ScrapedEventData]:
        """Fetch releases for a single repository."""
        data = await self._fetch(
            f"{GITHUB_API_BASE}/repos/{repo}/releases",
            headers=self._get_headers(),
            params={"per_page": 5},  # Only check last 5 releases
        )

        if not data:
            logger.warning(f"{self.name}: Failed to fetch releases for {repo}")
            return []

        events = []
        for release in data:
            event = self._parse_release(release, repo, cutoff_date)
            if event:
                events.append(event)

        return events

    def _parse_release(
        self, release: dict, repo: str, cutoff_date: datetime
    ) -> Optional[ScrapedEventData]:
        """Parse a release into a ScrapedEventData."""
        try:
            # Parse published date
            published_at = release.get("published_at")
            if not published_at:
                return None

            release_date = datetime.fromisoformat(published_at.replace("Z", "+00:00"))

            # Skip if too old
            if release_date.replace(tzinfo=None) < cutoff_date:
                return None

            # Skip drafts and prereleases (optional)
            if release.get("draft"):
                return None

            tag_name = release.get("tag_name", "")
            name = release.get("name", tag_name)
            body = release.get("body", "")

            # Extract version number
            version = tag_name.lstrip("v")

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=f"gh_release_{release['id']}",
                title=f"{repo} {tag_name}: {name}" if name != tag_name else f"{repo} {tag_name} released",
                summary=self._truncate_body(body),
                content=body,
                external_url=release.get("html_url"),
                author=release.get("author", {}).get("login"),
                source_score=0,  # Releases don't have scores
                tags=self._generate_tags(repo, release),
                extra_data={
                    "repo": repo,
                    "tag_name": tag_name,
                    "version": version,
                    "prerelease": release.get("prerelease", False),
                    "assets_count": len(release.get("assets", [])),
                    "tarball_url": release.get("tarball_url"),
                    "zipball_url": release.get("zipball_url"),
                },
                event_date=release_date.replace(tzinfo=None),
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing release: {e}")
            return None

    def _truncate_body(self, body: str, max_length: int = 500) -> str:
        """Truncate release body for summary."""
        if not body:
            return ""
        if len(body) <= max_length:
            return body
        return body[:max_length].rsplit(" ", 1)[0] + "..."

    def _generate_tags(self, repo: str, release: dict) -> List[str]:
        """Generate tags for a release."""
        tags = ["github", "release"]

        # Add repo-based tags
        repo_lower = repo.lower()
        if "openai" in repo_lower:
            tags.extend(["openai", "ai", "api"])
        elif "anthropic" in repo_lower:
            tags.extend(["anthropic", "claude", "ai", "api"])
        elif "langchain" in repo_lower:
            tags.extend(["langchain", "ai", "agents"])
        elif "fastapi" in repo_lower:
            tags.extend(["fastapi", "python", "api"])
        elif "polars" in repo_lower:
            tags.extend(["polars", "python", "data"])
        elif "ruff" in repo_lower:
            tags.extend(["ruff", "python", "linter"])
        elif "uv" in repo_lower:
            tags.extend(["uv", "python", "package-manager"])

        # Check if major/minor/patch release
        tag_name = release.get("tag_name", "")
        if "0.0." not in tag_name and ".0.0" in tag_name:
            tags.append("major-release")
        elif tag_name.endswith(".0"):
            tags.append("minor-release")

        return tags
