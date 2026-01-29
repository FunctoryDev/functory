"""
RSS Feed scraper.
Fetches articles from configured RSS feeds.
"""

import logging
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Optional
from email.utils import parsedate_to_datetime

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)


class RSSFeedScraper(BaseScraper):
    """Scraper for RSS feeds."""

    def __init__(self, config: dict = None):
        super().__init__(
            name="RSSFeeds",
            source_type="rss_feed",
            config=config or {},
            rate_limit_per_minute=60,
        )
        self.feeds = self.config.get("feeds", [
            {"url": "https://www.indiehackers.com/feed.xml", "name": "Indie Hackers"},
            {"url": "https://dev.to/feed/tag/python", "name": "Dev.to Python"},
        ])
        self.max_items_per_feed = self.config.get("max_items_per_feed", 10)

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch articles from all configured RSS feeds."""
        logger.info(f"{self.name}: Scraping {len(self.feeds)} feeds")

        events = []
        for feed_config in self.feeds:
            feed_events = await self._scrape_feed(feed_config)
            events.extend(feed_events)

        logger.info(f"{self.name}: Scraped {len(events)} articles total")
        return events

    async def _scrape_feed(self, feed_config: dict) -> List[ScrapedEventData]:
        """Fetch articles from a single RSS feed."""
        url = feed_config.get("url")
        name = feed_config.get("name", url)

        xml_content = await self._fetch_text(url)
        if not xml_content:
            logger.warning(f"{self.name}: Failed to fetch feed {name}")
            return []

        try:
            return self._parse_feed(xml_content, name, url)
        except Exception as e:
            logger.error(f"{self.name}: Error parsing feed {name}: {e}")
            return []

    def _parse_feed(self, xml_content: str, feed_name: str, feed_url: str) -> List[ScrapedEventData]:
        """Parse RSS/Atom feed XML."""
        events = []

        try:
            root = ET.fromstring(xml_content)
        except ET.ParseError as e:
            logger.error(f"{self.name}: XML parse error for {feed_name}: {e}")
            return []

        # Detect feed type and parse accordingly
        if root.tag == "rss" or root.tag.endswith("}rss"):
            events = self._parse_rss(root, feed_name, feed_url)
        elif "feed" in root.tag:
            events = self._parse_atom(root, feed_name, feed_url)
        else:
            logger.warning(f"{self.name}: Unknown feed format for {feed_name}")

        return events[:self.max_items_per_feed]

    def _parse_rss(self, root: ET.Element, feed_name: str, feed_url: str) -> List[ScrapedEventData]:
        """Parse RSS 2.0 feed."""
        events = []
        channel = root.find("channel")
        if channel is None:
            return events

        for item in channel.findall("item"):
            event = self._parse_rss_item(item, feed_name, feed_url)
            if event:
                events.append(event)

        return events

    def _parse_rss_item(self, item: ET.Element, feed_name: str, feed_url: str) -> Optional[ScrapedEventData]:
        """Parse a single RSS item."""
        try:
            title = self._get_text(item, "title")
            if not title:
                return None

            link = self._get_text(item, "link")
            description = self._get_text(item, "description")
            author = self._get_text(item, "author") or self._get_text(item, "dc:creator")
            pub_date = self._get_text(item, "pubDate")

            # Parse categories/tags
            tags = [feed_name.lower().replace(" ", "-")]
            for cat in item.findall("category"):
                if cat.text:
                    tags.append(cat.text.lower().replace(" ", "-"))

            # Generate external ID
            guid = self._get_text(item, "guid") or link or title
            external_id = f"rss_{hash(guid) % 10**10}"

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=external_id,
                title=title,
                summary=self._clean_html(description)[:500] if description else None,
                content=description,
                external_url=link,
                author=author,
                source_score=0,
                tags=tags[:10],
                extra_data={
                    "feed_name": feed_name,
                    "feed_url": feed_url,
                    "guid": guid,
                },
                event_date=self._parse_date(pub_date),
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing RSS item: {e}")
            return None

    def _parse_atom(self, root: ET.Element, feed_name: str, feed_url: str) -> List[ScrapedEventData]:
        """Parse Atom feed."""
        events = []

        # Handle namespace
        ns = {"atom": "http://www.w3.org/2005/Atom"}

        # Try with and without namespace
        entries = root.findall("atom:entry", ns) or root.findall("entry")

        for entry in entries:
            event = self._parse_atom_entry(entry, feed_name, feed_url, ns)
            if event:
                events.append(event)

        return events

    def _parse_atom_entry(
        self, entry: ET.Element, feed_name: str, feed_url: str, ns: dict
    ) -> Optional[ScrapedEventData]:
        """Parse a single Atom entry."""
        try:
            # Try with namespace first, then without
            title = self._get_text(entry, "atom:title", ns) or self._get_text(entry, "title")
            if not title:
                return None

            # Get link
            link = None
            for link_elem in entry.findall("atom:link", ns) + entry.findall("link"):
                if link_elem.get("rel") in (None, "alternate"):
                    link = link_elem.get("href")
                    break

            summary = self._get_text(entry, "atom:summary", ns) or self._get_text(entry, "summary")
            content = self._get_text(entry, "atom:content", ns) or self._get_text(entry, "content")
            author_elem = entry.find("atom:author/atom:name", ns) or entry.find("author/name")
            author = author_elem.text if author_elem is not None else None
            updated = self._get_text(entry, "atom:updated", ns) or self._get_text(entry, "updated")
            published = self._get_text(entry, "atom:published", ns) or self._get_text(entry, "published")

            # Tags from categories
            tags = [feed_name.lower().replace(" ", "-")]
            for cat in entry.findall("atom:category", ns) + entry.findall("category"):
                term = cat.get("term")
                if term:
                    tags.append(term.lower().replace(" ", "-"))

            # Generate external ID
            id_elem = self._get_text(entry, "atom:id", ns) or self._get_text(entry, "id") or link or title
            external_id = f"rss_{hash(id_elem) % 10**10}"

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=external_id,
                title=title,
                summary=self._clean_html(summary or content)[:500] if (summary or content) else None,
                content=content or summary,
                external_url=link,
                author=author,
                source_score=0,
                tags=tags[:10],
                extra_data={
                    "feed_name": feed_name,
                    "feed_url": feed_url,
                },
                event_date=self._parse_date(published or updated),
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing Atom entry: {e}")
            return None

    def _get_text(self, element: ET.Element, path: str, ns: dict = None) -> Optional[str]:
        """Get text content from element path."""
        if ns:
            elem = element.find(path, ns)
        else:
            elem = element.find(path)
        return elem.text.strip() if elem is not None and elem.text else None

    def _clean_html(self, html: str) -> str:
        """Remove HTML tags from string."""
        import re
        clean = re.sub(r"<[^>]+>", " ", html)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse various date formats."""
        if not date_str:
            return None

        try:
            # Try RFC 2822 format (common in RSS)
            return parsedate_to_datetime(date_str).replace(tzinfo=None)
        except (ValueError, TypeError):
            pass

        try:
            # Try ISO format (common in Atom)
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, TypeError):
            pass

        return None
