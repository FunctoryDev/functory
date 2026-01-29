import os
import json
import base64
import zipfile
import tempfile
from typing import Any, Dict, List, Optional

import modal


# =====================================================
#  Scénarios à tester
# =====================================================

TEST_TARGETS: List[Dict[str, Any]] = [
    {
        "label": "cpu_small_py39",
        "app_name": "functory-bundle-executor-cpu0p25-mem512mb",
        "fn_name": "stream_bundle_py39",
        "pyver": "3.9",
    },
    {
        "label": "cpu_medium_py310",
        "app_name": "functory-bundle-executor-cpu1p0-mem2048mb",
        "fn_name": "stream_bundle_py310",
        "pyver": "3.10",
    },
    {
        "label": "cpu_large_py311",
        "app_name": "functory-bundle-executor-cpu4p0-mem8192mb",
        "fn_name": "stream_bundle_py311",
        "pyver": "3.11",
    },
    {
        "label": "gpu_a10_py312",
        "app_name": "functory-bundle-executor-cpu4p0-mem16384mb-gpua10",
        "fn_name": "stream_bundle_py312",
        "pyver": "3.12",
    },
]


# =====================================================
#  Création du bundle de test (smoke test simple)
# =====================================================

def create_smoke_test_bundle() -> (str, str):
    """
    Crée un main.py très simple qui :
      - affiche la version de Python
      - fait un petit calcul CPU
      - affiche un message de succès
    Retourne (bundle_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_smoke_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    main_code = (
        "import sys\n"
        "import math\n"
        "import time\n"
        "\n"
        "print('=== Début main.py (smoke test) ===', flush=True)\n"
        "print('Version Python utilisée dans le container :', sys.version, flush=True)\n"
        "\n"
        "print('[1] Petit calcul CPU…', flush=True)\n"
        "s = 0.0\n"
        "for i in range(1_000_0):\n"
        "    s += math.sqrt(i)\n"
        "print('Somme sqrt(0..99999) ≈', s, flush=True)\n"
        "\n"
        "print('[2] Sleep 0.2s pour simuler un job court…', flush=True)\n"
        "time.sleep(0.2)\n"
        "\n"
        "print('✅ Smoke test terminé avec succès.', flush=True)\n"
        "print('=== Fin main.py (smoke test) ===', flush=True)\n"
    )

    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(main_code)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(main_py_path, arcname="main.py")

    with open(zip_path, "rb") as f:
        b64_data = base64.b64encode(f.read()).decode("ascii")

    return b64_data, tmp_dir


def cleanup(temp_dir: str) -> None:
    """
    Supprime récursivement le dossier temporaire.
    """
    try:
        for root, dirs, files in os.walk(temp_dir, topdown=False):
            for name in files:
                try:
                    os.remove(os.path.join(root, name))
                except OSError:
                    pass
            for name in dirs:
                try:
                    os.rmdir(os.path.join(root, name))
                except OSError:
                    pass
        os.rmdir(temp_dir)
    except Exception as e:
        print("⚠️ Erreur cleanup:", e)


# =====================================================
#  Exécution d’un scénario
# =====================================================

def run_single_scenario(
    bundle_b64: str,
    scenario: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Lance un smoke test sur une app + fonction + version Python données.
    Renvoie un dict avec :
      - label, app_name, fn_name, pyver
      - ok (bool), exit_code, error (optionnel)
    """
    label = scenario["label"]
    app_name = scenario["app_name"]
    fn_name = scenario["fn_name"]
    pyver = scenario["pyver"]

    print(
        f"\n============================================\n"
        f"▶️  Scénario '{label}'\n"
        f"    App Modal   : {app_name}\n"
        f"    Fonction    : {fn_name}\n"
        f"    pyver meta  : {pyver}\n"
        f"============================================",
        flush=True,
    )

    result: Dict[str, Any] = {
        "label": label,
        "app_name": app_name,
        "fn_name": fn_name,
        "pyver": pyver,
        "ok": False,
        "exit_code": None,
        "error": None,
    }

    try:
        fn = modal.Function.from_name(app_name, fn_name)
    except Exception as e:
        print(f"❌ Erreur lors du lookup Modal Function: {e!r}", flush=True)
        result["error"] = f"Lookup error: {e!r}"
        return result

    body = {
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": [],
        "pyver": pyver,
    }

    final_result: Optional[Dict[str, Any]] = None

    try:
        print("📡 Démarrage du streaming (remote_gen)…\n", flush=True)
        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            etype = event.get("type")

            if etype == "stage":
                stage = event.get("stage")
                print(f"  🟦 [stage] {stage} | meta={event.get('meta')}", flush=True)
            elif etype == "log":
                line = event.get("line", "")
                print(f"  🟩 [log] {line}", flush=True)
            elif etype == "result":
                final_result = event.get("result") or {}
                exit_code = final_result.get("exit_code")
                ok = bool(final_result.get("ok"))
                print(f"  ✅ [result] exit_code={exit_code}, ok={ok}", flush=True)
            else:
                print("  ❓ [event]", event, flush=True)

        print("✔️ remote_gen terminé.", flush=True)

    except Exception as e:
        print(f"❌ Exception pendant remote_gen: {e!r}", flush=True)
        result["error"] = f"remote_gen error: {e!r}"
        return result

    if final_result is None:
        result["error"] = "Aucun résultat final reçu (event type='result' manquant)."
        print("⚠️ Aucun event 'result' reçu.", flush=True)
        return result

    result["exit_code"] = final_result.get("exit_code")
    result["ok"] = bool(final_result.get("ok"))
    if not result["ok"]:
        result["error"] = final_result.get("error")

    return result


# =====================================================
#  Récapitulatif global
# =====================================================

def print_global_recap(results: List[Dict[str, Any]]) -> None:
    print("\n==============================")
    print("📊 RÉCAPITULATIF DES SCÉNARIOS")
    print("==============================\n")

    all_ok = True
    for r in results:
        label = r["label"]
        app_name = r["app_name"]
        fn_name = r["fn_name"]
        pyver = r["pyver"]
        ok = r["ok"]
        exit_code = r["exit_code"]
        error = r["error"]

        status = "✅ OK" if ok and exit_code == 0 else "❌ KO"
        print(f"--- {label} ---")
        print(f"  App       : {app_name}")
        print(f"  Fonction  : {fn_name}")
        print(f"  pyver     : {pyver}")
        print(f"  Statut    : {status}")
        print(f"  exit_code : {exit_code}")
        if error:
            print(f"  error     : {error}")
        print()

        if not ok or exit_code not in (0, None):
            all_ok = False

    print("============== CONCLUSION ==============")
    if all_ok:
        print("🎉 Tous les scénarios ont tourné correctement (ok=True, exit_code=0).")
    else:
        print("⚠️ Au moins un scénario a échoué — voir les détails ci-dessus.")
    print("========================================\n")


# =====================================================
#  main
# =====================================================

def main() -> None:
    print("📦 Création du bundle de test (smoke)…")
    bundle_b64, temp_dir = create_smoke_test_bundle()

    results: List[Dict[str, Any]] = []
    try:
        for scenario in TEST_TARGETS:
            res = run_single_scenario(bundle_b64, scenario)
            results.append(res)
        print_global_recap(results)
    finally:
        print("🧹 Nettoyage du dossier temporaire…", flush=True)
        cleanup(temp_dir)
        print("✔️ Terminé.", flush=True)


if __name__ == "__main__":
    main()
