"""
Claude Classifier.
Uses Claude Haiku to classify scraped events and match them to blogs.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional

import yaml
from anthropic import Anthropic

logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    """Result of classifying an event."""
    event_id: int
    blog_domain: str
    article_format: str
    relevance_score: float
    urgency_score: int
    suggested_angle: str
    suggested_title: str
    keywords: List[str]
    reasoning: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0


class ClaudeClassifier:
    """
    Classifies scraped events using Claude Haiku.
    Determines which blog and format best fits each event.
    """

    # Pricing per 1M tokens (Claude Haiku)
    HAIKU_INPUT_PRICE = 0.25
    HAIKU_OUTPUT_PRICE = 1.25

    def __init__(self, config_path: str = None, blogs_path: str = None):
        self.config = self._load_config(config_path)
        self.blogs = self._load_blogs(blogs_path)
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = self.config.get("model", "claude-3-haiku-20240307")
        self.min_relevance = self.config.get("min_relevance_score", 0.4)
        self.batch_size = self.config.get("batch_size", 20)

    def _load_config(self, config_path: str = None) -> dict:
        """Load classification configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                return config.get("classification", {})
        except FileNotFoundError:
            logger.warning(f"Config not found: {config_path}")
            return {}

    def _load_blogs(self, blogs_path: str = None) -> List[dict]:
        """Load blog configurations."""
        if blogs_path is None:
            blogs_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "blogs.yaml"
            )

        try:
            with open(blogs_path, "r") as f:
                data = yaml.safe_load(f)
                return data.get("blogs", [])
        except FileNotFoundError:
            logger.error(f"Blogs config not found: {blogs_path}")
            return []

    def _build_system_prompt(self) -> str:
        """Build system prompt with blog information."""
        blogs_info = []
        for blog in self.blogs:
            if blog.get("status") != "active":
                continue

            formats = []
            for fmt in blog.get("article_formats", []):
                formats.append(f"  - {fmt['name']}: {fmt['description']}")

            blogs_info.append(f"""
### {blog['domain']}
- **Title**: {blog['title']}
- **Topic**: {blog['topic']}
- **Target Audience**: {blog['target_audience']}
- **Tone**: {blog['tone']}
- **Article Formats**:
{chr(10).join(formats)}
""")

        return f"""You are a content classifier for a network of tech blogs.
Your task is to analyze events (news, releases, posts) and determine:
1. Which blog is the best fit
2. Which article format to use
3. A suggested angle and title

## Available Blogs
{chr(10).join(blogs_info)}

## Classification Guidelines
- Choose the blog where the target audience would find this most valuable
- Select the article format that best matches the event type
- Score relevance 0-1 (0.4+ is publishable)
- Score urgency 1-10 (10 = time-sensitive, publish ASAP)
- Suggest a specific angle that ties to Functory (serverless functions)
- Generate an SEO-friendly title

## Response Format
Return a JSON object with these fields:
- blog_domain: string (e.g., "autopylab.com")
- article_format: string (e.g., "Bug of the Week")
- relevance_score: float (0-1)
- urgency_score: int (1-10)
- suggested_angle: string (2-3 sentences)
- suggested_title: string (60 chars max)
- keywords: array of strings (3-5 keywords)
- reasoning: string (why this classification)

Only return the JSON object, no other text."""

    def classify_event(
        self,
        event_id: int,
        title: str,
        summary: Optional[str],
        source_type: str,
        tags: List[str],
        extra_data: Dict[str, Any] = None,
    ) -> Optional[ClassificationResult]:
        """
        Classify a single event.

        Args:
            event_id: Database ID of the event
            title: Event title
            summary: Event summary/description
            source_type: Source of the event (e.g., "hacker_news")
            tags: List of tags
            extra_data: Additional metadata

        Returns:
            ClassificationResult or None if classification fails
        """
        if not self.blogs:
            logger.error("No blogs configured")
            return None

        # Build event context
        event_context = f"""
## Event to Classify

**Title**: {title}
**Source**: {source_type}
**Tags**: {', '.join(tags) if tags else 'none'}

**Summary**:
{summary or 'No summary available'}

**Additional Data**:
{json.dumps(extra_data or {}, indent=2)}
"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1000,
                system=self._build_system_prompt(),
                messages=[
                    {"role": "user", "content": event_context}
                ],
            )

            # Extract usage
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens
            cost = self._calculate_cost(input_tokens, output_tokens)

            # Parse response
            content = response.content[0].text.strip()

            # Handle potential markdown code blocks
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]

            result_data = json.loads(content)

            return ClassificationResult(
                event_id=event_id,
                blog_domain=result_data.get("blog_domain", ""),
                article_format=result_data.get("article_format", ""),
                relevance_score=float(result_data.get("relevance_score", 0)),
                urgency_score=int(result_data.get("urgency_score", 5)),
                suggested_angle=result_data.get("suggested_angle", ""),
                suggested_title=result_data.get("suggested_title", ""),
                keywords=result_data.get("keywords", []),
                reasoning=result_data.get("reasoning", ""),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost,
            )

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse classification response: {e}")
            return None
        except Exception as e:
            logger.error(f"Classification error for event {event_id}: {e}")
            return None

    def classify_batch(
        self,
        events: List[Dict[str, Any]],
    ) -> List[ClassificationResult]:
        """
        Classify a batch of events.

        Args:
            events: List of event dictionaries with keys:
                - id, title, summary, source_type, tags, extra_data

        Returns:
            List of ClassificationResult objects
        """
        results = []

        for event in events[:self.batch_size]:
            result = self.classify_event(
                event_id=event.get("id"),
                title=event.get("title", ""),
                summary=event.get("summary"),
                source_type=event.get("source_type", ""),
                tags=event.get("tags", []),
                extra_data=event.get("extra_data"),
            )

            if result:
                results.append(result)

        logger.info(f"Classified {len(results)}/{len(events)} events")
        return results

    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost for API call."""
        input_cost = (input_tokens / 1_000_000) * self.HAIKU_INPUT_PRICE
        output_cost = (output_tokens / 1_000_000) * self.HAIKU_OUTPUT_PRICE
        return input_cost + output_cost

    def is_relevant(self, classification: ClassificationResult) -> bool:
        """Check if classification meets minimum relevance threshold."""
        return classification.relevance_score >= self.min_relevance

    def get_blog_info(self, domain: str) -> Optional[dict]:
        """Get blog configuration by domain."""
        for blog in self.blogs:
            if blog.get("domain") == domain:
                return blog
        return None
