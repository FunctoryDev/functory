"""
Article Validator.
Validates generated articles for SEO, content quality, code, and structure.
"""

import logging
import os
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from html.parser import HTMLParser

import yaml
import httpx

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of a single validation check."""
    validation_type: str
    passed: bool
    score: Optional[float] = None  # 0-100 for scored checks
    issues: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ArticleValidationReport:
    """Complete validation report for an article."""
    article_id: int
    overall_passed: bool
    overall_score: float  # Average of all scores
    validations: List[ValidationResult] = field(default_factory=list)
    blocking_issues: List[str] = field(default_factory=list)


class ArticleValidator:
    """
    Validates articles before publication.
    Checks: content, SEO, structure, Functory CTA, links, code (optional).
    """

    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)
        self.min_seo_score = self.config.get("min_seo_score", 60)
        self.required_checks = self.config.get("required_checks", [
            "content", "seo", "structure", "functory_cta", "links"
        ])
        self.run_code_tests = self.config.get("run_code_tests", False)

    def _load_config(self, config_path: str = None) -> dict:
        """Load validation configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                return config.get("validation", {})
        except FileNotFoundError:
            return {}

    def validate_article(
        self,
        article_id: int,
        title: str,
        content_md: str,
        content_html: str,
        meta_title: str,
        meta_description: str,
        keywords: List[str],
        faq: List[Dict[str, str]],
        word_count: int,
    ) -> ArticleValidationReport:
        """
        Run all validation checks on an article.

        Returns:
            ArticleValidationReport with all validation results
        """
        validations = []
        blocking_issues = []

        # Content validation
        if "content" in self.required_checks:
            content_result = self._validate_content(
                title=title,
                content_md=content_md,
                word_count=word_count,
            )
            validations.append(content_result)
            if not content_result.passed:
                blocking_issues.extend(content_result.issues)

        # SEO validation
        if "seo" in self.required_checks:
            seo_result = self._validate_seo(
                title=title,
                meta_title=meta_title,
                meta_description=meta_description,
                keywords=keywords,
                content_md=content_md,
            )
            validations.append(seo_result)
            if seo_result.score and seo_result.score < self.min_seo_score:
                blocking_issues.append(f"SEO score {seo_result.score} below minimum {self.min_seo_score}")

        # Structure validation
        if "structure" in self.required_checks:
            structure_result = self._validate_structure(
                content_html=content_html,
                faq=faq,
            )
            validations.append(structure_result)

        # Functory CTA validation
        if "functory_cta" in self.required_checks:
            cta_result = self._validate_functory_cta(content_md=content_md)
            validations.append(cta_result)
            if not cta_result.passed:
                blocking_issues.append("Missing Functory CTA")

        # Link validation (async would be better, but keeping sync for simplicity)
        if "links" in self.required_checks:
            links_result = self._validate_links(content_html=content_html)
            validations.append(links_result)

        # Code validation (if enabled)
        if self.run_code_tests:
            code_result = self._validate_code(content_md=content_md)
            validations.append(code_result)

        # Calculate overall score
        scored_validations = [v for v in validations if v.score is not None]
        overall_score = (
            sum(v.score for v in scored_validations) / len(scored_validations)
            if scored_validations else 100
        )

        overall_passed = len(blocking_issues) == 0

        return ArticleValidationReport(
            article_id=article_id,
            overall_passed=overall_passed,
            overall_score=overall_score,
            validations=validations,
            blocking_issues=blocking_issues,
        )

    def _validate_content(
        self,
        title: str,
        content_md: str,
        word_count: int,
    ) -> ValidationResult:
        """Validate basic content requirements."""
        issues = []
        suggestions = []
        details = {"word_count": word_count}

        # Check title
        if not title or len(title) < 10:
            issues.append("Title too short (min 10 chars)")
        elif len(title) > 100:
            suggestions.append("Consider shortening title (max 60 chars ideal)")

        # Check word count
        if word_count < 500:
            issues.append(f"Content too short ({word_count} words, min 500)")
        elif word_count < 800:
            suggestions.append(f"Content is short ({word_count} words, target 1200)")

        # Check for empty content
        if not content_md or len(content_md.strip()) < 100:
            issues.append("Content is empty or too short")

        # Check for placeholder text
        placeholders = ["lorem ipsum", "[insert", "todo:", "fixme:"]
        for p in placeholders:
            if p in content_md.lower():
                issues.append(f"Found placeholder text: {p}")

        score = 100 - (len(issues) * 20) - (len(suggestions) * 5)
        score = max(0, min(100, score))

        return ValidationResult(
            validation_type="content",
            passed=len(issues) == 0,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
        )

    def _validate_seo(
        self,
        title: str,
        meta_title: str,
        meta_description: str,
        keywords: List[str],
        content_md: str,
    ) -> ValidationResult:
        """Validate SEO best practices."""
        issues = []
        suggestions = []
        score = 100
        details = {}

        content_lower = content_md.lower()

        # Meta title
        if not meta_title:
            issues.append("Missing meta title")
            score -= 15
        elif len(meta_title) > 60:
            suggestions.append(f"Meta title too long ({len(meta_title)} chars, max 60)")
            score -= 5
        elif len(meta_title) < 30:
            suggestions.append("Meta title too short (aim for 50-60 chars)")
            score -= 5

        # Meta description
        if not meta_description:
            issues.append("Missing meta description")
            score -= 15
        elif len(meta_description) > 160:
            suggestions.append(f"Meta description too long ({len(meta_description)} chars, max 160)")
            score -= 5
        elif len(meta_description) < 120:
            suggestions.append("Meta description too short (aim for 150-160 chars)")
            score -= 5

        # Keywords
        if not keywords:
            suggestions.append("No keywords defined")
            score -= 10
        else:
            # Check keyword presence in content
            keywords_found = 0
            for kw in keywords[:5]:
                if kw.lower() in content_lower:
                    keywords_found += 1

            keyword_density = keywords_found / len(keywords[:5]) if keywords else 0
            details["keyword_density"] = keyword_density

            if keyword_density < 0.5:
                suggestions.append(f"Low keyword presence ({int(keyword_density*100)}%)")
                score -= 10

        # Heading structure
        h2_count = len(re.findall(r"^##\s", content_md, re.MULTILINE))
        if h2_count == 0:
            issues.append("No H2 headings found")
            score -= 10
        elif h2_count < 3:
            suggestions.append("Consider adding more H2 sections")
            score -= 5

        details["h2_count"] = h2_count

        # Check for title keyword
        if keywords and not any(kw.lower() in title.lower() for kw in keywords[:3]):
            suggestions.append("Primary keyword not in title")
            score -= 5

        score = max(0, min(100, score))

        return ValidationResult(
            validation_type="seo",
            passed=len(issues) == 0,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
        )

    def _validate_structure(
        self,
        content_html: str,
        faq: List[Dict[str, str]],
    ) -> ValidationResult:
        """Validate HTML structure and FAQ format."""
        issues = []
        suggestions = []
        details = {}

        # Basic HTML check
        if not content_html:
            issues.append("No HTML content")
        else:
            # Check for broken HTML (very basic)
            open_tags = re.findall(r"<(\w+)[^>]*>", content_html)
            close_tags = re.findall(r"</(\w+)>", content_html)

            # Count paired tags (excluding self-closing)
            self_closing = {"br", "hr", "img", "input", "meta", "link"}
            paired_open = [t.lower() for t in open_tags if t.lower() not in self_closing]

            details["open_tags"] = len(paired_open)
            details["close_tags"] = len(close_tags)

        # Check code blocks
        code_blocks = len(re.findall(r"<code|<pre", content_html))
        details["code_blocks"] = code_blocks
        if code_blocks == 0:
            suggestions.append("Consider adding code examples")

        # Check FAQ structure
        details["faq_count"] = len(faq) if faq else 0
        if not faq or len(faq) == 0:
            suggestions.append("No FAQ items (recommended for SEO)")
        else:
            for i, item in enumerate(faq):
                if not item.get("question"):
                    issues.append(f"FAQ item {i+1} missing question")
                if not item.get("answer"):
                    issues.append(f"FAQ item {i+1} missing answer")

        score = 100 - (len(issues) * 15) - (len(suggestions) * 5)
        score = max(0, min(100, score))

        return ValidationResult(
            validation_type="structure",
            passed=len(issues) == 0,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
        )

    def _validate_functory_cta(self, content_md: str) -> ValidationResult:
        """Validate presence of Functory call-to-action."""
        content_lower = content_md.lower()

        # Check for Functory mentions
        functory_patterns = [
            "functory",
            "serverless function",
            "deploy.*function",
            "run.*function",
        ]

        found_patterns = []
        for pattern in functory_patterns:
            if re.search(pattern, content_lower):
                found_patterns.append(pattern)

        has_cta = "functory" in content_lower

        issues = []
        suggestions = []

        if not has_cta:
            issues.append("Missing Functory CTA")
        elif len(found_patterns) < 2:
            suggestions.append("Consider strengthening Functory CTA")

        return ValidationResult(
            validation_type="functory_cta",
            passed=has_cta,
            score=100 if has_cta else 0,
            issues=issues,
            suggestions=suggestions,
            details={"patterns_found": found_patterns},
        )

    def _validate_links(self, content_html: str) -> ValidationResult:
        """Validate external links (check if they're valid URLs)."""
        # Extract links
        link_pattern = r'href=["\']([^"\']+)["\']'
        links = re.findall(link_pattern, content_html)

        external_links = [
            link for link in links
            if link.startswith("http") and "functory" not in link.lower()
        ]

        issues = []
        suggestions = []
        details = {
            "total_links": len(links),
            "external_links": len(external_links),
        }

        # For now, just check URL format (not actual HTTP status)
        # In production, you'd want async HTTP checks
        broken_links = []
        for link in external_links[:10]:  # Limit to first 10
            # Basic URL validation
            if not re.match(r"https?://[\w\-.]+(:\d+)?(/\S*)?$", link):
                broken_links.append(link)

        if broken_links:
            issues.append(f"Found {len(broken_links)} potentially invalid URLs")
            details["broken_links"] = broken_links

        if len(external_links) == 0:
            suggestions.append("Consider adding external references")

        score = 100 - (len(broken_links) * 10)
        score = max(0, min(100, score))

        return ValidationResult(
            validation_type="links",
            passed=len(issues) == 0,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
        )

    def _validate_code(self, content_md: str) -> ValidationResult:
        """Validate code snippets (basic syntax check)."""
        # Extract Python code blocks
        code_pattern = r"```python\n(.*?)```"
        code_blocks = re.findall(code_pattern, content_md, re.DOTALL)

        issues = []
        suggestions = []
        details = {"code_blocks": len(code_blocks)}

        for i, code in enumerate(code_blocks):
            # Basic Python syntax check
            try:
                compile(code, f"<code_block_{i}>", "exec")
            except SyntaxError as e:
                issues.append(f"Code block {i+1} has syntax error: {e.msg}")

        score = 100 - (len(issues) * 20)
        score = max(0, min(100, score))

        return ValidationResult(
            validation_type="code",
            passed=len(issues) == 0,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
        )
