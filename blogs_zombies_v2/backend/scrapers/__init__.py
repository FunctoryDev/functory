# Scrapers package
from .base import BaseScraper, ScrapedEventData
from .manager import ScraperManager
from .hacker_news import HackerNewsScraper
from .github_trending import GitHubTrendingScraper
from .github_releases import GitHubReleasesScraper
from .product_hunt import ProductHuntScraper
from .reddit import RedditScraper
from .stack_overflow import StackOverflowScraper
from .rss_feeds import RSSFeedScraper

__all__ = [
    "BaseScraper",
    "ScrapedEventData",
    "ScraperManager",
    "HackerNewsScraper",
    "GitHubTrendingScraper",
    "GitHubReleasesScraper",
    "ProductHuntScraper",
    "RedditScraper",
    "StackOverflowScraper",
    "RSSFeedScraper",
]
