#!/usr/bin/env python3
"""
GitHubRepoScout - Détection de repos GitHub viraux
Point d'entrée principal

Usage:
    python main.py trending              # Récupère les trending daily
    python main.py trending -p weekly    # Trending weekly
    python main.py trending -q           # Analyse rapide
    python main.py top                   # Top 10 repos
    python main.py top -l 20             # Top 20 repos
    python main.py inspect owner/repo    # Détails d'un repo
    python main.py search "image"        # Recherche
    python main.py stats                 # Statistiques
    python main.py schedule              # Démarrer le scheduler
    python main.py schedule --run-now daily  # Exécuter puis scheduler
"""
import sys
import argparse
import logging
from pathlib import Path

# Ajouter le répertoire courant au path pour les imports
sys.path.insert(0, str(Path(__file__).parent))

from config import LOG_PATH, LOG_FORMAT, LOG_LEVEL
from cli import CLI
from scheduler import ScoutScheduler, run_scheduler


def setup_logging(verbose: bool = False):
    """Configure le logging."""
    LOG_PATH.mkdir(parents=True, exist_ok=True)

    level = logging.DEBUG if verbose else getattr(logging, LOG_LEVEL)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT))

    # File handler
    file_handler = logging.FileHandler(LOG_PATH / "scout.log")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))

    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)


def main():
    """Point d'entrée principal."""
    parser = argparse.ArgumentParser(
        description="GitHubRepoScout - Détection de repos GitHub viraux",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  python main.py trending                    # Trending daily
  python main.py trending --period weekly    # Trending weekly
  python main.py trending --quick            # Analyse rapide
  python main.py top                         # Top 10 repos
  python main.py top --limit 20              # Top 20 repos
  python main.py inspect langchain-ai/langchain  # Détails
  python main.py search "llm"                # Recherche
  python main.py stats                       # Statistiques
  python main.py schedule                    # Démarrer scheduler
  python main.py schedule --run-now daily    # Exécuter puis scheduler
        """
    )

    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Mode verbose (debug)")

    subparsers = parser.add_subparsers(dest="command", help="Commandes disponibles")

    # === Commande trending ===
    trending_parser = subparsers.add_parser("trending",
                                             help="Récupère et analyse les repos trending")
    trending_parser.add_argument("-p", "--period",
                                  choices=["daily", "weekly", "monthly"],
                                  default="daily",
                                  help="Période (défaut: daily)")
    trending_parser.add_argument("-q", "--quick", action="store_true",
                                  help="Analyse rapide (sans appels API extra)")

    # === Commande top ===
    top_parser = subparsers.add_parser("top",
                                        help="Affiche les meilleurs repos")
    top_parser.add_argument("-l", "--limit", type=int, default=10,
                            help="Nombre de repos (défaut: 10)")

    # === Commande inspect ===
    inspect_parser = subparsers.add_parser("inspect",
                                            help="Affiche les détails d'un repo")
    inspect_parser.add_argument("repo",
                                help="Nom du repo (owner/name ou terme de recherche)")

    # === Commande search ===
    search_parser = subparsers.add_parser("search",
                                           help="Recherche de repos")
    search_parser.add_argument("query", help="Terme de recherche")
    search_parser.add_argument("-l", "--limit", type=int, default=10,
                               help="Nombre de résultats (défaut: 10)")

    # === Commande stats ===
    subparsers.add_parser("stats", help="Affiche les statistiques")

    # === Commande schedule ===
    schedule_parser = subparsers.add_parser("schedule",
                                             help="Démarre le scheduler")
    schedule_parser.add_argument("--daily-hour", type=int, default=8,
                                  help="Heure du job quotidien (défaut: 8)")
    schedule_parser.add_argument("--weekly-day", default="monday",
                                  help="Jour du job hebdomadaire (défaut: monday)")
    schedule_parser.add_argument("--weekly-hour", type=int, default=8,
                                  help="Heure du job hebdomadaire (défaut: 8)")
    schedule_parser.add_argument("--no-daily", action="store_true",
                                  help="Désactiver le job quotidien")
    schedule_parser.add_argument("--no-weekly", action="store_true",
                                  help="Désactiver le job hebdomadaire")
    schedule_parser.add_argument("--run-now", choices=["daily", "weekly"],
                                  help="Exécuter immédiatement avant de démarrer")

    # Parser les arguments
    args = parser.parse_args()

    # Setup logging
    setup_logging(verbose=args.verbose)

    # Si pas de commande, afficher l'aide
    if not args.command:
        parser.print_help()
        return 0

    # Exécuter la commande
    cli = CLI()

    if args.command == "trending":
        cli.trending(period=args.period, quick=args.quick)

    elif args.command == "top":
        cli.top(limit=args.limit)

    elif args.command == "inspect":
        cli.inspect(args.repo)

    elif args.command == "search":
        cli.search(args.query, limit=args.limit)

    elif args.command == "stats":
        cli.stats()

    elif args.command == "schedule":
        scheduler = ScoutScheduler()

        # Exécution immédiate si demandée
        if args.run_now:
            quick = args.run_now == "daily"
            scheduler.run_now(period=args.run_now, quick=quick)

        # Ajouter les jobs
        if not args.no_daily:
            scheduler.add_daily_job(hour=args.daily_hour)

        if not args.no_weekly:
            scheduler.add_weekly_job(day=args.weekly_day, hour=args.weekly_hour)

        # Démarrer le scheduler
        scheduler.start()

    return 0


if __name__ == "__main__":
    sys.exit(main())
