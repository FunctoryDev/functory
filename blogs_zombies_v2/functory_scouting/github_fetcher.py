"""
Module de récupération des données GitHub
Fetch repos, users, README, issues via l'API GitHub
"""
import time
import logging
import base64
import re
from typing import Optional, List, Dict, Any
from urllib.parse import quote_plus

import requests

from config import (
    GITHUB_API_BASE,
    REQUEST_TIMEOUT,
    RATE_LIMIT_DELAY,
    MAX_REPOS_PER_SEARCH,
    get_github_headers
)

logger = logging.getLogger(__name__)


class GitHubFetcher:
    """Récupère les données depuis l'API GitHub."""

    def __init__(self):
        self.headers = get_github_headers()
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self._rate_limit_remaining = 5000
        self._rate_limit_reset = 0

    def _handle_rate_limit(self, response: requests.Response):
        """Gère le rate limiting de l'API GitHub."""
        self._rate_limit_remaining = int(response.headers.get("X-RateLimit-Remaining", 5000))
        self._rate_limit_reset = int(response.headers.get("X-RateLimit-Reset", 0))

        if self._rate_limit_remaining < 10:
            wait_time = max(0, self._rate_limit_reset - time.time()) + 5
            logger.warning(f"Rate limit proche, attente de {wait_time}s")
            time.sleep(wait_time)

    def _make_request(self, url: str, params: Dict = None) -> Optional[Dict]:
        """Effectue une requête GET avec gestion des erreurs."""
        try:
            time.sleep(RATE_LIMIT_DELAY)
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            self._handle_rate_limit(response)

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 403:
                logger.error(f"Rate limit atteint ou accès refusé: {url}")
            elif response.status_code == 404:
                logger.debug(f"Ressource non trouvée: {url}")
            else:
                logger.error(f"Erreur {response.status_code} pour {url}")

        except requests.RequestException as e:
            logger.error(f"Erreur de requête: {e}")

        return None

    def search_repos(
        self,
        query: str,
        language: str = "Python",
        sort: str = "stars",
        order: str = "desc",
        per_page: int = 30
    ) -> List[Dict]:
        """
        Recherche des repos sur GitHub.

        Args:
            query: Requête de recherche
            language: Langage de programmation
            sort: Critère de tri (stars, forks, updated)
            order: Ordre (asc, desc)
            per_page: Nombre de résultats par page

        Returns:
            Liste des repos trouvés
        """
        search_query = f"{query} language:{language}"
        url = f"{GITHUB_API_BASE}/search/repositories"
        params = {
            "q": search_query,
            "sort": sort,
            "order": order,
            "per_page": min(per_page, MAX_REPOS_PER_SEARCH)
        }

        logger.info(f"Recherche GitHub: {search_query}")
        result = self._make_request(url, params)

        if result and "items" in result:
            repos = result["items"]
            logger.info(f"Trouvé {len(repos)} repos (total: {result.get('total_count', '?')})")
            return repos

        return []

    def get_repo(self, full_name: str) -> Optional[Dict]:
        """Récupère les détails d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}"
        return self._make_request(url)

    def get_user(self, username: str) -> Optional[Dict]:
        """Récupère les informations d'un utilisateur GitHub."""
        url = f"{GITHUB_API_BASE}/users/{username}"
        return self._make_request(url)

    def get_repo_readme(self, full_name: str) -> Optional[str]:
        """Récupère le contenu du README d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/readme"
        result = self._make_request(url)

        if result and "content" in result:
            try:
                content = base64.b64decode(result["content"]).decode("utf-8")
                return content
            except Exception as e:
                logger.error(f"Erreur décodage README: {e}")

        return None

    def get_repo_contents(self, full_name: str, path: str = "") -> Optional[List[Dict]]:
        """Récupère la liste des fichiers à la racine d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/contents/{path}"
        result = self._make_request(url)

        if isinstance(result, list):
            return result
        return None

    def get_repo_file_content(self, full_name: str, path: str) -> Optional[str]:
        """Récupère le contenu d'un fichier spécifique."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/contents/{path}"
        result = self._make_request(url)

        if result and "content" in result:
            try:
                content = base64.b64decode(result["content"]).decode("utf-8")
                return content
            except Exception as e:
                logger.error(f"Erreur décodage fichier: {e}")

        return None

    def get_repo_issues(
        self,
        full_name: str,
        state: str = "all",
        per_page: int = 30
    ) -> List[Dict]:
        """Récupère les issues d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/issues"
        params = {
            "state": state,
            "per_page": per_page,
            "sort": "created",
            "direction": "desc"
        }
        result = self._make_request(url, params)
        return result if isinstance(result, list) else []

    def get_repo_commits(
        self,
        full_name: str,
        since: str = None,
        per_page: int = 30
    ) -> List[Dict]:
        """Récupère les commits récents d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/commits"
        params = {"per_page": per_page}
        if since:
            params["since"] = since

        result = self._make_request(url, params)
        return result if isinstance(result, list) else []

    def get_repo_languages(self, full_name: str) -> Dict[str, int]:
        """Récupère la répartition des langages d'un repo."""
        url = f"{GITHUB_API_BASE}/repos/{full_name}/languages"
        result = self._make_request(url)
        return result if isinstance(result, dict) else {}

    def get_trending_repos(self, language: str = "python", since: str = "daily") -> List[Dict]:
        """
        Récupère les repos trending (via recherche par étoiles récentes).
        Note: GitHub n'a pas d'API officielle pour trending, on simule.
        """
        # Recherche de repos créés récemment avec beaucoup d'étoiles
        from datetime import datetime, timedelta

        if since == "daily":
            days = 1
        elif since == "weekly":
            days = 7
        else:
            days = 30

        date_since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")

        # Recherche repos mis à jour récemment avec beaucoup d'étoiles
        query = f"language:{language} pushed:>={date_since} stars:>50"
        return self.search_repos(query, language=language, sort="stars", per_page=50)

    def check_file_exists(self, full_name: str, filename: str) -> bool:
        """Vérifie si un fichier existe dans le repo."""
        contents = self.get_repo_contents(full_name)
        if contents:
            return any(item.get("name", "").lower() == filename.lower() for item in contents)
        return False

    def get_user_repos(self, username: str, sort: str = "pushed", per_page: int = 30) -> List[Dict]:
        """Récupère les repos d'un utilisateur."""
        url = f"{GITHUB_API_BASE}/users/{username}/repos"
        params = {
            "sort": sort,
            "direction": "desc",
            "per_page": per_page
        }
        result = self._make_request(url, params)
        return result if isinstance(result, list) else []

    def get_user_starred(self, username: str, per_page: int = 30) -> List[Dict]:
        """Récupère les repos starred par un utilisateur."""
        url = f"{GITHUB_API_BASE}/users/{username}/starred"
        params = {"per_page": per_page}
        result = self._make_request(url, params)
        return result if isinstance(result, list) else []

    def search_code(self, query: str, language: str = "Python", per_page: int = 30) -> List[Dict]:
        """
        Recherche dans le code sur GitHub.
        Note: Rate limit plus strict pour la recherche de code.
        """
        search_query = f"{query} language:{language}"
        url = f"{GITHUB_API_BASE}/search/code"
        params = {
            "q": search_query,
            "per_page": per_page
        }

        # Rate limit plus conservateur pour code search
        time.sleep(RATE_LIMIT_DELAY * 2)
        result = self._make_request(url, params)

        if result and "items" in result:
            return result["items"]
        return []


# Instance globale
fetcher = GitHubFetcher()
