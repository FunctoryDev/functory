"""
Configuration pour Functory Scouting
Identification et qualification de développeurs avec du code compute-intensif
"""
import os
from pathlib import Path

# Chemins
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "functory_scouts.db"
LOG_PATH = BASE_DIR / "logs"

# GitHub API
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_API_BASE = "https://api.github.com"

# Paramètres de scraping
REQUEST_TIMEOUT = 30
RATE_LIMIT_DELAY = 2  # secondes entre les requêtes
MAX_REPOS_PER_SEARCH = 100

# =============================================================================
# PROFILS CIBLES - Les 4 types de développeurs recherchés
# =============================================================================
TARGET_PROFILES = {
    "ml_ai_dev": {
        "name": "Dev ML/AI indépendant",
        "description": "Développeur travaillant sur PyTorch, TensorFlow, diffusers",
        "signs": [
            "repo PyTorch / TensorFlow / diffusers",
            "notebooks lourds",
            "modèles >200MB",
            "utilisation de GPU"
        ],
        "pain_points": [
            "deployment is hard",
            "need API"
        ],
        "weight": 1.5  # Priorité haute
    },
    "hpc_simulation": {
        "name": "Dev HPC / simulation",
        "description": "Code CUDA, JAX, JIT, MPI - calculs scientifiques",
        "signs": [
            "code CUDA, JAX, JIT, MPI",
            "algorithmes scientifiques",
            "dépendances compliquées"
        ],
        "pain_points": [
            "hard to distribute",
            "need reproducible environment"
        ],
        "weight": 1.3
    },
    "viral_project": {
        "name": "Créateur projet viral GitHub",
        "description": "Repo trending avec 200+ stars et dépendances lourdes",
        "signs": [
            "repo trending",
            "200+ stars",
            "dépendances lourdes"
        ],
        "pain_points": [
            "I don't have infra",
            "how do I host it?"
        ],
        "weight": 1.2
    },
    "researcher_phd": {
        "name": "Chercheur / PhD / Lab ML",
        "description": "Publication avec code, pas d'infra cloud",
        "signs": [
            "publication avec code",
            "pas d'infra cloud",
            "demande de reviewers"
        ],
        "pain_points": [
            "where to host demo?",
            "can I run your demo?"
        ],
        "weight": 1.4
    }
}

# =============================================================================
# RÈGLES DE SCORING - Heuristiques de détection
# =============================================================================

# RÈGLE 1: Le code doit nécessiter du compute (+3)
COMPUTE_INDICATORS = {
    "keywords": [
        # ML Frameworks
        "pytorch", "torch", "tensorflow", "tf", "keras", "jax", "flax",
        # GPU/CUDA
        "cuda", "cupy", "numba", "gpu", "nvidia", "cudnn",
        # HPC
        "mpi4py", "mpi", "hpc", "parallel", "distributed",
        # Deep Learning
        "diffusers", "transformers", "huggingface", "stable-diffusion",
        # Compute intensive
        ".to(device)", ".cuda()", "torch.device",
        # Simulation
        "simulation", "physics", "rl", "reinforcement",
        # Training/Inference
        "train", "inference", "model", "checkpoint", "weights"
    ],
    "max_score": 3
}

# RÈGLE 2: Le projet doit être difficile à déployer (+3)
FRICTION_INDICATORS = {
    "keywords": [
        # Dependencies
        "requirements.txt", "environment.yml", "conda",
        # Build systems
        "cmake", "makefile", "setup.py", "pyproject.toml",
        # Native extensions
        "c++", "rust", "cython", "pybind",
        # Instructions complexes
        "installation", "prerequisites", "dependencies"
    ],
    "file_patterns": [
        "Dockerfile",
        "docker-compose",
        "requirements.txt",
        "environment.yml"
    ],
    "max_score": 3
}

# RÈGLE 3: Le créateur cherche de la visibilité (+2)
VISIBILITY_INDICATORS = {
    "keywords": [
        "trending", "show hn", "built this", "introducing",
        "announcement", "release", "launch", "demo",
        "huggingface", "spaces", "gradio"
    ],
    "external_presence": [
        "twitter", "x.com", "reddit", "hackernews",
        "huggingface.co", "spaces"
    ],
    "max_score": 2
}

# RÈGLE 4: Le créateur cherche de l'adoption (+2)
ADOPTION_INDICATORS = {
    "keywords": [
        "how to run", "how to use", "getting started",
        "colab", "notebook", "demo", "example",
        "weights", "checkpoint", "pretrained"
    ],
    "issues_keywords": [
        "how to", "can't run", "error", "help",
        "installation", "dependencies"
    ],
    "max_score": 2
}

# RÈGLE 5: Le créateur veut monétiser (+2)
MONETIZATION_INDICATORS = {
    "keywords": [
        "patreon", "sponsor", "buy me a coffee", "kofi",
        "commercial", "license", "pro", "premium",
        "pricing", "enterprise", "business"
    ],
    "max_score": 2
}

# =============================================================================
# SCORING THRESHOLDS - Interprétation du Functory Fit Score
# =============================================================================
SCORE_THRESHOLDS = {
    "priority": {
        "min": 8,
        "max": 12,
        "label": "Cible prioritaire",
        "color": "emerald",
        "action": "Contacter en premier"
    },
    "opportunistic": {
        "min": 5,
        "max": 7,
        "label": "Cible opportuniste",
        "color": "blue",
        "action": "Bon candidat"
    },
    "backlog": {
        "min": 0,
        "max": 4,
        "label": "Cible faible",
        "color": "gray",
        "action": "Garder en backlog"
    }
}

# =============================================================================
# SEARCH QUERIES - Requêtes GitHub pour trouver les profils cibles
# =============================================================================
SEARCH_QUERIES = {
    "ml_gpu_pytorch": {
        "query": "pytorch inference gpu stars:>100",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "ml_gpu_tensorflow": {
        "query": "tensorflow model gpu stars:>100",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "diffusion_models": {
        "query": "diffusion model stable-diffusion OR diffusers stars:>50",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "transformers_nlp": {
        "query": "transformers nlp bert OR gpt stars:>100",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "cuda_compute": {
        "query": "cuda gpu parallel computing stars:>50",
        "language": "Python",
        "profile": "hpc_simulation"
    },
    "scientific_simulation": {
        "query": "simulation physics scientific computing stars:>50",
        "language": "Python",
        "profile": "hpc_simulation"
    },
    "jax_hpc": {
        "query": "jax neural network OR simulation stars:>50",
        "language": "Python",
        "profile": "hpc_simulation"
    },
    "computer_vision": {
        "query": "computer vision detection OR segmentation stars:>100",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "llm_inference": {
        "query": "llm inference local OR deploy stars:>100",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "audio_ml": {
        "query": "audio speech recognition OR synthesis stars:>50",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "video_processing": {
        "query": "video processing deep learning stars:>50",
        "language": "Python",
        "profile": "ml_ai_dev"
    },
    "research_papers": {
        "query": "paper implementation pytorch OR tensorflow stars:>100",
        "language": "Python",
        "profile": "researcher_phd"
    }
}

# =============================================================================
# OUTREACH TEMPLATES - Messages de contact
# =============================================================================
OUTREACH_TEMPLATES = {
    "ml_ai_dev": {
        "subject": "Transform {repo_name} into a monetizable API",
        "body": """Hi {owner_name},

I noticed your project {repo_name} - impressive work on {description_snippet}!

I'm building Functory, a platform that lets developers turn compute-intensive code into serverless APIs. Your project would be a perfect fit because:
- GPU inference on demand
- Pay per execution (no idle costs)
- Built-in monetization

Would you be interested in a 15-min chat about deploying {repo_name} as an API?

Best,
{sender_name}"""
    },
    "hpc_simulation": {
        "subject": "Run {repo_name} at scale without infra headaches",
        "body": """Hi {owner_name},

{repo_name} caught my attention - solving {description_snippet} is no small feat!

I'm building Functory to help researchers and developers deploy compute-heavy code without managing infrastructure. For your project, this means:
- Elastic compute (scale up/down automatically)
- Reproducible environments
- API access for collaborators

Interested in making {repo_name} accessible as a service?

Best,
{sender_name}"""
    },
    "viral_project": {
        "subject": "Let's help your users actually run {repo_name}",
        "body": """Hi {owner_name},

Congrats on {repo_name} getting {stars} stars! I saw several issues asking "how do I run this?" - we can help.

Functory turns repos like yours into hosted APIs, so users can access your work without setup hassles. Benefits:
- No more "works on my machine" issues
- Optional monetization (pay-per-use)
- You keep full control

Would love to show you how it works with {repo_name}.

Best,
{sender_name}"""
    },
    "researcher_phd": {
        "subject": "Host a live demo of {repo_name} for free",
        "body": """Hi {owner_name},

I found {repo_name} while looking at recent ML/research projects - great work!

Sharing research code is hard - reviewers ask "can I try it?" but hosting demos is expensive. Functory solves this:
- Turn your code into a hosted demo
- GPU inference included
- Share a simple API link with reviewers

Would this help with {repo_name}?

Best,
{sender_name}"""
    }
}

# Headers HTTP
DEFAULT_HEADERS = {
    "Accept": "application/vnd.github.v3+json",
    "User-Agent": "FunctoryScouting/1.0"
}

def get_github_headers():
    """Retourne les headers avec le token si disponible."""
    headers = DEFAULT_HEADERS.copy()
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    return headers

# Logging
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
