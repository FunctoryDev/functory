# apis/modal_executor.py
from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import threading
import math
import zipfile
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import modal
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core import (
    ApiKey,
    Run,
    SessionLocal,
    ComputeTier,
    Function,
    FunctionMonetization,
    utcnow,
    seconds_between,
    charge_run_tokens_if_needed,
    tokens_cost_for_seconds,
    settle_monetization_for_run,
    emit_event,
)

# ⚠️ On réutilise la logique business de gateway_api (runs, files, logs, filtres),
# mais on NE réutilise PAS l'ancien pont HTTP Modal. Ici on parle DIRECTEMENT
# au SDK Modal avec Function.from_name(...).remote_gen(), comme dans ton script de test.

from apis.gateway_api import (
    _ingest_files_from_result,
    _rewrite_output_urls_for_client,
    _mark_started,
    _RunLogRecorder,
    STREAM_ASYNC_LOGS_ENABLED,
    STREAM_YIELD_EVERY_BYTES,
    STREAM_FILTER_ENABLED,
    _filter_text_async,
)

# Helpers Modal existants (env / tokens / résolution SK_API_BASE, etc.)
from apis.modal_bridge import (
    _ensure_modal_tokens,
    _container_visible_base,
)

# Helpers S3 pour upload des fichiers retournés
from apis.gateway.helpers.s3 import s3_client_internal, put_bytes_to_s3

# ---------------------------------------------------------------------------
# Helper: upload _sk_file vers S3 et transformer en descripteur s3file
# ---------------------------------------------------------------------------

async def _upload_sk_files_to_s3(
    payload: Any,
    *,
    tenant_id: str,
    user_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Any:
    """
    Parcourt récursivement payload et:
    - Détecte les {"_sk_file": {...}} avec content_b64
    - Upload le contenu vers S3 (bucket tmp)
    - Remplace par un descripteur {"bucket": "tmp", "key": "...", "_type": "s3file", ...}

    Ceci permet ensuite à rewrite_output_urls_for_client d'ajouter le presigned_url.
    """
    import hashlib
    import uuid
    from datetime import datetime

    s3 = None
    loop = asyncio.get_running_loop()

    def _get_s3():
        nonlocal s3
        if s3 is None:
            s3 = s3_client_internal()
        return s3

    async def _upload_one(skf: dict) -> dict:
        """Upload un fichier _sk_file et retourne le descripteur S3."""
        name = skf.get("name") or "file.bin"
        data_b64 = skf.get("content_b64") or ""
        sha = skf.get("sha256")
        ctype = skf.get("content_type") or "application/octet-stream"

        # Decode le contenu base64
        try:
            raw = base64.b64decode(data_b64.encode("ascii")) if data_b64 else b""
        except Exception:
            raw = b""

        size = len(raw)

        # Générer la clé S3
        now = datetime.utcnow()
        year = now.strftime("%Y")
        month = now.strftime("%m")
        tenant = (tenant_id or "unknown-tenant").strip()
        usr = (user_id or "unknown-user").strip()

        # Hash pour la clé unique
        if raw:
            hash_hex = hashlib.md5(raw).hexdigest()
        elif sha:
            hash_hex = sha[:32]
        else:
            hash_hex = uuid.uuid4().hex

        # Sanitize filename
        safe_name = "".join(c if c.isalnum() or c in "._- " else "_" for c in name)

        # Construire bucket et key (même format que le cluster)
        bucket = "tmp"
        key = f"{tenant}/function_upload/{year}/{month}/{usr}/{hash_hex}/{safe_name}"

        # Upload vers S3
        def _do_upload():
            client = _get_s3()
            client.put_object(Bucket=bucket, Key=key, Body=raw, ContentType=ctype)

        await loop.run_in_executor(None, _do_upload)

        # Retourner le descripteur s3file (sans presigned_url - ça sera ajouté par rewrite_output_urls_for_client)
        return {
            "_type": "s3file",
            "bucket": bucket,
            "key": key,
            "url": f"s3://{bucket}/{key}",
            "size": size,
            "sha256": sha,
            "name": name,
            "content_type": ctype,
        }

    async def _walk(x: Any) -> Any:
        if isinstance(x, dict):
            # Détecter {"_sk_file": {...}}
            if "_sk_file" in x and isinstance(x["_sk_file"], dict):
                try:
                    return await _upload_one(x["_sk_file"])
                except Exception as e:
                    print(f"[modal-debug] Failed to upload _sk_file: {e}")
                    return x  # Garder l'original en cas d'erreur

            # Si _sk_file_ref (fichier trop gros), on laisse tel quel
            if "_sk_file_ref" in x:
                return x

            # Récursion sur les autres clés
            return {k: await _walk(v) for k, v in x.items()}

        if isinstance(x, (list, tuple)):
            return type(x)([await _walk(v) for v in x])

        return x

    return await _walk(payload)


# ---------------------------------------------------------------------------
# Helper: convertir files (dict) en bundle_zip_b64
# ---------------------------------------------------------------------------

def _files_to_bundle_zip_b64(files: Dict[str, str]) -> str:
    """
    Convertit un dict {filename: content} en zip base64.
    Compatible avec le format attendu par le runner Modal (bundle_zip_b64).
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    return base64.b64encode(buffer.getvalue()).decode('utf-8')


# ---------------------------------------------------------------------------
# Helpers communs : marquer proprement la fin d'un run Modal (comme cluster)
# ---------------------------------------------------------------------------

async def _mark_finished_modal(
    session: AsyncSession,
    run_id: str,
    tenant_id: str,
    *,
    ok: bool,
    error: Optional[str] = None,
) -> None:
    """
    Version locale de _mark_finished pour l'exécuteur Modal.

    Copie la logique de billing / monétisation du chemin cluster, mais
    travaille uniquement avec la AsyncSession déjà ouverte par FastAPI.
    """
    print(f"[modal-billing] _mark_finished_modal START run_id={run_id} tenant_id={tenant_id} ok={ok} error={error!r}")

    run = await session.get(Run, run_id)
    if not run:
        print(f"[modal-billing] run {run_id} not found → abort")
        return

    print(
        "[modal-billing] initial run state: "
        f"status={run.status!r} started_at={run.started_at} "
        f"submitted_at={getattr(run, 'submitted_at', None)} "
        f"finished_at={run.finished_at} billed_seconds={run.billed_seconds} "
        f"billed_tokens={run.billed_tokens} compute_tier_id={getattr(run, 'compute_tier_id', None)}"
    )

    # 1) Fixer la fin et calculer la durée AVANT tout débit
    now = utcnow()
    print(f"[modal-billing] now={now}")
    if run.finished_at is None:
        run.finished_at = now
        print(f"[modal-billing] set finished_at={run.finished_at}")
    else:
        print(f"[modal-billing] finished_at already set={run.finished_at}")

    if error:
        run.error = (str(error) or "")[:500]
        print(f"[modal-billing] set run.error={run.error!r}")

    run.status = "succeeded" if ok else "failed"
    print(f"[modal-billing] set run.status={run.status!r}")

    # Base temporelle robuste: started_at sinon submitted_at
    base = run.started_at or getattr(run, "submitted_at", None)
    print(f"[modal-billing] base_for_duration={base}")
    secs = 0
    if base and run.finished_at:
        delta = (run.finished_at - base).total_seconds()
        secs = int(math.ceil(delta))
        print(f"[modal-billing] raw duration delta={delta}s → secs={secs}")
    else:
        print(f"[modal-billing] missing base or finished_at → duration stays 0")

    secs = max(1, secs) if ok else max(0, secs)
    print(f"[modal-billing] normalized secs={secs} (ok={ok})")

    # Ne jamais diminuer billed_seconds si déjà posé
    prev_secs = int(run.billed_seconds or 0)
    run.billed_seconds = max(prev_secs, secs)
    print(f"[modal-billing] billed_seconds prev={prev_secs} new={run.billed_seconds}")
    await session.flush()
    print("[modal-billing] after flush (duration)")

    # 1.bis) Chercher le ComputeTier associé à ce run (si présent)
    compute_tier: Optional[ComputeTier] = None
    compute_price_per_second = Decimal("0")
    compute_fixed_tokens = Decimal("0")

    try:
        ctid = getattr(run, "compute_tier_id", None)
        print(f"[modal-billing] looking up ComputeTier for compute_tier_id={ctid}")
        if ctid:
            compute_tier = await session.get(ComputeTier, ctid)

        if compute_tier is not None:
            compute_price_per_second = Decimal(compute_tier.price_per_second_tokens or 0)
            print("compute_price_per_second", compute_price_per_second)
            compute_fixed_tokens = Decimal(compute_tier.price_fixed_tokens or 0)
            print("compute_fixed_tokens", compute_fixed_tokens)
            print(
                "[modal-billing] got ComputeTier: "
                f"id={compute_tier.id} key={compute_tier.key!r} "
                f"price_per_second={compute_price_per_second} fixed_tokens={compute_fixed_tokens}"
            )
        else:
            print("[modal-billing] no ComputeTier found (will use fallback pricing)")

        # Snapshot optionnel pour debug / UI
        try:
            run.parameters = dict(run.parameters or {})
            run.parameters.update(
                {
                    "_compute_tier_id": getattr(compute_tier, "id", None),
                    "_compute_tier_key": getattr(compute_tier, "key", None),
                    "_compute_price_per_second_tokens": float(compute_price_per_second),
                    "_compute_fixed_tokens": float(compute_fixed_tokens),
                }
            )
            print(
                "[modal-billing] updated run.parameters with compute tier snapshot: "
                f"_compute_tier_id={getattr(compute_tier, 'id', None)} "
                f"_compute_tier_key={getattr(compute_tier, 'key', None)}"
            )
        except Exception as _e2:
            print(f"[modal-billing] failed to update run.parameters for compute tier: {_e2}")

        await session.flush()
        print("[modal-billing] after flush (compute tier snapshot)")
    except Exception as _e:
        print(f"[billing] failed to load ComputeTier for run {run.id}: {_e}")
        compute_tier = None
        compute_price_per_second = Decimal("0")
        compute_fixed_tokens = Decimal("0")

    # 2) Déterminer si la fonction est monétisée + si l'appelant est owner
    is_monetized = False
    try:
        if run.function_id:
            print(f"[modal-billing] checking monetization for function_id={run.function_id}")
            fm = (
                await session.execute(
                    select(FunctionMonetization).where(
                        FunctionMonetization.function_id == run.function_id
                    )
                )
            ).scalars().first()
            if fm:
                is_monetized = bool(
                    (getattr(fm, "price_per_second_tokens", 0) or 0) > 0
                    or (getattr(fm, "price_fixed_tokens", 0) or 0) > 0
                )
            print(f"[modal-billing] is_monetized={is_monetized}")
        else:
            print("[modal-billing] run has no function_id → not monetized")
    except Exception as _e:
        print(f"[modal-billing] failed to check monetization for run {run.id}: {_e}")
        is_monetized = False

    is_owner = False
    try:
        if run.api_key_id and run.function_id:
            print(
                f"[modal-billing] checking owner: api_key_id={run.api_key_id} "
                f"function_id={run.function_id}"
            )
            ak = await session.get(ApiKey, run.api_key_id)
            created_by = (
                await session.execute(
                    select(Function.created_by).where(Function.id == run.function_id)
                )
            ).scalar_one_or_none()
            is_owner = bool(ak and created_by and ak.user_id == created_by)
            print(f"[modal-billing] is_owner={is_owner}")
        else:
            print("[modal-billing] cannot check owner (missing api_key_id or function_id)")
    except Exception as _e:
        print(f"[modal-billing] failed to compute is_owner for run {run.id}: {_e}")
        is_owner = False

    # 3) Compute: si non monétisée (ou owner) → débit immédiat du compute.
    compute_tokens = 0
    billed_s = int(run.billed_seconds or 0)
    print(
        f"[modal-billing] compute section: billed_s={billed_s} "
        f"has_compute_tier={compute_tier is not None} "
        f"is_monetized={is_monetized} is_owner={is_owner}"
    )

    def _compute_tokens_from_tier() -> int:
        if compute_tier is None or billed_s <= 0:
            print("[modal-billing] _compute_tokens_from_tier → no tier or billed_s<=0 → 0")
            return 0

        per_s = (
            compute_price_per_second
            if compute_price_per_second is not None
            else Decimal("0")
        )
        fixed = (
            compute_fixed_tokens
            if compute_fixed_tokens is not None
            else Decimal("0")
        )

        total = Decimal("0")
        if fixed > 0:
            total += fixed
        if per_s > 0 and billed_s > 0:
            total += per_s * Decimal(billed_s)

        tokens = max(0, int(math.ceil(float(total))))
        print(
            "[modal-billing] _compute_tokens_from_tier: "
            f"fixed={fixed} per_s={per_s} billed_s={billed_s} → total={total} → tokens={tokens}"
        )
        return tokens

    if (not is_monetized) or is_owner:
        # CAS 1 : non monétisée ou owner → on débite directement le compute.
        print("[modal-billing] compute CASE 1 (not monetized OR owner)")
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
            try:
                run.billed_tokens = int(compute_tokens or 0)
                print(
                    f"[modal-billing] set run.billed_tokens from ComputeTier: "
                    f"billed_tokens={run.billed_tokens}"
                )
                await session.flush()
                print("[modal-billing] after flush (billed_tokens from tier)")
            except Exception as _e:
                print(
                    f"[billing] failed to assign billed_tokens from ComputeTier for run {run.id}: {_e}"
                )
        else:
            # Fallback: ancien comportement
            print("[modal-billing] no ComputeTier → using charge_run_tokens_if_needed fallback")
            await charge_run_tokens_if_needed(session, run)
            compute_tokens = int(run.billed_tokens or 0)
            print(
                f"[modal-billing] fallback compute_tokens from charge_run_tokens_if_needed → {compute_tokens}"
            )
    else:
        # CAS 2 : monétisée & pas owner → compute en dry-run
        print("[modal-billing] compute CASE 2 (monetized & NOT owner) → dry-run compute")
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
        else:
            compute_tokens = tokens_cost_for_seconds(int(run.billed_seconds or 0))
            print(
                f"[modal-billing] dry-run compute_tokens via tokens_cost_for_seconds({run.billed_seconds}) "
                f"→ {compute_tokens}"
            )

    print(f"[modal-billing] compute_tokens={compute_tokens}")

    # 4) (Optionnel) Snapshot "owner discount" pour la télémétrie UI
    try:
        if (
            is_monetized
            and run.function_id
            and run.api_key_id
            and int(run.billed_seconds or 0) > 0
        ):
            print(
                "[modal-billing] owner-discount snapshot path: "
                f"function_id={run.function_id} api_key_id={run.api_key_id} "
                f"billed_seconds={run.billed_seconds}"
            )
            ak = await session.get(ApiKey, run.api_key_id)
            fn = (
                await session.execute(
                    select(Function).where(Function.id == run.function_id)
                )
            ).scalars().first()
            is_owner_now = bool(ak and fn and ak.user_id == fn.created_by)
            print(f"[modal-billing] owner-discount is_owner_now={is_owner_now}")
            if is_owner_now:
                fm = (
                    await session.execute(
                        select(FunctionMonetization).where(
                            FunctionMonetization.function_id == run.function_id
                        )
                    )
                ).scalars().first()
                if fm:
                    billed_s = int(run.billed_seconds or 0)
                    per_s_snapshot = run.price_per_second_tokens_snapshot
                    per_s = Decimal(
                        per_s_snapshot
                        if per_s_snapshot is not None
                        else (fm.price_per_second_tokens or 0)
                    )
                    fixed = Decimal(fm.price_fixed_tokens or 0)

                    normal_tokens = (
                        (math.ceil(float(fixed)) if fixed > 0 else 0)
                        + (
                            math.ceil(float(per_s * Decimal(billed_s)))
                            if per_s > 0
                            else 0
                        )
                    )
                    owner_tokens = math.ceil(float(Decimal(billed_s)))  # 1 token/s
                    discount_tokens = max(
                        0, int(normal_tokens) - int(owner_tokens)
                    )
                    print(
                        "[modal-billing] owner-discount computed: "
                        f"normal_tokens={normal_tokens} owner_tokens={owner_tokens} "
                        f"discount_tokens={discount_tokens}"
                    )

                    try:
                        run.parameters.update(
                            {
                                "_price_public_tokens": int(normal_tokens),
                                "_price_public_paid_tokens": int(owner_tokens),
                                "_owner_discount_tokens": int(discount_tokens),
                            }
                        )
                    except Exception:
                        run.parameters = dict(run.parameters or {})
                        run.parameters.update(
                            {
                                "_price_public_tokens": int(normal_tokens),
                                "_price_public_paid_tokens": int(owner_tokens),
                                "_owner_discount_tokens": int(discount_tokens),
                            }
                        )
                    await session.flush()
                    print("[modal-billing] after flush (owner discount snapshot)")
    except Exception as _e:
        print(
            f"[billing] owner discount snapshot (modal) failed for run {run.id}: {_e}"
        )

    # 5) Monétisation publique (prix + redistribution) UNIQUEMENT si ok & pas owner
    price_tokens = 0
    creator_tokens = 0
    if ok and run.api_key_id and is_monetized and (not is_owner):
        print(
            "[modal-billing] monetization settle path: "
            f"ok={ok} api_key_id={run.api_key_id} is_monetized={is_monetized} is_owner={is_owner}"
        )
        try:
            price_tokens, creator_tokens = await settle_monetization_for_run(
                session, run, extra_compute_tokens=int(compute_tokens or 0)
            )
            print(
                "[modal-billing] settle_monetization_for_run done: "
                f"price_tokens={price_tokens} creator_tokens={creator_tokens}"
            )
        except Exception as _e:
            # Ne fait pas échouer le run si la monétisation plante
            print(f"[billing] monetization settle failed for run {run.id}: {_e}")
    else:
        print(
            "[modal-billing] monetization settle skipped: "
            f"ok={ok} api_key_id={run.api_key_id} is_monetized={is_monetized} is_owner={is_owner}"
        )

    # 6) Refléter le total payé dans billed_tokens pour l’UI/metrics
    # - monétisée & pas owner: billed_tokens = price_tokens (déjà tout inclus)
    if ok and is_monetized and (not is_owner):
        try:
            run.billed_tokens = int(price_tokens or 0)
            print(f"[modal-billing] set run.billed_tokens from price_tokens={run.billed_tokens}")
            await session.flush()
            print("[modal-billing] after flush (billed_tokens from monetization)")
        except Exception as _e:
            print(f"[modal-billing] failed to set billed_tokens from price_tokens: {_e}")
    else:
        print(
            "[modal-billing] billed_tokens update from price_tokens skipped "
            f"(ok={ok} is_monetized={is_monetized} is_owner={is_owner})"
        )

    # 7) event + commit
    event_payload = {
        "billed_seconds": int(run.billed_seconds or 0),
        "billed_tokens": int(run.billed_tokens or 0),
        "price_tokens": int(price_tokens or 0),
        "creator_tokens": int(creator_tokens or 0),
    }
    print(f"[modal-billing] emitting event: kind={'run_succeeded' if ok else 'run_failed'} payload={event_payload}")
    await emit_event(
        session,
        tenant_id=tenant_id,
        kind="run_succeeded" if ok else "run_failed",
        run_id=run_id,
        value=event_payload,
    )

    print(
        "[modal-billing] _mark_finished_modal DONE "
        f"run_id={run_id} billed_seconds={run.billed_seconds} billed_tokens={run.billed_tokens}"
    )

async def _finalize_modal_run(
    run_id: str,
    tenant_id: str,
    *,
    status: str,
    error_message: Optional[str] = None,
) -> None:
    """
    Helper appelé à la fin d'un run Modal.

    On crée une *nouvelle* AsyncSession indépendante pour le billing
    afin d'éviter d'interférer avec la session FastAPI du stream.
    """
    ok = status == "succeeded"

    try:
        from core import SessionLocal

        async with SessionLocal() as billing_session:
            try:
                await _mark_finished_modal(
                    billing_session,
                    run_id,
                    tenant_id,
                    ok=ok,
                    error=error_message,
                )
                await billing_session.commit()
                print(
                    f"[modal-executor] _finalize_modal_run commit OK for run {run_id}"
                )
            except Exception as e:
                await billing_session.rollback()
                print(
                    f"[modal-executor] finalize_modal_run error for run {run_id}: {e}"
                )
    except Exception as e:
        # Erreur au niveau de la création de session ou autre
        print(
            f"[modal-executor] finalize_modal_run outer error for run {run_id}: {e}"
        )


# ---------------------------------------------------------------------------
# Helpers pour sélectionner l'app Modal en fonction du hardware
# ---------------------------------------------------------------------------


def _extract_hw_from_body(body: Dict[str, Any]) -> Tuple[Optional[float], Optional[int], Optional[str]]:
    """
    Lit la config hardware optionnelle passée dans le body.

    Convention :
      - body["cpu"]       → float (ex: 2, 0.25)
      - body["memory_mb"] → int   (ex: 4096)
      - body["gpu"]       → str   (ex: "A10", "A100-80GB", "L4")

    Si rien n'est fourni → (None, None, None) → on garde l'app par défaut.
    """
    cpu_raw = body.get("cpu")
    mem_raw = body.get("memory_mb")
    gpu = body.get("gpu")

    cpu: Optional[float] = None
    mem_mb: Optional[int] = None

    if cpu_raw is not None:
        try:
            cpu = float(cpu_raw)
        except (ValueError, TypeError):
            cpu = None

    if mem_raw is not None:
        try:
            mem_mb = int(mem_raw)
        except (ValueError, TypeError):
            mem_mb = None

    gpu_str: Optional[str] = None
    if gpu:
        gpu_str = str(gpu)

    return cpu, mem_mb, gpu_str


def _build_app_name_for_hw(
    base_name: str,
    cpu: Optional[float],
    mem_mb: Optional[int],
    gpu: Optional[str],
) -> str:
    """
    DOIT matcher le schéma utilisé dans :
      - scripts/deploy_functory_runners.build_app_name
      - scripts/functory_modal_runner._build_app_name

    Ex : base="functory-bundle-executor", cpu=2, mem=4096, gpu="A10"
       → "functory-bundle-executor-cpu2-mem4096mb-gpua10"
    """
    parts = []

    if cpu is not None:
        cpu_str = str(cpu).replace(".", "p")
        parts.append(f"cpu{cpu_str}")

    if mem_mb is not None:
        parts.append(f"mem{int(mem_mb)}mb")

    if gpu:
        safe_gpu = (
            str(gpu)
            .strip()
            .replace(" ", "")
            .replace(":", "-")
            .lower()
        )
        parts.append(f"gpu{safe_gpu}")

    if not parts:
        # Pas de HW explicite → app par défaut
        return base_name

    return base_name + "-" + "-".join(parts)


# ---------------------------------------------------------------------------
# Sélection de la fonction Modal (run_bundle_pyXXX / stream_bundle_pyXXX)
# ---------------------------------------------------------------------------


def _pick_modal_app_and_func(
    body: Dict[str, Any],
    *,
    streaming: bool,
) -> Tuple[str, str]:
    """
    Retourne (app_name, func_name) pour Modal.

      1. Overrides explicites par requête:
         body["modal_app_name"], body["modal_fn_name"]

      2. Overrides ENV MODAL_SDK_* comme *defaults* pour le func_name,
         sans bloquer le choix de l'app en fonction du hardware.

      3. Sinon routing automatique en fonction de body["pyver"] / body["python"]
         et du mode streaming ou non.

      4. Permet de choisir l'app EXACTE en fonction du hardware (cpu / memory_mb / gpu).
    """
    base_app_name = os.getenv("MODAL_BUNDLE_APP_NAME", "functory-bundle-executor")

    # 0) Overrides explicites par requête
    body_app = (body.get("modal_app_name") or "").strip()
    body_fn = (body.get("modal_fn_name") or "").strip()

    if body_app or body_fn:
        app_name = body_app or base_app_name
        func_name = body_fn or ("stream_bundle_py311" if streaming else "run_bundle_py311")
        return app_name, func_name

    # 1) Override ENV (sert de *default*, ne court-circuite plus le HW)
    if streaming:
        override = (
            os.getenv("MODAL_SDK_STREAM_FN_NAME")
            or os.getenv("MODAL_SDK_FN_NAME")
            or os.getenv("MODAL_FUNCTION_NAME")
            or ""
        ).strip()
    else:
        override = (
            os.getenv("MODAL_SDK_FN_NAME")
            or os.getenv("MODAL_FUNCTION_NAME")
            or ""
        ).strip()

    override_app_name: Optional[str] = None
    override_func_name: Optional[str] = None

    if override:
        tmp = override.replace(":", ".")
        parts = [p for p in tmp.split(".", 1) if p]
        if len(parts) == 2:
            # ex: "functory-bundle-executor:stream_bundle_py312"
            override_app_name, override_func_name = parts[0], parts[1]
        else:
            # ex: "stream_bundle_py312" → app par défaut, func forcée
            override_func_name = parts[0]

    # 2) Routing automatique selon pyver/lang (servira de fallback si pas d'override func_name)
    raw_pyver = (body.get("pyver") or body.get("python") or "3.11")
    raw_pyver = str(raw_pyver).strip()
    lang = str(body.get("lang") or "python").strip().lower()

    if lang != "python":
        func_name = "stream_bundle" if streaming else "run_bundle"
    else:
        segments = [s for s in raw_pyver.split(".") if s]
        if len(segments) >= 2:
            base_ver = f"{segments[0]}.{segments[1]}"
        elif len(segments) == 1:
            base_ver = segments[0]
        else:
            base_ver = "3.11"

        if streaming:
            mapping = {
                "3.9": "stream_bundle_py39",
                "3.10": "stream_bundle_py310",
                "3.11": "stream_bundle_py311",
                "3.12": "stream_bundle_py312",
                "3.13": "stream_bundle_py313",
            }
            func_name = mapping.get(base_ver, "stream_bundle_py311")
        else:
            mapping = {
                "3.9": "run_bundle_py39",
                "3.10": "run_bundle_py310",
                "3.11": "run_bundle_py311",
                "3.12": "run_bundle_py312",
                "3.13": "run_bundle_py313",
            }
            func_name = mapping.get(base_ver, "run_bundle_py311")

    # Si l'ENV a donné un func_name, il prend le dessus sur le routing pyver
    if override_func_name:
        func_name = override_func_name

    # 3) Sélection de l'app en fonction du hardware (si demandé)
    cpu, mem_mb, gpu = _extract_hw_from_body(body)
    if cpu is not None or mem_mb is not None or gpu:
        # ⚠️ IMPORTANT :
        # Si la requête demande un HW explicite, on part TOUJOURS
        # de l'app "générique" sans suffixe, pour éviter des noms du style:
        # functory-bundle-executor-cpu1p0-mem2048mb-cpu0p25-mem512mb
        base_for_hw = base_app_name
        app_name = _build_app_name_for_hw(base_for_hw, cpu, mem_mb, gpu)
    else:
        # Pas de HW dans la requête → on peut respecter un override d'app éventuel
        app_name = override_app_name or base_app_name

    return app_name, func_name


# ---------------------------------------------------------------------------
# Associer un ComputeTier à un run à partir de l'app Modal
# ---------------------------------------------------------------------------


async def _attach_compute_tier_from_app_name(
    session: AsyncSession,
    run: Run,
    body: Dict[str, Any],
    app_name: str,
) -> None:
    """
    Associe un ComputeTier au run, en se basant sur :

      - body.compute_tier_id (si fourni),
      - body.compute_tier_key (si fourni),
      - sinon sur app_name (functory-bundle-executor-...).

    Objectif : remplir run.compute_tier_id pour que _mark_finished()
    puisse appliquer le pricing ComputeTier (price_per_second_tokens, etc.).
    """
    tier: Optional[ComputeTier] = None

    # 1) ID explicite
    explicit_id = body.get("compute_tier_id")
    if explicit_id:
        try:
            tier = await session.get(ComputeTier, str(explicit_id))
        except Exception:
            tier = None

    # 2) Clé explicite ou app_name Modal (clé logique)
    if tier is None:
        tier_key = (body.get("compute_tier_key") or app_name or "").strip()
        if tier_key:
            try:
                tier = (
                    await session.execute(
                        select(ComputeTier).where(ComputeTier.key == tier_key)
                    )
                ).scalars().first()
            except Exception:
                tier = None

    # 3) Si trouvé → attacher au run et snapshotter la key pour debug / UI
    if tier is not None and getattr(run, "compute_tier_id", None) != tier.id:
        run.compute_tier_id = tier.id
        try:
            params = dict(run.parameters or {})
            params.setdefault("_compute_tier_key", tier.key)
            run.parameters = params
        except Exception:
            # ne pas casser pour un souci de dict
            pass

        # flush + commit pour que les futures SessionLocal() (dans _mark_finished)
        # voient bien compute_tier_id pendant le streaming
        await session.flush()
        await session.commit()


# ---------------------------------------------------------------------------
# Construction des envs injectés dans le conteneur Modal
# ---------------------------------------------------------------------------


def _build_modal_env(
    *,
    body: Dict[str, Any],
    api_key: str,
    server_base: str,
    tenant_id: str = "",
    user_id: str = "",
    run_id: str = "",
) -> Dict[str, str]:
    """
    Construit les envs injectés dans le conteneur Modal, alignés avec ton runner
    (SK_API_BASE, SK_SHIM_RESOLVER, etc.).

    Inclut maintenant les variables nécessaires pour:
    - La matérialisation des fichiers d'entrée (SK_SHIM_RESOLVER, SK_SHIM_API_KEY)
    - L'upload des fichiers de sortie (SK_TENANT_ID, SK_USER_ID, SK_RUN_ID, S3 credentials)

    IMPORTANT: Pour Modal, on utilise une URL publique car les conteneurs Modal
    ne peuvent pas accéder aux IPs Tailscale internes.
    """
    from urllib.parse import urlparse

    # Pour Modal, on doit utiliser une URL PUBLIQUE accessible depuis Internet
    # car les conteneurs Modal ne peuvent pas accéder aux réseaux internes (Tailscale)
    public_api_url = os.getenv("PUBLIC_API_URL", "").strip()

    # Détecter si server_base est une IP privée/interne (Tailscale 100.x.x.x, localhost, etc.)
    try:
        parsed = urlparse(server_base)
        host = parsed.hostname or ""
        is_internal = (
            host.startswith("100.") or  # Tailscale
            host.startswith("10.") or   # Private RFC1918
            host.startswith("192.168.") or
            host.startswith("172.") or
            host == "localhost" or
            host == "127.0.0.1" or
            host.endswith(".internal") or
            host.endswith(".local")
        )
    except Exception:
        is_internal = False

    # Choisir la bonne base URL pour Modal
    if public_api_url:
        # Si PUBLIC_API_URL est défini, on l'utilise
        base_for_modal = public_api_url.rstrip("/")
    elif is_internal:
        # Si l'URL est interne, on DOIT utiliser une URL publique
        # Modal ne peut pas accéder aux IPs Tailscale/privées
        env_name = os.getenv("ENV", os.getenv("ENVIRONMENT", "")).lower()
        if env_name == "production" or env_name == "prod":
            base_for_modal = "https://functory.dev/api"
        else:
            # Par défaut staging (le plus sûr pour le dev)
            base_for_modal = "https://staging.functory.dev/api"
        print(f"[modal-env] Internal IP detected ({server_base}), using public URL: {base_for_modal}")
    else:
        # URL semble publique
        base_for_modal = server_base.rstrip("/")

    print(f"[modal-env] Using base_for_modal={base_for_modal} (server_base={server_base}, is_internal={is_internal})")

    env_vars = {
        "SK_API_BASE": base_for_modal,
        "PUBLIC_BASE": base_for_modal,
        "FUNCTORY_API_BASE": base_for_modal,
        "SK_SHIM_API_KEY": api_key,
        "SK_MATERIAL_ROOT": "/tmp/materialized",
        "SK_OUTPUT_ROOT": "/tmp/output",
        "SK_MAX_DOWNLOAD_BYTES": os.getenv("SK_MAX_DOWNLOAD_BYTES", "0"),
        "SK_RETURN_MAX_MB": os.getenv("SK_RETURN_MAX_MB", "32000"),
        "SK_SHIM_RESOLVER": f"{base_for_modal}/gateway/resolve",
        # Variables pour l'upload des fichiers de sortie
        "SK_TENANT_ID": tenant_id or "",
        "SK_USER_ID": user_id or "",
        "SK_RUN_ID": run_id or "",
        "SK_OUTPUT_TARGET_BUCKET": "tmp",  # Bucket par défaut pour les outputs
    }

    # Credentials S3/MinIO pour l'upload des fichiers de sortie
    minio_endpoint = os.getenv("MINIO_ENDPOINT")
    minio_access = os.getenv("MINIO_ACCESS_KEY")
    minio_secret = os.getenv("MINIO_SECRET_KEY")
    minio_secure = os.getenv("MINIO_SECURE", "false")

    if minio_endpoint:
        # Format URL pour boto3
        protocol = "https" if minio_secure.lower() in ("1", "true", "yes", "on") else "http"
        s3_endpoint = f"{protocol}://{minio_endpoint}" if not minio_endpoint.startswith("http") else minio_endpoint
        env_vars["S3_ENDPOINT_URL"] = s3_endpoint
        env_vars["MINIO_ENDPOINT"] = s3_endpoint
    if minio_access:
        env_vars["AWS_ACCESS_KEY_ID"] = minio_access
        env_vars["MINIO_ACCESS_KEY"] = minio_access
    if minio_secret:
        env_vars["AWS_SECRET_ACCESS_KEY"] = minio_secret
        env_vars["MINIO_SECRET_KEY"] = minio_secret

    # Fusionne d'éventuels envs déjà fournis dans le body
    for k in ("env", "env_vars"):
        if isinstance(body.get(k), dict):
            env_vars.update({str(kk): str(vv) for kk, vv in body[k].items()})

    return env_vars


# ---------------------------------------------------------------------------
# Exécution Modal – mode non-stream (fn.call)
# ---------------------------------------------------------------------------


async def _run_modal_non_stream(
    *,
    body: Dict[str, Any],
    session: AsyncSession,
    key_auth: ApiKey,
    request: Optional[Request],
    upstream_api_key: str,
    SERVER_BASE: str,
    xsk: Dict[str, str],
    run: Run,
    is_id_call: bool,
) -> JSONResponse:
    """
    Exécution "simple" (non-SSE) d'un bundle sur Modal via
    Function.from_name(...).call().

    Le chrono est géré côté backend :
      - _mark_started() fixe started_at avant l'appel Modal
      - _mark_finished() fixe finished_at et calcule billed_seconds à la fin.
    """
    # Jetons Modal
    has_tokens = _ensure_modal_tokens(body, xsk)
    if not has_tokens:
        err = (
            "Modal credentials missing. Set MODAL_TOKEN_ID / MODAL_TOKEN_SECRET "
            "dans l'env du serveur, ou passe-les dans le payload ('modal_token_id', "
            "'modal_token_secret') ou via headers 'X-Modal-Token-Id' / 'X-Modal-Token-Secret'."
        )
        await _mark_started(session, run.id, key_auth.tenant_id)
        await _mark_finished_modal(session, run.id, key_auth.tenant_id, ok=False, error=err)
        raise HTTPException(status_code=500, detail=err)

    # Payload Modal = body + env construits
    body_payload: Dict[str, Any] = dict(body)

    # Convertir reqs (string) en requirements (liste) pour le runner Modal
    if not body_payload.get("requirements"):
        reqs_str = body_payload.get("reqs", "")
        if isinstance(reqs_str, str) and reqs_str.strip():
            body_payload["requirements"] = [r.strip() for r in reqs_str.split() if r.strip()]
        elif isinstance(reqs_str, list):
            body_payload["requirements"] = reqs_str

    # Convertir files (dict) en bundle_zip_b64 pour le runner Modal
    if body_payload.get("files") and not body_payload.get("bundle_zip_b64"):
        files_dict = body_payload.get("files", {})
        if isinstance(files_dict, dict) and files_dict:
            body_payload["bundle_zip_b64"] = _files_to_bundle_zip_b64(files_dict)
            print(f"[modal-debug] (non-stream) Converted files dict to bundle_zip_b64, {len(files_dict)} file(s)")

    body_payload["env"] = _build_modal_env(
        body=body_payload,
        api_key=upstream_api_key or "",
        server_base=SERVER_BASE or "",
        tenant_id=key_auth.tenant_id or "",
        user_id=key_auth.user_id or "",
        run_id=run.id or "",
    )

    app_name, func_name = _pick_modal_app_and_func(body_payload, streaming=False)

    # Associer le ComputeTier (si connu) à ce run, via app_name
    try:
        await _attach_compute_tier_from_app_name(session, run, body_payload, app_name)
    except Exception as e:
        # best-effort : si ça échoue, on retombera sur le fallback de billing
        print(
            f"[modal-executor] attach ComputeTier (non-stream) failed for run {run.id}: {e}"
        )

    try:
        fn = modal.Function.from_name(app_name, func_name)
    except Exception as e:
        err = f"Modal Function.from_name failed for {app_name}.{func_name}: {e}"
        await _mark_started(session, run.id, key_auth.tenant_id)
        await _mark_finished_modal(session, run.id, key_auth.tenant_id, ok=False, error=err)
        raise HTTPException(status_code=500, detail=err)

    # Marquer le run démarré AVANT l'appel Modal (chrono côté backend)
    await _mark_started(session, run.id, key_auth.tenant_id)

    try:
        # Appel synchrone → on le met dans un thread pour ne pas bloquer l'event loop
        def _call():
            return fn.call(
                body=body_payload,
                api_key=upstream_api_key or "",
                server_base=SERVER_BASE or "",
                xsk_headers=xsk or {},
            )

        result = await asyncio.to_thread(_call)
    except Exception as e:
        err = f"Modal bundle execution failed: {e}"
        await _mark_finished_modal(session, run.id, key_auth.tenant_id, ok=False, error=err)
        raise HTTPException(status_code=500, detail=err)

    # On s'assure d'avoir un dict
    if not isinstance(result, dict):
        result = {"ok": True, "result": result}

    # Ingestion des fichiers éventuels + réécriture des URLs pour le client
    try:
        registered = await _ingest_files_from_result(
            session,
            tenant_id=key_auth.tenant_id,
            user_id=key_auth.user_id,
            run_id=run.id,
            result=result,
            default_visibility=("tmp" if is_id_call else "public"),
        )
        if registered:
            result.setdefault("meta", {})["registered_file_ids"] = registered
    except Exception as e:
        print(f"[files] ingest failed for run {run.id}: {e}")

    result = await _rewrite_output_urls_for_client(session, key_auth, request, result)

    await _mark_finished_modal(session, run.id, key_auth.tenant_id, ok=True)
    return JSONResponse(result)


# ---------------------------------------------------------------------------
# Exécution Modal – mode stream (remote_gen → SSE)
# ---------------------------------------------------------------------------


async def _run_modal_stream(
    *,
    body: Dict[str, Any],
    session: AsyncSession,
    key_auth: ApiKey,
    request: Optional[Request],
    upstream_api_key: str,
    SERVER_BASE: str,
    xsk: Dict[str, str],
    run: Run,
    is_id_call: bool,
    params: Dict[str, Any],
) -> StreamingResponse:
    """
    Exécution *streaming* d'un bundle sur Modal.

    IMPORTANT :
      - on appelle DIRECTEMENT Modal via Function.from_name(...).remote_gen(),
        comme dans ton script de test,
      - on convertit chaque event en ligne SSE "data: {...}\\n\\n",
      - on garde la logique Functory : _RunLogRecorder, _mark_started/_mark_finished,
        billed_seconds, ingestion des fichiers, réécriture des URLs, etc.
    """
    # Jetons Modal
    has_tokens = _ensure_modal_tokens(body, xsk)
    if not has_tokens:

        async def _err_gen():
            err_payload = {
                "ok": False,
                "error": (
                    "Modal credentials missing. Set MODAL_TOKEN_ID / MODAL_TOKEN_SECRET "
                    "dans l'env du serveur, ou passe-les dans le payload ('modal_token_id', "
                    "'modal_token_secret') ou via headers 'X-Modal-Token-Id' / 'X-Modal-Token-Secret'."
                ),
            }
            await _mark_started(session, run.id, key_auth.tenant_id)
            await _mark_finished_modal(
                session,
                run.id,
                key_auth.tenant_id,
                ok=False,
                error=err_payload["error"],
            )
            chunk = (
                "event: error\n"
                + "data: "
                + json.dumps(err_payload, ensure_ascii=False)
                + "\n\n"
            ).encode("utf-8")
            yield chunk

        return StreamingResponse(
            _err_gen(),
            media_type="text/event-stream",
            headers={
                "Content-Type": "text/event-stream; charset=utf-8",
                "Cache-Control": "no-cache, no-transform",
                "Pragma": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    # Payload Modal = body + env construits
    body_payload: Dict[str, Any] = dict(body)

    # Convertir reqs (string) en requirements (liste) pour le runner Modal
    if not body_payload.get("requirements"):
        reqs_str = body_payload.get("reqs", "")
        if isinstance(reqs_str, str) and reqs_str.strip():
            body_payload["requirements"] = [r.strip() for r in reqs_str.split() if r.strip()]
        elif isinstance(reqs_str, list):
            body_payload["requirements"] = reqs_str

    # Convertir files (dict) en bundle_zip_b64 pour le runner Modal
    if body_payload.get("files") and not body_payload.get("bundle_zip_b64"):
        files_dict = body_payload.get("files", {})
        if isinstance(files_dict, dict) and files_dict:
            body_payload["bundle_zip_b64"] = _files_to_bundle_zip_b64(files_dict)
            print(f"[modal-debug] (stream) Converted files dict to bundle_zip_b64, {len(files_dict)} file(s)")

    body_payload["env"] = _build_modal_env(
        body=body_payload,
        api_key=upstream_api_key or "",
        server_base=SERVER_BASE or "",
        tenant_id=key_auth.tenant_id or "",
        user_id=key_auth.user_id or "",
        run_id=run.id or "",
    )

    app_name, func_name = _pick_modal_app_and_func(body_payload, streaming=True)

    # Associer le ComputeTier (si connu) à ce run, via app_name
    try:
        await _attach_compute_tier_from_app_name(session, run, body_payload, app_name)
    except Exception as e:
        print(
            f"[modal-executor] attach ComputeTier (stream) failed for run {run.id}: {e}"
        )

    try:
        # EXACTEMENT comme dans ton script de test :
        # fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py312")
        fn = modal.Function.from_name(app_name, func_name)
    except Exception as e:

        async def _err_gen():
            err_payload = {
                "ok": False,
                "error": f"Modal Function.from_name failed for {app_name}.{func_name}: {e}",
            }
            await _mark_started(session, run.id, key_auth.tenant_id)
            await _mark_finished_modal(
                session,
                run.id,
                key_auth.tenant_id,
                ok=False,
                error=err_payload["error"],
            )
            chunk = (
                "event: error\n"
                + "data: "
                + json.dumps(err_payload, ensure_ascii=False)
                + "\n\n"
            ).encode("utf-8")
            yield chunk

        return StreamingResponse(
            _err_gen(),
            media_type="text/event-stream",
            headers={
                "Content-Type": "text/event-stream; charset=utf-8",
                "Cache-Control": "no-cache, no-transform",
                "Pragma": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    async def _sse_gen():
        print(f"[modal-debug] _sse_gen start for run_id={run.id}")

        loop = asyncio.get_running_loop()
        q: "asyncio.Queue[Tuple[str, Any]]" = asyncio.Queue()
        DONE = object()

        # Recorder pour les logs SSE → S3 / local
        recorder = _RunLogRecorder(
            run_id=run.id,
            tenant_id=key_auth.tenant_id,
            user_id=key_auth.user_id,
            async_writer=STREAM_ASYNC_LOGS_ENABLED,
        )

        started_marked = False
        saw_error_stage = False
        final_result: Optional[Dict[str, Any]] = None
        event_count = 0  # Counter to track events
        billing_done = False  # Flag pour éviter de refaire le billing dans finally

        # Worker synchrone → remote_gen() tourne dans un thread
        def _worker():
            print(f"[modal-debug] worker start for run_id={run.id}")
            event_idx = 0
            try:
                # EXACTEMENT comme dans ton script:
                # for event in fn.remote_gen(body=body, api_key="", server_base="", xsk_headers={}):
                for event in fn.remote_gen(
                    body=body_payload,
                    api_key=upstream_api_key or "",
                    server_base=SERVER_BASE or "",
                    xsk_headers=xsk or {},
                ):
                    event_idx += 1
                    print(f"[modal-debug] worker received event {event_idx}: type={event.get('type', '?')}")
                    loop.call_soon_threadsafe(q.put_nowait, ("event", event))
            except Exception as e2:
                print(f"[modal-debug] worker exception: {e2}")
                loop.call_soon_threadsafe(q.put_nowait, ("exc", e2))
            finally:
                print(f"[modal-debug] worker done, total events: {event_idx}")
                loop.call_soon_threadsafe(q.put_nowait, ("done", DONE))

        threading.Thread(target=_worker, daemon=True).start()

        try:
            bytes_since_yield = 0

            while True:
                kind, payload = await q.get()
                print(
                    f"[modal-debug] q.get(): kind={kind} payload_type={type(payload)} run_id={run.id}"
                )

                if kind == "done" and payload is DONE:
                    break

                # Marquer le run comme started au premier event / erreur
                if not started_marked:
                    started_marked = True
                    print(f"[modal-debug] marking started for run_id={run.id}")
                    try:
                        # On réutilise la session FastAPI, comme pour le reste
                        await _mark_started(session, run.id, key_auth.tenant_id)
                        print(
                            f"[modal-debug] _mark_started DONE for run_id={run.id}"
                        )
                    except Exception as e:
                        print(
                            f"[modal-executor] _mark_started error for run {run.id}: {e}"
                        )

                if kind == "exc":
                    print(
                        f"[modal-debug] EXCEPTION RECEIVED FROM MODAL for run_id={run.id}: {payload}"
                    )
                    # Exception côté worker Modal
                    err_payload = {
                        "type": "error",
                        "error": str(payload),
                    }
                    saw_error_stage = True
                    sse_text = (
                        "event: error\ndata: "
                        + json.dumps(err_payload, ensure_ascii=False)
                        + "\n\n"
                    )
                    out = sse_text.encode("utf-8")
                else:
                    # Vrai event Modal
                    event = payload or {}
                    etype = event.get("type")

                    # Détection best-effort d'échec
                    if etype == "stage":
                        stage = str(event.get("stage") or "").lower()
                        if stage in ("error", "failed"):
                            saw_error_stage = True

                    # Si c'est le résultat final (type: "result" ou "final"), on applique ingestion + rewrite
                    if etype in ("result", "final"):
                        print(
                            f"[modal-debug] {etype.upper()} event received for run_id={run.id}"
                        )
                        # "result" utilise event.result, "final" utilise event.data
                        raw_result = event.get("result") if etype == "result" else event.get("data")

                        if isinstance(raw_result, dict):
                            # 🔧 NOUVEAU: Upload les _sk_file vers S3 AVANT le reste
                            # (comme le fait le cluster dans _upload_files_in_return)
                            try:
                                print(
                                    f"[modal-debug] upload _sk_file to S3 start for run_id={run.id}"
                                )
                                raw_result = await _upload_sk_files_to_s3(
                                    raw_result,
                                    tenant_id=key_auth.tenant_id,
                                    user_id=key_auth.user_id,
                                    run_id=run.id,
                                )
                                print(
                                    f"[modal-debug] upload _sk_file to S3 OK for run_id={run.id}"
                                )
                            except Exception as e:
                                print(
                                    f"[modal-debug] upload _sk_file to S3 failed for run {run.id}: {e}"
                                )

                            try:
                                print(
                                    f"[modal-debug] ingest files start for run_id={run.id}"
                                )
                                registered = await _ingest_files_from_result(
                                    session,
                                    tenant_id=key_auth.tenant_id,
                                    user_id=key_auth.user_id,
                                    run_id=run.id,
                                    result=raw_result,
                                    default_visibility=(
                                        "tmp" if is_id_call else "public"
                                    ),
                                )
                                if registered:
                                    raw_result.setdefault("meta", {})[
                                        "registered_file_ids"
                                    ] = registered
                            except Exception as e:
                                print(
                                    f"[files] ingest failed for run {run.id}: {e}"
                                )
                            else:
                                print(
                                    f"[modal-debug] ingest files OK for run_id={run.id}"
                                )

                            try:
                                print(
                                    f"[modal-debug] rewrite URLs start for run_id={run.id}"
                                )
                                raw_result = await _rewrite_output_urls_for_client(
                                    session,
                                    key_auth,
                                    request,
                                    raw_result,
                                )
                            except Exception as e:
                                print(
                                    f"[rewrite] failed for run {run.id}: {e}"
                                )
                            else:
                                print(
                                    f"[modal-debug] rewrite URLs OK for run_id={run.id}"
                                )

                            # Mettre à jour l'event avec le résultat traité
                            if etype == "result":
                                event["result"] = raw_result
                            else:
                                event["data"] = raw_result
                            final_result = (
                                raw_result if isinstance(raw_result, dict) else None
                            )

                            # 🔧 BILLING IMMÉDIAT: faire le billing AVANT d'envoyer le résultat
                            # pour que le frontend reçoive les infos de tokens
                            try:
                                billing_ok = bool(final_result is not None) and (not saw_error_stage)
                                billing_status = "succeeded" if billing_ok else "failed"
                                billing_error = None if billing_ok else "[run] failed (modal executor)"
                                print(f"[modal-debug] IMMEDIATE BILLING for run_id={run.id} status={billing_status}")

                                await _finalize_modal_run(
                                    run_id=run.id,
                                    tenant_id=key_auth.tenant_id,
                                    status=billing_status,
                                    error_message=billing_error,
                                )

                                # Refresh le run pour récupérer les infos de billing mises à jour
                                await session.refresh(run)

                                # Ajouter les infos de billing au résultat
                                if isinstance(raw_result, dict):
                                    raw_result.setdefault("meta", {})
                                    raw_result["meta"]["billed_seconds"] = int(run.billed_seconds or 0)
                                    raw_result["meta"]["billed_tokens"] = int(run.billed_tokens or 0)
                                    if etype == "result":
                                        event["result"] = raw_result
                                    else:
                                        event["data"] = raw_result
                                    print(f"[modal-debug] Added billing info to result: billed_tokens={run.billed_tokens}")

                                # Marquer que le billing est déjà fait pour ne pas le refaire dans finally
                                billing_done = True
                                final_result = raw_result  # update with billing info
                            except Exception as billing_err:
                                print(f"[modal-debug] IMMEDIATE BILLING error: {billing_err}")
                                billing_done = False  # retry in finally

                        # Encodage SSE simple : un event → une ligne data JSON
                        sse_text = (
                            "data: "
                            + json.dumps(event, ensure_ascii=False)
                            + "\n\n"
                        )
                        out = sse_text.encode("utf-8")
                    else:
                        # Event standard (logs, stages, etc.)
                        sse_text = (
                            "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                        )
                        out = sse_text.encode("utf-8")

                # Filtrage éventuel (modération)
                chunk_to_client = out
                if STREAM_FILTER_ENABLED:
                    try:
                        txt = out.decode("utf-8", "ignore")
                        if txt:
                            txt = await _filter_text_async(txt)
                            chunk_to_client = txt.encode("utf-8")
                    except Exception:
                        chunk_to_client = out

                # 🔧 Ne sauvegarder que les prints utilisateur (type: "log") dans l'historique
                try:
                    if kind == "event" and isinstance(event, dict):
                        etype_for_save = event.get("type")
                        if etype_for_save == "log":
                            # C'est un print utilisateur → sauvegarder juste la ligne
                            line_to_save = event.get("line", "")
                            if line_to_save:
                                chunk_to_save = (line_to_save + "\n").encode("utf-8")
                                recorder.enqueue(chunk_to_save)
                                print(f"[modal-debug] log chunk enqueued size={len(chunk_to_save)} for run_id={run.id}")
                    # Checkpoints réguliers si configuré
                    recorder.maybe_checkpoint()
                except Exception as e:
                    print(f"[logs] recorder enqueue error for run {run.id}: {e}")

                # Renvoi au client (event SSE complet)
                yield chunk_to_client

                bytes_since_yield += len(chunk_to_client)
                if bytes_since_yield >= STREAM_YIELD_EVERY_BYTES:
                    bytes_since_yield = 0
                    await asyncio.sleep(0)

        finally:
            print(f"[modal-debug] FINALIZER starting for run_id={run.id} billing_done={billing_done}")

            # 🔧 Ne refaire le billing que s'il n'a pas déjà été fait lors de l'event "result"
            if not billing_done:
                # Mark finished Modal-side (succès si résultat final vu et pas d'erreur de stage)
                ok = bool(final_result is not None) and (not saw_error_stage)
                error_msg = None if ok else "[run] failed (modal executor)"
                status_str = "succeeded" if ok else "failed"
                print(
                    f"[modal-debug] calling _finalize_modal_run status={status_str} final_result={final_result is not None} for run_id={run.id}"
                )

                try:
                    await _finalize_modal_run(
                        run_id=run.id,
                        tenant_id=key_auth.tenant_id,
                        status=status_str,
                        error_message=error_msg,
                    )
                    print(f"[modal-debug] _finalize_modal_run completed for run_id={run.id}")
                except Exception as e:
                    print(
                        f"[modal-executor] _finalize_modal_run error for run {run.id}: {e}"
                    )
            else:
                print(f"[modal-debug] billing already done, skipping _finalize_modal_run for run_id={run.id}")

            # Finalisation des logs en best-effort, non bloquante pour la fin du run
            try:

                async def _do_finalize_logs():
                    try:
                        await recorder.finalize(
                            tenant_id=key_auth.tenant_id or "",
                            user_id=key_auth.user_id,
                        )
                        print(
                            f"[modal-debug] recorder.finalize DONE for run_id={run.id}"
                        )
                    except Exception as e:
                        # Ne doit jamais casser le run
                        print(f"[logs] finalize error for run {run.id}: {e}")

                # On ne bloque pas la fin de la réponse SSE sur l'upload des logs.
                asyncio.create_task(_do_finalize_logs())
            except Exception as e:
                print(
                    f"[logs] failed to schedule recorder.finalize for run {run.id}: {e}"
                )

    return StreamingResponse(
        _sse_gen(),
        media_type="text/event-stream",
        headers={
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-transform",
            "Pragma": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ---------------------------------------------------------------------------
# Entrée principale appelée depuis gateway_api.local_submit(...)
# ---------------------------------------------------------------------------


async def run_modal_executor(
    *,
    body: Dict[str, Any],
    session: AsyncSession,
    key_auth: ApiKey,
    request: Optional[Request],
    stream: bool,
    upstream_api_key: str,
    SERVER_BASE: str,
    xsk: Dict[str, str],
    run: Run,
    is_id_call: bool,
    params: Dict[str, Any],
):
    """
    Point d'entrée unique pour l'executor "modal" depuis /gateway/submit.

      - stream=False → appel synchrone Modal (fn.call) et réponse JSON
      - stream=True  → appel streaming Modal (fn.remote_gen) et SSE
    """
    if stream:
        return await _run_modal_stream(
            body=body,
            session=session,
            key_auth=key_auth,
            request=request,
            upstream_api_key=upstream_api_key,
            SERVER_BASE=SERVER_BASE,
            xsk=xsk,
            run=run,
            is_id_call=is_id_call,
            params=params,
        )
    else:
        return await _run_modal_non_stream(
            body=body,
            session=session,
            key_auth=key_auth,
            request=request,
            upstream_api_key=upstream_api_key,
            SERVER_BASE=SERVER_BASE,
            xsk=xsk,
            run=run,
            is_id_call=is_id_call,
        )
