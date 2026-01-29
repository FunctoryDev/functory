#!/usr/bin/env python3
# run_main_compact_api.py — démo compacte des modes "main()" (fichier & zip) via l'API Gateway
#
# Modes:
#  1) "Inline" (par défaut, robuste): envoie du code à /gateway/submit et parse __RET__=... dans stdout
#  2) "Server-path" (--server-root): crée les payloads dans un répertoire VISIBLE par le gateway
#     puis appelle /gateway/submit-main-file et /gateway/submit-main-bundle
#
# API_BASE par défaut: http://localhost:8787 (modifiable avec --api-base ou env SK_API_BASE)
# Auth: X-API-Key (env SK_API_KEY ou --api-key)

import os, sys, json, shutil, zipfile, tempfile, pathlib, argparse, re
from textwrap import dedent
from typing import Dict, Any, Optional
import requests

API_BASE = os.getenv("SK_API_BASE", "http://localhost:8787")
API_KEY  = os.getenv("SK_API_KEY", "demo-key")  # mets ta vraie clé si SK_REQUIRE_API_KEY=1 côté serveur

# ========================= HTTP helpers =========================

def _headers(accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": API_KEY,
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _health_or_die() -> None:
    url = f"{API_BASE}/gateway/health"
    r = requests.get(url, headers=_headers(), timeout=5)
    if r.status_code in (401, 403):
        print(f"[health] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(2)
    r.raise_for_status()
    print("[health]", r.json())

def _post_json(url: str, body: Dict[str, Any], *, stream: bool = False, timeout: int = 600) -> Dict[str, Any]:
    r = requests.post(url, headers=_headers(), data=json.dumps(body), stream=stream, timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        print(f"[POST] réponse non-JSON depuis {url}: {r.text[:500]}")
        sys.exit(4)

# ========================= Utils I/O =========================

def tree_print(root: str):
    root_p = pathlib.Path(root)
    print(f"[TREE] {root_p}")
    for p in sorted(root_p.rglob("*")):
        rel = p.relative_to(root_p)
        kind = "[D]" if p.is_dir() else "[F]"
        if p.is_file():
            size = f" ({p.stat().st_size} bytes)"
        else:
            size = ""
        print(f"  {kind} {rel}{'/' if p.is_dir() else ''}{size}")

def truncate(text: str, limit: int) -> str:
    if not text: return ""
    if len(text) <= limit: return text
    return text[:limit] + "\n...[truncated]..."

def k_timings(meta: dict):
    t = (meta or {}).get("timings") or {}
    keys = [
        "clone_from_sqsh_s",
        "create_base_s",
        "reproduce_s",
        "install_deps_s",
        "pip_install_s",
        "run_code_s",
        "total_in_worker_s",
    ]
    return {k: round(t[k], 3) for k in keys if k in t}

def _parse_return_marker(stdout_text: str) -> Optional[dict]:
    """
    Parse la dernière ligne du type: __RET__=<json>
    Renvoie un dict ou None si non trouvé.
    """
    if not stdout_text:
        return None
    ret = None
    for line in stdout_text.splitlines():
        m = re.match(r"\s*__RET__\s*=\s*(\{.*\})\s*$", line.strip())
        if m:
            try:
                ret = json.loads(m.group(1))
            except Exception:
                pass
    return ret

def show_compact(tag: str, out: dict, log_chars: int, verbose: bool, inline_fallback_ret: Optional[dict] = None):
    ok = bool(out.get("ok"))
    meta = out.get("meta") or {}
    fr = meta.get("function_return")
    chosen = meta.get("chosen")
    px = meta.get("prefix_used")
    py = meta.get("python")
    pub = meta.get("published") or {}
    errs = meta.get("publish_errors") or []
    timings = k_timings(meta)
    logs = out.get("logs") or ""
    result_stdout = out.get("result") or ""
    error = out.get("error") or ""

    # si on est en mode inline (pas de function_return), on récupère via __RET__=...
    if fr is None and inline_fallback_ret is None:
        inline_fallback_ret = _parse_return_marker(result_stdout)

    print(f"\n=== [{tag}] ===")
    print(f"OK ...............: {ok}")
    print(f"Python ...........: {py}")
    print(f"Chosen bootstrap .: {chosen}")
    print(f"Prefix used ......: {px}")
    print(f"Return (main) ....: {json.dumps(fr if fr is not None else inline_fallback_ret, ensure_ascii=False)}")

    if timings:
        print("Timings (s) ......:", json.dumps(timings))

    if not verbose:
        if result_stdout.strip():
            print("\n-- RUN STDOUT (compact) --")
            print(truncate(result_stdout.strip(), log_chars))
        if logs.strip():
            print("\n-- LOGS (compact) --")
            print(truncate(logs.strip(), log_chars))
    else:
        if result_stdout.strip():
            print("\n-- RUN STDOUT (full) --")
            print(result_stdout.strip())
        if logs.strip():
            print("\n-- LOGS (full) --")
            print(logs.strip())

    if not ok:
        print("\n-- ERROR --")
        print(error.strip() or "(vide)")

    if pub:
        pub_state = {k: bool(pub.get(k)) for k in ("explicit","lz4","sqsh","pip_sidecar","meta")}
        print("\nPublication .......:", json.dumps(pub_state))
    if errs:
        print("Publish errors ....:", errs)

# ==================== Payload builders ====================

def make_single_file(dir_path: str) -> str:
    file_path = os.path.join(dir_path, "single_main.py")
    code = dedent("""
        def main(a, b=3):
            # peu de bruit, juste un print minimal
            print(f"[single_main.py] a={a}, b={b}")
            return {"sum": a + b}
    """).lstrip()
    pathlib.Path(dir_path).mkdir(parents=True, exist_ok=True)
    pathlib.Path(file_path).write_text(code, encoding="utf-8")
    return file_path

def make_bundle_zip(dir_path: str) -> (str, str):
    bundle_dir = os.path.join(dir_path, "bundle_demo")
    os.makedirs(bundle_dir, exist_ok=True)
    (pathlib.Path(bundle_dir) / "main.py").write_text(dedent("""
        def main(x, y=10):
            # pas de logs inutiles, juste l’essentiel
            print("[bundle main.py] running")
            return {"value": (x + y) * (x + y)}
    """).lstrip(), encoding="utf-8")

    zip_path = os.path.join(dir_path, "bundle_demo.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fs_obj in pathlib.Path(bundle_dir).rglob("*"):
            arcname = str(fs_obj.relative_to(bundle_dir)).replace("\\", "/")
            zf.write(fs_obj, arcname)
    return bundle_dir, zip_path

def inline_code_for_single(a: int, b: int) -> str:
    # définit main(), l’appelle et imprime __RET__=<json> pour que le client côté API puisse parser
    return dedent(f"""
        import json
        def main(a, b=3):
            print(f"[single_main.py] a={{a}}, b={{b}}")
            return {{"sum": a + b}}

        _ret = main({a}, b={b})
        print("__RET__=" + json.dumps(_ret, ensure_ascii=False))
    """).lstrip()

def inline_code_for_bundle(x: int, y: int) -> str:
    return dedent(f"""
        import json
        def main(x, y=10):
            print("[bundle main.py] running")
            return {{"value": (x + y) * (x + y)}}

        _ret = main({x}, y={y})
        print("__RET__=" + json.dumps(_ret, ensure_ascii=False))
    """).lstrip()

# ========================= Main ==========================

def main():
    global API_BASE, API_KEY
    ap = argparse.ArgumentParser(description="Démo compacte Functory main() via API Gateway")
    ap.add_argument("--api-base", default=API_BASE)
    ap.add_argument("--api-key", default=API_KEY)
    ap.add_argument("--pyver", default="3.12.6")
    ap.add_argument("--reqs", default="")
    ap.add_argument("--log-chars", type=int, default=600, help="Taille max des sorties affichées")
    ap.add_argument("--show-tree", action="store_true", help="Affiche l’arborescence temporaire")
    ap.add_argument("--verbose", action="store_true", help="Mode verbeux (logs complets)")
    ap.add_argument("--server-root", default=None,
                    help="Chemin LOCAL côté serveur (NAS/partage) où créer les payloads lisibles par le gateway. "
                         "Si non fourni, on utilise le mode inline (robuste).")
    args = ap.parse_args()

    
    API_BASE = args.api_base
    API_KEY = args.api_key

    print(f"[config] API_BASE={API_BASE}  API_KEY={'<set>' if API_KEY else '<empty>'}")
    _health_or_die()

    tmpdir_local = tempfile.mkdtemp(prefix="functory-compact-api-")
    try:
        # ==================== 1) Single .py ====================
        if args.server_root:
            # MODE SERVER-PATH: crée le .py DANS args.server_root (visible par le gateway)
            server_tmp = pathlib.Path(args.server_root) / f"skapi_{os.getpid()}"
            server_tmp.mkdir(parents=True, exist_ok=True)
            fpath_server = make_single_file(str(server_tmp))
            if args.show_tree:
                tree_print(str(server_tmp))

            out_file = _post_json(
                f"{API_BASE}/gateway/submit-main-file",
                {
                    "file_path": fpath_server,
                    "main_args": [7],
                    "main_kwargs": {"b": 5},
                    "pyver": args.pyver,
                    "reqs": args.reqs,
                    "stream": False,
                }
            )
            inline_ret = None  # pas nécessaire: function_return devrait être présent
        else:
            # MODE INLINE: envoie du code à /gateway/submit et parse __RET__=...
            code = inline_code_for_single(7, 5)
            out_file = _post_json(
                f"{API_BASE}/gateway/submit?stream=false",
                {
                    "code": code,
                    "pyver": args.pyver,
                    "reqs": args.reqs,
                    "publish_mode": "explicit+sqsh",
                    "force_publish": False,
                }
            )
            inline_ret = _parse_return_marker(out_file.get("result", "") or "")

        show_compact("single .py (main)", out_file, args.log_chars, args.verbose, inline_fallback_ret=inline_ret)

        # ==================== 2) Bundle .zip ====================
        if args.server_root:
            bdir_server = pathlib.Path(args.server_root) / f"skapi_{os.getpid()}" / "bundle"
            bdir_server.mkdir(parents=True, exist_ok=True)
            _, bzip_server = make_bundle_zip(str(bdir_server))
            if args.show_tree:
                tree_print(str(bdir_server))
                print(f"[ZIP] {bzip_server} ({os.path.getsize(bzip_server)} bytes)")

            out_zip = _post_json(
                f"{API_BASE}/gateway/submit-main-bundle",
                {
                    "bundle_path": bzip_server,
                    "entrypoint": "main.py",
                    "main_args": [4],
                    "main_kwargs": {"y": 11},
                    "pyver": args.pyver,
                    "reqs": args.reqs,
                    "stream": False,
                }
            )
            inline_ret_zip = None
        else:
            code2 = inline_code_for_bundle(4, 11)
            out_zip = _post_json(
                f"{API_BASE}/gateway/submit?stream=false",
                {
                    "code": code2,
                    "pyver": args.pyver,
                    "reqs": args.reqs,
                    "publish_mode": "explicit+sqsh",
                    "force_publish": False,
                }
            )
            inline_ret_zip = _parse_return_marker(out_zip.get("result", "") or "")

        show_compact("bundle .zip (main)", out_zip, args.log_chars, args.verbose, inline_fallback_ret=inline_ret_zip)

        # ==================== Résumé / checks ====================
        # server-path -> on préfère meta.function_return ; inline -> on utilise parse __RET__=
        def _ret_of(res: Dict[str, Any], inline_guess: Optional[dict]) -> Optional[dict]:
            meta = res.get("meta") or {}
            return meta.get("function_return") if meta.get("function_return") is not None else inline_guess

        ret_file = _ret_of(out_file, inline_ret)
        ret_zip  = _ret_of(out_zip,  inline_ret_zip)

        ok_file = out_file.get("ok") and (ret_file == {"sum": 12})
        ok_zip  = out_zip.get("ok")  and (ret_zip  == {"value": 225})

        print("\n" + "="*40)
        print("SUMMARY")
        print("="*40)
        print(f"[single .py main]  {'✅' if ok_file else '❌'} return={ret_file}")
        print(f"[bundle .zip main] {'✅' if ok_zip else '❌'} return={ret_zip}")

        if ok_file and ok_zip:
            print("\n>>> ALL TESTS PASSED ✅\n")
        else:
            print("\n>>> SOME TESTS FAILED ❌\n")
            sys.exit(1)

    finally:
        shutil.rmtree(tmpdir_local, ignore_errors=True)

if __name__ == "__main__":
    try:
        main()
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {API_BASE}: {e}")
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}")
        sys.exit(11)
