"""
Interface CLI pour GitHubRepoScout
"""
import json
import argparse
import logging
from datetime import datetime

from db import db, RepoRecord
from github_fetcher import fetcher
from analyzer import analyzer
from scoring import scorer

logger = logging.getLogger(__name__)


class CLI:
    """Interface en ligne de commande."""

    def __init__(self):
        self.db = db
        self.fetcher = fetcher
        self.analyzer = analyzer
        self.scorer = scorer

    def trending(self, period: str = "daily", quick: bool = False):
        """
        Récupère et affiche les repos trending.

        Args:
            period: daily, weekly, monthly
            quick: Si True, analyse rapide sans appels API supplémentaires
        """
        print(f"\n{'='*60}")
        print(f"  GitHub Trending Repos ({period})")
        print(f"{'='*60}\n")

        # Récupérer les repos
        print("Récupération des repos trending...")
        repos = self.fetcher.fetch_trending(period=period)

        if not repos:
            print("Aucun repo trouvé.")
            return

        print(f"Trouvé: {len(repos)} repos\n")

        # Analyser et scorer
        print("Analyse et scoring en cours...\n")
        scored_repos = []

        for i, repo_data in enumerate(repos, 1):
            full_name = repo_data.get("full_name", "?")
            print(f"  [{i}/{len(repos)}] {full_name}...", end=" ", flush=True)

            # Analyse
            if quick:
                analysis = self.analyzer.quick_analyze(repo_data)
            else:
                analysis = self.analyzer.analyze_repo(repo_data)

            repo_data.update(analysis)

            # Scoring
            score, breakdown = self.scorer.score_repo(repo_data)
            repo_data["score"] = score
            repo_data["score_breakdown"] = breakdown.to_json()

            # Sauvegarder en DB
            record = RepoRecord(
                full_name=repo_data.get("full_name", ""),
                name=repo_data.get("name", ""),
                owner=repo_data.get("owner", ""),
                description=repo_data.get("description", ""),
                url=repo_data.get("url", ""),
                stars=repo_data.get("stars", 0),
                forks=repo_data.get("forks", 0),
                open_issues=repo_data.get("open_issues", 0),
                watchers=repo_data.get("watchers", 0),
                language=repo_data.get("language", "Python"),
                created_at=repo_data.get("created_at", ""),
                updated_at=repo_data.get("updated_at", ""),
                pushed_at=repo_data.get("pushed_at", ""),
                topics=repo_data.get("topics", "[]"),
                license=repo_data.get("license", ""),
                size_kb=repo_data.get("size_kb", 0),
                default_branch=repo_data.get("default_branch", "main"),
                stars_today=repo_data.get("stars_today", 0),
                stars_week=repo_data.get("stars_week", 0),
                forks_velocity=repo_data.get("forks_velocity", 0),
                commit_frequency=repo_data.get("commit_frequency", 0),
                issue_activity=repo_data.get("issue_activity", 0),
                api_feasibility_score=repo_data.get("api_feasibility_score", 0),
                keywords=repo_data.get("keywords", "[]"),
                domain_tags=repo_data.get("domain_tags", "[]"),
                complexity_estimate=repo_data.get("complexity_estimate", "medium"),
                has_examples=repo_data.get("has_examples", False),
                has_notebooks=repo_data.get("has_notebooks", False),
                score=score,
                score_breakdown=repo_data["score_breakdown"],
                trending_period=period
            )
            self.db.upsert_repo(record)

            print(f"score: {score:.1f}")
            scored_repos.append(repo_data)

        # Log du fetch
        self.db.log_fetch(period, len(repos))

        # Afficher le top 10
        print(f"\n{'='*60}")
        print("  TOP 10 REPOS")
        print(f"{'='*60}\n")

        scored_repos.sort(key=lambda x: x.get("score", 0), reverse=True)
        for i, repo in enumerate(scored_repos[:10], 1):
            self._print_repo_summary(i, repo)

    def top(self, limit: int = 10):
        """Affiche les meilleurs repos de la base."""
        print(f"\n{'='*60}")
        print(f"  TOP {limit} REPOS (tous temps)")
        print(f"{'='*60}\n")

        repos = self.db.get_top_repos(limit)

        if not repos:
            print("Aucun repo dans la base. Lancez 'trending' d'abord.")
            return

        for i, repo in enumerate(repos, 1):
            self._print_repo_summary(i, repo.__dict__)

    def inspect(self, repo_name: str):
        """Affiche les détails d'un repo."""
        # Chercher dans la DB
        repo = self.db.get_repo_by_name(repo_name)

        if not repo:
            # Essayer avec owner/name
            if "/" not in repo_name:
                results = self.db.search_repos(repo_name, limit=1)
                if results:
                    repo = results[0]

        if not repo:
            print(f"Repo '{repo_name}' non trouvé dans la base.")
            return

        print(f"\n{'='*60}")
        print(f"  {repo.full_name}")
        print(f"{'='*60}\n")

        print(f"  URL:         {repo.url}")
        print(f"  Description: {repo.description[:80]}..." if repo.description and len(repo.description) > 80 else f"  Description: {repo.description}")
        print(f"  Language:    {repo.language}")
        print(f"  License:     {repo.license or 'N/A'}")
        print()

        print("  STATISTIQUES")
        print(f"  ├─ Stars:       {repo.stars:,} (aujourd'hui: +{repo.stars_today})")
        print(f"  ├─ Forks:       {repo.forks:,}")
        print(f"  ├─ Watchers:    {repo.watchers:,}")
        print(f"  ├─ Open Issues: {repo.open_issues}")
        print(f"  └─ Size:        {repo.size_kb:,} KB")
        print()

        print("  ACTIVITÉ")
        print(f"  ├─ Commit freq: {repo.commit_frequency:.2f}/jour")
        print(f"  ├─ Issue freq:  {repo.issue_activity:.2f}/jour")
        print(f"  └─ Fork vel:    {repo.forks_velocity:.2f}/jour")
        print()

        print("  ANALYSE")
        print(f"  ├─ Complexité:      {repo.complexity_estimate}")
        print(f"  ├─ API Feasibility: {repo.api_feasibility_score:.1f}/100")
        print(f"  ├─ Has Examples:    {'Oui' if repo.has_examples else 'Non'}")
        print(f"  └─ Has Notebooks:   {'Oui' if repo.has_notebooks else 'Non'}")
        print()

        # Keywords et domains
        try:
            keywords = json.loads(repo.keywords)
            domains = json.loads(repo.domain_tags)
        except json.JSONDecodeError:
            keywords = []
            domains = []

        if keywords:
            print(f"  Keywords: {', '.join(keywords[:10])}")
        if domains:
            print(f"  Domains:  {', '.join(domains)}")
        print()

        print(f"  SCORE FINAL: {repo.score:.1f}/100")
        print()

        # Breakdown
        try:
            breakdown = json.loads(repo.score_breakdown)
            print("  Score Breakdown:")
            print(f"  ├─ Star Growth:     {breakdown.get('star_growth', 0):.1f} (40%)")
            print(f"  ├─ Activity:        {breakdown.get('activity', 0):.1f} (20%)")
            print(f"  ├─ API Feasibility: {breakdown.get('api_feasibility', 0):.1f} (20%)")
            print(f"  ├─ Buzz Potential:  {breakdown.get('buzz_potential', 0):.1f} (10%)")
            print(f"  └─ Historical:      {breakdown.get('historical', 0):.1f} (10%)")

            penalties = breakdown.get("penalties", [])
            if penalties:
                print()
                print("  Pénalités:")
                for name, value in penalties:
                    print(f"  ├─ {name}: -{value*100:.0f}%")
        except json.JSONDecodeError:
            pass

        print()

        # Historique
        history = self.db.get_score_history(repo.full_name, limit=5)
        if history:
            print("  Historique récent:")
            for h in history:
                print(f"  ├─ {h['recorded_at'][:10]}: score={h['score']:.1f}, stars={h['stars']}")

        print()
        print(f"  First seen: {repo.first_seen[:10] if repo.first_seen else 'N/A'}")
        print(f"  Trending:   {repo.times_trending}x ({repo.trending_period})")

    def stats(self):
        """Affiche les statistiques de la base."""
        stats = self.db.get_stats()

        print(f"\n{'='*60}")
        print("  STATISTIQUES")
        print(f"{'='*60}\n")

        print(f"  Total repos:      {stats['total_repos']}")
        print(f"  Score moyen:      {stats['average_score']:.1f}")
        print(f"  Score max:        {stats['max_score']:.1f}")
        print(f"  High score (70+): {stats['high_score_repos']}")
        print(f"  Dernier fetch:    {stats['last_fetch'] or 'Jamais'}")
        print()

    def search(self, query: str, limit: int = 10):
        """Recherche des repos par mot-clé."""
        print(f"\n{'='*60}")
        print(f"  Recherche: '{query}'")
        print(f"{'='*60}\n")

        repos = self.db.search_repos(query, limit)

        if not repos:
            print("Aucun résultat.")
            return

        for i, repo in enumerate(repos, 1):
            self._print_repo_summary(i, repo.__dict__)

    def _print_repo_summary(self, rank: int, repo: dict):
        """Affiche un résumé d'un repo."""
        name = repo.get("full_name", repo.get("name", "?"))
        score = repo.get("score", 0)
        stars = repo.get("stars", 0)
        stars_today = repo.get("stars_today", 0)
        description = repo.get("description", "")[:50]

        # Indicateur de qualité
        if score >= 80:
            indicator = "🔥"
        elif score >= 60:
            indicator = "⭐"
        elif score >= 40:
            indicator = "📦"
        else:
            indicator = "  "

        print(f"  {rank:2}. {indicator} {name}")
        print(f"      Score: {score:.1f} | Stars: {stars:,} (+{stars_today})")
        if description:
            print(f"      {description}...")
        print()


def main():
    """Point d'entrée CLI."""
    parser = argparse.ArgumentParser(
        description="GitHubRepoScout - Détection de repos GitHub viraux",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  python cli.py trending              # Récupère les trending daily
  python cli.py trending --period weekly --quick  # Trending weekly, analyse rapide
  python cli.py top                   # Affiche le top 10
  python cli.py top --limit 20        # Affiche le top 20
  python cli.py inspect owner/repo    # Détails d'un repo
  python cli.py search "image"        # Recherche par mot-clé
  python cli.py stats                 # Statistiques de la base
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Commande à exécuter")

    # Commande trending
    trending_parser = subparsers.add_parser("trending", help="Récupère les repos trending")
    trending_parser.add_argument("--period", "-p", choices=["daily", "weekly", "monthly"],
                                  default="daily", help="Période (daily par défaut)")
    trending_parser.add_argument("--quick", "-q", action="store_true",
                                  help="Analyse rapide sans appels API supplémentaires")

    # Commande top
    top_parser = subparsers.add_parser("top", help="Affiche les meilleurs repos")
    top_parser.add_argument("--limit", "-l", type=int, default=10, help="Nombre de repos")

    # Commande inspect
    inspect_parser = subparsers.add_parser("inspect", help="Détails d'un repo")
    inspect_parser.add_argument("repo", help="Nom du repo (owner/name ou recherche)")

    # Commande search
    search_parser = subparsers.add_parser("search", help="Recherche de repos")
    search_parser.add_argument("query", help="Terme de recherche")
    search_parser.add_argument("--limit", "-l", type=int, default=10, help="Nombre de résultats")

    # Commande stats
    subparsers.add_parser("stats", help="Statistiques de la base")

    # Parser les arguments
    args = parser.parse_args()

    # Configurer le logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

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
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
