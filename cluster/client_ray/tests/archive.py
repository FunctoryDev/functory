#!/usr/bin/env python3
# test_archive.py — test minimal avec FunctoryRayClient
# ⚠️ Prérequis stricts: Ray 2.44.1 (cluster), Python 3.11.11 (worker)

import os
import sys
HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)
#!/usr/bin/env python3
# test_archive.py — test détaillé bundle ZIP pour FunctoryRayClient
# ⚠️ Prérequis stricts: Ray 2.44.1 (cluster), Python 3.11.11 (worker)

import os, sys, io, zipfile, tempfile, pathlib, shutil, textwrap, time, re
from typing import Tuple, Dict, Any

# OPTIONNEL: si le client est dans un autre répertoire
# ICI on suppose functory_ray_client.py est dans le même dossier que ce script.
HERE = pathlib.Path(__file__).parent.resolve()
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from functory_ray_client import FunctoryRayClient

# ---------- Utils d’affichage ----------
def human_size(n: int) -> str:
    for unit in ["B","KB","MB","GB","TB"]:
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.0f}PB"

def print_tree(root: pathlib.Path):
    print("\n[LOCAL] Arborescence du bundle:")
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_dir():
            print(f"  [D] {rel}/")
        else:
            try:
                sz = p.stat().st_size
            except Exception:
                sz = 0
            print(f"  [F] {rel}  ({human_size(sz)})")

def head_file(p: pathlib.Path, n=12) -> str:
    try:
        text = p.read_text(encoding="utf-8")
    except Exception as e:
        return f"<< lecture impossible: {e} >>"
    lines = text.splitlines()
    head = lines[:n]
    tail_flag = " ...\n" if len(lines) > n else "\n"
    return "\n".join(head) + tail_flag

def print_sources_preview(root: pathlib.Path):
    print("\n[LOCAL] Aperçu des sources (extraits):")
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root)
        print(f"\n--- {rel} ---")
        print(head_file(p))

# ---------- Construction du bundle ----------
def build_demo_bundle(tmp_root: str) -> Tuple[str, str]:
    """
    Crée un dossier éphémère avec plusieurs fichiers Python + main.py,
    puis fabrique l’archive .zip.
    Retourne (bundle_dir, zip_path) sous forme de str.
    """
    bundle_dir = pathlib.Path(tempfile.mkdtemp(prefix="functory-bundle-", dir=tmp_root))
    (bundle_dir / "mypkg").mkdir(parents=True, exist_ok=True)

    (bundle_dir / "utils.py").write_text(textwrap.dedent("""\
        import time

        def banner(msg: str):
            print("="*8, msg, "="*8, flush=True)

        def wait_and_tick(n: int, dt: float = 0.05):
            for i in range(1, n+1):
                print(f"[bundle tick] {i}/{n}", flush=True)
                time.sleep(dt)
    """), encoding="utf-8")

    (bundle_dir / "mypkg" / "__init__.py").write_text(textwrap.dedent("""\
        __all__ = ["mathops"]
        __version__ = "0.1.0"
    """), encoding="utf-8")

    (bundle_dir / "mypkg" / "mathops.py").write_text(textwrap.dedent("""\
        def add(a, b):
            return a + b

        def triangular(n: int):
            # somme 1..n
            return n*(n+1)//2
    """), encoding="utf-8")

    (bundle_dir / "main.py").write_text(textwrap.dedent("""\
        import argparse, sys
        from utils import banner, wait_and_tick
        from mypkg.mathops import add, triangular

        def main():
            p = argparse.ArgumentParser()
            p.add_argument("--name", default="Adrien", help="Nom à saluer")
            p.add_argument("--n", type=int, default=10, help="Compteur pour la boucle de démo")
            args = p.parse_args()

            banner("Demo bundle start")
            print(f"Hello {args.name}!", flush=True)
            print("add(2, 3) ->", add(2,3), flush=True)
            print("triangular(n) ->", triangular(args.n), flush=True)

            # Boucle de logs: utile pour le streaming temps réel
            wait_and_tick(min(args.n, 25), 0.05)

            # Optionnel: vérifier numpy/pandas si dispos
            try:
                import numpy as np, pandas as pd
                print("NumPy:", np.__version__, "| Pandas:", pd.__version__, flush=True)
                print("sum(np.arange(5)) =", np.arange(5).sum(), flush=True)
            except Exception as e:
                print("[WARN] numpy/pandas non disponibles ou import échoué:", e, flush=True)

            banner("Demo bundle done")

        if __name__ == "__main__":
            main()
    """), encoding="utf-8")

    # ZIP
    zip_path = bundle_dir.with_suffix(".zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fs_obj in bundle_dir.rglob("*"):
            if fs_obj.is_file():
                arcname = str(fs_obj.relative_to(bundle_dir)).replace("\\", "/")
                zf.write(fs_obj, arcname)

    return str(bundle_dir), str(zip_path)

# ---------- Streaming callback ----------
def pretty(evt: Dict[str, Any]):
    k = evt.get("kind")
    if k == "log":
        print(evt.get("msg", ""), end="")
    else:
        print(f"▶ {evt.get('stage')}: {evt.get('msg','')}")

# ---------- Parsing du résultat pour résumé ----------
def summarize_result(stdout_text: str, run_args: list) -> None:
    print("\n=== RÉSUMÉ DE CE QUI A ÉTÉ TESTÉ ===")

    # 1) Arguments utilisés
    print(f"- Arguments passés à main.py : {run_args}")

    # 2) Hello <name>
    m_name = re.search(r"Hello\s+([^\!]+)!", stdout_text)
    if m_name:
        print(f"- Salutation capturée : Hello {m_name.group(1)}!")

    # 3) add(2, 3) ->
    m_add = re.search(r"add\(2,\s*3\)\s*->\s*([0-9]+)", stdout_text)
    if m_add:
        print(f"- Calcul add(2,3) = {m_add.group(1)}")

    # 4) triangular(n) ->
    m_tri = re.search(r"triangular\(n\)\s*->\s*([0-9]+)", stdout_text)
    if m_tri:
        print(f"- Calcul triangular(n) = {m_tri.group(1)}")

    # 5) Ticks
    ticks = re.findall(r"\[bundle tick] (\d+)/(\d+)", stdout_text)
    if ticks:
        last = ticks[-1]
        print(f"- Streaming de ticks observé : 1/{ticks[0][1]} → {last[0]}/{last[1]} (total lignes ticks: {len(ticks)})")

    # 6) Versions numpy/pandas
    m_np_pd = re.search(r"NumPy:\s*([0-9a-zA-Z\.\-]+)\s*\|\s*Pandas:\s*([0-9a-zA-Z\.\-]+)", stdout_text)
    if m_np_pd:
        print(f"- Versions libs : NumPy={m_np_pd.group(1)} ; Pandas={m_np_pd.group(2)}")

    # 7) Somme numpy
    m_sum = re.search(r"sum\(np\.arange\(5\)\)\s*=\s*([0-9]+)", stdout_text)
    if m_sum:
        print(f"- Vérification NumPy : sum(np.arange(5)) = {m_sum.group(1)}")

def main():
    # --- 0) Préparer le bundle
    local_tmp = tempfile.gettempdir()
    bundle_dir, zip_path = build_demo_bundle(local_tmp)
    bundle_dir_p = pathlib.Path(bundle_dir)

    print(f"[LOCAL] bundle_dir={bundle_dir}")
    print(f"[LOCAL] zip_path={zip_path}")

    # Affiche l’arborescence et un extrait des sources
    print_tree(bundle_dir_p)
    print_sources_preview(bundle_dir_p)

    # --- 1) Client Functory
    client = FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="numpy==2.1.1 pandas==2.2.2",
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )

    # Args testés
    run_args = ["--name", "YC", "--n", "12"]

    # --- 2) Exécution du bundle
    try:
        out = client.submit_bundle(
            bundle_path=zip_path,
            entrypoint="main.py",
            pyver="3.11.11",
            reqs="numpy==2.1.1 pandas==2.2.2",
            stream=True,
            on_event=pretty,
            run_args=run_args,
        )

        print("\n=== RESULT (stdout du script utilisateur) ===")
        result_stdout = out.get("result", "")
        print(result_stdout)

        print("=== LOGS (pipeline complet + stdout script) ===")
        print(out.get("logs", ""))

        if not out.get("ok", False):
            print("=== ERROR ===")
            err = out.get("error") or "Unknown error"
            print(err)
            rc = (out.get("meta") or {}).get("returncode")
            if rc is not None:
                print(f"Return code: {rc}")
            sys.exit(1)

        # --- 3) Résumé analysé automatiquement
        summarize_result(result_stdout, run_args)

        # --- 4) META utile
        meta = out.get("meta") or {}
        print("\n=== META SUMMARY ===")
        print("chosen:", meta.get("chosen"))
        print("python:", meta.get("python"))
        print("deps_installed:", meta.get("deps_installed"))
        print("golden_exact_name:", meta.get("golden_exact_name"))
        print("published:", meta.get("published"))
        print("timings (s):", meta.get("timings"))

    finally:
        # --- 5) Nettoyage local
        try:
            if os.path.isfile(zip_path):
                os.remove(zip_path)
        except Exception:
            pass
        try:
            if os.path.isdir(bundle_dir):
                shutil.rmtree(bundle_dir, ignore_errors=True)
        except Exception:
            pass

# ---------- Fonction réutilisable (sans prints) appelée par run_test ----------
def run_archive_test(
    ray_addr: str = "ray://localhost:31001",
    pyver: str = "3.11.11",
    reqs: str = "numpy==2.1.1 pandas==2.2.2",
    run_args: list | None = None,
    tmp_root: str | None = None,
    stream: bool = False,
) -> tuple[bool, Dict[str, Any]]:
    """
    Construit le bundle démo, exécute main.py via FunctoryRayClient,
    et retourne (success, result_dict) SANS affichage.
    """
    run_args = run_args or ["--name", "YC", "--n", "12"]
    tmp_root = tmp_root or tempfile.gettempdir()

    bundle_dir, zip_path = build_demo_bundle(tmp_root)

    client = FunctoryRayClient(
        ray_addr=ray_addr,
        default_pyver=pyver,
        default_reqs=reqs,
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )

    try:
        out = client.submit_bundle(
            bundle_path=zip_path,
            entrypoint="main.py",
            pyver=pyver,
            reqs=reqs,
            stream=stream,
            on_event=None,    # pas de callback ni prints ici
            run_args=run_args,
        )
        ok = bool(out.get("ok"))
        return ok, out
    finally:
        try:
            if os.path.isfile(zip_path):
                os.remove(zip_path)
        except Exception:
            pass
        try:
            if os.path.isdir(bundle_dir):
                shutil.rmtree(bundle_dir, ignore_errors=True)
        except Exception:
            pass

def run_test() -> bool:
    """
    Exécute le test d'archive.
    - Retourne True si succès
    - Lève une AssertionError si échec
    """
    ok, res = run_archive_test()
    if not ok:
        err = res.get("error") or "Unknown error"
        raise AssertionError(f"Archive test failed: {err}")
    return True

if __name__ == "__main__":
    main()
