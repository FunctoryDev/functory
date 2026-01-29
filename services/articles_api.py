# services/articles_api.py

from __future__ import annotations

from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, Article, utcnow

import unicodedata
import re as _re

router = APIRouter(prefix="/v0/articles", tags=["Articles"])


# ------------------------------ Helpers --------------------------------------


def _strip_html(s: str | None) -> str:
    import re

    if not s:
        return ""
    # Supprime les tags et compacte les espaces
    txt = re.sub(r"<[^>]+>", " ", s)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def _derive_excerpt(html: str | None, meta_description: str | None) -> Optional[str]:
    import re

    if meta_description:
        return meta_description.strip()

    if not html:
        return None

    # 1er paragraphe si possible
    m = re.search(r"<p[^>]*>([\s\S]*?)</p>", html, flags=re.IGNORECASE)
    txt = _strip_html(m.group(1) if m else html)
    if not txt:
        return None
    return (txt[:237] + "…") if len(txt) > 240 else txt


def _reading_minutes(html: str | None, existing_word_count: Optional[int]) -> (Optional[int], Optional[int]):
    if not html:
        return None, existing_word_count

    wc = int(existing_word_count or 0)
    if wc <= 0:
        wc = len(_strip_html(html).split())
    if wc <= 0:
        return None, None
    mins = max(1, round(wc / 200))
    return mins, wc

def _slugify_category(label: str) -> Optional[tuple[str, str]]:
    """
    Normalise une catégorie:
    - insensible à la casse ("banGer" / "banger" → même slug)
    - slug sans accents ni caractères spéciaux
    - label de display: "Banger" (1ère lettre majuscule, reste minuscule)
    """
    s = (label or "").strip()
    if not s:
        return None

    lower = s.lower()
    nfkd = unicodedata.normalize("NFD", lower)
    no_accents = "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")
    slug = _re.sub(r"[^a-z0-9]+", "-", no_accents)
    slug = _re.sub(r"^-+|-+$", "", slug)
    if not slug:
        return None

    display = lower[:1].upper() + lower[1:]
    return slug, display


def _extract_categories_for_article(
    category: Optional[str],
    tags: List[str] | None,
) -> List[tuple[str, str]]:
    """
    Retourne la liste (slug, label_normalisé) pour un article donné.
    - Si `category` est renseigné, on l'utilise
    - Sinon, on tombe back sur les `tags`
    """
    raw_labels: List[str] = []
    if category:
        raw_labels.append(category)
    elif tags:
        raw_labels.extend(tags)

    out: List[tuple[str, str]] = []
    for raw in raw_labels:
        res = _slugify_category(str(raw or ""))
        if not res:
            continue
        out.append(res)
    return out


# ------------------------------ Schemas --------------------------------------


class ArticleIndexItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    short_type: str
    category: Optional[str] = None
    # Slugs de catégories effectives pour cet article (servira pour le filtrage front)
    category_slugs: List[str] = []
    tags: List[str] = []
    meta_description: Optional[str] = None
    excerpt: Optional[str] = None
    reading_minutes: Optional[int] = None
    views_count: int

    # Pour compat front : champ "author"
    author: Optional[str] = None


class CategoryStatOut(BaseModel):
    slug: str
    label: str
    count: int


class ArticlesIndexOut(BaseModel):
    items: List[ArticleIndexItemOut]
    total: int
    categories: List[CategoryStatOut]


class ArticleDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    title: str
    short_type: str
    category: Optional[str] = None
    tags: List[str] = []
    meta_description: Optional[str] = None
    html: str

    origin_url: Optional[str] = None
    author: Optional[str] = None

    word_count: Optional[int] = None
    reading_minutes: Optional[int] = None

    status: str
    created_at: datetime
    updated_at: datetime

    views_count: int
    comments_count: int


# ------------------------------ Endpoints ------------------------------------


@router.get("", response_model=ArticlesIndexOut)
async def list_articles(
    request: Request,
    session: AsyncSession = Depends(get_session),
    limit: int = Query(30, ge=1, le=200),
    offset: int = Query(0, ge=0),
    short_type: str = Query("i", description="Filtre par type court (par défaut 'i' = ideas)"),
    status: str = Query("published", description="Filtre par statut (draft|published|archived)"),
    category_slug: Optional[str] = Query(
        None,
        alias="category_slug",
        description="Slug de catégorie pour filtrer les articles",
    ),
):
    """
    Index des articles pour /b/ideas :
    - filtré par short_type (i) + status (published)
    - trié par published_at desc puis created_at desc
    """
    now = utcnow()
    base_filters = [
        Article.short_type == short_type,
        Article.status == status,
        # ⚠️ On exclut les articles avec published_at dans le futur
        or_(Article.published_at == None, Article.published_at <= now),  # noqa: E711
    ]

    # Normalise le slug de catégorie éventuel
    normalized_category_slug = (category_slug or "").strip().lower() or None

    # Stats catégories (hors futur), insensibles à la casse,
    # et collecte des IDs pour la catégorie demandée.
    cat_map: Dict[str, Dict[str, Any]] = {}
    category_article_ids: set[str] = set()

    all_cat_rows = (
        await session.execute(
            select(Article.id, Article.category, Article.tags).where(*base_filters)
        )
    ).all()

    for art_id, category, tags in all_cat_rows:
        pairs = _extract_categories_for_article(category, tags or [])
        has_requested_category = False

        for slug, label in pairs:
            entry = cat_map.get(slug)
            if entry:
                entry["count"] += 1
            else:
                cat_map[slug] = {"slug": slug, "label": label, "count": 1}

            if normalized_category_slug and slug == normalized_category_slug:
                has_requested_category = True

        if normalized_category_slug and has_requested_category:
            category_article_ids.add(str(art_id))

    # Total d'articles pour la vue courante :
    # - sans filtre de catégorie : total global
    # - avec filtre : total pour cette catégorie uniquement
    if normalized_category_slug:
        total = len(category_article_ids)
    else:
        total = len(all_cat_rows)

    # Catégories triées par nombre d'articles décroissant
    categories_out = [
        CategoryStatOut(slug=v["slug"], label=v["label"], count=v["count"])
        for v in sorted(cat_map.values(), key=lambda x: x["count"], reverse=True)
    ]

    # Page courante (limit/offset), même filtre (hors futur + éventuelle catégorie)
    rows: List[Article] = []
    if not normalized_category_slug or category_article_ids:
        q = select(Article).where(*base_filters)
        if normalized_category_slug:
            q = q.where(Article.id.in_(category_article_ids))
        q = q.order_by(
            Article.published_at.desc().nullslast(),
            Article.created_at.desc(),
        ).limit(limit).offset(offset)
        rows = list((await session.scalars(q)).all())

    items: List[ArticleIndexItemOut] = []
    changed = False

    for art in rows:
        # Calcul lecture / excerpt au besoin, et stocke en DB pour la prochaine fois
        rm, wc = _reading_minutes(art.html, art.word_count)
        if rm is not None and art.reading_minutes != rm:
            art.reading_minutes = rm
            changed = True
        if wc is not None and art.word_count != wc:
            art.word_count = wc
            changed = True

        excerpt = _derive_excerpt(art.html, art.meta_description)

        # Catégories effectives pour cet article (slugs) – insensibles à la casse
        pairs = _extract_categories_for_article(art.category, art.tags or [])
        category_slugs = sorted({slug for slug, _ in pairs})

        items.append(
            ArticleIndexItemOut(
                slug=art.slug,
                title=art.title,
                short_type=art.short_type,
                category=art.category,
                category_slugs=category_slugs,
                tags=art.tags or [],
                meta_description=art.meta_description,
                excerpt=excerpt,
                reading_minutes=art.reading_minutes,
                views_count=art.views_count or 0,
                author=art.author,
            )
        )

    if changed:
        # Best effort : ne doit pas bloquer la réponse
        try:
            await session.commit()
        except Exception:
            await session.rollback()

    return ArticlesIndexOut(
        items=items,
        total=total,
        categories=categories_out,
    )


@router.get("/{slug}", response_model=ArticleDetailOut)
async def get_article(
    slug: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    status: str = Query("published", description="Statut attendu (par défaut 'published')"),
):
    """
    Détail d'un article pour /b/ideas/<slug>.
    Incrémente le compteur de vues à chaque appel réussi.
    """
    now = utcnow()

    q = select(Article).where(Article.slug == slug)

    # On applique le filtre de statut si fourni
    if status:
        q = q.where(Article.status == status)

    # Si on demande un article "published", on NE RENVOIE PAS
    # ceux dont la date de publication est dans le futur.
    if status == "published":
        q = q.where(
            or_(Article.published_at == None, Article.published_at <= now)  # noqa: E711
        )

    art: Article | None = (await session.scalars(q)).first()
    if not art:
        raise HTTPException(404, "Article not found")

    # Lecture / word_count lazy
    rm, wc = _reading_minutes(art.html, art.word_count)
    if rm is not None:
        art.reading_minutes = rm
    if wc is not None:
        art.word_count = wc

    # Incrément des vues (light analytics)
    art.views_count = (art.views_count or 0) + 1
    art.updated_at = utcnow()

    try:
        await session.commit()
    except Exception:
        await session.rollback()

    return ArticleDetailOut(
        id=art.id,
        slug=art.slug,
        title=art.title,
        short_type=art.short_type,
        category=art.category,
        tags=art.tags or [],
        meta_description=art.meta_description,
        html=art.html,
        origin_url=art.origin_url,
        author=art.author,
        word_count=art.word_count,
        reading_minutes=art.reading_minutes,
        status=art.status,
        created_at=art.created_at,
        updated_at=art.updated_at,
        views_count=art.views_count or 0,
        comments_count=art.comments_count or 0,
    )
