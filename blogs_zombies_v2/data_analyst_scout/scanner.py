"""
Data Analyst Scout - GitHub Scanner
Searches for undervalued data analyst repos that are not monetized.
"""

import re
import time
import logging
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from config import (
    GITHUB_TOKEN, SEARCH_QUERIES, MONETIZATION_KEYWORDS,
    DATA_ANALYSIS_KEYWORDS, CATEGORIES, SCORING_WEIGHTS,
    RATE_LIMIT_DELAY, MAX_RESULTS_PER_QUERY
)
import db

logger = logging.getLogger(__name__)


class GitHubScanner:
    """Scanner for finding undervalued data analyst repos."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "DataAnalystScout/1.0",
        })
        if GITHUB_TOKEN:
            self.session.headers["Authorization"] = f"token {GITHUB_TOKEN}"

    def _api_request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """Make a GitHub API request with rate limiting."""
        url = f"https://api.github.com{endpoint}"
        try:
            response = self.session.get(url, params=params)

            # Check rate limit
            remaining = int(response.headers.get("X-RateLimit-Remaining", 1))
            if remaining < 10:
                reset_time = int(response.headers.get("X-RateLimit-Reset", 0))
                wait_time = max(reset_time - time.time(), 0) + 1
                logger.warning(f"Rate limit low ({remaining}), waiting {wait_time}s")
                time.sleep(min(wait_time, 60))

            response.raise_for_status()
            time.sleep(RATE_LIMIT_DELAY)
            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed: {e}")
            return None

    def search_repos(self, query: str, language: str = None, max_results: int = None) -> List[Dict]:
        """Search GitHub repos with a query."""
        if max_results is None:
            max_results = MAX_RESULTS_PER_QUERY

        params = {
            "q": query,
            "sort": "updated",
            "order": "desc",
            "per_page": min(max_results, 100),
        }
        if language:
            params["q"] += f" language:{language}"

        result = self._api_request("/search/repositories", params)
        if not result:
            return []

        return result.get("items", [])[:max_results]

    def get_repo_details(self, owner: str, repo: str) -> Optional[Dict]:
        """Get detailed info about a repo."""
        return self._api_request(f"/repos/{owner}/{repo}")

    def get_repo_readme(self, owner: str, repo: str) -> Optional[str]:
        """Get repo README content."""
        result = self._api_request(f"/repos/{owner}/{repo}/readme")
        if not result:
            return None

        # Decode base64 content
        import base64
        try:
            content = base64.b64decode(result.get("content", "")).decode("utf-8")
            return content
        except:
            return None

    def get_repo_contents(self, owner: str, repo: str, path: str = "") -> List[Dict]:
        """Get repo file/folder list."""
        result = self._api_request(f"/repos/{owner}/{repo}/contents/{path}")
        if not result:
            return []
        if isinstance(result, dict):
            return [result]
        return result

    def check_has_file(self, owner: str, repo: str, filename: str) -> bool:
        """Check if repo has a specific file."""
        contents = self.get_repo_contents(owner, repo)
        return any(f.get("name", "").lower() == filename.lower() for f in contents)

    def get_owner_info(self, username: str) -> Optional[Dict]:
        """Get owner/user info."""
        return self._api_request(f"/users/{username}")

    def analyze_repo(self, repo_data: Dict, deep_analysis: bool = True) -> Dict[str, Any]:
        """Analyze a single repo and compute scores."""
        full_name = repo_data.get("full_name", "")
        owner, name = full_name.split("/") if "/" in full_name else ("", full_name)

        # Basic info
        analysis = {
            "full_name": full_name,
            "name": name,
            "owner": owner,
            "description": repo_data.get("description") or "",
            "url": repo_data.get("html_url") or f"https://github.com/{full_name}",
            "homepage": repo_data.get("homepage"),
            "stars": repo_data.get("stargazers_count", 0),
            "forks": repo_data.get("forks_count", 0),
            "open_issues": repo_data.get("open_issues_count", 0),
            "watchers": repo_data.get("watchers_count", 0),
            "language": repo_data.get("language") or "Unknown",
            "created_at": repo_data.get("created_at"),
            "updated_at": repo_data.get("updated_at"),
            "pushed_at": repo_data.get("pushed_at"),
            "topics": repo_data.get("topics", []),
            "license": repo_data.get("license", {}).get("spdx_id") if repo_data.get("license") else None,
            "size_kb": repo_data.get("size", 0),
            "default_branch": repo_data.get("default_branch", "main"),
        }

        # Check for files
        analysis["has_readme"] = 1
        analysis["has_notebooks"] = 0
        analysis["has_examples"] = 0
        analysis["has_tests"] = 0
        analysis["has_requirements"] = 0
        analysis["notebook_count"] = 0

        if deep_analysis:
            # Check file structure
            contents = self.get_repo_contents(owner, name)
            file_names = [f.get("name", "").lower() for f in contents]

            analysis["has_requirements"] = 1 if any(
                n in file_names for n in ["requirements.txt", "setup.py", "pyproject.toml"]
            ) else 0
            analysis["has_examples"] = 1 if any(
                n in file_names for n in ["examples", "example", "demo", "demos"]
            ) else 0
            analysis["has_tests"] = 1 if any(
                n in file_names for n in ["tests", "test", "test.py", "tests.py"]
            ) else 0

            # Count notebooks
            notebook_count = sum(1 for f in contents if f.get("name", "").endswith(".ipynb"))
            analysis["notebook_count"] = notebook_count
            analysis["has_notebooks"] = 1 if notebook_count > 0 else 0

            # Check for FUNDING.yml
            analysis["has_funding_file"] = 1 if self.check_has_file(owner, name, "FUNDING.yml") else 0

            # Get README and analyze
            readme = self.get_repo_readme(owner, name)
            if readme:
                analysis = self._analyze_readme(analysis, readme)

            # Get owner info
            owner_info = self.get_owner_info(owner)
            if owner_info:
                analysis["owner_followers"] = owner_info.get("followers", 0)
                analysis["owner_repos_count"] = owner_info.get("public_repos", 0)
                analysis["owner_type"] = owner_info.get("type", "User")

        # Detect monetization
        analysis = self._detect_monetization(analysis)

        # Detect category
        analysis = self._detect_category(analysis)

        # Detect data tools
        analysis = self._detect_data_tools(analysis)

        # Calculate scores
        analysis = self._calculate_scores(analysis)

        return analysis

    def _analyze_readme(self, analysis: Dict, readme: str) -> Dict:
        """Analyze README content."""
        readme_lower = readme.lower()

        # Check for monetization keywords in README
        monetization_signals = []
        for keyword in MONETIZATION_KEYWORDS:
            if keyword.lower() in readme_lower:
                monetization_signals.append(keyword)

        # Check for sponsor badges
        if "sponsor" in readme_lower or "github.com/sponsors" in readme_lower:
            analysis["has_sponsors_badge"] = 1
            monetization_signals.append("sponsor_badge")

        # Check for donation links
        donation_patterns = [
            r"buymeacoffee\.com",
            r"ko-fi\.com",
            r"patreon\.com",
            r"paypal\.me",
            r"opencollective\.com",
        ]
        for pattern in donation_patterns:
            if re.search(pattern, readme_lower):
                analysis["has_donation_links"] = 1
                monetization_signals.append(pattern.replace(r"\.", "."))
                break

        analysis["monetization_signals"] = monetization_signals
        return analysis

    def _detect_monetization(self, analysis: Dict) -> Dict:
        """Determine if repo is monetized."""
        signals = analysis.get("monetization_signals", [])
        has_sponsors = analysis.get("has_sponsors_badge", 0)
        has_funding = analysis.get("has_funding_file", 0)
        has_donation = analysis.get("has_donation_links", 0)
        has_paid = analysis.get("has_paid_tier", 0)

        # Check description for monetization
        desc = (analysis.get("description") or "").lower()
        for keyword in ["premium", "pro version", "paid", "enterprise", "pricing"]:
            if keyword in desc:
                has_paid = 1
                signals.append(f"desc_{keyword}")

        analysis["has_paid_tier"] = has_paid
        analysis["monetization_signals"] = signals

        # Is monetized if any monetization signal found
        is_monetized = (
            has_sponsors or has_funding or has_donation or has_paid or len(signals) > 0
        )
        analysis["is_monetized"] = 1 if is_monetized else 0

        return analysis

    def _detect_category(self, analysis: Dict) -> Dict:
        """Detect the main category of the repo."""
        text = " ".join([
            analysis.get("description") or "",
            " ".join(analysis.get("topics", [])),
            analysis.get("name") or "",
        ]).lower()

        scores = {}
        for cat_id, cat_info in CATEGORIES.items():
            score = sum(1 for kw in cat_info["keywords"] if kw in text)
            if score > 0:
                scores[cat_id] = score

        if scores:
            best_category = max(scores, key=scores.get)
            analysis["category"] = best_category
            analysis["subcategories"] = [k for k, v in scores.items() if v > 0 and k != best_category]
        else:
            analysis["category"] = "analysis"  # Default
            analysis["subcategories"] = []

        return analysis

    def _detect_data_tools(self, analysis: Dict) -> Dict:
        """Detect data analysis tools used."""
        text = " ".join([
            analysis.get("description") or "",
            " ".join(analysis.get("topics", [])),
        ]).lower()

        tools = []
        tool_keywords = {
            "pandas": ["pandas"],
            "numpy": ["numpy"],
            "matplotlib": ["matplotlib"],
            "seaborn": ["seaborn"],
            "plotly": ["plotly"],
            "streamlit": ["streamlit"],
            "dash": ["dash", "plotly dash"],
            "jupyter": ["jupyter", "notebook"],
            "sklearn": ["scikit-learn", "sklearn"],
            "sql": ["sql", "sqlite", "postgresql", "mysql"],
            "excel": ["excel", "openpyxl", "xlsxwriter"],
        }

        for tool, keywords in tool_keywords.items():
            if any(kw in text for kw in keywords):
                tools.append(tool)

        analysis["data_tools"] = tools

        # Detect analysis type
        analysis_types = []
        type_keywords = {
            "eda": ["eda", "exploratory"],
            "visualization": ["visualization", "visual", "chart", "graph"],
            "dashboard": ["dashboard", "bi"],
            "etl": ["etl", "pipeline", "data pipeline"],
            "automation": ["automation", "automated"],
            "ml": ["machine learning", "ml", "model"],
        }

        for atype, keywords in type_keywords.items():
            if any(kw in text for kw in keywords):
                analysis_types.append(atype)

        analysis["analysis_type"] = analysis_types
        return analysis

    def _calculate_scores(self, analysis: Dict) -> Dict:
        """Calculate all scores for the repo."""
        breakdown = {}

        # 1. Undervalued Score (0-10)
        undervalued = 0
        stars = analysis.get("stars", 0)

        # Low stars but active development
        if stars < 100 and analysis.get("pushed_at"):
            try:
                pushed = datetime.fromisoformat(analysis["pushed_at"].replace("Z", "+00:00"))
                if (datetime.now(pushed.tzinfo) - pushed).days < 90:
                    undervalued += 3
                    breakdown["recent_commits"] = 3
            except:
                pass

        # Good documentation
        if analysis.get("has_readme"):
            undervalued += 1
            breakdown["has_readme"] = 1
        if analysis.get("has_notebooks"):
            undervalued += 2
            breakdown["has_notebooks"] = 2
        if analysis.get("has_examples"):
            undervalued += 1.5
            breakdown["has_examples"] = 1.5

        # Stars to quality ratio
        if stars < 200 and analysis.get("notebook_count", 0) > 2:
            undervalued += 2
            breakdown["notebooks_undervalued"] = 2

        analysis["undervalued_score"] = min(undervalued, 10)

        # 2. Quality Score (0-10)
        quality = 0
        if analysis.get("has_readme"):
            quality += 1
        if analysis.get("has_notebooks"):
            quality += 2
        if analysis.get("has_examples"):
            quality += 1.5
        if analysis.get("has_tests"):
            quality += 1
        if analysis.get("has_requirements"):
            quality += 1
        if analysis.get("license"):
            quality += 0.5
        if len(analysis.get("topics", [])) >= 3:
            quality += 1
        if len(analysis.get("data_tools", [])) >= 2:
            quality += 1.5
        if analysis.get("notebook_count", 0) >= 5:
            quality += 0.5

        breakdown["quality_components"] = quality
        analysis["quality_score"] = min(quality, 10)

        # 3. No Monetization Score (0-10)
        no_mon = 10  # Start at max
        if analysis.get("has_sponsors_badge"):
            no_mon -= 3
        if analysis.get("has_funding_file"):
            no_mon -= 2
        if analysis.get("has_donation_links"):
            no_mon -= 3
        if analysis.get("has_paid_tier"):
            no_mon -= 4
        no_mon -= len(analysis.get("monetization_signals", [])) * 0.5

        analysis["no_monetization_score"] = max(no_mon, 0)
        breakdown["monetization_deductions"] = 10 - analysis["no_monetization_score"]

        # 4. Potential Score (0-10)
        potential = 0

        # Fork ratio (engagement indicator)
        if stars > 0:
            fork_ratio = analysis.get("forks", 0) / stars
            if fork_ratio > 0.2:
                potential += 2
                breakdown["good_fork_ratio"] = 2

        # Owner activity
        if analysis.get("owner_repos_count", 0) > 10:
            potential += 1
            breakdown["active_owner"] = 1

        # Issue engagement
        if analysis.get("open_issues", 0) > 0:
            potential += 1
            breakdown["has_issues"] = 1

        # Recent activity
        if analysis.get("pushed_at"):
            try:
                pushed = datetime.fromisoformat(analysis["pushed_at"].replace("Z", "+00:00"))
                days_since = (datetime.now(pushed.tzinfo) - pushed).days
                if days_since < 30:
                    potential += 3
                    breakdown["very_recent"] = 3
                elif days_since < 90:
                    potential += 2
                    breakdown["recent"] = 2
                elif days_since < 180:
                    potential += 1
                    breakdown["semi_recent"] = 1
            except:
                pass

        # Growing star count (needs history, skip for now)
        potential += min(stars / 100, 2)  # Small bonus for stars
        breakdown["stars_bonus"] = min(stars / 100, 2)

        analysis["potential_score"] = min(potential, 10)

        # 5. Total Score (weighted average)
        weights = {
            "undervalued": 0.30,
            "quality": 0.25,
            "no_monetization": 0.25,
            "potential": 0.20,
        }

        total = (
            analysis["undervalued_score"] * weights["undervalued"] +
            analysis["quality_score"] * weights["quality"] +
            analysis["no_monetization_score"] * weights["no_monetization"] +
            analysis["potential_score"] * weights["potential"]
        ) * 10  # Scale to 0-100

        analysis["total_score"] = round(total, 2)
        analysis["score_breakdown"] = breakdown

        return analysis

    def scan_query(self, query_name: str, deep_analysis: bool = True) -> List[Dict]:
        """Run a single search query and analyze results."""
        if query_name not in SEARCH_QUERIES:
            logger.error(f"Unknown query: {query_name}")
            return []

        query_config = SEARCH_QUERIES[query_name]
        query_string = query_config["query"]
        language = query_config.get("language")

        logger.info(f"Scanning: {query_name} - {query_string}")
        start_time = time.time()

        repos = self.search_repos(query_string, language)
        logger.info(f"Found {len(repos)} repos")

        analyzed = []
        high_score = 0

        for repo in repos:
            try:
                analysis = self.analyze_repo(repo, deep_analysis=deep_analysis)
                analysis["search_query"] = query_name

                # Save to database
                db.save_repo(analysis)
                analyzed.append(analysis)

                if analysis["total_score"] >= 50:
                    high_score += 1

            except Exception as e:
                logger.error(f"Error analyzing {repo.get('full_name')}: {e}")

        duration = time.time() - start_time
        db.log_scan(
            query_name=query_name,
            query_string=query_string,
            repos_found=len(repos),
            repos_analyzed=len(analyzed),
            high_score_found=high_score,
            duration_seconds=duration,
        )

        logger.info(f"Scan complete: {len(analyzed)} analyzed, {high_score} high score, {duration:.1f}s")
        return analyzed

    def scan_all(self, deep_analysis: bool = True) -> Dict[str, List[Dict]]:
        """Run all search queries."""
        results = {}
        for query_name in SEARCH_QUERIES:
            results[query_name] = self.scan_query(query_name, deep_analysis)
        return results

    def scan_repo(self, full_name: str, deep_analysis: bool = True) -> Optional[Dict]:
        """Scan a single repo by full name."""
        owner, name = full_name.split("/") if "/" in full_name else ("", full_name)
        if not owner or not name:
            logger.error(f"Invalid repo name: {full_name}")
            return None

        repo_data = self.get_repo_details(owner, name)
        if not repo_data:
            return None

        analysis = self.analyze_repo(repo_data, deep_analysis=deep_analysis)
        db.save_repo(analysis)
        return analysis
