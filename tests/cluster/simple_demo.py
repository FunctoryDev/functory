#!/usr/bin/env python3
# demo_submit_bundle_b64.py

import os, json, time, uuid, shutil, pathlib, textwrap, io, zipfile, base64
import requests  # pip install requests

# ===================== CONFIG =====================
BASE_URL = os.environ.get("SK_DEMO_BASE_URL", "http://localhost:8000").rstrip("/")
API_KEY  = os.environ.get("SK_DEMO_API_KEY", "your-api-key-here")
PYVER    = None   # ex: "3.12.3"
REQS     = None   # ex: "numpy==2.1.1 pandas==2.2.3"

# ===================== UTILS ======================
def ensure_http_prefix(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "http://" + url
    return url

def pretty(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)

def make_demo_bundle() -> str:
    root = pathlib.Path(f"/tmp/functory_demo_bundle_{uuid.uuid4().hex[:8]}")
    root.mkdir(parents=True, exist_ok=True)
    main_py = textwrap.dedent("""
        import sys, json

        def main(*args, **kwargs):
            print("[only_main] hello from main()")
            print("[only_main] args =", args)
            print("[only_main] kwargs =", json.dumps(kwargs, ensure_ascii=False))
            return {"ok": True, "style": "only_main", "args": list(args), "kwargs": kwargs}

        if __name__ == "__main__":
            print("[script] hello from __main__ (script mode)")
            print("[script] argv =", sys.argv[1:])
            print("[script] computing 2+2...")
            s = 2 + 2
            print("[script] result =", s)
    """).strip()
    (root / "main.py").write_text(main_py, encoding="utf-8")
    (root / "README.txt").write_text("Functory demo bundle\n", encoding="utf-8")
    return str(root)

def zip_dir_to_b64(src_dir: str) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        base = pathlib.Path(src_dir)
        for p in base.rglob("*"):
            if p.is_file():
                z.write(p, arcname=str(p.relative_to(base)))
    return base64.b64encode(buf.getvalue()).decode("ascii")

def call_submit_bundle(base_url: str, api_key: str, body: dict) -> dict:
    url = ensure_http_prefix(base_url) + "/gateway/submit-bundle"
    headers = {
        "X-API-Key": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    print(f"→ POST {url}")
    print("Headers:", headers)
    print("Body:", pretty(body))
    r = requests.post(url, headers=headers, json=body, timeout=180)
    print("HTTP", r.status_code)
    try:
        data = r.json()
    except Exception:
        print("Response text:", r.text[:1000])
        r.raise_for_status()
        return {"ok": True, "value": r.text}
    if not (200 <= r.status_code < 300):
        raise SystemExit(f"Backend error {r.status_code}: {pretty(data)}")
    return data

# ===================== DEMO =======================
def demo():
    if API_KEY == "REPLACE_ME_API_KEY":
        raise SystemExit("⚠️ Remplacez API_KEY ou export SK_DEMO_API_KEY.")

    bundle_dir = make_demo_bundle()
    print(f"✓ Bundle prêt: {bundle_dir}\n")

    try:
        zip_b64 = zip_dir_to_b64(bundle_dir)

        # DEMO 1 : mode script (stdout dans result/logs)
        body_script = {
            "bundle_zip_b64": zip_b64,          # ⬅️ au lieu de bundle_path
            "entrypoint": "main.py",
            "pyver": PYVER,
            "reqs": REQS,
            "stream": True,
            "run_args": ["--demo-flag", "123"],
            "only_main": False,
            "main_args": [],
            "main_kwargs": {},
        }
        print("===== DEMO 1: MODE SCRIPT =====")
        res1 = call_submit_bundle(BASE_URL, API_KEY, body_script)
        print("Réponse SCRIPT:\n", pretty(res1), "\n")

        # DEMO 2 : only_main → appelle main(*args, **kwargs)
        body_only_main = {
            "bundle_zip_b64": zip_b64,          # ⬅️ idem
            "entrypoint": "main.py",
            "pyver": PYVER,
            "reqs": REQS,
            "stream": True,
            "run_args": [],
            "only_main": True,
            "main_args": [1, 2, 3],
            "main_kwargs": {"who": "world"},
        }
        print("===== DEMO 2: ONLY_MAIN =====")
        res2 = call_submit_bundle(BASE_URL, API_KEY, body_only_main)
        print("Réponse ONLY_MAIN:\n", pretty(res2), "\n")

        print("🎉 Démo OK. (script vs only_main)")

    finally:
        shutil.rmtree(bundle_dir, ignore_errors=True)

if __name__ == "__main__":
    demo()
