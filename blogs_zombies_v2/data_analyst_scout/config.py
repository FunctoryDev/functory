"""
Data Analyst Scout - Configuration
Scout specialized in finding undervalued GitHub repos from data analysts
that are not monetized (no sponsors, no affiliate links).
"""

import os
from pathlib import Path

# GitHub API
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"

# Database
DB_PATH = DATA_DIR / "data_analyst_scout.db"

# Search queries for finding data analyst repos
SEARCH_QUERIES = {
    "data_analysis_python": {
        "query": "data analysis visualization pandas stars:20..500",
        "language": "Python",
        "description": "Python data analysis repos with moderate stars",
    },
    "jupyter_notebooks": {
        "query": "jupyter notebook data analysis stars:10..300 NOT course NOT tutorial",
        "language": "Jupyter Notebook",
        "description": "Jupyter notebooks for data analysis",
    },
    "data_visualization": {
        "query": "data visualization matplotlib seaborn plotly stars:15..400",
        "language": "Python",
        "description": "Data visualization projects",
    },
    "data_science_projects": {
        "query": "data science project analysis stars:10..250",
        "language": "Python",
        "description": "Data science project repos",
    },
    "analytics_dashboard": {
        "query": "analytics dashboard streamlit stars:20..500",
        "language": "Python",
        "description": "Analytics dashboards with Streamlit",
    },
    "sql_analysis": {
        "query": "sql data analysis query stars:10..200",
        "language": "Python",
        "description": "SQL-based data analysis",
    },
    "etl_pipeline": {
        "query": "etl pipeline data processing stars:15..300",
        "language": "Python",
        "description": "ETL and data pipeline projects",
    },
    "excel_automation": {
        "query": "excel automation openpyxl pandas stars:10..200",
        "language": "Python",
        "description": "Excel automation tools",
    },
    "tableau_alternative": {
        "query": "business intelligence report visualization stars:10..300",
        "language": "Python",
        "description": "BI and reporting tools",
    },
    "r_analysis": {
        "query": "data analysis ggplot2 tidyverse stars:10..300",
        "language": "R",
        "description": "R data analysis projects",
    },
}

# Scoring weights
SCORING_WEIGHTS = {
    # Undervalued indicators (repos that deserve more attention)
    "undervalued": {
        "low_stars_high_quality": 3.0,  # Good code but low stars
        "recent_commits": 2.0,  # Active development
        "good_documentation": 2.5,  # Well documented
        "useful_notebooks": 2.0,  # Practical notebooks
        "solves_real_problem": 3.0,  # Addresses a common need
    },
    # Quality indicators
    "quality": {
        "has_readme": 1.0,
        "has_notebooks": 1.5,
        "has_examples": 1.5,
        "has_tests": 1.0,
        "clean_code": 1.5,
        "good_commits": 1.0,
    },
    # Monetization signals (negative = not monetized = good for us)
    "no_monetization": {
        "no_sponsors_badge": 1.5,
        "no_affiliate_links": 1.5,
        "no_buy_me_coffee": 1.0,
        "no_patreon": 1.0,
        "no_paid_tier": 1.5,
    },
    # Potential indicators
    "potential": {
        "growth_rate": 2.0,  # Stars growth over time
        "fork_ratio": 1.5,  # Forks vs stars
        "issue_engagement": 1.5,  # Active issues
        "social_presence": 1.0,  # Owner's following
    },
}

# Monetization keywords to detect
MONETIZATION_KEYWORDS = [
    # Sponsorship
    "sponsor", "sponsors", "sponsoring", "github sponsors",
    "funding.yml", "FUNDING.yml",
    # Donation platforms
    "buy me a coffee", "buymeacoffee", "ko-fi", "kofi",
    "patreon", "opencollective", "open collective",
    "paypal.me", "paypal donate", "donate",
    # Premium/paid
    "premium", "pro version", "paid tier", "subscription",
    "enterprise", "pricing", "buy now", "purchase",
    # Affiliate
    "affiliate", "referral link", "partner link",
]

# Quality keywords for data analysis
DATA_ANALYSIS_KEYWORDS = [
    # Libraries
    "pandas", "numpy", "matplotlib", "seaborn", "plotly",
    "scikit-learn", "sklearn", "jupyter", "notebook",
    "streamlit", "dash", "bokeh", "altair",
    # Concepts
    "data analysis", "data visualization", "data science",
    "analytics", "eda", "exploratory", "dataset",
    "dashboard", "report", "insights", "metrics",
    # SQL
    "sql", "query", "database", "etl", "pipeline",
    # Excel
    "excel", "spreadsheet", "openpyxl", "xlsxwriter",
]

# Categories for repos
CATEGORIES = {
    "visualization": {
        "name": "Data Visualization",
        "description": "Charts, graphs, and visual analytics",
        "keywords": ["visualization", "plot", "chart", "graph", "matplotlib", "seaborn", "plotly"],
        "color": "blue",
    },
    "analysis": {
        "name": "Data Analysis",
        "description": "EDA, statistical analysis, insights",
        "keywords": ["analysis", "eda", "statistics", "insights", "pandas"],
        "color": "green",
    },
    "dashboard": {
        "name": "Dashboards",
        "description": "Interactive dashboards and BI tools",
        "keywords": ["dashboard", "streamlit", "dash", "bi", "business intelligence"],
        "color": "purple",
    },
    "etl": {
        "name": "ETL & Pipelines",
        "description": "Data pipelines and ETL processes",
        "keywords": ["etl", "pipeline", "data pipeline", "processing", "transform"],
        "color": "orange",
    },
    "automation": {
        "name": "Automation",
        "description": "Excel, reports, and task automation",
        "keywords": ["automation", "excel", "report", "automated", "openpyxl"],
        "color": "amber",
    },
    "notebooks": {
        "name": "Notebooks & Tutorials",
        "description": "Jupyter notebooks and analysis examples",
        "keywords": ["notebook", "jupyter", "tutorial", "example", "guide"],
        "color": "indigo",
    },
}

# API rate limiting
RATE_LIMIT_DELAY = 2.0  # seconds between API calls
MAX_RESULTS_PER_QUERY = 30
