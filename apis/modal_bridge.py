# apis/modal_bridge.py
from __future__ import annotations
import os
import json
import importlib.util
from urllib.parse import urlparse
import ipaddress
import asyncio
from typing import Any, Dict, List, Optional, AsyncIterator
from scripts.modal_sdk_stream_gemini import modal_stream_events

# -----------------------------------------------------------------------------
# Normalisation éventuelle des vars Modal (.env avec noms alternatifs)
# -----------------------------------------------------------------------------
if not os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_token_id"):
    os.environ["MODAL_TOKEN_ID"] = os.environ["MODAL_token_id"].strip('"\'')

if not os.getenv("MODAL_TOKEN_SECRET") and os.getenv("MODAL_token_secret"):
    os.environ["MODAL_TOKEN_SECRET"] = os.environ["MODAL_token_secret"].strip('"\'')

# Environnement logique Modal (facultatif)
os.environ.setdefault("MODAL_ENVIRONMENT", os.getenv("FUNCTORY_MODAL_ENV", "main"))

import modal

# Compatibilité: Modal >= 0.62 → App ; anciennes versions → Stub
AppClass = getattr(modal, "App", None) or getattr(modal, "Stub", None)
if AppClass is None:
    raise RuntimeError("Modal SDK introuvable/obsolète : ni modal.App ni modal.Stub")
    pass  # (le reste de ton fichier continue comme avant)


# ---------------------------------------------------------------------------
#  Streaming de logs Modal (stub prêt à être branché)
# ---------------------------------------------------------------------------

async def stream_modal_job_logs(
    public_url: str,
    private_url: str,
) -> AsyncIterator[str]:
    """
    Génère des lignes de logs à streamer au client.

    ⚠️ Version DEMO pour brancher l'infra SSE sans dépendre
    immédiatement de l'API Modal. L'idée :
      - Tu vérifies que le streaming fonctionne dans le front,
      - Puis tu remplaces le corps par le vrai appel Modal.

    Exemple de branchement réel plus tard (pseudo-code) :

        app = modal.App("functory-runtime")
        fn = app.functions["my_entrypoint"]
        call = fn.spawn(public_url, private_url)
        async for log in call.iter_logs():
            yield log
        result = await call
        yield f"[exit] {result}"
    """

    # Logs de demo : remplace ce bloc par l'appel Modal réel
    msg = f"[demo] Lancement Modal avec public_url={public_url!r}, private_url={private_url!r}"
    print(f"[debug][modal-bridge] emit: {msg}")
    yield msg

    for i in range(5):
        await asyncio.sleep(1)
        step = f"[demo] Étape {i+1}/5…"
        print(f"[debug][modal-bridge] emit: {step}")
        yield step

    await asyncio.sleep(0.5)
    final = "[demo] Job terminé (stub)."
    print(f"[debug][modal-bridge] emit: {final}")
    yield final
    


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _load_cli_module() -> Any:
    """
    Charge ton script CLI existant (scripts/modal_cli.py par défaut).
    Chemin override via FUNCTORY_MODAL_CLI_PATH.
    """
    cli_path = os.getenv("FUNCTORY_MODAL_CLI_PATH", "scripts/modal_cli.py")
    spec = importlib.util.spec_from_file_location("functory_modal_cli", cli_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger le CLI Modal: {cli_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore
    return mod


def _parse_requirements_from_body(body: Dict[str, Any]) -> List[Dict[str, Optional[str]]]:
    """
    Accepte:
      - body['requirements'] : ["numpy==2.1.1", "pydantic"]
      - body['reqs']         : "numpy==2.1.1\\npydantic\\n"
    Retourne la forme normalisée [{"name":"...","version":"..."|None}, ...]
    """
    out: List[Dict[str, Optional[str]]] = []

    def add_line(s: str):
        s = (s or "").strip()
        if not s or s.startswith("#"):
            return
        if "==" in s:
            n, v = s.split("==", 1)
            out.append({"name": n.strip(), "version": v.strip()})
        else:
            out.append({"name": s, "version": None})

    reqs_list = body.get("requirements")
    if isinstance(reqs_list, list):
        for item in reqs_list:
            if isinstance(item, dict):
                name = (item.get("name") or "").strip()
                ver = (item.get("version") or None)
                if name:
                    out.append({"name": name, "version": (ver.strip() if isinstance(ver, str) else None)})
            elif isinstance(item, str):
                add_line(item)
    elif isinstance(body.get("reqs"), str):
        for line in body["reqs"].splitlines():
            add_line(line)

    # dédoublonnage
    seen = set()
    final = []
    for d in out:
        key = (d["name"], d["version"])
        if key in seen:
            continue
        seen.add(key)
        final.append(d)
    return final


def _is_private_host(host: str) -> bool:
    h = (host or "").lower()
    # noms locaux connus
    if h in ("localhost", "host.docker.internal") or h.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        # privés, loopback, link-local
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return True
        # CGNAT 100.64.0.0/10
        if ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"):
            return True
    except Exception:
        pass
    return False


def _container_visible_base(server_base: str) -> str:
    """
    Si server_base est localhost/127.0.0.1, on réécrit vers une base
    accessible par le conteneur local (ex: http://host.docker.internal:PORT).
    Override via MODAL_CONTAINER_BASE, mais ignoré si la cible est privée
    (cloud Modal ne peut pas y accéder).
    """
    override = (os.getenv("MODAL_CONTAINER_BASE") or "").strip().rstrip("/")
    if override:
        try:
            u = urlparse(override)
            host = (u.hostname or "")
            if host and _is_private_host(host):
                return server_base.rstrip("/")
            return override
        except Exception:
            return server_base.rstrip("/")

    try:
        u = urlparse(server_base)
        host = (u.hostname or "").lower()
        if host in ("localhost", "127.0.0.1"):
            port = f":{u.port}" if u.port else ""
            return f"{u.scheme}://host.docker.internal{port}"
    except Exception:
        pass
    return server_base.rstrip("/")


def _ensure_modal_tokens(body: Dict[str, Any] | None, xsk_headers: Dict[str, str] | None) -> bool:
    # 1) payload (top-level)
    if isinstance(body, dict):
        bid = (body.get("modal_token_id") or "").strip()
        bsec = (body.get("modal_token_secret") or "").strip()
        if bid and bsec:
            os.environ["MODAL_TOKEN_ID"] = bid
            os.environ["MODAL_TOKEN_SECRET"] = bsec

        # ✅ NOUVEAU: lire aussi dans env/env_vars (souvent préservés par l’adapter)
        env_map = {}
        if isinstance(body.get("env"), dict): env_map.update(body["env"])
        if isinstance(body.get("env_vars"), dict): env_map.update(body["env_vars"])
        ebid = (env_map.get("MODAL_TOKEN_ID") or env_map.get("MODAL_token_id") or "").strip()
        ebsec = (env_map.get("MODAL_TOKEN_SECRET") or env_map.get("MODAL_token_secret") or "").strip()
        if ebid and ebsec:
            os.environ["MODAL_TOKEN_ID"] = ebid
            os.environ["MODAL_TOKEN_SECRET"] = ebsec

    # 2) headers
    if isinstance(xsk_headers, dict):
        lower = {str(k).lower(): str(v) for k, v in xsk_headers.items()}
        hid = lower.get("x-modal-token-id", "").strip()
        hsec = lower.get("x-modal-token-secret", "").strip()
        if hid and hsec:
            os.environ["MODAL_TOKEN_ID"] = hid
            os.environ["MODAL_TOKEN_SECRET"] = hsec

    return bool(os.getenv("MODAL_TOKEN_ID")) and bool(os.getenv("MODAL_TOKEN_SECRET"))


# -----------------------------------------------------------------------------
# Entrée principale
# -----------------------------------------------------------------------------
def run_modal_bundle(
    *,
    body: Dict[str, Any],
    api_key: str,
    server_base: str,
    xsk_headers: Optional[Dict[str, str]] = None,  # peut contenir les credentials Modal
) -> Dict[str, Any]:
    """
    Exécute un bundle (bundle_zip_b64 + entrypoint) sur Modal via le SDK,
    en utilisant l'app `functory-bundle-executor` définie dans
    `scripts/functory_modal_runner.py`.

    ↪️ Cette fonction remplace l'ancien chemin "CLI + image dynamique".
    """
    if not isinstance(body, dict):
        return {"ok": False, "error": "Invalid body for modal run (not a dict)"}

    # Jetons Modal (évite le 500 "Token missing" côté SDK)
    has_tokens = _ensure_modal_tokens(body, xsk_headers or {})
    if not has_tokens:
        return {
            "ok": False,
            "error": (
                "Modal credentials missing. Set MODAL_TOKEN_ID / MODAL_TOKEN_SECRET "
                "dans l'env du serveur, ou passe-les dans le payload ('modal_token_id', "
                "'modal_token_secret') ou via headers 'X-Modal-Token-Id' / 'X-Modal-Token-Secret'."
            ),
            "diagnostics": {
                "where_to_set": "env|body|headers",
                "env_seen": bool(os.getenv("MODAL_TOKEN_ID"))
                and bool(os.getenv("MODAL_TOKEN_SECRET")),
            },
        }

    # ------------------------------------------------------------------
    # 1) Construire les envs (SK_API_BASE, SK_SHIM_API_KEY, etc.)
    # ------------------------------------------------------------------
    container_base = _container_visible_base(server_base)
    public_base = server_base.rstrip("/")
    try:
        host = (urlparse(server_base).hostname or "")
        server_is_public = bool(host and not _is_private_host(host))
    except Exception:
        server_is_public = False
    base_for_api = public_base if server_is_public else container_base

    env_vars = {
        "SK_API_BASE": base_for_api,        # /files/{id}/download (auth)
        "PUBLIC_BASE": public_base,         # /dl/{token}/content (public)
        "FUNCTORY_API_BASE": base_for_api,
        "SK_SHIM_API_KEY": api_key,         # clé transmise au conteneur
        "SK_MATERIAL_ROOT": "/tmp/materialized",
        # limites facultatives
        "SK_MAX_DOWNLOAD_BYTES": os.getenv("SK_MAX_DOWNLOAD_BYTES", "0"),
        "SK_RETURN_MAX_MB": os.getenv("SK_RETURN_MAX_MB", "32000"),
        # resolver pour les chemins logiques tmp/public/private
        "SK_SHIM_RESOLVER": f"{base_for_api}/files/resolve",
    }
    # Fusionne d'éventuels envs passés par l’appelant
    for k in ("env", "env_vars"):
        if isinstance(body.get(k), dict):
            env_vars.update({str(kk): str(vv) for kk, vv in body[k].items()})

    # On ne mute pas le body original
    body_payload: Dict[str, Any] = dict(body)
    body_payload["env"] = env_vars

    # ------------------------------------------------------------------
    # 2) Choix de la fonction Modal (py39/py310/py311/py312/py313)
    #    - override via MODAL_SDK_FN_NAME / MODAL_FUNCTION_NAME
    #    - sinon routing automatique sur la base de body["pyver"]
    # ------------------------------------------------------------------
    fn_env = (os.getenv("MODAL_SDK_FN_NAME") or os.getenv("MODAL_FUNCTION_NAME") or "").strip()
    app_name_default = os.getenv("MODAL_BUNDLE_APP_NAME", "functory-bundle-executor")
    app_name = app_name_default
    func_name: Optional[str] = None

    if fn_env:
        # Autorise "app:function", "app.function" ou juste "function"
        tmp = fn_env.replace(":", ".")
        parts = [p for p in tmp.split(".", 1) if p]
        if len(parts) == 2:
            app_name, func_name = parts[0], parts[1]
        else:
            func_name = parts[0]

    # Pas d'override → on route en fonction de la version Python demandée
    raw_pyver = (body.get("pyver") or body.get("python") or "3.11").strip()
    lang = (body.get("lang") or "python").strip().lower()

    if func_name is None:
        if lang == "python":
            segments = [s for s in raw_pyver.split(".") if s]
            if len(segments) >= 2:
                base_ver = f"{segments[0]}.{segments[1]}"
            elif len(segments) == 1:
                base_ver = segments[0]
            else:
                base_ver = "3.11"

            mapping = {
                "3.9": "run_bundle_py39",
                "3.10": "run_bundle_py310",
                "3.11": "run_bundle_py311",
                "3.12": "run_bundle_py312",
                "3.13": "run_bundle_py313",
            }
            func_name = mapping.get(base_ver, "run_bundle_py311")
        else:
            # Si un jour tu supportes d'autres langages côté Modal
            func_name = "run_bundle"

    # ------------------------------------------------------------------
    # 3) Appel Modal SDK → scripts/functory_modal_runner.run_bundle*()
    # ------------------------------------------------------------------
    try:
        fn = modal.Function.lookup(app_name, func_name)
    except Exception as e:
        return {
            "ok": False,
            "error": f"Modal Function.lookup failed for {app_name}.{func_name}: {e}",
            "diagnostics": {
                "server_base": server_base,
                "container_base": container_base,
                "public_base": public_base,
                "api_base_effective": base_for_api,
                "lang": lang,
                "requested_pyver": raw_pyver,
                "fn_env": fn_env or None,
            },
        }

    try:
        result = fn.call(
            body=body_payload,
            api_key=api_key or "",
            server_base=server_base or "",
            xsk_headers=xsk_headers or {},
        )
    except Exception as e:
        return {
            "ok": False,
            "error": f"Modal bundle execution failed: {e}",
            "diagnostics": {
                "server_base": server_base,
                "container_base": container_base,
                "public_base": public_base,
                "api_base_effective": base_for_api,
                "lang": lang,
                "requested_pyver": raw_pyver,
                "fn": f"{app_name}.{func_name}",
            },
        }

    # On s'assure de toujours retourner un dict
    if isinstance(result, dict):
        return result

    # Fallback ultra simple si jamais le runner renvoie autre chose
    return {
        "ok": True,
        "result": result,
        "meta": {
            "fn": f"{app_name}.{func_name}",
            "server_base": server_base,
        },
    }

# -----------------------------------------------------------------------------
# Streaming SDK Modal (via scripts/modal_sdk_stream.py)
# -----------------------------------------------------------------------------
async def stream_modal_bundle(
    *,
    body: Dict[str, Any],
    api_key: str,
    server_base: str,  # gardé pour cohérence de signature
    xsk_headers: Optional[Dict[str, str]] = None,
):
    """
    Async generator qui émet directement des lignes SSE (str)
    pour l'exécution *streaming* d'un bundle via Modal SDK.

    Utilise les fonctions `stream_bundle*` (py39/py310/py311/py312/py313)
    définies dans `scripts/functory_modal_runner.py` et
    `scripts/modal_sdk_stream_gemini.modal_stream_events`.
    """
    if not isinstance(body, dict):
        err = json.dumps(
            {"ok": False, "error": "Invalid body for modal stream (not a dict)"},
            ensure_ascii=False,
        )
        yield f"event: error\ndata: {err}\n\n"
        return

    # Jetons Modal (évite le 500 "Token missing" côté SDK)
    has_tokens = _ensure_modal_tokens(body, xsk_headers or {})
    if not has_tokens:
        err = json.dumps(
            {
                "ok": False,
                "error": (
                    "Modal credentials missing. Set MODAL_TOKEN_ID / MODAL_TOKEN_SECRET "
                    "dans l'env du serveur, ou passe-les dans le payload ('modal_token_id', "
                    "'modal_token_secret') ou via headers 'X-Modal-Token-Id' / 'X-Modal-Token-Secret'."
                ),
                "diagnostics": {
                    "where_to_set": "env|body|headers",
                    "env_seen": bool(os.getenv("MODAL_TOKEN_ID"))
                    and bool(os.getenv("MODAL_TOKEN_SECRET")),
                },
            },
            ensure_ascii=False,
        )
        yield f"event: error\ndata: {err}\n\n"
        return

    # ------------------------------------------------------------------
    # 1) Construire les envs (SK_API_BASE, SK_SHIM_API_KEY, etc.)
    # ------------------------------------------------------------------
    container_base = _container_visible_base(server_base)
    public_base = server_base.rstrip("/")
    try:
        host = (urlparse(server_base).hostname or "")
        server_is_public = bool(host and not _is_private_host(host))
    except Exception:
        server_is_public = False
    base_for_api = public_base if server_is_public else container_base

    env_vars = {
        "SK_API_BASE": base_for_api,
        "PUBLIC_BASE": public_base,
        "FUNCTORY_API_BASE": base_for_api,
        "SK_SHIM_API_KEY": api_key,
        "SK_MATERIAL_ROOT": "/tmp/materialized",
        "SK_MAX_DOWNLOAD_BYTES": os.getenv("SK_MAX_DOWNLOAD_BYTES", "0"),
        "SK_RETURN_MAX_MB": os.getenv("SK_RETURN_MAX_MB", "32000"),
        "SK_SHIM_RESOLVER": f"{base_for_api}/files/resolve",
    }
    for k in ("env", "env_vars"):
        if isinstance(body.get(k), dict):
            env_vars.update({str(kk): str(vv) for kk, vv in body[k].items()})

    body_payload: Dict[str, Any] = dict(body)
    body_payload["env"] = env_vars

    # ------------------------------------------------------------------
    # 2) Choix de la fonction streaming (py39/py310/py311/py312/py313)
    #    - body["fn_name"] ou vars d'env pour override
    # ------------------------------------------------------------------
    fn_name = (body.get("fn_name") or "").strip()
    if not fn_name:
        env_fn = (
            os.getenv("MODAL_SDK_STREAM_FN_NAME")
            or os.getenv("MODAL_SDK_FN_NAME")
            or os.getenv("MODAL_FUNCTION_NAME")
            or ""
        ).strip()

        if env_fn:
            fn_name = env_fn
        else:
            raw_pyver = (body.get("pyver") or body.get("python") or "3.11").strip()
            lang = (body.get("lang") or "python").strip().lower()

            app_name_default = os.getenv(
                "MODAL_BUNDLE_APP_NAME", "functory-bundle-executor"
            )
            func_suffix = "stream_bundle"

            if lang == "python":
                segments = [s for s in raw_pyver.split(".") if s]
                if len(segments) >= 2:
                    base_ver = f"{segments[0]}.{segments[1]}"
                elif len(segments) == 1:
                    base_ver = segments[0]
                else:
                    base_ver = "3.11"

                mapping = {
                    "3.9": "stream_bundle_py39",
                    "3.10": "stream_bundle_py310",
                    "3.11": "stream_bundle_py311",
                    "3.12": "stream_bundle_py312",
                    "3.13": "stream_bundle_py313",
                }
                func_suffix = mapping.get(base_ver, "stream_bundle_py311")

            # On passe un nom de la forme "app:function" attendu
            # par scripts/modal_sdk_stream_gemini.modal_stream_events
            fn_name = f"{app_name_default}:{func_suffix}"

    timeout_s = body.get("timeout_s")

    inputs = {
        "body": body_payload,
        "api_key": api_key,
        "server_base": server_base,
        "xsk_headers": xsk_headers or {},
    }

    # ------------------------------------------------------------------
    # 3) Délégation à scripts/modal_sdk_stream_gemini.modal_stream_events
    #    ➜ renvoie déjà des lignes SSE (event: ... / data: ...)
    # ------------------------------------------------------------------
    try:
        async for line in modal_stream_events(
            fn_name=fn_name,
            inputs=inputs,
            timeout_s=timeout_s,
            requester_api_key=api_key,
        ):
            # `line` est déjà une ligne SSE prête à être envoyée
            yield line
    except Exception as e:
        err = json.dumps(
            {
                "ok": False,
                "error": f"Modal streaming failed: {e}",
                "fn_name": fn_name,
            },
            ensure_ascii=False,
        )
        yield f"event: error\ndata: {err}\n\n"