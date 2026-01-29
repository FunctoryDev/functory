"""
Module principal de scan pour Functory Scouting
Orchestre la recherche, l'analyse et le stockage des prospects
"""
import time
import json
import logging
from typing import List, Dict, Optional
from datetime import datetime

from config import SEARCH_QUERIES, SCORE_THRESHOLDS
from db import db, AnalyzedRepo, DeveloperProspect
from github_fetcher import fetcher
from analyzer import analyzer

logger = logging.getLogger(__name__)


class FunctoryScanner:
    """
    Scanner principal pour identifier des prospects Functory.

    Workflow:
    1. Exécuter les requêtes de recherche GitHub
    2. Analyser chaque repo avec les 5 règles de scoring
    3. Regrouper les repos par owner pour créer des prospects
    4. Stocker les résultats dans la base de données
    """

    def __init__(self):
        self.db = db
        self.fetcher = fetcher
        self.analyzer = analyzer

    def run_full_scan(self, queries: List[str] = None, deep_analysis: bool = True) -> Dict:
        """
        Exécute un scan complet avec toutes les requêtes ou une sélection.

        Args:
            queries: Liste des noms de requêtes à exécuter (None = toutes)
            deep_analysis: Si True, fait une analyse approfondie de chaque repo

        Returns:
            Statistiques du scan
        """
        start_time = time.time()

        queries_to_run = queries or list(SEARCH_QUERIES.keys())
        logger.info(f"Démarrage du scan avec {len(queries_to_run)} requêtes")

        stats = {
            "queries_executed": 0,
            "repos_found": 0,
            "repos_analyzed": 0,
            "prospects_created": 0,
            "priority_found": 0,
            "opportunistic_found": 0,
            "errors": []
        }

        # Dictionnaire pour regrouper les repos par owner
        owner_repos: Dict[str, List[AnalyzedRepo]] = {}

        for query_name in queries_to_run:
            if query_name not in SEARCH_QUERIES:
                logger.warning(f"Requête inconnue: {query_name}")
                continue

            query_config = SEARCH_QUERIES[query_name]
            logger.info(f"Exécution de la requête: {query_name}")

            try:
                # Recherche GitHub
                query_start = time.time()
                repos = self.fetcher.search_repos(
                    query=query_config["query"],
                    language=query_config.get("language", "Python"),
                    per_page=30
                )
                stats["repos_found"] += len(repos)

                # Analyse de chaque repo
                high_score_count = 0
                for repo_data in repos:
                    try:
                        if deep_analysis:
                            analyzed = self.analyzer.analyze_repo(repo_data)
                        else:
                            # Analyse rapide
                            quick_result = self.analyzer.quick_analyze(repo_data)
                            analyzed = AnalyzedRepo(
                                full_name=quick_result["full_name"],
                                name=repo_data.get("name", ""),
                                owner=repo_data.get("owner", {}).get("login", ""),
                                description=repo_data.get("description", "") or "",
                                url=repo_data.get("html_url", ""),
                                stars=repo_data.get("stargazers_count", 0),
                                compute_score=quick_result["compute_score"],
                                friction_score=quick_result["friction_score"],
                                visibility_score=quick_result["visibility_score"],
                                adoption_score=quick_result["adoption_score"],
                                monetization_score=quick_result["monetization_score"],
                                functory_fit_score=quick_result["functory_fit_score"]
                            )

                        analyzed.search_query = query_name

                        # Déterminer la catégorie
                        if analyzed.functory_fit_score >= SCORE_THRESHOLDS["priority"]["min"]:
                            analyzed.score_category = "priority"
                            high_score_count += 1
                            stats["priority_found"] += 1
                        elif analyzed.functory_fit_score >= SCORE_THRESHOLDS["opportunistic"]["min"]:
                            analyzed.score_category = "opportunistic"
                            stats["opportunistic_found"] += 1
                        else:
                            analyzed.score_category = "backlog"

                        # Sauvegarder le repo
                        self.db.upsert_repo(analyzed)
                        stats["repos_analyzed"] += 1

                        # Regrouper par owner
                        owner = analyzed.owner
                        if owner:
                            if owner not in owner_repos:
                                owner_repos[owner] = []
                            owner_repos[owner].append(analyzed)

                    except Exception as e:
                        logger.error(f"Erreur analyse repo {repo_data.get('full_name')}: {e}")
                        stats["errors"].append(str(e))

                # Log du scan
                query_duration = time.time() - query_start
                self.db.log_scan(
                    query_name=query_name,
                    query_string=query_config["query"],
                    repos_found=len(repos),
                    repos_analyzed=len(repos),
                    high_score_found=high_score_count,
                    duration_seconds=query_duration
                )

                stats["queries_executed"] += 1
                logger.info(f"Requête {query_name}: {len(repos)} repos, {high_score_count} high-score")

            except Exception as e:
                logger.error(f"Erreur requête {query_name}: {e}")
                stats["errors"].append(f"{query_name}: {str(e)}")
                self.db.log_scan(
                    query_name=query_name,
                    query_string=query_config.get("query", ""),
                    repos_found=0,
                    repos_analyzed=0,
                    high_score_found=0,
                    duration_seconds=0,
                    success=False,
                    error=str(e)
                )

        # Créer/mettre à jour les prospects pour chaque owner
        logger.info(f"Création des prospects pour {len(owner_repos)} owners")
        for owner, repos in owner_repos.items():
            try:
                prospect = self.analyzer.analyze_user(owner, repos)
                self.db.upsert_prospect(prospect)
                stats["prospects_created"] += 1
            except Exception as e:
                logger.error(f"Erreur création prospect {owner}: {e}")
                stats["errors"].append(f"prospect_{owner}: {str(e)}")

        stats["duration_seconds"] = time.time() - start_time
        logger.info(f"Scan terminé en {stats['duration_seconds']:.1f}s: "
                    f"{stats['repos_analyzed']} repos, {stats['prospects_created']} prospects")

        return stats

    def scan_single_repo(self, full_name: str) -> Optional[AnalyzedRepo]:
        """
        Analyse un repo spécifique par son nom complet (owner/repo).

        Args:
            full_name: Nom complet du repo (ex: "pytorch/pytorch")

        Returns:
            AnalyzedRepo ou None si erreur
        """
        logger.info(f"Scan du repo: {full_name}")

        try:
            # Récupérer les données du repo
            repo_data = self.fetcher.get_repo(full_name)
            if not repo_data:
                logger.error(f"Repo non trouvé: {full_name}")
                return None

            # Analyser
            analyzed = self.analyzer.analyze_repo(repo_data)

            # Déterminer la catégorie
            if analyzed.functory_fit_score >= SCORE_THRESHOLDS["priority"]["min"]:
                analyzed.score_category = "priority"
            elif analyzed.functory_fit_score >= SCORE_THRESHOLDS["opportunistic"]["min"]:
                analyzed.score_category = "opportunistic"
            else:
                analyzed.score_category = "backlog"

            # Sauvegarder
            self.db.upsert_repo(analyzed)

            # Mettre à jour le prospect
            owner = analyzed.owner
            if owner:
                owner_repos = self.db.get_repos_by_owner(owner)
                prospect = self.analyzer.analyze_user(owner, owner_repos)
                self.db.upsert_prospect(prospect)

            return analyzed

        except Exception as e:
            logger.error(f"Erreur scan repo {full_name}: {e}")
            return None

    def scan_user_repos(self, username: str, limit: int = 10) -> Optional[DeveloperProspect]:
        """
        Analyse les repos d'un utilisateur spécifique.

        Args:
            username: GitHub username
            limit: Nombre max de repos à analyser

        Returns:
            DeveloperProspect ou None si erreur
        """
        logger.info(f"Scan des repos de l'utilisateur: {username}")

        try:
            # Récupérer les repos de l'utilisateur
            repos_data = self.fetcher.get_user_repos(username, per_page=limit)
            if not repos_data:
                logger.error(f"Aucun repo trouvé pour: {username}")
                return None

            analyzed_repos = []
            for repo_data in repos_data:
                try:
                    analyzed = self.analyzer.analyze_repo(repo_data)

                    # Déterminer la catégorie
                    if analyzed.functory_fit_score >= SCORE_THRESHOLDS["priority"]["min"]:
                        analyzed.score_category = "priority"
                    elif analyzed.functory_fit_score >= SCORE_THRESHOLDS["opportunistic"]["min"]:
                        analyzed.score_category = "opportunistic"
                    else:
                        analyzed.score_category = "backlog"

                    self.db.upsert_repo(analyzed)
                    analyzed_repos.append(analyzed)

                except Exception as e:
                    logger.error(f"Erreur analyse repo {repo_data.get('full_name')}: {e}")

            # Créer le prospect
            if analyzed_repos:
                prospect = self.analyzer.analyze_user(username, analyzed_repos)
                self.db.upsert_prospect(prospect)
                return prospect

            return None

        except Exception as e:
            logger.error(f"Erreur scan user {username}: {e}")
            return None

    def get_priority_prospects(self, limit: int = 50) -> List[DeveloperProspect]:
        """Récupère les prospects prioritaires (score >= 8)."""
        return self.db.get_prospects(
            min_score=SCORE_THRESHOLDS["priority"]["min"],
            order_by="functory_fit_score",
            limit=limit
        )

    def get_opportunistic_prospects(self, limit: int = 50) -> List[DeveloperProspect]:
        """Récupère les prospects opportunistes (score 5-7)."""
        return self.db.get_prospects(
            min_score=SCORE_THRESHOLDS["opportunistic"]["min"],
            order_by="functory_fit_score",
            limit=limit
        )

    def get_priority_repos(self, limit: int = 50) -> List[AnalyzedRepo]:
        """Récupère les repos prioritaires."""
        return self.db.get_repos(
            score_category="priority",
            order_by="functory_fit_score",
            limit=limit
        )

    def search(self, query: str, search_type: str = "repos") -> List:
        """
        Recherche dans les données existantes.

        Args:
            query: Terme de recherche
            search_type: "repos" ou "prospects"

        Returns:
            Liste de résultats
        """
        if search_type == "prospects":
            return self.db.search_prospects(query)
        else:
            return self.db.search_repos(query)


# Instance globale
scanner = FunctoryScanner()
