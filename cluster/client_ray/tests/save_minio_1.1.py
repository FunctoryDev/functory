#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# run_s3_save_test.py — test e2e de la sauvegarde d'un fichier retourné vers MinIO/S3
# Prérequis:
#   - Ray cluster accessible (même config que tes autres tests)
#   - Variables AWS_* pour MinIO (chargées depuis .env à la racine)
#   - Le bucket choisi doit exister (on le crée si besoin si on tombe en fallback S3)
#
# Cette version hardcode les infos backend/API et les pousse dans l'env
# pour que le client les propage au worker et que l'uploader client utilise l'API.

import os
import sys
import json
import tempfile
import pathlib
import urllib.request
import urllib.error

# ===================== HARDCODED BACKEND/AUTH/CLASSIFICATION =====================
# ⚠️ Remplace API_BASE et API_KEY par tes valeurs réelles
API_BASE = "http://127.0.0.1:8000"     # ex: "https://api.functory.local"
API_KEY  = "sk_test_replace_me"        # ta clé API (Bearer)

# Pour le classement dans ton arbo standard côté API:
OUTPUT_ASSET_KIND  = "job_output"      # ex: user_upload | job_input | job_output | doc | ...
OUTPUT_TARGET      = "tmp"         # "public" | "private" | "tmp" | None
OUTPUT_OWNER_ID    = "56aed02d-f96e-4abb-8268-1435c02950ab"  # logique: ex id fonction/run/utilisateur

# Ces 2 identifiants SONT DONNÉS À TITRE D’INFO SEULEMENT.
# On ne les transmet PAS: le serveur les déduit depuis l'API key.
TENANT_ID_INFO = "89658391-f3a9-45d7-b97c-9fd62e01f4d6"
USER_ID_INFO   = "56aed02d-f96e-4abb-8268-1435c02950ab"
# =================================================================================

# --- Import du client, même style que run_hardcoded.py ---
HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)
from functory_ray_client import FunctoryRayClient  # noqa: E402

# --- Charger .env à la racine du repo (pour AWS_* / MinIO notamment) ---
from dotenv import load_dotenv  # noqa: E402
env_path = pathlib.Path(".env")
load_dotenv(env_path)


# ---------- Configuration Ray/Functory ----------
def _build_client() -> FunctoryRayClient:
    # --- PROPAGER TENANT/USER AU WORKER POUR LA CLE S3 ---
    os.environ["SK_TENANT_ID"] = "89658391-f3a9-45d7-b97c-9fd62e01f4d6"
    os.environ["SK_USER_ID"]   = "56aed02d-f96e-4abb-8268-1435c02950ab"

    # --- backend/API hardcodés (déjà présents chez toi) ---
    os.environ["SK_BACKEND_BASE"] = API_BASE.rstrip("/")
    os.environ["SK_API_KEY"] = API_KEY
    os.environ["SK_OUTPUT_ASSET_KIND"] = OUTPUT_ASSET_KIND
    if OUTPUT_TARGET:
        os.environ["SK_OUTPUT_TARGET_BUCKET"] = OUTPUT_TARGET
    if OUTPUT_OWNER_ID:
        os.environ["SK_OUTPUT_OWNER_ID"] = OUTPUT_OWNER_ID

    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="",
        publish_after_run=False,
        publish_mode="none",
        cleanup=True,
        auto_init_ray=True,
    )


# ---------- Checks & helpers S3 ----------
def _check_env() -> None:
    """
    Vérifie les variables MinIO/S3 côté client.
    Elles peuvent servir au fallback (upload direct S3) et pour tester la presigned URL.
    """
    missing = []
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(k):
            missing.append(k)
    if not (os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("AWS_ENDPOINT_URL")):
        missing.append("AWS_ENDPOINT_URL_S3 (ou AWS_ENDPOINT_URL)")
    if missing:
        raise SystemExit(
            "[ENV ERROR] Variables manquantes pour MinIO/S3: "
            + ", ".join(missing)
            + "\nExemple:\n"
            + "  export AWS_ACCESS_KEY_ID=your-minio-user\n"
            + "  export AWS_SECRET_ACCESS_KEY=your-secret-key\n"
            + "  export AWS_ENDPOINT_URL_S3=http://localhost:9000\n"
            + "  export AWS_REGION=us-east-1\n"
            + "  export AWS_S3_FORCE_PATH_STYLE=true\n"
            + "  export DEFAULT_BUCKET=uploads\n"
        )


def _target_bucket() -> str:
    """
    Sert uniquement au fallback S3: on choisit un bucket local par défaut.
    Avec l'API, c'est le serveur qui décide réellement (et crée si besoin).
    """
    bucket = (os.environ.get("DEFAULT_BUCKET") or "").strip()
    if not bucket:
        try:
            mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
            if "public" in mappings and mappings["public"].get("bucket"):
                bucket = mappings["public"]["bucket"]
        except Exception:
            pass
    return bucket or "tmp"


def _ensure_bucket_exists(bucket: str) -> None:
    """Crée le bucket si absent (utile en fallback)."""
    try:
        import boto3
        from botocore.client import Config
        endpoint = os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("AWS_ENDPOINT_URL")
        region   = os.environ.get("AWS_REGION", "us-east-1")
        force_path = str(os.environ.get("AWS_S3_FORCE_PATH_STYLE", "true")).lower() == "true"
        s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
            config=Config(signature_version="s3v4",
                          s3={"addressing_style": "path" if force_path else "auto"})
        )
        try:
            s3.head_bucket(Bucket=bucket)
        except Exception:
            try:
                s3.create_bucket(Bucket=bucket)
            except Exception:
                s3.create_bucket(
                    Bucket=bucket,
                    CreateBucketConfiguration={"LocationConstraint": region}
                )
    except Exception as e:
        raise SystemExit(f"[ENV ERROR] boto3 indisponible ou endpoint invalide: {e}")


# ---------- Bundle à exécuter (crée + retourne un CSV) ----------
CSV_TEXT = "id,name,score\n1,Alice,95\n2,Bob,88\n3,Charlie,72\n"

def _make_bundle_dir() -> str:
    """Crée un dossier temporaire avec un main.py qui écrit un CSV et retourne Path."""
    tmpdir = tempfile.mkdtemp(prefix="sk_s3_return_")
    main_py = pathlib.Path(tmpdir) / "main.py"
    main_py.write_text(
        "from pathlib import Path\n"
        "def main():\n"
        "    p = Path('artifact.csv')\n"
        f"    p.write_text({CSV_TEXT!r}, encoding='utf-8')\n"
        "    return p\n",
        encoding="utf-8"
    )
    return tmpdir


# ---------- Extraction de descripteurs dans un retour arbitraire ----------
def _collect_descriptors(obj):
    """
    Retourne la 1ère occurrence pertinente dans (file_asset | s3file | _sk_file | _sk_file_ref).
    """
    found = []

    def walk(x):
        if isinstance(x, dict):
            t = x.get("_type")
            if t in ("file_asset", "s3file"):
                found.append(x); return
            if "_sk_file" in x or "_sk_file_ref" in x:
                found.append(x); return
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)

    walk(obj)
    return found


# ---------- Vérification download ----------
def _download_via_presigned(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()

def _download_via_api(download_endpoint: str, api_base: str, api_key: str) -> bytes:
    """
    Appelle GET /files/{file_id}/download (auth) -> {url: presigned}
    puis télécharge le contenu.
    """
    req = urllib.request.Request(
        download_endpoint if download_endpoint.startswith("http")
        else f"{api_base.rstrip('/')}{download_endpoint}",
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "X-API-Key": api_key,
        }
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read().decode("utf-8")
    try:
        obj = json.loads(data)
        url = obj.get("url")
        if not url:
            raise ValueError("missing 'url' in download response")
    except Exception as e:
        raise RuntimeError(f"Bad download response: {e}")
    return _download_via_presigned(url)


def _assert_download_and_content(desc, expect_snippet: str):
    """
    Supporte:
      - file_asset: utiliser download_endpoint (auth) -> presigned
      - s3file: utiliser presigned_url directement (si présent), sinon skip
    """
    t = desc.get("_type")
    if t == "file_asset":
        dl = (desc.get("download_endpoint") or "").strip()
        if not dl:
            raise AssertionError("file_asset sans download_endpoint.")
        body = _download_via_api(dl, API_BASE, API_KEY)
        text = body.decode("utf-8", errors="replace")
        if expect_snippet not in text:
            raise AssertionError("Contenu inattendu via download_endpoint/presigned URL.")
        return

    if t == "s3file":
        url = (desc.get("presigned_url") or "").strip()
        if not url:
            print("[WARN] s3file sans presigned_url — test GET ignoré (ok si presign désactivé).")
            return
        body = _download_via_presigned(url)
        text = body.decode("utf-8", errors="replace")
        if expect_snippet not in text:
            raise AssertionError("Contenu inattendu via presigned_url (s3file).")
        return

    if "_sk_file" in desc or "_sk_file_ref" in desc:
        raise AssertionError("Retour non transformé (_sk_file/_sk_file_ref) — uploader client/API non appliqué ?")

    raise AssertionError("Descripteur inconnu.")


# ---------- Test principal ----------
def main() -> None:
    # MinIO/S3 pour fallback + test de presigned URL
    _check_env()
    bucket = _target_bucket()
    _ensure_bucket_exists(bucket)

    client = _build_client()
    bundle_dir = _make_bundle_dir()

    print(f"[TEST] Bundle: {bundle_dir}")
    print(f"[TEST] Fallback bucket (si upload direct S3): {bucket}")
    print(f"[TEST] API_BASE={API_BASE} | OUTPUT_KIND={OUTPUT_ASSET_KIND} | TARGET={OUTPUT_TARGET} | OWNER_ID={OUTPUT_OWNER_ID}")

    # Exécute main() du bundle (retournera Path('artifact.csv'))
    out = client.submit_main_bundle(
        bundle_dir,
        entrypoint="main.py",
        stream=False,           # passe à True si tu veux voir les events
        pyver="3.11.11",
        reqs="",                # aucune dep
    )

    print("--- RESULT ---")
    print(out.get("result", ""))

    print("--- LOGS ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        err = out.get("error") or "Unknown error"
        print(err)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)

    meta = out.get("meta") or {}
    freturn = meta.get("function_return")
    uploaded = meta.get("uploaded_files") or []

    # 1) On doit retrouver un descripteur transformé (file_asset ou s3file)
    descs = _collect_descriptors(freturn)
    desc = None
    if descs:
        desc = descs[0]
    elif uploaded:
        # certains clients mettent aussi un miroir dans meta.uploaded_files
        desc = uploaded[0]

    if not desc:
        print("[FAIL] Aucun descripteur trouvé (file_asset/s3file) ni dans function_return ni meta.uploaded_files.")
        print("function_return:", json.dumps(freturn, indent=2, ensure_ascii=False))
        sys.exit(1)

    print("--- DESCRIPTOR ---")
    print(json.dumps(desc, indent=2, ensure_ascii=False))

    # 2) Téléchargement + vérification contenu
    try:
        _assert_download_and_content(desc, "id,name,score")
    except Exception as e:
        print("[FAIL] Téléchargement ou contenu inattendu:", e)
        sys.exit(1)

    # 3) Affichage récap
    bucket_print = desc.get("bucket")
    key_print = desc.get("key")
    if bucket_print and key_print:
        print("[OK] Fichier uploadé et accessible.")
        print("      s3://{}/{}".format(bucket_print, key_print))
    else:
        print("[OK] Fichier uploadé via API (file_asset).")
        if desc.get("download_endpoint"):
            print("      download_endpoint:", desc.get("download_endpoint"))
        if desc.get("share_endpoint"):
            print("      share_endpoint:", desc.get("share_endpoint"))
    if desc.get("presigned_url"):
        print("      presigned_url:", desc.get("presigned_url"))


if __name__ == "__main__":
    main()
