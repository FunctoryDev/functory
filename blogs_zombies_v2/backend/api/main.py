"""
FastAPI Application.
Main API for blogs-zombies-v2.
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional

import yaml
from fastapi import FastAPI, Depends, HTTPException, Query, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..models import (
    get_db, init_db, Base, engine,
    ScrapedEvent, Classification, GeneratedArticle, ArticleStatus,
    PublicationLog, PublicationStatus, APICallLog,
)

# Security
security = HTTPBearer(auto_error=False)
API_TOKEN = os.getenv("API_TOKEN", "dev-token")


def verify_token(credentials: HTTPAuthorizationCredentials = Security(security)):
    """Verify API token."""
    if not credentials or credentials.credentials != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing API token")
    return credentials.credentials


# Pydantic models
class BlogResponse(BaseModel):
    domain: str
    title: str
    tagline: str
    topic: str
    status: str
    posts_count: int
    target_audience: str
    tone: str


class ArticleResponse(BaseModel):
    id: int
    blog_domain: str
    title: str
    slug: str
    meta_description: Optional[str]
    category: Optional[str]
    tags: List[str]
    word_count: int
    reading_time_minutes: int
    status: str
    published_url: Optional[str]
    published_at: Optional[datetime]
    created_at: datetime


class ArticleDetailResponse(ArticleResponse):
    content_html: str
    content_md: str
    meta_title: Optional[str]
    keywords: List[str]
    faq: List[dict]
    featured_image_url: Optional[str]


class PublishRequest(BaseModel):
    article_id: int
    schedule_time: Optional[datetime] = None


class StatsResponse(BaseModel):
    total_events: int
    total_classifications: int
    total_articles: int
    published_articles: int
    pending_articles: int
    total_cost_usd: float
    articles_today: int
    events_today: int


class EventResponse(BaseModel):
    id: int
    source_type: str
    title: str
    summary: Optional[str]
    external_url: Optional[str]
    source_score: float
    tags: List[str]
    scraped_at: datetime
    classified: bool


# App lifecycle
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Create FastAPI application."""
    app = FastAPI(
        title="Blogs Zombies V2 API",
        description="API for automated blog content generation and management",
        version="2.0.0",
        lifespan=lifespan,
    )

    # CORS
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    return app


app = create_app()


# =============================================================================
# HEALTH & INFO
# =============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/stats", response_model=StatsResponse)
async def get_stats(
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Get global statistics."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    total_events = db.query(ScrapedEvent).count()
    total_classifications = db.query(Classification).count()
    total_articles = db.query(GeneratedArticle).count()
    published_articles = db.query(GeneratedArticle).filter(
        GeneratedArticle.status == ArticleStatus.PUBLISHED
    ).count()
    pending_articles = db.query(GeneratedArticle).filter(
        GeneratedArticle.status.in_([ArticleStatus.DRAFT, ArticleStatus.VALIDATED])
    ).count()

    # Total cost
    total_cost = db.query(APICallLog).with_entities(
        db.query(APICallLog.cost_usd).as_scalar()
    ).scalar() or 0

    # Today's stats
    events_today = db.query(ScrapedEvent).filter(
        ScrapedEvent.scraped_at >= today
    ).count()
    articles_today = db.query(GeneratedArticle).filter(
        GeneratedArticle.generated_at >= today
    ).count()

    return StatsResponse(
        total_events=total_events,
        total_classifications=total_classifications,
        total_articles=total_articles,
        published_articles=published_articles,
        pending_articles=pending_articles,
        total_cost_usd=float(total_cost or 0),
        articles_today=articles_today,
        events_today=events_today,
    )


# =============================================================================
# BLOGS
# =============================================================================

def _load_blogs() -> List[dict]:
    """Load blogs from config file."""
    config_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "config", "blogs.yaml"
    )
    try:
        with open(config_path, "r") as f:
            data = yaml.safe_load(f)
            return data.get("blogs", [])
    except FileNotFoundError:
        return []


@app.get("/blogs", response_model=List[BlogResponse])
async def list_blogs(
    _: str = Depends(verify_token),
    db: Session = Depends(get_db),
):
    """List all configured blogs."""
    blogs = _load_blogs()
    result = []

    for blog in blogs:
        # Count published articles for this blog
        posts_count = db.query(GeneratedArticle).filter(
            GeneratedArticle.blog_domain == blog["domain"],
            GeneratedArticle.status == ArticleStatus.PUBLISHED,
        ).count()

        result.append(BlogResponse(
            domain=blog["domain"],
            title=blog["title"],
            tagline=blog.get("tagline", ""),
            topic=blog.get("topic", ""),
            status=blog.get("status", "active"),
            posts_count=posts_count,
            target_audience=blog.get("target_audience", ""),
            tone=blog.get("tone", ""),
        ))

    return result


@app.get("/blogs/{domain}")
async def get_blog(
    domain: str,
    _: str = Depends(verify_token),
):
    """Get blog details by domain."""
    blogs = _load_blogs()
    blog = next((b for b in blogs if b["domain"] == domain), None)

    if not blog:
        raise HTTPException(status_code=404, detail="Blog not found")

    return blog


@app.get("/blogs/{domain}/editorial-context")
async def get_editorial_context(
    domain: str,
    _: str = Depends(verify_token),
):
    """Get full editorial context for article generators."""
    blogs = _load_blogs()
    blog = next((b for b in blogs if b["domain"] == domain), None)

    if not blog:
        raise HTTPException(status_code=404, detail="Blog not found")

    return {
        "domain": blog["domain"],
        "title": blog["title"],
        "topic": blog["topic"],
        "target_audience": blog["target_audience"],
        "tone": blog["tone"],
        "content_guidelines": blog.get("content_guidelines", []),
        "article_formats": blog.get("article_formats", []),
        "cta_standard": blog.get("cta_standard", ""),
        "sources_inspiration": blog.get("sources_inspiration", []),
    }


# =============================================================================
# EVENTS (SCRAPED)
# =============================================================================

@app.get("/events", response_model=List[EventResponse])
async def list_events(
    source_type: Optional[str] = None,
    classified: Optional[bool] = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """List scraped events."""
    query = db.query(ScrapedEvent)

    if source_type:
        query = query.filter(ScrapedEvent.source.has(name=source_type))
    if classified is not None:
        query = query.filter(ScrapedEvent.classified == classified)

    query = query.order_by(ScrapedEvent.scraped_at.desc())
    events = query.offset(offset).limit(limit).all()

    return [
        EventResponse(
            id=e.id,
            source_type=e.source.source_type.value if e.source else "unknown",
            title=e.title,
            summary=e.summary,
            external_url=e.external_url,
            source_score=e.source_score,
            tags=e.tags or [],
            scraped_at=e.scraped_at,
            classified=e.classified,
        )
        for e in events
    ]


@app.get("/events/{event_id}")
async def get_event(
    event_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Get event by ID."""
    event = db.query(ScrapedEvent).filter(ScrapedEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    return {
        "id": event.id,
        "source_type": event.source.source_type.value if event.source else "unknown",
        "title": event.title,
        "summary": event.summary,
        "content": event.content,
        "external_url": event.external_url,
        "author": event.author,
        "source_score": event.source_score,
        "tags": event.tags,
        "extra_data": event.extra_data,
        "event_date": event.event_date,
        "scraped_at": event.scraped_at,
        "classified": event.classified,
        "classification": {
            "blog_domain": event.classification.blog_domain,
            "article_format": event.classification.article_format,
            "relevance_score": event.classification.relevance_score,
            "suggested_title": event.classification.suggested_title,
        } if event.classification else None,
    }


# =============================================================================
# ARTICLES
# =============================================================================

@app.get("/articles", response_model=List[ArticleResponse])
async def list_articles(
    blog_domain: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """List generated articles."""
    query = db.query(GeneratedArticle)

    if blog_domain:
        query = query.filter(GeneratedArticle.blog_domain == blog_domain)
    if status:
        query = query.filter(GeneratedArticle.status == ArticleStatus(status))

    query = query.order_by(GeneratedArticle.generated_at.desc())
    articles = query.offset(offset).limit(limit).all()

    result = []
    for a in articles:
        pub_log = db.query(PublicationLog).filter(
            PublicationLog.article_id == a.id
        ).first()

        result.append(ArticleResponse(
            id=a.id,
            blog_domain=a.blog_domain,
            title=a.title,
            slug=a.slug,
            meta_description=a.meta_description,
            category=a.category,
            tags=a.tags or [],
            word_count=a.word_count,
            reading_time_minutes=a.reading_time_minutes,
            status=a.status.value,
            published_url=pub_log.published_url if pub_log else None,
            published_at=a.published_at,
            created_at=a.generated_at,
        ))

    return result


@app.get("/articles/{article_id}", response_model=ArticleDetailResponse)
async def get_article(
    article_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Get article details by ID."""
    article = db.query(GeneratedArticle).filter(
        GeneratedArticle.id == article_id
    ).first()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    pub_log = db.query(PublicationLog).filter(
        PublicationLog.article_id == article.id
    ).first()

    return ArticleDetailResponse(
        id=article.id,
        blog_domain=article.blog_domain,
        title=article.title,
        slug=article.slug,
        content_html=article.content_html,
        content_md=article.content_md,
        meta_title=article.meta_title,
        meta_description=article.meta_description,
        keywords=article.keywords or [],
        category=article.category,
        tags=article.tags or [],
        faq=article.faq or [],
        word_count=article.word_count,
        reading_time_minutes=article.reading_time_minutes,
        status=article.status.value,
        featured_image_url=article.featured_image_url,
        published_url=pub_log.published_url if pub_log else None,
        published_at=article.published_at,
        created_at=article.generated_at,
    )


@app.post("/articles/{article_id}/publish")
async def publish_article(
    article_id: int,
    request: PublishRequest = None,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Publish an article."""
    from ..publisher import ArticlePublisher

    article = db.query(GeneratedArticle).filter(
        GeneratedArticle.id == article_id
    ).first()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    if article.status == ArticleStatus.PUBLISHED:
        raise HTTPException(status_code=400, detail="Article already published")

    publisher = ArticlePublisher(db_session=db)
    result = publisher.publish_article(
        article_id=article_id,
        blog_domain=article.blog_domain,
        slug=article.slug,
        schedule_time=request.schedule_time if request else None,
    )

    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    return {
        "success": True,
        "published_url": result.published_url,
        "scheduled": request.schedule_time is not None if request else False,
    }


@app.delete("/articles/{article_id}")
async def delete_article(
    article_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Delete an article."""
    article = db.query(GeneratedArticle).filter(
        GeneratedArticle.id == article_id
    ).first()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # Delete related records
    db.query(PublicationLog).filter(
        PublicationLog.article_id == article_id
    ).delete()

    db.delete(article)
    db.commit()

    return {"success": True}


# =============================================================================
# PUBLIC BLOG ENDPOINTS (NO AUTH)
# =============================================================================

@app.get("/public/blogs/{domain}/articles")
async def get_public_blog_articles(
    domain: str,
    limit: int = Query(20, le=50),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Get published articles for a blog (public endpoint)."""
    articles = db.query(GeneratedArticle).filter(
        GeneratedArticle.blog_domain == domain,
        GeneratedArticle.status == ArticleStatus.PUBLISHED,
    ).order_by(
        GeneratedArticle.published_at.desc()
    ).offset(offset).limit(limit).all()

    return [
        {
            "id": a.id,
            "title": a.title,
            "slug": a.slug,
            "meta_description": a.meta_description,
            "category": a.category,
            "tags": a.tags,
            "reading_time": a.reading_time_minutes,
            "published_at": a.published_at.isoformat() if a.published_at else None,
        }
        for a in articles
    ]


@app.get("/public/blogs/{domain}/articles/{slug}")
async def get_public_article(
    domain: str,
    slug: str,
    db: Session = Depends(get_db),
):
    """Get a single published article (public endpoint)."""
    article = db.query(GeneratedArticle).filter(
        GeneratedArticle.blog_domain == domain,
        GeneratedArticle.slug == slug,
        GeneratedArticle.status == ArticleStatus.PUBLISHED,
    ).first()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # Get blog info
    blogs = _load_blogs()
    blog = next((b for b in blogs if b["domain"] == domain), None)

    return {
        "id": article.id,
        "blog": {
            "domain": domain,
            "title": blog["title"] if blog else domain,
            "tagline": blog.get("tagline", "") if blog else "",
        },
        "title": article.title,
        "slug": article.slug,
        "content_html": article.content_html,
        "meta_title": article.meta_title,
        "meta_description": article.meta_description,
        "keywords": article.keywords,
        "category": article.category,
        "tags": article.tags,
        "faq": article.faq,
        "word_count": article.word_count,
        "reading_time": article.reading_time_minutes,
        "published_at": article.published_at.isoformat() if article.published_at else None,
    }


# =============================================================================
# PIPELINE CONTROLS
# =============================================================================

@app.post("/pipeline/scrape")
async def trigger_scrape(
    source: Optional[str] = None,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Trigger scraping manually."""
    from ..scrapers import ScraperManager
    import asyncio
    import traceback

    manager = ScraperManager(db_session=db)

    if source:
        try:
            events = await manager.scrape_source(source, save_to_db=True)
            count = len(events) if events else 0

            # Vérifier combien ont été sauvegardés (nouveaux vs duplicates)
            # On compte les events dans la DB pour cette source
            from ..models import EventSource
            event_source = db.query(EventSource).filter(EventSource.name == source).first()
            db_count = 0
            if event_source:
                db_count = db.query(ScrapedEvent).filter(
                    ScrapedEvent.source_id == event_source.id
                ).count()

            # Détails supplémentaires
            details = {
                "source": source,
                "events_scraped": count,
                "events_in_db": db_count,
                "status": "success" if count > 0 else "empty",
                "saved_to_db": True,
            }

            if count == 0:
                details["reason"] = "No new events found. Source may have been scraped recently, or no new content available."

            # Ajouter les titres des events scrapés pour debug
            # events peut être une liste de ScrapedEventData (objets) ou de dicts
            if events and len(events) > 0:
                sample_titles = []
                for e in events[:3]:
                    if hasattr(e, 'title'):
                        sample_titles.append(e.title[:80] if e.title else "No title")
                    elif isinstance(e, dict):
                        sample_titles.append(e.get("title", "No title")[:80])
                details["sample_titles"] = sample_titles

            return details

        except Exception as e:
            error_msg = str(e)
            error_type = type(e).__name__

            # Messages d'erreur plus détaillés selon le type
            if "rate limit" in error_msg.lower() or "429" in error_msg:
                reason = f"Rate limited by {source}. Try again in a few minutes."
            elif "timeout" in error_msg.lower():
                reason = f"Connection timeout to {source}. The source may be slow or unavailable."
            elif "connection" in error_msg.lower():
                reason = f"Connection error to {source}. Check network or source availability."
            elif "401" in error_msg or "403" in error_msg or "unauthorized" in error_msg.lower():
                reason = f"Authentication error for {source}. API key may be missing or invalid."
            elif "404" in error_msg:
                reason = f"Source endpoint not found for {source}. The API may have changed."
            else:
                reason = f"{error_type}: {error_msg}"

            return {
                "source": source,
                "events_scraped": 0,
                "status": "error",
                "reason": reason,
                "error_type": error_type,
                "error_details": error_msg[:500],
            }
    else:
        # Scrape all sources
        results = {}
        errors = {}

        try:
            all_results = await manager.scrape_all(save_to_db=True)

            for src, events in all_results.items():
                if isinstance(events, Exception):
                    errors[src] = str(events)
                    results[src] = 0
                else:
                    results[src] = len(events) if events else 0

        except Exception as e:
            return {
                "status": "error",
                "reason": f"Failed to scrape all sources: {str(e)}",
                "sources_scraped": 0,
                "total_events": 0,
            }

        total = sum(results.values())
        return {
            "status": "success" if total > 0 else "empty",
            "sources_scraped": len(results),
            "total_events": total,
            "by_source": results,
            "errors": errors if errors else None,
            "reason": "No new events found across all sources" if total == 0 else None,
        }


@app.post("/pipeline/classify/{event_id}")
async def trigger_classify(
    event_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Classify a single event."""
    from ..classifier import ClaudeClassifier

    event = db.query(ScrapedEvent).filter(ScrapedEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    classifier = ClaudeClassifier()
    result = classifier.classify_event(
        event_id=event.id,
        title=event.title,
        summary=event.summary,
        source_type=event.source.source_type.value if event.source else "unknown",
        tags=event.tags or [],
        extra_data=event.extra_data,
    )

    if not result:
        raise HTTPException(status_code=500, detail="Classification failed")

    # Save to database
    classification = Classification(
        event_id=event.id,
        blog_domain=result.blog_domain,
        article_format=result.article_format,
        relevance_score=result.relevance_score,
        urgency_score=result.urgency_score,
        suggested_angle=result.suggested_angle,
        suggested_title=result.suggested_title,
        keywords=result.keywords,
        reasoning=result.reasoning,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=result.cost_usd,
    )
    db.add(classification)
    event.classified = True
    db.commit()

    return {
        "event_id": event_id,
        "blog_domain": result.blog_domain,
        "article_format": result.article_format,
        "relevance_score": result.relevance_score,
        "suggested_title": result.suggested_title,
    }


@app.post("/pipeline/generate/{classification_id}")
async def trigger_generate(
    classification_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Generate article from classification."""
    from ..generator import ArticleGenerator

    classification = db.query(Classification).filter(
        Classification.id == classification_id
    ).first()

    if not classification:
        raise HTTPException(status_code=404, detail="Classification not found")

    event = classification.event

    generator = ArticleGenerator()
    result = generator.generate_article(
        classification_id=classification.id,
        blog_domain=classification.blog_domain,
        article_format=classification.article_format,
        event_title=event.title,
        event_summary=event.summary or "",
        suggested_angle=classification.suggested_angle,
        suggested_title=classification.suggested_title,
        keywords=classification.keywords or [],
        event_url=event.external_url,
        extra_data=event.extra_data,
    )

    if not result:
        raise HTTPException(status_code=500, detail="Generation failed")

    # Save to database
    article = GeneratedArticle(
        classification_id=classification.id,
        blog_domain=result.blog_domain,
        slug=result.slug,
        article_format=result.article_format,
        title=result.title,
        content_md=result.content_md,
        content_html=result.content_html,
        outline=result.outline,
        meta_title=result.meta_title,
        meta_description=result.meta_description,
        keywords=result.keywords,
        category=result.category,
        tags=result.tags,
        faq=result.faq,
        word_count=result.word_count,
        reading_time_minutes=result.reading_time_minutes,
        outline_tokens=result.outline_tokens,
        content_input_tokens=result.content_input_tokens,
        content_output_tokens=result.content_output_tokens,
        total_cost_usd=result.total_cost_usd,
        generation_time_seconds=result.generation_time_seconds,
        status=ArticleStatus.DRAFT,
    )
    db.add(article)
    db.commit()

    return {
        "article_id": article.id,
        "title": article.title,
        "word_count": article.word_count,
        "cost_usd": result.total_cost_usd,
    }


# =============================================================================
# PIPELINE LOGS & MONITORING
# =============================================================================

# In-memory store for pipeline logs (in production, use Redis or DB)
pipeline_logs = []
pipeline_executions = []


class PipelineLogEntry(BaseModel):
    stage: str
    sub_step: Optional[str]
    level: str  # info, success, warning, error
    message: str
    timestamp: Optional[datetime] = None
    execution_id: Optional[str] = None


class PipelineExecutionStatus(BaseModel):
    execution_id: str
    status: str  # running, completed, error
    started_at: datetime
    completed_at: Optional[datetime]
    stages_completed: List[str]
    current_stage: Optional[str]
    current_sub_step: Optional[str]
    articles_generated: int
    errors: List[str]


@app.get("/pipeline/logs")
async def get_pipeline_logs(
    execution_id: Optional[str] = None,
    stage: Optional[str] = None,
    level: Optional[str] = None,
    limit: int = Query(100, le=500),
    _: str = Depends(verify_token),
):
    """Get pipeline execution logs."""
    filtered_logs = pipeline_logs

    if execution_id:
        filtered_logs = [l for l in filtered_logs if l.get("execution_id") == execution_id]
    if stage:
        filtered_logs = [l for l in filtered_logs if l.get("stage") == stage]
    if level:
        filtered_logs = [l for l in filtered_logs if l.get("level") == level]

    return {"logs": filtered_logs[-limit:], "total": len(filtered_logs)}


@app.post("/pipeline/logs")
async def add_pipeline_log(
    log: PipelineLogEntry,
    _: str = Depends(verify_token),
):
    """Add a pipeline log entry."""
    log_entry = {
        "id": len(pipeline_logs) + 1,
        "stage": log.stage,
        "sub_step": log.sub_step,
        "level": log.level,
        "message": log.message,
        "timestamp": (log.timestamp or datetime.utcnow()).isoformat(),
        "execution_id": log.execution_id,
    }
    pipeline_logs.append(log_entry)

    # Keep only last 1000 logs in memory
    if len(pipeline_logs) > 1000:
        pipeline_logs.pop(0)

    return log_entry


@app.delete("/pipeline/logs")
async def clear_pipeline_logs(
    _: str = Depends(verify_token),
):
    """Clear all pipeline logs."""
    pipeline_logs.clear()
    return {"success": True, "message": "Logs cleared"}


@app.get("/pipeline/executions")
async def get_pipeline_executions(
    limit: int = Query(10, le=50),
    _: str = Depends(verify_token),
):
    """Get recent pipeline executions."""
    return {"executions": pipeline_executions[-limit:]}


@app.post("/pipeline/executions")
async def create_pipeline_execution(
    _: str = Depends(verify_token),
):
    """Create a new pipeline execution record."""
    import uuid
    execution = {
        "execution_id": str(uuid.uuid4())[:8],
        "status": "running",
        "started_at": datetime.utcnow().isoformat(),
        "completed_at": None,
        "stages_completed": [],
        "current_stage": None,
        "current_sub_step": None,
        "articles_generated": 0,
        "errors": [],
    }
    pipeline_executions.append(execution)

    # Keep only last 50 executions
    if len(pipeline_executions) > 50:
        pipeline_executions.pop(0)

    return execution


@app.patch("/pipeline/executions/{execution_id}")
async def update_pipeline_execution(
    execution_id: str,
    status: Optional[str] = None,
    current_stage: Optional[str] = None,
    current_sub_step: Optional[str] = None,
    stage_completed: Optional[str] = None,
    articles_generated: Optional[int] = None,
    error: Optional[str] = None,
    _: str = Depends(verify_token),
):
    """Update a pipeline execution status."""
    execution = next((e for e in pipeline_executions if e["execution_id"] == execution_id), None)

    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    if status:
        execution["status"] = status
        if status in ["completed", "error"]:
            execution["completed_at"] = datetime.utcnow().isoformat()

    if current_stage:
        execution["current_stage"] = current_stage

    if current_sub_step:
        execution["current_sub_step"] = current_sub_step

    if stage_completed and stage_completed not in execution["stages_completed"]:
        execution["stages_completed"].append(stage_completed)

    if articles_generated is not None:
        execution["articles_generated"] = articles_generated

    if error:
        execution["errors"].append(error)

    return execution


@app.get("/pipeline/status")
async def get_pipeline_status(
    db: Session = Depends(get_db),
    _: str = Depends(verify_token),
):
    """Get current pipeline status and statistics."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    # Get current running execution
    current_execution = next(
        (e for e in reversed(pipeline_executions) if e["status"] == "running"),
        None
    )

    # Today's stats
    events_today = db.query(ScrapedEvent).filter(
        ScrapedEvent.scraped_at >= today
    ).count()

    articles_today = db.query(GeneratedArticle).filter(
        GeneratedArticle.generated_at >= today
    ).count()

    published_today = db.query(GeneratedArticle).filter(
        GeneratedArticle.published_at >= today
    ).count()

    # Recent errors from logs
    recent_errors = [l for l in pipeline_logs[-50:] if l.get("level") == "error"]

    return {
        "is_running": current_execution is not None,
        "current_execution": current_execution,
        "today": {
            "events_scraped": events_today,
            "articles_generated": articles_today,
            "articles_published": published_today,
        },
        "recent_errors": recent_errors[-5:],
        "last_execution": pipeline_executions[-1] if pipeline_executions else None,
    }


# =============================================================================
# GITHUB SCOUT
# =============================================================================

class GithubScoutRepoResponse(BaseModel):
    id: int
    full_name: str
    name: str
    owner: str
    description: Optional[str]
    url: str
    stars: int
    forks: int
    open_issues: int
    watchers: int
    language: str
    topics: List[str]
    stars_today: int
    stars_week: int
    api_feasibility_score: float
    functory_fit_score: float  # Score Functory Fit (0-100)
    domain_tags: List[str]
    api_categories: List[str]  # Catégories API Functory
    keywords: List[str]
    complexity_estimate: str
    has_examples: bool
    has_notebooks: bool
    score: float
    score_breakdown: dict
    first_seen: Optional[str]
    last_updated: Optional[str]
    trending_period: Optional[str]
    times_trending: int


# Définition des catégories API (miroir de config.py)
API_CATEGORIES_CONFIG = {
    "media": {
        "name": "Media Manipulation",
        "description": "Image, video, audio, voice, OCR - the most used APIs",
        "icon": "Image",
        "color": "purple"
    },
    "automation": {
        "name": "Automation & Scraping",
        "description": "Web scraping, agents, RAG, workflows, webhooks",
        "icon": "Bot",
        "color": "blue"
    },
    "geospatial": {
        "name": "Geospatial & Data",
        "description": "Location, maps, clustering, data processing",
        "icon": "MapPin",
        "color": "green"
    },
    "devops": {
        "name": "DevOps & Git",
        "description": "Git utilities, CLI, Docker, CI/CD helpers",
        "icon": "GitBranch",
        "color": "orange"
    },
    "fintech": {
        "name": "Fintech & Math",
        "description": "Currency, finance calculations, crypto, simulations",
        "icon": "DollarSign",
        "color": "emerald"
    },
    "nlp_classic": {
        "name": "NLP Classic",
        "description": "Text processing, embeddings, search, similarity",
        "icon": "FileText",
        "color": "indigo"
    },
    "utilities": {
        "name": "Dev Utilities",
        "description": "Format, validate, generate, SDK, helpers",
        "icon": "Wrench",
        "color": "slate"
    }
}


class GithubScoutStatsResponse(BaseModel):
    total_repos: int
    average_score: float
    max_score: float
    high_score_repos: int
    last_fetch: Optional[str]


def _get_scout_db():
    """Get GitHub Scout database connection."""
    import sqlite3
    from pathlib import Path
    scout_db_path = Path(__file__).parent.parent.parent / "github_scout" / "data" / "repos.db"
    if not scout_db_path.exists():
        return None
    conn = sqlite3.connect(scout_db_path)
    conn.row_factory = sqlite3.Row
    return conn


@app.get("/github-scout/stats", response_model=GithubScoutStatsResponse)
async def get_github_scout_stats(
    _: str = Depends(verify_token),
):
    """Get GitHub Scout statistics."""
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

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

    return GithubScoutStatsResponse(
        total_repos=total_repos,
        average_score=round(avg_score, 2),
        max_score=round(max_score, 2),
        high_score_repos=high_score_count,
        last_fetch=last_fetch
    )


@app.get("/github-scout/repos", response_model=List[GithubScoutRepoResponse])
async def get_github_scout_repos(
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    order_by: str = Query("score", regex="^(score|stars|forks|last_updated|first_seen|functory_fit_score)$"),
    min_score: Optional[float] = Query(None, ge=0, le=100),
    min_functory_fit: Optional[float] = Query(None, ge=0, le=100),  # Filtre Functory Fit
    language: Optional[str] = None,
    category: Optional[str] = None,  # Filtre par catégorie API
    search: Optional[str] = None,
    _: str = Depends(verify_token),
):
    """Get GitHub Scout repositories."""
    import json
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

    cursor = conn.cursor()

    # Build query
    query = "SELECT * FROM repos WHERE 1=1"
    params = []

    if min_score is not None:
        query += " AND score >= ?"
        params.append(min_score)

    if min_functory_fit is not None:
        query += " AND functory_fit_score >= ?"
        params.append(min_functory_fit)

    if language:
        query += " AND language = ?"
        params.append(language)

    if category:
        query += " AND api_categories LIKE ?"
        params.append(f'%"{category}"%')

    if search:
        query += " AND (full_name LIKE ? OR description LIKE ? OR keywords LIKE ?)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    result = []
    for row in rows:
        try:
            topics = json.loads(row["topics"]) if row["topics"] else []
        except:
            topics = []
        try:
            domain_tags = json.loads(row["domain_tags"]) if row["domain_tags"] else []
        except:
            domain_tags = []
        try:
            api_categories = json.loads(row["api_categories"]) if row["api_categories"] else []
        except:
            api_categories = []
        try:
            keywords = json.loads(row["keywords"]) if row["keywords"] else []
        except:
            keywords = []
        try:
            score_breakdown = json.loads(row["score_breakdown"]) if row["score_breakdown"] else {}
        except:
            score_breakdown = {}

        result.append(GithubScoutRepoResponse(
            id=row["id"],
            full_name=row["full_name"],
            name=row["name"],
            owner=row["owner"],
            description=row["description"],
            url=row["url"] or f"https://github.com/{row['full_name']}",
            stars=row["stars"],
            forks=row["forks"],
            open_issues=row["open_issues"],
            watchers=row["watchers"],
            language=row["language"] or "Unknown",
            topics=topics,
            stars_today=row["stars_today"],
            stars_week=row["stars_week"],
            api_feasibility_score=row["api_feasibility_score"],
            functory_fit_score=row["functory_fit_score"] if "functory_fit_score" in row.keys() else 0.0,
            domain_tags=domain_tags,
            api_categories=api_categories,
            keywords=keywords,
            complexity_estimate=row["complexity_estimate"],
            has_examples=bool(row["has_examples"]),
            has_notebooks=bool(row["has_notebooks"]),
            score=row["score"],
            score_breakdown=score_breakdown,
            first_seen=row["first_seen"],
            last_updated=row["last_updated"],
            trending_period=row["trending_period"],
            times_trending=row["times_trending"]
        ))

    return result


@app.get("/github-scout/repos/{repo_name:path}")
async def get_github_scout_repo(
    repo_name: str,
    _: str = Depends(verify_token),
):
    """Get a specific GitHub Scout repository by full name (owner/repo)."""
    import json
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM repos WHERE full_name = ?", (repo_name,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Repository not found")

    # Get score history
    cursor.execute("""
        SELECT * FROM score_history
        WHERE repo_full_name = ?
        ORDER BY recorded_at DESC
        LIMIT 30
    """, (repo_name,))
    history = [dict(h) for h in cursor.fetchall()]
    conn.close()

    try:
        topics = json.loads(row["topics"]) if row["topics"] else []
    except:
        topics = []
    try:
        domain_tags = json.loads(row["domain_tags"]) if row["domain_tags"] else []
    except:
        domain_tags = []
    try:
        keywords = json.loads(row["keywords"]) if row["keywords"] else []
    except:
        keywords = []
    try:
        score_breakdown = json.loads(row["score_breakdown"]) if row["score_breakdown"] else {}
    except:
        score_breakdown = {}

    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "name": row["name"],
        "owner": row["owner"],
        "description": row["description"],
        "url": row["url"] or f"https://github.com/{row['full_name']}",
        "stars": row["stars"],
        "forks": row["forks"],
        "open_issues": row["open_issues"],
        "watchers": row["watchers"],
        "language": row["language"] or "Unknown",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "pushed_at": row["pushed_at"],
        "topics": topics,
        "license": row["license"],
        "size_kb": row["size_kb"],
        "default_branch": row["default_branch"],
        "stars_today": row["stars_today"],
        "stars_week": row["stars_week"],
        "forks_velocity": row["forks_velocity"],
        "commit_frequency": row["commit_frequency"],
        "issue_activity": row["issue_activity"],
        "api_feasibility_score": row["api_feasibility_score"],
        "domain_tags": domain_tags,
        "keywords": keywords,
        "complexity_estimate": row["complexity_estimate"],
        "has_examples": bool(row["has_examples"]),
        "has_notebooks": bool(row["has_notebooks"]),
        "score": row["score"],
        "score_breakdown": score_breakdown,
        "first_seen": row["first_seen"],
        "last_updated": row["last_updated"],
        "trending_period": row["trending_period"],
        "times_trending": row["times_trending"],
        "score_history": history
    }


@app.post("/github-scout/fetch")
async def trigger_github_scout_fetch(
    period: str = Query("daily", regex="^(daily|weekly|monthly)$"),
    quick: bool = Query(True),
    _: str = Depends(verify_token),
):
    """Trigger GitHub Scout to fetch trending repos."""
    import subprocess
    import sys
    from pathlib import Path

    scout_dir = Path(__file__).parent.parent.parent / "github_scout"
    cli_path = scout_dir / "cli.py"

    if not cli_path.exists():
        raise HTTPException(status_code=404, detail="GitHub Scout CLI not found")

    try:
        cmd = [sys.executable, str(cli_path), "trending", "--period", period]
        if quick:
            cmd.append("--quick")

        result = subprocess.run(
            cmd,
            cwd=str(scout_dir),
            capture_output=True,
            text=True,
            timeout=300  # 5 min timeout
        )

        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr or "Unknown error",
                "output": result.stdout
            }

        return {
            "success": True,
            "output": result.stdout,
            "period": period,
            "quick": quick
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Fetch timed out after 5 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@app.get("/github-scout/languages")
async def get_github_scout_languages(
    _: str = Depends(verify_token),
):
    """Get unique languages from GitHub Scout repos."""
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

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


@app.get("/github-scout/domain-tags")
async def get_github_scout_domain_tags(
    _: str = Depends(verify_token),
):
    """Get domain tag statistics from GitHub Scout repos."""
    import json
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT domain_tags FROM repos WHERE domain_tags != '[]'")
    rows = cursor.fetchall()
    conn.close()

    tag_counts = {}
    for row in rows:
        try:
            tags = json.loads(row["domain_tags"]) if row["domain_tags"] else []
            for tag in tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        except:
            continue

    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
    return [{"tag": tag, "count": count} for tag, count in sorted_tags]


@app.get("/github-scout/categories")
async def get_github_scout_categories(
    _: str = Depends(verify_token),
):
    """Get API category definitions and statistics."""
    import json
    conn = _get_scout_db()
    if not conn:
        raise HTTPException(status_code=404, detail="GitHub Scout database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT api_categories FROM repos WHERE api_categories != '[]'")
    rows = cursor.fetchall()
    conn.close()

    # Compter les repos par catégorie
    category_counts = {}
    for row in rows:
        try:
            cats = json.loads(row["api_categories"]) if row["api_categories"] else []
            for cat in cats:
                category_counts[cat] = category_counts.get(cat, 0) + 1
        except:
            continue

    # Combiner avec la config des catégories
    result = []
    for cat_id, cat_config in API_CATEGORIES_CONFIG.items():
        result.append({
            "id": cat_id,
            "name": cat_config["name"],
            "description": cat_config["description"],
            "icon": cat_config["icon"],
            "color": cat_config["color"],
            "count": category_counts.get(cat_id, 0)
        })

    # Trier par count décroissant
    result.sort(key=lambda x: x["count"], reverse=True)
    return result


# =============================================================================
# FUNCTORY SCOUTING - Developer Scouting for Compute-Intensive Projects
# =============================================================================

# Configuration des profils cibles
FUNCTORY_TARGET_PROFILES = {
    "ml_ai_dev": {
        "name": "Dev ML/AI indépendant",
        "description": "PyTorch, TensorFlow, diffusers",
        "color": "purple"
    },
    "hpc_simulation": {
        "name": "Dev HPC / simulation",
        "description": "CUDA, JAX, MPI",
        "color": "blue"
    },
    "viral_project": {
        "name": "Projet viral GitHub",
        "description": "Trending, 200+ stars",
        "color": "emerald"
    },
    "researcher_phd": {
        "name": "Chercheur / PhD",
        "description": "Publications avec code",
        "color": "orange"
    }
}

FUNCTORY_SCORE_CATEGORIES = {
    "priority": {"min": 8, "max": 12, "label": "Prioritaire", "color": "emerald"},
    "opportunistic": {"min": 5, "max": 7, "label": "Opportuniste", "color": "blue"},
    "backlog": {"min": 0, "max": 4, "label": "Backlog", "color": "gray"}
}


def _get_functory_db():
    """Get connection to Functory Scouting SQLite database."""
    import sqlite3
    db_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "functory_scouting", "data", "functory_scouts.db"
    )

    # Create directory if it doesn't exist
    db_dir = os.path.dirname(db_path)
    if not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)

    # Create database if it doesn't exist
    db_exists = os.path.exists(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    if not db_exists:
        # Initialize tables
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

    return conn


# Pydantic models for Functory Scouting
class FunctoryProspectResponse(BaseModel):
    id: int
    github_username: str
    github_url: str
    name: Optional[str]
    email: Optional[str]
    bio: Optional[str]
    company: Optional[str]
    location: Optional[str]
    twitter_username: Optional[str]
    followers: int
    public_repos: int
    profile_type: Optional[str]
    profile_confidence: float
    compute_score: float
    friction_score: float
    visibility_score: float
    adoption_score: float
    monetization_score: float
    functory_fit_score: float
    status: str
    notes: Optional[str]
    tags: List[str]
    repos_analyzed: List[str]
    best_repo: Optional[str]
    first_seen: Optional[str]
    last_updated: Optional[str]


class FunctoryRepoResponse(BaseModel):
    id: int
    full_name: str
    name: str
    owner: str
    description: Optional[str]
    url: str
    stars: int
    forks: int
    open_issues: int
    language: Optional[str]
    topics: List[str]
    compute_score: float
    friction_score: float
    visibility_score: float
    adoption_score: float
    monetization_score: float
    functory_fit_score: float
    score_category: str
    profile_type: Optional[str]
    profile_confidence: float
    has_dockerfile: bool
    has_requirements: bool
    has_notebooks: bool
    has_cuda: bool
    has_ml_framework: bool
    first_seen: Optional[str]
    last_updated: Optional[str]


class FunctoryStatsResponse(BaseModel):
    prospects: dict
    repos: dict
    outreach: dict
    last_scan: Optional[str]


class FunctoryScanRequest(BaseModel):
    queries: Optional[List[str]] = None
    deep_analysis: bool = True


@app.get("/functory-scouting/stats", response_model=FunctoryStatsResponse)
async def get_functory_stats(
    _: str = Depends(verify_token),
):
    """Get Functory Scouting statistics."""
    conn = _get_functory_db()
    if not conn:
        return FunctoryStatsResponse(
            prospects={"total": 0, "priority": 0, "opportunistic": 0, "contacted": 0, "converted": 0, "profile_distribution": {}},
            repos={"total": 0, "average_score": 0, "max_score": 0, "priority_count": 0},
            outreach={"total": 0, "positive_responses": 0, "response_rate": 0},
            last_scan=None
        )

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

    # Profile distribution
    cursor.execute("""
        SELECT profile_type, COUNT(*) as count
        FROM prospects
        WHERE profile_type IS NOT NULL AND profile_type != ''
        GROUP BY profile_type
    """)
    profile_distribution = {row[0]: row[1] for row in cursor.fetchall()}

    # Repos stats
    cursor.execute("SELECT COUNT(*) FROM analyzed_repos")
    total_repos = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(functory_fit_score) FROM analyzed_repos")
    avg_score = cursor.fetchone()[0] or 0

    cursor.execute("SELECT MAX(functory_fit_score) FROM analyzed_repos")
    max_score = cursor.fetchone()[0] or 0

    cursor.execute("SELECT COUNT(*) FROM analyzed_repos WHERE score_category = 'priority'")
    priority_repos = cursor.fetchone()[0]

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

    return FunctoryStatsResponse(
        prospects={
            "total": total_prospects,
            "priority": priority_prospects,
            "opportunistic": opportunistic_prospects,
            "contacted": contacted_prospects,
            "converted": converted_prospects,
            "profile_distribution": profile_distribution
        },
        repos={
            "total": total_repos,
            "average_score": round(avg_score, 2),
            "max_score": round(max_score, 2),
            "priority_count": priority_repos
        },
        outreach={
            "total": total_outreach,
            "positive_responses": positive_responses,
            "response_rate": round(positive_responses / max(total_outreach, 1) * 100, 1)
        },
        last_scan=last_scan
    )


@app.get("/functory-scouting/prospects")
async def get_functory_prospects(
    status: Optional[str] = None,
    profile_type: Optional[str] = None,
    min_score: float = Query(0, ge=0, le=12),
    category: Optional[str] = None,
    search: Optional[str] = None,
    order_by: str = Query("functory_fit_score", enum=["functory_fit_score", "first_seen", "last_updated", "followers"]),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    _: str = Depends(verify_token),
):
    """Get Functory prospects with filters."""
    import json
    conn = _get_functory_db()
    if not conn:
        return []

    cursor = conn.cursor()

    query = "SELECT * FROM prospects WHERE functory_fit_score >= ?"
    params = [min_score]

    if status:
        query += " AND status = ?"
        params.append(status)

    if profile_type:
        query += " AND profile_type = ?"
        params.append(profile_type)

    if category:
        if category == "priority":
            query += " AND functory_fit_score >= 8"
        elif category == "opportunistic":
            query += " AND functory_fit_score >= 5 AND functory_fit_score < 8"
        elif category == "backlog":
            query += " AND functory_fit_score < 5"

    if search:
        query += " AND (github_username LIKE ? OR name LIKE ? OR bio LIKE ?)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    prospects = []
    for row in rows:
        prospect = dict(row)
        # Parse JSON fields
        try:
            prospect["tags"] = json.loads(prospect.get("tags", "[]"))
        except:
            prospect["tags"] = []
        try:
            prospect["repos_analyzed"] = json.loads(prospect.get("repos_analyzed", "[]"))
        except:
            prospect["repos_analyzed"] = []
        prospects.append(prospect)

    return prospects


@app.get("/functory-scouting/prospects/{username}")
async def get_functory_prospect(
    username: str,
    _: str = Depends(verify_token),
):
    """Get a specific Functory prospect by username."""
    import json
    conn = _get_functory_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Functory Scouting database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM prospects WHERE github_username = ?", (username,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Prospect not found")

    prospect = dict(row)
    try:
        prospect["tags"] = json.loads(prospect.get("tags", "[]"))
    except:
        prospect["tags"] = []
    try:
        prospect["repos_analyzed"] = json.loads(prospect.get("repos_analyzed", "[]"))
    except:
        prospect["repos_analyzed"] = []

    return prospect


@app.put("/functory-scouting/prospects/{username}/status")
async def update_functory_prospect_status(
    username: str,
    status: str = Query(..., enum=["discovered", "qualified", "contacted", "responded", "converted", "rejected"]),
    notes: Optional[str] = None,
    _: str = Depends(verify_token),
):
    """Update prospect status."""
    conn = _get_functory_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Functory Scouting database not found")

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

    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Prospect not found")

    conn.commit()
    conn.close()

    return {"success": True, "username": username, "status": status}


@app.get("/functory-scouting/repos")
async def get_functory_repos(
    category: Optional[str] = Query(None, enum=["priority", "opportunistic", "backlog"]),
    profile_type: Optional[str] = None,
    min_score: float = Query(0, ge=0, le=12),
    owner: Optional[str] = None,
    search: Optional[str] = None,
    order_by: str = Query("functory_fit_score", enum=["functory_fit_score", "stars", "first_seen", "last_updated"]),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    _: str = Depends(verify_token),
):
    """Get analyzed repos with filters."""
    import json
    conn = _get_functory_db()
    if not conn:
        return []

    cursor = conn.cursor()

    query = "SELECT * FROM analyzed_repos WHERE functory_fit_score >= ?"
    params = [min_score]

    if category:
        query += " AND score_category = ?"
        params.append(category)

    if profile_type:
        query += " AND profile_type = ?"
        params.append(profile_type)

    if owner:
        query += " AND owner = ?"
        params.append(owner)

    if search:
        query += " AND (full_name LIKE ? OR description LIKE ? OR topics LIKE ?)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    query += f" ORDER BY {order_by} DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    repos = []
    for row in rows:
        repo = dict(row)
        # Parse JSON fields
        try:
            repo["topics"] = json.loads(repo.get("topics", "[]"))
        except:
            repo["topics"] = []
        try:
            repo["compute_indicators"] = json.loads(repo.get("compute_indicators", "[]"))
        except:
            repo["compute_indicators"] = []
        try:
            repo["friction_indicators"] = json.loads(repo.get("friction_indicators", "[]"))
        except:
            repo["friction_indicators"] = []
        try:
            repo["visibility_indicators"] = json.loads(repo.get("visibility_indicators", "[]"))
        except:
            repo["visibility_indicators"] = []
        try:
            repo["adoption_indicators"] = json.loads(repo.get("adoption_indicators", "[]"))
        except:
            repo["adoption_indicators"] = []
        try:
            repo["monetization_indicators"] = json.loads(repo.get("monetization_indicators", "[]"))
        except:
            repo["monetization_indicators"] = []
        repos.append(repo)

    return repos


@app.get("/functory-scouting/repos/{full_name:path}")
async def get_functory_repo(
    full_name: str,
    _: str = Depends(verify_token),
):
    """Get a specific analyzed repo by full name (owner/repo)."""
    import json
    conn = _get_functory_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Functory Scouting database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM analyzed_repos WHERE full_name = ?", (full_name,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Repo not found")

    repo = dict(row)
    # Parse JSON fields
    for field in ["topics", "compute_indicators", "friction_indicators", "visibility_indicators", "adoption_indicators", "monetization_indicators", "readme_analysis", "issues_analysis"]:
        try:
            repo[field] = json.loads(repo.get(field, "[]" if "indicators" in field or field == "topics" else "{}"))
        except:
            repo[field] = [] if "indicators" in field or field == "topics" else {}

    return repo


@app.post("/functory-scouting/scan")
async def trigger_functory_scan(
    queries: Optional[List[str]] = None,
    deep: bool = Query(True, description="Deep analysis with additional API calls"),
    _: str = Depends(verify_token),
):
    """Trigger a Functory Scouting scan."""
    import subprocess
    import sys

    # Build command
    cli_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "functory_scouting", "cli.py"
    )

    if not os.path.exists(cli_path):
        raise HTTPException(status_code=404, detail="Functory Scouting CLI not found")

    cmd = [sys.executable, cli_path, "scan"]
    if queries:
        cmd.extend(["--queries", ",".join(queries)])
    if not deep:
        cmd.append("--quick")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600  # 10 minutes max
        )

        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None,
            "queries": queries,
            "deep": deep
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Scan timed out after 10 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@app.post("/functory-scouting/scan/repo/{full_name:path}")
async def scan_single_repo(
    full_name: str,
    _: str = Depends(verify_token),
):
    """Scan a single repo."""
    import subprocess
    import sys

    cli_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "functory_scouting", "cli.py"
    )

    if not os.path.exists(cli_path):
        raise HTTPException(status_code=404, detail="Functory Scouting CLI not found")

    cmd = [sys.executable, cli_path, "repo", full_name]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )

        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None,
            "repo": full_name
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Scan timed out after 2 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@app.post("/functory-scouting/scan/user/{username}")
async def scan_user_repos(
    username: str,
    limit: int = Query(10, le=30),
    _: str = Depends(verify_token),
):
    """Scan repos of a specific user."""
    import subprocess
    import sys

    cli_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "functory_scouting", "cli.py"
    )

    if not os.path.exists(cli_path):
        raise HTTPException(status_code=404, detail="Functory Scouting CLI not found")

    cmd = [sys.executable, cli_path, "user", username, "--limit", str(limit)]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300
        )

        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None,
            "username": username
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Scan timed out after 5 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@app.get("/functory-scouting/profiles")
async def get_functory_profiles(
    _: str = Depends(verify_token),
):
    """Get target profile definitions."""
    return FUNCTORY_TARGET_PROFILES


@app.get("/functory-scouting/score-categories")
async def get_functory_score_categories(
    _: str = Depends(verify_token),
):
    """Get score category definitions."""
    return FUNCTORY_SCORE_CATEGORIES


@app.get("/functory-scouting/queries")
async def get_functory_queries(
    _: str = Depends(verify_token),
):
    """Get available search queries."""
    # Import from functory_scouting config
    try:
        import sys
        scouting_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "functory_scouting"
        )
        if scouting_path not in sys.path:
            sys.path.insert(0, scouting_path)

        from config import SEARCH_QUERIES
        return SEARCH_QUERIES
    except ImportError:
        # Fallback to hardcoded queries
        return {
            "ml_gpu_pytorch": {"query": "pytorch inference gpu stars:>100", "language": "Python", "profile": "ml_ai_dev"},
            "ml_gpu_tensorflow": {"query": "tensorflow model gpu stars:>100", "language": "Python", "profile": "ml_ai_dev"},
            "diffusion_models": {"query": "diffusion model stable-diffusion stars:>50", "language": "Python", "profile": "ml_ai_dev"},
            "cuda_compute": {"query": "cuda gpu parallel computing stars:>50", "language": "Python", "profile": "hpc_simulation"},
            "llm_inference": {"query": "llm inference local stars:>100", "language": "Python", "profile": "ml_ai_dev"}
        }


@app.get("/functory-scouting/scan-logs")
async def get_functory_scan_logs(
    limit: int = Query(20, le=100),
    _: str = Depends(verify_token),
):
    """Get recent scan logs."""
    conn = _get_functory_db()
    if not conn:
        return []

    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM scan_logs
        ORDER BY scanned_at DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


@app.get("/functory-scouting/outreach-templates")
async def get_functory_outreach_templates(
    _: str = Depends(verify_token),
):
    """Get outreach email templates."""
    try:
        import sys
        scouting_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "functory_scouting"
        )
        if scouting_path not in sys.path:
            sys.path.insert(0, scouting_path)

        from config import OUTREACH_TEMPLATES
        return OUTREACH_TEMPLATES
    except ImportError:
        return {}


@app.post("/functory-scouting/outreach")
async def log_outreach(
    prospect_username: str,
    repo_full_name: str,
    channel: str = Query(..., enum=["email", "github_issue", "twitter", "linkedin"]),
    template_used: Optional[str] = None,
    message_subject: Optional[str] = None,
    message_body: Optional[str] = None,
    _: str = Depends(verify_token),
):
    """Log an outreach attempt."""
    conn = _get_functory_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Functory Scouting database not found")

    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()

    # Get prospect_id
    cursor.execute("SELECT id FROM prospects WHERE github_username = ?", (prospect_username,))
    row = cursor.fetchone()
    prospect_id = row[0] if row else None

    cursor.execute("""
        INSERT INTO outreach_logs (
            prospect_id, prospect_username, repo_full_name,
            channel, template_used, message_subject, message_body,
            sent_at, outcome
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
    """, (
        prospect_id, prospect_username, repo_full_name,
        channel, template_used, message_subject, message_body,
        now
    ))

    # Update prospect status
    cursor.execute("""
        UPDATE prospects SET status = 'contacted', contacted_at = ?, last_updated = ?
        WHERE github_username = ?
    """, (now, now, prospect_username))

    conn.commit()
    log_id = cursor.lastrowid
    conn.close()

    return {"success": True, "log_id": log_id}


@app.put("/functory-scouting/outreach/{log_id}/response")
async def update_outreach_response(
    log_id: int,
    outcome: str = Query(..., enum=["positive", "negative", "no_response"]),
    response_content: Optional[str] = None,
    _: str = Depends(verify_token),
):
    """Update outreach with response."""
    conn = _get_functory_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Functory Scouting database not found")

    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()

    cursor.execute("""
        UPDATE outreach_logs
        SET outcome = ?, response_received = 1, response_at = ?, response_content = ?
        WHERE id = ?
    """, (outcome, now, response_content, log_id))

    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Outreach log not found")

    # If positive, update prospect status
    if outcome == "positive":
        cursor.execute("SELECT prospect_username FROM outreach_logs WHERE id = ?", (log_id,))
        row = cursor.fetchone()
        if row:
            cursor.execute("""
                UPDATE prospects SET status = 'responded', last_updated = ?
                WHERE github_username = ?
            """, (now, row[0]))

    conn.commit()
    conn.close()

    return {"success": True, "log_id": log_id, "outcome": outcome}


# =============================================================================
# DATA ANALYST SCOUT - Find Undervalued Data Analyst Repos
# =============================================================================

# Category configuration for Data Analyst Scout
DATA_ANALYST_CATEGORIES = {
    "visualization": {
        "name": "Data Visualization",
        "description": "Charts, graphs, and visual analytics",
        "color": "blue"
    },
    "analysis": {
        "name": "Data Analysis",
        "description": "EDA, statistical analysis, insights",
        "color": "green"
    },
    "dashboard": {
        "name": "Dashboards",
        "description": "Interactive dashboards and BI tools",
        "color": "purple"
    },
    "etl": {
        "name": "ETL & Pipelines",
        "description": "Data pipelines and ETL processes",
        "color": "orange"
    },
    "automation": {
        "name": "Automation",
        "description": "Excel, reports, and task automation",
        "color": "amber"
    },
    "notebooks": {
        "name": "Notebooks & Tutorials",
        "description": "Jupyter notebooks and analysis examples",
        "color": "indigo"
    },
}


def _get_data_analyst_db():
    """Get connection to Data Analyst Scout SQLite database."""
    import sqlite3
    db_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "data_analyst_scout", "data", "data_analyst_scout.db"
    )

    # Create directory if it doesn't exist
    db_dir = os.path.dirname(db_path)
    if not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)

    # Check if DB exists
    if not os.path.exists(db_path):
        return None

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


class DataAnalystRepoResponse(BaseModel):
    id: int
    full_name: str
    name: str
    owner: str
    description: Optional[str]
    url: str
    stars: int
    forks: int
    open_issues: int
    language: Optional[str]
    topics: List[str]
    category: Optional[str]
    subcategories: List[str]
    undervalued_score: float
    quality_score: float
    no_monetization_score: float
    potential_score: float
    total_score: float
    is_monetized: bool
    monetization_signals: List[str]
    data_tools: List[str]
    analysis_type: List[str]
    has_notebooks: bool
    notebook_count: int
    first_seen: Optional[str]
    last_updated: Optional[str]


class DataAnalystStatsResponse(BaseModel):
    total_repos: int
    average_score: float
    max_score: float
    high_score_repos: int
    not_monetized_repos: int
    undervalued_repos: int
    last_scan: Optional[str]


@app.get("/data-analyst-scout/stats", response_model=DataAnalystStatsResponse)
async def get_data_analyst_stats(
    _: str = Depends(verify_token),
):
    """Get Data Analyst Scout statistics."""
    conn = _get_data_analyst_db()
    if not conn:
        return DataAnalystStatsResponse(
            total_repos=0,
            average_score=0,
            max_score=0,
            high_score_repos=0,
            not_monetized_repos=0,
            undervalued_repos=0,
            last_scan=None
        )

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

    return DataAnalystStatsResponse(
        total_repos=total_repos,
        average_score=round(avg_score, 2),
        max_score=round(max_score, 2),
        high_score_repos=high_score_count,
        not_monetized_repos=not_monetized_count,
        undervalued_repos=undervalued_count,
        last_scan=last_scan
    )


@app.get("/data-analyst-scout/repos")
async def get_data_analyst_repos(
    category: Optional[str] = None,
    min_score: float = Query(0, ge=0, le=100),
    is_monetized: Optional[bool] = None,
    language: Optional[str] = None,
    search: Optional[str] = None,
    order_by: str = Query("total_score", regex="^(total_score|undervalued_score|quality_score|stars|first_seen|last_updated)$"),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    _: str = Depends(verify_token),
):
    """Get Data Analyst Scout repositories."""
    import json
    conn = _get_data_analyst_db()
    if not conn:
        return []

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


@app.get("/data-analyst-scout/repos/{full_name:path}")
async def get_data_analyst_repo(
    full_name: str,
    _: str = Depends(verify_token),
):
    """Get a specific Data Analyst repo by full name (owner/repo)."""
    import json
    conn = _get_data_analyst_db()
    if not conn:
        raise HTTPException(status_code=404, detail="Data Analyst Scout database not found")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM repos WHERE full_name = ?", (full_name,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Repo not found")

    repo = dict(row)
    for field in ["topics", "subcategories", "monetization_signals", "data_tools",
                  "analysis_type", "score_breakdown"]:
        try:
            repo[field] = json.loads(repo.get(field, "[]" if "score" not in field else "{}"))
        except:
            repo[field] = [] if "score" not in field else {}

    return repo


@app.get("/data-analyst-scout/categories")
async def get_data_analyst_categories(
    _: str = Depends(verify_token),
):
    """Get category definitions and statistics."""
    import json
    conn = _get_data_analyst_db()

    category_counts = {}
    if conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT category, COUNT(*) as count
            FROM repos
            WHERE category IS NOT NULL AND category != ''
            GROUP BY category
        """)
        rows = cursor.fetchall()
        conn.close()
        category_counts = {row["category"]: row["count"] for row in rows}

    result = []
    for cat_id, cat_config in DATA_ANALYST_CATEGORIES.items():
        result.append({
            "id": cat_id,
            "name": cat_config["name"],
            "description": cat_config["description"],
            "color": cat_config["color"],
            "count": category_counts.get(cat_id, 0)
        })

    result.sort(key=lambda x: x["count"], reverse=True)
    return result


@app.get("/data-analyst-scout/languages")
async def get_data_analyst_languages(
    _: str = Depends(verify_token),
):
    """Get unique languages from Data Analyst repos."""
    conn = _get_data_analyst_db()
    if not conn:
        return []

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


@app.get("/data-analyst-scout/data-tools")
async def get_data_analyst_tools(
    _: str = Depends(verify_token),
):
    """Get data tools statistics."""
    import json
    conn = _get_data_analyst_db()
    if not conn:
        return []

    cursor = conn.cursor()
    cursor.execute("SELECT data_tools FROM repos WHERE data_tools != '[]'")
    rows = cursor.fetchall()
    conn.close()

    tool_counts = {}
    for row in rows:
        try:
            tools = json.loads(row["data_tools"]) if row["data_tools"] else []
            for tool in tools:
                tool_counts[tool] = tool_counts.get(tool, 0) + 1
        except:
            continue

    sorted_tools = sorted(tool_counts.items(), key=lambda x: x[1], reverse=True)
    return [{"tool": tool, "count": count} for tool, count in sorted_tools]


@app.get("/data-analyst-scout/queries")
async def get_data_analyst_queries(
    _: str = Depends(verify_token),
):
    """Get available search queries."""
    try:
        import sys
        scout_path = os.path.join(
            os.path.dirname(__file__),
            "..", "..", "data_analyst_scout"
        )
        if scout_path not in sys.path:
            sys.path.insert(0, scout_path)

        from config import SEARCH_QUERIES
        return SEARCH_QUERIES
    except ImportError:
        return {}


@app.get("/data-analyst-scout/scan-logs")
async def get_data_analyst_scan_logs(
    limit: int = Query(20, le=100),
    _: str = Depends(verify_token),
):
    """Get recent scan logs."""
    conn = _get_data_analyst_db()
    if not conn:
        return []

    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM scan_logs
        ORDER BY scanned_at DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


@app.post("/data-analyst-scout/scan")
async def trigger_data_analyst_scan(
    query: Optional[str] = None,
    quick: bool = Query(False, description="Quick scan without deep analysis"),
    _: str = Depends(verify_token),
):
    """Trigger a Data Analyst Scout scan."""
    import subprocess
    import sys

    cli_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "data_analyst_scout", "cli.py"
    )

    if not os.path.exists(cli_path):
        raise HTTPException(status_code=404, detail="Data Analyst Scout CLI not found")

    cmd = [sys.executable, cli_path, "scan"]
    if query:
        cmd.append(query)
    if quick:
        cmd.append("--quick")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600  # 10 minutes max
        )

        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None,
            "query": query,
            "quick": quick
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Scan timed out after 10 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@app.post("/data-analyst-scout/scan/repo/{full_name:path}")
async def scan_data_analyst_repo(
    full_name: str,
    _: str = Depends(verify_token),
):
    """Scan a single repo."""
    import subprocess
    import sys

    cli_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "data_analyst_scout", "cli.py"
    )

    if not os.path.exists(cli_path):
        raise HTTPException(status_code=404, detail="Data Analyst Scout CLI not found")

    cmd = [sys.executable, cli_path, "repo", full_name]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )

        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None,
            "repo": full_name
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Scan timed out after 2 minutes"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
