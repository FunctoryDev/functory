"""
Base scraper class with common functionality.
All scrapers inherit from this class.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class ScrapedEventData:
    """Data class for scraped events."""
    source_type: str
    external_id: str
    title: str
    summary: Optional[str] = None
    content: Optional[str] = None
    external_url: Optional[str] = None
    author: Optional[str] = None
    source_score: float = 0
    tags: List[str] = field(default_factory=list)
    extra_data: Dict[str, Any] = field(default_factory=dict)
    event_date: Optional[datetime] = None


class BaseScraper(ABC):
    """
    Base class for all scrapers.
    Provides common functionality like rate limiting and HTTP requests.
    """

    def __init__(
        self,
        name: str,
        source_type: str,
        config: Dict[str, Any] = None,
        rate_limit_per_minute: int = 30,
    ):
        self.name = name
        self.source_type = source_type
        self.config = config or {}
        self.rate_limit_per_minute = rate_limit_per_minute
        self._last_request_time = 0
        self._request_count = 0

    @abstractmethod
    async def scrape(self) -> List[ScrapedEventData]:
        """
        Scrape events from the source.
        Must be implemented by subclasses.
        """
        pass

    async def _rate_limit(self):
        """Apply rate limiting between requests."""
        now = datetime.utcnow().timestamp()
        time_since_last = now - self._last_request_time

        # Reset counter if more than 60 seconds passed
        if time_since_last > 60:
            self._request_count = 0

        # If at limit, wait
        if self._request_count >= self.rate_limit_per_minute:
            wait_time = 60 - time_since_last
            if wait_time > 0:
                logger.debug(f"{self.name}: Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                self._request_count = 0

        self._last_request_time = now
        self._request_count += 1

    async def _fetch(
        self,
        url: str,
        headers: Dict[str, str] = None,
        params: Dict[str, Any] = None,
        timeout: int = 30,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetch JSON data from URL with rate limiting.
        Returns None on error.
        """
        await self._rate_limit()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers=headers or {},
                    params=params,
                    timeout=timeout,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"{self.name}: HTTP error {e.response.status_code} for {url}")
            return None
        except httpx.RequestError as e:
            logger.error(f"{self.name}: Request error for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"{self.name}: Unexpected error for {url}: {e}")
            return None

    async def _fetch_text(
        self,
        url: str,
        headers: Dict[str, str] = None,
        timeout: int = 30,
    ) -> Optional[str]:
        """
        Fetch text/XML data from URL with rate limiting.
        Returns None on error.
        """
        await self._rate_limit()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers=headers or {},
                    timeout=timeout,
                )
                response.raise_for_status()
                return response.text
        except Exception as e:
            logger.error(f"{self.name}: Error fetching {url}: {e}")
            return None

    def _generate_external_id(self, *parts) -> str:
        """Generate a unique external ID from parts."""
        return "_".join(str(p) for p in parts)
