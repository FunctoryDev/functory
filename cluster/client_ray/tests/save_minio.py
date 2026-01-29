#!/usr/bin/env python3
# run_s3_save_test.py — test e2e de la sauvegarde d'un fichier retourné vers MinIO/S3
# Prérequis:
#   - Ray cluster accessible (même config que tes autres tests)
#   - Variables AWS_* pour MinIO (chargées depuis .env à la racine)
#   - Le bucket choisi doit exister (on le crée si besoin)

import os
import sys
import json
import tempfile
import pathlib
import urllib.request

# --- Import du client, même style que run_hardcoded.py ---
HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)
from functory_ray_client import FunctoryRayClient  # noqa: E402

# --- Charger .env à la racine du repo ---
from dotenv import load_dotenv  # noqa: E402
env_path = pathlib.Path(".env")
load_dotenv(env_path)


# ---------- Configuration Ray/Functory ----------
def _build_client() -> FunctoryRayClient:
    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="",           # aucune dep nécessaire
        publish_after_run=False,   # inutile ici
        publish_mode="none",
        cleanup=True,
        auto_init_ray=True,
    )


# ---------- Checks & helpers S3 ----------
def _check_env() -> None:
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
    bucket = (os.environ.get("DEFAULT_BUCKET") or "").strip()
    if not bucket:
        try:
            mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
            if "public" in mappings and mappings["public"].get("bucket"):
                bucket = mappings["public"]["bucket"]
        except Exception:
            pass
    return bucket or "uploads"


def _ensure_bucket_exists(bucket: str) -> None:
    """Crée le bucket si absent (compatible MinIO/S3)."""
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


# ---------- Extraction de descripteurs s3file dans un retour arbitraire ----------
def _collect_s3files(obj):
    found = []
    def walk(x):
        if isinstance(x, dict):
            if x.get("_type") == "s3file" and "bucket" in x and "key" in x:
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


# ---------- Vérification présigned URL ----------
def _assert_presigned_download(desc, expect_snippet: str):
    url = desc.get("presigned_url")
    if not url:
        print("[WARN] pas de presigned_url dans le descripteur — skip GET test.")
        return
    with urllib.request.urlopen(url, timeout=20) as r:
        body = r.read()
    text = body.decode("utf-8", errors="replace")
    if expect_snippet not in text:
        raise AssertionError("Le contenu téléchargé ne correspond pas à l'artefact attendu.")


# ---------- Test principal ----------
def main() -> None:
    _check_env()
    bucket = _target_bucket()
    _ensure_bucket_exists(bucket)

    client = _build_client()
    bundle_dir = _make_bundle_dir()

    print(f"[TEST] Bundle: {bundle_dir}")
    print(f"[TEST] Bucket ciblé (attendu): {bucket}")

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

    # 1) On doit retrouver au moins un descripteur S3
    s3descs = _collect_s3files(freturn)
    if not s3descs and not uploaded:
        print("[FAIL] Aucun descripteur s3 trouvé dans function_return ni meta.uploaded_files.")
        print("function_return:", json.dumps(freturn, indent=2, ensure_ascii=False))
        sys.exit(1)

    # 2) Préférer les descripteurs s3file transformés dans function_return
    if s3descs and s3descs[0].get("_type") == "s3file":
        desc = s3descs[0]
    elif uploaded:
        desc = uploaded[0]
    else:
        print("[FAIL] Retour non transformé (encore _sk_file/_sk_file_ref).")
        print("function_return:", json.dumps(freturn, indent=2, ensure_ascii=False))
        sys.exit(1)

    print("--- S3 DESCRIPTOR ---")
    print(json.dumps(desc, indent=2, ensure_ascii=False))

    # 3) Bucket/key attendus & téléchargement via presigned URL
    if desc.get("bucket") != bucket:
        print(f"[WARN] bucket retourné={desc.get('bucket')} ≠ bucket attendu={bucket} "
              "(ok si DEFAULT_BUCKET/MAPPINGS_JSON différents).")

    try:
        _assert_presigned_download(desc, "id,name,score")
    except Exception as e:
        print("[FAIL] Téléchargement via presigned_url invalide ou contenu inattendu:", e)
        sys.exit(1)

    print("[OK] Fichier retourné uploadé et accessible via presigned URL.")
    print("      s3://{}/{}".format(desc.get("bucket"), desc.get("key")))
    if desc.get("presigned_url"):
        print("      presigned_url:", desc.get("presigned_url"))


if __name__ == "__main__":
    main()
