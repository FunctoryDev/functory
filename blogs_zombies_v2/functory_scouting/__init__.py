"""
Functory Scouting - GitHub Developer Scouting for Functory

Identifie et qualifie les développeurs avec du code compute-intensif:
- Dev ML/AI indépendant (PyTorch, TensorFlow, diffusers)
- Dev HPC/simulation (CUDA, JAX, MPI)
- Créateur projet viral GitHub (trending, 200+ stars)
- Chercheur/PhD/Lab ML (publications avec code)

Scoring basé sur 5 règles (max 12 points):
- Compute Score (+3): code compute-intensif
- Friction Score (+3): difficile à déployer
- Visibility Score (+2): cherche de la visibilité
- Adoption Score (+2): cherche de l'adoption
- Monetization Score (+2): veut monétiser

Interprétation:
- 8-12: Cibles prioritaires (contacter en premier)
- 5-7: Cibles opportunistes (bons candidats)
- 0-4: Cibles faibles (garder en backlog)
"""

from .config import (
    TARGET_PROFILES,
    SEARCH_QUERIES,
    SCORE_THRESHOLDS,
    COMPUTE_INDICATORS,
    FRICTION_INDICATORS,
    VISIBILITY_INDICATORS,
    ADOPTION_INDICATORS,
    MONETIZATION_INDICATORS,
    OUTREACH_TEMPLATES
)
from .db import db, DeveloperProspect, AnalyzedRepo, OutreachLog
from .github_fetcher import fetcher
from .analyzer import analyzer
from .scanner import scanner

__all__ = [
    # Config
    "TARGET_PROFILES",
    "SEARCH_QUERIES",
    "SCORE_THRESHOLDS",
    "COMPUTE_INDICATORS",
    "FRICTION_INDICATORS",
    "VISIBILITY_INDICATORS",
    "ADOPTION_INDICATORS",
    "MONETIZATION_INDICATORS",
    "OUTREACH_TEMPLATES",
    # DB
    "db",
    "DeveloperProspect",
    "AnalyzedRepo",
    "OutreachLog",
    # Services
    "fetcher",
    "analyzer",
    "scanner"
]

__version__ = "1.0.0"
