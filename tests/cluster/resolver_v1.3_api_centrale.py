#!/usr/bin/env python3
# tests/central_api_passthrough_tmp_duffing_pandas.py (standalone v1)
# ✅ Charge .env si présent
# ✅ Ne FAIT AUCUNE RÉSOLUTION côté script (forward du chemin tel quel)
# ✅ Laisse la Centrale/Gateway/worker résoudre (sidecar, SK_SHIM_RESOLVER, etc.)
# ✅ Envoie un bundle simple (main.py) qui lit le fichier (chemin local matérialisé)
# ✅ SSE en temps réel par défaut (--no-stream pour réponse JSON)
# ✅ Récupère function_return + logs complets + diagnostics

import os
import sys
import io
import json
import base64
import zipfile
import pathlib
import argparse
import textwrap
from typing import Dict, Any, Optional
from urllib.parse import urlparse

import requests

# -----------------------------------------------------------------------------
# Helpers env / diagnostics
# -----------------------------------------------------------------------------
def _load_env() -> None:
    """Charge .env / .env.example si disponibles (best effort)."""
    try:
        from dotenv import load_dotenv, find_dotenv
        env_path = find_dotenv(".env") or find_dotenv(".env.example")
        if env_path:
            load_dotenv(env_path)
            print(f"[env] chargé: {env_path}")
        else:
            print("[env] aucun .env trouvé (ok si déjà exporté dans le shell)")
    except Exception:
        # non bloquant
        pass

def _headers(api_key: str, accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": api_key or "dev-any-nonempty-key",
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _api_host_from_base(api_base: str) -> str:
    p = urlparse(api_base)
    return p.hostname or "127.0.0.1"

def _print_pass_through_diag(api_base: str, logical_path: str) -> None:
    """Note d'intention: on ne résout rien ici."""
    print("[diag] MODE            = pass-through (no client-side resolve)")
    print("[diag] CENTRAL_BASE    =", api_base)
    print("[diag] FORWARDED PATH  =", logical_path)
    print("[diag] SK_SHIM_RESOLVER (env vu par ce script) =", os.getenv("SK_SHIM_RESOLVER",""))
    print("[diag] (résolution attendue côté Centrale/Gateway/worker)")

# -----------------------------------------------------------------------------
# Health check (Centrale → /local/gateway/health)
# -----------------------------------------------------------------------------
def check_health(api_base: str, api_key: str) -> None:
    url = f"{api_base}/local/gateway/health"
    r = requests.get(url, headers=_headers(api_key), timeout=8)
    try:
        r.raise_for_status()
    except requests.HTTPError:
        print(f"[health] HTTP {r.status_code}: {r.text[:500]}", file=sys.stderr)
        sys.exit(2)
    print("[health]", r.json())

# -----------------------------------------------------------------------------
# Bundle builder (main.py consomme le chemin passé tel quel par le worker)
# -----------------------------------------------------------------------------
def make_demo_bundle(tmp_dir: pathlib.Path) -> pathlib.Path:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    main_py = tmp_dir / "main.py"
    main_py.write_text(textwrap.dedent("""
        import os
        from pathlib import Path

        # Minimal FilePath: juste un fin wrapper Path ; la résolution a déjà
        # été faite côté worker (args transformés en chemins locaux avant l'appel).
        class FilePath(os.PathLike):
            def __init__(self, value):
                if isinstance(value, FilePath):
                    self._path = value._path
                elif isinstance(value, Path):
                    self._path = value
                else:
                    self._path = Path(value)
            def __fspath__(self): return str(self._path)
            def __str__(self):    return str(self._path)
            def __getattr__(self, name): return getattr(self._path, name)

        # main.py exécuté côté worker
        import pandas as pd

        def main(p: FilePath = "tmp/duffing.csv", n: int = 5):
            # À ce stade, le worker/sidecar a transformé le 'p' logique
            # en chemin local matérialisé si nécessaire.
            print(f"[demo] p={p} | exists? {p.exists()}")
            if not p.exists():
                raise FileNotFoundError(f"chemin non résolu/non accessible: {p}")
            df = pd.read_csv(p)
            print("[demo] shape:", tuple(df.shape))
            print("[demo] head:")
            print(df.head(int(n)).to_string(index=False))
            return {"rows": int(len(df)), "cols": int(df.shape[1])}
    """).strip(), encoding="utf-8")
    return tmp_dir

def zip_dir_to_b64(dir_path: pathlib.Path) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        base = dir_path.resolve()
        for p in base.rglob("*"):
            if p.is_dir():
                continue
            z.write(p, arcname=str(p.relative_to(base)))
    return base64.b64encode(buf.getvalue()).decode("ascii")

# -----------------------------------------------------------------------------
# Submit API (Centrale → /gateway/submit ?stream=true/false)
# -----------------------------------------------------------------------------
def submit_non_stream(api_base: str, api_key: str, bundle_b64: str, pyver: Optional[str], pandas_ver: str, path_passthrough: str, head_n: int) -> Dict[str, Any]:
    url = f"{api_base}/gateway/submit?stream=false"
    body = {
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "only_main": True,
        # ⚠️ On forward le chemin tel quel (aucune résolution ici)
        "main_kwargs": {"p": path_passthrough, "n": head_n},
        "pyver": pyver,
        "reqs": f"pandas=={pandas_ver}",
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    r = requests.post(url, headers=_headers(api_key), data=json.dumps(body), timeout=600)
    if r.status_code in (401, 403):
        print(f"[submit] Auth error {r.status_code}: {r.text.strip()}", file=sys.stderr)
        sys.exit(3)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        print("[submit] réponse non-JSON:", r.text[:500], file=sys.stderr)
        sys.exit(4)

def submit_stream(api_base: str, api_key: str, bundle_b64: str, pyver: Optional[str], pandas_ver: str, path_passthrough: str, head_n: int) -> Dict[str, Any]:
    url = f"{api_base}/gateway/submit?stream=true"
    body = {
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "only_main": True,
        # ⚠️ Forward tel quel
        "main_kwargs": {"p": path_passthrough, "n": head_n},
        "pyver": pyver,
        "reqs": f"pandas=={pandas_ver}",
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    print("[stream] connecting…")
    with requests.post(
        url,
        headers=_headers(api_key, accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=900,
    ) as r:
        if r.status_code in (401, 403):
            print(f"[submit-stream] Auth error {r.status_code}: {r.text.strip()}", file=sys.stderr)
            sys.exit(3)
        r.raise_for_status()

        final: Optional[Dict[str, Any]] = None
        for raw in r.iter_lines(decode_unicode=True):
            if not raw:
                continue
            if raw.startswith(":"):  # heartbeat
                continue
            if not raw.startswith("data:"):
                continue
            try:
                payload = json.loads(raw[len("data:"):].strip())
            except Exception:
                continue
            typ = payload.get("type")
            data = payload.get("data", {})
            if typ == "event":
                evt = data or {}
                stage = evt.get("stage")
                kind  = evt.get("kind")
                msg   = (evt.get("msg") or "").rstrip("\n")
                what  = evt.get("what") or ""
                if kind == "log":
                    print(msg)
                else:
                    extra = f" | {what}" if what else ""
                    print(f"[{stage}]{extra} {msg}")
            elif typ == "final":
                final = data
                break

        if final is None:
            print("[stream] aucun 'final' reçu — flux interrompu", file=sys.stderr)
            sys.exit(5)
        print("[stream] terminé.")
        return final

# -----------------------------------------------------------------------------
# Pretty result
# -----------------------------------------------------------------------------
def pretty_print_result(res: Dict[str, Any]) -> int:
    ok = bool(res.get("ok"))
    result = res.get("result", "")
    logs = res.get("logs", "")
    err = res.get("error") or ""
    meta = res.get("meta") or {}
    fn_ret = meta.get("function_return")

    print("\n--- RESULT ---")
    print(result)

    if fn_ret is not None:
        print("\n--- FUNCTION RETURN ---")
        print(json.dumps(fn_ret, indent=2, ensure_ascii=False))

    print("\n--- LOGS (buffer complet) ---")
    print(logs)

    if not ok:
        print("\n--- ERROR ---")
        print(err or "Unknown error")

    rc = meta.get("returncode")
    if rc is not None:
        print(f"\n[returncode] {rc}")

    return 0 if ok else (rc if isinstance(rc, int) else 1)

# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
def main() -> None:
    _load_env()  # charge .env AVANT de figer les defaults CLI

    # Defaults dynamiques (post .env)
    # 🌐 Central API: priorité SK_CENTRAL_BASE, fallback SK_API_BASE, puis localhost:8000
    default_api_base  = (os.getenv("SK_CENTRAL_BASE")
                         or os.getenv("SK_API_BASE")
                         or "http://localhost:8000").rstrip("/")
    # 🔑 idem pour la clé
    default_api_key   = (os.getenv("SK_CENTRAL_API_KEY")
                         or os.getenv("SK_DEMO_API_KEY")
                         or os.getenv("SK_API_KEY")
                         or "e69b6f50.NrnUtcV4_GiXs_JCYNh0nUYNHkVFW6yWZS-UCL2i7Xw")

    default_pyver     = os.getenv("SK_DEMO_PYVER")     # ex: "3.11.11" ou None → worker défaut
    default_pandas    = os.getenv("SK_DEMO_PANDAS", "2.2.3")
    default_path      = os.getenv("SK_DEMO_PATH",   "tmp/duffing.csv")
    default_head_n    = int(os.getenv("SK_DEMO_HEAD", "5"))

    ap = argparse.ArgumentParser(description="Centrale pass-through tmp/... + pandas (via /gateway/submit) [standalone v1]")
    ap.add_argument("--central-base", default=default_api_base, help="URL base de l’API Centrale (ex: http://host:8000)")
    ap.add_argument("--api-key",      default=default_api_key,  help="X-API-Key pour la Centrale")
    ap.add_argument("--pyver",        default=default_pyver,    help="Version Python côté worker (optionnel)")
    ap.add_argument("--pandas",       default=default_pandas,   help="Version pandas côté worker")
    ap.add_argument("--path",         default=default_path,     help="Chemin logique (ex: tmp/duffing.csv) — forward tel quel")
    ap.add_argument("--head",         default=default_head_n,   type=int, help="n lignes à afficher")
    ap.add_argument("--no-stream",    action="store_true",      help="Désactiver SSE (réponse JSON finale uniquement)")
    args = ap.parse_args()

    api_base = args.central_base.rstrip("/")
    api_key  = args.api_key

    if api_key == "REPLACE_ME_API_KEY" or not api_key:
        print("⚠️  Fournis --api-key ou exporte SK_CENTRAL_API_KEY / SK_DEMO_API_KEY / SK_API_KEY.", file=sys.stderr)
        sys.exit(1)

    print(f"[config] CENTRAL_BASE={api_base}  API_KEY={'<set>' if api_key else '<empty>'}")
    check_health(api_base, api_key)
    _print_pass_through_diag(api_base, args.path)

    # 1) Forward du chemin tel quel (aucune résolution ici)
    forwarded = args.path
    print(f"[path] forwarded to worker as-is: {forwarded}")

    # 2) Bundle en mémoire
    tmpdir = pathlib.Path(os.path.abspath("./.tmp_central_passthrough_bundle"))
    if tmpdir.exists():
        # nettoyage doux
        for p in sorted(tmpdir.rglob("*"), reverse=True):
            try:
                p.unlink()
            except IsADirectoryError:
                try:
                    p.rmdir()
                except Exception:
                    pass
            except Exception:
                pass
        try:
            tmpdir.rmdir()
        except Exception:
            pass
    tmpdir.mkdir(parents=True, exist_ok=True)
    make_demo_bundle(tmpdir)
    bundle_b64 = zip_dir_to_b64(tmpdir)
    print(f"✓ Bundle prêt (zip b64) depuis {tmpdir}")

    # 3) Submit via API Centrale
    try:
        if args.no_stream:
            res = submit_non_stream(api_base, api_key, bundle_b64, args.pyver, args.pandas, forwarded, args.head)
        else:
            res = submit_stream(api_base, api_key, bundle_b64, args.pyver, args.pandas, forwarded, args.head)
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.", file=sys.stderr); sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {api_base}: {e}", file=sys.stderr); sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr); sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}", file=sys.stderr); sys.exit(11)

    # 4) Affichage / RC
    code = pretty_print_result(res)
    sys.exit(code)

if __name__ == "__main__":
    main()
