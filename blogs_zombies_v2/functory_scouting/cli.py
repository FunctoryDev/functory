"""
CLI pour Functory Scouting
Interface en ligne de commande pour le scan et l'analyse
"""
import sys
import json
import logging
import argparse
from typing import List

from config import SEARCH_QUERIES, SCORE_THRESHOLDS, LOG_FORMAT, LOG_LEVEL
from db import db
from scanner import scanner

# Configuration du logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format=LOG_FORMAT
)
logger = logging.getLogger(__name__)


def cmd_scan(args):
    """Exécute un scan complet ou partiel."""
    queries = args.queries.split(",") if args.queries else None
    deep = not args.quick

    print(f"Démarrage du scan (deep={deep})...")
    if queries:
        print(f"Requêtes: {', '.join(queries)}")
    else:
        print(f"Toutes les requêtes ({len(SEARCH_QUERIES)})")

    stats = scanner.run_full_scan(queries=queries, deep_analysis=deep)

    print("\n--- Résultats du scan ---")
    print(f"Requêtes exécutées: {stats['queries_executed']}")
    print(f"Repos trouvés: {stats['repos_found']}")
    print(f"Repos analysés: {stats['repos_analyzed']}")
    print(f"Prospects créés: {stats['prospects_created']}")
    print(f"Prioritaires (8-12): {stats['priority_found']}")
    print(f"Opportunistes (5-7): {stats['opportunistic_found']}")
    print(f"Durée: {stats['duration_seconds']:.1f}s")

    if stats['errors']:
        print(f"\nErreurs ({len(stats['errors'])}):")
        for err in stats['errors'][:5]:
            print(f"  - {err}")


def cmd_scan_repo(args):
    """Analyse un repo spécifique."""
    print(f"Analyse du repo: {args.repo}")

    result = scanner.scan_single_repo(args.repo)

    if result:
        print("\n--- Résultat ---")
        print(f"Repo: {result.full_name}")
        print(f"Stars: {result.stars}")
        print(f"Score total: {result.functory_fit_score}/12")
        print(f"Catégorie: {result.score_category}")
        print(f"Profil: {result.profile_type} (confidence: {result.profile_confidence})")
        print("\nDétail des scores:")
        print(f"  Compute:      {result.compute_score}/3")
        print(f"  Friction:     {result.friction_score}/3")
        print(f"  Visibility:   {result.visibility_score}/2")
        print(f"  Adoption:     {result.adoption_score}/2")
        print(f"  Monetization: {result.monetization_score}/2")
    else:
        print("Erreur: repo non trouvé ou erreur d'analyse")


def cmd_scan_user(args):
    """Analyse les repos d'un utilisateur."""
    print(f"Analyse de l'utilisateur: {args.user}")

    result = scanner.scan_user_repos(args.user, limit=args.limit)

    if result:
        print("\n--- Prospect ---")
        print(f"Username: {result.github_username}")
        print(f"Nom: {result.name}")
        print(f"Bio: {result.bio[:100]}..." if result.bio else "Bio: -")
        print(f"Followers: {result.followers}")
        print(f"Score total: {result.functory_fit_score}/12")
        print(f"Profil: {result.profile_type}")
        print(f"Meilleur repo: {result.best_repo}")
        print(f"Repos analysés: {json.loads(result.repos_analyzed)}")
    else:
        print("Erreur: utilisateur non trouvé ou erreur d'analyse")


def cmd_list_prospects(args):
    """Liste les prospects."""
    min_score = args.min_score or 0
    profile = args.profile
    status = args.status

    prospects = db.get_prospects(
        status=status,
        profile_type=profile,
        min_score=min_score,
        limit=args.limit
    )

    print(f"\n--- Prospects ({len(prospects)}) ---")
    print(f"{'Username':<25} {'Score':<6} {'Profile':<15} {'Status':<12} {'Best Repo':<30}")
    print("-" * 90)

    for p in prospects:
        print(f"{p.github_username:<25} {p.functory_fit_score:<6.1f} {p.profile_type:<15} {p.status:<12} {p.best_repo:<30}")


def cmd_list_repos(args):
    """Liste les repos analysés."""
    category = args.category
    min_score = args.min_score or 0

    repos = db.get_repos(
        score_category=category,
        min_score=min_score,
        limit=args.limit
    )

    print(f"\n--- Repos ({len(repos)}) ---")
    print(f"{'Full Name':<40} {'Score':<6} {'Category':<12} {'Stars':<8} {'Profile':<15}")
    print("-" * 85)

    for r in repos:
        print(f"{r.full_name:<40} {r.functory_fit_score:<6.1f} {r.score_category:<12} {r.stars:<8} {r.profile_type:<15}")


def cmd_stats(args):
    """Affiche les statistiques."""
    stats = db.get_stats()

    print("\n=== Statistiques Functory Scouting ===\n")

    print("--- Prospects ---")
    print(f"Total: {stats['prospects']['total']}")
    print(f"Prioritaires (8-12): {stats['prospects']['priority']}")
    print(f"Opportunistes (5-7): {stats['prospects']['opportunistic']}")
    print(f"Contactés: {stats['prospects']['contacted']}")
    print(f"Convertis: {stats['prospects']['converted']}")

    if stats['prospects']['profile_distribution']:
        print("\nDistribution par profil:")
        for profile, count in stats['prospects']['profile_distribution'].items():
            print(f"  {profile}: {count}")

    print("\n--- Repos ---")
    print(f"Total: {stats['repos']['total']}")
    print(f"Score moyen: {stats['repos']['average_score']}")
    print(f"Score max: {stats['repos']['max_score']}")
    print(f"Prioritaires: {stats['repos']['priority_count']}")

    print("\n--- Outreach ---")
    print(f"Total contacts: {stats['outreach']['total']}")
    print(f"Réponses positives: {stats['outreach']['positive_responses']}")
    print(f"Taux de réponse: {stats['outreach']['response_rate']}%")

    if stats['last_scan']:
        print(f"\nDernier scan: {stats['last_scan']}")


def cmd_search(args):
    """Recherche dans les données."""
    search_type = "prospects" if args.prospects else "repos"
    results = scanner.search(args.query, search_type=search_type)

    print(f"\n--- Résultats de recherche '{args.query}' ({len(results)}) ---")

    if search_type == "prospects":
        for p in results:
            print(f"{p.github_username} - Score: {p.functory_fit_score} - {p.profile_type}")
    else:
        for r in results:
            print(f"{r.full_name} - Score: {r.functory_fit_score} - {r.score_category}")


def cmd_queries(args):
    """Liste les requêtes de recherche disponibles."""
    print("\n=== Requêtes de recherche disponibles ===\n")

    for name, config in SEARCH_QUERIES.items():
        print(f"[{name}]")
        print(f"  Query: {config['query']}")
        print(f"  Language: {config.get('language', 'Python')}")
        print(f"  Profile: {config.get('profile', '-')}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Functory Scouting CLI - Identify compute-intensive GitHub projects"
    )
    subparsers = parser.add_subparsers(dest="command", help="Commande à exécuter")

    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Exécuter un scan complet")
    scan_parser.add_argument("--queries", "-q", help="Liste des requêtes (séparées par virgule)")
    scan_parser.add_argument("--quick", action="store_true", help="Analyse rapide (sans appels API supplémentaires)")
    scan_parser.set_defaults(func=cmd_scan)

    # Scan repo command
    repo_parser = subparsers.add_parser("repo", help="Analyser un repo spécifique")
    repo_parser.add_argument("repo", help="Nom complet du repo (owner/repo)")
    repo_parser.set_defaults(func=cmd_scan_repo)

    # Scan user command
    user_parser = subparsers.add_parser("user", help="Analyser un utilisateur")
    user_parser.add_argument("user", help="GitHub username")
    user_parser.add_argument("--limit", "-l", type=int, default=10, help="Nombre de repos à analyser")
    user_parser.set_defaults(func=cmd_scan_user)

    # List prospects command
    prospects_parser = subparsers.add_parser("prospects", help="Lister les prospects")
    prospects_parser.add_argument("--min-score", "-m", type=float, help="Score minimum")
    prospects_parser.add_argument("--profile", "-p", help="Filtrer par profil")
    prospects_parser.add_argument("--status", "-s", help="Filtrer par statut")
    prospects_parser.add_argument("--limit", "-l", type=int, default=50, help="Nombre max de résultats")
    prospects_parser.set_defaults(func=cmd_list_prospects)

    # List repos command
    repos_parser = subparsers.add_parser("repos", help="Lister les repos analysés")
    repos_parser.add_argument("--category", "-c", choices=["priority", "opportunistic", "backlog"], help="Filtrer par catégorie")
    repos_parser.add_argument("--min-score", "-m", type=float, help="Score minimum")
    repos_parser.add_argument("--limit", "-l", type=int, default=50, help="Nombre max de résultats")
    repos_parser.set_defaults(func=cmd_list_repos)

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Afficher les statistiques")
    stats_parser.set_defaults(func=cmd_stats)

    # Search command
    search_parser = subparsers.add_parser("search", help="Rechercher")
    search_parser.add_argument("query", help="Terme de recherche")
    search_parser.add_argument("--prospects", "-p", action="store_true", help="Rechercher dans les prospects")
    search_parser.set_defaults(func=cmd_search)

    # Queries command
    queries_parser = subparsers.add_parser("queries", help="Lister les requêtes disponibles")
    queries_parser.set_defaults(func=cmd_queries)

    args = parser.parse_args()

    if args.command:
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
