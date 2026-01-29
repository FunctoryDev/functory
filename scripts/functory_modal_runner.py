# scripts/functory_modal_runner.py

from __future__ import annotations

import base64
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import zipfile
import json
from typing import Any, Dict, List, Optional, Generator

import modal

# =====================================================
#  Volume de cache des dépendances (partagé entre apps)
# =====================================================

DEPS_VOLUME = modal.Volume.from_name(
    "functory-deps-cache",
    create_if_missing=True,
)

DEPS_MOUNT_PATH = "/mnt/functory_deps"
PIP_CACHE_DIR = os.path.join(DEPS_MOUNT_PATH, "pip_cache")


# =====================================================
#  Config ressources (CPU / RAM / GPU) + nom d'app
# =====================================================

BASE_APP_NAME = "functory-bundle-executor"


def _env_float(name: str) -> Optional[float]:
    v = os.getenv(name)
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _env_int(name: str) -> Optional[int]:
    v = os.getenv(name)
    if not v:
        return None
    try:
        return int(v)
    except ValueError:
        return None


def _build_function_resources_from_env() -> Dict[str, Any]:
    """
    Lit la config de ressources Modal optionnelle depuis les variables d'environnement.

    - FUNCTORY_MODAL_CPU        → float, nombre de cœurs (ex: "1", "2.5")
    - FUNCTORY_MODAL_MEMORY_MB  → int, RAM en MB (ex: "8192" pour ~8 GiB)
    - FUNCTORY_MODAL_GPU        → str, type de GPU (ex: "A10", "A100-80GB", "L4:2")

    Si aucune de ces variables n'est définie, le dict est vide et le comportement
    est identique à celui d'avant (CPU / RAM / GPU par défaut Modal).
    """
    resources: Dict[str, Any] = {}

    cpu = _env_float("FUNCTORY_MODAL_CPU")
    if cpu is not None:
        resources["cpu"] = cpu

    memory_mb = _env_int("FUNCTORY_MODAL_MEMORY_MB")
    if memory_mb is not None:
        resources["memory"] = memory_mb

    gpu = os.getenv("FUNCTORY_MODAL_GPU")
    if gpu:
        resources["gpu"] = gpu

    return resources


def _build_app_name(base_name: str, resources: Dict[str, Any]) -> str:
    """
    Construit un nom d'app en fonction des ressources.

    Exemples :
      - base="functory-bundle-executor", cpu=2, mem=4096, gpu="A10"
        → "functory-bundle-executor-cpu2-mem4096mb-gpua10"

      - aucune ressource spécifiée → "functory-bundle-executor" (compatibilité)
    """
    parts: List[str] = []

    cpu = resources.get("cpu")
    mem = resources.get("memory")  # MB
    gpu = resources.get("gpu")

    if cpu is not None:
        # 2.5 → "cpu2p5"
        cpu_str = str(cpu).replace(".", "p")
        parts.append(f"cpu{cpu_str}")

    if mem is not None:
        # 4096 → "mem4096mb"
        parts.append(f"mem{int(mem)}mb")

    if gpu:
        # "A10:2" → "gpua10-2" (simplifié)
        safe_gpu = (
            str(gpu)
            .strip()
            .replace(" ", "")
            .replace(":", "-")
            .lower()
        )
        parts.append(f"gpu{safe_gpu}")

    if not parts:
        # Pas de ressources explicites → ancien nom
        return base_name

    suffix = "-".join(parts)
    return f"{base_name}-{suffix}"


# 🔹 Ressources utilisées par toutes les @app.function(..., **FUNCTION_RESOURCES)
FUNCTION_RESOURCES: Dict[str, Any] = _build_function_resources_from_env()

# 🔹 Nom d'app dynamique basé sur les ressources
APP_NAME: str = _build_app_name(BASE_APP_NAME, FUNCTION_RESOURCES)

# 🔹 App Modal (nom incluant CPU/RAM/GPU si configurés)
#    Ex : "functory-bundle-executor-cpu2-mem4096mb-gpua10"
app = modal.App(APP_NAME)


# =====================================================
#  Helpers généraux
# =====================================================

def _log(msg: str) -> None:
    """Log simple pour être sûr que ça apparaisse côté Modal (donc côté stream/logs)."""
    # v2 - debug version
    print(msg, flush=True)


# =====================================================
#  Helpers fichiers : matérialisation (entrée) & upload (sortie)
# =====================================================

import mimetypes
import re
import urllib.request
import urllib.parse
import shutil

# Dossier où les fichiers d'entrée sont matérialisés
MATERIAL_ROOT = "/tmp/materialized"
# Dossier où le script utilisateur peut placer ses fichiers de sortie
OUTPUT_ROOT = "/tmp/output"
# Taille max pour inline en base64 (32MB par défaut)
MAX_INLINE_MB = int(os.environ.get("SK_RETURN_MAX_MB", "32"))
MAX_INLINE_BYTES = MAX_INLINE_MB * 1024 * 1024


def _sanitize_rel(rel: str) -> str:
    """Nettoie un chemin relatif (pas de traversée)."""
    rel = (rel or "").replace("\\", "/").lstrip("/")
    rel = re.sub(r"(\.\./|/\.{2,})", "", rel)
    parts = [re.sub(r"[^A-Za-z0-9._-]", "_", p) for p in rel.split("/") if p]
    return "/".join(parts)


def _logical_to_material_path(logical: str) -> str:
    """
    Convertit un chemin logique (tmp/foo.txt, public/bar.csv) en chemin matérialisé.
    """
    if logical.startswith(("tmp/", "public/", "private/")):
        bucket, key = logical.split("/", 1)
        return os.path.join(MATERIAL_ROOT, bucket, _sanitize_rel(key))
    if logical.startswith("s3://"):
        m = re.match(r"^s3://([^/]+)/(.*)$", logical)
        if not m:
            raise ValueError(f"invalid s3 uri: {logical}")
        bucket, key = m.group(1), m.group(2)
        return os.path.join(MATERIAL_ROOT, bucket, _sanitize_rel(key))
    raise ValueError(f"unsupported logical path: {logical}")


def _http_get_json(url: str, params: Optional[Dict[str, str]] = None, headers: Optional[Dict[str, str]] = None) -> Dict:
    """GET HTTP simple avec stdlib."""
    qs = "?" + urllib.parse.urlencode(params or {}) if params else ""
    req = urllib.request.Request(url + qs, method="GET")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = resp.read()
    return json.loads(body.decode("utf-8"))


def _download_url_to_file(url: str, dst_path: str, max_bytes: Optional[int] = None) -> str:
    """Télécharge une URL vers un fichier local."""
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    read_total = 0
    with urllib.request.urlopen(url, timeout=300) as r, open(dst_path, "wb") as f:
        while True:
            chunk = r.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            read_total += len(chunk)
            if max_bytes and read_total > max_bytes:
                raise RuntimeError(f"download exceeds {max_bytes} bytes")
    return dst_path


def _resolve_via_resolver(resolver_url: str, api_key: str, logical_path: str) -> str:
    """
    Appelle le résolveur SK_SHIM_RESOLVER pour obtenir une URL ou un chemin local.
    Retourne le chemin matérialisé.

    Utilise mode=dl pour obtenir un lien passant par l'API (accessible depuis Modal)
    plutôt qu'une URL presignée vers MinIO interne.
    """
    headers = {}
    if api_key:
        headers["X-API-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"

    dst = _logical_to_material_path(logical_path)

    # Si déjà matérialisé, skip
    if os.path.exists(dst):
        _log(f"[files] cache hit: {dst}")
        return dst

    # Utiliser mode=dl pour que l'URL passe par l'API (accessible depuis Modal)
    # au lieu de mode=presign qui pointe vers MinIO interne (non accessible)
    data = _http_get_json(resolver_url, params={"path": logical_path, "mode": "dl"}, headers=headers)

    # Chemin local (rare pour Modal, mais supporté)
    lp = (data.get("local_path") or "").strip()
    if lp and os.path.exists(lp):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(lp, dst)
        _log(f"[files] copied from local: {lp} -> {dst}")
        return dst

    # URL (presignée ou /dl/... en mode dl)
    url = (data.get("url") or "").strip()
    if url:
        # Si l'URL est relative (commence par /), construire l'URL complète
        if url.startswith("/"):
            # Extraire la base du resolver_url (ex: http://host:port/files/resolve -> http://host:port)
            from urllib.parse import urlparse, urlunparse
            parsed = urlparse(resolver_url)
            base_url = urlunparse((parsed.scheme, parsed.netloc, "", "", "", ""))
            url = base_url + url
            _log(f"[files] constructed full URL: {url}")

        _log(f"[files] downloading: {logical_path} from URL: {url}")
        _download_url_to_file(url, dst)
        _log(f"[files] downloaded: {dst}")
        return dst

    raise RuntimeError(f"resolver returned neither local_path nor url for {logical_path}")


def _is_file_path(value: Any) -> bool:
    """
    Détecte si une valeur ressemble à un chemin de fichier Functory.
    Supporte les préfixes: tmp/, public/, private/, s3://
    """
    if not isinstance(value, str):
        return False
    return value.startswith(("tmp/", "public/", "private/", "s3://"))


def _is_presigned_url_file(value: Any) -> bool:
    """
    Détecte si une valeur est un descripteur de fichier avec URL presigned.
    Format attendu: {"kind": "url", "url": "https://...", "original_path": "tmp/..."}
    """
    if not isinstance(value, dict):
        return False
    return (
        value.get("kind") == "url"
        and isinstance(value.get("url"), str)
        and isinstance(value.get("original_path"), str)
    )


def _download_from_presigned_url(url: str, original_path: str) -> str:
    """
    Télécharge un fichier depuis une URL presigned et retourne le chemin local.
    """
    import urllib.request
    import urllib.error

    # Créer le chemin local de destination
    local_path = os.path.join(MATERIAL_ROOT, original_path)
    os.makedirs(os.path.dirname(local_path), exist_ok=True)

    _log(f"[files] Downloading from presigned URL to {local_path}")
    _log(f"[files] URL: {url[:100]}...")

    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=300) as resp:
            with open(local_path, "wb") as f:
                while True:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    f.write(chunk)
        _log(f"[files] Downloaded successfully: {local_path}")
        return local_path
    except urllib.error.URLError as e:
        _log(f"[files] Download failed: {e}")
        raise RuntimeError(f"Failed to download file from presigned URL: {e}")


def _extract_file_paths_from_kwargs(kwargs: Dict[str, Any]) -> Dict[str, Any]:
    """
    Scanne récursivement main_kwargs pour extraire tous les fichiers.

    Supporte 2 formats:
    1. Chaîne de chemin logique: "tmp/xxx/user_upload/..."
    2. Dict presigned URL: {"kind": "url", "url": "https://...", "original_path": "tmp/..."}

    Retourne un dict {arg_path: file_info} où file_info est:
    - {"type": "logical", "path": "tmp/..."} pour les chaînes
    - {"type": "presigned", "url": "...", "original_path": "..."} pour les dicts
    """
    found = {}

    def _scan(obj, path=""):
        # Format 1: Chaîne de chemin logique
        if isinstance(obj, str) and _is_file_path(obj):
            key = path if path else obj
            found[key] = {"type": "logical", "path": obj}
        # Format 2: Dict presigned URL (format de l'API Gateway)
        elif _is_presigned_url_file(obj):
            key = path if path else obj.get("original_path", "unknown")
            found[key] = {
                "type": "presigned",
                "url": obj["url"],
                "original_path": obj["original_path"],
            }
        elif isinstance(obj, dict):
            for k, v in obj.items():
                _scan(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, (list, tuple)):
            for i, v in enumerate(obj):
                _scan(v, f"{path}[{i}]" if path else f"[{i}]")

    _scan(kwargs)
    return found


def _replace_paths_in_kwargs(
    kwargs: Dict[str, Any],
    path_mapping: Dict[str, str],
) -> Dict[str, Any]:
    """
    Remplace les chemins/descripteurs de fichiers dans kwargs par les chemins matérialisés.

    Supporte:
    - Remplacement de chaînes logiques: "tmp/..." -> "/tmp/materialized/tmp/..."
    - Remplacement de dicts presigned: {"kind": "url", ...} -> "/tmp/materialized/tmp/..."

    Args:
        kwargs: Les arguments originaux avec les chemins/descripteurs
        path_mapping: Dict qui mappe soit le chemin logique soit l'original_path
                      vers le chemin matérialisé local

    Returns:
        Nouveaux kwargs avec les chemins remplacés
    """
    def _replace(obj):
        # Format 1: Chaîne de chemin logique
        if isinstance(obj, str) and obj in path_mapping:
            return path_mapping[obj]
        # Format 2: Dict presigned URL
        if _is_presigned_url_file(obj):
            orig_path = obj.get("original_path", "")
            if orig_path in path_mapping:
                return path_mapping[orig_path]
        # Recurse dans les dicts
        if isinstance(obj, dict):
            return {k: _replace(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_replace(v) for v in obj]
        if isinstance(obj, tuple):
            return tuple(_replace(v) for v in obj)
        return obj

    return _replace(kwargs)


def _materialize_input_files(
    body: Dict[str, Any],
    resolver_url: str,
    api_key: str,
) -> Dict[str, str]:
    """
    Matérialise les fichiers d'entrée référencés dans body.

    Supporte :
    - body["input_files"] : liste de chemins logiques ["tmp/foo.txt", "public/bar.csv"]
    - body["files_to_materialize"] : dict {"arg_name": "tmp/foo.txt"}
    - body["main_kwargs"] : détection automatique des chemins FilePath (NOUVEAU)

    Retourne un dict {logical_path: materialized_path}.
    """
    materialized = {}

    _log(f"[files] _materialize_input_files called with resolver_url={resolver_url!r}")
    _log(f"[files] body keys: {list(body.keys()) if isinstance(body, dict) else 'not a dict'}")
    _log(f"[files] input_files in body: {body.get('input_files')!r}")
    _log(f"[files] files_to_materialize in body: {body.get('files_to_materialize')!r}")
    _log(f"[files] main_kwargs in body: {body.get('main_kwargs')!r}")

    os.makedirs(MATERIAL_ROOT, exist_ok=True)

    # 🆕 TOUJOURS scanner main_kwargs pour les fichiers presigned (format API Gateway)
    # Ces fichiers ont une URL presigned incluse, donc pas besoin de resolver_url
    main_kwargs = body.get("main_kwargs") or {}
    if isinstance(main_kwargs, dict):
        file_paths_in_kwargs = _extract_file_paths_from_kwargs(main_kwargs)
        if file_paths_in_kwargs:
            _log(f"[files] Auto-detected files in main_kwargs: {list(file_paths_in_kwargs.keys())}")
            for arg_key, file_info in file_paths_in_kwargs.items():
                file_type = file_info.get("type")

                if file_type == "presigned":
                    # Format 2: Télécharger via URL presigned (PAS BESOIN de resolver_url)
                    url = file_info["url"]
                    orig_path = file_info["original_path"]
                    if orig_path not in materialized:
                        try:
                            mp = _download_from_presigned_url(url, orig_path)
                            materialized[orig_path] = mp
                            _log(f"[files] Downloaded presigned file for arg '{arg_key}': {orig_path} -> {mp}")
                        except Exception as e:
                            _log(f"[files] failed to download presigned file {orig_path} (arg: {arg_key}): {e}")

                elif file_type == "logical" and resolver_url:
                    # Format 1: Résoudre via resolver (nécessite resolver_url)
                    lp = file_info["path"]
                    if lp not in materialized:
                        try:
                            _log(f"[files] Calling _resolve_via_resolver for {lp}")
                            _log(f"[files] Using resolver_url={resolver_url}, api_key={'set' if api_key else 'not set'}")
                            mp = _resolve_via_resolver(resolver_url, api_key, lp)
                            materialized[lp] = mp
                            _log(f"[files] Materialized logical path for arg '{arg_key}': {lp} -> {mp}")
                        except Exception as e:
                            import traceback
                            err_msg = f"Failed to materialize {lp}: {e}"
                            _log(f"[files] FAILED: {err_msg}")
                            _log(f"[files] Traceback: {traceback.format_exc()}")
                            # Augmenter l'exception avec plus de contexte
                            raise RuntimeError(f"{err_msg} (resolver_url={resolver_url})") from e
                elif file_type == "logical" and not resolver_url:
                    _log(f"[files] Skipping logical path '{arg_key}' (no resolver_url)")

    # Pour les anciens formats (input_files, files_to_materialize), on a besoin de resolver_url
    if not resolver_url:
        _log("[files] SK_SHIM_RESOLVER not set, skipping legacy input file materialization")
        return materialized

    # Format liste (legacy)
    input_files = body.get("input_files") or []
    if isinstance(input_files, list):
        for lp in input_files:
            if isinstance(lp, str) and lp.startswith(("tmp/", "public/", "private/", "s3://")):
                try:
                    mp = _resolve_via_resolver(resolver_url, api_key, lp)
                    materialized[lp] = mp
                except Exception as e:
                    _log(f"[files] failed to materialize {lp}: {e}")

    # Format dict (legacy)
    files_map = body.get("files_to_materialize") or {}
    if isinstance(files_map, dict):
        for name, lp in files_map.items():
            if isinstance(lp, str) and lp.startswith(("tmp/", "public/", "private/", "s3://")):
                try:
                    mp = _resolve_via_resolver(resolver_url, api_key, lp)
                    materialized[lp] = mp
                except Exception as e:
                    _log(f"[files] failed to materialize {lp}: {e}")

    return materialized


def _get_s3_client():
    """Crée un client boto3 S3 pour MinIO."""
    try:
        import boto3
        from botocore.config import Config

        endpoint = os.environ.get("S3_ENDPOINT_URL") or os.environ.get("MINIO_ENDPOINT")
        access_key = os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("MINIO_ACCESS_KEY")
        secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY") or os.environ.get("MINIO_SECRET_KEY")

        if not endpoint or not access_key or not secret_key:
            return None

        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(signature_version="s3v4"),
        )
    except ImportError:
        return None


def _upload_file_to_s3(
    file_path: str,
    bucket: str,
    object_key: str,
    content_type: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Upload un fichier vers S3/MinIO.
    Retourne un descripteur de fichier ou None si échec.
    """
    s3 = _get_s3_client()
    if not s3:
        _log("[files] S3 client not available, cannot upload")
        return None

    if not os.path.isfile(file_path):
        return None

    size = os.path.getsize(file_path)
    filename = os.path.basename(file_path)
    ctype = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"

    # Calculer SHA256
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    sha256 = sha.hexdigest()

    try:
        s3.upload_file(
            file_path,
            bucket,
            object_key,
            ExtraArgs={"ContentType": ctype},
        )
        _log(f"[files] uploaded: s3://{bucket}/{object_key}")

        # Générer URL presignée
        try:
            presigned = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": object_key},
                ExpiresIn=3600,
            )
        except Exception:
            presigned = None

        return {
            "_type": "s3file",
            "bucket": bucket,
            "key": object_key,
            "object_key": object_key,
            "url": f"s3://{bucket}/{object_key}",
            "presigned_url": presigned,
            "size": size,
            "size_bytes": size,
            "sha256": sha256,
            "name": filename,
            "filename": filename,
            "content_type": ctype,
        }
    except Exception as e:
        _log(f"[files] upload failed: {e}")
        return None


def _pack_file_inline(file_path: str) -> Optional[Dict[str, Any]]:
    """
    Emballe un fichier en base64 pour retour inline (petits fichiers).
    """
    if not os.path.isfile(file_path):
        return None

    size = os.path.getsize(file_path)
    if size > MAX_INLINE_BYTES:
        return None

    filename = os.path.basename(file_path)
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"

    with open(file_path, "rb") as f:
        data = f.read()

    sha256 = hashlib.sha256(data).hexdigest()

    return {
        "_sk_file": {
            "name": filename,
            "size": size,
            "sha256": sha256,
            "content_b64": base64.b64encode(data).decode("ascii"),
            "source_path": file_path,
            "content_type": ctype,
        }
    }


def _scan_and_upload_output_files(
    output_dir: str,
    bucket: str,
    tenant_id: str,
    user_id: str,
    run_id: str,
) -> List[Dict[str, Any]]:
    """
    Scanne le dossier de sortie et upload les fichiers vers S3.
    Retourne une liste de descripteurs de fichiers.
    """
    uploaded = []

    if not os.path.isdir(output_dir):
        return uploaded

    s3 = _get_s3_client()

    for root, dirs, files in os.walk(output_dir):
        for fname in files:
            fpath = os.path.join(root, fname)
            rel_path = os.path.relpath(fpath, output_dir)

            # Construire la clé S3
            import datetime
            now = datetime.datetime.now(tz=datetime.timezone.utc)
            year = now.strftime("%Y")
            month = now.strftime("%m")
            safe_fname = _sanitize_rel(fname) or "file.bin"
            object_key = f"{tenant_id}/function_output/{year}/{month}/{user_id}/{run_id}/{safe_fname}"

            if s3:
                desc = _upload_file_to_s3(fpath, bucket, object_key)
                if desc:
                    uploaded.append(desc)
                    continue

            # Fallback : inline si S3 non dispo et fichier petit
            inline = _pack_file_inline(fpath)
            if inline:
                uploaded.append(inline)

    return uploaded


def _decode_bundle_to_tmpdir(bundle_zip_b64: str) -> str:
    """Décode le zip base64 et l'extrait dans un dossier temporaire, retourne le path."""
    data = base64.b64decode(bundle_zip_b64.encode("ascii"))
    tmpdir = tempfile.mkdtemp(prefix="functory_bundle_")
    buf = io.BytesIO(data)
    with zipfile.ZipFile(buf, "r") as zf:
        zf.extractall(tmpdir)
    return tmpdir


def _canonicalize_reqs(requirements: List[str]) -> List[str]:
    """Nettoie + trie les requirements pour hashing / logs."""
    return sorted({r.strip() for r in requirements if str(r).strip()})


def _requirements_layer_dir(pyver: str, requirements: List[str], pip_index_urls: Optional[List[str]] = None) -> Optional[str]:
    """
    Calcule le chemin de layer pour un set de deps Python donné + version Python.

    IMPORTANT: pip_index_urls est inclus dans le hash car le même package peut
    avoir des versions différentes sur différents index (ex: torch CPU vs CUDA).
    """
    reqs = _canonicalize_reqs(requirements)
    if not reqs:
        return None

    # Inclure les index URLs dans le hash (normalisées et triées)
    index_urls = sorted({u.strip() for u in (pip_index_urls or []) if u.strip()})

    key_input = pyver + "\n" + "\n".join(reqs)
    if index_urls:
        key_input += "\n---INDEX---\n" + "\n".join(index_urls)

    key = hashlib.sha256(key_input.encode("utf-8")).hexdigest()
    layer_dir = os.path.join(DEPS_MOUNT_PATH, "py", pyver, key)
    return layer_dir


def _ensure_python_layer(pyver: str, requirements: List[str], pip_index_urls: Optional[List[str]] = None) -> Optional[str]:
    """
    Crée (si nécessaire) un layer de deps Python dans le Volume,
    et renvoie son chemin. Idempotent : si déjà construit → réutilisé.

    Args:
        pyver: Version Python (ex: "3.11")
        requirements: Liste des packages à installer (ex: ["torch==2.1.0", "numpy"])
        pip_index_urls: Liste des URLs d'index pip supplémentaires (ex: ["https://download.pytorch.org/whl/cu121"])
                        Ces URLs sont ajoutées via --extra-index-url pour PyTorch CUDA, etc.
    """
    layer_dir = _requirements_layer_dir(pyver, requirements, pip_index_urls)
    if not layer_dir:
        return None

    marker = os.path.join(layer_dir, ".ok")

    if os.path.exists(marker):
        _log(f"[deps] Reusing cached Python layer for py={pyver} at {layer_dir}")
        return layer_dir

    os.makedirs(layer_dir, exist_ok=True)
    os.makedirs(PIP_CACHE_DIR, exist_ok=True)

    reqs = _canonicalize_reqs(requirements)
    index_urls = sorted({u.strip() for u in (pip_index_urls or []) if u.strip()})

    _log(f"[deps] Building Python deps layer for py={pyver}: {reqs!r}")
    if index_urls:
        _log(f"[deps] Using extra index URLs: {index_urls!r}")

    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    # On met le cache pip dans le Volume pour réutiliser les wheels entre layers
    env.setdefault("PIP_CACHE_DIR", PIP_CACHE_DIR)

    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-warn-script-location",
        "--target",
        layer_dir,
    ]

    # Ajouter les extra index URLs (pour PyTorch CUDA, etc.)
    for url in index_urls:
        cmd.extend(["--extra-index-url", url])

    # Ajouter les requirements à la fin
    cmd.extend(reqs)

    _log(f"[deps] Running: {' '.join(cmd)}")
    subprocess.check_call(cmd, env=env)

    with open(marker, "w", encoding="utf-8") as f:
        f.write("ok\n")

    _log(f"[deps] Python layer ready at {layer_dir}")
    return layer_dir


def _ensure_cli_tools_installed(apt_packages: List[str]) -> None:
    """
    Installe des paquets CLI via apt dans le conteneur.
    ⚠️ C'est un cache *par conteneur* (pas un layer persistant).
    """
    pkgs = sorted({p.strip() for p in apt_packages if str(p).strip()})
    if not pkgs:
        return

    key = hashlib.sha256("\n".join(pkgs).encode("utf-8")).hexdigest()[:16]
    marker = f"/tmp/functory_apt_{key}.ok"

    if os.path.exists(marker):
        _log(f"[cli] Reusing cached apt layer {key} for pkgs={pkgs}")
        return

    _log(f"[cli] Installing CLI packages via apt: {pkgs}")
    # On passe par bash -lc pour pouvoir chaîner les commandes
    cmd = [
        "bash",
        "-lc",
        "apt-get update && "
        "DEBIAN_FRONTEND=noninteractive apt-get install -y " + " ".join(pkgs),
    ]
    subprocess.check_call(cmd)

    with open(marker, "w", encoding="utf-8") as f:
        f.write("ok\n")

    _log(f"[cli] CLI packages installed: {pkgs}")


# =====================================================
#  Core non streaming (retourne un dict final)
# =====================================================

def _run_bundle_core(
    *,
    body: Dict[str, Any],
    api_key: str,
    server_base: str,
    xsk_headers: Optional[Dict[str, str]],
) -> Dict[str, Any]:
    """
    Implémentation commune à toutes les fonctions (py39 → py313) en mode non streaming.
    Retourne un dict final avec ok/exit_code/logs_tail/meta.
    """
    xsk_headers = xsk_headers or {}

    # 1) Sanity / extraction champs
    bundle_b64 = body.get("bundle_zip_b64")
    if not bundle_b64:
        raise ValueError("run_bundle: `bundle_zip_b64` manquant dans body")

    entrypoint = body.get("entrypoint") or "main.py"
    requirements: List[str] = body.get("requirements") or []
    extra_env: Dict[str, str] = body.get("env") or {}
    declared_pyver: str = body.get("pyver") or ""

    # Optional : deps CLI apt (ex: ["ffmpeg", "imagemagick"])
    apt_packages: List[str] = body.get("cli_apt") or []

    # Optional : pip extra index URLs (ex: ["https://download.pytorch.org/whl/cu121"])
    pip_index_urls: List[str] = body.get("pip_index_urls") or []

    runtime_pyver = f"{sys.version_info.major}.{sys.version_info.minor}"

    _log("[runner] Starting Modal run_bundle_core")
    _log(f"[runner] declared pyver={declared_pyver!r} runtime_pyver={runtime_pyver!r}")
    _log(f"[runner] entrypoint={entrypoint!r}")
    if requirements:
        _log(f"[runner] requirements={requirements!r}")
    if apt_packages:
        _log(f"[runner] cli_apt={apt_packages!r}")
    if pip_index_urls:
        _log(f"[runner] pip_index_urls={pip_index_urls!r}")

    # 2) Décodage du bundle dans un dossier temporaire
    workdir = _decode_bundle_to_tmpdir(bundle_b64)
    _log(f"[runner] Bundle extracted to {workdir}")

    # 2.5) Matérialisation des fichiers d'entrée
    resolver_url = extra_env.get("SK_SHIM_RESOLVER", "").strip()
    resolver_key = extra_env.get("SK_SHIM_API_KEY", "").strip()
    materialized_files = {}
    if resolver_url:
        try:
            materialized_files = _materialize_input_files(body, resolver_url, resolver_key)
            if materialized_files:
                _log(f"[runner] Materialized {len(materialized_files)} input file(s)")
        except Exception as e:
            _log(f"[runner] Input file materialization error (non-fatal): {e}")

    # Créer le dossier de sortie pour les fichiers utilisateur
    os.makedirs(OUTPUT_ROOT, exist_ok=True)

    # 3) Construction / réutilisation du layer Python dans le Volume
    layer_dir: Optional[str] = None
    try:
        if requirements:
            layer_dir = _ensure_python_layer(runtime_pyver, requirements, pip_index_urls)
    except subprocess.CalledProcessError as e:
        _log(f"[deps] pip install failed: {e}")
        return {
            "ok": False,
            "error": f"pip install failed: {e}",
            "exit_code": e.returncode,
            "meta": {
                "runtime": "modal",
                "pyver": runtime_pyver,
                "declared_pyver": declared_pyver,
            },
        }

    # 4) (Optionnel) installation des deps CLI via apt (cache par conteneur)
    try:
        if apt_packages:
            _ensure_cli_tools_installed(apt_packages)
    except subprocess.CalledProcessError as e:
        _log(f"[cli] apt install failed: {e}")
        return {
            "ok": False,
            "error": f"apt install failed: {e}",
            "exit_code": e.returncode,
            "meta": {
                "runtime": "modal",
                "pyver": runtime_pyver,
                "declared_pyver": declared_pyver,
            },
        }

    # 5) Préparation de l'environnement du subprocess
    env = os.environ.copy()
    # Env utilisateur (prio)
    for k, v in extra_env.items():
        env[str(k)] = str(v)

    # Forcer le stdout non bufferisé
    env["PYTHONUNBUFFERED"] = "1"

    # Variables d'environnement pour les fichiers
    env["SK_MATERIAL_ROOT"] = MATERIAL_ROOT
    env["SK_OUTPUT_ROOT"] = OUTPUT_ROOT
    if materialized_files:
        env["SK_MATERIALIZED_FILES"] = json.dumps(materialized_files)

    # Injecte le layer de deps Python dans PYTHONPATH du subprocess
    if layer_dir:
        existing_pp = env.get("PYTHONPATH", "")
        if existing_pp:
            env["PYTHONPATH"] = f"{layer_dir}:{existing_pp}"
        else:
            env["PYTHONPATH"] = layer_dir
        _log(f"[deps] PYTHONPATH for subprocess = {env['PYTHONPATH']}")

    cmd = [sys.executable, entrypoint]
    _log(f"[runner] Launching subprocess: {cmd!r}")

    # 6) Lancement du script utilisateur : on stream stdout → logs Modal
    proc = subprocess.Popen(
        cmd,
        cwd=workdir,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    last_lines: List[str] = []
    assert proc.stdout is not None

    for line in proc.stdout:
        line = line.rstrip("\n")
        # Important : ce print est ce qui sera streamé côté logs Modal.
        _log(line)
        last_lines.append(line)
        # On limite l'historique en mémoire
        if len(last_lines) > 5000:
            last_lines = last_lines[-2000:]

    proc.wait()
    exit_code = proc.returncode
    ok = (exit_code == 0)

    _log(f"[runner] Subprocess finished with exit_code={exit_code}")

    # 7) Scan et upload des fichiers de sortie
    uploaded_files: List[Dict[str, Any]] = []
    if ok:
        # Extraire les infos de contexte pour l'upload
        tenant_id = extra_env.get("SK_TENANT_ID", "default")
        user_id = extra_env.get("SK_USER_ID", "00000000-0000-0000-0000-000000000000")
        run_id = extra_env.get("SK_RUN_ID", hashlib.sha256(bundle_b64[:100].encode()).hexdigest()[:16])
        output_bucket = extra_env.get("SK_OUTPUT_TARGET_BUCKET", "tmp")

        try:
            uploaded_files = _scan_and_upload_output_files(
                output_dir=OUTPUT_ROOT,
                bucket=output_bucket,
                tenant_id=tenant_id,
                user_id=user_id,
                run_id=run_id,
            )
            if uploaded_files:
                _log(f"[runner] Uploaded {len(uploaded_files)} output file(s)")
        except Exception as e:
            _log(f"[runner] Output file upload error (non-fatal): {e}")

    # 8) Résultat final renvoyé à ta gateway via modal_stream_events (non streaming)
    result: Dict[str, Any] = {
        "ok": ok,
        "exit_code": exit_code,
        "logs_tail": last_lines[-200:],  # pour debug hors streaming temps réel
        "meta": {
            "runtime": "modal",
            "pyver": runtime_pyver,
            "declared_pyver": declared_pyver,
            "app_name": APP_NAME,
            "resources": FUNCTION_RESOURCES,
        },
    }

    # Ajouter les fichiers uploadés au résultat
    if uploaded_files:
        result["uploaded"] = uploaded_files
        result["files"] = uploaded_files
        result["meta"]["uploaded_files_count"] = len(uploaded_files)

    if not ok:
        result["error"] = f"User script exited with code {exit_code}"

    return result


# =====================================================
#  Core streaming (générateur → remote_gen())
# =====================================================

# Shim Python pour appeler main() comme le cluster
MAIN_CALL_SHIM = '''
import sys, os, json, importlib, runpy, base64, hashlib, mimetypes

args_payload = sys.argv[1] if len(sys.argv) > 1 else '{}'
try:
    p = json.loads(args_payload)
    args = p.get('args', [])
    kwargs = p.get('kwargs', {})
except Exception:
    args, kwargs = [], {}

mod = os.environ.get('FUNCTORY_FUNC_MOD', 'main')
fn_name = os.environ.get('FUNCTORY_FUNC_NAME', 'main')

def _try_pack_file(x):
    if not isinstance(x, str): return None
    if not os.path.isfile(x): return None
    try:
        with open(x, 'rb') as f: data = f.read()
        ctype = mimetypes.guess_type(x)[0] or 'application/octet-stream'
        sha = hashlib.sha256(data).hexdigest()
        return {'_sk_file': {'name': os.path.basename(x), 'size': len(data), 'sha256': sha,
                'content_b64': base64.b64encode(data).decode('ascii'), 'source_path': x, 'content_type': ctype}}
    except Exception: return None

def _pack_ret(x):
    r = _try_pack_file(x)
    if r is not None: return r
    if isinstance(x, (list, tuple)): return [_pack_ret(v) for v in x]
    if isinstance(x, dict):
        if '_sk_file' in x or '_sk_file_ref' in x: return x
        return {k: _pack_ret(v) for k, v in x.items()}
    return x

def _convert_filepaths_to_path(fn, kwargs):
    """Convertit les paramètres typés FilePath en objets Path."""
    from pathlib import Path
    hints = getattr(fn, '__annotations__', {})
    for param_name, hint in hints.items():
        # Récupérer le nom du type (gère les forward references et types directs)
        hint_name = getattr(hint, '__name__', None) or str(hint)
        if 'FilePath' in hint_name and param_name in kwargs and isinstance(kwargs[param_name], str):
            kwargs[param_name] = Path(kwargs[param_name])
    return kwargs

def _load_and_call(mod, fn_name, a, k):
    try:
        m = importlib.import_module(mod)
        fn = getattr(m, fn_name, None)
        if not callable(fn): raise AttributeError('function not found')
        k = _convert_filepaths_to_path(fn, k)
        return fn(*a, **k)
    except (ModuleNotFoundError, AttributeError):
        path = mod if mod.endswith('.py') else mod + '.py'
        if not os.path.exists(path): raise
        ns = runpy.run_path(path, run_name='__main__')
        fn = ns.get(fn_name)
        if not callable(fn): raise
        k = _convert_filepaths_to_path(fn, k)
        return fn(*a, **k)

ret = _load_and_call(mod, fn_name, args, kwargs)
ret = _pack_ret(ret)
print(json.dumps({'_sk_func_return': ret}, ensure_ascii=False, default=str), flush=True)
'''


def _run_bundle_core_streaming(
    *,
    body: Dict[str, Any],
    api_key: str,
    server_base: str,
    xsk_headers: Optional[Dict[str, str]],
) -> Generator[Dict[str, Any], None, None]:
    """
    Variante streaming de _run_bundle_core :
    - yield des événements au fur et à mesure (stage/log/result)
    - Support only_main mode pour appeler main() avec args/kwargs (comme le cluster)
    """
    xsk_headers = xsk_headers or {}

    # 1) Sanity / extraction champs
    bundle_b64 = body.get("bundle_zip_b64")
    if not bundle_b64:
        raise ValueError("run_bundle_stream: `bundle_zip_b64` manquant dans body")

    entrypoint = body.get("entrypoint") or "main.py"

    # Support les deux formats: "requirements" (liste) ou "reqs" (string)
    requirements: List[str] = body.get("requirements") or []
    if not requirements:
        reqs_str = body.get("reqs", "")
        if isinstance(reqs_str, str) and reqs_str.strip():
            requirements = [r.strip() for r in reqs_str.split() if r.strip()]
        elif isinstance(reqs_str, list):
            requirements = reqs_str

    extra_env: Dict[str, str] = body.get("env") or {}
    declared_pyver: str = body.get("pyver") or ""

    # Mode only_main: appeler main() avec args/kwargs
    only_main: bool = body.get("only_main", False)
    main_args: List[Any] = body.get("main_args", [])
    main_kwargs: Dict[str, Any] = body.get("main_kwargs", {})

    apt_packages: List[str] = body.get("cli_apt") or []

    # Optional : pip extra index URLs (ex: ["https://download.pytorch.org/whl/cu121"])
    pip_index_urls: List[str] = body.get("pip_index_urls") or []

    runtime_pyver = f"{sys.version_info.major}.{sys.version_info.minor}"

    meta = {
        "runtime": "modal",
        "pyver": runtime_pyver,
        "declared_pyver": declared_pyver,
        "app_name": APP_NAME,
        "resources": FUNCTION_RESOURCES,
    }

    # Événement initial
    yield {
        "type": "stage",
        "stage": "starting",
        "entrypoint": entrypoint,
        "requirements": requirements,
        "cli_apt": apt_packages,
        "pip_index_urls": pip_index_urls,
        "meta": meta,
    }

    _log("[runner-stream] Starting Modal run_bundle_core_streaming")
    _log(f"[runner-stream] declared pyver={declared_pyver!r} runtime_pyver={runtime_pyver!r}")
    _log(f"[runner-stream] entrypoint={entrypoint!r}")
    if requirements:
        _log(f"[runner-stream] requirements={requirements!r}")
    if apt_packages:
        _log(f"[runner-stream] cli_apt={apt_packages!r}")
    if pip_index_urls:
        _log(f"[runner-stream] pip_index_urls={pip_index_urls!r}")

    # 2) Décodage du bundle
    workdir = _decode_bundle_to_tmpdir(bundle_b64)
    _log(f"[runner-stream] Bundle extracted to {workdir}")

    # 2.5) Matérialisation des fichiers d'entrée
    # Pour les fichiers presigned (format API Gateway), on n'a PAS besoin du resolver
    # On matérialise toujours car les URLs presigned sont incluses dans main_kwargs
    resolver_url = extra_env.get("SK_SHIM_RESOLVER", "").strip()
    resolver_key = extra_env.get("SK_SHIM_API_KEY", "").strip()

    # Matérialisation des fichiers d'entrée
    materialized_files = {}
    try:
        materialized_files = _materialize_input_files(body, resolver_url, resolver_key)
        if materialized_files:
            _log(f"[runner-stream] Materialized {len(materialized_files)} input file(s)")
    except Exception as e:
        _log(f"[runner-stream] Input file materialization error (non-fatal): {e}")

    # Créer le dossier de sortie pour les fichiers utilisateur
    os.makedirs(OUTPUT_ROOT, exist_ok=True)

    # 3) Layer Python
    layer_dir: Optional[str] = None
    try:
        if requirements:
            layer_dir = _ensure_python_layer(runtime_pyver, requirements, pip_index_urls)
    except subprocess.CalledProcessError as e:
        _log(f"[deps-stream] pip install failed: {e}")
        result = {
            "ok": False,
            "error": f"pip install failed: {e}",
            "exit_code": e.returncode,
            "meta": meta,
        }
        # On yield directement le résultat final
        yield {"type": "result", "result": result}
        return

    # 4) apt packages
    try:
        if apt_packages:
            _ensure_cli_tools_installed(apt_packages)
    except subprocess.CalledProcessError as e:
        _log(f"[cli-stream] apt install failed: {e}")
        result = {
            "ok": False,
            "error": f"apt install failed: {e}",
            "exit_code": e.returncode,
            "meta": meta,
        }
        yield {"type": "result", "result": result}
        return

    # 5) Environnement subprocess
    env = os.environ.copy()
    for k, v in extra_env.items():
        env[str(k)] = str(v)

    env["PYTHONUNBUFFERED"] = "1"

    # Variables d'environnement pour les fichiers
    env["SK_MATERIAL_ROOT"] = MATERIAL_ROOT
    env["SK_OUTPUT_ROOT"] = OUTPUT_ROOT
    if materialized_files:
        env["SK_MATERIALIZED_FILES"] = json.dumps(materialized_files)

    if layer_dir:
        existing_pp = env.get("PYTHONPATH", "")
        if existing_pp:
            env["PYTHONPATH"] = f"{layer_dir}:{existing_pp}"
        else:
            env["PYTHONPATH"] = layer_dir
        _log(f"[deps-stream] PYTHONPATH for subprocess = {env['PYTHONPATH']}")

    # 6) Construire la commande selon le mode
    function_return = None

    if only_main:
        # Mode cluster: utiliser le shim pour appeler main() avec args/kwargs
        ep = entrypoint
        if ep.endswith(".py"):
            mod = ep[:-3].replace("/", ".").replace("\\", ".")
        else:
            mod = ep.replace("/", ".").replace("\\", ".")
        fn = "main"

        # 🆕 Remplacer les chemins logiques par les chemins matérialisés dans main_kwargs
        effective_kwargs = main_kwargs
        if materialized_files:
            effective_kwargs = _replace_paths_in_kwargs(main_kwargs, materialized_files)
            _log(f"[runner-stream] Replaced FilePath in kwargs: {main_kwargs} -> {effective_kwargs}")

        args_payload = json.dumps({"args": main_args, "kwargs": effective_kwargs})
        _log(f"[runner-stream] [FUNC DEBUG] args_payload len={len(args_payload)} head={args_payload[:80]!r}")

        env["FUNCTORY_FUNC_MOD"] = mod
        env["FUNCTORY_FUNC_NAME"] = fn

        cmd = [sys.executable, "-c", MAIN_CALL_SHIM, args_payload]
        _log(f"[runner-stream] Launching shim: call {mod}:{fn}(...)")
    else:
        # Mode historique: exécuter le script directement
        cmd = [sys.executable, entrypoint]
        _log(f"[runner-stream] Launching subprocess: {cmd!r}")

    yield {
        "type": "stage",
        "stage": "running",
        "meta": meta,
    }

    proc = subprocess.Popen(
        cmd,
        cwd=workdir,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    last_lines: List[str] = []
    assert proc.stdout is not None

    for line in proc.stdout:
        line = line.rstrip("\n")
        last_lines.append(line)
        if len(last_lines) > 5000:
            last_lines = last_lines[-2000:]

        # Détecter la ligne de retour _sk_func_return (ne pas l'émettre aux clients)
        is_func_ret = False
        try:
            ls = line.lstrip()
            is_func_ret = ls.startswith('{"_sk_func_return"') or ls.startswith("{'_sk_func_return'")
            if is_func_ret:
                try:
                    obj = json.loads(line.strip())
                    if isinstance(obj, dict) and "_sk_func_return" in obj:
                        function_return = obj["_sk_func_return"]
                except Exception:
                    pass
        except Exception:
            pass

        _log(line)

        # 🔥 Émettre les prints utilisateur (pas les lignes _sk_func_return)
        if not is_func_ret:
            yield {
                "type": "log",
                "line": line,
                "meta": meta,
            }

    proc.wait()
    exit_code = proc.returncode
    ok = (exit_code == 0)

    _log(f"[runner-stream] Subprocess finished with exit_code={exit_code}")

    # 6) Scan et upload des fichiers de sortie
    _log(f"[runner-stream] === OUTPUT FILE SCAN START ===")
    _log(f"[runner-stream] OUTPUT_ROOT = {OUTPUT_ROOT}")
    _log(f"[runner-stream] OUTPUT_ROOT exists = {os.path.exists(OUTPUT_ROOT)}")
    if os.path.exists(OUTPUT_ROOT):
        try:
            files_in_output = list(os.listdir(OUTPUT_ROOT))
            _log(f"[runner-stream] Files in OUTPUT_ROOT: {files_in_output}")
        except Exception as e:
            _log(f"[runner-stream] Error listing OUTPUT_ROOT: {e}")

    uploaded_files: List[Dict[str, Any]] = []
    if ok:
        tenant_id = extra_env.get("SK_TENANT_ID", "default")
        user_id = extra_env.get("SK_USER_ID", "00000000-0000-0000-0000-000000000000")
        run_id = extra_env.get("SK_RUN_ID", hashlib.sha256(bundle_b64[:100].encode()).hexdigest()[:16])
        output_bucket = extra_env.get("SK_OUTPUT_TARGET_BUCKET", "tmp")

        _log(f"[runner-stream] Scanning output with: tenant={tenant_id}, user={user_id}, run={run_id}, bucket={output_bucket}")

        try:
            uploaded_files = _scan_and_upload_output_files(
                output_dir=OUTPUT_ROOT,
                bucket=output_bucket,
                tenant_id=tenant_id,
                user_id=user_id,
                run_id=run_id,
            )
            _log(f"[runner-stream] Uploaded {len(uploaded_files)} output file(s)")
            for f in uploaded_files:
                _log(f"[runner-stream]   -> {f.get('name') or f.get('_sk_file', {}).get('name', 'unknown')}")
        except Exception as e:
            import traceback
            _log(f"[runner-stream] Output file upload error (non-fatal): {e}")
            _log(f"[runner-stream] Traceback: {traceback.format_exc()}")

    result: Dict[str, Any] = {
        "ok": ok,
        "exit_code": exit_code,
        "logs_tail": last_lines[-200:],
        "meta": meta,
    }

    # Ajouter les fichiers uploadés au résultat
    if uploaded_files:
        result["uploaded"] = uploaded_files
        result["files"] = uploaded_files
        result["meta"]["uploaded_files_count"] = len(uploaded_files)

    # 🎯 Ajouter function_return au meta (comme le cluster)
    if function_return is not None:
        result["meta"]["function_return"] = function_return

    if not ok:
        result["error"] = f"User script exited with code {exit_code}"

    # 🎯 Dernier événement : résultat global
    yield {
        "type": "result",
        "result": result,
    }


# =====================================================
#  Images par version de Python
# =====================================================

def _make_base_image(py_version: str) -> modal.Image:
    """
    Image de base pour une version Python donnée.
    - Debian slim
    - Outils systèmes courants (git, curl, ffmpeg, build-essential)
    - pip / wheel / setuptools à jour
    - boto3 pour l'upload S3/MinIO
    NOTE: v4 - 2025-12-07 - force rebuild to pick up DEBUG logs and output file fixes
    """
    return (
        modal.Image.debian_slim(python_version=py_version)
        .apt_install(
            # Réseau / outils de base
            "git",
            "curl",
            "wget",
            "ca-certificates",
            # CLI archive
            "unzip",
            "zip",
            # Multimédia / image / PDF
            "ffmpeg",
            "imagemagick",
            "poppler-utils",
            # Build toolchain pour wheels pip
            "build-essential",
        )
        .pip_install("pip", "setuptools", "wheel", "boto3", "requests", "urllib3")  # v4: force rebuild 2025-12-07
    )


IMAGE_PY39 = _make_base_image("3.9")
IMAGE_PY310 = _make_base_image("3.10")
IMAGE_PY311 = _make_base_image("3.11")
IMAGE_PY312 = _make_base_image("3.12")

# ⚠️ Alias provisoire : tant que Modal ne fournit pas officiellement une image 3.13,
# on réutilise l'image 3.12 pour run_bundle_py313.
IMAGE_PY313 = IMAGE_PY312


# =====================================================
#  Fonctions Modal par version de Python (non streaming)
# =====================================================

# 🔹 Alias "par défaut" → tu peux garder MODAL_SDK_FN_NAME sur celle-ci
@app.function(image=IMAGE_PY311, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Runner par défaut (Python 3.11) non streaming.
    """
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY39, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle_py39(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY310, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle_py310(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY311, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle_py311(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY312, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle_py312(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY313, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def run_bundle_py313(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return _run_bundle_core(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


# =====================================================
#  Fonctions Modal par version de Python (STREAMING)
# =====================================================

@app.function(image=IMAGE_PY311, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    """
    Runner par défaut (Python 3.11) en mode streaming (remote_gen).
    """
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY39, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle_py39(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY310, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle_py310(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY311, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle_py311(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY312, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle_py312(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )


@app.function(image=IMAGE_PY313, volumes={DEPS_MOUNT_PATH: DEPS_VOLUME}, **FUNCTION_RESOURCES)
def stream_bundle_py313(
    body: Dict[str, Any],
    api_key: str = "",
    server_base: str = "",
    xsk_headers: Optional[Dict[str, str]] = None,
) -> Generator[Dict[str, Any], None, None]:
    yield from _run_bundle_core_streaming(
        body=body,
        api_key=api_key,
        server_base=server_base,
        xsk_headers=xsk_headers,
    )
