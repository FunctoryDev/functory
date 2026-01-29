"""
Module de récupération des repos GitHub trending
Utilise le scraping HTML comme fallback si l'API est rate-limited
"""
import re
import time
import json
import logging
import requests
from datetime import datetime, timedelta
from typing import Optional
from bs4 import BeautifulSoup

from config import (
    GITHUB_API_BASE,
    GITHUB_TRENDING_URL,
    DEFAULT_LANGUAGE,
    MAX_REPOS_PER_FETCH,
    REQUEST_TIMEOUT,
    RATE_LIMIT_DELAY,
    get_github_headers
)

logger = logging.getLogger(__name__)


class GitHubFetcher:
    """Récupère les repos trending de GitHub."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(get_github_headers())

    def fetch_trending(self, period: str = "daily", language: str = DEFAULT_LANGUAGE) -> list[dict]:
        """
        Récupère les repos trending.
        Essaie d'abord le scraping HTML (plus fiable pour trending),
        puis fallback sur l'API search si nécessaire.
        """
        logger.info(f"Récupération des repos trending ({period}, {language})")

        # Méthode principale: scraping HTML de la page trending
        repos = self._scrape_trending_page(period, language)

        if repos:
            logger.info(f"Scraping réussi: {len(repos)} repos récupérés")
            # Enrichir avec les données API pour chaque repo
            enriched_repos = self._enrich_repos_with_api(repos)
            return enriched_repos

        # Fallback: utiliser l'API search
        logger.warning("Scraping échoué, fallback sur l'API search")
        return self._search_trending_via_api(language)

    def _scrape_trending_page(self, period: str, language: str) -> list[dict]:
        """Scrape la page trending de GitHub."""
        url = f"{GITHUB_TRENDING_URL}?since={period}"
        logger.debug(f"Scraping: {url}")

        try:
            response = self.session.get(
                url,
                timeout=REQUEST_TIMEOUT,
                headers={"Accept": "text/html"}
            )
            response.raise_for_status()
        except requests.RequestException as e:
            logger.error(f"Erreur scraping trending: {e}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")
        repo_articles = soup.select("article.Box-row")

        repos = []
        for article in repo_articles[:MAX_REPOS_PER_FETCH]:
            try:
                repo_data = self._parse_trending_article(article)
                if repo_data:
                    repo_data["trending_period"] = period
                    repos.append(repo_data)
            except Exception as e:
                logger.warning(f"Erreur parsing article: {e}")
                continue

        return repos

    def _parse_trending_article(self, article) -> Optional[dict]:
        """Parse un article de repo trending."""
        # Nom du repo (owner/name)
        h2 = article.select_one("h2 a")
        if not h2:
            return None

        full_name = h2.get("href", "").strip("/")
        if not full_name or "/" not in full_name:
            return None

        owner, name = full_name.split("/", 1)

        # Description
        p_desc = article.select_one("p")
        description = p_desc.get_text(strip=True) if p_desc else ""

        # Langage
        lang_span = article.select_one("[itemprop='programmingLanguage']")
        language = lang_span.get_text(strip=True) if lang_span else "Unknown"

        # Stars totales
        stars_link = article.select_one("a[href$='/stargazers']")
        stars = 0
        if stars_link:
            stars_text = stars_link.get_text(strip=True).replace(",", "")
            stars = self._parse_number(stars_text)

        # Forks
        forks_link = article.select_one("a[href$='/forks']")
        forks = 0
        if forks_link:
            forks_text = forks_link.get_text(strip=True).replace(",", "")
            forks = self._parse_number(forks_text)

        # Stars aujourd'hui/cette semaine
        stars_today = 0
        stars_span = article.select_one("span.d-inline-block.float-sm-right")
        if stars_span:
            stars_text = stars_span.get_text(strip=True)
            match = re.search(r"([\d,]+)\s+stars?", stars_text)
            if match:
                stars_today = self._parse_number(match.group(1))

        # Built by (contributeurs)
        built_by = []
        contributors = article.select("span.d-inline-block a img")
        for img in contributors[:5]:
            alt = img.get("alt", "")
            if alt.startswith("@"):
                built_by.append(alt[1:])

        return {
            "full_name": full_name,
            "name": name,
            "owner": owner,
            "description": description,
            "language": language,
            "stars": stars,
            "forks": forks,
            "stars_today": stars_today,
            "url": f"https://github.com/{full_name}",
            "built_by": built_by
        }

    def _parse_number(self, text: str) -> int:
        """Parse un nombre avec gestion des suffixes k, m."""
        text = text.lower().replace(",", "").strip()
        if not text:
            return 0

        multiplier = 1
        if text.endswith("k"):
            multiplier = 1000
            text = text[:-1]
        elif text.endswith("m"):
            multiplier = 1000000
            text = text[:-1]

        try:
            return int(float(text) * multiplier)
        except ValueError:
            return 0

    def _enrich_repos_with_api(self, repos: list[dict]) -> list[dict]:
        """Enrichit les repos avec des données supplémentaires via l'API."""
        enriched = []

        for repo in repos:
            time.sleep(RATE_LIMIT_DELAY)  # Respecter le rate limit

            try:
                api_data = self._fetch_repo_details(repo["full_name"])
                if api_data:
                    repo.update(api_data)
            except Exception as e:
                logger.warning(f"Erreur enrichissement {repo['full_name']}: {e}")

            enriched.append(repo)

        return enriched

    def _fetch_repo_details(self, full_name: str) -> Optional[dict]:
        """Récupère les détails d'un repo via l'API."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}"
        logger.debug(f"API call: {url}")

        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)

            if response.status_code == 403:
                logger.warning("Rate limit atteint")
                return None

            if response.status_code == 404:
                logger.warning(f"Repo non trouvé: {full_name}")
                return None

            response.raise_for_status()
            data = response.json()

            return {
                "stars": data.get("stargazers_count", 0),
                "forks": data.get("forks_count", 0),
                "open_issues": data.get("open_issues_count", 0),
                "watchers": data.get("subscribers_count", 0),
                "size_kb": data.get("size", 0),
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", ""),
                "pushed_at": data.get("pushed_at", ""),
                "default_branch": data.get("default_branch", "main"),
                "topics": json.dumps(data.get("topics", [])),
                "license": data.get("license", {}).get("spdx_id", "") if data.get("license") else "",
                "archived": data.get("archived", False),
                "disabled": data.get("disabled", False),
                "homepage": data.get("homepage", ""),
            }
        except requests.RequestException as e:
            logger.error(f"Erreur API pour {full_name}: {e}")
            return None

    def _search_trending_via_api(self, language: str) -> list[dict]:
        """
        Fallback: utilise l'API search pour trouver des repos populaires récents.
        """
        # Chercher les repos créés ou mis à jour récemment avec beaucoup d'étoiles
        week_ago = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")

        url = f"{GITHUB_API_BASE}/search/repositories"
        params = {
            "q": f"language:{language} pushed:>{week_ago} stars:>100",
            "sort": "stars",
            "order": "desc",
            "per_page": MAX_REPOS_PER_FETCH
        }

        logger.debug(f"API search: {url} params={params}")

        try:
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            data = response.json()

            repos = []
            for item in data.get("items", []):
                repos.append({
                    "full_name": item["full_name"],
                    "name": item["name"],
                    "owner": item["owner"]["login"],
                    "description": item.get("description", "") or "",
                    "language": item.get("language", "Python"),
                    "stars": item.get("stargazers_count", 0),
                    "forks": item.get("forks_count", 0),
                    "open_issues": item.get("open_issues_count", 0),
                    "watchers": item.get("subscribers_count", 0),
                    "size_kb": item.get("size", 0),
                    "created_at": item.get("created_at", ""),
                    "updated_at": item.get("updated_at", ""),
                    "pushed_at": item.get("pushed_at", ""),
                    "default_branch": item.get("default_branch", "main"),
                    "topics": json.dumps(item.get("topics", [])),
                    "license": item.get("license", {}).get("spdx_id", "") if item.get("license") else "",
                    "url": item["html_url"],
                    "stars_today": 0,
                    "trending_period": "api_search"
                })

            logger.info(f"API search: {len(repos)} repos trouvés")
            return repos

        except requests.RequestException as e:
            logger.error(f"Erreur API search: {e}")
            return []

    def fetch_repo_readme(self, full_name: str) -> Optional[str]:
        """Récupère le README d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/readme"

        try:
            response = self.session.get(
                url,
                timeout=REQUEST_TIMEOUT,
                headers={"Accept": "application/vnd.github.raw"}
            )
            if response.status_code == 200:
                return response.text[:10000]  # Limiter la taille
            return None
        except requests.RequestException:
            return None

    def fetch_repo_contents(self, full_name: str, path: str = "") -> list[dict]:
        """Récupère le contenu d'un dossier du repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/contents/{path}"

        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200:
                return response.json()
            return []
        except requests.RequestException:
            return []

    def fetch_recent_commits(self, full_name: str, days: int = 14) -> int:
        """Compte les commits récents."""
        since = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"
        url = f"{GITHUB_API_BASE}/repos/{full_name}/commits"
        params = {"since": since, "per_page": 100}

        try:
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200:
                return len(response.json())
            return 0
        except requests.RequestException:
            return 0

    def fetch_recent_issues(self, full_name: str, days: int = 14) -> dict:
        """Récupère les stats des issues récentes."""
        since = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"
        url = f"{GITHUB_API_BASE}/repos/{full_name}/issues"
        params = {"since": since, "state": "all", "per_page": 100}

        try:
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200:
                issues = response.json()
                return {
                    "total": len(issues),
                    "open": sum(1 for i in issues if i.get("state") == "open"),
                    "closed": sum(1 for i in issues if i.get("state") == "closed")
                }
            return {"total": 0, "open": 0, "closed": 0}
        except requests.RequestException:
            return {"total": 0, "open": 0, "closed": 0}


# Instance globale
fetcher = GitHubFetcher()
