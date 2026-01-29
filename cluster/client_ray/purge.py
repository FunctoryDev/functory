#!/usr/bin/env python3
import ray

# Connexion au cluster
ray.init(address="ray://localhost:31001", ignore_reinit_error=True)

print("=== Purge Ray ===")

# 1. Cancel toutes les tâches encore référencées dans le cluster
try:
    # Liste des objets en cours (tasks en attente ou running)
    object_refs = ray._private.worker.global_worker.core_worker.get_owned_object_refs()
    print(f"Found {len(object_refs)} object refs to cancel")
    for ref in object_refs:
        try:
            ray.cancel(ref, force=True)
            print(f"[CANCELLED] {ref}")
        except Exception as e:
            print(f"[WARN] could not cancel {ref}: {e}")
except Exception as e:
    print(f"[WARN] could not enumerate object refs: {e}")

# 2. Option radicale : kill tous les actors
try:
    actors = ray.state.actors().keys()
    print(f"Found {len(actors)} actors to kill")
    for aid in actors:
        try:
            ray.kill(aid, no_restart=True)
            print(f"[KILLED] {aid}")
        except Exception as e:
            print(f"[WARN] could not kill {aid}: {e}")
except Exception as e:
    print(f"[WARN] could not enumerate actors: {e}")

print("=== Purge complete ===")
