"""
Data Analyst Scout - Database management
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from config import DB_PATH, DATA_DIR


def get_connection() -> sqlite3.Connection:
    """Get database connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database tables."""
    conn = get_connection()
    cursor = conn.cursor()

    # Table for repos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS repos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            owner TEXT NOT NULL,
            description TEXT,
            url TEXT,
            homepage TEXT,
            stars INTEGER DEFAULT 0,
            forks INTEGER DEFAULT 0,
            open_issues INTEGER DEFAULT 0,
            watchers INTEGER DEFAULT 0,
            language TEXT,
            created_at TEXT,
            updated_at TEXT,
            pushed_at TEXT,
            topics TEXT DEFAULT '[]',
            license TEXT,
            size_kb INTEGER DEFAULT 0,
            default_branch TEXT DEFAULT 'main',

            -- Scoring fields
            undervalued_score REAL DEFAULT 0.0,
            quality_score REAL DEFAULT 0.0,
            no_monetization_score REAL DEFAULT 0.0,
            potential_score REAL DEFAULT 0.0,
            total_score REAL DEFAULT 0.0,
            score_breakdown TEXT DEFAULT '{}',

            -- Analysis fields
            category TEXT,
            subcategories TEXT DEFAULT '[]',
            has_readme INTEGER DEFAULT 0,
            has_notebooks INTEGER DEFAULT 0,
            has_examples INTEGER DEFAULT 0,
            has_tests INTEGER DEFAULT 0,
            has_requirements INTEGER DEFAULT 0,
            notebook_count INTEGER DEFAULT 0,

            -- Monetization detection
            has_sponsors_badge INTEGER DEFAULT 0,
            has_funding_file INTEGER DEFAULT 0,
            has_donation_links INTEGER DEFAULT 0,
            has_paid_tier INTEGER DEFAULT 0,
            monetization_signals TEXT DEFAULT '[]',
            is_monetized INTEGER DEFAULT 0,

            -- Owner info
            owner_followers INTEGER DEFAULT 0,
            owner_repos_count INTEGER DEFAULT 0,
            owner_type TEXT DEFAULT 'User',

            -- Data analysis specific
            data_tools TEXT DEFAULT '[]',
            analysis_type TEXT DEFAULT '[]',

            -- Metadata
            search_query TEXT,
            first_seen TEXT,
            last_updated TEXT,
            times_found INTEGER DEFAULT 1
        )
    """)

    # Table for scan logs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scan_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scanned_at TEXT NOT NULL,
            query_name TEXT,
            query_string TEXT,
            repos_found INTEGER DEFAULT 0,
            repos_analyzed INTEGER DEFAULT 0,
            high_score_found INTEGER DEFAULT 0,
            duration_seconds REAL DEFAULT 0.0,
            success INTEGER DEFAULT 1,
            error_message TEXT
        )
    """)

    # Indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_score ON repos(total_score DESC)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_undervalued ON repos(undervalued_score DESC)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_monetized ON repos(is_monetized)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_category ON repos(category)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_language ON repos(language)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_owner ON repos(owner)")

    conn.commit()
    conn.close()


def save_repo(repo_data: Dict[str, Any]) -> int:
    """Save or update a repo in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()

    # Check if repo exists
    cursor.execute("SELECT id, times_found FROM repos WHERE full_name = ?", (repo_data["full_name"],))
    existing = cursor.fetchone()

    # JSON encode list/dict fields
    json_fields = ["topics", "subcategories", "monetization_signals", "data_tools",
                   "analysis_type", "score_breakdown"]
    for field in json_fields:
        if field in repo_data and isinstance(repo_data[field], (list, dict)):
            repo_data[field] = json.dumps(repo_data[field])

    if existing:
        # Update existing repo
        times_found = existing["times_found"] + 1
        repo_data["times_found"] = times_found
        repo_data["last_updated"] = now

        # Build update query
        fields = [f"{k} = ?" for k in repo_data.keys() if k != "full_name"]
        values = [v for k, v in repo_data.items() if k != "full_name"]
        values.append(repo_data["full_name"])

        cursor.execute(f"""
            UPDATE repos SET {', '.join(fields)}
            WHERE full_name = ?
        """, values)
        repo_id = existing["id"]
    else:
        # Insert new repo
        repo_data["first_seen"] = now
        repo_data["last_updated"] = now

        fields = list(repo_data.keys())
        placeholders = ["?" for _ in fields]
        values = list(repo_data.values())

        cursor.execute(f"""
            INSERT INTO repos ({', '.join(fields)})
            VALUES ({', '.join(placeholders)})
        """, values)
        repo_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return repo_id


def get_repos(
    category: Optional[str] = None,
    min_score: float = 0,
    is_monetized: Optional[bool] = None,
    language: Optional[str] = None,
    search: Optional[str] = None,
    order_by: str = "total_score",
    limit: int = 50,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Get repos with filters."""
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM repos WHERE total_score >= ?"
    params = [min_score]

    if category:
        query += " AND category = ?"
        params.append(category)

    if is_monetized is not None:
        query += " AND is_monetized = ?"
        params.append(1 if is_monetized else 0)

    if language:
        query += " AND language = ?"
        params.append(language)

    if search:
        query += " AND (full_name LIKE ? OR description LIKE ? OR topics LIKE ?)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    valid_order_fields = ["total_score", "undervalued_score", "quality_score",
                         "stars", "first_seen", "last_updated"]
    if order_by not in valid_order_fields:
        order_by = "total_score"

    query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    repos = []
    for row in rows:
        repo = dict(row)
        # Parse JSON fields
        for field in ["topics", "subcategories", "monetization_signals", "data_tools",
                      "analysis_type", "score_breakdown"]:
            try:
                repo[field] = json.loads(repo.get(field, "[]" if "score" not in field else "{}"))
            except:
                repo[field] = [] if "score" not in field else {}
        repos.append(repo)

    return repos


def get_repo(full_name: str) -> Optional[Dict[str, Any]]:
    """Get a single repo by full name."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM repos WHERE full_name = ?", (full_name,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    repo = dict(row)
    for field in ["topics", "subcategories", "monetization_signals", "data_tools",
                  "analysis_type", "score_breakdown"]:
        try:
            repo[field] = json.loads(repo.get(field, "[]" if "score" not in field else "{}"))
        except:
            repo[field] = [] if "score" not in field else {}

    return repo


def get_stats() -> Dict[str, Any]:
    """Get database statistics."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM repos")
    total_repos = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(total_score) FROM repos")
    avg_score = cursor.fetchone()[0] or 0

    cursor.execute("SELECT MAX(total_score) FROM repos")
    max_score = cursor.fetchone()[0] or 0

    cursor.execute("SELECT COUNT(*) FROM repos WHERE total_score >= 50")
    high_score_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM repos WHERE is_monetized = 0")
    not_monetized_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM repos WHERE undervalued_score >= 5")
    undervalued_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT scanned_at FROM scan_logs
        ORDER BY scanned_at DESC LIMIT 1
    """)
    last_scan_row = cursor.fetchone()
    last_scan = last_scan_row[0] if last_scan_row else None

    conn.close()

    return {
        "total_repos": total_repos,
        "average_score": round(avg_score, 2),
        "max_score": round(max_score, 2),
        "high_score_repos": high_score_count,
        "not_monetized_repos": not_monetized_count,
        "undervalued_repos": undervalued_count,
        "last_scan": last_scan,
    }


def get_categories_stats() -> List[Dict[str, Any]]:
    """Get repo counts by category."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT category, COUNT(*) as count
        FROM repos
        WHERE category IS NOT NULL AND category != ''
        GROUP BY category
        ORDER BY count DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [{"category": row["category"], "count": row["count"]} for row in rows]


def get_languages_stats() -> List[Dict[str, Any]]:
    """Get repo counts by language."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT language, COUNT(*) as count
        FROM repos
        WHERE language IS NOT NULL AND language != ''
        GROUP BY language
        ORDER BY count DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [{"language": row["language"], "count": row["count"]} for row in rows]


def log_scan(
    query_name: str,
    query_string: str,
    repos_found: int,
    repos_analyzed: int,
    high_score_found: int,
    duration_seconds: float,
    success: bool = True,
    error_message: Optional[str] = None
):
    """Log a scan operation."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO scan_logs (
            scanned_at, query_name, query_string, repos_found,
            repos_analyzed, high_score_found, duration_seconds,
            success, error_message
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.utcnow().isoformat(),
        query_name,
        query_string,
        repos_found,
        repos_analyzed,
        high_score_found,
        duration_seconds,
        1 if success else 0,
        error_message
    ))
    conn.commit()
    conn.close()


def get_scan_logs(limit: int = 20) -> List[Dict[str, Any]]:
    """Get recent scan logs."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM scan_logs
        ORDER BY scanned_at DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# Initialize database on import
init_db()
