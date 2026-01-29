# services/admin/activation.py
from __future__ import annotations
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, utcnow, User, ApiKey, Run, Function
from .utils import since

router = APIRouter()


def _median(values: List[float]) -> float | None:
    if not values:
        return None
    vs = sorted(values)
    n = len(vs)
    mid = n // 2
    if n % 2 == 1:
        return float(vs[mid])
    return float((vs[mid - 1] + vs[mid]) / 2.0)


@router.get("/activation")
async def activation_dashboard(
    signup_window_days: int = Query(
        60,
        ge=1,
        le=365,
        description="Fenêtre d'analyse des nouveaux users (jours depuis le signup).",
    ),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Dashboard Activation & Onboarding.

    - % des nouveaux users (signup dans la fenêtre) qui:
        * créent ≥1 API key dans les 7j suivant le signup
        * font ≥1 run dans les 7j
        * créent ≥1 fonction dans les 30j
    - Temps médian signup → première clé / run / fonction
    - Histogramme des first runs par jour
    - 10 derniers users 'activés' (avec first_run_at non nul)
    """
    now = utcnow()
    signup_start, _ = since(signup_window_days)

    # 1) Cohorte des nouveaux users
    users_rows: List[Tuple[str, str, Any]] = (
        await session.execute(
            select(User.id, User.email, User.created_at).where(
                User.created_at >= signup_start
            )
        )
    ).all()

    cohort: List[Tuple[str, str, Any]] = [
        (uid, email, created_at)
        for (uid, email, created_at) in users_rows
        if created_at is not None
    ]
    new_users_count = len(cohort)

    if not cohort:
        # Rien à analyser → renvoie tout à zéro
        return {
            "signup_window_days": signup_window_days,
            "cohort": {
                "from": signup_start.isoformat(),
                "to": now.isoformat(),
                "new_users": 0,
                "with_api_key_7d": 0,
                "with_run_7d": 0,
                "with_function_30d": 0,
                "rates": {
                    "api_key_7d": 0.0,
                    "run_7d": 0.0,
                    "function_30d": 0.0,
                },
            },
            "median_times_sec": {
                "signup_to_first_api_key": None,
                "signup_to_first_run": None,
                "signup_to_first_function": None,
            },
            "first_run_histogram": [],
            "recently_activated_users": [],
        }

    user_ids = [uid for (uid, _email, _ca) in cohort]

    # 2) First API key par user
    key_rows = (
        await session.execute(
            select(ApiKey.user_id, func.min(ApiKey.created_at))
            .where(ApiKey.user_id.in_(user_ids))
            .group_by(ApiKey.user_id)
        )
    ).all()
    first_key_by_user: Dict[str, Any] = {
        uid: first_at for (uid, first_at) in key_rows if first_at is not None
    }

    # 3) First run (submitted_at) par user
    run_rows = (
        await session.execute(
            select(Run.user_id, func.min(Run.submitted_at))
            .where(Run.user_id.in_(user_ids))
            .group_by(Run.user_id)
        )
    ).all()
    first_run_by_user: Dict[str, Any] = {
        uid: first_at for (uid, first_at) in run_rows if first_at is not None
    }

    # 4) First function (created_at) par user
    fn_rows = (
        await session.execute(
            select(Function.created_by, func.min(Function.created_at))
            .where(Function.created_by.in_(user_ids))
            .group_by(Function.created_by)
        )
    ).all()
    first_fn_by_user: Dict[str, Any] = {
        uid: first_at for (uid, first_at) in fn_rows if first_at is not None
    }

    # 5) Comptes & temps (delays)
    api_key_7d = 0
    run_7d = 0
    fn_30d = 0

    delays_key_sec: List[float] = []
    delays_run_sec: List[float] = []
    delays_fn_sec: List[float] = []

    hist_map: Dict[str, int] = {}  # date ISO → nb users (first run ce jour-là)

    SEVEN_D = 7 * 24 * 3600
    THIRTY_D = 30 * 24 * 3600

    for uid, _email, created_at in cohort:
        ca = created_at

        # First API key
        fk = first_key_by_user.get(uid)
        if fk:
            delta = (fk - ca).total_seconds()
            if delta >= 0:
                delays_key_sec.append(delta)
                if delta <= SEVEN_D:
                    api_key_7d += 1

        # First run
        fr = first_run_by_user.get(uid)
        if fr:
            delta = (fr - ca).total_seconds()
            if delta >= 0:
                delays_run_sec.append(delta)
                if delta <= SEVEN_D:
                    run_7d += 1
            # Histogramme par jour (pour tous les users qui ont eu un first run)
            day_str = fr.date().isoformat()
            hist_map[day_str] = hist_map.get(day_str, 0) + 1

        # First fonction
        ff = first_fn_by_user.get(uid)
        if ff:
            delta = (ff - ca).total_seconds()
            if delta >= 0:
                delays_fn_sec.append(delta)
                if delta <= THIRTY_D:
                    fn_30d += 1

    def _rate(count: int) -> float:
        if new_users_count <= 0:
            return 0.0
        return float(count) / float(new_users_count)

    hist_rows = [
        {"date": d, "users": c}
        for (d, c) in sorted(hist_map.items(), key=lambda x: x[0])
    ]

    # 6) 10 derniers users 'activés' (avec first_run_at)
    activated: List[Dict[str, Any]] = []
    for uid, email, created_at in cohort:
        fr = first_run_by_user.get(uid)
        if not fr:
            continue
        fk = first_key_by_user.get(uid)
        ff = first_fn_by_user.get(uid)
        activated.append(
            {
                "user_id": uid,
                "email": email,
                "signup_at": created_at.isoformat() if created_at else None,
                "first_api_key_at": fk.isoformat() if fk else None,
                "first_run_at": fr.isoformat(),
                "first_function_at": ff.isoformat() if ff else None,
            }
        )
    activated_sorted = sorted(
        activated,
        key=lambda r: r["first_run_at"] or "",
        reverse=True,
    )[:10]

    return {
        "signup_window_days": signup_window_days,
        "cohort": {
            "from": signup_start.isoformat(),
            "to": now.isoformat(),
            "new_users": new_users_count,
            "with_api_key_7d": api_key_7d,
            "with_run_7d": run_7d,
            "with_function_30d": fn_30d,
            "rates": {
                "api_key_7d": _rate(api_key_7d),
                "run_7d": _rate(run_7d),
                "function_30d": _rate(fn_30d),
            },
        },
        "median_times_sec": {
            "signup_to_first_api_key": _median(delays_key_sec),
            "signup_to_first_run": _median(delays_run_sec),
            "signup_to_first_function": _median(delays_fn_sec),
        },
        "first_run_histogram": hist_rows,
        "recently_activated_users": activated_sorted,
    }
