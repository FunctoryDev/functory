#!/usr/bin/env python3
# run_main_compact_demo.py — démo compacte des modes "main()" (fichier & zip)

import os, sys, json, shutil, zipfile, tempfile, pathlib, argparse
from textwrap import dedent

# --- localisation du client (comme tes autres scripts) ---
HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)
from functory_ray_client import FunctoryRayClient

# ========================= Utils =========================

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
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]..."

def k_timings(meta: dict):
    t = (meta or {}).get("timings") or {}
    # On ne garde que le plus utile si présents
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

def show_compact(tag: str, out: dict, log_chars: int, verbose: bool):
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

    print(f"\n=== [{tag}] ===")
    print(f"OK ...............: {ok}")
    print(f"Python ...........: {py}")
    print(f"Chosen bootstrap .: {chosen}")
    print(f"Prefix used ......: {px}")
    print(f"Return (main) ....: {json.dumps(fr, ensure_ascii=False)}")

    if timings:
        print("Timings (s) ......:", json.dumps(timings))

    if not verbose:
        # Mode compact: on montre le stdout du run, puis un tout petit bout de logs
        if result_stdout.strip():
            print("\n-- RUN STDOUT (compact) --")
            print(truncate(result_stdout.strip(), log_chars))
        if logs.strip():
            print("\n-- LOGS (compact) --")
            print(truncate(logs.strip(), log_chars))
    else:
        # Mode verbeux
        if result_stdout.strip():
            print("\n-- RUN STDOUT (full) --")
            print(result_stdout.strip())
        if logs.strip():
            print("\n-- LOGS (full) --")
            print(logs.strip())

    if not ok:
        print("\n-- ERROR --")
        print(error.strip() or "(vide)")

    # Publication (résumé)
    if pub:
        pub_state = {k: bool(pub.get(k)) for k in ("explicit","lz4","sqsh","pip_sidecar","meta")}
        print("\nPublication .......:", json.dumps(pub_state))
    if errs:
        print("Publish errors ....:", errs)

# ==================== Payload builders ====================

def make_single_file(tmpdir: str) -> str:
    file_path = os.path.join(tmpdir, "single_main.py")
    code = dedent("""
        def main(a, b=3):
            # peu de bruit, juste un print minimal
            print(f"[single_main.py] a={a}, b={b}")
            return {"sum": a + b}
    """).lstrip()
    pathlib.Path(tmpdir).mkdir(parents=True, exist_ok=True)
    pathlib.Path(file_path).write_text(code, encoding="utf-8")
    return file_path

def make_bundle_zip(tmpdir: str) -> str:
    bundle_dir = os.path.join(tmpdir, "bundle_demo")
    os.makedirs(bundle_dir, exist_ok=True)
    (pathlib.Path(bundle_dir) / "main.py").write_text(dedent("""
        def main(x, y=10):
            # pas de logs inutiles, juste l’essentiel
            print("[bundle main.py] running")
            return {"value": (x + y) * (x + y)}
    """).lstrip(), encoding="utf-8")

    zip_path = os.path.join(tmpdir, "bundle_demo.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fs_obj in pathlib.Path(bundle_dir).rglob("*"):
            arcname = str(fs_obj.relative_to(bundle_dir)).replace("\\", "/")
            zf.write(fs_obj, arcname)
    return bundle_dir, zip_path

# ========================= Main ==========================

def main():
    ap = argparse.ArgumentParser(description="Démo compacte Functory main()")
    ap.add_argument("--ray", default="ray://localhost:31001")
    ap.add_argument("--pyver", default="3.12.6")
    ap.add_argument("--reqs", default="")
    ap.add_argument("--log-chars", type=int, default=600, help="Taille max des sorties affichées")
    ap.add_argument("--show-tree", action="store_true", help="Affiche l’arborescence temporaire")
    ap.add_argument("--verbose", action="store_true", help="Mode verbeux (logs complets)")
    args = ap.parse_args()

    client = FunctoryRayClient(
        ray_addr=args.ray,
        default_pyver="3.11.11",        # défaut client (peu importe ici)
        default_reqs="",
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )

    tmpdir = tempfile.mkdtemp(prefix="functory-compact-")
    try:
        # 1) Fichier .py isolé
        fpath = make_single_file(tmpdir)
        if args.show_tree:
            tree_print(tmpdir)

        out_file = client.submit_main_file(
            file_path=fpath,
            main_args=[7],
            main_kwargs={"b": 5},
            pyver=args.pyver,
            reqs=args.reqs,
            stream=False,            # <<< pas d’événements => moins de bruit
        )
        show_compact("single .py (main)", out_file, args.log_chars, args.verbose)

        # 2) Archive .zip
        bdir, bzip = make_bundle_zip(tmpdir)
        if args.show_tree:
            tree_print(bdir)
            print(f"[ZIP] {bzip} ({os.path.getsize(bzip)} bytes)")

        out_zip = client.submit_main_bundle(
            bundle_path=bzip,
            entrypoint="main.py",
            main_args=[4],
            main_kwargs={"y": 11},
            pyver=args.pyver,
            reqs=args.reqs,
            stream=False,            # <<< idem
        )
        show_compact("bundle .zip (main)", out_zip, args.log_chars, args.verbose)

        # Vérifications & résumé final
        ok_file = out_file.get("ok") and (out_file["meta"]["function_return"] == {"sum": 12})
        ok_zip  = out_zip.get("ok") and (out_zip["meta"]["function_return"] == {"value": 225})

        print("\n" + "="*40)
        print("SUMMARY")
        print("="*40)
        print(f"[single .py main]  {'✅' if ok_file else '❌'} return={out_file['meta']['function_return']}")
        print(f"[bundle .zip main] {'✅' if ok_zip else '❌'} return={out_zip['meta']['function_return']}")

        if ok_file and ok_zip:
            print("\n>>> ALL TESTS PASSED ✅\n")
        else:
            print("\n>>> SOME TESTS FAILED ❌\n")
            sys.exit(1)

    finally:
        # Nettoyage silencieux
        shutil.rmtree(tmpdir, ignore_errors=True)

if __name__ == "__main__":
    main()
