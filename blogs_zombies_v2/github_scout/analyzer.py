"""
Module d'analyse des repos GitHub
Extrait les features, détecte les patterns, évalue la faisabilité API
"""
import re
import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from config import (
    API_FEASIBILITY_KEYWORDS,
    HIGH_VALUE_DOMAINS,
    MIN_RECENT_COMMITS_DAYS,
    API_CATEGORIES,
    FUNCTORY_FIT_CRITERIA,
    FUNCTORY_FIT_BONUSES,
    FUNCTORY_FIT_PENALTIES
)
from github_fetcher import fetcher

logger = logging.getLogger(__name__)


class RepoAnalyzer:
    """Analyse les repos pour extraire des features et évaluer leur potentiel."""

    # Patterns pour détecter la structure du repo
    EXAMPLE_PATTERNS = [
        r"example", r"demo", r"sample", r"tutorial", r"quickstart",
        r"getting.?started", r"usage"
    ]
    NOTEBOOK_PATTERNS = [r"\.ipynb$"]
    TEST_PATTERNS = [r"test", r"spec", r"_test\.py$", r"test_.*\.py$"]

    # Patterns de complexité
    SIMPLE_FUNCTION_INDICATORS = [
        "single function", "one-liner", "simple", "lightweight",
        "minimal", "tiny", "micro", "small footprint"
    ]
    COMPLEX_INDICATORS = [
        "framework", "platform", "system", "infrastructure",
        "enterprise", "distributed", "cluster", "orchestration"
    ]

    def __init__(self):
        self.fetcher = fetcher

    def analyze_repo(self, repo_data: dict) -> dict:
        """
        Analyse complète d'un repo.
        Retourne les features enrichies.
        """
        full_name = repo_data.get("full_name", "")
        logger.info(f"Analyse du repo: {full_name}")

        analysis = {
            "keywords": [],
            "domain_tags": [],
            "api_categories": [],  # Nouvelles catégories Functory
            "complexity_estimate": "medium",
            "has_examples": False,
            "has_notebooks": False,
            "api_feasibility_score": 0.0,
            "functory_fit_score": 0.0,  # Score Functory Fit
            "commit_frequency": 0.0,
            "issue_activity": 0.0,
            "forks_velocity": 0.0,
            "stars_week": repo_data.get("stars_today", 0) * 7  # Estimation
        }

        # Analyser la description et le nom
        description = repo_data.get("description", "") or ""
        name = repo_data.get("name", "")
        topics = self._parse_topics(repo_data.get("topics", "[]"))

        # Extraire les mots-clés
        analysis["keywords"] = self._extract_keywords(name, description, topics)

        # Détecter les domaines
        analysis["domain_tags"] = self._detect_domains(name, description, topics)

        # Détecter les catégories API Functory
        analysis["api_categories"] = self._detect_api_categories(name, description, topics)

        # Analyser le contenu du repo (README, structure)
        readme = self.fetcher.fetch_repo_readme(full_name)
        if readme:
            readme_analysis = self._analyze_readme(readme)
            analysis["keywords"].extend(readme_analysis.get("keywords", []))
            analysis["has_examples"] = readme_analysis.get("has_examples", False)

        # Vérifier la structure du repo
        contents = self.fetcher.fetch_repo_contents(full_name)
        if contents:
            structure_analysis = self._analyze_structure(contents)
            analysis["has_notebooks"] = structure_analysis.get("has_notebooks", False)
            analysis["has_examples"] = analysis["has_examples"] or structure_analysis.get("has_examples", False)
            analysis["complexity_estimate"] = structure_analysis.get("complexity", "medium")

        # Calculer les métriques d'activité
        recent_commits = self.fetcher.fetch_recent_commits(full_name, MIN_RECENT_COMMITS_DAYS)
        analysis["commit_frequency"] = recent_commits / MIN_RECENT_COMMITS_DAYS

        issues_stats = self.fetcher.fetch_recent_issues(full_name, MIN_RECENT_COMMITS_DAYS)
        analysis["issue_activity"] = issues_stats.get("total", 0) / MIN_RECENT_COMMITS_DAYS

        # Calculer la vélocité des forks
        created_at = repo_data.get("created_at", "")
        forks = repo_data.get("forks", 0)
        analysis["forks_velocity"] = self._calculate_forks_velocity(created_at, forks)

        # Évaluer la faisabilité API
        analysis["api_feasibility_score"] = self._evaluate_api_feasibility(
            name=name,
            description=description,
            topics=topics,
            readme=readme,
            complexity=analysis["complexity_estimate"],
            has_examples=analysis["has_examples"]
        )

        # Calculer le score Functory Fit
        analysis["functory_fit_score"] = self._calculate_functory_fit_score(
            name=name,
            description=description,
            topics=topics,
            readme=readme,
            complexity=analysis["complexity_estimate"],
            has_examples=analysis["has_examples"],
            api_categories=analysis["api_categories"]
        )

        # Dédupliquer les keywords
        analysis["keywords"] = list(set(analysis["keywords"]))[:20]
        analysis["domain_tags"] = list(set(analysis["domain_tags"]))[:10]
        analysis["api_categories"] = list(set(analysis["api_categories"]))[:7]

        # Convertir en JSON pour stockage
        analysis["keywords"] = json.dumps(analysis["keywords"])
        analysis["domain_tags"] = json.dumps(analysis["domain_tags"])
        analysis["api_categories"] = json.dumps(analysis["api_categories"])

        logger.debug(f"Analyse terminée pour {full_name}: score API = {analysis['api_feasibility_score']}")
        return analysis

    def _parse_topics(self, topics_json: str) -> list[str]:
        """Parse les topics depuis JSON."""
        if isinstance(topics_json, list):
            return topics_json
        try:
            return json.loads(topics_json)
        except (json.JSONDecodeError, TypeError):
            return []

    def _extract_keywords(self, name: str, description: str, topics: list[str]) -> list[str]:
        """Extrait les mots-clés pertinents."""
        keywords = []

        # Du nom du repo
        name_parts = re.split(r"[-_\s]+", name.lower())
        keywords.extend([p for p in name_parts if len(p) > 2])

        # De la description
        if description:
            # Nettoyer et extraire les mots significatifs
            desc_clean = re.sub(r"[^\w\s-]", " ", description.lower())
            words = desc_clean.split()
            # Garder les mots de plus de 3 caractères, pas trop communs
            stopwords = {"the", "and", "for", "with", "this", "that", "from", "are", "was", "has", "have", "your", "you", "can", "will", "all", "any"}
            keywords.extend([w for w in words if len(w) > 3 and w not in stopwords])

        # Des topics
        keywords.extend(topics)

        return keywords

    def _detect_domains(self, name: str, description: str, topics: list[str]) -> list[str]:
        """Détecte les domaines pertinents."""
        domains = []
        combined_text = f"{name} {description} {' '.join(topics)}".lower()

        for domain in HIGH_VALUE_DOMAINS:
            if domain in combined_text:
                domains.append(domain)

        # Détections spécifiques
        domain_patterns = {
            "computer-vision": ["image", "vision", "cv", "opencv", "detection", "segmentation"],
            "nlp": ["text", "nlp", "language", "bert", "gpt", "transformer", "sentiment"],
            "audio": ["audio", "speech", "voice", "sound", "music", "tts", "stt"],
            "video": ["video", "stream", "ffmpeg", "youtube"],
            "pdf": ["pdf", "document", "ocr"],
            "web-scraping": ["scraper", "scraping", "crawler", "crawl"],
            "automation": ["automation", "automate", "bot", "workflow"],
            "api": ["api", "rest", "graphql", "endpoint"],
            "database": ["database", "sql", "nosql", "redis", "mongo"],
            "devops": ["docker", "kubernetes", "ci", "cd", "deploy"],
        }

        for domain, patterns in domain_patterns.items():
            if any(p in combined_text for p in patterns):
                domains.append(domain)

        return domains

    def _detect_api_categories(self, name: str, description: str, topics: list[str]) -> list[str]:
        """
        Détecte les catégories API Functory.
        Retourne une liste de catégories matchées avec leur score de confiance.
        """
        categories = []
        combined_text = f"{name} {description} {' '.join(topics)}".lower()

        # Pour chaque catégorie, compter les keywords matchés
        category_scores = {}
        for cat_id, cat_config in API_CATEGORIES.items():
            matches = sum(1 for kw in cat_config["keywords"] if kw in combined_text)
            if matches >= 1:  # Au moins 1 keyword pour être classifié
                category_scores[cat_id] = matches

        # Trier par nombre de matches et prendre les 3 meilleures
        sorted_cats = sorted(category_scores.items(), key=lambda x: x[1], reverse=True)

        # Retourner les top 3 catégories
        for cat_id, score in sorted_cats[:3]:
            categories.append(cat_id)

        return categories

    def _analyze_readme(self, readme: str) -> dict:
        """Analyse le contenu du README."""
        readme_lower = readme.lower()

        # Chercher des exemples
        has_examples = any(
            re.search(pattern, readme_lower)
            for pattern in self.EXAMPLE_PATTERNS
        )

        # Chercher des blocs de code
        code_blocks = re.findall(r"```[\w]*\n(.*?)```", readme, re.DOTALL)
        has_code_examples = len(code_blocks) > 0

        # Extraire des keywords du README
        keywords = []
        # Chercher les headers
        headers = re.findall(r"^#+\s+(.+)$", readme, re.MULTILINE)
        for header in headers:
            words = re.split(r"\s+", header.lower())
            keywords.extend([w for w in words if len(w) > 3])

        return {
            "has_examples": has_examples or has_code_examples,
            "keywords": keywords[:10],
            "code_block_count": len(code_blocks)
        }

    def _analyze_structure(self, contents: list[dict]) -> dict:
        """Analyse la structure des fichiers du repo."""
        has_notebooks = False
        has_examples = False
        file_count = 0
        dir_count = 0

        for item in contents:
            name = item.get("name", "").lower()
            item_type = item.get("type", "")

            if item_type == "file":
                file_count += 1
                if any(re.search(p, name) for p in self.NOTEBOOK_PATTERNS):
                    has_notebooks = True
            elif item_type == "dir":
                dir_count += 1
                if any(re.search(p, name) for p in self.EXAMPLE_PATTERNS):
                    has_examples = True

        # Estimer la complexité
        total_items = file_count + dir_count
        if total_items <= 5:
            complexity = "low"
        elif total_items <= 15:
            complexity = "medium"
        else:
            complexity = "high"

        return {
            "has_notebooks": has_notebooks,
            "has_examples": has_examples,
            "complexity": complexity,
            "file_count": file_count,
            "dir_count": dir_count
        }

    def _calculate_forks_velocity(self, created_at: str, forks: int) -> float:
        """Calcule la vélocité des forks (forks par jour)."""
        if not created_at or forks == 0:
            return 0.0

        try:
            created_date = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            days_since_creation = (datetime.now(created_date.tzinfo) - created_date).days
            if days_since_creation > 0:
                return forks / days_since_creation
        except (ValueError, TypeError):
            pass

        return 0.0

    def _evaluate_api_feasibility(
        self,
        name: str,
        description: str,
        topics: list[str],
        readme: Optional[str],
        complexity: str,
        has_examples: bool
    ) -> float:
        """
        Évalue la faisabilité de transformer le repo en API.
        Score de 0 à 100.
        """
        score = 50.0  # Score de base

        combined_text = f"{name} {description} {' '.join(topics)}".lower()
        if readme:
            combined_text += f" {readme[:2000].lower()}"

        # Bonus pour les mots-clés API-friendly
        api_keyword_matches = sum(1 for kw in API_FEASIBILITY_KEYWORDS if kw in combined_text)
        score += min(api_keyword_matches * 5, 20)  # Max +20

        # Bonus pour domaines à haute valeur
        domain_matches = sum(1 for d in HIGH_VALUE_DOMAINS if d in combined_text)
        score += min(domain_matches * 3, 15)  # Max +15

        # Ajustement selon la complexité
        complexity_adjustments = {
            "low": 15,
            "medium": 0,
            "high": -15
        }
        score += complexity_adjustments.get(complexity, 0)

        # Bonus si exemples disponibles
        if has_examples:
            score += 10

        # Patterns positifs (fonctions simples)
        if any(ind in combined_text for ind in self.SIMPLE_FUNCTION_INDICATORS):
            score += 10

        # Patterns négatifs (trop complexe)
        if any(ind in combined_text for ind in self.COMPLEX_INDICATORS):
            score -= 15

        # Bonus pour certains patterns de nom
        simple_name_patterns = [
            r"^py-?\w+$",  # py-something
            r"^\w+-py$",  # something-py
            r"^\w{3,12}$",  # nom court et simple
        ]
        if any(re.match(p, name.lower()) for p in simple_name_patterns):
            score += 5

        # Limiter entre 0 et 100
        return max(0.0, min(100.0, score))

    def _calculate_functory_fit_score(
        self,
        name: str,
        description: str,
        topics: list[str],
        readme: Optional[str],
        complexity: str,
        has_examples: bool,
        api_categories: list[str]
    ) -> float:
        """
        Calcule le score Functory Fit.
        Évalue si un repo est idéal pour un déploiement Functory:
        - Fonctions appelables à la demande
        - Compute élastique (GPU/CPU)
        - Workloads unitaires
        - Monétisable
        - Facilité de déploiement

        Score de 0 à 100.
        """
        score = 0.0
        combined_text = f"{name} {description} {' '.join(topics)}".lower()
        if readme:
            combined_text += f" {readme[:3000].lower()}"

        # Calculer le score pour chaque critère
        for criterion_id, criterion in FUNCTORY_FIT_CRITERIA.items():
            weight = criterion["weight"]
            keywords = criterion["keywords"]

            # Compter les matches
            matches = sum(1 for kw in keywords if kw in combined_text)

            # Score proportionnel au nombre de matches (max = weight)
            if matches > 0:
                # 1 match = 30% du weight, 2 = 50%, 3 = 70%, 4+ = 100%
                match_multiplier = min(0.3 + (matches - 1) * 0.2, 1.0)
                score += weight * match_multiplier

        # Appliquer les bonus
        # Bonus par catégorie
        for cat_id in api_categories:
            bonus_key = f"category_{cat_id}"
            if bonus_key in FUNCTORY_FIT_BONUSES:
                score += FUNCTORY_FIT_BONUSES[bonus_key]

        # Bonus complexité faible
        if complexity == "low":
            score += FUNCTORY_FIT_BONUSES.get("low_complexity", 0)

        # Bonus exemples
        if has_examples:
            score += FUNCTORY_FIT_BONUSES.get("has_examples", 0)

        # Appliquer les pénalités
        penalty_keywords = {
            "framework": ["framework", "full-stack", "boilerplate"],
            "platform": ["platform", "suite", "ecosystem"],
            "infrastructure": ["infrastructure", "infra", "iaac"],
            "database": ["database", "orm", "migration"],
            "server": ["server", "webserver", "http-server"],
            "daemon": ["daemon", "service", "background"],
            "service_long_running": ["continuous", "persistent", "long-running"]
        }

        for penalty_key, keywords in penalty_keywords.items():
            if any(kw in combined_text for kw in keywords):
                score += FUNCTORY_FIT_PENALTIES.get(penalty_key, 0)

        # Pénalité haute complexité
        if complexity == "high":
            score += FUNCTORY_FIT_PENALTIES.get("high_complexity", 0)

        # Limiter entre 0 et 100
        return max(0.0, min(100.0, score))

    def quick_analyze(self, repo_data: dict) -> dict:
        """
        Analyse rapide sans appels API supplémentaires.
        Utile pour un premier tri.
        """
        name = repo_data.get("name", "")
        description = repo_data.get("description", "") or ""
        topics = self._parse_topics(repo_data.get("topics", "[]"))

        keywords = self._extract_keywords(name, description, topics)
        domains = self._detect_domains(name, description, topics)
        api_categories = self._detect_api_categories(name, description, topics)

        # Estimation grossière de la faisabilité
        combined = f"{name} {description}".lower()
        api_score = 50.0
        api_score += sum(5 for kw in API_FEASIBILITY_KEYWORDS if kw in combined)
        api_score += sum(3 for d in HIGH_VALUE_DOMAINS if d in combined)
        # Bonus si dans une catégorie high_value
        for cat_id in api_categories:
            if API_CATEGORIES.get(cat_id, {}).get("high_value"):
                api_score += 5
        api_score = min(100.0, api_score)

        # Estimation rapide du Functory Fit Score
        functory_score = self._calculate_functory_fit_score(
            name=name,
            description=description,
            topics=topics,
            readme=None,
            complexity="medium",
            has_examples=False,
            api_categories=api_categories
        )

        return {
            "keywords": json.dumps(keywords[:15]),
            "domain_tags": json.dumps(domains[:10]),
            "api_categories": json.dumps(api_categories[:7]),
            "api_feasibility_score": api_score,
            "functory_fit_score": functory_score,
            "complexity_estimate": "medium",
            "has_examples": False,
            "has_notebooks": False,
            "commit_frequency": 0.0,
            "issue_activity": 0.0,
            "forks_velocity": 0.0,
            "stars_week": repo_data.get("stars_today", 0) * 7
        }


# Instance globale
analyzer = RepoAnalyzer()
