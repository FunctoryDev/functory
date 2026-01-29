#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
cluster_clean_workers.py — Nettoyage intégral des résidus de runs sur TOUS les workers Ray,
puis vérification que tout a bien été nettoyé.

- Nettoie : envs micromamba clonés, tmp Functory, caches temporaires, montages squashfs, etc.
- Cible : tous les nœuds "Alive" (head exclu par défaut, ajoutable via --include-head)
- Parallélisme : configurable via --parallel
- Vérification : ignore les répertoires vides et ne compte que les fichiers restants.
"""

import argparse
import os
import sys
import heapq
from typing import List, Dict, Any, Tuple

import ray
from ray.util.scheduling_strategies import NodeAffinitySchedulingStrategy


# Cibles par défaut à nettoyer ET vérifier
DEFAULT_DIRS = [
    "/tmp/functory-envs",
    "/tmp/functory-tmp",
    "/dev/shm/functory",
    "/var/tmp/functory",
]

# Globs supplémentaires (montages/dirs éphémères)
DEFAULT_GLOBS = [
    "/tmp/sqsh-lower-*",
    "/tmp/lz4-explicit-*",
    "/tmp/repack-*",
    "/tmp/prepack-*",
    "/tmp/home-*",
    "/tmp/mpl-*",
    "/tmp/pip-*",
    "/tmp/numba-*",
    "/tmp/hf-*",
]

# Montages à traquer
MOUNT_POINTS_HINT_GLOBS = [
    "/tmp/sqsh-lower-*",
]


# ---------------------- DÉCOUVERTE DES NŒUDS ----------------------

def _normalize_nodes_from_state() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        from ray.util import state as ray_state
        nodes = ray_state.list_nodes()
        for n in nodes:
            if hasattr(n, "as_dict"):
                d = n.as_dict()
            elif hasattr(n, "to_dict"):
                d = n.to_dict()
            elif isinstance(n, dict):
                d = n
            else:
                d = getattr(n, "__dict__", {}) or {}

            node_id = d.get("node_id") or d.get("NodeID")
            host = d.get("node_name") or d.get("NodeManagerHostname") or d.get("node_ip") or d.get("NodeManagerAddress")
            ip = d.get("node_ip") or d.get("NodeManagerAddress")
            alive = bool(d.get("alive", d.get("Alive", True)))
            node_type = (d.get("node_type") or d.get("NodeType") or "").lower()
            is_head = (node_type == "head")

            out.append({
                "NodeID": node_id,
                "NodeManagerHostname": host,
                "NodeManagerAddress": ip,
                "Alive": alive,
                "is_head": is_head,
                "Resources": d.get("resources_total") or d.get("ResourcesTotal") or d.get("resources") or d.get("Resources") or {},
            })
    except Exception:
        out = []
    return out


def _normalize_nodes_from_legacy() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        for n in ray.nodes():
            out.append({
                "NodeID": n.get("NodeID"),
                "NodeManagerHostname": n.get("NodeManagerHostname") or n.get("NodeManagerAddress"),
                "NodeManagerAddress": n.get("NodeManagerAddress"),
                "Alive": n.get("Alive", False),
                "is_head": None,
                "Resources": n.get("Resources", {}) or {},
            })
    except Exception:
        pass
    return out


def list_cluster_nodes() -> List[Dict[str, Any]]:
    nodes = _normalize_nodes_from_state()
    if not nodes:
        nodes = _normalize_nodes_from_legacy()
        heads = [n for n in nodes if float((n.get("Resources") or {}).get("CPU", 0) or 0) == 0.0]
        if heads:
            heads[0]["is_head"] = True
        elif nodes:
            alive_nodes = [n for n in nodes if n.get("Alive")]
            if alive_nodes:
                alive_nodes[0]["is_head"] = True
    for n in nodes:
        if n.get("is_head") is None:
            n["is_head"] = False
        n["Alive"] = bool(n.get("Alive"))
    return nodes


def pick_nodes(include_head: bool) -> List[Dict[str, Any]]:
    nodes = list_cluster_nodes()
    live = [n for n in nodes if n.get("Alive")]
    if not include_head:
        live = [n for n in live if not n.get("is_head")]
    return live


# ---------------------- TÂCHES REMOTES (EXÉCUTÉES SUR LES WORKERS) ----------------------

@ray.remote
def clean_on_node(
    target_dirs: List[str],
    target_globs: List[str],
    aggressive: bool = True,
) -> Dict[str, Any]:
    """
    Nettoie (sur le nœud courant) :
      - unmount forcé des montages 'squashfs'/'fuse' sous /tmp/sqsh-lower-*
      - suppression récursive des entrées ciblées
    NOTE: ne recrée PAS les sous-dossiers supprimés (on garde seulement les répertoires racine cibles).
    """
    import os, shutil, glob, subprocess

    logs = []
    stats = {"unmounted": [], "removed": [], "errors": []}

    def run(cmd):
        p = subprocess.run(cmd, capture_output=True, text=True)
        return p.returncode, (p.stdout or ""), (p.stderr or "")

    # 1) Unmount des montages connus (squashfs/fuse)
    for mp in glob.glob("/tmp/sqsh-lower-*"):
        try:
            is_mnt = False
            try:
                is_mnt = os.path.ismount(mp)
            except Exception:
                is_mnt = True
            if not is_mnt:
                continue
            run(["bash", "-lc", f"fusermount -u {mp} 2>/dev/null || true"])
            run(["bash", "-lc", f"umount {mp} 2>/dev/null || true"])
            still = False
            try:
                still = os.path.ismount(mp)
            except Exception:
                pass
            if not still:
                stats["unmounted"].append(mp)
            else:
                logs.append(f"[umount] still mounted: {mp}")
        except Exception as e:
            stats["errors"].append((mp, f"umount: {e}"))

    # 2) Suppression des dossiers/fichiers ciblés
    def _remove_path(p: str):
        try:
            if not p:
                return
            if os.path.islink(p) or os.path.isfile(p):
                try:
                    os.remove(p)
                    stats["removed"].append(p)
                except Exception as e:
                    stats["errors"].append((p, f"remove file/link: {e}"))
                return
            if os.path.isdir(p):
                try:
                    if aggressive:
                        try:
                            if os.path.ismount(p):
                                run(["bash", "-lc", f"fusermount -u {p} || true"])
                                run(["bash", "-lc", f"umount {p} || true"])
                        except Exception:
                            pass
                    shutil.rmtree(p, ignore_errors=True)
                    # ⚠️ ne PAS recréer p : on veut zéro sous-dossier
                    stats["removed"].append(p + "/**")
                except Exception as e:
                    stats["errors"].append((p, f"rmtree: {e}"))
        except Exception as e:
            stats["errors"].append((p, f"remove: {e}"))

    # Répertoires racine → on vide leur contenu (mais on garde le dossier racine)
    for d in target_dirs:
        if not d:
            continue
        try:
            os.makedirs(d, exist_ok=True)  # s'assure que la racine existe
            if os.path.isdir(d):
                for name in os.listdir(d):
                    _remove_path(os.path.join(d, name))
            else:
                _remove_path(d)
        except Exception as e:
            stats["errors"].append((d, f"walk: {e}"))

    # Globs
    import glob as _glob
    for pattern in target_globs:
        for p in _glob.glob(pattern):
            _remove_path(p)

    return {
        "ok": True,
        "unmounted": stats["unmounted"],
        "removed_count": len(stats["removed"]),
        "errors": stats["errors"],
        "logs": logs,
    }


@ray.remote
def verify_on_node(
    target_dirs: List[str],
    target_globs: List[str],
    mount_hint_globs: List[str],
    topn: int = 5,
    treat_empty_dirs_as_leftovers: bool = False,
) -> Dict[str, Any]:
    """
    Vérifie l'absence de résidus :
      - aucun mount actif dans les globs de hint
      - ne compte que les FICHIERS et les octets; les répertoires vides ne sont pas considérés comme des restes
      - rapporte top N plus gros fichiers restants
    """
    import os, glob, heapq

    report = {
        "mounts_left": [],
        "paths": {},   # path -> {exists, bytes, files, dirs, empty_dirs, samples:[(size, path), ...]}
        "globs_left": {},
    }

    # 1) Montages résiduels
    def _read_mounts() -> List[str]:
        try:
            with open("/proc/mounts", "r") as f:
                return f.read().splitlines()
        except Exception:
            return []

    mounts = _read_mounts()
    hint_set = set()
    for pat in mount_hint_globs:
        for m in glob.glob(pat):
            hint_set.add(os.path.abspath(m))

    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        dst = os.path.abspath(parts[1])
        fstype = parts[2].lower()
        if (fstype in ("squashfs", "fuse", "fuse.squashfuse", "fuse.squashfuse_ll")) and any(
            dst == h or dst.startswith(h.rstrip("/") + "/") for h in hint_set
        ):
            report["mounts_left"].append({"mountpoint": dst, "type": fstype})

    # 2) Stat des répertoires (bytes, files, dirs, empty_dirs) + top N
    def _dir_stat(path: str, topn_local: int) -> Tuple[int, int, int, int, list]:
        total_b = 0
        files = 0
        dirs = 0
        empty_dirs = 0
        top = []  # min-heap of (size, path)

        for root, dnames, fnames in os.walk(path, followlinks=False):
            dirs += len(dnames)
            # compte des fichiers
            for fn in fnames:
                fp = os.path.join(root, fn)
                try:
                    st = os.lstat(fp)
                    sz = st.st_size
                    total_b += sz
                    files += 1
                    if len(top) < topn_local:
                        heapq.heappush(top, (sz, fp))
                    else:
                        if sz > top[0][0]:
                            heapq.heapreplace(top, (sz, fp))
                except Exception:
                    pass
            # détection de répertoires vides (approximative mais ok ici)
            for dn in dnames:
                dp = os.path.join(root, dn)
                try:
                    if not any(os.scandir(dp)):
                        empty_dirs += 1
                except Exception:
                    pass

        top_sorted = sorted(top, key=lambda x: x[0], reverse=True)
        return total_b, files, dirs, empty_dirs, top_sorted

    for d in target_dirs:
        exists = os.path.exists(d)
        entry = {"exists": exists, "bytes": 0, "files": 0, "dirs": 0, "empty_dirs": 0, "samples": []}
        if exists and os.path.isdir(d):
            b, f, di, edi, samples = _dir_stat(d, topn)
            entry.update({
                "bytes": int(b), "files": int(f), "dirs": int(di), "empty_dirs": int(edi),
                "samples": [(int(sz), p) for (sz, p) in samples],
            })
        report["paths"][d] = entry

    # 3) Globs résiduels (après nettoyage, il ne devrait rien rester)
    for pat in target_globs:
        left = []
        for p in glob.glob(pat):
            left.append(p)
        if left:
            report["globs_left"][pat] = left

    # Synthèse : ne considère comme "restes" que des fichiers (et octets); les dossiers vides sont ignorés
    total_left_bytes = sum(v["bytes"] for v in report["paths"].values())
    total_left_files = sum(v["files"] for v in report["paths"].values())
    total_left_dirs = sum(v["dirs"] for v in report["paths"].values())
    total_empty_dirs = sum(v["empty_dirs"] for v in report["paths"].values())

    # Option stricte : si demandé, les répertoires vides comptent aussi comme restes
    if treat_empty_dirs_as_leftovers:
        total_left_files += total_empty_dirs

    report["summary"] = {
        "leftover_bytes": int(total_left_bytes),
        "leftover_files": int(total_left_files),
        "leftover_dirs": int(total_left_dirs),
        "empty_dirs": int(total_empty_dirs),
        "leftover_mounts": len(report["mounts_left"]),
    }
    return report


# ---------------------- LOGIQUE DRIVER ----------------------

def _fmt_node(n: Dict[str, Any]) -> str:
    host = n.get("NodeManagerHostname") or n.get("NodeManagerAddress") or "?"
    nid = str(n.get("NodeID") or "")[:8]
    return f"{host} {nid}"


def run_parallel_per_node(
    nodes: List[Dict[str, Any]],
    fn,
    kwargs: Dict[str, Any],
    parallel: int,
):
    results = []
    for i in range(0, len(nodes), max(1, parallel)):
        batch = nodes[i: i + max(1, parallel)]
        refs = []
        for n in batch:
            node_id = n["NodeID"]
            refs.append(
                fn.options(
                    scheduling_strategy=NodeAffinitySchedulingStrategy(
                        node_id=node_id, soft=False
                    )
                ).remote(**kwargs)
            )
        results.extend(ray.get(refs))
    return results


def fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    units = ["KB", "MB", "GB", "TB", "PB", "EB"]
    v = float(n)
    for u in units:
        v /= 1024.0
        if v < 1024.0:
            return f"{v:.2f} {u}"
    return f"{v:.2f} ZB"


def main():
    ap = argparse.ArgumentParser(description="Nettoie tous les workers Ray + vérifie le nettoyage.")
    ap.add_argument("--ray", default=None, help="Adresse Ray (ex: ray://localhost:31001)")
    ap.add_argument("--parallel", type=int, default=2, help="Nb de nœuds nettoyés en parallèle (default: 2)")
    ap.add_argument("--include-head", action="store_true", help="Inclure le head node dans le nettoyage")
    ap.add_argument("--no-fail-on-leftovers", action="store_true", help="Ne pas retourner un code d’erreur si des résidus subsistent")
    ap.add_argument("--treat-empty-dirs-as-leftovers", action="store_true", help="Mode strict: compte aussi les dossiers vides comme restes")
    # possibilités d’override
    ap.add_argument("--add-dir", action="append", default=[], help="Répertoire à ajouter aux cibles de nettoyage/vérif (répétable)")
    ap.add_argument("--add-glob", action="append", default=[], help="Glob à ajouter aux cibles (répétable)")
    args = ap.parse_args()

    # Connexion Ray (fallback sur env + défaut explicite demandé)
    ray_addr = args.ray or os.environ.get("RAY_ADDRESS") or "ray://localhost:31001"
    ray.init(ray_addr, ignore_reinit_error=True, log_to_driver=True)

    # Cibles effectives
    target_dirs = list(DEFAULT_DIRS) + args.add_dir
    target_globs = list(DEFAULT_GLOBS) + args.add_glob

    # Sélection des nœuds
    nodes = pick_nodes(include_head=args.include_head)
    if not nodes:
        print("[INFO] Aucun nœud 'Alive' détecté.")
        sys.exit(0)

    print(f"[INFO] Nœuds ciblés : {len(nodes)}")
    for n in nodes:
        print(" -", _fmt_node(n))

    # 1) Nettoyage
    print("\n[STEP] Nettoyage en cours…")
    clean_kwargs = dict(target_dirs=target_dirs, target_globs=target_globs, aggressive=True)
    clean_res = run_parallel_per_node(nodes, clean_on_node, clean_kwargs, args.parallel)
    for n, r in zip(nodes, clean_res):
        errs = r.get("errors") or []
        print(f"  - {_fmt_node(n):<30} unmounted={len(r.get('unmounted', []))} removed={r.get('removed_count',0)} errors={len(errs)}")
    if any(r.get("errors") for r in clean_res):
        print("  [WARN] Des erreurs ont été rencontrées pendant la suppression (souvent bénignes).")

    # 2) Vérification
    print("\n[STEP] Vérification post-nettoyage…")
    verify_kwargs = dict(
        target_dirs=target_dirs,
        target_globs=target_globs,
        mount_hint_globs=MOUNT_POINTS_HINT_GLOBS,
        topn=5,
        treat_empty_dirs_as_leftovers=args.treat_empty_dirs_as_leftovers,
    )
    ver_res = run_parallel_per_node(nodes, verify_on_node, verify_kwargs, args.parallel)

    leftovers_nodes = 0
    mounts_left_total = 0
    print("\n===== RÉSULTATS PAR NŒUD =====")
    for n, rep in zip(nodes, ver_res):
        host = n.get("NodeManagerHostname") or n.get("NodeManagerAddress")
        summ = rep.get("summary") or {}
        b = int(summ.get("leftover_bytes", 0))
        files = int(summ.get("leftover_files", 0))
        m = int(summ.get("leftover_mounts", 0))
        mounts_left_total += m
        status = "OK" if (b == 0 and files == 0 and m == 0) else "LEFTOVERS"
        if status != "OK":
            leftovers_nodes += 1
        print(f"- {host:<30} {status:>10}  bytes={fmt_bytes(b):>10}  files={files:>6}  mounts={m}")

        if status != "OK":
            # top 5 fichiers restants
            for path, entry in (rep.get("paths") or {}).items():
                if entry.get("files", 0) > 0:
                    samples = entry.get("samples") or []
                    if samples:
                        print(f"    [samples] {path}:")
                        for sz, pth in samples[:5]:
                            print(f"      - {fmt_bytes(sz):>10}  {pth}")

    print("\n===== SYNTHÈSE =====")
    total_nodes = len(nodes)
    ok_nodes = total_nodes - leftovers_nodes
    print(f"Total nœuds    : {total_nodes}")
    print(f"Nœuds OK       : {ok_nodes}")
    print(f"Nœuds avec restes : {leftovers_nodes}")
    print(f"Montages restants  : {mounts_left_total}")

    if (leftovers_nodes > 0 or mounts_left_total > 0) and not args.no_fail_on_leftovers:
        print("\n[FAIL] Des résidus subsistent. Tu peux relancer avec --include-head / --parallel plus élevé,")
        print("       ajouter des cibles avec --add-dir / --add-glob,")
        print("       ou activer le mode strict --treat-empty-dirs-as-leftovers si nécessaire.")
        sys.exit(2)

    print("\n[OK] Vérification terminée : cluster propre.")
    sys.exit(0)


if __name__ == "__main__":
    main()
