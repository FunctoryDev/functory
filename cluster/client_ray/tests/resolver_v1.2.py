#!/usr/bin/env python3
# tests/demo_resolve_tmp_duffing_pandas.py
# ✅ Lit tmp/duffing.csv côté worker avec pandas
# ✅ Installe pandas côté worker via reqs=...
# ✅ Affiche les logs en streaming

import os
import sys
import json
import tempfile
import pathlib
import textwrap
import importlib.util

# ---------------------
# 1) Charger le .env
# ---------------------
def _load_env():
    try:
        from dotenv import load_dotenv, find_dotenv
    except Exception:
        print("⚠️  python-dotenv manquant. Installe-le côté client: pip install python-dotenv", file=sys.stderr)
        raise

    env_path = find_dotenv(".env") or find_dotenv(".env.example")
    if env_path:
        load_dotenv(env_path)
        print(f"[env] chargé: {env_path}")
    else:
        print("[env] aucun .env trouvé (ok si déjà exporté dans ton shell)")

# -------------------------------------------------
# 2) Importer FunctoryRayClient (robuste)
# -------------------------------------------------
def import_functory_client():
    try:
        from functory_ray_client import FunctoryRayClient  # type: ignore
        return FunctoryRayClient
    except ModuleNotFoundError:
        pass

    here = pathlib.Path(__file__).resolve().parent
    # remonte jusqu’à 4 niveaux et cherche functory_ray_client.py
    search_roots = [here]
    for _ in range(4):
        search_roots.append(search_roots[-1].parent)

    candidates = []
    for root in search_roots:
        for sub in ("", "client", "backend", "client_ray/client", "client_ray/backend"):
            base = (root / sub) if sub else root
            p = base / "functory_ray_client.py"
            if p.exists():
                candidates.append(p)

    seen = set()
    candidates = [c for c in candidates if not (str(c) in seen or seen.add(str(c)))]

    if not candidates:
        print("❌ Impossible de localiser `functory_ray_client.py`.\n"
              "   Place ce script dans le repo et vérifie que le fichier existe "
              "dans `client/`, `backend/` ou à la racine.", file=sys.stderr)
        sys.exit(1)

    target = candidates[0]
    spec = importlib.util.spec_from_file_location("functory_ray_client", str(target))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)  # type: ignore
    print(f"[import] FunctoryRayClient chargé depuis: {target}")
    return mod.FunctoryRayClient  # type: ignore

# -------------------------------------------------
# 3) Bundle de démo qui lit tmp/duffing.csv avec pandas
# -------------------------------------------------
def make_demo_bundle(tmp_dir: pathlib.Path) -> pathlib.Path:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    main_py = tmp_dir / "main.py"
    main_py.write_text(textwrap.dedent("""
        import os
        from pathlib import Path

        class FilePath(os.PathLike):
            def __init__(self, value):
                if isinstance(value, FilePath):
                    self._path = value._path
                elif isinstance(value, Path):
                    self._path = value
                else:
                    self._path = Path(value)

            def __fspath__(self):
                return str(self._path)

            def __str__(self):
                return str(self._path)

            def __getattr__(self, name):
                return getattr(self._path, name)

                                       
        # main.py exécuté côté worker
        import os
        import pandas as pd

        def main(p:FilePath="tmp/89658391-f3a9-45d7-b97c-9fd62e01f4d6/user_upload/2025/09/56aed02d-f96e-4abb-8268-1435c02950ab/ca746853052b47ba89fc5b9933f0c09d/duffing.csv", n=5):
            print(f"[demo] resolved exists? {p.exists()} | absolute: {p.resolve() if p.exists() else '(pending resolver)'}")
            df = pd.read_csv(p)
            print("[demo] shape:", tuple(df.shape))
            print("[demo] head:")
            print(df.head(int(n)).to_string(index=False))
            return {"rows": int(len(df)), "cols": int(df.shape[1])}
    """).strip(), encoding="utf-8")
    return tmp_dir

# -------------------------------------------------
# 4) Pretty printer pour le streaming
# -------------------------------------------------
def _pretty_event(evt: dict):
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        what = evt.get("what", "")
        extra = f" | {what}" if what else ""
        print(f"[{stage}]{extra} {msg}")

# -------------------------------------------------
# 5) Run
# -------------------------------------------------
def main():
    _load_env()

    # Debug des variables utiles
    for k in ["SK_RAY_ADDR", "AWS_ENDPOINT_URL_S3", "DEFAULT_BUCKET", "MAPPINGS_JSON", "SK_SHIM_API_KEY", "SK_RESOLVER_PUBLIC_HOST"]:
        v = os.getenv(k, "")
        print(f"{k}={v}")

    # boto3 côté client (présign MinIO/S3 si résolveur embarqué)
    try:
        import boto3  # noqa: F401
    except Exception:
        print("⚠️  boto3 non installé côté client (utile pour présigner S3/MinIO).", file=sys.stderr)

    FunctoryRayClient = import_functory_client()

    # Paramètres démo sur-env
    pyver = os.environ.get("SK_DEMO_PYVER", "3.11.11")
    pandas_ver = os.environ.get("SK_DEMO_PANDAS", "2.2.3")
    csv_path = os.environ.get("SK_DEMO_PATH", "tmp/89658391-f3a9-45d7-b97c-9fd62e01f4d6/user_upload/2025/09/56aed02d-f96e-4abb-8268-1435c02950ab/ca746853052b47ba89fc5b9933f0c09d/duffing.csv")
    head_n = int(os.environ.get("SK_DEMO_HEAD", "5"))

    # Construire le client
    client = FunctoryRayClient(
        ray_addr=os.getenv("SK_RAY_ADDR", "ray://localhost:31001"),
        default_pyver=pyver,
        default_reqs="",                 # <- on force via reqs= à l'appel du bundle
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )

    # Crée le bundle et lance main()
    bundle_dir = pathlib.Path(tempfile.mkdtemp(prefix="functory-demo-"))
    make_demo_bundle(bundle_dir)

    print(f"✓ Bundle prêt: {bundle_dir}")

    out = client.submit_main_bundle(
        bundle_path=str(bundle_dir),
        entrypoint="main.py",
        # ⬇️ Dépendance installée **côté worker**
        reqs=f"pandas=={pandas_ver}",
        pyver=pyver,
        # Streaming temps réel
        stream=True,
        on_event=_pretty_event,
        # Appel de main(path=..., n=...)
        main_kwargs={"p": csv_path, "n": head_n},
    )

    print("\n--- RESULT ---")
    print(out.get("result", ""))

    fn_ret = (out.get("meta") or {}).get("function_return")
    if fn_ret is not None:
        print("--- FUNCTION RETURN (parsed) ---")
        print(json.dumps(fn_ret, indent=2, ensure_ascii=False))

    print("--- LOGS (full buffer) ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        print(out.get("error") or "Unknown error")
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)

if __name__ == "__main__":
    main()
