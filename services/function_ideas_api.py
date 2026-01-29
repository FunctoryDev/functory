# services/function_ideas_api.py
from __future__ import annotations
from typing import Optional, List, Dict, Any

from typing import Set

from fastapi import APIRouter, Depends, HTTPException, Query, Body, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, delete as sa_delete, case
from sqlalchemy.exc import IntegrityError

from core import (
    get_session, utcnow,
    dep_jwt_user, dep_optional_jwt_user,
    User, UserProfile, Function,  # pour vérifier les fonctions candidates + handles
    FunctionIdea, FunctionIdeaUpvote, FunctionIdeaCandidate, FunctionIdeaComment,
)

router = APIRouter(prefix="/v0/ideas", tags=["ideas"])


# ============================ Schemas (Pydantic) ==============================

from pydantic import BaseModel, Field

class IdeaCreateIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=3, max_length=8000)
    tags: Optional[List[str]] = Field(default_factory=list)

class IdeaOut(BaseModel):
    id: str
    tenant_id: str
    creator_user_id: str
    title: str
    description: str
    tags: List[str]
    status: str
    accepted_candidate_id: Optional[str] = None
    accepted_at: Optional[str] = None
    solved_by_user_id: Optional[str] = None
    upvotes_count: int
    comments_count: int
    candidates_count: int
    created_at: str
    updated_at: str
    last_activity_at: str
    has_upvoted: bool = False
    creator_username: Optional[str] = None
    creator_display_name: Optional[str] = None

class FeedOut(BaseModel):
    items: List[IdeaOut]
    total: int
    offset: int
    limit: int
    has_more: bool
    next_offset: Optional[int]

class UpvoteOut(BaseModel):
    idea_id: str
    upvotes_count: int
    has_upvoted: bool

class CandidateCreateIn(BaseModel):
    function_id: str
    note: Optional[str] = Field(default=None, max_length=600)

class CandidateOut(BaseModel):
    id: str
    idea_id: str
    function_id: str
    proposed_by_user_id: str
    status: str  # suggested | rejected | accepted
    note: Optional[str] = None
    decided_by_user_id: Optional[str] = None
    decided_at: Optional[str] = None
    reject_reason: Optional[str] = None
    created_at: str

class CommentCreateIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=6000)
    parent_id: Optional[str] = None

class CommentOut(BaseModel):
    id: str
    idea_id: str
    author_user_id: Optional[str]
    body: str
    status: str  # active|hidden|deleted
    parent_id: Optional[str]
    created_at: str
    edited_at: Optional[str]
    deleted_at: Optional[str]
    author_username: Optional[str] = None
    author_display_name: Optional[str] = None


# ============================ Helpers internes ================================

async def _resolve_tenant_id(tenant_id: Optional[str], current: Optional[User]) -> str:
    if tenant_id:
        return tenant_id
    if current:
        return current.tenant_id
    raise HTTPException(400, "tenant_id requis pour un accès non authentifié.")

def _norm_tags(xs: Optional[List[str]]) -> List[str]:
    if not xs: return []
    out: List[str] = []
    for t in xs:
        if not isinstance(t, str): continue
        s = t.strip().lower()
        if s and s not in out:
            out.append(s)
    return out[:20]

def _idea_to_out(
    i: FunctionIdea,
    *,
    has_upvoted: bool = False,
    creator_username: Optional[str] = None,
    creator_display_name: Optional[str] = None,
) -> IdeaOut:
    return IdeaOut(
        id=i.id, tenant_id=i.tenant_id, creator_user_id=i.creator_user_id,
        title=i.title, description=i.description, tags=list(i.tags or []),
        status=i.status,
        accepted_candidate_id=i.accepted_candidate_id,
        accepted_at=i.accepted_at.isoformat() if i.accepted_at else None,
        solved_by_user_id=i.solved_by_user_id,
        upvotes_count=int(i.upvotes_count or 0),
        comments_count=int(i.comments_count or 0),
        candidates_count=int(i.candidates_count or 0),
        created_at=i.created_at.isoformat(),
        updated_at=i.updated_at.isoformat(),
        last_activity_at=i.last_activity_at.isoformat(),
        has_upvoted=bool(has_upvoted),
        creator_username=creator_username,
        creator_display_name=creator_display_name,
    )

def _candidate_to_out(c: FunctionIdeaCandidate) -> CandidateOut:
    return CandidateOut(
        id=c.id, idea_id=c.idea_id, function_id=c.function_id,
        proposed_by_user_id=c.proposed_by_user_id,
        status=c.status, note=c.note,
        decided_by_user_id=c.decided_by_user_id,
        decided_at=c.decided_at.isoformat() if c.decided_at else None,
        reject_reason=c.reject_reason,
        created_at=c.created_at.isoformat(),
    )

def _comment_to_out(
    cm: FunctionIdeaComment,
    *,
    author_username: Optional[str] = None,
    author_display_name: Optional[str] = None,
) -> CommentOut:
    return CommentOut(
        id=cm.id, idea_id=cm.idea_id, author_user_id=cm.author_user_id,
        body=cm.body, status=cm.status, parent_id=cm.parent_id,
        created_at=cm.created_at.isoformat(),
        edited_at=cm.edited_at.isoformat() if cm.edited_at else None,
        deleted_at=cm.deleted_at.isoformat() if cm.deleted_at else None,
        author_username=author_username,
        author_display_name=author_display_name,
    )

async def _handles_for(session: AsyncSession, user_ids: list[str]) -> dict[str, dict[str, Optional[str]]]:
    """
    Retourne un dict {user_id: {"username": str|None, "display_name": str|None}}
    """
    ids = [u for u in set(user_ids) if u]
    if not ids:
        return {}
    # Users → username
    u_rows = (await session.execute(
        select(User.id, User.username).where(User.id.in_(ids))
    )).all()
    # Profiles → display_name
    p_rows = (await session.execute(
        select(UserProfile.user_id, UserProfile.display_name).where(UserProfile.user_id.in_(ids))
    )).all()
    uname = {uid: uname for (uid, uname) in u_rows}
    dname = {uid: d for (uid, d) in p_rows}
    out: dict[str, dict[str, Optional[str]]] = {}
    for uid in ids:
        out[uid] = {"username": uname.get(uid), "display_name": dname.get(uid)}
    return out

async def _load_idea_checked(session: AsyncSession, idea_id: str, tenant_id: str) -> FunctionIdea:
    # Public: on n'impose plus le matching de tenant.
    i = await session.get(FunctionIdea, idea_id)
    if not i:
        raise HTTPException(404, "Idée introuvable")
    return i

async def _recompute_counts(session: AsyncSession, idea_id: str):
    # upvotes
    up = await session.scalar(
        select(func.count()).select_from(FunctionIdeaUpvote).where(FunctionIdeaUpvote.idea_id == idea_id)
    ) or 0
    # active comments uniquement
    com = await session.scalar(
        select(func.count()).select_from(FunctionIdeaComment).where(
            FunctionIdeaComment.idea_id == idea_id,
            FunctionIdeaComment.status == "active"
        )
    ) or 0
    # tous les candidats (peu importe le statut)
    cand = await session.scalar(
        select(func.count()).select_from(FunctionIdeaCandidate).where(FunctionIdeaCandidate.idea_id == idea_id)
    ) or 0

    i = await session.get(FunctionIdea, idea_id)
    if i:
        i.upvotes_count = int(up)
        i.comments_count = int(com)
        i.candidates_count = int(cand)
        await session.flush()


# ============================ Feed & lecture ==================================



@router.get("", response_model=FeedOut)
async def list_ideas(
    status: Optional[str] = Query(None, pattern="^(unsolved|solved)$"),
    q: Optional[str] = Query(None, description="Recherche plein texte (title/description)"),
    sort: Optional[str] = Query("active", pattern="^(active|new|top)$"),
    tenant_id: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    conds = []
    if status:
        conds.append(FunctionIdea.status == status)
    if q:
        like = f"%{q.strip()}%"
        conds.append(or_(FunctionIdea.title.ilike(like), FunctionIdea.description.ilike(like)))

    base = select(FunctionIdea).where(and_(*conds))
    if sort == "new":
        base = base.order_by(FunctionIdea.created_at.desc())
    elif sort == "top":
        base = base.order_by(FunctionIdea.upvotes_count.desc(), FunctionIdea.last_activity_at.desc())
    else:  # active (par défaut)
        base = base.order_by(FunctionIdea.last_activity_at.desc())

    total = await session.scalar(
        select(func.count()).select_from(select(FunctionIdea.id).where(and_(*conds)).subquery())
    ) or 0

    rows = (await session.execute(base.limit(limit).offset(offset))).scalars().all()

    # === NEW: marquer les idées upvotées par l'utilisateur courant (bulk, sans N+1) ===
    upvoted_ids: Set[str] = set()
    if current and rows:
        ids = [i.id for i in rows]
        res = await session.execute(
            select(FunctionIdeaUpvote.idea_id)
            .where(FunctionIdeaUpvote.user_id == current.id, FunctionIdeaUpvote.idea_id.in_(ids))
        )
        upvoted_ids = set(res.scalars().all())

    # NEW: handles créateurs (bulk)
    creator_ids = [i.creator_user_id for i in rows]
    handles = await _handles_for(session, creator_ids)

    items = [
        _idea_to_out(
            i,
            has_upvoted=(i.id in upvoted_ids),
            creator_username=handles.get(i.creator_user_id, {}).get("username"),
            creator_display_name=handles.get(i.creator_user_id, {}).get("display_name"),
        )
        for i in rows
    ]
    has_more = offset + limit < total
    return FeedOut(items=items, total=int(total), offset=offset, limit=limit, has_more=has_more,
                   next_offset=(offset + limit) if has_more else None)


@router.get("/{idea_id}", response_model=IdeaOut)
async def get_idea(
    idea_id: str,
    tenant_id: Optional[str] = Query(None),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    has = False
    if current:
        has = bool(await session.get(FunctionIdeaUpvote, {"idea_id": idea_id, "user_id": current.id}))
    h = await _handles_for(session, [i.creator_user_id])
    hh = h.get(i.creator_user_id, {}) if h else {}
    return _idea_to_out(
        i,
        has_upvoted=has,
        creator_username=hh.get("username"),
        creator_display_name=hh.get("display_name"),
    )


# ============================ Création / Upvotes ==============================

@router.post("", response_model=IdeaOut)
async def create_idea(
    payload: IdeaCreateIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    title = payload.title.strip()
    desc = payload.description.strip()
    tags = _norm_tags(payload.tags)

    i = FunctionIdea(
        tenant_id=current.tenant_id,
        creator_user_id=current.id,
        title=title,
        description=desc,
        tags=tags,
        status="unsolved",
        upvotes_count=0,
        comments_count=0,
        candidates_count=0,
        created_at=utcnow(),
        updated_at=utcnow(),
        last_activity_at=utcnow(),
    )
    session.add(i)
    await session.flush()
    # Option: auto-upvote du créateur ? (ici: non)
    await session.commit()
    return _idea_to_out(i)


@router.post("/{idea_id}/upvote", response_model=UpvoteOut)
async def upvote_idea(
    idea_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    # insert if not exists
    uv = FunctionIdeaUpvote(idea_id=idea_id, user_id=current.id, tenant_id=current.tenant_id)
    session.add(uv)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        # déjà upvoté -> on ne double pas
    # Recompute + (facultatif) ne pas “bump” l’activité sur upvote
    await _recompute_counts(session, idea_id)
    await session.commit()

    # has_upvoted?
    has = await session.get(FunctionIdeaUpvote, {"idea_id": idea_id, "user_id": current.id})
    count = (await session.scalar(
        select(func.count()).select_from(FunctionIdeaUpvote).where(FunctionIdeaUpvote.idea_id == idea_id)
    )) or 0
    return UpvoteOut(idea_id=idea_id, upvotes_count=int(count), has_upvoted=bool(has))


@router.delete("/{idea_id}/upvote", response_model=UpvoteOut)
async def unvote_idea(
    idea_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    row = await session.get(FunctionIdeaUpvote, {"idea_id": idea_id, "user_id": current.id})
    if row:
        await session.delete(row)
        await session.flush()
    await _recompute_counts(session, idea_id)
    await session.commit()

    has = await session.get(FunctionIdeaUpvote, {"idea_id": idea_id, "user_id": current.id})
    count = (await session.scalar(
        select(func.count()).select_from(FunctionIdeaUpvote).where(FunctionIdeaUpvote.idea_id == idea_id)
    )) or 0
    return UpvoteOut(idea_id=idea_id, upvotes_count=int(count), has_upvoted=bool(has))


# ============================ Candidats (fonctions) ===========================

from pydantic import BaseModel, Field
from typing import Optional, List

# --- AJOUTER ces modèles Pydantic ---------------------------
class FunctionMiniOut(BaseModel):
    id: str
    name: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    icon_url: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    rating_avg_all: float = 0.0
    rating_count_all: int = 0

class CandidateWithFunctionOut(CandidateOut):
    function: FunctionMiniOut
# ------------------------------------------------------------

def _function_to_mini(f: Function) -> FunctionMiniOut:
    # Tolérant aux schémas manquants/renommés
    def arr(x):
      return list(x) if isinstance(x, (list, tuple, set)) else (list(x) if x else [])

    return FunctionMiniOut(
        id=getattr(f, "id", None),
        name=(getattr(f, "name", None)
              or getattr(f, "title", None)
              or getattr(f, "display_name", None)
              or getattr(f, "slug", None)),
        slug=getattr(f, "slug", None),
        description=(getattr(f, "description", None)
                     or getattr(f, "summary", None)
                     or ""),
        icon_url=(getattr(f, "icon_url", None)
                  or getattr(f, "icon", None)),
        keywords=(arr(getattr(f, "keywords", None))
                  or arr(getattr(f, "tags", None))),
        rating_avg_all=float(getattr(f, "rating_avg_all", 0) or 0),
        rating_count_all=int(getattr(f, "rating_count_all", 0) or 0),
    )

# ⬇️ Remplace la signature/response_model + corps de list_candidates :
@router.get("/{idea_id}/candidates", response_model=List[CandidateWithFunctionOut])
async def list_candidates(
    idea_id: str,
    tenant_id: Optional[str] = Query(None),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    await _load_idea_checked(session, idea_id, None)

    status_order = case(
        (FunctionIdeaCandidate.status == "accepted", 0),
        (FunctionIdeaCandidate.status == "suggested", 1),
        (FunctionIdeaCandidate.status == "rejected", 2),
        else_=3,
    )
    q = (
        select(FunctionIdeaCandidate)
        .where(FunctionIdeaCandidate.idea_id == idea_id)
        .order_by(status_order, FunctionIdeaCandidate.created_at.desc())
    )
    rows = (await session.execute(q)).scalars().all()

    # Fetch des fonctions en 1 requête
    fids = [c.function_id for c in rows if c.function_id]
    if fids:
        frows = (await session.execute(
            select(Function).where(Function.id.in_(fids))
        )).scalars().all()
        fmap = {getattr(f, "id"): f for f in frows}
    else:
        fmap = {}

    out = []
    for c in rows:
        f = fmap.get(c.function_id)
        mini = _function_to_mini(f) if f else FunctionMiniOut(
            id=c.function_id, name=c.function_id, keywords=[]
        )
        out.append(CandidateWithFunctionOut(
            id=c.id, idea_id=c.idea_id, function_id=c.function_id,
            proposed_by_user_id=c.proposed_by_user_id,
            status=c.status, note=c.note,
            decided_by_user_id=c.decided_by_user_id,
            decided_at=c.decided_at.isoformat() if c.decided_at else None,
            reject_reason=c.reject_reason,
            created_at=c.created_at.isoformat(),
            function=mini,
        ))
    return out


@router.post("/{idea_id}/candidates", response_model=CandidateOut)
async def propose_candidate(
    idea_id: str,
    payload: CandidateCreateIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    if i.status == "solved":
        raise HTTPException(409, "Idée déjà résolue")

    # Vérifie la fonction (même tenant)
    fn = await session.get(Function, payload.function_id)
    if not fn or fn.tenant_id != current.tenant_id:
        raise HTTPException(404, "Fonction introuvable dans ce tenant")

    c = FunctionIdeaCandidate(
        tenant_id=current.tenant_id,
        idea_id=idea_id,
        function_id=payload.function_id,
        proposed_by_user_id=current.id,
        status="suggested",
        note=(payload.note or None),
        created_at=utcnow(),
    )
    session.add(c)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Cette fonction a déjà été proposée pour cette idée.")

    # Bump activité + compteur
    i.last_activity_at = utcnow()
    await _recompute_counts(session, idea_id)
    await session.commit()
    return _candidate_to_out(c)


@router.post("/{idea_id}/candidates/{candidate_id}/accept", response_model=IdeaOut)
async def accept_candidate(
    idea_id: str, candidate_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    if i.creator_user_id != current.id:
        raise HTTPException(403, "Seul le créateur de l’idée peut accepter une proposition.")
    if i.status == "solved":
        raise HTTPException(409, "Idée déjà résolue")

    c = await session.get(FunctionIdeaCandidate, candidate_id)
    if not c or c.idea_id != idea_id:
        raise HTTPException(404, "Proposition introuvable")
    if c.status == "rejected":
        raise HTTPException(409, "Cette proposition a été refusée.")
    # Accepte la candidate, met l’idée en solved
    c.status = "accepted"
    c.decided_by_user_id = current.id
    c.decided_at = utcnow()

    i.status = "solved"
    i.accepted_candidate_id = c.id
    i.accepted_at = utcnow()
    i.solved_by_user_id = current.id
    i.updated_at = utcnow()
    i.last_activity_at = utcnow()
    await _recompute_counts(session, idea_id)
    await session.commit()
    return _idea_to_out(i)


@router.post("/{idea_id}/candidates/{candidate_id}/reject", response_model=CandidateOut)
async def reject_candidate(
    idea_id: str, candidate_id: str,
    reason: Optional[str] = Body(default=None, embed=True),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    i = await _load_idea_checked(session, idea_id, None)
    if i.creator_user_id != current.id:
        raise HTTPException(403, "Seul le créateur de l’idée peut refuser une proposition.")
    if i.status == "solved":
        raise HTTPException(409, "Idée déjà résolue")

    c = await session.get(FunctionIdeaCandidate, candidate_id)
    if not c or c.idea_id != idea_id:
        raise HTTPException(404, "Proposition introuvable")

    c.status = "rejected"
    c.decided_by_user_id = current.id
    c.decided_at = utcnow()
    c.reject_reason = (reason or None)
    # On ne change pas le statut de l’idée; on bump l’activité
    i.last_activity_at = utcnow()
    await _recompute_counts(session, idea_id)
    await session.commit()
    return _candidate_to_out(c)


# ============================ Commentaires ====================================

@router.get("/{idea_id}/comments", response_model=List[CommentOut])
async def list_comments(
    idea_id: str,
    tenant_id: Optional[str] = Query(None),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    await _load_idea_checked(session, idea_id, None)

    # Ne renvoyer que les commentaires actifs
    q = (
        select(FunctionIdeaComment)
        .where(
            FunctionIdeaComment.idea_id == idea_id,
            FunctionIdeaComment.status == "active",
        )
        .order_by(FunctionIdeaComment.created_at.asc())
    )
    rows = (await session.execute(q)).scalars().all()
    # NEW: handles auteurs (bulk)
    author_ids = [cm.author_user_id for cm in rows if cm.author_user_id]
    handles = await _handles_for(session, author_ids)
    return [
        _comment_to_out(
            cm,
            author_username=handles.get(cm.author_user_id, {}).get("username") if cm.author_user_id else None,
            author_display_name=handles.get(cm.author_user_id, {}).get("display_name") if cm.author_user_id else None,
        )
        for cm in rows
    ]


@router.post("/{idea_id}/comments", response_model=CommentOut)
async def add_comment(
    idea_id: str,
    payload: CommentCreateIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    # Public
    i = await _load_idea_checked(session, idea_id, None)

    # Règle: 1 seul commentaire "actif" par (idea_id, user_id)
    existing = await session.scalar(
        select(func.count()).select_from(FunctionIdeaComment).where(
            FunctionIdeaComment.idea_id == idea_id,
            FunctionIdeaComment.author_user_id == current.id,
            FunctionIdeaComment.status == "active",
        )
    )
    if int(existing or 0) > 0:
        # Important: message explicite + conflit
        raise HTTPException(409, "Vous avez déjà commenté cette idée (un seul commentaire par compte).")

    if payload.parent_id:
        parent = await session.get(FunctionIdeaComment, payload.parent_id)
        if not parent or parent.idea_id != idea_id:
            raise HTTPException(400, "parent_id invalide pour cette idée.")

    cm = FunctionIdeaComment(
        tenant_id=current.tenant_id,
        idea_id=idea_id,
        author_user_id=current.id,
        body=payload.body.strip(),
        parent_id=payload.parent_id or None,
        status="active",
        created_at=utcnow(),
    )
    session.add(cm)
    # Bump activité et recompute
    i.last_activity_at = utcnow()
    await session.flush()
    await _recompute_counts(session, idea_id)
    await session.commit()
    return _comment_to_out(cm)

# ============================ Suppression d'une idée ==========================

@router.delete("/{idea_id}", status_code=204)
async def delete_idea(
    idea_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Supprime définitivement l'idée + ses dépendances (upvotes, commentaires, candidats).
    Autorisé pour: créateur de l'idée, admin, modérateur.
    """
    # Vérifie l'idée et le tenant
    i = await _load_idea_checked(session, idea_id, None)

    # Permissions
    if not (i.creator_user_id == current.id or current.is_admin or current.is_moderator):
        raise HTTPException(403, "Suppression non autorisée")

    # Supprimer d'abord les dépendances (si pas de cascade DB)
    await session.execute(sa_delete(FunctionIdeaUpvote).where(FunctionIdeaUpvote.idea_id == idea_id))
    await session.execute(sa_delete(FunctionIdeaComment).where(FunctionIdeaComment.idea_id == idea_id))
    await session.execute(sa_delete(FunctionIdeaCandidate).where(FunctionIdeaCandidate.idea_id == idea_id))

    # Puis l'idée elle-même
    await session.delete(i)
    await session.commit()

    # 204 No Content (le front ne lit pas de payload)
    return Response(status_code=204)


@router.delete("/comments/{comment_id}", status_code=204)
async def delete_comment(
    comment_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    cm = await session.get(FunctionIdeaComment, comment_id)
    if not cm:
        raise HTTPException(404, "Commentaire introuvable")

    # Autorisations : auteur OU modérateur/admin
    if not (cm.author_user_id == current.id or current.is_admin or current.is_moderator):
        raise HTTPException(403, "Suppression non autorisée")

    # Hard delete
    idea_id = cm.idea_id
    await session.delete(cm)
    await session.flush()
    await _recompute_counts(session, idea_id)  # ne compte que 'active'
    await session.commit()
    return Response(status_code=204)
