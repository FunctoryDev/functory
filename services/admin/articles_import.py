# services/admin/articles_import.py
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import List, Optional, Dict, Any

import re
import unicodedata
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, utcnow, Article

router = APIRouter()


class ArticleImportItem(BaseModel):
    """
    Schéma d'entrée pour un article généré.
    On ignore volontairement tout champ "id" éventuel.
    """
    model_config = ConfigDict(extra="ignore")

    idea_name: Optional[str] = None
    title: str
    slug: Optional[str] = None
    html: str
    category: Optional[str] = None
    meta_description: Optional[str] = None
    tags: Optional[list[str]] = None
    model: Optional[str] = None
    prompt: Optional[str] = None


def _slugify(text: str) -> str:
    if not text:
        return uuid.uuid4().hex[:8]
    # Normalisation ASCII
    s = unicodedata.normalize("NFKD", text)
    s = s.encode("ascii", "ignore").decode("ascii")
    # Remplace tout ce qui n'est pas alphanumérique par des tirets
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s)
    s = s.strip("-").lower()
    if not s:
        s = uuid.uuid4().hex[:8]
    # Limite de sécurité pour le slug (Article.slug = String(200))
    return s[:180]


async def _unique_slug(session: AsyncSession, base_slug: str) -> str:
    """
    Garantit l'unicité du slug (suffixe -2, -3, ...) si collisions.
    """
    slug = base_slug
    idx = 2
    while True:
        exists = await session.scalar(
            select(func.count(Article.id)).where(Article.slug == slug)
        )
        if not exists:
            return slug
        slug = f"{base_slug}-{idx}"
        idx += 1


def _compute_reading_stats(html: str) -> tuple[Optional[int], Optional[int]]:
    """
    Extrait un word_count approximatif à partir du HTML,
    puis en déduit un temps de lecture (200 mots/min).
    """
    if not html:
        return None, None
    # Strip balises HTML
    text = re.sub(r"<[^>]+>", " ", html)
    words = [w for w in text.split() if w]
    wc = len(words)
    if wc == 0:
        return None, None
    minutes = max(1, round(wc / 200))
    return wc, minutes


@router.post("/articles/import")
async def admin_import_articles(
    items: List[ArticleImportItem],
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Import d'articles générés dans la table core.Article.

    - Ignore le champ `id` des items.
    - Remplit les champs disponibles (title, slug, html, category, meta_description, tags).
    - Schedule la publication : 3 par jour, espacés de 8 heures (ordre du tableau).
      → base = utcnow() pour le premier, puis + 8h pour chaque suivant.
    """
    if not items:
        return {"created": 0, "articles": []}

    # 🔥 Récupération de l'état actuel pour la cadence progressive
    last_pub_ts = await session.scalar(select(func.max(Article.published_at)))

    if last_pub_ts:
        current_date = last_pub_ts.date()
        # Compte des articles de la veille (J-1) pour définir la cible
        prev_day_start = datetime.combine(current_date - timedelta(days=1), time.min)
        current_day_start = datetime.combine(current_date, time.min)
        
        count_prev = await session.scalar(
            select(func.count(Article.id)).where(
                Article.published_at >= prev_day_start,
                Article.published_at < current_day_start
            )
        ) or 0
        
        daily_target = count_prev + 1  # Progression : on veut 1 de plus qu'hier
        
        # Combien en a-t-on DÉJÀ aujourd'hui ?
        next_day_start = current_day_start + timedelta(days=1)
        filled_today = await session.scalar(
            select(func.count(Article.id)).where(
                Article.published_at >= current_day_start,
                Article.published_at < next_day_start
            )
        ) or 0
    else:
        # Démarrage à froid : 1er jour, 1er article
        current_date = utcnow().date()
        daily_target = 1
        filled_today = 0

    created_out: list[dict[str, Any]] = []

    for idx, item in enumerate(items):
        # Si le quota du jour est atteint, on passe au jour suivant et on augmente la cible
        if filled_today >= daily_target:
            current_date += timedelta(days=1)
            daily_target += 1
            filled_today = 0

        # Calcul de l'heure : on espace un peu les articles (toutes les 5 min à partir de 08h00)
        # pour garder l'ordre chronologique dans la journée sans dépasser minuit trop vite.
        pub_time = time(8, 0) # Début de journée arbitraire à 08h00
        published_at = datetime.combine(current_date, pub_time) + timedelta(minutes=filled_today * 5)
        
        filled_today += 1

        raw_title = item.title or (item.idea_name or "").strip() or "Untitled article"
        base_slug = (item.slug or "").strip() or _slugify(raw_title)
        unique_slug = await _unique_slug(session, base_slug)

        word_count, reading_minutes = _compute_reading_stats(item.html)

        # 🔥 Nettoyage anti-PostgreSQL: supprime les NULL bytes (\x00) interdits
        clean_html = item.html.replace("\x00", "") if item.html else ""
        clean_meta = (
            item.meta_description.replace("\x00", "")
            if item.meta_description else None
        )
        clean_prompt = (
            item.prompt.replace("\x00", "")
            if item.prompt else None
        )

        extra: Dict[str, Any] = {}
        if item.idea_name:
            extra["idea_name"] = item.idea_name
        if item.model:
            extra["generator_model"] = item.model

        article = Article(
            slug=unique_slug,
            title=raw_title,
            short_type="i",
            category=(item.category or None),
            tags=list(item.tags or []),
            author="Functory",
            origin_url=None,
            meta_description=clean_meta,
            html=clean_html,
            source_format="html",
            word_count=word_count,
            reading_minutes=reading_minutes,
            status="published",
            published_at=published_at,
            created_at=published_at,
            updated_at=published_at,
            extra_json=extra,
            generation_prompt=clean_prompt,
        )
        session.add(article)
        await session.flush()  # pour récupérer article.id / slug

        created_out.append(
            {
                "id": article.id,
                "slug": article.slug,
                "published_at": article.published_at.isoformat() if article.published_at else None,
            }
        )

    await session.commit()

    return {
        "created": len(created_out),
        "articles": created_out,
    }
