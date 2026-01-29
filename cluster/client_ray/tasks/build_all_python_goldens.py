#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Build de golden envs Python pour TOUTES les versions (3.9.0 <= v < 4.0.0)
disponibles sur conda-forge, en s'appuyant uniquement sur le CLUSTER (workers).

- Découverte des versions via un job worker: `micromamba repoquery --json`
- Build/publish via FunctoryRayClient.submit (ta pipeline existante)
- Options: --parallel, --skip-existing, --include-prerelease, --dry-run

Exemples:

python build_all_python_goldens.py \
  --ray ray://localhost:31001 \
  --reqs "numpy==2.1.1 pandas==2.2.2" \
  --min 3.9.0 --maxlt 4.0.0 \
  --parallel 3 \
  --skip-existing

Prérequis cluster:
- Ray 2.44.1
- Image worker avec micromamba + squashfs-tools + lz4 (selon publish_mode)
- Ton module backend/functory_ray_client.py est accessible (working_dir propagé)
"""

import argparse
import json
import sys
import time
from pathlib import Path

# Import du client et de quelques helpers/constantes depuis ton module
sys.path.append(str(Path(__file__).parent))
from backend.object.functory_ray_client import (  # type: ignore
    FunctoryRayClient,
    MICROMAMBA_BIN,
    GOLDEN_ROOT,
    _sqsh_path,
    _sidecar_explicit,
    PUBLISH_MODE,
)


def parse_args():
    p = argparse.ArgumentParser(description="Build ALL Python golden envs (3.9.0 .. <4.0.0) via cluster only")
    p.add_argument("--ray", default=None, help="Adresse Ray (ex: ray://localhost:31001). Si None → valeur par défaut du client.")
    p.add_argument("--channel", default="conda-forge", help="Canal conda/micromamba (default: conda-forge)")
    p.add_argument("--min", dest="min_version", default="3.9.0", help="Version min incluse (default: 3.9.0)")
    p.add_argument("--maxlt", dest="max_version_lt", default="4.0.0", help="Version max exclue (default: 4.0.0)")
    p.add_argument("--reqs", default="", help="Dépendances à installer (ex: \"numpy==2.1.1 pandas==2.2.2\"). Vide = base Python.")
    p.add_argument("--parallel", type=int, default=2, help="Nb de builds en parallèle (default: 2)")
    p.add_argument("--skip-existing", action="store_true", help="Saute les versions déjà présentes (sqsh/explicit) côté worker")
    p.add_argument("--include-prerelease", action="store_true", help="Inclure pré-releases (a/b/rc)")
    p.add_argument("--dry-run", action="store_true", help="Liste les versions détectées sans lancer de build")
    return p.parse_args()


# ---------- utilitaires exécutés via le worker (en utilisant client.submit) ----------

def worker_repoquery_versions(client: FunctoryRayClient, channel: str, min_v: str, maxlt_v: str, include_prerelease: bool):
    """
    Exécute dans le worker: micromamba repoquery --json pour lister les versions python dans l'intervalle.
    Retourne une liste triée (str) côté driver.
    """
    code = f"""
import json, re, shlex, subprocess

MICRO = {repr(MICROMAMBA_BIN)}
CHANNEL = {repr(channel)}
MINV = {repr(min_v)}
MAXLT = {repr(maxlt_v)}
INCL_PRE = {repr(include_prerelease)}  # <-- bool natif Python

def run(cmd):
    if isinstance(cmd, str):
        cmd = shlex.split(cmd)
    return subprocess.run(cmd, capture_output=True, text=True)

spec = f"python>={{MINV}},<{{MAXLT}}"
r = run([MICRO, "repoquery", "search", "--json", "-c", CHANNEL, spec])
if r.returncode != 0:
    print(json.dumps({{"ok": False, "stderr": r.stderr, "stdout": r.stdout}}))
    raise SystemExit(0)

data = json.loads(r.stdout)
pkgs = (data.get("result") or {{}}).get("pkgs") or []
def is_pre(v: str) -> bool:
    return bool(re.search(r"(a|b|rc)\\d*$", v or ""))

# Tri robuste
def vtuple(v: str):
    core = re.split("(a|b|rc)", v)[0]
    parts = (core or "").split(".")
    out = []
    for p in parts: 
        try: out.append(int(p))
        except: out.append(0)
    while len(out) < 3: out.append(0)
    return tuple(out[:3])

vers = set()
for pkg in pkgs:
    if pkg.get("name") != "python": 
        continue
    v = str(pkg.get("version","")).strip()
    if not v: 
        continue
    if not INCL_PRE and is_pre(v): 
        continue
    vers.add(v)

out = sorted(vers, key=vtuple)
print(json.dumps({{"ok": True, "versions": out}}))
"""
    res = client.submit(code=code, pyver=client.default_pyver, reqs="")
    if not res.get("ok"):
        err = (res.get("error") or "").strip()
        raise RuntimeError(f"repoquery worker failed: {err}")
    try:
        payload = json.loads(res.get("result", "").strip())
    except Exception as e:
        raise RuntimeError(f"Invalid JSON from worker repoquery: {e}\nRaw:\n{res.get('result')}")
    if not payload.get("ok"):
        raise RuntimeError(f"repoquery stderr:\n{payload.get('stderr')}\nstdout:\n{payload.get('stdout')}")
    return payload.get("versions") or []


def worker_path_exists(client: FunctoryRayClient, path: str) -> bool:
    code = f"import os; print('1' if os.path.exists({path!r}) else '0')"
    res = client.submit(code=code, pyver=client.default_pyver, reqs="")
    return bool(res.get("ok")) and res.get("result", "").strip().endswith("1")


def maybe_skip_existing_base(client: FunctoryRayClient, pyver: str, reqs: str) -> bool:
    """
    Skip conservateur quand reqs == '' (on connaît exactement le nom: 'py-<ver>').
    Pour des deps exactes, le nom final dépendra des versions réellement installées
    -> on ne skip pas agressivement (ça éviterait des faux-positifs).
    """
    if (reqs or "").strip():
        return False
    env_name = f"py-{pyver}"
    sqsh = _sqsh_path(GOLDEN_ROOT, env_name)
    side = _sidecar_explicit(GOLDEN_ROOT, env_name)
    return worker_path_exists(client, sqsh) or worker_path_exists(client, side)


def build_one(client: FunctoryRayClient, pyver: str, reqs: str) -> dict:
    # Code trivial — déclenche ta pipeline de build/publish
    code = "import sys; print('[FUNCTORY] golden build trigger'); print('PY', sys.version.split()[0])"
    return client.submit(code=code, pyver=pyver, reqs=reqs)


# --------------------------------- main ---------------------------------

def main():
    args = parse_args()

    # 1) Init client (respecte ta démo)
    client = FunctoryRayClient(
        ray_addr=args.ray or "ray://localhost:31001",
        default_pyver="3.11.11",                  # comme ta démo (worker doit avoir exactement cette version)
        default_reqs="numpy==2.1.1 pandas==2.2.2",
        publish_after_run=True,
        publish_mode=PUBLISH_MODE,                # ex: "explicit+sqsh"
        cleanup=True,
        auto_init_ray=True,
    )

    # 2) Découverte EXHAUSTIVE des versions sur le cluster
    versions = worker_repoquery_versions(
        client,
        channel=args.channel,
        min_v=args.min_version,
        maxlt_v=args.max_version_lt,
        include_prerelease=args.include_prerelease,
    )
    if not versions:
        print("[INFO] Aucune version trouvée sur conda-forge dans l'intervalle demandé.")
        return

    print(f"[INFO] Versions détectées sur le cluster ({len(versions)}):")
    for v in versions:
        print(" -", v)

    if args.dry_run:
        print("\n[DRY-RUN] Fin — aucun build lancé.")
        return

    # 3) Lancement contrôlé (parallel)
    par = max(1, int(args.parallel))
    inflight = []
    launched = 0
    skipped = 0
    ok_count = 0
    fail_count = 0

    def drain_one():
        nonlocal ok_count, fail_count
        if not inflight:
            return
        ver, res = inflight.pop(0)
        if res.get("ok"):
            ok_count += 1
            meta = res.get("meta", {}) or {}
            name = meta.get("golden_exact_name")
            pub = meta.get("published", {})
            print(f"[OK] py-{ver} → {name} | published={pub}")
        else:
            fail_count += 1
            print(f"[FAIL] py-{ver} → {(res.get('error') or '').strip()}")

    for ver in versions:
        if args.skip_existing and maybe_skip_existing_base(client, ver, args.reqs):
            print(f"[SKIP] py-{ver} (déjà présent côté worker)")
            skipped += 1
            continue

        while len(inflight) >= par:
            drain_one()

        print(f"[LAUNCH] py-{ver} with reqs='{args.reqs}'")
        res = build_one(client, ver, args.reqs)
        inflight.append((ver, res))
        launched += 1
        time.sleep(0.15)  # petite respiration

    while inflight:
        drain_one()

    print("\n===== RÉSUMÉ =====")
    print(f"Versions totales     : {len(versions)}")
    print(f"Lancées              : {launched}")
    print(f"Skip existants       : {skipped}")
    print(f"Succès               : {ok_count}")
    print(f"Échecs               : {fail_count}")
    if fail_count:
        print("→ Inspecte les logs pour les cas en échec (dépendent des binaires dispo dans l'image worker).")


if __name__ == "__main__":
    main()
