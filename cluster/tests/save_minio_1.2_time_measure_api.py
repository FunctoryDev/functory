#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# run_s3_save_test_api.py — test e2e via API Gateway (upload retour MinIO/S3)
#
# MàJ :
#  - utilise /gateway/submit pour les deux modes (SSE et non-stream)
#  - ajoute les headers X-SK-Tenant-Id / X-SK-User-Id (+ optionnel X-SK-Output-Target)
#  - corrige le "unknown-tenant/unknown-user"

import os
import sys
import io
import json
import time
import base64
import zipfile
import tempfile
import pathlib
import hashlib
import argparse
import urllib.request
import urllib.error
from typing import Dict, Any, Optional, Tuple, List

import requests

# ===================== CONFIG PAR DÉFAUT (surchageable via CLI) =====================
API_BASE_DEF = "http://localhost:8787"
API_KEY_DEF  = "replace_me"

# Valeurs fournies
TENANT_ID_INFO = "89658391-f3a9-45d7-b97c-9fd62e01f4d6"
USER_ID_INFO   = "56aed02d-f96e-4abb-8268-1435c02950ab"

# =============================== HTTP HELPERS ======================================
def _headers(api_key: str,
             accept: str = "application/json",
             tenant_id: Optional[str] = None,
             user_id: Optional[str] = None,
             output_target: Optional[str] = None) -> Dict[str, str]:
    h = {
        "X-API-Key": api_key or "",
        "Accept": accept,
        "Content-Type": "application/json",
    }
    if tenant_id:
        h["X-SK-Tenant-Id"] = tenant_id
    if user_id:
        h["X-SK-User-Id"] = user_id
    if output_target:
        h["X-SK-Output-Target"] = output_target  # ex: "tmp" | "public" | "private" | "<bucket>"
    return h

# ========================= BUNDLE (main.py qui rend 100 MiB) =======================
def _make_bundle_dir() -> str:
    tmpdir = tempfile.mkdtemp(prefix="sk_s3_return_")
    main_py = pathlib.Path(tmpdir) / "main.py"
    main_py.write_text(
        "from pathlib import Path\n"
        "import os, time\n"
        "def main():\n"
        "    p = Path('artifact_100mb.bin')\n"
        "    size = 100 * 1024 * 1024  # 100 MiB\n"
        "    chunk = 1024 * 1024       # 1 MiB\n"
        "    print(f\"[GEN] creating {size//(1024*1024)} MiB file at: {p.resolve()}\")\n"
        "    t0 = time.perf_counter()\n"
        "    written = 0\n"
        "    report_step = 10 * 1024 * 1024  # 10 MiB\n"
        "    next_report = report_step\n"
        "    with p.open('wb') as f:\n"
        "        remaining = size\n"
        "        while remaining > 0:\n"
        "            n = chunk if remaining >= chunk else remaining\n"
        "            f.write(os.urandom(n))\n"
        "            remaining -= n\n"
        "            written += n\n"
        "            if written >= next_report:\n"
        "                print(f\"[GEN] wrote {written//(1024*1024)} MiB / {size//(1024*1024)} MiB\")\n"
        "                next_report += report_step\n"
        "    dt = time.perf_counter() - t0\n"
        "    print(f\"[GEN] done: {p.name} size={p.stat().st_size} bytes in {dt:.3f}s\")\n"
        "    return p\n",
        encoding="utf-8"
    )
    return tmpdir

def _zipdir_b64(dir_path: str) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        root = pathlib.Path(dir_path)
        for p in root.rglob("*"):
            if p.is_file():
                z.write(p, arcname=str(p.relative_to(root)))
    return base64.b64encode(buf.getvalue()).decode("ascii")

# ===================== TÉLÉCHARGEMENT & VÉRIFICATIONS ===========================
def _download_via_presigned(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as r:
        return r.read()

def _download_via_api(download_endpoint: str, api_base: str, api_key: str) -> bytes:
    req = urllib.request.Request(
        download_endpoint if download_endpoint.startswith("http")
        else f"{api_base.rstrip('/')}{download_endpoint}",
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "X-API-Key": api_key,
        }
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read().decode("utf-8")
    try:
        obj = json.loads(data)
        url = obj.get("url")
        if not url:
            raise ValueError("missing 'url' in download response")
    except Exception as e:
        raise RuntimeError(f"Bad download response: {e}")
    return _download_via_presigned(url)

def _download_bytes_from_desc(desc: Dict[str, Any], api_base: str, api_key: str) -> bytes:
    t = desc.get("_type")
    if t == "file_asset":
        dl = (desc.get("download_endpoint") or "").strip()
        if not dl:
            raise AssertionError("file_asset sans download_endpoint.")
        return _download_via_api(dl, api_base, api_key)
    if t == "s3file":
        url = (desc.get("presigned_url") or "").strip()
        if not url:
            print("[WARN] s3file sans presigned_url — test GET ignoré.")
            return b""
        return _download_via_presigned(url)
    if "_sk_file" in desc or "_sk_file_ref" in desc:
        raise AssertionError("Retour non transformé (_sk_file/_sk_file_ref) — uploader côté serveur non appliqué ?")
    raise AssertionError("Descripteur inconnu.")

def _assert_download_size_sha(desc: Dict[str, Any], api_base: str, api_key: str,
                              expected_size: Optional[int] = None,
                              expected_sha256: Optional[str] = None):
    blob = _download_bytes_from_desc(desc, api_base, api_key)
    if expected_size is not None and len(blob) != expected_size:
        raise AssertionError(f"Taille inattendue: got {len(blob)} bytes, expected {expected_size} bytes.")
    if expected_sha256:
        h = hashlib.sha256(blob).hexdigest()
        if h.lower() != str(expected_sha256).lower():
            raise AssertionError(f"SHA-256 mismatch: got {h}, expected {expected_sha256}.")

# ============================ UTIL RESULT ANALYSIS =============================
def _collect_descriptors(obj: Any) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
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

# ============================== SUBMIT (NON-STREAM) ===========================
def submit_non_stream(api_base: str, api_key: str, bundle_zip_b64: str,
                      pyver: str, reqs: str,
                      tenant_id: Optional[str], user_id: Optional[str],
                      output_target: Optional[str]) -> Dict[str, Any]:
    # ⚠️ On passe désormais par /gateway/submit (pas /submit-main-bundle)
    url = f"{api_base.rstrip('/')}/gateway/submit"
    body = {
        "bundle_zip_b64": bundle_zip_b64,
        "entrypoint": "main.py",
        "pyver": pyver,
        "reqs": reqs,
        "only_main": True,
        # Optionnel: "publish_mode": "explicit+sqsh", "force_publish": False,
        # Optionnel aussi: body.output si tu veux doubler avec le corps
        # "output": {"tenant_id": tenant_id, "user_id": user_id, "target": output_target},
    }
    t0 = time.perf_counter()
    r = requests.post(
        url,
        headers=_headers(api_key, accept="application/json",
                         tenant_id=tenant_id, user_id=user_id, output_target=output_target),
        data=json.dumps(body),
        timeout=1800
    )
    r.raise_for_status()
    res = r.json()
    res["_client_submit_e2e_s"] = time.perf_counter() - t0
    return res

# ================================ SUBMIT (SSE) =================================
def submit_stream(api_base: str, api_key: str, bundle_zip_b64: str,
                  pyver: str, reqs: str,
                  tenant_id: Optional[str], user_id: Optional[str],
                  output_target: Optional[str]) -> Dict[str, Any]:
    """
    Passe par /gateway/submit?stream=true + bundle_zip_b64.
    Retourne le 'final' + ajoute _client_submit_e2e_s et _upload_s_est (si détecté).
    """
    url = f"{api_base.rstrip('/')}/gateway/submit?stream=true"
    body = {
        "bundle_zip_b64": bundle_zip_b64,
        "entrypoint": "main.py",
        "only_main": False,
        "pyver": pyver,
        "reqs": reqs,
        # "output": {"tenant_id": tenant_id, "user_id": user_id, "target": output_target},
    }
    publish_start = None
    done_time = None
    PUBLISH_STAGES = {"publish", "save", "upload"}

    t0 = time.perf_counter()
    with requests.post(
        url,
        headers=_headers(api_key, accept="text/event-stream",
                         tenant_id=tenant_id, user_id=user_id, output_target=output_target),
        data=json.dumps(body),
        stream=True,
        timeout=3600,
    ) as r:
        if r.status_code in (401, 403):
            raise RuntimeError(f"Auth error {r.status_code}: {r.text.strip()}")
        r.raise_for_status()

        final: Optional[Dict[str, Any]] = None
        for raw in r.iter_lines(decode_unicode=True):
            if not raw:
                continue
            if not raw.startswith("data:"):
                continue
            try:
                payload = json.loads(raw[len("data:"):].strip())
            except Exception:
                continue
            typ = payload.get("type")
            data = payload.get("data", {}) or {}
            if typ == "event":
                evt = data
                stage = (evt.get("stage") or "").lower()
                if stage in PUBLISH_STAGES and publish_start is None:
                    publish_start = time.perf_counter()
                if stage == "done":
                    done_time = time.perf_counter()
            elif typ == "final":
                final = data
                done_time = done_time or time.perf_counter()
                break

        if final is None:
            raise RuntimeError("Flux SSE interrompu: aucun 'final' reçu")

    final["_client_submit_e2e_s"] = time.perf_counter() - t0
    if publish_start and done_time and done_time > publish_start:
        final["_upload_s_est"] = done_time - publish_start
    return final

# ================================== MAIN ======================================
def main():
    ap = argparse.ArgumentParser(description="Test e2e upload via API Gateway (bundle_zip_b64)")
    ap.add_argument("--api", default=API_BASE_DEF, help="API base (ex: http://host:8787)")
    ap.add_argument("--key", default=API_KEY_DEF, help="API key (X-API-Key)")
    ap.add_argument("--pyver", default="3.11.11", help="Version Python côté worker")
    ap.add_argument("--reqs",  default="", help="Ligne de dépendances (ex: 'numpy==2.1.1 pandas==2.2.3')")
    ap.add_argument("--stream", action="store_true", help="Utiliser SSE (/gateway/submit?stream=true)")

    # ✨ Nouveaux arguments pour les overrides
    ap.add_argument("--tenant", default=TENANT_ID_INFO, help="X-SK-Tenant-Id")
    ap.add_argument("--user",   default=USER_ID_INFO,   help="X-SK-User-Id")
    ap.add_argument("--target", default="", help="X-SK-Output-Target (vide=laisser par défaut serveur; ex: tmp|public|private|<bucket>)")
    args = ap.parse_args()

    api_base = args.api
    api_key  = args.key

    # 1) Bundle → zip b64
    bundle_dir = _make_bundle_dir()
    print(f"[TEST] Bundle dir: {bundle_dir}")
    bundle_b64 = _zipdir_b64(bundle_dir)
    print(f"[TEST] Bundle zip (base64) size: {len(bundle_b64):,} chars")

    # 2) Submit
    try:
        if args.stream:
            out = submit_stream(api_base, api_key, bundle_b64, args.pyver, args.reqs,
                                args.tenant, args.user, args.target or None)
        else:
            out = submit_non_stream(api_base, api_key, bundle_b64, args.pyver, args.reqs,
                                    args.tenant, args.user, args.target or None)
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {api_base}: {e}")
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}")
        sys.exit(11)

    # 3) Affichage concis
    ok = bool(out.get("ok"))
    print("--- RESULT (truncated) ---")
    _res = out.get("result", "")
    if _res:
        print((_res[:2000] + "… [truncated]") if len(_res) > 2000 else _res)

    print("--- LOGS ---")
    print(out.get("logs", ""))

    if not ok:
        print("--- ERROR ---")
        print(out.get("error") or "Unknown error")
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)

    meta = out.get("meta") or {}
    freturn = meta.get("function_return")
    uploaded = meta.get("uploaded_files") or []

    # 4) Récup du descripteur (file_asset / s3file) depuis function_return, sinon uploaded_files
    descs = _collect_descriptors(freturn)
    desc = descs[0] if descs else (uploaded[0] if uploaded else None)
    if not desc:
        print("[FAIL] Aucun descripteur (file_asset/s3file) trouvé.")
        print("function_return:", json.dumps(freturn, indent=2, ensure_ascii=False))
        sys.exit(1)

    print("--- DESCRIPTOR ---")
    print(json.dumps(desc, indent=2, ensure_ascii=False))

    # 5) Téléchargement + vérification binaire
    try:
        _assert_download_size_sha(
            desc,
            api_base=api_base,
            api_key=api_key,
            expected_size=100 * 1024 * 1024,
            expected_sha256=desc.get("sha256"),
        )
    except Exception as e:
        print("[FAIL] Téléchargement ou vérification binaire:", e)
        sys.exit(1)

    # 6) Métriques
    timings = (meta.get("timings") or {})
    run_code_s = float(timings.get("run_code_s", 0.0) or 0.0)

    up_files = meta.get("uploaded_files") or []
    up_bytes = 0
    for u in up_files:
        try:
            up_bytes += int((u or {}).get("size") or 0)
        except Exception:
            pass

    e2e_s = float(out.get("_client_submit_e2e_s") or 0.0)
    upload_s = 0.0
    upload_keys = ["publish_s", "save_s", "upload_s"]
    upload_s_meta = next((float(timings[k]) for k in upload_keys if k in timings), None)
    if upload_s_meta is not None:
        upload_s = float(upload_s_meta)

    upload_s_est = out.get("_upload_s_est")
    if upload_s == 0.0 and upload_s_est:
        upload_s = float(upload_s_est)

    mb = up_bytes / 1_000_000.0 if up_bytes else 0.0
    mbps = (mb / upload_s) if (upload_s and mb > 0) else 0.0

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

    print("\n=== METRICS ===")
    print(f"End-to-end submit_s         : {e2e_s:.4f} s")
    if run_code_s:
        print(f"Worker run_code_s           : {run_code_s:.4f} s")
        print(f"Client overhead (approx)    : {max(e2e_s - run_code_s, 0.0):.4f} s")
    else:
        print("Worker run_code_s           : (indisponible)")
    print("--- Upload (save) ---")
    print(f"Upload files count          : {len(up_files)}")
    print(f"Upload total size           : {mb:.3f} MB ({up_bytes} bytes)")
    if upload_s:
        print(f"Upload time                 : {upload_s:.4f} s")
        print(f"Upload throughput           : {mbps:.3f} MB/s")
    else:
        print("Upload time                 : n/a")
        print("Upload throughput           : n/a")

if __name__ == "__main__":
    main()
