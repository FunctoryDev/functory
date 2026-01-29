#!/usr/bin/env python3
"""
CLI for Function Ideas Scanner
Run scans and view opportunities from the command line
"""
import argparse
import json
import sys
import logging
from datetime import datetime

from db import db
from github_scanner import scanner
from config import FUNCTION_CATEGORIES

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def cmd_scan(args):
    """Run a full GitHub scan."""
    print(f"\n{'='*60}")
    print("Function Ideas Scanner - GitHub Scan")
    print(f"{'='*60}\n")

    if args.category:
        print(f"Scanning category: {args.category}")
        result = scanner.scan_category(args.category)
    else:
        print("Running full scan...")
        result = scanner.scan_for_demand()

    print(f"\n{'='*60}")
    print("Scan Results:")
    print(f"{'='*60}")
    print(f"  Queries executed: {result.get('queries_executed', 0)}")
    print(f"  Items found: {result.get('items_found', 0)}")
    print(f"  Opportunities created: {result.get('opportunities_created', 0)}")
    print(f"  Opportunities updated: {result.get('opportunities_updated', 0)}")
    print(f"  Duration: {result.get('duration_seconds', 0):.1f}s")

    if result.get('errors'):
        print(f"\n  Errors ({len(result['errors'])}):")
        for err in result['errors'][:5]:
            print(f"    - {err}")

    print()


def cmd_list(args):
    """List opportunities."""
    opportunities = db.get_opportunities(
        category=args.category,
        priority_level=args.priority,
        min_score=args.min_score,
        limit=args.limit,
        order_by=args.sort
    )

    print(f"\n{'='*80}")
    print(f"Function Ideas - Top {len(opportunities)} Opportunities")
    print(f"{'='*80}\n")

    for i, opp in enumerate(opportunities, 1):
        priority_emoji = {
            "hot": "🔥",
            "high": "⬆️",
            "medium": "➡️",
            "low": "⬇️"
        }.get(opp.priority_level, "❓")

        print(f"{i:2}. {priority_emoji} [{opp.demand_score:5.1f}] {opp.title}")
        print(f"    Category: {opp.category} | Stars: {opp.github_stars_total:,} | Issues: {opp.github_issues_count}")
        if opp.description:
            print(f"    {opp.description[:80]}...")
        print()


def cmd_detail(args):
    """Show details of a specific opportunity."""
    opp = db.get_opportunity_by_slug(args.slug)
    if not opp:
        print(f"Opportunity not found: {args.slug}")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"Function Opportunity: {opp.title}")
    print(f"{'='*60}\n")

    print(f"Slug: {opp.slug}")
    print(f"Category: {opp.category}")
    print(f"Demand Score: {opp.demand_score:.1f}")
    print(f"Priority: {opp.priority_level}")
    print(f"GPU Intensive: {'Yes' if opp.gpu_intensive else 'No'}")
    print()
    print(f"GitHub Stars: {opp.github_stars_total:,}")
    print(f"GitHub Issues: {opp.github_issues_count}")
    print(f"API Mentions: {opp.api_request_mentions}")
    print(f"Friction Mentions: {opp.friction_mentions}")
    print()

    if opp.description:
        print(f"Description:\n  {opp.description}")
        print()

    if opp.keywords:
        print(f"Keywords: {', '.join(opp.keywords[:10])}")

    if opp.sample_requests:
        print(f"\nSample User Requests:")
        for req in opp.sample_requests[:3]:
            print(f"  - \"{req[:100]}...\"" if len(req) > 100 else f"  - \"{req}\"")

    if opp.source_repos:
        print(f"\nRelated Repositories:")
        for repo in opp.source_repos[:5]:
            print(f"  - {repo.get('name', 'Unknown')} ({repo.get('stars', 0):,} stars)")

    print(f"\nFirst Detected: {opp.first_detected_at}")
    print(f"Last Updated: {opp.last_updated_at}")
    print()


def cmd_stats(args):
    """Show overall statistics."""
    stats = db.get_stats()

    print(f"\n{'='*60}")
    print("Function Ideas Scanner - Statistics")
    print(f"{'='*60}\n")

    print(f"Total Opportunities: {stats['total_opportunities']}")
    print(f"Hot Opportunities: {stats['hot_opportunities']}")
    print(f"High Priority: {stats['high_priority']}")
    print(f"Total Evidence: {stats['total_evidence']}")
    print(f"Total GitHub Stars: {stats['total_github_stars']:,}")
    print(f"Last Scan: {stats['last_scan'] or 'Never'}")

    print(f"\n{'='*60}")
    print("By Category:")
    print(f"{'='*60}")

    for cat in stats['categories']:
        print(f"\n  {cat['category'].replace('_', ' ').title()}:")
        print(f"    Count: {cat['count']}")
        print(f"    Avg Score: {cat['avg_score']:.1f}")
        print(f"    Max Score: {cat['max_score']:.1f}")
        print(f"    Total Stars: {cat['total_stars']:,}")

    print()


def cmd_categories(args):
    """List all categories."""
    print(f"\n{'='*60}")
    print("Function Categories")
    print(f"{'='*60}\n")

    for key, cat in sorted(FUNCTION_CATEGORIES.items(), key=lambda x: -x[1]['priority']):
        gpu = "🖥️ GPU" if cat.get('gpu_intensive') else "💻 CPU"
        print(f"  [{cat['priority']:2}] {key}")
        print(f"       {cat['name']} ({gpu})")
        print(f"       {cat['description']}")
        print()


def cmd_deep_scan(args):
    """Deep scan a specific opportunity."""
    print(f"Deep scanning: {args.slug}")
    opp = scanner.deep_scan_opportunity(args.slug)
    if opp:
        print(f"Updated! New score: {opp.demand_score:.1f}")
    else:
        print("Opportunity not found or scan failed")


def cmd_reset(args):
    """Reset database - clear fake data or full reset."""
    print(f"\n{'='*60}")
    print("Function Ideas Scanner - Reset")
    print(f"{'='*60}\n")

    if args.full:
        confirm = input("This will DELETE ALL opportunities. Type 'yes' to confirm: ")
        if confirm.lower() == 'yes':
            count = db.delete_all_opportunities()
            print(f"Deleted {count} opportunities and all related data.")
        else:
            print("Cancelled.")
    else:
        # Just clear sample_requests (remove fake data)
        count = db.clear_sample_requests()
        print(f"Cleared sample_requests from {count} opportunities.")
        print("Run 'scan' to fetch real GitHub data.")


def cmd_refresh(args):
    """Clear fake sample_requests and run a fresh scan."""
    print(f"\n{'='*60}")
    print("Function Ideas Scanner - Refresh (Clear Fake + Scan)")
    print(f"{'='*60}\n")

    # Step 1: Clear fake sample_requests
    print("[1/2] Clearing fake sample_requests...")
    count = db.clear_sample_requests()
    print(f"  Cleared {count} opportunities.\n")

    # Step 2: Run scan
    print("[2/2] Running GitHub scan for real data...")
    result = scanner.scan_for_demand()

    print(f"\n{'='*60}")
    print("Refresh Complete:")
    print(f"{'='*60}")
    print(f"  Queries executed: {result.get('queries_executed', 0)}")
    print(f"  Items found: {result.get('items_found', 0)}")
    print(f"  Opportunities created: {result.get('opportunities_created', 0)}")
    print(f"  Opportunities updated: {result.get('opportunities_updated', 0)}")
    print(f"  Duration: {result.get('duration_seconds', 0):.1f}s")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Function Ideas Scanner CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # scan command
    scan_parser = subparsers.add_parser('scan', help='Run a GitHub scan')
    scan_parser.add_argument('-c', '--category', help='Scan specific category only')

    # list command
    list_parser = subparsers.add_parser('list', help='List opportunities')
    list_parser.add_argument('-c', '--category', help='Filter by category')
    list_parser.add_argument('-p', '--priority', choices=['hot', 'high', 'medium', 'low'])
    list_parser.add_argument('-m', '--min-score', type=float, help='Minimum score')
    list_parser.add_argument('-l', '--limit', type=int, default=20, help='Max results')
    list_parser.add_argument('-s', '--sort', default='demand_score',
                            choices=['demand_score', 'stars', 'issues', 'recent'])

    # detail command
    detail_parser = subparsers.add_parser('detail', help='Show opportunity details')
    detail_parser.add_argument('slug', help='Opportunity slug')

    # deep-scan command
    deep_parser = subparsers.add_parser('deep-scan', help='Deep scan an opportunity')
    deep_parser.add_argument('slug', help='Opportunity slug')

    # stats command
    subparsers.add_parser('stats', help='Show statistics')

    # categories command
    subparsers.add_parser('categories', help='List all categories')

    # reset command
    reset_parser = subparsers.add_parser('reset', help='Reset database')
    reset_parser.add_argument('--full', action='store_true',
                              help='Delete ALL data (not just sample_requests)')

    # refresh command
    subparsers.add_parser('refresh', help='Clear fake data and run fresh scan')

    args = parser.parse_args()

    if args.command == 'scan':
        cmd_scan(args)
    elif args.command == 'list':
        cmd_list(args)
    elif args.command == 'detail':
        cmd_detail(args)
    elif args.command == 'deep-scan':
        cmd_deep_scan(args)
    elif args.command == 'stats':
        cmd_stats(args)
    elif args.command == 'categories':
        cmd_categories(args)
    elif args.command == 'reset':
        cmd_reset(args)
    elif args.command == 'refresh':
        cmd_refresh(args)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
