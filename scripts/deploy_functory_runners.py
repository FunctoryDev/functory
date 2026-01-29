# scripts/deploy_functory_runners.py

import os
import subprocess
from typing import Any, Dict, List, Optional

# Chemin vers ton runner Modal
RUNNER_PATH = "scripts/functory_modal_runner.py"

BASE_APP_NAME = "functory-bundle-executor"


# =====================================================
#  Configs à déployer
# =====================================================

VARIANTS: List[Dict[str, Any]] = [
    # ======================
    # CPU-only (petites configs)
    # ======================
    {"cpu": 0.125, "memory_mb": 256,    "gpu": None},   # ultra tiny
    {"cpu": 0.25,  "memory_mb": 512,    "gpu": None},   # tiny
    {"cpu": 1.0,   "memory_mb": 2048,   "gpu": None},   # small

    # ======================
    # CPU-only (medium)
    # ======================
    {"cpu": 2.0, "memory_mb": 4096,     "gpu": None},   # medium
    {"cpu": 4.0, "memory_mb": 8192,     "gpu": None},   # large

    # =========================================================
    # GPU “entrée / milieu de gamme” – inference / modèles moyens
    # =========================================================
    # T4 — ~16 GB VRAM — $0.000164 / sec
    # Suffisant pour de la petite/moyenne inference, on reste raisonnable
    {"cpu": 4.0, "memory_mb": 32768,    "gpu": "T4"},   # 4 CPU, 32 GB RAM

    # L4 — ~24 GB VRAM — $0.000222 / sec
    # Très bon pour de l’inférence LLM / vision, un peu plus musclé
    {"cpu": 6.0, "memory_mb": 49152,    "gpu": "L4"},   # 6 CPU, 48 GB RAM

    # A10 — ~24 GB VRAM — $0.000306 / sec
    # Similaire à L4 côté VRAM, souvent utilisé pour LLM mid-size
    {"cpu": 6.0, "memory_mb": 49152,    "gpu": "A10"},  # 6 CPU, 48 GB RAM

    # =========================================================
    # GPU “haut de gamme” génération Ampere / Ada – gros modèles
    # =========================================================
    # L40S — ~48 GB VRAM — $0.000542 / sec
    # Très bon mix training léger / grosse inference
    {"cpu": 8.0, "memory_mb": 65536,    "gpu": "L40S"},     # 8 CPU, 64 GB RAM

    # A100 40 GB — $0.000583 / sec
    # Sur Modal, la 40 GB est en général "A100" tout court
    {"cpu": 8.0, "memory_mb": 65536,    "gpu": "A100"},     # 8 CPU, 64 GB RAM

    # A100 80 GB — $0.000694 / sec
    # Plus confortable pour gros modèles / batchs
    {"cpu": 10.0, "memory_mb": 98304,   "gpu": "A100-80GB"},  # 10 CPU, 96 GB RAM

    # =========================================================
    # GPU “ultra high-end” (Hopper / Blackwell) – très gros modèles
    # =========================================================
    # H100 — 80 GB HBM3 — $0.001097 / sec
    {"cpu": 12.0, "memory_mb": 131072,  "gpu": "H100"},    # 12 CPU, 128 GB RAM

    # H200 — ~141 GB HBM3e — $0.001261 / sec
    # Pensé pour des contextes / modèles énormes → RAM système bien plus haute
    {"cpu": 16.0, "memory_mb": 196608,  "gpu": "H200"},    # 16 CPU, 192 GB RAM

    # B200 — ~192 GB HBM3e — $0.001736 / sec
    # Très gros training / inference monstrueuse → on bourre la RAM
    {"cpu": 20.0, "memory_mb": 262144,  "gpu": "B200"},    # 20 CPU, 256 GB RAM
]



def build_app_name(base_name: str, cpu: Optional[float], mem_mb: Optional[int], gpu: Optional[str]) -> str:
    """
    Doit matcher la logique de _build_app_name dans functory_modal_runner.py
    pour que tu puisses prédire le nom d'app avant/pendant le deploy.
    """
    parts: List[str] = []

    if cpu is not None:
        cpu_str = str(cpu).replace(".", "p")
        parts.append(f"cpu{cpu_str}")

    if mem_mb is not None:
        parts.append(f"mem{int(mem_mb)}mb")

    if gpu:
        safe_gpu = (
            str(gpu)
            .strip()
            .replace(" ", "")
            .replace(":", "-")
            .lower()
        )
        parts.append(f"gpu{safe_gpu}")

    if not parts:
        return base_name

    return base_name + "-" + "-".join(parts)


def deploy_variant(variant: Dict[str, Any]) -> None:
    cpu = variant.get("cpu")
    mem_mb = variant.get("memory_mb")
    gpu = variant.get("gpu")

    app_name = build_app_name(BASE_APP_NAME, cpu, mem_mb, gpu)

    print("============================================")
    print(f"🚀 Déploiement variant : {app_name}")
    print(f"   CPU   = {cpu}")
    print(f"   RAM   = {mem_mb} MB")
    print(f"   GPU   = {gpu}")
    print("============================================")

    env = os.environ.copy()

    # On set uniquement les env non-None pour laisser le runner
    # retomber sur le comportement par défaut sinon.
    if cpu is not None:
        env["FUNCTORY_MODAL_CPU"] = str(cpu)
    else:
        env.pop("FUNCTORY_MODAL_CPU", None)

    if mem_mb is not None:
        env["FUNCTORY_MODAL_MEMORY_MB"] = str(int(mem_mb))
    else:
        env.pop("FUNCTORY_MODAL_MEMORY_MB", None)

    if gpu:
        env["FUNCTORY_MODAL_GPU"] = str(gpu)
    else:
        env.pop("FUNCTORY_MODAL_GPU", None)

    # Appel CLI Modal : `modal deploy scripts/functory_modal_runner.py`
    # (à adapter si ton chemin diffère)
    cmd = ["modal", "deploy", RUNNER_PATH]

    try:
        subprocess.check_call(cmd, env=env)
        print(f"✅ Deploy OK pour {app_name}\n")
    except subprocess.CalledProcessError as e:
        print(f"❌ Erreur lors du deploy de {app_name} : {e}\n")


def main() -> None:
    for variant in VARIANTS:
        deploy_variant(variant)


if __name__ == "__main__":
    main()
