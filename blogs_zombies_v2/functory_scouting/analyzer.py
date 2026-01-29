"""
Module d'analyse des repos pour Functory Scouting
Applique les 5 règles de scoring et détecte les profils cibles
"""
import re
import json
import logging
from typing import Optional, List, Dict, Tuple, Any
from datetime import datetime, timedelta

from config import (
    TARGET_PROFILES,
    COMPUTE_INDICATORS,
    FRICTION_INDICATORS,
    VISIBILITY_INDICATORS,
    ADOPTION_INDICATORS,
    MONETIZATION_INDICATORS,
    SCORE_THRESHOLDS
)
from github_fetcher import fetcher
from db import AnalyzedRepo, DeveloperProspect

logger = logging.getLogger(__name__)


class FunctoryAnalyzer:
    """
    Analyse les repos GitHub selon les 5 règles de scoring Functory.

    Scoring:
    - Compute: +3 (code compute-intensif)
    - Friction: +3 (difficile à déployer)
    - Visibility: +2 (cherche de la visibilité)
    - Adoption: +2 (cherche de l'adoption)
    - Monetization: +2 (veut monétiser)

    Total max: 12 points
    """

    # Patterns ML/GPU
    ML_FRAMEWORKS = [
        "pytorch", "torch", "tensorflow", "keras", "jax", "flax",
        "transformers", "diffusers", "huggingface"
    ]
    GPU_PATTERNS = [
        r"\.cuda\(\)", r"\.to\(['\"]cuda", r"torch\.device",
        r"cuda", r"gpu", r"nvidia", r"cudnn"
    ]
    HPC_PATTERNS = [
        "mpi4py", "mpi", "numba", "cupy", "dask", "ray"
    ]

    def __init__(self):
        self.fetcher = fetcher

    def analyze_repo(self, repo_data: Dict) -> AnalyzedRepo:
        """
        Analyse complète d'un repo GitHub.

        Args:
            repo_data: Données du repo depuis l'API GitHub

        Returns:
            AnalyzedRepo avec tous les scores calculés
        """
        full_name = repo_data.get("full_name", "")
        logger.info(f"Analyse du repo: {full_name}")

        # Créer l'objet repo
        repo = AnalyzedRepo(
            full_name=full_name,
            name=repo_data.get("name", ""),
            owner=repo_data.get("owner", {}).get("login", ""),
            description=repo_data.get("description", "") or "",
            url=repo_data.get("html_url", ""),
            stars=repo_data.get("stargazers_count", 0),
            forks=repo_data.get("forks_count", 0),
            open_issues=repo_data.get("open_issues_count", 0),
            watchers=repo_data.get("watchers_count", 0),
            language=repo_data.get("language", "Python") or "Python",
            created_at=repo_data.get("created_at", ""),
            updated_at=repo_data.get("updated_at", ""),
            pushed_at=repo_data.get("pushed_at", ""),
            topics=json.dumps(repo_data.get("topics", [])),
            license=repo_data.get("license", {}).get("spdx_id", "") if repo_data.get("license") else "",
            size_kb=repo_data.get("size", 0)
        )

        # Récupérer le README
        readme = self.fetcher.get_repo_readme(full_name)
        readme_lower = (readme or "").lower()

        # Récupérer la structure des fichiers
        contents = self.fetcher.get_repo_contents(full_name)
        file_names = [f.get("name", "").lower() for f in (contents or [])]

        # Récupérer les issues récentes
        issues = self.fetcher.get_repo_issues(full_name, per_page=20)

        # Texte combiné pour analyse
        topics = repo_data.get("topics", [])
        combined_text = f"{repo.name} {repo.description} {' '.join(topics)} {readme_lower}".lower()

        # =====================================================================
        # RÈGLE 1: Score Compute (+3 max)
        # =====================================================================
        compute_score, compute_indicators = self._score_compute(combined_text, file_names, readme)
        repo.compute_score = compute_score
        repo.compute_indicators = json.dumps(compute_indicators)

        # Détection ML/GPU
        repo.has_ml_framework = any(fw in combined_text for fw in self.ML_FRAMEWORKS)
        repo.has_cuda = any(re.search(p, combined_text) for p in self.GPU_PATTERNS)

        # =====================================================================
        # RÈGLE 2: Score Friction (+3 max)
        # =====================================================================
        friction_score, friction_indicators = self._score_friction(combined_text, file_names, contents)
        repo.friction_score = friction_score
        repo.friction_indicators = json.dumps(friction_indicators)

        # Détection fichiers
        repo.has_dockerfile = "dockerfile" in file_names or any("docker" in f for f in file_names)
        repo.has_requirements = "requirements.txt" in file_names or "environment.yml" in file_names
        repo.has_notebooks = any(f.endswith(".ipynb") for f in file_names)

        # =====================================================================
        # RÈGLE 3: Score Visibility (+2 max)
        # =====================================================================
        visibility_score, visibility_indicators = self._score_visibility(combined_text, repo_data)
        repo.visibility_score = visibility_score
        repo.visibility_indicators = json.dumps(visibility_indicators)

        # =====================================================================
        # RÈGLE 4: Score Adoption (+2 max)
        # =====================================================================
        adoption_score, adoption_indicators = self._score_adoption(combined_text, issues, readme)
        repo.adoption_score = adoption_score
        repo.adoption_indicators = json.dumps(adoption_indicators)

        # =====================================================================
        # RÈGLE 5: Score Monetization (+2 max)
        # =====================================================================
        monetization_score, monetization_indicators = self._score_monetization(combined_text, readme)
        repo.monetization_score = monetization_score
        repo.monetization_indicators = json.dumps(monetization_indicators)

        # =====================================================================
        # Score Total et Catégorie
        # =====================================================================
        repo.functory_fit_score = (
            compute_score +
            friction_score +
            visibility_score +
            adoption_score +
            monetization_score
        )

        # Déterminer la catégorie
        if repo.functory_fit_score >= SCORE_THRESHOLDS["priority"]["min"]:
            repo.score_category = "priority"
        elif repo.functory_fit_score >= SCORE_THRESHOLDS["opportunistic"]["min"]:
            repo.score_category = "opportunistic"
        else:
            repo.score_category = "backlog"

        # =====================================================================
        # Détection du profil
        # =====================================================================
        profile_type, profile_confidence = self._detect_profile(combined_text, repo)
        repo.profile_type = profile_type
        repo.profile_confidence = profile_confidence

        # Analyse README et Issues
        repo.readme_analysis = json.dumps(self._analyze_readme(readme))
        repo.issues_analysis = json.dumps(self._analyze_issues(issues))

        logger.info(f"Repo {full_name}: score={repo.functory_fit_score}, category={repo.score_category}, profile={profile_type}")

        return repo

    def _score_compute(self, combined_text: str, file_names: List[str], readme: Optional[str]) -> Tuple[float, List[str]]:
        """
        RÈGLE 1: Le code doit nécessiter du compute (+3 max)

        Indicateurs:
        - Import PyTorch / TensorFlow / JAX
        - Utilisation de CUDA, cupy, numba, mpi4py
        - Appels à .to(device) / .cuda()
        - Simulation (physics, RL, diffusion)
        - Entraînement / inference ML
        """
        score = 0.0
        indicators = []

        # Vérifier les keywords
        for keyword in COMPUTE_INDICATORS["keywords"]:
            if keyword in combined_text:
                indicators.append(keyword)

        # Score proportionnel au nombre d'indicateurs (max 3)
        if len(indicators) >= 5:
            score = 3.0
        elif len(indicators) >= 3:
            score = 2.5
        elif len(indicators) >= 2:
            score = 2.0
        elif len(indicators) >= 1:
            score = 1.0

        # Bonus pour patterns GPU spécifiques dans le README
        if readme:
            for pattern in self.GPU_PATTERNS:
                if re.search(pattern, readme, re.IGNORECASE):
                    score = min(3.0, score + 0.5)
                    indicators.append(f"gpu_pattern:{pattern}")

        return min(score, COMPUTE_INDICATORS["max_score"]), indicators[:10]

    def _score_friction(self, combined_text: str, file_names: List[str], contents: Optional[List]) -> Tuple[float, List[str]]:
        """
        RÈGLE 2: Le projet doit être difficile à déployer (+3 max)

        Signes:
        - requirements.txt > 20 packages
        - présence de Dockerfile (bon signe)
        - dépendances C++ / Rust
        - instructions longues dans README
        - installation conda complexe
        - erreurs fréquentes dans issues
        """
        score = 0.0
        indicators = []

        # Vérifier les fichiers de config
        for pattern in FRICTION_INDICATORS["file_patterns"]:
            pattern_lower = pattern.lower()
            if any(pattern_lower in f for f in file_names):
                indicators.append(f"file:{pattern}")
                score += 0.5

        # Vérifier les keywords
        for keyword in FRICTION_INDICATORS["keywords"]:
            if keyword in combined_text:
                indicators.append(keyword)

        # Dockerfile = signe de complexité + bonne pratique
        if "dockerfile" in file_names:
            score += 1.0
            indicators.append("has_dockerfile")

        # Conda = souvent plus complexe
        if "environment.yml" in file_names or "conda" in combined_text:
            score += 0.5
            indicators.append("conda_env")

        # Dépendances natives
        if any(x in combined_text for x in ["c++", "cython", "pybind", "rust", "cmake"]):
            score += 0.5
            indicators.append("native_deps")

        # Score minimum basé sur le nombre d'indicateurs
        if len(indicators) >= 4:
            score = max(score, 2.5)
        elif len(indicators) >= 2:
            score = max(score, 1.5)

        return min(score, FRICTION_INDICATORS["max_score"]), indicators[:10]

    def _score_visibility(self, combined_text: str, repo_data: Dict) -> Tuple[float, List[str]]:
        """
        RÈGLE 3: Le créateur cherche de la visibilité (+2 max)

        Signes:
        - tweet "I built this"
        - Hugging Face Space
        - post reddit avec feedback
        - repo trending GitHub
        - projet "Show HN"
        """
        score = 0.0
        indicators = []

        # Vérifier les keywords
        for keyword in VISIBILITY_INDICATORS["keywords"]:
            if keyword in combined_text:
                indicators.append(keyword)
                score += 0.3

        # Présence externe
        for presence in VISIBILITY_INDICATORS["external_presence"]:
            if presence in combined_text:
                indicators.append(f"external:{presence}")
                score += 0.3

        # Beaucoup d'étoiles = visibilité
        stars = repo_data.get("stargazers_count", 0)
        if stars >= 500:
            score += 0.5
            indicators.append(f"stars:{stars}")
        elif stars >= 200:
            score += 0.3
            indicators.append(f"stars:{stars}")

        # Trending = grosse visibilité
        if "trending" in combined_text:
            score += 0.5
            indicators.append("trending")

        return min(score, VISIBILITY_INDICATORS["max_score"]), indicators[:10]

    def _score_adoption(self, combined_text: str, issues: List[Dict], readme: Optional[str]) -> Tuple[float, List[str]]:
        """
        RÈGLE 4: Le créateur cherche de l'adoption (+2 max)

        Signes:
        - issues "how to run this?"
        - README proposant une démo mais pas d'hébergement
        - lien vers Colab uniquement
        - instructions longues pour installer les weights
        """
        score = 0.0
        indicators = []

        # Vérifier les keywords dans le README
        for keyword in ADOPTION_INDICATORS["keywords"]:
            if keyword in combined_text:
                indicators.append(keyword)
                score += 0.2

        # Analyser les issues
        if issues:
            issues_text = " ".join([
                f"{i.get('title', '')} {i.get('body', '')}"
                for i in issues[:10]
            ]).lower()

            for keyword in ADOPTION_INDICATORS["issues_keywords"]:
                if keyword in issues_text:
                    indicators.append(f"issue:{keyword}")
                    score += 0.3

        # Colab = veut de l'adoption mais pas d'infra
        if "colab" in combined_text or "open in colab" in combined_text:
            score += 0.5
            indicators.append("colab_link")

        # Weights/checkpoint = modèle lourd
        if "weights" in combined_text or "checkpoint" in combined_text or "pretrained" in combined_text:
            score += 0.3
            indicators.append("pretrained_model")

        return min(score, ADOPTION_INDICATORS["max_score"]), indicators[:10]

    def _score_monetization(self, combined_text: str, readme: Optional[str]) -> Tuple[float, List[str]]:
        """
        RÈGLE 5: Le créateur veut monétiser (+2 max) - Optionnel mais puissant

        Signes:
        - demande de soutien Patreon
        - mention de licence commerciale
        - offre d'un modèle "pro"
        - dépôt avec pricing, commercial use
        """
        score = 0.0
        indicators = []

        # Vérifier les keywords
        for keyword in MONETIZATION_INDICATORS["keywords"]:
            if keyword in combined_text:
                indicators.append(keyword)
                score += 0.4

        # Patterns de monétisation spécifiques
        monetization_patterns = [
            (r"buy me a coffee", 0.3),
            (r"sponsor", 0.3),
            (r"patreon\.com", 0.4),
            (r"commercial license", 0.5),
            (r"enterprise", 0.4),
            (r"pro version", 0.5),
            (r"pricing", 0.4)
        ]

        readme_lower = (readme or "").lower()
        for pattern, points in monetization_patterns:
            if re.search(pattern, readme_lower):
                score += points
                indicators.append(pattern)

        return min(score, MONETIZATION_INDICATORS["max_score"]), indicators[:10]

    def _detect_profile(self, combined_text: str, repo: AnalyzedRepo) -> Tuple[str, float]:
        """
        Détecte le profil cible parmi les 4 types définis.

        Returns:
            Tuple (profile_type, confidence)
        """
        scores = {}

        # Profile 1: Dev ML/AI indépendant
        ml_score = 0
        if repo.has_ml_framework:
            ml_score += 3
        if repo.has_cuda:
            ml_score += 2
        if repo.has_notebooks:
            ml_score += 1
        if any(x in combined_text for x in ["inference", "train", "model", "neural"]):
            ml_score += 1
        scores["ml_ai_dev"] = ml_score * TARGET_PROFILES["ml_ai_dev"]["weight"]

        # Profile 2: Dev HPC / simulation
        hpc_score = 0
        for pattern in self.HPC_PATTERNS:
            if pattern in combined_text:
                hpc_score += 2
        if any(x in combined_text for x in ["simulation", "physics", "scientific", "parallel"]):
            hpc_score += 2
        if repo.has_cuda and not repo.has_ml_framework:
            hpc_score += 1
        scores["hpc_simulation"] = hpc_score * TARGET_PROFILES["hpc_simulation"]["weight"]

        # Profile 3: Créateur projet viral
        viral_score = 0
        if repo.stars >= 500:
            viral_score += 3
        elif repo.stars >= 200:
            viral_score += 2
        if repo.visibility_score >= 1.5:
            viral_score += 2
        if "trending" in combined_text:
            viral_score += 2
        scores["viral_project"] = viral_score * TARGET_PROFILES["viral_project"]["weight"]

        # Profile 4: Chercheur / PhD
        research_score = 0
        if any(x in combined_text for x in ["paper", "arxiv", "research", "phd", "publication"]):
            research_score += 3
        if any(x in combined_text for x in ["implementation", "reproduce", "experiment"]):
            research_score += 1
        if repo.has_notebooks:
            research_score += 1
        scores["researcher_phd"] = research_score * TARGET_PROFILES["researcher_phd"]["weight"]

        # Déterminer le meilleur profil
        if not scores or max(scores.values()) == 0:
            return "", 0.0

        best_profile = max(scores, key=scores.get)
        max_score = scores[best_profile]

        # Calculer la confidence (normalisée)
        total_possible = max(sum(scores.values()), 1)
        confidence = min(1.0, max_score / (total_possible * 0.5))

        return best_profile, round(confidence, 2)

    def _analyze_readme(self, readme: Optional[str]) -> Dict:
        """Analyse le README pour extraire des informations utiles."""
        if not readme:
            return {"has_readme": False}

        readme_lower = readme.lower()
        analysis = {
            "has_readme": True,
            "length": len(readme),
            "has_installation": any(x in readme_lower for x in ["installation", "install", "setup"]),
            "has_usage": any(x in readme_lower for x in ["usage", "how to use", "example"]),
            "has_demo": any(x in readme_lower for x in ["demo", "live", "try it"]),
            "has_api": "api" in readme_lower,
            "has_docker": "docker" in readme_lower,
            "has_colab": "colab" in readme_lower,
            "has_license": "license" in readme_lower,
            "code_blocks": len(re.findall(r"```", readme)),
            "links_count": len(re.findall(r"\[.*?\]\(.*?\)", readme))
        }

        return analysis

    def _analyze_issues(self, issues: List[Dict]) -> Dict:
        """Analyse les issues pour détecter des patterns d'adoption."""
        if not issues:
            return {"has_issues": False, "count": 0}

        analysis = {
            "has_issues": True,
            "count": len(issues),
            "open_count": sum(1 for i in issues if i.get("state") == "open"),
            "help_requests": 0,
            "installation_issues": 0,
            "feature_requests": 0
        }

        for issue in issues:
            title = (issue.get("title", "") or "").lower()
            body = (issue.get("body", "") or "").lower()
            text = f"{title} {body}"

            if any(x in text for x in ["how to", "help", "question", "?"]):
                analysis["help_requests"] += 1
            if any(x in text for x in ["install", "error", "cannot", "failed", "issue"]):
                analysis["installation_issues"] += 1
            if any(x in text for x in ["feature", "request", "would be nice", "suggestion"]):
                analysis["feature_requests"] += 1

        return analysis

    def analyze_user(self, username: str, repos: List[AnalyzedRepo]) -> DeveloperProspect:
        """
        Analyse un utilisateur basé sur ses repos analysés.

        Args:
            username: GitHub username
            repos: Liste des repos analysés appartenant à cet utilisateur

        Returns:
            DeveloperProspect avec les scores agrégés
        """
        logger.info(f"Analyse de l'utilisateur: {username}")

        # Récupérer les infos utilisateur
        user_data = self.fetcher.get_user(username)
        if not user_data:
            user_data = {}

        prospect = DeveloperProspect(
            github_username=username,
            github_url=user_data.get("html_url", f"https://github.com/{username}"),
            name=user_data.get("name", ""),
            email=user_data.get("email", ""),
            bio=user_data.get("bio", "") or "",
            company=user_data.get("company", "") or "",
            location=user_data.get("location", "") or "",
            twitter_username=user_data.get("twitter_username", "") or "",
            blog_url=user_data.get("blog", "") or "",
            followers=user_data.get("followers", 0),
            public_repos=user_data.get("public_repos", 0)
        )

        if not repos:
            return prospect

        # Agréger les scores des repos
        prospect.compute_score = max(r.compute_score for r in repos)
        prospect.friction_score = max(r.friction_score for r in repos)
        prospect.visibility_score = max(r.visibility_score for r in repos)
        prospect.adoption_score = max(r.adoption_score for r in repos)
        prospect.monetization_score = max(r.monetization_score for r in repos)

        # Score total = meilleur score parmi les repos
        best_repo = max(repos, key=lambda r: r.functory_fit_score)
        prospect.functory_fit_score = best_repo.functory_fit_score
        prospect.best_repo = best_repo.full_name

        # Profil = profil le plus fréquent/confiant
        profile_votes = {}
        for repo in repos:
            if repo.profile_type:
                if repo.profile_type not in profile_votes:
                    profile_votes[repo.profile_type] = []
                profile_votes[repo.profile_type].append(repo.profile_confidence)

        if profile_votes:
            best_profile = max(profile_votes, key=lambda p: sum(profile_votes[p]))
            prospect.profile_type = best_profile
            prospect.profile_confidence = max(profile_votes[best_profile])

        # Liste des repos analysés
        prospect.repos_analyzed = json.dumps([r.full_name for r in repos])

        # Tags basés sur les caractéristiques
        tags = []
        if any(r.has_ml_framework for r in repos):
            tags.append("ml")
        if any(r.has_cuda for r in repos):
            tags.append("gpu")
        if any(r.has_notebooks for r in repos):
            tags.append("notebooks")
        if prospect.functory_fit_score >= 8:
            tags.append("priority")
        prospect.tags = json.dumps(tags)

        logger.info(f"Prospect {username}: score={prospect.functory_fit_score}, profile={prospect.profile_type}")

        return prospect

    def quick_analyze(self, repo_data: Dict) -> Dict:
        """
        Analyse rapide sans appels API supplémentaires.
        Utile pour un premier tri.
        """
        name = repo_data.get("name", "")
        description = repo_data.get("description", "") or ""
        topics = repo_data.get("topics", [])
        combined_text = f"{name} {description} {' '.join(topics)}".lower()

        # Score simplifié
        compute_score = sum(0.5 for kw in COMPUTE_INDICATORS["keywords"][:10] if kw in combined_text)
        friction_score = sum(0.5 for kw in FRICTION_INDICATORS["keywords"][:10] if kw in combined_text)
        visibility_score = 0.5 if repo_data.get("stargazers_count", 0) >= 100 else 0
        adoption_score = sum(0.3 for kw in ADOPTION_INDICATORS["keywords"][:10] if kw in combined_text)
        monetization_score = sum(0.3 for kw in MONETIZATION_INDICATORS["keywords"][:10] if kw in combined_text)

        total = (
            min(compute_score, 3) +
            min(friction_score, 3) +
            min(visibility_score, 2) +
            min(adoption_score, 2) +
            min(monetization_score, 2)
        )

        return {
            "full_name": repo_data.get("full_name", ""),
            "compute_score": min(compute_score, 3),
            "friction_score": min(friction_score, 3),
            "visibility_score": min(visibility_score, 2),
            "adoption_score": min(adoption_score, 2),
            "monetization_score": min(monetization_score, 2),
            "functory_fit_score": total,
            "quick": True
        }


# Instance globale
analyzer = FunctoryAnalyzer()
