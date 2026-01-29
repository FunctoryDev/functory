"""
Module de scoring des repos GitHub
Calcule un score pondéré basé sur plusieurs critères
"""
import json
import math
import logging
from dataclasses import dataclass
from typing import Optional

from config import SCORING_WEIGHTS, MIN_STARS_THRESHOLD

logger = logging.getLogger(__name__)


@dataclass
class ScoreBreakdown:
    """Détail du scoring d'un repo."""
    star_growth: float = 0.0
    activity: float = 0.0
    api_feasibility: float = 0.0
    buzz_potential: float = 0.0
    historical: float = 0.0
    total: float = 0.0
    penalties: list = None

    def __post_init__(self):
        if self.penalties is None:
            self.penalties = []

    def to_dict(self) -> dict:
        return {
            "star_growth": round(self.star_growth, 2),
            "activity": round(self.activity, 2),
            "api_feasibility": round(self.api_feasibility, 2),
            "buzz_potential": round(self.buzz_potential, 2),
            "historical": round(self.historical, 2),
            "total": round(self.total, 2),
            "penalties": self.penalties
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


class RepoScorer:
    """Calcule le score d'un repo selon plusieurs critères pondérés."""

    # Seuils pour normalisation
    MAX_STARS_FOR_NORMALIZATION = 50000
    MAX_STARS_TODAY = 500
    MAX_STARS_WEEK = 3000
    MAX_FORKS = 10000
    MAX_COMMIT_FREQUENCY = 10  # commits par jour
    MAX_ISSUE_ACTIVITY = 20  # issues par jour
    MAX_TIMES_TRENDING = 10

    def __init__(self, weights: dict = None):
        self.weights = weights or SCORING_WEIGHTS

    def score_repo(self, repo_data: dict) -> tuple[float, ScoreBreakdown]:
        """
        Calcule le score total d'un repo.

        Args:
            repo_data: Dictionnaire contenant les données du repo

        Returns:
            Tuple (score_total, breakdown_détaillé)
        """
        breakdown = ScoreBreakdown()

        # 1. Score de croissance des étoiles (40%)
        breakdown.star_growth = self._score_star_growth(repo_data)

        # 2. Score d'activité (20%)
        breakdown.activity = self._score_activity(repo_data)

        # 3. Score de faisabilité API (20%)
        breakdown.api_feasibility = self._score_api_feasibility(repo_data)

        # 4. Score de potentiel viral / buzz (10%)
        breakdown.buzz_potential = self._score_buzz_potential(repo_data)

        # 5. Score historique trending (10%)
        breakdown.historical = self._score_historical(repo_data)

        # Calculer le total pondéré
        total = (
            breakdown.star_growth * self.weights["star_growth"] +
            breakdown.activity * self.weights["activity"] +
            breakdown.api_feasibility * self.weights["api_feasibility"] +
            breakdown.buzz_potential * self.weights["buzz_potential"] +
            breakdown.historical * self.weights["historical"]
        )

        # Appliquer les pénalités
        penalties = self._calculate_penalties(repo_data)
        breakdown.penalties = penalties

        for penalty_name, penalty_value in penalties:
            total *= (1 - penalty_value)
            logger.debug(f"Pénalité appliquée: {penalty_name} (-{penalty_value*100:.0f}%)")

        breakdown.total = max(0.0, min(100.0, total))

        return breakdown.total, breakdown

    def _score_star_growth(self, repo_data: dict) -> float:
        """
        Score basé sur la croissance des étoiles.
        Prend en compte: stars_today, stars_week, vélocité globale
        """
        stars = repo_data.get("stars", 0)
        stars_today = repo_data.get("stars_today", 0)
        stars_week = repo_data.get("stars_week", 0)

        # Si pas assez d'étoiles, score bas
        if stars < MIN_STARS_THRESHOLD:
            return 20.0

        # Score basé sur les stars d'aujourd'hui (très important)
        today_score = self._normalize(stars_today, self.MAX_STARS_TODAY) * 50

        # Score basé sur les stars de la semaine
        week_score = self._normalize(stars_week, self.MAX_STARS_WEEK) * 30

        # Score basé sur le total (repos établis)
        total_score = self._normalize_log(stars, self.MAX_STARS_FOR_NORMALIZATION) * 20

        return min(100.0, today_score + week_score + total_score)

    def _score_activity(self, repo_data: dict) -> float:
        """
        Score basé sur l'activité récente.
        Prend en compte: commits, issues, forks
        """
        commit_frequency = repo_data.get("commit_frequency", 0)
        issue_activity = repo_data.get("issue_activity", 0)
        forks_velocity = repo_data.get("forks_velocity", 0)
        open_issues = repo_data.get("open_issues", 0)

        # Score commits
        commit_score = self._normalize(commit_frequency, self.MAX_COMMIT_FREQUENCY) * 40

        # Score issues (activité = engagement communautaire)
        issue_score = self._normalize(issue_activity, self.MAX_ISSUE_ACTIVITY) * 30

        # Score forks (adoption)
        forks_score = self._normalize(forks_velocity, 5) * 20  # 5 forks/jour = excellent

        # Bonus pour issues ouvertes raisonnables (pas trop, pas trop peu)
        if 5 <= open_issues <= 50:
            issue_bonus = 10
        elif open_issues > 100:
            issue_bonus = -5  # Pénalité si trop d'issues non résolues
        else:
            issue_bonus = 0

        return min(100.0, max(0.0, commit_score + issue_score + forks_score + issue_bonus))

    def _score_api_feasibility(self, repo_data: dict) -> float:
        """
        Score basé sur la faisabilité de transformation en API.
        Utilise le score pré-calculé par l'analyzer.
        """
        api_score = repo_data.get("api_feasibility_score", 50)

        # Bonus pour la présence d'exemples
        if repo_data.get("has_examples"):
            api_score += 10

        # Bonus pour les notebooks (facilité d'intégration)
        if repo_data.get("has_notebooks"):
            api_score += 5

        # Ajustement selon complexité
        complexity = repo_data.get("complexity_estimate", "medium")
        if complexity == "low":
            api_score += 15
        elif complexity == "high":
            api_score -= 10

        return min(100.0, max(0.0, api_score))

    def _score_buzz_potential(self, repo_data: dict) -> float:
        """
        Score basé sur le potentiel viral.
        Analyse le ratio stars/forks, les topics tendance, etc.
        """
        stars = repo_data.get("stars", 0)
        forks = repo_data.get("forks", 0)
        watchers = repo_data.get("watchers", 0)

        # Ratio stars/forks (haut = beaucoup d'intérêt, peu de forks = potentiel inexploité)
        if forks > 0:
            star_fork_ratio = stars / forks
            ratio_score = min(40, star_fork_ratio * 4)  # ratio de 10 = score 40
        else:
            ratio_score = 30 if stars > 100 else 10

        # Score basé sur les watchers (engagement passif)
        watcher_score = self._normalize_log(watchers, 1000) * 30

        # Analyse des domain tags pour le buzz
        domain_tags_json = repo_data.get("domain_tags", "[]")
        try:
            domain_tags = json.loads(domain_tags_json) if isinstance(domain_tags_json, str) else domain_tags_json
        except json.JSONDecodeError:
            domain_tags = []

        # Bonus pour domaines tendance
        hot_domains = ["ai", "llm", "gpt", "ml", "machine-learning", "deep-learning", "automation"]
        hot_domain_count = sum(1 for d in domain_tags if d in hot_domains)
        domain_score = min(30, hot_domain_count * 10)

        return min(100.0, ratio_score + watcher_score + domain_score)

    def _score_historical(self, repo_data: dict) -> float:
        """
        Score basé sur l'historique trending.
        Repos qui apparaissent souvent en trending = plus fiables.
        """
        times_trending = repo_data.get("times_trending", 1)

        # Score logarithmique pour éviter de surpondérer
        trend_score = self._normalize_log(times_trending, self.MAX_TIMES_TRENDING) * 60

        # Bonus pour les repos récemment créés qui trending (nouveauté)
        created_at = repo_data.get("created_at", "")
        if created_at:
            try:
                from datetime import datetime
                created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                days_old = (datetime.now(created.tzinfo) - created).days
                if days_old < 30:  # Moins d'un mois
                    trend_score += 30
                elif days_old < 90:  # Moins de 3 mois
                    trend_score += 15
            except (ValueError, TypeError):
                pass

        return min(100.0, trend_score)

    def _calculate_penalties(self, repo_data: dict) -> list[tuple[str, float]]:
        """Calcule les pénalités à appliquer."""
        penalties = []

        # Pénalité si archivé ou désactivé
        if repo_data.get("archived"):
            penalties.append(("archived", 0.9))  # -90%

        if repo_data.get("disabled"):
            penalties.append(("disabled", 0.95))  # -95%

        # Pénalité si pas de description
        if not repo_data.get("description"):
            penalties.append(("no_description", 0.15))  # -15%

        # Pénalité si trop peu d'étoiles
        stars = repo_data.get("stars", 0)
        if stars < 10:
            penalties.append(("very_low_stars", 0.5))  # -50%
        elif stars < MIN_STARS_THRESHOLD:
            penalties.append(("low_stars", 0.2))  # -20%

        # Pénalité si pas d'activité récente
        commit_frequency = repo_data.get("commit_frequency", 0)
        if commit_frequency == 0:
            # Vérifier pushed_at
            pushed_at = repo_data.get("pushed_at", "")
            if pushed_at:
                try:
                    from datetime import datetime
                    pushed = datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
                    days_since_push = (datetime.now(pushed.tzinfo) - pushed).days
                    if days_since_push > 180:  # Plus de 6 mois
                        penalties.append(("stale", 0.3))  # -30%
                    elif days_since_push > 90:  # Plus de 3 mois
                        penalties.append(("inactive", 0.15))  # -15%
                except (ValueError, TypeError):
                    pass

        return penalties

    def _normalize(self, value: float, max_value: float) -> float:
        """Normalise une valeur entre 0 et 1."""
        if max_value <= 0:
            return 0.0
        return min(1.0, value / max_value)

    def _normalize_log(self, value: float, max_value: float) -> float:
        """Normalisation logarithmique pour les grandes valeurs."""
        if value <= 0:
            return 0.0
        if max_value <= 0:
            return 0.0
        log_value = math.log10(value + 1)
        log_max = math.log10(max_value + 1)
        return min(1.0, log_value / log_max)


def score_repo(repo_data: dict) -> tuple[float, dict]:
    """
    Fonction utilitaire pour scorer un repo.

    Args:
        repo_data: Données du repo

    Returns:
        Tuple (score, breakdown_dict)
    """
    scorer = RepoScorer()
    score, breakdown = scorer.score_repo(repo_data)
    return score, breakdown.to_dict()


# Instance globale
scorer = RepoScorer()
