"""
Module de base de données SQLite pour Functory Scouting
Stockage des prospects, repos analysés et historique des contacts
"""
import sqlite3
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass, asdict, field

from config import DB_PATH

logger = logging.getLogger(__name__)


@dataclass
class DeveloperProspect:
    """Représentation d'un développeur prospect."""
    id: Optional[int] = None
    github_username: str = ""
    github_url: str = ""
    name: str = ""
    email: str = ""
    bio: str = ""
    company: str = ""
    location: str = ""
    twitter_username: str = ""
    blog_url: str = ""
    followers: int = 0
    public_repos: int = 0
    # Profile type
    profile_type: str = ""  # ml_ai_dev, hpc_simulation, viral_project, researcher_phd
    profile_confidence: float = 0.0
    # Scores
    compute_score: float = 0.0
    friction_score: float = 0.0
    visibility_score: float = 0.0
    adoption_score: float = 0.0
    monetization_score: float = 0.0
    functory_fit_score: float = 0.0  # Total score (0-12)
    # Status
    status: str = "discovered"  # discovered, qualified, contacted, responded, converted, rejected
    notes: str = ""
    tags: str = "[]"  # JSON array
    # Metadata
    repos_analyzed: str = "[]"  # JSON array of repo full_names
    best_repo: str = ""  # Most promising repo
    first_seen: str = ""
    last_updated: str = ""
    contacted_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple, columns: list) -> "DeveloperProspect":
        data = dict(zip(columns, row))
        return cls(**data)


@dataclass
class AnalyzedRepo:
    """Représentation d'un repo analysé."""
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
    # Scoring détaillé
    compute_score: float = 0.0
    compute_indicators: str = "[]"  # JSON array of matched indicators
    friction_score: float = 0.0
    friction_indicators: str = "[]"
    visibility_score: float = 0.0
    visibility_indicators: str = "[]"
    adoption_score: float = 0.0
    adoption_indicators: str = "[]"
    monetization_score: float = 0.0
    monetization_indicators: str = "[]"
    # Score total
    functory_fit_score: float = 0.0
    score_category: str = "backlog"  # priority, opportunistic, backlog
    # Profile detected
    profile_type: str = ""
    profile_confidence: float = 0.0
    # Analysis details
    has_dockerfile: bool = False
    has_requirements: bool = False
    has_notebooks: bool = False
    has_cuda: bool = False
    has_ml_framework: bool = False
    readme_analysis: str = "{}"  # JSON object
    issues_analysis: str = "{}"  # JSON object
    # Metadata
    search_query: str = ""  # Which query found this repo
    first_seen: str = ""
    last_updated: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple, columns: list) -> "AnalyzedRepo":
        data = dict(zip(columns, row))
        return cls(**data)


@dataclass
class OutreachLog:
    """Log des contacts effectués."""
    id: Optional[int] = None
    prospect_id: int = 0
    prospect_username: str = ""
    repo_full_name: str = ""
    channel: str = ""  # email, github_issue, twitter, linkedin
    template_used: str = ""
    message_subject: str = ""
    message_body: str = ""
    sent_at: str = ""
    response_received: bool = False
    response_at: str = ""
    response_content: str = ""
    outcome: str = "pending"  # pending, positive, negative, no_response

    def to_dict(self) -> dict:
        return asdict(self)


class Database:
    """Gestionnaire de base de données SQLite pour Functory Scouting."""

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

        # Table des prospects (développeurs)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prospects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                github_username TEXT UNIQUE NOT NULL,
                github_url TEXT,
                name TEXT,
                email TEXT,
                bio TEXT,
                company TEXT,
                location TEXT,
                twitter_username TEXT,
                blog_url TEXT,
                followers INTEGER DEFAULT 0,
                public_repos INTEGER DEFAULT 0,
                profile_type TEXT,
                profile_confidence REAL DEFAULT 0.0,
                compute_score REAL DEFAULT 0.0,
                friction_score REAL DEFAULT 0.0,
                visibility_score REAL DEFAULT 0.0,
                adoption_score REAL DEFAULT 0.0,
                monetization_score REAL DEFAULT 0.0,
                functory_fit_score REAL DEFAULT 0.0,
                status TEXT DEFAULT 'discovered',
                notes TEXT,
                tags TEXT DEFAULT '[]',
                repos_analyzed TEXT DEFAULT '[]',
                best_repo TEXT,
                first_seen TEXT,
                last_updated TEXT,
                contacted_at TEXT
            )
        """)

        # Table des repos analysés
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analyzed_repos (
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
                compute_score REAL DEFAULT 0.0,
                compute_indicators TEXT DEFAULT '[]',
                friction_score REAL DEFAULT 0.0,
                friction_indicators TEXT DEFAULT '[]',
                visibility_score REAL DEFAULT 0.0,
                visibility_indicators TEXT DEFAULT '[]',
                adoption_score REAL DEFAULT 0.0,
                adoption_indicators TEXT DEFAULT '[]',
                monetization_score REAL DEFAULT 0.0,
                monetization_indicators TEXT DEFAULT '[]',
                functory_fit_score REAL DEFAULT 0.0,
                score_category TEXT DEFAULT 'backlog',
                profile_type TEXT,
                profile_confidence REAL DEFAULT 0.0,
                has_dockerfile INTEGER DEFAULT 0,
                has_requirements INTEGER DEFAULT 0,
                has_notebooks INTEGER DEFAULT 0,
                has_cuda INTEGER DEFAULT 0,
                has_ml_framework INTEGER DEFAULT 0,
                readme_analysis TEXT DEFAULT '{}',
                issues_analysis TEXT DEFAULT '{}',
                search_query TEXT,
                first_seen TEXT,
                last_updated TEXT
            )
        """)

        # Table des logs de contact
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS outreach_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prospect_id INTEGER,
                prospect_username TEXT,
                repo_full_name TEXT,
                channel TEXT,
                template_used TEXT,
                message_subject TEXT,
                message_body TEXT,
                sent_at TEXT,
                response_received INTEGER DEFAULT 0,
                response_at TEXT,
                response_content TEXT,
                outcome TEXT DEFAULT 'pending',
                FOREIGN KEY (prospect_id) REFERENCES prospects(id)
            )
        """)

        # Table des logs de scan
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scan_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scanned_at TEXT,
                query_name TEXT,
                query_string TEXT,
                repos_found INTEGER,
                repos_analyzed INTEGER,
                high_score_found INTEGER,
                duration_seconds REAL,
                success INTEGER DEFAULT 1,
                error_message TEXT
            )
        """)

        # Index pour les recherches fréquentes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_prospects_score ON prospects(functory_fit_score DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_prospects_status ON prospects(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_prospects_profile ON prospects(profile_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_score ON analyzed_repos(functory_fit_score DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_category ON analyzed_repos(score_category)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_repos_owner ON analyzed_repos(owner)")

        conn.commit()
        conn.close()
        logger.info(f"Base de données initialisée: {self.db_path}")

    # =========================================================================
    # PROSPECTS
    # =========================================================================

    def upsert_prospect(self, prospect: DeveloperProspect) -> int:
        """Insère ou met à jour un prospect."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        cursor.execute("SELECT id, first_seen FROM prospects WHERE github_username = ?",
                       (prospect.github_username,))
        existing = cursor.fetchone()

        if existing:
            first_seen = existing["first_seen"]
            prospect_id = existing["id"]

            cursor.execute("""
                UPDATE prospects SET
                    github_url = ?, name = ?, email = ?, bio = ?, company = ?,
                    location = ?, twitter_username = ?, blog_url = ?,
                    followers = ?, public_repos = ?,
                    profile_type = ?, profile_confidence = ?,
                    compute_score = ?, friction_score = ?, visibility_score = ?,
                    adoption_score = ?, monetization_score = ?, functory_fit_score = ?,
                    status = ?, notes = ?, tags = ?,
                    repos_analyzed = ?, best_repo = ?,
                    last_updated = ?, contacted_at = ?
                WHERE github_username = ?
            """, (
                prospect.github_url, prospect.name, prospect.email, prospect.bio, prospect.company,
                prospect.location, prospect.twitter_username, prospect.blog_url,
                prospect.followers, prospect.public_repos,
                prospect.profile_type, prospect.profile_confidence,
                prospect.compute_score, prospect.friction_score, prospect.visibility_score,
                prospect.adoption_score, prospect.monetization_score, prospect.functory_fit_score,
                prospect.status, prospect.notes, prospect.tags,
                prospect.repos_analyzed, prospect.best_repo,
                now, prospect.contacted_at,
                prospect.github_username
            ))
            logger.debug(f"Prospect mis à jour: {prospect.github_username}")
        else:
            first_seen = now
            cursor.execute("""
                INSERT INTO prospects (
                    github_username, github_url, name, email, bio, company,
                    location, twitter_username, blog_url,
                    followers, public_repos,
                    profile_type, profile_confidence,
                    compute_score, friction_score, visibility_score,
                    adoption_score, monetization_score, functory_fit_score,
                    status, notes, tags,
                    repos_analyzed, best_repo,
                    first_seen, last_updated, contacted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                prospect.github_username, prospect.github_url, prospect.name, prospect.email, prospect.bio, prospect.company,
                prospect.location, prospect.twitter_username, prospect.blog_url,
                prospect.followers, prospect.public_repos,
                prospect.profile_type, prospect.profile_confidence,
                prospect.compute_score, prospect.friction_score, prospect.visibility_score,
                prospect.adoption_score, prospect.monetization_score, prospect.functory_fit_score,
                prospect.status, prospect.notes, prospect.tags,
                prospect.repos_analyzed, prospect.best_repo,
                first_seen, now, prospect.contacted_at
            ))
            prospect_id = cursor.lastrowid
            logger.debug(f"Nouveau prospect inséré: {prospect.github_username}")

        conn.commit()
        conn.close()
        return prospect_id

    def get_prospect_by_username(self, username: str) -> Optional[DeveloperProspect]:
        """Récupère un prospect par son username GitHub."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM prospects WHERE github_username = ?", (username,))
        row = cursor.fetchone()
        conn.close()

        if row:
            columns = [desc[0] for desc in cursor.description]
            return DeveloperProspect.from_row(tuple(row), columns)
        return None

    def get_prospects(
        self,
        status: Optional[str] = None,
        profile_type: Optional[str] = None,
        min_score: float = 0,
        order_by: str = "functory_fit_score",
        limit: int = 100,
        offset: int = 0
    ) -> List[DeveloperProspect]:
        """Récupère les prospects avec filtres."""
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM prospects WHERE functory_fit_score >= ?"
        params = [min_score]

        if status:
            query += " AND status = ?"
            params.append(status)

        if profile_type:
            query += " AND profile_type = ?"
            params.append(profile_type)

        valid_orders = ["functory_fit_score", "first_seen", "last_updated", "followers"]
        if order_by not in valid_orders:
            order_by = "functory_fit_score"

        query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [DeveloperProspect.from_row(tuple(row), columns) for row in rows]

    def update_prospect_status(self, username: str, status: str, notes: str = None):
        """Met à jour le statut d'un prospect."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        if notes:
            cursor.execute("""
                UPDATE prospects SET status = ?, notes = ?, last_updated = ?
                WHERE github_username = ?
            """, (status, notes, now, username))
        else:
            cursor.execute("""
                UPDATE prospects SET status = ?, last_updated = ?
                WHERE github_username = ?
            """, (status, now, username))

        conn.commit()
        conn.close()

    # =========================================================================
    # REPOS
    # =========================================================================

    def upsert_repo(self, repo: AnalyzedRepo) -> int:
        """Insère ou met à jour un repo analysé."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        cursor.execute("SELECT id, first_seen FROM analyzed_repos WHERE full_name = ?",
                       (repo.full_name,))
        existing = cursor.fetchone()

        if existing:
            first_seen = existing["first_seen"]
            repo_id = existing["id"]

            cursor.execute("""
                UPDATE analyzed_repos SET
                    name = ?, owner = ?, description = ?, url = ?,
                    stars = ?, forks = ?, open_issues = ?, watchers = ?,
                    language = ?, created_at = ?, updated_at = ?, pushed_at = ?,
                    topics = ?, license = ?, size_kb = ?,
                    compute_score = ?, compute_indicators = ?,
                    friction_score = ?, friction_indicators = ?,
                    visibility_score = ?, visibility_indicators = ?,
                    adoption_score = ?, adoption_indicators = ?,
                    monetization_score = ?, monetization_indicators = ?,
                    functory_fit_score = ?, score_category = ?,
                    profile_type = ?, profile_confidence = ?,
                    has_dockerfile = ?, has_requirements = ?, has_notebooks = ?,
                    has_cuda = ?, has_ml_framework = ?,
                    readme_analysis = ?, issues_analysis = ?,
                    search_query = ?, last_updated = ?
                WHERE full_name = ?
            """, (
                repo.name, repo.owner, repo.description, repo.url,
                repo.stars, repo.forks, repo.open_issues, repo.watchers,
                repo.language, repo.created_at, repo.updated_at, repo.pushed_at,
                repo.topics, repo.license, repo.size_kb,
                repo.compute_score, repo.compute_indicators,
                repo.friction_score, repo.friction_indicators,
                repo.visibility_score, repo.visibility_indicators,
                repo.adoption_score, repo.adoption_indicators,
                repo.monetization_score, repo.monetization_indicators,
                repo.functory_fit_score, repo.score_category,
                repo.profile_type, repo.profile_confidence,
                repo.has_dockerfile, repo.has_requirements, repo.has_notebooks,
                repo.has_cuda, repo.has_ml_framework,
                repo.readme_analysis, repo.issues_analysis,
                repo.search_query, now,
                repo.full_name
            ))
        else:
            first_seen = now
            cursor.execute("""
                INSERT INTO analyzed_repos (
                    full_name, name, owner, description, url,
                    stars, forks, open_issues, watchers,
                    language, created_at, updated_at, pushed_at,
                    topics, license, size_kb,
                    compute_score, compute_indicators,
                    friction_score, friction_indicators,
                    visibility_score, visibility_indicators,
                    adoption_score, adoption_indicators,
                    monetization_score, monetization_indicators,
                    functory_fit_score, score_category,
                    profile_type, profile_confidence,
                    has_dockerfile, has_requirements, has_notebooks,
                    has_cuda, has_ml_framework,
                    readme_analysis, issues_analysis,
                    search_query, first_seen, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                repo.full_name, repo.name, repo.owner, repo.description, repo.url,
                repo.stars, repo.forks, repo.open_issues, repo.watchers,
                repo.language, repo.created_at, repo.updated_at, repo.pushed_at,
                repo.topics, repo.license, repo.size_kb,
                repo.compute_score, repo.compute_indicators,
                repo.friction_score, repo.friction_indicators,
                repo.visibility_score, repo.visibility_indicators,
                repo.adoption_score, repo.adoption_indicators,
                repo.monetization_score, repo.monetization_indicators,
                repo.functory_fit_score, repo.score_category,
                repo.profile_type, repo.profile_confidence,
                repo.has_dockerfile, repo.has_requirements, repo.has_notebooks,
                repo.has_cuda, repo.has_ml_framework,
                repo.readme_analysis, repo.issues_analysis,
                repo.search_query, first_seen, now
            ))
            repo_id = cursor.lastrowid

        conn.commit()
        conn.close()
        return repo_id

    def get_repo_by_name(self, full_name: str) -> Optional[AnalyzedRepo]:
        """Récupère un repo par son nom complet."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM analyzed_repos WHERE full_name = ?", (full_name,))
        row = cursor.fetchone()
        conn.close()

        if row:
            columns = [desc[0] for desc in cursor.description]
            return AnalyzedRepo.from_row(tuple(row), columns)
        return None

    def get_repos(
        self,
        score_category: Optional[str] = None,
        profile_type: Optional[str] = None,
        min_score: float = 0,
        owner: Optional[str] = None,
        order_by: str = "functory_fit_score",
        limit: int = 100,
        offset: int = 0
    ) -> List[AnalyzedRepo]:
        """Récupère les repos avec filtres."""
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM analyzed_repos WHERE functory_fit_score >= ?"
        params = [min_score]

        if score_category:
            query += " AND score_category = ?"
            params.append(score_category)

        if profile_type:
            query += " AND profile_type = ?"
            params.append(profile_type)

        if owner:
            query += " AND owner = ?"
            params.append(owner)

        valid_orders = ["functory_fit_score", "stars", "first_seen", "last_updated"]
        if order_by not in valid_orders:
            order_by = "functory_fit_score"

        query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [AnalyzedRepo.from_row(tuple(row), columns) for row in rows]

    def get_repos_by_owner(self, owner: str) -> List[AnalyzedRepo]:
        """Récupère tous les repos d'un owner."""
        return self.get_repos(owner=owner, limit=1000)

    # =========================================================================
    # OUTREACH LOGS
    # =========================================================================

    def log_outreach(self, log: OutreachLog) -> int:
        """Enregistre un contact effectué."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO outreach_logs (
                prospect_id, prospect_username, repo_full_name,
                channel, template_used, message_subject, message_body,
                sent_at, response_received, response_at, response_content, outcome
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            log.prospect_id, log.prospect_username, log.repo_full_name,
            log.channel, log.template_used, log.message_subject, log.message_body,
            log.sent_at, log.response_received, log.response_at, log.response_content, log.outcome
        ))

        log_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return log_id

    def get_outreach_logs(
        self,
        prospect_username: Optional[str] = None,
        outcome: Optional[str] = None,
        limit: int = 100
    ) -> List[dict]:
        """Récupère les logs de contact."""
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM outreach_logs WHERE 1=1"
        params = []

        if prospect_username:
            query += " AND prospect_username = ?"
            params.append(prospect_username)

        if outcome:
            query += " AND outcome = ?"
            params.append(outcome)

        query += " ORDER BY sent_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # =========================================================================
    # SCAN LOGS
    # =========================================================================

    def log_scan(
        self,
        query_name: str,
        query_string: str,
        repos_found: int,
        repos_analyzed: int,
        high_score_found: int,
        duration_seconds: float,
        success: bool = True,
        error: str = None
    ):
        """Enregistre un log de scan."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO scan_logs (
                scanned_at, query_name, query_string,
                repos_found, repos_analyzed, high_score_found,
                duration_seconds, success, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.utcnow().isoformat(),
            query_name, query_string,
            repos_found, repos_analyzed, high_score_found,
            duration_seconds, int(success), error
        ))

        conn.commit()
        conn.close()

    # =========================================================================
    # STATS
    # =========================================================================

    def get_stats(self) -> dict:
        """Retourne des statistiques globales."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Prospects stats
        cursor.execute("SELECT COUNT(*) FROM prospects")
        total_prospects = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM prospects WHERE functory_fit_score >= 8")
        priority_prospects = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM prospects WHERE functory_fit_score >= 5 AND functory_fit_score < 8")
        opportunistic_prospects = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM prospects WHERE status = 'contacted'")
        contacted_prospects = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM prospects WHERE status = 'converted'")
        converted_prospects = cursor.fetchone()[0]

        # Repos stats
        cursor.execute("SELECT COUNT(*) FROM analyzed_repos")
        total_repos = cursor.fetchone()[0]

        cursor.execute("SELECT AVG(functory_fit_score) FROM analyzed_repos")
        avg_score = cursor.fetchone()[0] or 0

        cursor.execute("SELECT MAX(functory_fit_score) FROM analyzed_repos")
        max_score = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(*) FROM analyzed_repos WHERE score_category = 'priority'")
        priority_repos = cursor.fetchone()[0]

        # Profile distribution
        cursor.execute("""
            SELECT profile_type, COUNT(*) as count
            FROM prospects
            WHERE profile_type != ''
            GROUP BY profile_type
        """)
        profile_distribution = {row[0]: row[1] for row in cursor.fetchall()}

        # Last scan
        cursor.execute("""
            SELECT scanned_at FROM scan_logs
            ORDER BY scanned_at DESC LIMIT 1
        """)
        last_scan_row = cursor.fetchone()
        last_scan = last_scan_row[0] if last_scan_row else None

        # Outreach stats
        cursor.execute("SELECT COUNT(*) FROM outreach_logs")
        total_outreach = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM outreach_logs WHERE outcome = 'positive'")
        positive_responses = cursor.fetchone()[0]

        conn.close()

        return {
            "prospects": {
                "total": total_prospects,
                "priority": priority_prospects,
                "opportunistic": opportunistic_prospects,
                "contacted": contacted_prospects,
                "converted": converted_prospects,
                "profile_distribution": profile_distribution
            },
            "repos": {
                "total": total_repos,
                "average_score": round(avg_score, 2),
                "max_score": round(max_score, 2),
                "priority_count": priority_repos
            },
            "outreach": {
                "total": total_outreach,
                "positive_responses": positive_responses,
                "response_rate": round(positive_responses / max(total_outreach, 1) * 100, 1)
            },
            "last_scan": last_scan
        }

    def search_repos(self, query: str, limit: int = 20) -> List[AnalyzedRepo]:
        """Recherche des repos par nom ou description."""
        conn = self._get_connection()
        cursor = conn.cursor()
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT * FROM analyzed_repos
            WHERE full_name LIKE ? OR description LIKE ? OR topics LIKE ?
            ORDER BY functory_fit_score DESC
            LIMIT ?
        """, (search_term, search_term, search_term, limit))
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [AnalyzedRepo.from_row(tuple(row), columns) for row in rows]

    def search_prospects(self, query: str, limit: int = 20) -> List[DeveloperProspect]:
        """Recherche des prospects par username ou nom."""
        conn = self._get_connection()
        cursor = conn.cursor()
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT * FROM prospects
            WHERE github_username LIKE ? OR name LIKE ? OR bio LIKE ?
            ORDER BY functory_fit_score DESC
            LIMIT ?
        """, (search_term, search_term, search_term, limit))
        rows = cursor.fetchall()
        conn.close()

        columns = [desc[0] for desc in cursor.description]
        return [DeveloperProspect.from_row(tuple(row), columns) for row in rows]


# Instance globale
db = Database()
