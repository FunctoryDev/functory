#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Générateur de sitemaps pour Functory.

- Génère un sitemap statique:   /frontend/dist/sitemaps/static.xml
- Génère des sitemaps articles: /frontend/dist/sitemaps/articles-00001.xml.gz, etc.
- Génère le sitemap index:      /frontend/dist/sitemap.xml

Hypothèses:
- Modèle Article disponible dans core.Article
- Session async via core.SessionLocal
- Les articles publiés sont ceux avec status='published' et published_at non nul.
- URL des articles: BASE_URL + ARTICLE_URL_PREFIX + "/" + slug
"""

from __future__ import annotations

import asyncio
import gzip
import math
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional
import re

from sqlalchemy import select, func

from core import SessionLocal, Article, Function, User, UTC, utcnow


# ============================== CONFIG ========================================

# Base publique de ton site (adapter pour prod/staging via env vars)
BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://functory.dev").rstrip("/")

# Dossier de sortie des sitemaps (doit correspondre à dist_dir dans main.py)
# Racine du projet = dossier qui contient main.py / core.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# En local: <root>/frontend/dist
# En prod (Docker): tu peux surcharger via DIST_DIR=/app/frontend/dist
DEFAULT_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

DIST_DIR = Path(os.getenv("DIST_DIR") or DEFAULT_DIST_DIR).resolve()
SITEMAP_DIR = DIST_DIR / "sitemaps"

# Limite officielle Google: 50 000 URLs max par sitemap
SITEMAP_MAX_URLS = 50_000

# Préfixe d'URL pour les articles (adapter si besoin)
# D'après le commentaire du modèle: URL: /b/ideas/<slug>
ARTICLE_URL_PREFIX = os.getenv("ARTICLE_URL_PREFIX", "/b/ideas").rstrip("/")

# NEW: préfixe pour les URLs de fonctions
FUNCTION_URL_PREFIX = os.getenv("FUNCTION_URL_PREFIX", "/f").rstrip("/")

# NEW: préfixe pour les URLs de profils utilisateurs
USER_URL_PREFIX = os.getenv("USER_URL_PREFIX", "/u").rstrip("/")

# Pages statiques à exposer dans le sitemap statique
# (adapter selon tes routes réelles)
# Format: (path, priority) - priority est optionnel (défaut 0.8)
STATIC_PATHS_WITH_PRIORITY = [
    ("/", 1.0),                         # home - highest priority
    ("/catalog", 0.9),                  # catalogue fonctions - very important
    ("/pricing", 0.8),                  # pricing - important for conversion
    ("/about", 0.6),                    # about - informational
    ("/contact", 0.5),                  # contact - low priority
    ("/ideas", 0.7),                    # ideas leaderboard
    ("/b/ideas", 0.7),                  # articles index
    ("/roadmap", 0.6),                  # roadmap - informational
    ("/docs/how-to-function", 0.7),    # dev docs - technical audience
    ("/docs/mcp", 0.7),                 # MCP reference - technical audience, growing importance
    ("/api-doc", 0.7),                  # API reference - technical audience
]

# Backward compatibility
STATIC_PATHS = [p[0] if isinstance(p, tuple) else p for p in STATIC_PATHS_WITH_PRIORITY]

# Fichier source du changelog (frontend)
CHANGELOG_JS_PATH = PROJECT_ROOT / "frontend" / "src" / "content" / "changelog.js"


def _changelog_path_from_date(date_str: str) -> str:
    y, m, d = date_str.split("-")
    return f"/changelog/{y}/{m}/{d}"

# ============================== HELPERS =======================================


@dataclass
class SitemapFile:
    """Représente un fichier sitemap (ou sitemap index) pour construire l'index."""
    loc: str        # URL publique du fichier sitemap
    lastmod: datetime


def _ensure_dirs() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    SITEMAP_DIR.mkdir(parents=True, exist_ok=True)


def _format_w3c(dt: datetime) -> str:
    """
    Formate un datetime en W3C Datetime pour <lastmod>.
    Exemple: 2025-11-29T09:15:32Z
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    else:
        dt = dt.astimezone(UTC)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def _write_xml_file(xml_bytes: bytes, out_path: Path, gzip_enabled: bool = False) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if gzip_enabled:
        with gzip.open(out_path, "wb") as f:
            f.write(xml_bytes)
    else:
        out_path.write_bytes(xml_bytes)

def _extract_changelog_dates_from_js(path: Path) -> list[str]:
    """
    Parse frontend/src/content/changelog.js et récupère toutes les dates:
      date: "2025-11-29",
    Retourne une liste triée de dates uniques au format "YYYY-MM-DD".
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"[sitemaps] Fichier changelog.js introuvable: {path}")
        return []

    # On matche les lignes du type: date: "2025-11-29",
    pattern = re.compile(r'date:\s*"(\d{4}-\d{2}-\d{2})"')
    dates = {m.group(1) for m in pattern.finditer(text)}

    dates_list = sorted(dates)
    print(f"[sitemaps] {len(dates_list)} dates de changelog trouvées dans {path}")
    return dates_list


# ============================== STATIC SITEMAP ================================

def generate_static_sitemap() -> SitemapFile:
    """
    Génère un sitemap statique simple avec les pages fixes.
    Retourne un SitemapFile pour être inclus dans l'index.
    """
    now = utcnow()

    # Construction XML minimaliste
    lines: List[str] = []
    lines.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>")
    lines.append("<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">")

    lastmod_str = _format_w3c(now)
    for item in STATIC_PATHS_WITH_PRIORITY:
        if isinstance(item, tuple):
            path, priority = item
        else:
            path, priority = item, 0.8

        loc = f"{BASE_URL}{path}"
        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
        lines.append("    <changefreq>weekly</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")

    lines.append("</urlset>")
    xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    out_path = SITEMAP_DIR / "static.xml"
    _write_xml_file(xml_bytes, out_path, gzip_enabled=False)

    return SitemapFile(
        loc=f"{BASE_URL}/sitemaps/static.xml",
        lastmod=now,
    )

# ============================== CHANGELOG SITEMAP =============================

def generate_changelog_sitemap() -> Optional[SitemapFile]:
    """
    Génère un sitemap dédié aux entrées du changelog:
    - /frontend/dist/sitemaps/changelog.xml
    URLs: /changelog/YYYY/MM/DD
    """
    # 1) Récupérer toutes les dates depuis le fichier JS
    all_dates = _extract_changelog_dates_from_js(CHANGELOG_JS_PATH)
    if not all_dates:
        print("[sitemaps] Aucun changelog à indexer (0 dates trouvées).")
        return None

    now = utcnow()

    lines: List[str] = []
    lines.append('<?xml version="1.0" encoding="UTF-8"?>')
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')

    max_dt: datetime | None = None
    count_urls = 0

    for date_str in all_dates:
        # On ignore les entrées "dans le futur"
        try:
            dt = datetime.fromisoformat(date_str)
        except Exception:
            dt = now

        # Normaliser IMMÉDIATEMENT en UTC (datetime aware)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        else:
            dt = dt.astimezone(UTC)

        # Comparaison OK: dt (aware) vs now (aware)
        if dt > now:
            continue

        if max_dt is None or dt > max_dt:
            max_dt = dt

        path = _changelog_path_from_date(date_str)
        loc = f"{BASE_URL}{path}"
        lastmod_str = _format_w3c(dt)

        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
        lines.append("    <changefreq>weekly</changefreq>")
        lines.append("    <priority>0.6</priority>")
        lines.append("  </url>")
        count_urls += 1

    if count_urls == 0:
        print("[sitemaps] Toutes les dates de changelog sont dans le futur, rien à indexer.")
        return None

    lines.append("</urlset>")
    xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    out_path = SITEMAP_DIR / "changelog.xml"
    _write_xml_file(xml_bytes, out_path, gzip_enabled=False)

    file_lastmod = max_dt or now
    sitemap = SitemapFile(
        loc=f"{BASE_URL}/sitemaps/changelog.xml",
        lastmod=file_lastmod,
    )

    print(f"[sitemaps] changelog.xml généré ({count_urls} URLs): {sitemap.loc}")
    return sitemap


# ============================== ARTICLES SITEMAPS =============================

async def generate_article_sitemaps() -> List[SitemapFile]:
    """
    Pagine les articles publiés en chunks de SITEMAP_MAX_URLS et génère
    des fichiers articles-00001.xml.gz, articles-00002.xml.gz, etc.
    Retourne la liste des SitemapFile générés.
    """
    sitemap_files: List[SitemapFile] = []

    async with SessionLocal() as session:
        # On ne veut que les articles publiés *dans le passé* (ou maintenant)
        now = utcnow()

        # Nombre total d'articles publiés et déjà visibles
        count_q = select(func.count()).select_from(Article).where(
            Article.status == "published",
            Article.published_at.isnot(None),
            Article.published_at <= now,
        )
        total_articles = int((await session.scalar(count_q)) or 0)
        print(f"[sitemaps] Articles publiés: {total_articles}")

        if total_articles == 0:
            return sitemap_files

        num_sitemaps = math.ceil(total_articles / SITEMAP_MAX_URLS)
        print(f"[sitemaps] Nombre de sitemaps 'articles-*' à générer: {num_sitemaps}")

        for idx in range(num_sitemaps):
            offset = idx * SITEMAP_MAX_URLS
            limit = SITEMAP_MAX_URLS
            print(f"[sitemaps] Génération du chunk articles #{idx + 1}/{num_sitemaps} (offset={offset}, limit={limit})")

            q = (
                select(Article.slug, Article.published_at, Article.updated_at, Article.created_at)
                .where(
                    Article.status == "published",
                    Article.published_at.isnot(None),
                    Article.published_at <= now,
                )
                .order_by(Article.published_at.asc(), Article.id.asc())
                .limit(limit)
                .offset(offset)
            )

            rows = (await session.execute(q)).all()
            if not rows:
                break

            # Construire le XML pour ce chunk
            lines: List[str] = []
            lines.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>")
            lines.append("<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">")

            # lastmod global du fichier: max des dates d'articles (ou now)
            max_dt: datetime | None = None

            for slug, published_at, updated_at, created_at in rows:
                path = f"{ARTICLE_URL_PREFIX}/{slug}"
                loc = f"{BASE_URL}{path}"

                # Choisir la meilleure date pour lastmod de l'URL
                dt: datetime | None = published_at or updated_at or created_at
                if dt is None:
                    dt = utcnow()
                if max_dt is None or dt > max_dt:
                    max_dt = dt
                lastmod_str = _format_w3c(dt)

                lines.append("  <url>")
                lines.append(f"    <loc>{loc}</loc>")
                lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
                lines.append("    <changefreq>weekly</changefreq>")
                lines.append("    <priority>0.7</priority>")
                lines.append("  </url>")

            lines.append("</urlset>")
            xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

            # Nom du fichier: articles-00001.xml.gz, etc.
            filename = f"articles-{idx + 1:05d}.xml.gz"
            out_path = SITEMAP_DIR / filename
            _write_xml_file(xml_bytes, out_path, gzip_enabled=True)

            file_lastmod = max_dt or utcnow()
            sitemap_files.append(
                SitemapFile(
                    loc=f"{BASE_URL}/sitemaps/{filename}",
                    lastmod=file_lastmod,
                )
            )

    return sitemap_files

# ============================== USERS SITEMAPS ================================

async def generate_user_sitemaps() -> List[SitemapFile]:
    """
    Génère des sitemaps pour les utilisateurs ayant un username défini.
    URLs du type: BASE_URL + USER_URL_PREFIX + "/" + username
    """
    sitemap_files: List[SitemapFile] = []

    async with SessionLocal() as session:
        count_q = select(func.count()).select_from(User).where(
            User.username.isnot(None),
            User.username != "",
        )
        total_users = int((await session.scalar(count_q)) or 0)
        print(f"[sitemaps] Utilisateurs avec username: {total_users}")

        if total_users == 0:
            return sitemap_files

        num_sitemaps = math.ceil(total_users / SITEMAP_MAX_URLS)
        print(f"[sitemaps] Nombre de sitemaps 'users-*' à générer: {num_sitemaps}")

        for idx in range(num_sitemaps):
            offset = idx * SITEMAP_MAX_URLS
            limit = SITEMAP_MAX_URLS
            print(f"[sitemaps] Génération du chunk users #{idx + 1}/{num_sitemaps} (offset={offset}, limit={limit})")

            q = (
                select(
                    User.username,
                    User.username_updated_at,
                    User.id,
                )
                .where(
                    User.username.isnot(None),
                    User.username != "",
                )
                .order_by(User.username.asc(), User.id.asc())
                .limit(limit)
                .offset(offset)
            )

            rows = (await session.execute(q)).all()
            if not rows:
                break

            lines: List[str] = []
            lines.append('<?xml version="1.0" encoding="UTF-8"?>')
            lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')

            max_dt: datetime | None = None

            for username, username_updated_at, _id in rows:
                path = f"{USER_URL_PREFIX}/{username}"
                loc = f"{BASE_URL}{path}"

                dt: datetime | None = username_updated_at or utcnow()
                if max_dt is None or dt > max_dt:
                    max_dt = dt
                lastmod_str = _format_w3c(dt)

                lines.append("  <url>")
                lines.append(f"    <loc>{loc}</loc>")
                lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
                lines.append("    <changefreq>weekly</changefreq>")
                lines.append("    <priority>0.2</priority>")
                lines.append("  </url>")

            lines.append("</urlset>")
            xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

            filename = f"users-{idx + 1:05d}.xml.gz"
            out_path = SITEMAP_DIR / filename
            _write_xml_file(xml_bytes, out_path, gzip_enabled=True)

            file_lastmod = max_dt or utcnow()
            sitemap_files.append(
                SitemapFile(
                    loc=f"{BASE_URL}/sitemaps/{filename}",
                    lastmod=file_lastmod,
                )
            )

    return sitemap_files

# ============================== FUNCTIONS SITEMAPS ============================

async def generate_function_sitemaps() -> List[SitemapFile]:
    """
    Génère des sitemaps pour les fonctions publiées (visibilité 'monetized').
    URLs du type: BASE_URL + FUNCTION_URL_PREFIX + "/" + slug
    Ici on considère slug = "<namespace>/<name>".
    """
    sitemap_files: List[SitemapFile] = []

    async with SessionLocal() as session:
        # On ne prend que les fonctions réellement publiques
        count_q = select(func.count()).select_from(Function).where(
            Function.visibility == "monetized",
        )
        total_functions = int((await session.scalar(count_q)) or 0)
        print(f"[sitemaps] Fonctions publiques (monetized): {total_functions}")

        if total_functions == 0:
            return sitemap_files

        num_sitemaps = math.ceil(total_functions / SITEMAP_MAX_URLS)
        print(f"[sitemaps] Nombre de sitemaps 'functions-*' à générer: {num_sitemaps}")

        for idx in range(num_sitemaps):
            offset = idx * SITEMAP_MAX_URLS
            limit = SITEMAP_MAX_URLS
            print(f"[sitemaps] Génération du chunk functions #{idx + 1}/{num_sitemaps} (offset={offset}, limit={limit})")

            q = (
                select(
                    Function.namespace,
                    Function.name,
                    Function.created_at,
                    Function.id,
                )
                .where(Function.visibility == "monetized")
                .order_by(Function.created_at.asc(), Function.id.asc())
                .limit(limit)
                .offset(offset)
            )

            rows = (await session.execute(q)).all()
            if not rows:
                break

            lines: List[str] = []
            lines.append('<?xml version="1.0" encoding="UTF-8"?>')
            lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')

            max_dt: datetime | None = None

            for namespace, name, created_at, fn_id in rows:
                # URL canonique des fonctions: /f/<function_id>
                path = f"{FUNCTION_URL_PREFIX}/{fn_id}"
                loc = f"{BASE_URL}{path}"

                dt: datetime | None = created_at or utcnow()
                if max_dt is None or dt > max_dt:
                    max_dt = dt
                lastmod_str = _format_w3c(dt)

                lines.append("  <url>")
                lines.append(f"    <loc>{loc}</loc>")
                lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
                lines.append("    <changefreq>weekly</changefreq>")
                lines.append("    <priority>0.9</priority>")
                lines.append("  </url>")

            lines.append("</urlset>")
            xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

            filename = f"functions-{idx + 1:05d}.xml.gz"
            out_path = SITEMAP_DIR / filename
            _write_xml_file(xml_bytes, out_path, gzip_enabled=True)

            file_lastmod = max_dt or utcnow()
            sitemap_files.append(
                SitemapFile(
                    loc=f"{BASE_URL}/sitemaps/{filename}",
                    lastmod=file_lastmod,
                )
            )

    return sitemap_files


# ============================== SITEMAP INDEX =================================

def generate_sitemap_index(children: List[SitemapFile]) -> None:
    """
    Génère le sitemap index à la racine:
    - /frontend/dist/sitemap.xml

    Il référence:
      - /sitemaps/static.xml
      - /sitemaps/articles-xxxxx.xml.gz
      - (éventuellement d'autres sections plus tard)
    """
    if not children:
        print("[sitemaps] Avertissement: aucun sitemap enfant à indexer.")

    lines: List[str] = []
    lines.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>")
    lines.append("<sitemapindex xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">")

    for c in children:
        lastmod_str = _format_w3c(c.lastmod)
        lines.append("  <sitemap>")
        lines.append(f"    <loc>{c.loc}</loc>")
        lines.append(f"    <lastmod>{lastmod_str}</lastmod>")
        lines.append("  </sitemap>")

    lines.append("</sitemapindex>")
    xml_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    out_path = DIST_DIR / "sitemap.xml"
    _write_xml_file(xml_bytes, out_path, gzip_enabled=False)
    print(f"[sitemaps] sitemap index écrit dans: {out_path}")


# ============================== MAIN ==========================================

async def _async_main() -> None:
    print(f"[sitemaps] BASE_URL={BASE_URL}")
    print(f"[sitemaps] DIST_DIR={DIST_DIR}")
    print(f"[sitemaps] SITEMAP_DIR={SITEMAP_DIR}")
    _ensure_dirs()

    # 1) Sitemap statique
    static_file = generate_static_sitemap()
    print(f"[sitemaps] static.xml généré: {static_file.loc}")

    # 2) Sitemaps articles
    article_files = await generate_article_sitemaps()
    for f in article_files:
        print(f"[sitemaps] sitemap articles enfant: {f.loc}")

    # 2bis) Sitemaps fonctions
    function_files = await generate_function_sitemaps()
    for f in function_files:
        print(f"[sitemaps] sitemap functions enfant: {f.loc}")

    # 2ter) Sitemaps utilisateurs
    user_files = await generate_user_sitemaps()
    for f in user_files:
        print(f"[sitemaps] sitemap users enfant: {f.loc}")

    # 3) Sitemap changelog
    changelog_file = generate_changelog_sitemap()

    # 4) Index global avec tous les enfants
    all_children: List[SitemapFile] = [static_file, *article_files, *function_files, *user_files]
    if changelog_file is not None:
        all_children.append(changelog_file)

    generate_sitemap_index(all_children)

    print("[sitemaps] Terminé.")


def main() -> None:
    asyncio.run(_async_main())


if __name__ == "__main__":
    main()
