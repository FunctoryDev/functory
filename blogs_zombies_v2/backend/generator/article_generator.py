"""
Article Generator.
Uses Claude Sonnet to generate full articles from classified events.
Two-stage process: outline generation (Haiku) + content generation (Sonnet).
"""

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional

import yaml
import markdown
from anthropic import Anthropic

logger = logging.getLogger(__name__)


@dataclass
class GeneratedArticleData:
    """Generated article data."""
    classification_id: int
    blog_domain: str
    article_format: str

    # Content
    title: str
    slug: str
    content_md: str
    content_html: str
    outline: str

    # SEO
    meta_title: str
    meta_description: str
    keywords: List[str]
    category: str
    tags: List[str]

    # FAQ
    faq: List[Dict[str, str]]

    # Stats
    word_count: int
    reading_time_minutes: int

    # Cost tracking
    outline_tokens: int = 0
    content_input_tokens: int = 0
    content_output_tokens: int = 0
    total_cost_usd: float = 0
    generation_time_seconds: float = 0


class ArticleGenerator:
    """
    Generates articles using a two-stage process:
    1. Outline generation with Claude Haiku
    2. Full content generation with Claude Sonnet
    """

    # Pricing per 1M tokens
    HAIKU_INPUT_PRICE = 0.25
    HAIKU_OUTPUT_PRICE = 1.25
    SONNET_INPUT_PRICE = 3.0
    SONNET_OUTPUT_PRICE = 15.0

    def __init__(self, config_path: str = None, blogs_path: str = None):
        self.config = self._load_config(config_path)
        self.blogs = self._load_blogs(blogs_path)
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

        # Models
        self.outline_model = self.config.get("outline_model", "claude-3-haiku-20240307")
        self.content_model = self.config.get("content_model", "claude-sonnet-4-20250514")

        # Word count targets
        self.min_words = self.config.get("min_words", 800)
        self.target_words = self.config.get("target_words", 1200)
        self.max_words = self.config.get("max_words", 1500)

        # FAQ settings
        self.include_faq = self.config.get("include_faq", True)
        self.faq_count = self.config.get("faq_count", 3)

    def _load_config(self, config_path: str = None) -> dict:
        """Load generation configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                return config.get("generation", {})
        except FileNotFoundError:
            logger.warning(f"Config not found: {config_path}")
            return {}

    def _load_blogs(self, blogs_path: str = None) -> Dict[str, dict]:
        """Load blog configurations as dict keyed by domain."""
        if blogs_path is None:
            blogs_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "blogs.yaml"
            )

        try:
            with open(blogs_path, "r") as f:
                data = yaml.safe_load(f)
                return {blog["domain"]: blog for blog in data.get("blogs", [])}
        except FileNotFoundError:
            logger.error(f"Blogs config not found: {blogs_path}")
            return {}

    def generate_article(
        self,
        classification_id: int,
        blog_domain: str,
        article_format: str,
        event_title: str,
        event_summary: str,
        suggested_angle: str,
        suggested_title: str,
        keywords: List[str],
        event_url: Optional[str] = None,
        extra_data: Dict[str, Any] = None,
    ) -> Optional[GeneratedArticleData]:
        """
        Generate a full article from a classification.

        Args:
            classification_id: ID of the classification
            blog_domain: Target blog domain
            article_format: Article format to use
            event_title: Original event title
            event_summary: Event summary
            suggested_angle: Suggested angle from classifier
            suggested_title: Suggested title from classifier
            keywords: Keywords from classifier
            event_url: URL to original event
            extra_data: Additional event data

        Returns:
            GeneratedArticleData or None if generation fails
        """
        start_time = time.time()

        blog = self.blogs.get(blog_domain)
        if not blog:
            logger.error(f"Blog not found: {blog_domain}")
            return None

        # Stage 1: Generate outline
        outline, outline_tokens = self._generate_outline(
            blog=blog,
            article_format=article_format,
            event_title=event_title,
            event_summary=event_summary,
            suggested_angle=suggested_angle,
            suggested_title=suggested_title,
        )

        if not outline:
            logger.error("Outline generation failed")
            return None

        # Stage 2: Generate full content
        content_result = self._generate_content(
            blog=blog,
            article_format=article_format,
            outline=outline,
            event_title=event_title,
            event_summary=event_summary,
            suggested_angle=suggested_angle,
            suggested_title=suggested_title,
            keywords=keywords,
            event_url=event_url,
        )

        if not content_result:
            logger.error("Content generation failed")
            return None

        # Calculate total cost
        total_cost = self._calculate_total_cost(
            outline_tokens=outline_tokens,
            content_input=content_result["input_tokens"],
            content_output=content_result["output_tokens"],
        )

        generation_time = time.time() - start_time

        # Build article data
        content_md = content_result["content"]
        content_html = self._markdown_to_html(content_md)
        word_count = len(content_md.split())
        reading_time = max(1, word_count // 200)

        return GeneratedArticleData(
            classification_id=classification_id,
            blog_domain=blog_domain,
            article_format=article_format,
            title=content_result.get("title", suggested_title),
            slug=self._generate_slug(content_result.get("title", suggested_title)),
            content_md=content_md,
            content_html=content_html,
            outline=outline,
            meta_title=content_result.get("meta_title", "")[:60],
            meta_description=content_result.get("meta_description", "")[:160],
            keywords=keywords,
            category=self._get_category(blog, article_format),
            tags=content_result.get("tags", keywords[:5]),
            faq=content_result.get("faq", []),
            word_count=word_count,
            reading_time_minutes=reading_time,
            outline_tokens=outline_tokens,
            content_input_tokens=content_result["input_tokens"],
            content_output_tokens=content_result["output_tokens"],
            total_cost_usd=total_cost,
            generation_time_seconds=generation_time,
        )

    def _generate_outline(
        self,
        blog: dict,
        article_format: str,
        event_title: str,
        event_summary: str,
        suggested_angle: str,
        suggested_title: str,
    ) -> tuple[Optional[str], int]:
        """Generate article outline using Haiku."""
        system_prompt = f"""You are creating an outline for a blog article.

## Blog: {blog['title']} ({blog['domain']})
- Topic: {blog['topic']}
- Tone: {blog['tone']}
- Target Audience: {blog['target_audience']}

## Article Format: {article_format}

## Content Guidelines:
{chr(10).join('- ' + g for g in blog.get('content_guidelines', []))}

## CTA Standard:
{blog.get('cta_standard', 'Deploy on Functory')}

Create a detailed outline with:
1. Introduction hook
2. Main sections (3-5)
3. Code examples to include
4. FAQ questions (3)
5. Conclusion with Functory CTA

Output the outline in Markdown format."""

        user_prompt = f"""Create an outline for this article:

**Title**: {suggested_title}
**Based on**: {event_title}
**Angle**: {suggested_angle}

**Event Summary**:
{event_summary}

Create a detailed, structured outline."""

        try:
            response = self.client.messages.create(
                model=self.outline_model,
                max_tokens=1500,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            outline = response.content[0].text
            tokens = response.usage.input_tokens + response.usage.output_tokens
            return outline, tokens

        except Exception as e:
            logger.error(f"Outline generation error: {e}")
            return None, 0

    def _generate_content(
        self,
        blog: dict,
        article_format: str,
        outline: str,
        event_title: str,
        event_summary: str,
        suggested_angle: str,
        suggested_title: str,
        keywords: List[str],
        event_url: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Generate full article content using Sonnet."""
        system_prompt = f"""You are a technical writer for {blog['title']} ({blog['domain']}).

## Your Voice
- Topic: {blog['topic']}
- Tone: {blog['tone']}
- Target Audience: {blog['target_audience']}

## Content Guidelines:
{chr(10).join('- ' + g for g in blog.get('content_guidelines', []))}

## Requirements:
1. Write {self.target_words} words (min {self.min_words}, max {self.max_words})
2. Include working code examples with explanations
3. Use clear section headings (##, ###)
4. Include a Functory CTA: {blog.get('cta_standard', 'Deploy on Functory')}
5. Make it SEO-friendly with the provided keywords

## Output Format:
Return a JSON object with:
- title: string (final article title)
- content: string (full article in Markdown)
- meta_title: string (60 chars max)
- meta_description: string (160 chars max)
- tags: array of strings
- faq: array of {{question, answer}} objects (3 items)

Only return the JSON object."""

        user_prompt = f"""Write the full article based on this outline:

## Outline:
{outline}

## Context:
- Original event: {event_title}
- Event summary: {event_summary}
- Angle: {suggested_angle}
- Suggested title: {suggested_title}
- Keywords: {', '.join(keywords)}
{f'- Reference: {event_url}' if event_url else ''}

Write the complete article following the outline. Make it engaging, practical, and actionable."""

        try:
            response = self.client.messages.create(
                model=self.content_model,
                max_tokens=4000,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            content = response.content[0].text.strip()

            # Parse JSON response
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]

            result = json.loads(content)
            result["input_tokens"] = response.usage.input_tokens
            result["output_tokens"] = response.usage.output_tokens

            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse content response: {e}")
            return None
        except Exception as e:
            logger.error(f"Content generation error: {e}")
            return None

    def _markdown_to_html(self, md_content: str) -> str:
        """Convert Markdown to HTML."""
        return markdown.markdown(
            md_content,
            extensions=[
                "fenced_code",
                "codehilite",
                "tables",
                "toc",
            ],
        )

    def _generate_slug(self, title: str) -> str:
        """Generate URL slug from title."""
        slug = title.lower()
        slug = re.sub(r"[^a-z0-9\s-]", "", slug)
        slug = re.sub(r"\s+", "-", slug)
        slug = re.sub(r"-+", "-", slug)
        return slug[:100].strip("-")

    def _get_category(self, blog: dict, article_format: str) -> str:
        """Determine article category."""
        # Use article format as category
        return article_format.lower().replace(" ", "-")

    def _calculate_total_cost(
        self,
        outline_tokens: int,
        content_input: int,
        content_output: int,
    ) -> float:
        """Calculate total generation cost."""
        # Haiku outline (approximate split: 70% input, 30% output)
        haiku_input = int(outline_tokens * 0.7)
        haiku_output = int(outline_tokens * 0.3)
        haiku_cost = (
            (haiku_input / 1_000_000) * self.HAIKU_INPUT_PRICE +
            (haiku_output / 1_000_000) * self.HAIKU_OUTPUT_PRICE
        )

        # Sonnet content
        sonnet_cost = (
            (content_input / 1_000_000) * self.SONNET_INPUT_PRICE +
            (content_output / 1_000_000) * self.SONNET_OUTPUT_PRICE
        )

        return haiku_cost + sonnet_cost
