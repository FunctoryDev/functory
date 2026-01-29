"""
GitHub Scanner for Function Ideas
Scans GitHub repos, issues, and discussions to identify function demand
"""
import re
import time
import logging
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from urllib.parse import quote_plus

import requests

from config import (
    GITHUB_API_BASE, GITHUB_TOKEN, REQUEST_TIMEOUT, RATE_LIMIT_DELAY,
    MAX_RESULTS_PER_SEARCH, FUNCTION_CATEGORIES, get_search_queries,
    DEMAND_INDICATORS, PRIORITY_WEIGHTS, PRIORITY_THRESHOLDS,
    get_github_headers
)
from db import db, FunctionOpportunity

logger = logging.getLogger(__name__)


class GitHubScanner:
    """
    Scanner to identify function opportunities from GitHub data.
    """

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(get_github_headers())
        self._rate_limit_remaining = 5000
        self._rate_limit_reset = 0

    def _handle_rate_limit(self, response: requests.Response):
        """Handle GitHub API rate limiting."""
        self._rate_limit_remaining = int(response.headers.get("X-RateLimit-Remaining", 5000))
        self._rate_limit_reset = int(response.headers.get("X-RateLimit-Reset", 0))

        if self._rate_limit_remaining < 10:
            wait_time = max(0, self._rate_limit_reset - time.time()) + 5
            logger.warning(f"Rate limit proche, attente de {wait_time}s")
            time.sleep(wait_time)

    def _make_request(self, url: str, params: Dict = None) -> Optional[Dict]:
        """Make a GET request with error handling."""
        try:
            time.sleep(RATE_LIMIT_DELAY)
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            self._handle_rate_limit(response)

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 403:
                logger.error(f"Rate limit ou acces refuse: {url}")
            elif response.status_code == 404:
                logger.debug(f"Ressource non trouvee: {url}")
            else:
                logger.error(f"Erreur {response.status_code} pour {url}")

        except requests.RequestException as e:
            logger.error(f"Erreur de requete: {e}")

        return None

    # =========================================================================
    # SEARCH METHODS
    # =========================================================================

    def search_repos(
        self,
        query: str,
        language: str = "Python",
        sort: str = "stars",
        per_page: int = 30
    ) -> List[Dict]:
        """Search GitHub repositories."""
        search_query = f"{query} language:{language}"
        url = f"{GITHUB_API_BASE}/search/repositories"
        params = {
            "q": search_query,
            "sort": sort,
            "order": "desc",
            "per_page": min(per_page, MAX_RESULTS_PER_SEARCH)
        }

        logger.info(f"Recherche repos: {search_query}")
        result = self._make_request(url, params)

        if result and "items" in result:
            logger.info(f"Trouve {len(result['items'])} repos (total: {result.get('total_count', '?')})")
            return result["items"]

        return []

    def search_issues(self, query: str, per_page: int = 50) -> List[Dict]:
        """Search GitHub issues."""
        url = f"{GITHUB_API_BASE}/search/issues"
        params = {
            "q": query,
            "sort": "reactions",
            "order": "desc",
            "per_page": min(per_page, MAX_RESULTS_PER_SEARCH)
        }

        logger.info(f"Recherche issues: {query}")
        result = self._make_request(url, params)

        if result and "items" in result:
            logger.info(f"Trouve {len(result['items'])} issues (total: {result.get('total_count', '?')})")
            return result["items"]

        return []

    def search_code(self, query: str, language: str = "Python", per_page: int = 30) -> List[Dict]:
        """Search GitHub code."""
        search_query = f"{query} language:{language}"
        url = f"{GITHUB_API_BASE}/search/code"
        params = {
            "q": search_query,
            "per_page": per_page
        }

        time.sleep(RATE_LIMIT_DELAY * 2)  # Code search has stricter limits
        result = self._make_request(url, params)

        if result and "items" in result:
            return result["items"]

        return []

    def get_repo(self, full_name: str) -> Optional[Dict]:
        """Get repository details."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}"
        return self._make_request(url)

    def get_repo_issues(self, full_name: str, state: str = "all", per_page: int = 30) -> List[Dict]:
        """Get repository issues."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/issues"
        params = {"state": state, "per_page": per_page, "sort": "created", "direction": "desc"}
        result = self._make_request(url, params)
        return result if isinstance(result, list) else []

    def get_repo_readme(self, full_name: str) -> Optional[str]:
        """Get repository README content."""
        import base64
        url = f"{GITHUB_API_BASE}/repos/{full_name}/readme"
        result = self._make_request(url)

        if result and "content" in result:
            try:
                return base64.b64decode(result["content"]).decode("utf-8")
            except Exception as e:
                logger.error(f"Erreur decodage README: {e}")

        return None

    # =========================================================================
    # ANALYSIS METHODS
    # =========================================================================

    def analyze_text_for_demand(self, text: str) -> Dict[str, Any]:
        """
        Analyze text to detect demand signals.
        Returns metrics about demand indicators found.
        """
        text_lower = text.lower()

        # Count demand indicators
        high_demand_found = []
        friction_found = []
        adoption_found = []

        for indicator in DEMAND_INDICATORS["high_demand"]:
            if indicator in text_lower:
                high_demand_found.append(indicator)

        for indicator in DEMAND_INDICATORS["friction_signals"]:
            if indicator in text_lower:
                friction_found.append(indicator)

        for indicator in DEMAND_INDICATORS["adoption_signals"]:
            if indicator in text_lower:
                adoption_found.append(indicator)

        return {
            "high_demand_count": len(high_demand_found),
            "high_demand_keywords": high_demand_found,
            "friction_count": len(friction_found),
            "friction_keywords": friction_found,
            "adoption_count": len(adoption_found),
            "adoption_keywords": adoption_found,
            "total_signals": len(high_demand_found) + len(friction_found) + len(adoption_found)
        }

    def detect_category(self, text: str) -> Tuple[str, float]:
        """
        Detect which function category the text relates to.
        Returns (category_name, confidence_score).
        """
        text_lower = text.lower()
        best_category = None
        best_score = 0

        for cat_key, cat_config in FUNCTION_CATEGORIES.items():
            score = 0
            keywords_found = 0

            for keyword in cat_config["keywords"]:
                if keyword in text_lower:
                    keywords_found += 1
                    score += 1

            # Check demand signals
            for signal in cat_config.get("demand_signals", []):
                if signal in text_lower:
                    score += 0.5

            # Weight by category priority
            score *= cat_config.get("priority", 5) / 10

            if score > best_score:
                best_score = score
                best_category = cat_key

        confidence = min(1.0, best_score / 5)
        return best_category or "other", confidence

    def calculate_demand_score(
        self,
        stars: int = 0,
        issues_count: int = 0,
        api_mentions: int = 0,
        friction_mentions: int = 0,
        reactions: int = 0
    ) -> float:
        """
        Calculate a demand score (0-100) based on various signals.
        """
        # Normalize each component to 0-100 range
        star_score = min(100, stars / 10)  # 1000 stars = 100
        issues_score = min(100, issues_count * 5)  # 20 issues = 100
        api_score = min(100, api_mentions * 10)  # 10 mentions = 100
        friction_score = min(100, friction_mentions * 10)
        reaction_score = min(100, reactions * 2)

        # Weighted combination
        score = (
            star_score * PRIORITY_WEIGHTS["stars"] +
            issues_score * PRIORITY_WEIGHTS["issues_count"] +
            api_score * PRIORITY_WEIGHTS["demand_mentions"] +
            friction_score * PRIORITY_WEIGHTS["friction_score"]
        )

        # Bonus for reactions
        score += reaction_score * 0.1

        return min(100, max(0, score))

    def determine_priority(self, score: float) -> str:
        """Determine priority level based on score."""
        for level, config in PRIORITY_THRESHOLDS.items():
            if score >= config["min"]:
                return level
        return "low"

    # =========================================================================
    # OPPORTUNITY DETECTION
    # =========================================================================

    def create_slug(self, title: str) -> str:
        """Create a URL-friendly slug from title."""
        slug = re.sub(r'[^a-z0-9\s-]', '', title.lower())
        slug = re.sub(r'[\s_]+', '-', slug)
        slug = re.sub(r'-+', '-', slug).strip('-')
        return slug[:200]

    def extract_opportunities_from_issues(self, issues: List[Dict]) -> List[Dict]:
        """
        Analyze issues to extract function opportunities.
        Groups related issues and identifies what functions users are asking for.
        """
        opportunities = {}

        for issue in issues:
            title = issue.get("title", "")
            body = issue.get("body", "") or ""
            combined_text = f"{title} {body}"

            # Skip if not relevant
            demand_analysis = self.analyze_text_for_demand(combined_text)
            if demand_analysis["total_signals"] < 1:
                continue

            # Detect category
            category, confidence = self.detect_category(combined_text)
            if confidence < 0.3:
                continue

            # Create opportunity key
            opp_key = f"{category}_{self.create_slug(title)[:50]}"

            if opp_key not in opportunities:
                opportunities[opp_key] = {
                    "title": title[:500],
                    "category": category,
                    "issues": [],
                    "total_reactions": 0,
                    "demand_keywords": set(),
                    "friction_keywords": set(),
                    "sample_requests": []
                }

            opp = opportunities[opp_key]
            opp["issues"].append({
                "title": title,
                "url": issue.get("html_url"),
                "repo": issue.get("repository_url", "").split("/")[-1] if issue.get("repository_url") else None,
                "reactions": sum([
                    issue.get("reactions", {}).get("+1", 0),
                    issue.get("reactions", {}).get("heart", 0),
                    issue.get("reactions", {}).get("hooray", 0),
                ])
            })
            opp["total_reactions"] += opp["issues"][-1]["reactions"]
            opp["demand_keywords"].update(demand_analysis["high_demand_keywords"])
            opp["friction_keywords"].update(demand_analysis["friction_keywords"])

            # Extract sample request quotes with real GitHub metadata
            if len(opp["sample_requests"]) < 5:
                issue_url = issue.get("html_url", "")
                existing_urls = [r.get("url") for r in opp["sample_requests"]]

                if issue_url not in existing_urls:
                    # All demand keywords to look for
                    all_demand_keywords = (
                        DEMAND_INDICATORS["high_demand"] +
                        DEMAND_INDICATORS["friction_signals"]
                    )

                    extracted_text = None

                    # Try to find relevant sentence in body
                    if len(body) > 20:
                        sentences = re.split(r'[.!?\n]+', body)
                        for sentence in sentences[:10]:
                            sentence = sentence.strip()
                            if any(kw in sentence.lower() for kw in all_demand_keywords):
                                if 15 < len(sentence) < 400:
                                    extracted_text = sentence
                                    break

                    # Fallback: use title if it contains demand keywords
                    if not extracted_text and any(kw in title.lower() for kw in all_demand_keywords):
                        extracted_text = title

                    # Last fallback: use title if issue was found by search (already relevant)
                    if not extracted_text and len(title) > 10:
                        extracted_text = title

                    if extracted_text:
                        sample_request = {
                            "text": extracted_text[:400],
                            "username": issue.get("user", {}).get("login", "unknown"),
                            "date": issue.get("created_at", "")[:10] if issue.get("created_at") else "",
                            "url": issue_url
                        }
                        opp["sample_requests"].append(sample_request)

        return list(opportunities.values())

    def extract_opportunities_from_repos(self, repos: List[Dict]) -> List[Dict]:
        """
        Analyze repos to extract function opportunities.
        """
        opportunities = {}

        for repo in repos:
            name = repo.get("name", "")
            description = repo.get("description", "") or ""
            topics = repo.get("topics", [])
            combined_text = f"{name} {description} {' '.join(topics)}"

            # Detect category
            category, confidence = self.detect_category(combined_text)
            if confidence < 0.2:
                continue

            stars = repo.get("stargazers_count", 0)
            if stars < 50:  # Skip low-star repos
                continue

            # Create opportunity key based on category
            opp_key = category

            if opp_key not in opportunities:
                cat_config = FUNCTION_CATEGORIES.get(category, {})
                opportunities[opp_key] = {
                    "title": cat_config.get("name", category.replace("_", " ").title()),
                    "description": cat_config.get("description", ""),
                    "category": category,
                    "repos": [],
                    "total_stars": 0,
                    "keywords": list(cat_config.get("keywords", []))[:10],
                    "gpu_intensive": cat_config.get("gpu_intensive", True)
                }

            opp = opportunities[opp_key]
            opp["repos"].append({
                "name": repo.get("full_name"),
                "url": repo.get("html_url"),
                "stars": stars,
                "description": description[:200]
            })
            opp["total_stars"] += stars

        return list(opportunities.values())

    # =========================================================================
    # MAIN SCAN METHODS
    # =========================================================================

    def scan_for_demand(self, category: str = None) -> Dict[str, Any]:
        """
        Main scan method to find function opportunities.
        Returns statistics about the scan.
        Utilise des dates dynamiques (dernier mois) pour les recherches.
        """
        start_time = time.time()
        stats = {
            "queries_executed": 0,
            "items_found": 0,
            "opportunities_created": 0,
            "opportunities_updated": 0,
            "errors": []
        }

        # Générer les requêtes avec dates dynamiques (dernier mois)
        search_queries = get_search_queries()
        logger.info(f"Recherche basée sur les tendances du dernier mois")

        # Filter queries by type if category specified
        queries_to_run = search_queries.items()
        if category:
            queries_to_run = [(k, v) for k, v in queries_to_run
                             if category in k or category in v.get("query", "")]

        for query_name, query_config in queries_to_run:
            try:
                logger.info(f"Execution requete: {query_name}")
                query_type = query_config.get("type", "repos")
                query_string = query_config["query"]

                if query_type == "issues":
                    items = self.search_issues(query_string)
                    opportunities = self.extract_opportunities_from_issues(items)
                else:
                    language = query_config.get("language", "Python")
                    items = self.search_repos(query_string, language=language)
                    opportunities = self.extract_opportunities_from_repos(items)

                stats["items_found"] += len(items)
                stats["queries_executed"] += 1

                # Save opportunities
                for opp_data in opportunities:
                    try:
                        result = self._save_opportunity(opp_data, query_config.get("weight", 1.0))
                        if result.get("created"):
                            stats["opportunities_created"] += 1
                        else:
                            stats["opportunities_updated"] += 1
                    except Exception as e:
                        logger.error(f"Erreur sauvegarde opportunite: {e}")
                        stats["errors"].append(str(e))

            except Exception as e:
                logger.error(f"Erreur requete {query_name}: {e}")
                stats["errors"].append(f"{query_name}: {str(e)}")

        stats["duration_seconds"] = time.time() - start_time

        # Log the scan
        db.log_scan(
            scan_type="demand_scan",
            query_name="full_scan" if not category else category,
            items_found=stats["items_found"],
            opportunities_created=stats["opportunities_created"],
            opportunities_updated=stats["opportunities_updated"],
            success=len(stats["errors"]) == 0,
            error="; ".join(stats["errors"][:5]) if stats["errors"] else None,
            duration=stats["duration_seconds"]
        )

        return stats

    def _save_opportunity(self, opp_data: Dict, weight: float = 1.0) -> Dict:
        """Save or update an opportunity in the database."""
        category = opp_data.get("category", "other")
        title = opp_data.get("title", category.replace("_", " ").title())
        slug = self.create_slug(title)

        # Check if exists
        existing = db.get_opportunity_by_slug(slug)
        created = existing is None

        # Calculate scores
        stars = opp_data.get("total_stars", 0)
        issues_count = len(opp_data.get("issues", []))
        api_mentions = len(opp_data.get("demand_keywords", []))
        friction_mentions = len(opp_data.get("friction_keywords", []))
        reactions = opp_data.get("total_reactions", 0)

        demand_score = self.calculate_demand_score(
            stars=stars,
            issues_count=issues_count,
            api_mentions=api_mentions,
            friction_mentions=friction_mentions,
            reactions=reactions
        ) * weight

        priority = self.determine_priority(demand_score)

        # Prepare data
        data = {
            "title": title,
            "slug": slug,
            "description": opp_data.get("description", FUNCTION_CATEGORIES.get(category, {}).get("description", "")),
            "category": category,
            "demand_score": demand_score,
            "priority_level": priority,
            "github_stars_total": stars,
            "github_issues_count": issues_count,
            "api_request_mentions": api_mentions,
            "friction_mentions": friction_mentions,
            "gpu_intensive": opp_data.get("gpu_intensive", FUNCTION_CATEGORIES.get(category, {}).get("gpu_intensive", True)),
            "estimated_compute_type": "gpu_heavy" if opp_data.get("gpu_intensive") else "cpu_only",
            "typical_frameworks": opp_data.get("keywords", [])[:10],
            "typical_use_cases": FUNCTION_CATEGORIES.get(category, {}).get("demand_signals", [])[:5],
            "source_repos": opp_data.get("repos", [])[:20],
            "source_issues": opp_data.get("issues", [])[:20],
            "sample_requests": opp_data.get("sample_requests", [])[:10],
            "keywords": list(opp_data.get("demand_keywords", set()))[:20] + list(opp_data.get("friction_keywords", set()))[:10],
            "tags": [category, priority, "gpu" if opp_data.get("gpu_intensive") else "cpu"],
            "last_scanned_at": datetime.utcnow()
        }

        db.upsert_opportunity(data)

        return {"created": created, "slug": slug, "score": demand_score}

    def scan_category(self, category: str) -> Dict[str, Any]:
        """Scan a specific category for opportunities."""
        return self.scan_for_demand(category=category)

    def deep_scan_opportunity(self, slug: str) -> Optional[FunctionOpportunity]:
        """
        Deep scan a specific opportunity to gather more evidence.
        """
        opp = db.get_opportunity_by_slug(slug)
        if not opp:
            logger.error(f"Opportunity not found: {slug}")
            return None

        logger.info(f"Deep scan: {slug}")

        # Get more issues for this category
        cat_config = FUNCTION_CATEGORIES.get(opp.category, {})
        keywords = cat_config.get("keywords", [])[:5]

        all_issues = []
        for keyword in keywords:
            query = f'is:issue is:open "{keyword}" "api" OR "hosted" OR "deploy"'
            issues = self.search_issues(query, per_page=20)
            all_issues.extend(issues)

        # Analyze new issues
        demand_analysis = {"total_signals": 0, "high_demand_keywords": [], "friction_keywords": []}
        new_sample_requests = []
        existing_urls = set(r.get("url", "") for r in (opp.sample_requests or []))

        for issue in all_issues[:50]:
            body = issue.get("body", "") or ""
            text = f"{issue.get('title', '')} {body}"
            analysis = self.analyze_text_for_demand(text)
            demand_analysis["total_signals"] += analysis["total_signals"]
            demand_analysis["high_demand_keywords"].extend(analysis["high_demand_keywords"])
            demand_analysis["friction_keywords"].extend(analysis["friction_keywords"])

            # Extract sample requests with real GitHub data
            if len(new_sample_requests) < 10:
                issue_url = issue.get("html_url", "")
                title = issue.get("title", "")

                if issue_url not in existing_urls:
                    all_demand_keywords = (
                        DEMAND_INDICATORS["high_demand"] +
                        DEMAND_INDICATORS["friction_signals"]
                    )

                    extracted_text = None

                    # Try to find relevant sentence in body
                    if len(body) > 20:
                        sentences = re.split(r'[.!?\n]+', body)
                        for sentence in sentences[:10]:
                            sentence = sentence.strip()
                            if any(kw in sentence.lower() for kw in all_demand_keywords):
                                if 15 < len(sentence) < 400:
                                    extracted_text = sentence
                                    break

                    # Fallback: use title
                    if not extracted_text and len(title) > 10:
                        extracted_text = title

                    if extracted_text:
                        new_sample_requests.append({
                            "text": extracted_text[:400],
                            "username": issue.get("user", {}).get("login", "unknown"),
                            "date": issue.get("created_at", "")[:10] if issue.get("created_at") else "",
                            "url": issue_url
                        })
                        existing_urls.add(issue_url)

            # Add evidence
            if not db.evidence_exists(issue.get("html_url", "")):
                db.add_evidence(opp.id, {
                    "evidence_type": "issue",
                    "github_url": issue.get("html_url", ""),
                    "title": issue.get("title", ""),
                    "body": (issue.get("body", "") or "")[:2000],
                    "author": issue.get("user", {}).get("login", ""),
                    "state": issue.get("state", ""),
                    "comments_count": issue.get("comments", 0),
                    "reactions_count": sum([
                        issue.get("reactions", {}).get("+1", 0),
                        issue.get("reactions", {}).get("heart", 0),
                    ]),
                    "relevance_score": analysis["total_signals"],
                    "demand_keywords_found": analysis["high_demand_keywords"],
                    "friction_keywords_found": analysis["friction_keywords"],
                    "github_created_at": issue.get("created_at"),
                    "github_updated_at": issue.get("updated_at")
                })

        # Merge sample requests (keep existing + add new, max 10)
        merged_sample_requests = (opp.sample_requests or []) + new_sample_requests
        merged_sample_requests = merged_sample_requests[:10]

        # Update opportunity with new data
        new_issues_count = opp.github_issues_count + len(all_issues)
        new_api_mentions = opp.api_request_mentions + len(set(demand_analysis["high_demand_keywords"]))
        new_friction = opp.friction_mentions + len(set(demand_analysis["friction_keywords"]))

        new_score = self.calculate_demand_score(
            stars=opp.github_stars_total,
            issues_count=new_issues_count,
            api_mentions=new_api_mentions,
            friction_mentions=new_friction
        )

        db.upsert_opportunity({
            "slug": slug,
            "github_issues_count": new_issues_count,
            "api_request_mentions": new_api_mentions,
            "friction_mentions": new_friction,
            "demand_score": new_score,
            "priority_level": self.determine_priority(new_score),
            "sample_requests": merged_sample_requests,
            "last_scanned_at": datetime.utcnow()
        })

        # Record trend
        db.record_trend(opp.id)

        return db.get_opportunity_by_slug(slug)


# Global scanner instance
scanner = GitHubScanner()
