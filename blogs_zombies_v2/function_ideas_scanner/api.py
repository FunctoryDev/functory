"""
FastAPI endpoints for Function Ideas Scanner
Public API to display discovered function opportunities
"""
import os
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from db import db, FunctionOpportunity
from github_scanner import scanner
from config import FUNCTION_CATEGORIES, PRIORITY_THRESHOLDS


# =============================================================================
# PYDANTIC MODELS
# =============================================================================

class SourceRepo(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    stars: Optional[int] = None
    description: Optional[str] = None


class SourceIssue(BaseModel):
    title: Optional[str] = None
    url: Optional[str] = None
    repo: Optional[str] = None
    reactions: Optional[int] = None


class SampleRequest(BaseModel):
    text: str
    username: Optional[str] = None
    date: Optional[str] = None
    url: Optional[str] = None


class OpportunityOut(BaseModel):
    id: int
    title: str
    slug: str
    description: Optional[str] = None
    category: str
    category_name: str
    demand_score: float
    priority_level: str
    priority_label: str
    priority_color: str
    github_stars_total: int
    github_issues_count: int
    api_request_mentions: int
    friction_mentions: int
    gpu_intensive: bool
    estimated_compute_type: Optional[str] = None
    typical_frameworks: List[str] = Field(default_factory=list)
    typical_use_cases: List[str] = Field(default_factory=list)
    source_repos: List[SourceRepo] = Field(default_factory=list)
    source_issues: List[SourceIssue] = Field(default_factory=list)
    sample_requests: List[SampleRequest] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    exists_on_functory: bool
    first_detected_at: Optional[str] = None
    last_updated_at: Optional[str] = None

    class Config:
        from_attributes = True


class OpportunityListOut(BaseModel):
    items: List[OpportunityOut]
    total: int
    offset: int
    limit: int
    has_more: bool


class CategorySummary(BaseModel):
    category: str
    name: str
    description: str
    count: int
    avg_score: float
    max_score: float
    total_stars: int
    gpu_intensive: bool


class StatsOut(BaseModel):
    total_opportunities: int
    hot_opportunities: int
    high_priority: int
    total_evidence: int
    total_github_stars: int
    last_scan: Optional[str] = None
    categories: List[CategorySummary]


class ScanResultOut(BaseModel):
    success: bool
    queries_executed: int
    items_found: int
    opportunities_created: int
    opportunities_updated: int
    duration_seconds: float
    errors: List[str]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def opportunity_to_out(opp: FunctionOpportunity) -> OpportunityOut:
    """Convert database model to Pydantic model."""
    cat_config = FUNCTION_CATEGORIES.get(opp.category, {})
    priority_config = PRIORITY_THRESHOLDS.get(opp.priority_level, PRIORITY_THRESHOLDS["low"])

    return OpportunityOut(
        id=opp.id,
        title=opp.title,
        slug=opp.slug,
        description=opp.description,
        category=opp.category,
        category_name=cat_config.get("name", opp.category.replace("_", " ").title()),
        demand_score=round(opp.demand_score, 1),
        priority_level=opp.priority_level,
        priority_label=priority_config.get("label", "Unknown"),
        priority_color=priority_config.get("color", "gray"),
        github_stars_total=opp.github_stars_total or 0,
        github_issues_count=opp.github_issues_count or 0,
        api_request_mentions=opp.api_request_mentions or 0,
        friction_mentions=opp.friction_mentions or 0,
        gpu_intensive=opp.gpu_intensive or False,
        estimated_compute_type=opp.estimated_compute_type,
        typical_frameworks=opp.typical_frameworks or [],
        typical_use_cases=opp.typical_use_cases or [],
        source_repos=[SourceRepo(**r) if isinstance(r, dict) else SourceRepo() for r in (opp.source_repos or [])[:10]],
        source_issues=[SourceIssue(**i) if isinstance(i, dict) else SourceIssue() for i in (opp.source_issues or [])[:10]],
        sample_requests=[
            SampleRequest(**r) if isinstance(r, dict) else SampleRequest(text=r)
            for r in (opp.sample_requests or [])[:10]
        ],
        keywords=opp.keywords or [],
        tags=opp.tags or [],
        exists_on_functory=opp.exists_on_functory or False,
        first_detected_at=opp.first_detected_at.isoformat() if opp.first_detected_at else None,
        last_updated_at=opp.last_updated_at.isoformat() if opp.last_updated_at else None,
    )


# =============================================================================
# FASTAPI APP
# =============================================================================

def create_app() -> FastAPI:
    """Create the FastAPI application."""
    app = FastAPI(
        title="Function Ideas Scanner API",
        description="API for discovering high-demand GPU/HPC function opportunities from GitHub",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # CORS
    cors_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://51.77.141.159,https://functory.dev"
    )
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
# PUBLIC ENDPOINTS
# =============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "function-ideas-scanner", "timestamp": datetime.utcnow().isoformat()}


@app.get("/stats", response_model=StatsOut)
async def get_stats():
    """Get overall statistics about discovered opportunities."""
    stats = db.get_stats()

    categories = []
    for cat_stat in stats.get("categories", []):
        cat_config = FUNCTION_CATEGORIES.get(cat_stat["category"], {})
        categories.append(CategorySummary(
            category=cat_stat["category"],
            name=cat_config.get("name", cat_stat["category"].replace("_", " ").title()),
            description=cat_config.get("description", ""),
            count=cat_stat["count"],
            avg_score=cat_stat["avg_score"],
            max_score=cat_stat["max_score"],
            total_stars=cat_stat["total_stars"],
            gpu_intensive=cat_config.get("gpu_intensive", True)
        ))

    return StatsOut(
        total_opportunities=stats["total_opportunities"],
        hot_opportunities=stats["hot_opportunities"],
        high_priority=stats["high_priority"],
        total_evidence=stats["total_evidence"],
        total_github_stars=stats["total_github_stars"],
        last_scan=stats["last_scan"],
        categories=categories
    )


@app.get("/opportunities", response_model=OpportunityListOut)
async def list_opportunities(
    category: Optional[str] = Query(None, description="Filter by category"),
    priority: Optional[str] = Query(None, description="Filter by priority level (hot, high, medium, low)"),
    min_score: Optional[float] = Query(None, description="Minimum demand score"),
    q: Optional[str] = Query(None, description="Search query"),
    sort: Optional[str] = Query("demand_score", description="Sort by: demand_score, stars, issues, recent"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    List function opportunities with filters.

    Returns the most demanded functions that could be built on Functory.
    """
    if q:
        opportunities = db.search_opportunities(q, limit=limit)
        total = len(opportunities)
    else:
        opportunities = db.get_opportunities(
            category=category,
            priority_level=priority,
            min_score=min_score,
            limit=limit,
            offset=offset,
            order_by=sort
        )
        # Get total count (simplified)
        all_opps = db.get_opportunities(category=category, priority_level=priority, min_score=min_score, limit=1000)
        total = len(all_opps)

    items = [opportunity_to_out(opp) for opp in opportunities]

    return OpportunityListOut(
        items=items,
        total=total,
        offset=offset,
        limit=limit,
        has_more=offset + limit < total
    )


@app.get("/opportunities/hot", response_model=List[OpportunityOut])
async def get_hot_opportunities():
    """Get all hot (very high demand) opportunities."""
    opportunities = db.get_hot_opportunities()
    return [opportunity_to_out(opp) for opp in opportunities]


@app.get("/opportunities/top", response_model=List[OpportunityOut])
async def get_top_opportunities(limit: int = Query(10, ge=1, le=50)):
    """Get top opportunities by demand score."""
    opportunities = db.get_top_opportunities(limit=limit)
    return [opportunity_to_out(opp) for opp in opportunities]


@app.get("/opportunities/{slug}", response_model=OpportunityOut)
async def get_opportunity(slug: str):
    """Get details of a specific opportunity."""
    opp = db.get_opportunity_by_slug(slug)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return opportunity_to_out(opp)


@app.get("/categories")
async def list_categories():
    """List all function categories with their configuration."""
    categories = []
    for key, config in FUNCTION_CATEGORIES.items():
        categories.append({
            "key": key,
            "name": config["name"],
            "description": config["description"],
            "keywords": config["keywords"][:10],
            "gpu_intensive": config["gpu_intensive"],
            "priority": config["priority"]
        })
    return sorted(categories, key=lambda x: -x["priority"])


# =============================================================================
# ADMIN ENDPOINTS (Protected in production)
# =============================================================================

@app.post("/scan", response_model=ScanResultOut)
async def trigger_scan(
    background_tasks: BackgroundTasks,
    category: Optional[str] = Query(None, description="Scan specific category only")
):
    """
    Trigger a new GitHub scan for function opportunities.
    Runs in background and returns immediately.
    """
    # In production, add authentication here

    def run_scan():
        try:
            if category:
                scanner.scan_category(category)
            else:
                scanner.scan_for_demand()
        except Exception as e:
            print(f"Scan error: {e}")

    background_tasks.add_task(run_scan)

    return ScanResultOut(
        success=True,
        queries_executed=0,
        items_found=0,
        opportunities_created=0,
        opportunities_updated=0,
        duration_seconds=0,
        errors=["Scan started in background"]
    )


@app.post("/scan/sync", response_model=ScanResultOut)
async def trigger_scan_sync(category: Optional[str] = Query(None)):
    """
    Trigger a synchronous GitHub scan (waits for completion).
    Use for testing or small scans.
    """
    try:
        if category:
            result = scanner.scan_category(category)
        else:
            result = scanner.scan_for_demand()

        return ScanResultOut(
            success=len(result.get("errors", [])) == 0,
            queries_executed=result.get("queries_executed", 0),
            items_found=result.get("items_found", 0),
            opportunities_created=result.get("opportunities_created", 0),
            opportunities_updated=result.get("opportunities_updated", 0),
            duration_seconds=result.get("duration_seconds", 0),
            errors=result.get("errors", [])
        )
    except Exception as e:
        return ScanResultOut(
            success=False,
            queries_executed=0,
            items_found=0,
            opportunities_created=0,
            opportunities_updated=0,
            duration_seconds=0,
            errors=[str(e)]
        )


@app.post("/opportunities/{slug}/deep-scan", response_model=OpportunityOut)
async def deep_scan_opportunity(slug: str):
    """
    Trigger a deep scan for a specific opportunity.
    Gathers more evidence from GitHub.
    """
    opp = scanner.deep_scan_opportunity(slug)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return opportunity_to_out(opp)


# =============================================================================
# RUN SERVER
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8766"))
    uvicorn.run(app, host="0.0.0.0", port=port)
