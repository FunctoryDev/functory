"""
Module de base de données SQLite pour GitHubRepoScout
"""
import sqlite3
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, asdict

from config import DB_PATH

logger = logging.getLogger(__name__)


@dataclass
class RepoRecord:
    """Représentation d'un repo dans la base de données."""
    id: Optional[int] = None
    full_name: str = ""  # owner/repo
    name: str = ""
    owner: str = ""
    description: str = ""
    url: str = ""
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    watchers: int = 0
    language: str = "Python"
    created_at: str = ""
    updated_at: str = ""
    pushed_at: str = ""
    topics: str = "[]"  # JSON array
    license: str = ""
    size_kb: int = 0
    default_branch: str = "main"
    # Métriques calculées
    stars_today: int = 0
    stars_week: int = 0
    forks_velocity: float = 0.0
    commit_frequency: float = 0.0
    issue_activity: float = 0.0
    # Analyse
    api_feasibility_score: float = 0.0
    functory_fit_score: float = 0.0  # Score Functory Fit (0-100)
    keywords: str = "[]"  # JSON array
    domain_tags: str = "[]"  # JSON array
    api_categories: str = "[]"  # JSON array - Catégories API Functory
    complexity_estimate: str = "medium"  # low, medium, high
    has_examples: bool = False
    has_notebooks: bool = False
    # Score final
    score: float = 0.0
    score_breakdown: str = "{}"  # JSON object
    # Metadata
    first_seen: str = ""
    last_updated: str = ""
    trending_period: str = ""  # daily, weekly, monthly
    times_trending: int = 1

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple, columns: list) -> "RepoRecord":
        data = dict(zip(columns, row))
        return cls(**data)


class Database:
    """Gestionnaire de base de données SQLite."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initialise le schéma de la base de données."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS repos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                owner TEXT NOT NULL,
                description TEXT,
                url TEXT,
                stars INTEGER DEFAULT 0,
                forks INTEGER DEFAULT 0,
                open_issues INTEGER DEFAULT 0,
                watchers INTEGER DEFAULT 0,
                language TEXT DEFAULT 'Python',
                created_at TEXT,
                updated_at TEXT,
                pushed_at TEXT,
                topics TEXT DEFAULT '[]',
                license TEXT,
                size_kb INTEGER DEFAULT 0,
                default_branch TEXT DEFAULT 'main',
                stars_today INTEGER DEFAULT 0,
                stars_week INTEGER DEFAULT 0,
                forks_velocity REAL DEFAULT 0.0,
                commit_frequency REAL DEFAULT 0.0,
                issue_activity REAL DEFAULT 0.0,
                api_feasibility_score REAL DEFAULT 0.0,
                functory_fit_score REAL DEFAULT 0.0,
                keywords TEXT DEFAULT '[]',
                domain_tags TEXT DEFAULT '[]',
                api_categories TEXT DEFAULT '[]',
                complexity_estimate TEXT DEFAULT 'medium',
                has_examples INTEGER DEFAULT 0,
                has_notebooks INTEGER DEFAULT 0,
                score REAL DEFAULT 0.0,
                score_breakdown TEXT DEFAULT '{}',
                first_seen TEXT,
                last_updated TEXT,
                trending_period TEXT,
                times_trending INTEGER DEFAULT 1
            )
        """)

        # Migration: ajouter la colonne api_categories si elle n'existe pas
        try:
            cursor.execute("ALTER TABLE repos ADD COLUMN api_categories TEXT DEFAULT '[]'")
            logger.info("Colonne api_categories ajoutée à la table repos")
        except sqlite3.OperationalError:
            pass  # La colonne existe déjà

        # Migration: ajouter la colonne functory_fit_score si elle n'existe pas
        try:
            cursor.execute("ALTER TABLE repos ADD COLUMN functory_fit_score REAL DEFAULT 0.0")
            logger.info("Colonne functory_fit_score ajoutée à la table repos")
        except sqlite3.OperationalError:
            pass  # La colonne existe déjà

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS score_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                repo_full_name TEXT NOT NULL,
                score REAL,
                stars INTEGER,
                forks INTEGER,
                recorded_at TEXT,
                FOREIGN KEY (repo_full_name) REFERENCES repos(full_name)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fetch_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetched_at TEXT,
                period TEXT,
                repos_count INTEGER,
                success INTEGER DEFAULT 1,
                error_message TEXT
            )
        """)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_score ON repos(score DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_stars ON repos(stars DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_full_name ON repos(full_name)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_repo ON score_history(repo_full_name)")

        conn.commit()
        conn.close()
        logger.info(f"Base de données initialisée: {self.db_path}")

    def upsert_repo(self, repo: RepoRecord) -> int:
        """Insère ou met à jour un repo."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        cursor.execute("SELECT id, times_trending, first_seen FROM repos WHERE full_name = ?",
                       (repo.full_name,))
        existing = cursor.fetchone()

        if existing:
            times_trending = existing["times_trending"] + 1
            first_seen = existing["first_seen"]
            repo_id = existing["id"]

            cursor.execute("""
                UPDATE repos SET
                    name = ?, owner = ?, description = ?, url = ?,
                    stars = ?, forks = ?, open_issues = ?, watchers = ?,
                    language = ?, created_at = ?, updated_at = ?, pushed_at = ?,
                    topics = ?, license = ?, size_kb = ?, default_branch = ?,
                    stars_today = ?, stars_week = ?, forks_velocity = ?,
                    commit_frequency = ?, issue_activity = ?,
                    api_feasibility_score = ?, functory_fit_score = ?,
                    keywords = ?, domain_tags = ?, api_categories = ?,
                    complexity_estimate = ?, has_examples = ?, has_notebooks = ?,
                    score = ?, score_breakdown = ?,
                    last_updated = ?, trending_period = ?, times_trending = ?
                WHERE full_name = ?
            """, (
                repo.name, repo.owner, repo.description, repo.url,
                repo.stars, repo.forks, repo.open_issues, repo.watchers,
                repo.language, repo.created_at, repo.updated_at, repo.pushed_at,
                repo.topics, repo.license, repo.size_kb, repo.default_branch,
                repo.stars_today, repo.stars_week, repo.forks_velocity,
                repo.commit_frequency, repo.issue_activity,
                repo.api_feasibility_score, repo.functory_fit_score,
                repo.keywords, repo.domain_tags, repo.api_categories,
                repo.complexity_estimate, repo.has_examples, repo.has_notebooks,
                repo.score, repo.score_breakdown,
                now, repo.trending_period, times_trending,
                repo.full_name
            ))
            logger.debug(f"Repo mis à jour: {repo.full_name}")
        else:
            first_seen = now
            cursor.execute("""
                INSERT INTO repos (
                    full_name, name, owner, description, url,
                    stars, forks, open_issues, watchers,
                    language, created_at, updated_at, pushed_at,
                    topics, license, size_kb, default_branch,
                    stars_today, stars_week, forks_velocity,
                    commit_frequency, issue_activity,
                    api_feasibility_score, functory_fit_score,
                    keywords, domain_tags, api_categories,
                    complexity_estimate, has_examples, has_notebooks,
                    score, score_breakdown,
                    first_seen, last_updated, trending_period, times_trending
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                repo.full_name, repo.name, repo.owner, repo.description, repo.url,
                repo.stars, repo.forks, repo.open_issues, repo.watchers,
                repo.language, repo.created_at, repo.updated_at, repo.pushed_at,
                repo.topics, repo.license, repo.size_kb, repo.default_branch,
                repo.stars_today, repo.stars_week, repo.forks_velocity,
                repo.commit_frequency, repo.issue_activity,
                repo.api_feasibility_score, repo.functory_fit_score,
                repo.keywords, repo.domain_tags, repo.api_categories,
                repo.complexity_estimate, repo.has_examples, repo.has_notebooks,
                repo.score, repo.score_breakdown,
                first_seen, now, repo.trending_period, 1
            ))
            repo_id = cursor.lastrowid
            logger.debug(f"Nouveau repo inséré: {repo.full_name}")

        # Enregistrer l'historique du score
        cursor.execute("""
            INSERT INTO score_history (repo_full_name, score, stars, forks, recorded_at)
            VALUES (?, ?, ?, ?, ?)
        """, (repo.full_name, repo.score, repo.stars, repo.forks, now))

        conn.commit()
        conn.close()
        return repo_id

    def get_top_repos(self, limit: int = 10) -> list[RepoRecord]:
        """Récupère les repos avec les meilleurs scores."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM repos ORDER BY score DESC LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [RepoRecord.from_row(tuple(row), columns) for row in rows]

    def get_repo_by_name(self, full_name: str) -> Optional[RepoRecord]:
        """Récupère un repo par son nom complet."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM repos WHERE full_name = ?", (full_name,))
        row = cursor.fetchone()
        conn.close()

        if row:
            columns = [desc[0] for desc in cursor.description]
            return RepoRecord.from_row(tuple(row), columns)
        return None

    def get_all_repos(self, order_by: str = "score", limit: int = 100) -> list[RepoRecord]:
        """Récupère tous les repos avec tri."""
        valid_orders = ["score", "stars", "forks", "last_updated", "first_seen"]
        if order_by not in valid_orders:
            order_by = "score"

        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT * FROM repos ORDER BY {order_by} DESC LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [RepoRecord.from_row(tuple(row), columns) for row in rows]

    def get_score_history(self, full_name: str, limit: int = 30) -> list[dict]:
        """Récupère l'historique des scores d'un repo."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM score_history
            WHERE repo_full_name = ?
            ORDER BY recorded_at DESC
            LIMIT ?
        """, (full_name, limit))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def log_fetch(self, period: str, repos_count: int, success: bool = True, error: str = None):
        """Enregistre un log de fetch."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO fetch_logs (fetched_at, period, repos_count, success, error_message)
            VALUES (?, ?, ?, ?, ?)
        """, (datetime.utcnow().isoformat(), period, repos_count, int(success), error))
        conn.commit()
        conn.close()

    def get_stats(self) -> dict:
        """Retourne des statistiques sur la base."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) as count FROM repos")
        total_repos = cursor.fetchone()["count"]

        cursor.execute("SELECT AVG(score) as avg FROM repos")
        avg_score = cursor.fetchone()["avg"] or 0

        cursor.execute("SELECT MAX(score) as max FROM repos")
        max_score = cursor.fetchone()["max"] or 0

        cursor.execute("SELECT COUNT(*) as count FROM repos WHERE score >= 70")
        high_score_count = cursor.fetchone()["count"]

        cursor.execute("""
            SELECT fetched_at FROM fetch_logs
            ORDER BY fetched_at DESC LIMIT 1
        """)
        last_fetch_row = cursor.fetchone()
        last_fetch = last_fetch_row["fetched_at"] if last_fetch_row else None

        conn.close()

        return {
            "total_repos": total_repos,
            "average_score": round(avg_score, 2),
            "max_score": round(max_score, 2),
            "high_score_repos": high_score_count,
            "last_fetch": last_fetch
        }

    def search_repos(self, query: str, limit: int = 20) -> list[RepoRecord]:
        """Recherche des repos par nom ou description."""
        conn = self._get_connection()
        cursor = conn.cursor()
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT * FROM repos
            WHERE full_name LIKE ? OR description LIKE ? OR keywords LIKE ?
            ORDER BY score DESC
            LIMIT ?
        """, (search_term, search_term, search_term, limit))
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [RepoRecord.from_row(tuple(row), columns) for row in rows]


# Instance globale
db = Database()
