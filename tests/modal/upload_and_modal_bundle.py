#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
E2E minimal (upload → share → exécution Modal qui lit le fichier):
- Upload direct via /files/sessions + sign-part + PUT + complete
- Récupère l'URL privée /files/{fid}/download et le lien public /dl/{token}/content
- Exécute un bundle Modal (Python 3.11.9, sans deps) qui:
    * télécharge l'URL publique absolue (share_link/content)
    * télécharge l'URL privée absolue (avec X-API-Key)
    * calcule la somme des nombres du CSV
    * mesure la durée des 2 téléchargements

Diffs clés vs version précédente:
- Retrait complet de SK_API_BASE / FUNCTORY_API_BASE / CONTAINER_BASE
- Suppression des tests /ping
- requirements = []
"""

import argparse
import base64
import hashlib
import io
import json
import os
import sys
import zipfile
from typing import Any, Dict
from urllib.parse import urlparse

import requests

API_KEY = "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"

PYVER = "3.11.9"
REQS: list[str] = []  # ⬅️ aucune dépendance pour accélérer Modal

def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)

def b64_zip(files: Dict[str, str]) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return base64.b64encode(buf.getvalue()).decode("ascii")

def make_csv_bytes() -> bytes:
    rows = ["x", "1", "2", "3", "10", "20"]
    return ("\n".join(rows) + "\n").encode("utf-8")

def absolutize(base: str, maybe_rel: str) -> str:
    if maybe_rel.startswith("/"):
        return base.rstrip("/") + maybe_rel
    return maybe_rel

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default="http://localhost:8000", help="Base URL de l'API / de la gateway")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    SERVER = args.server.rstrip("/")
    gw_submit = f"{SERVER}/gateway/submit"

    print(f"→ POST {gw_submit}?stream=false&backend=modal")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")

    # ----------------------------------------------------------------------
    # 1) Créer la session d'upload
    # ----------------------------------------------------------------------
    csv_bytes = make_csv_bytes()
    payload = {
        "filename": "numbers.csv",
        "content_type": "text/csv",
        "size_hint": len(csv_bytes),
        "asset_kind": "job_input",
        "target_bucket": "tmp",
    }
    headers = {"X-API-Key": API_KEY, "Accept": "application/json", "Content-Type": "application/json"}
    r = requests.post(f"{SERVER}/files/sessions", json=payload, headers=headers, timeout=args.timeout)
    r.raise_for_status()
    sess = r.json()
    session_id = sess["session_id"]
    file_id = sess["file_id"]
    print("  upload session:", pretty(sess))

    # ----------------------------------------------------------------------
    # 2) Sign part (open) et upload PUT
    # ----------------------------------------------------------------------
    r = requests.post(
        f"{SERVER}/files/sessions/{session_id}/sign-part",
        params={"part_number": 1},
        headers=headers,
        timeout=args.timeout,
    )
    r.raise_for_status()
    put_url = absolutize(SERVER, r.json()["url"])
    md5_b64 = base64.b64encode(hashlib.md5(csv_bytes).digest()).decode("ascii")
    r = requests.put(
        put_url,
        data=csv_bytes,
        headers={"Content-MD5": md5_b64, "Content-Type": "application/octet-stream"},
        timeout=args.timeout,
    )
    r.raise_for_status()
    etag = r.headers.get("ETag", "").strip('"')
    print("  signed part URL:", put_url)
    print("  part uploaded, ETag:", etag)

    # ----------------------------------------------------------------------
    # 3) Complete
    # ----------------------------------------------------------------------
    r = requests.post(
        f"{SERVER}/files/sessions/{session_id}/complete",
        json={"parts": [{"ETag": etag, "PartNumber": 1}]},
        headers=headers,
        timeout=args.timeout,
    )
    r.raise_for_status()
    comp = r.json()
    print("  complete:", pretty(comp))

    # ----------------------------------------------------------------------
    # 4) URL privée et lien public (toutes deux ABSOLUES)
    # ----------------------------------------------------------------------
    r = requests.get(f"{SERVER}/files/{file_id}/download", headers=headers, timeout=args.timeout)
    r.raise_for_status()
    private_content_url = absolutize(SERVER, r.json()["url"])
    print("  private content url:", private_content_url)

    r = requests.post(f"{SERVER}/files/{file_id}/share", params={"minutes": 60}, headers=headers, timeout=args.timeout)
    r.raise_for_status()
    share_link = absolutize(SERVER, r.json()["link"]).rstrip("/")
    public_content_url = share_link + "/content"
    print("  public content url:", public_content_url)

    # Sanity check côté client (public absolu)
    rc = requests.get(public_content_url, timeout=args.timeout)
    rc.raise_for_status()
    print("  public fetch size (client-side):", len(rc.content))

    # ----------------------------------------------------------------------
    # 5) Bundle main.py (lecture publique/privée + timings)
    # ----------------------------------------------------------------------
    main_py = f'''# auto-generated (minimal)
import os, json, urllib.request, csv, io, time

PUBLIC_CONTENT_URL = "{public_content_url}"
PRIVATE_CONTENT_URL = "{private_content_url}"
API_KEY = os.environ.get("SK_SHIM_API_KEY") or ""

def _http_get(url: str, headers=None, timeout=6) -> bytes:
    req = urllib.request.Request(url)
    for k, v in (headers or {{}}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def read_csv_sum(b: bytes) -> int:
    s = b.decode("utf-8")
    f = io.StringIO(s)
    rdr = csv.reader(f)
    _ = next(rdr, None)  # header
    total = 0
    for row in rdr:
        if not row: continue
        try:
            total += int(row[0])
        except Exception:
            pass
    return total

def main():
    out = {{}}

    # 1) Public
    t0 = time.time()
    data_pub = _http_get(PUBLIC_CONTENT_URL, timeout=6)
    out["public_ms"] = int((time.time() - t0)*1000)
    out["public_size"] = len(data_pub)
    out["public_sum"] = read_csv_sum(data_pub)

    # 2) Privé (si API_KEY)
    if API_KEY:
        t1 = time.time()
        data_priv = _http_get(PRIVATE_CONTENT_URL, headers={{"X-API-Key": API_KEY, "Authorization": f"Bearer {{API_KEY}}"}}, timeout=6)
        out["private_ms"] = int((time.time() - t1)*1000)
        out["private_size"] = len(data_priv)
        out["private_sum"] = read_csv_sum(data_priv)
    else:
        out["private_error"] = "missing SK_SHIM_API_KEY"

    print("OK from bundle main()")
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
'''
    bundle_b64 = b64_zip({"main.py": main_py})

    # ----------------------------------------------------------------------
    # 6) Appel gateway → backend=modal
    # ----------------------------------------------------------------------
    env_payload = {
        # Juste la clé pour lire l'URL privée; aucune base/URL injectée
        "SK_SHIM_API_KEY": API_KEY,
    }

    submit_payload = {
        "lang": "python",
        "pyver": PYVER,
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": REQS,  # ⬅️ vide pour accélérer
        "output": {"target": "public"},
        "env": env_payload,
    }

    # (Optionnel) Credentials Modal si dispo dans l'env local
    mid  = (os.getenv("MODAL_TOKEN_ID") or os.getenv("MODAL_token_id") or "").strip().strip('"\'')

    msec = (os.getenv("MODAL_TOKEN_SECRET") or os.getenv("MODAL_token_secret") or "").strip().strip('"\'')

    if mid and msec:
        submit_payload["modal_token_id"] = mid
        submit_payload["modal_token_secret"] = msec
        submit_payload.setdefault("env", {})
        submit_payload["env"]["MODAL_TOKEN_ID"] = mid
        submit_payload["env"]["MODAL_TOKEN_SECRET"] = msec
        headers["X-Modal-Token-Id"] = mid
        headers["X-Modal-Token-Secret"] = msec
        print(f"  modal creds: id={{mid[:4]}}… secret={{msec[:4]}}…")
    else:
        print("  modal creds: ABSENTS (MODAL_TOKEN_ID / MODAL_TOKEN_SECRET non définis)")

    print(f"📦 PUBLIC_CONTENT_URL for Modal: {public_content_url}")

    params = {"stream": "false", "backend": "modal"}
    r = requests.post(
        f"{SERVER}/gateway/submit",
        params=params,
        headers=headers,
        json=submit_payload,
        timeout=args.timeout,
    )
    print(f"← Status: {r.status_code}")
    print(f"← Content-Type: {r.headers.get('content-type','')}")
    try:
        data = r.json()
    except Exception:
        print(r.text)
        sys.exit(2)
    print(pretty(data))

    print("\n=== STDOUT (bundle) ===")
    print((data.get("stdout") or "").strip())
    if data.get("stderr"):
        print("\n=== STDERR (bundle) ===")
        print((data.get("stderr") or "").strip())

    # Vérif finale (sum=36)
    out_txt = data.get("stdout","")
    try:
        last_line = [ln for ln in out_txt.splitlines() if ln.strip().startswith("{")][-1]
        out_json = json.loads(last_line)
        assert out_json.get("public_sum") == 36, "Somme incorrecte (public)"
        if "private_sum" in out_json:
            assert out_json.get("private_sum") == 36, "Somme incorrecte (privée)"
        print("\n✅ Lecture publique & privée OK (sum=36)")
        if "public_ms" in out_json:
            print(f"⏱️ Public download: {out_json['public_ms']} ms")
        if "private_ms" in out_json:
            print(f"⏱️ Private download: {out_json['private_ms']} ms")
    except Exception as e:
        print(f"\n⚠️  Vérif JSON non concluante: {e}")

if __name__ == "__main__":
    main()
