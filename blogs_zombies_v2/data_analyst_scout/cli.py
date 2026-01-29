#!/usr/bin/env python3
"""
Data Analyst Scout - CLI
Find undervalued GitHub repos from data analysts that are not monetized.
"""

import sys
import argparse
import logging
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

from scanner import GitHubScanner
import db
from config import SEARCH_QUERIES, CATEGORIES


def setup_logging(verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S"
    )


def cmd_scan(args):
    """Run a scan."""
    scanner = GitHubScanner()

    if args.query:
        if args.query not in SEARCH_QUERIES:
            print(f"Unknown query: {args.query}")
            print(f"Available queries: {', '.join(SEARCH_QUERIES.keys())}")
            return 1

        results = scanner.scan_query(args.query, deep_analysis=not args.quick)
        print(f"\nScanned {len(results)} repos")
        high_score = [r for r in results if r["total_score"] >= 50]
        print(f"High score repos: {len(high_score)}")

        if high_score:
            print("\nTop repos:")
            for r in sorted(high_score, key=lambda x: -x["total_score"])[:10]:
                monetized = "Monetized" if r["is_monetized"] else "Not monetized"
                print(f"  {r['total_score']:.1f} | {r['full_name']} | {r['stars']} stars | {monetized}")
    else:
        results = scanner.scan_all(deep_analysis=not args.quick)
        total = sum(len(r) for r in results.values())
        print(f"\nScanned {total} repos across {len(results)} queries")

    return 0


def cmd_repo(args):
    """Analyze a single repo."""
    scanner = GitHubScanner()
    result = scanner.scan_repo(args.repo, deep_analysis=True)

    if not result:
        print(f"Failed to analyze repo: {args.repo}")
        return 1

    print(f"\n{'='*60}")
    print(f"Repo: {result['full_name']}")
    print(f"{'='*60}")
    print(f"Description: {result.get('description', 'N/A')}")
    print(f"Stars: {result['stars']} | Forks: {result['forks']}")
    print(f"Language: {result['language']}")
    print(f"Category: {result.get('category', 'N/A')}")
    print(f"\nScores:")
    print(f"  Total:          {result['total_score']:.1f}/100")
    print(f"  Undervalued:    {result['undervalued_score']:.1f}/10")
    print(f"  Quality:        {result['quality_score']:.1f}/10")
    print(f"  No Monetization:{result['no_monetization_score']:.1f}/10")
    print(f"  Potential:      {result['potential_score']:.1f}/10")
    print(f"\nMonetized: {'Yes' if result['is_monetized'] else 'No'}")
    if result.get('monetization_signals'):
        print(f"Signals: {', '.join(result['monetization_signals'])}")
    print(f"\nData Tools: {', '.join(result.get('data_tools', [])) or 'None detected'}")
    print(f"Analysis Types: {', '.join(result.get('analysis_type', [])) or 'None detected'}")

    return 0


def cmd_top(args):
    """Show top repos."""
    repos = db.get_repos(
        min_score=args.min_score,
        is_monetized=False if args.not_monetized else None,
        category=args.category,
        order_by="total_score",
        limit=args.limit
    )

    if not repos:
        print("No repos found.")
        return 0

    print(f"\n{'Score':<8} {'Repo':<40} {'Stars':<8} {'Category':<15} {'Monetized'}")
    print("-" * 90)

    for r in repos:
        monetized = "Yes" if r["is_monetized"] else "No"
        print(f"{r['total_score']:<8.1f} {r['full_name']:<40} {r['stars']:<8} {r.get('category', 'N/A'):<15} {monetized}")

    return 0


def cmd_stats(args):
    """Show statistics."""
    stats = db.get_stats()

    print(f"\n{'='*40}")
    print("Data Analyst Scout Stats")
    print(f"{'='*40}")
    print(f"Total repos:        {stats['total_repos']}")
    print(f"Average score:      {stats['average_score']:.1f}")
    print(f"Max score:          {stats['max_score']:.1f}")
    print(f"High score (>=50):  {stats['high_score_repos']}")
    print(f"Not monetized:      {stats['not_monetized_repos']}")
    print(f"Undervalued:        {stats['undervalued_repos']}")
    print(f"Last scan:          {stats.get('last_scan', 'Never')}")

    print(f"\nBy Category:")
    for cat in db.get_categories_stats():
        print(f"  {cat['category']:<20} {cat['count']}")

    print(f"\nBy Language:")
    for lang in db.get_languages_stats()[:10]:
        print(f"  {lang['language']:<20} {lang['count']}")

    return 0


def cmd_queries(args):
    """List available queries."""
    print("\nAvailable search queries:")
    print("-" * 60)
    for name, config in SEARCH_QUERIES.items():
        print(f"\n{name}:")
        print(f"  Query: {config['query']}")
        print(f"  Language: {config.get('language', 'Any')}")
        print(f"  Description: {config.get('description', 'N/A')}")

    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Data Analyst Scout - Find undervalued data analyst repos"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # scan command
    scan_parser = subparsers.add_parser("scan", help="Run a scan")
    scan_parser.add_argument("query", nargs="?", help="Specific query to run")
    scan_parser.add_argument("-q", "--quick", action="store_true", help="Quick scan (no deep analysis)")

    # repo command
    repo_parser = subparsers.add_parser("repo", help="Analyze a single repo")
    repo_parser.add_argument("repo", help="Repo full name (owner/repo)")

    # top command
    top_parser = subparsers.add_parser("top", help="Show top repos")
    top_parser.add_argument("-l", "--limit", type=int, default=20, help="Number of repos")
    top_parser.add_argument("-m", "--min-score", type=float, default=0, help="Minimum score")
    top_parser.add_argument("-n", "--not-monetized", action="store_true", help="Only not monetized")
    top_parser.add_argument("-c", "--category", help="Filter by category")

    # stats command
    subparsers.add_parser("stats", help="Show statistics")

    # queries command
    subparsers.add_parser("queries", help="List available queries")

    args = parser.parse_args()
    setup_logging(args.verbose)

    if not args.command:
        parser.print_help()
        return 0

    commands = {
        "scan": cmd_scan,
        "repo": cmd_repo,
        "top": cmd_top,
        "stats": cmd_stats,
        "queries": cmd_queries,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
