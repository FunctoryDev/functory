"""
Stack Overflow scraper.
Fetches popular questions by tag.
"""

import logging
from datetime import datetime
from typing import List, Optional

from .base import BaseScraper, ScrapedEventData

logger = logging.getLogger(__name__)

SO_API_BASE = "https://api.stackexchange.com/2.3"


class StackOverflowScraper(BaseScraper):
    """Scraper for Stack Overflow questions."""

    def __init__(self, config: dict = None):
        super().__init__(
            name="StackOverflow",
            source_type="stack_overflow",
            config=config or {},
            rate_limit_per_minute=30,
        )
        self.tags = self.config.get("tags", [
            "python",
            "django",
            "fastapi",
            "pandas",
            "openai",
            "langchain",
        ])
        self.max_questions = self.config.get("max_questions", 20)
        self.min_score = self.config.get("min_score", 5)

    async def scrape(self) -> List[ScrapedEventData]:
        """Fetch popular questions for configured tags."""
        logger.info(f"{self.name}: Scraping tags: {self.tags}")

        events = []
        questions_per_tag = max(5, self.max_questions // len(self.tags))

        for tag in self.tags:
            tag_events = await self._scrape_tag(tag, questions_per_tag)
            events.extend(tag_events)

        # Remove duplicates (questions can have multiple tags)
        seen_ids = set()
        unique_events = []
        for event in events:
            if event.external_id not in seen_ids:
                seen_ids.add(event.external_id)
                unique_events.append(event)

        logger.info(f"{self.name}: Scraped {len(unique_events)} unique questions")
        return unique_events[:self.max_questions]

    async def _scrape_tag(self, tag: str, limit: int) -> List[ScrapedEventData]:
        """Fetch questions for a specific tag."""
        params = {
            "order": "desc",
            "sort": "votes",
            "tagged": tag,
            "site": "stackoverflow",
            "filter": "withbody",  # Include question body
            "pagesize": limit,
        }

        data = await self._fetch(
            f"{SO_API_BASE}/questions",
            params=params,
        )

        if not data or "items" not in data:
            logger.warning(f"{self.name}: Failed to fetch questions for tag {tag}")
            return []

        events = []
        for item in data["items"]:
            event = self._parse_question(item, tag)
            if event:
                events.append(event)

        return events

    def _parse_question(self, question: dict, primary_tag: str) -> Optional[ScrapedEventData]:
        """Parse a Stack Overflow question into ScrapedEventData."""
        try:
            score = question.get("score", 0)
            if score < self.min_score:
                return None

            title = question.get("title", "")
            if not title:
                return None

            # Get body (HTML)
            body = question.get("body", "")
            # Convert to plain text summary (basic)
            summary = self._html_to_text(body)[:500] if body else None

            return ScrapedEventData(
                source_type=self.source_type,
                external_id=f"so_{question['question_id']}",
                title=title,
                summary=summary,
                content=body,
                external_url=question.get("link"),
                author=question.get("owner", {}).get("display_name"),
                source_score=float(score),
                tags=["stackoverflow", primary_tag] + question.get("tags", [])[:5],
                extra_data={
                    "question_id": question["question_id"],
                    "view_count": question.get("view_count", 0),
                    "answer_count": question.get("answer_count", 0),
                    "is_answered": question.get("is_answered", False),
                    "accepted_answer_id": question.get("accepted_answer_id"),
                    "all_tags": question.get("tags", []),
                },
                event_date=datetime.fromtimestamp(question.get("creation_date", 0)) if question.get("creation_date") else None,
            )
        except Exception as e:
            logger.error(f"{self.name}: Error parsing question: {e}")
            return None

    def _html_to_text(self, html: str) -> str:
        """Basic HTML to plain text conversion."""
        import re

        # Remove code blocks
        text = re.sub(r"<code>.*?</code>", "[code]", html, flags=re.DOTALL)
        text = re.sub(r"<pre>.*?</pre>", "[code block]", text, flags=re.DOTALL)

        # Remove tags
        text = re.sub(r"<[^>]+>", " ", text)

        # Decode HTML entities (basic)
        text = text.replace("&amp;", "&")
        text = text.replace("&lt;", "<")
        text = text.replace("&gt;", ">")
        text = text.replace("&quot;", '"')
        text = text.replace("&#39;", "'")
        text = text.replace("&nbsp;", " ")

        # Clean whitespace
        text = re.sub(r"\s+", " ", text).strip()

        return text
