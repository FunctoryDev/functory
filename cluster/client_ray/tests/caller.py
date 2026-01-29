#!/usr/bin/env python3
# caller.py — orchestre: demo_call -> streaming -> archive -> main_mode

import sys
import time
import traceback

# --- Imports des tests (assurez-vous que ces modules sont dans le PYTHONPATH) ---
# demo_call = run_hardcoded.py
from demo_call import run_test as demo_call_run_test

# streaming = run_streaming_demo.py
from streaming import run_test as streaming_run_test

# archive = test_archive.py
from archive import run_test as archive_run_test, main as archive_main


STOP_ON_FAIL = True  # passe à False si tu veux exécuter tous les steps même en cas d'échec


def run_step(name: str, func) -> tuple[bool, float, str | None]:
    """
    Exécute une étape et renvoie (ok, duration_sec, error_msg).
    """
    print(f"\n=== [{name}] START ===")
    t0 = time.time()
    try:
        ok = bool(func())
        dt = time.time() - t0
        if ok:
            print(f"=== [{name}] OK ({dt:.2f}s) ===")
            return True, dt, None
        else:
            # Par convention, nos run_test renvoient True/exception ; False serait étonnant
            print(f"=== [{name}] FAILED (returned False) ({dt:.2f}s) ===")
            return False, dt, f"{name} returned False"
    except SystemExit as e:
        # au cas où une étape appellerait sys.exit()
        dt = time.time() - t0
        if e.code == 0:
            print(f"=== [{name}] OK (SystemExit 0) ({dt:.2f}s) ===")
            return True, dt, None
        else:
            msg = f"{name} exited with code {e.code}"
            print(f"=== [{name}] FAILED ({dt:.2f}s) ===\n{msg}")
            return False, dt, msg
    except AssertionError as e:
        dt = time.time() - t0
        msg = f"{type(e).__name__}: {e}"
        print(f"=== [{name}] FAILED ({dt:.2f}s) ===\n{msg}")
        return False, dt, msg
    except Exception as e:
        dt = time.time() - t0
        tb = traceback.format_exc(limit=6)
        msg = f"{type(e).__name__}: {e}\n{tb}"
        print(f"=== [{name}] FAILED ({dt:.2f}s) ===\n{msg}")
        return False, dt, msg


def run_main_mode_archive() -> bool:
    """
    'main_mode' = exécuter directement la fonction main() du test archive,
    en interceptant SystemExit pour ne pas quitter le process appelant.
    Retourne True si tout va bien, sinon lève AssertionError.
    """
    try:
        archive_main()  # peut faire des prints et potentiellement appeler sys.exit()
        return True
    except SystemExit as e:
        if e.code == 0:
            return True
        raise AssertionError(f"archive.main() exited with code {e.code}") from None


def main() -> int:
    results: list[tuple[str, bool, float, str | None]] = []

    steps = [
        ("demo_call", demo_call_run_test),
        ("streaming", streaming_run_test),
        ("archive", archive_run_test),
        ("main_mode", run_main_mode_archive),
    ]

    for name, fn in steps:
        ok, dt, err = run_step(name, fn)
        results.append((name, ok, dt, err))
        if not ok and STOP_ON_FAIL:
            break

    # Résumé
    print("\n========== SUMMARY ==========")
    all_ok = True
    for name, ok, dt, err in results:
        if ok:
            print(f"- {name:<10} : OK      ({dt:.2f}s)")
        else:
            print(f"- {name:<10} : FAILED  ({dt:.2f}s) — {err}")
            all_ok = False

    if all_ok and len(results) == len(steps):
        print("✅ All steps passed.")
        return 0
    else:
        print("❌ Some steps failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
