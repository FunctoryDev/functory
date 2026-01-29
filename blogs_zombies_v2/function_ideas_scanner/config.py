"""
Configuration pour Function Ideas Scanner
Analyse GitHub pour identifier les fonctions HPC/GPU les plus demandées
"""
import os
from pathlib import Path
from datetime import datetime, timedelta


def get_date_one_month_ago() -> str:
    """Retourne la date d'il y a un mois au format YYYY-MM-DD."""
    return (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")

# Chemins
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "function_ideas.db"

# GitHub API
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_API_BASE = "https://api.github.com"

# Paramètres de scraping
REQUEST_TIMEOUT = 30
RATE_LIMIT_DELAY = 2
MAX_RESULTS_PER_SEARCH = 100

# =============================================================================
# CATEGORIES DE FONCTIONS HPC/GPU RECHERCHEES
# =============================================================================
FUNCTION_CATEGORIES = {
    "image_generation": {
        "name": "Image Generation",
        "description": "Text-to-image, image-to-image, inpainting, style transfer",
        "keywords": [
            "stable diffusion", "midjourney", "dall-e", "text to image",
            "image generation", "diffusion model", "controlnet", "lora",
            "inpainting", "outpainting", "style transfer", "img2img"
        ],
        "demand_signals": [
            "api for", "hosted", "serverless", "deploy", "inference",
            "how to run", "cloud", "gpu required"
        ],
        "gpu_intensive": True,
        "priority": 10
    },
    "video_generation": {
        "name": "Video Generation",
        "description": "Text-to-video, video editing, frame interpolation",
        "keywords": [
            "text to video", "video generation", "sora", "runway",
            "frame interpolation", "video synthesis", "animatediff",
            "video editing ai", "video diffusion"
        ],
        "demand_signals": [
            "api", "hosted version", "cloud", "too slow", "gpu",
            "can't run locally", "memory error"
        ],
        "gpu_intensive": True,
        "priority": 10
    },
    "llm_inference": {
        "name": "LLM Inference",
        "description": "Large language model inference and fine-tuning",
        "keywords": [
            "llm inference", "llama", "mistral", "gpt", "transformer",
            "text generation", "chatbot", "fine-tuning", "gguf", "quantization",
            "vllm", "tgi", "ollama"
        ],
        "demand_signals": [
            "api", "hosted", "serverless", "deploy", "inference api",
            "too expensive", "gpu memory", "out of memory"
        ],
        "gpu_intensive": True,
        "priority": 9
    },
    "speech_synthesis": {
        "name": "Speech & Audio",
        "description": "Text-to-speech, voice cloning, music generation",
        "keywords": [
            "text to speech", "tts", "voice cloning", "speech synthesis",
            "bark", "tortoise", "coqui", "voice generation", "music generation",
            "audiocraft", "musicgen", "audiogen"
        ],
        "demand_signals": [
            "api", "real-time", "hosted", "cloud tts", "deploy",
            "production ready"
        ],
        "gpu_intensive": True,
        "priority": 8
    },
    "computer_vision": {
        "name": "Computer Vision",
        "description": "Object detection, segmentation, OCR, face recognition",
        "keywords": [
            "object detection", "yolo", "sam", "segment anything",
            "ocr", "face detection", "face recognition", "pose estimation",
            "image classification", "image segmentation", "detr"
        ],
        "demand_signals": [
            "api", "batch processing", "real-time", "edge deployment",
            "serverless", "production"
        ],
        "gpu_intensive": True,
        "priority": 8
    },
    "3d_generation": {
        "name": "3D Generation",
        "description": "3D model generation, NeRF, point clouds",
        "keywords": [
            "3d generation", "nerf", "gaussian splatting", "point cloud",
            "mesh generation", "3d reconstruction", "text to 3d",
            "image to 3d", "triposr", "shap-e"
        ],
        "demand_signals": [
            "api", "cloud rendering", "gpu", "hosted", "inference"
        ],
        "gpu_intensive": True,
        "priority": 9
    },
    "scientific_computing": {
        "name": "Scientific Computing",
        "description": "Simulations, molecular dynamics, physics",
        "keywords": [
            "molecular dynamics", "protein folding", "alphafold",
            "simulation", "physics simulation", "cfd", "fem",
            "quantum computing", "openmm", "lammps"
        ],
        "demand_signals": [
            "cloud compute", "hpc", "cluster", "batch", "large scale",
            "distributed"
        ],
        "gpu_intensive": True,
        "priority": 7
    },
    "data_processing": {
        "name": "Data Processing",
        "description": "ETL, data transformation, embeddings generation",
        "keywords": [
            "embeddings", "vector database", "embedding generation",
            "data processing", "batch processing", "etl", "data pipeline",
            "sentence transformers", "clip embeddings"
        ],
        "demand_signals": [
            "api", "batch", "scalable", "serverless", "production"
        ],
        "gpu_intensive": True,
        "priority": 7
    },
    "document_ai": {
        "name": "Document AI",
        "description": "PDF processing, document understanding, RAG",
        "keywords": [
            "pdf extraction", "document ai", "ocr", "document understanding",
            "rag", "retrieval augmented", "document qa", "table extraction",
            "layout analysis"
        ],
        "demand_signals": [
            "api", "batch processing", "enterprise", "production",
            "scalable"
        ],
        "gpu_intensive": False,
        "priority": 8
    },
    "image_editing": {
        "name": "Image Editing",
        "description": "Background removal, upscaling, restoration",
        "keywords": [
            "background removal", "image upscaling", "super resolution",
            "image restoration", "denoising", "rembg", "real-esrgan",
            "face restoration", "gfpgan", "codeformer"
        ],
        "demand_signals": [
            "api", "batch", "production", "real-time", "serverless"
        ],
        "gpu_intensive": True,
        "priority": 8
    },
    "code_ai": {
        "name": "Code AI",
        "description": "Code generation, code review, refactoring",
        "keywords": [
            "code generation", "codellama", "starcoder", "code review",
            "code completion", "copilot", "code assistant", "refactoring"
        ],
        "demand_signals": [
            "api", "self-hosted", "private", "enterprise", "on-premise"
        ],
        "gpu_intensive": True,
        "priority": 7
    },
    "multimodal": {
        "name": "Multimodal AI",
        "description": "Vision-language models, image understanding",
        "keywords": [
            "multimodal", "vision language", "llava", "gpt-4v",
            "image captioning", "visual qa", "image understanding",
            "blip", "clip"
        ],
        "demand_signals": [
            "api", "hosted", "inference", "production", "real-time"
        ],
        "gpu_intensive": True,
        "priority": 9
    }
}

# =============================================================================
# REQUETES DE RECHERCHE GITHUB - Pour trouver la demande
# =============================================================================
def get_search_queries() -> dict:
    """
    Génère les requêtes de recherche avec des dates dynamiques (dernier mois).
    """
    date_cutoff = get_date_one_month_ago()

    return {
        # Issues qui demandent des APIs/hosting (créées le dernier mois)
        "api_requests": {
            "query": f"is:issue is:open created:>{date_cutoff} \"need api\" OR \"want api\" OR \"hosted version\" OR \"cloud version\"",
            "type": "issues",
            "weight": 2.0
        },
        "deployment_issues": {
            "query": f"is:issue is:open created:>{date_cutoff} \"how to deploy\" OR \"can't run\" OR \"gpu required\" OR \"out of memory\"",
            "type": "issues",
            "weight": 1.5
        },
        "serverless_requests": {
            "query": f"is:issue is:open created:>{date_cutoff} \"serverless\" OR \"lambda\" OR \"cloud function\" inference",
            "type": "issues",
            "weight": 1.8
        },

        # Repos trending avec compute-intensif (mis à jour le dernier mois)
        "trending_ml": {
            "query": f"pytorch OR tensorflow inference stars:>100 pushed:>{date_cutoff}",
            "type": "repos",
            "language": "Python",
            "weight": 1.5
        },
        "trending_diffusion": {
            "query": f"diffusion OR stable-diffusion stars:>50 pushed:>{date_cutoff}",
            "type": "repos",
            "language": "Python",
            "weight": 2.0
        },
        "trending_llm": {
            "query": f"llm inference OR llama OR mistral stars:>100 pushed:>{date_cutoff}",
            "type": "repos",
            "language": "Python",
            "weight": 2.0
        },

        # Discussions sur hosting/deployment
        "hosting_discussions": {
            "query": f"is:discussion created:>{date_cutoff} \"how to host\" OR \"deploy\" OR \"production\" ml OR ai",
            "type": "discussions",
            "weight": 1.3
        }
    }

# Pour rétrocompatibilité - appel de la fonction
SEARCH_QUERIES = get_search_queries()

# =============================================================================
# INDICATEURS DE DEMANDE FORTE
# =============================================================================
DEMAND_INDICATORS = {
    "high_demand": [
        "need api", "want api", "hosted version", "cloud version",
        "serverless", "production ready", "enterprise", "paid service",
        "would pay for", "pay for api", "looking for service"
    ],
    "friction_signals": [
        "can't run", "doesn't work", "out of memory", "oom error",
        "gpu required", "cuda error", "too slow", "takes forever",
        "complex setup", "installation failed", "dependency hell"
    ],
    "adoption_signals": [
        "how to use", "how to run", "getting started", "tutorial",
        "documentation", "example", "demo", "colab notebook"
    ]
}

# =============================================================================
# SCORING DE PRIORITE
# =============================================================================
PRIORITY_WEIGHTS = {
    "stars": 0.1,           # Popularite du repo
    "issues_count": 0.3,    # Nombre d'issues liees
    "demand_mentions": 0.4, # Mentions directes de demande
    "friction_score": 0.2,  # Difficulte d'utilisation
}

PRIORITY_THRESHOLDS = {
    "hot": {"min": 80, "label": "Tres forte demande", "color": "red"},
    "high": {"min": 60, "label": "Forte demande", "color": "orange"},
    "medium": {"min": 40, "label": "Demande moderee", "color": "yellow"},
    "low": {"min": 0, "label": "Faible demande", "color": "gray"}
}

# Headers HTTP
DEFAULT_HEADERS = {
    "Accept": "application/vnd.github.v3+json",
    "User-Agent": "FunctoryFunctionIdeasScanner/1.0"
}

def get_github_headers():
    """Retourne les headers avec le token si disponible."""
    headers = DEFAULT_HEADERS.copy()
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    return headers
