#!/usr/bin/env python3
# run_cancel_demo.py — test d'interruption (cancel) d'un job Ray via FunctoryRayClient
# ⚠️ Prérequis: Ray 2.44.x (cluster), le client Python peut être différent du worker
# - Lance un job long (boucle avec sleep)
# - Patiente quelques secondes
# - Envoie un cancel
# - Attend la terminaison
# - Tente de récupérer le résultat (gère les cas "cancelled")

import os
import sys
import time

HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)

from functory_ray_client import FunctoryRayClient

try:
    # Si ray est dispo côté driver, on enrichit les messages d'erreurs
    from ray import exceptions as ray_exceptions  # type: ignore
except Exception:  # pragma: no cover
    ray_exceptions = None


def _build_client() -> FunctoryRayClient:
    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="numpy==2.1.1 pandas==2.2.2",
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )


def _payload_code_long() -> str:
    # Boucle longue pour nous laisser le temps d'interrompre
    return r"""
import time, sys, os
print("[DEMO] start long task (pid=%s)" % os.getpid()); sys.stdout.flush()
for i in range(1, 10_000):
    print(f"[DEMO] tick {i}"); sys.stdout.flush()
    time.sleep(0.5)
"""


def main() -> None:
    """
    Mode CLI — affiche les étapes comme le script d'origine.
    """
    client = _build_client()

    # 1) Lancer le job en mode détaché (on récupère un job_id immédiatement)
    print("=== LAUNCH (detach) ===")
    launch = client.submit(
        code=_payload_code_long(),
        pyver="3.11.11",
        reqs="",              # rapide (pas d'install lourde)
        stream=False,
        detach=True,          # <-- clé pour pouvoir annuler ensuite
    )
    job_id = (launch.get("meta") or {}).get("job_id")
    if not job_id:
        print("Impossible de récupérer un job_id — abort.")
        sys.exit(1)

    print(f"Job lancé: {job_id}")
    print("Vérification initiale... done? ", client.is_done(job_id))

    # 2) Attendre un peu (le job tourne)
    wait_before_cancel_s = 4.0
    print(f"Attente {wait_before_cancel_s:.1f}s avant annulation...")
    t0 = time.time()
    while time.time() - t0 < wait_before_cancel_s:
        time.sleep(0.5)
        # Petits checks non bloquants
        if client.is_done(job_id):
            print("Le job s'est terminé avant annulation.")
            break

    # 3) Envoyer le cancel
    print("=== CANCEL ===")
    sent = client.cancel(job_id, force=True, recursive=True)
    print("Signal d'annulation envoyé:", bool(sent))

    # 4) Attendre la terminaison (timeout raisonnable)
    print("=== WAIT FOR TERMINATION ===")
    finished = client.wait(job_id, timeout_s=20.0)
    print("Terminé (ou timeout atteint):", bool(finished))

    # 5) Essayer de récupérer le résultat (peut lever si annulé)
    print("=== RESULT (post-cancel) ===")
    try:
        res = client.result(job_id, timeout_s=0.1)
        # Si votre worker gère proprement l'annulation, il peut renvoyer un dict avec cancelled=True
        ok = res.get("ok")
        cancelled = res.get("cancelled") or False
        print("ok:", ok, "| cancelled flag:", cancelled)
        print("--- RESULT.STDOUT ---")
        print(res.get("result_stdout", ""))
        print("--- LOGS ---")
        print(res.get("stdout", ""))
        # Si on arrive ici après cancel, c'est que la tâche a pu renvoyer proprement quelque chose.
        # On sort avec 0.
        sys.exit(0)
    except Exception as e:  # levé en cas d'annulation "hard" (RayTaskError/TaskCancelledError)
        etype = e.__class__.__name__
        print(f"[INFO] Exception attendue après annulation: {etype}")
        if ray_exceptions:
            # Quelques types fréquents: TaskCancelledError, RayTaskError, ObjectLostError
            pass
        # On considère que le cancel est validé si job terminé
        if client.is_done(job_id):
            print("Job annulé et terminé.")
            sys.exit(0)
        else:
            print("Job non terminé après exception — échec.")
            sys.exit(1)


if __name__ == "__main__":
    main()
