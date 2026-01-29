"""
Configuration pour GitHubRepoScout
"""
import os
from pathlib import Path

# Chemins
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "repos.db"
LOG_PATH = BASE_DIR / "logs"

# GitHub API
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_API_BASE = "https://api.github.com"
GITHUB_TRENDING_URL = "https://github.com/trending/python"

# Paramètres de scraping
DEFAULT_LANGUAGE = "python"
TRENDING_PERIODS = ["daily", "weekly", "monthly"]
MAX_REPOS_PER_FETCH = 50
REQUEST_TIMEOUT = 30
RATE_LIMIT_DELAY = 2  # secondes entre les requêtes

# Paramètres d'analyse
MIN_STARS_THRESHOLD = 50
MIN_RECENT_COMMITS_DAYS = 14
API_FEASIBILITY_KEYWORDS = [
    "api", "tool", "cli", "utility", "converter", "generator",
    "extractor", "parser", "scraper", "processor", "transformer",
    "analyzer", "detector", "remover", "cleaner", "formatter",
    "validator", "encoder", "decoder", "compressor", "optimizer"
]
HIGH_VALUE_DOMAINS = [
    "ai", "ml", "machine-learning", "deep-learning", "llm", "gpt",
    "image", "vision", "ocr", "pdf", "audio", "video", "nlp",
    "automation", "data", "analytics", "security", "crypto"
]

# =============================================================================
# CATÉGORIES API FUNCTORY - 7 sous-catégories pour classifier les repos
# =============================================================================
API_CATEGORIES = {
    "media": {
        "name": "Media Manipulation",
        "description": "Image, video, audio processing - the most used APIs",
        "icon": "Image",
        "color": "purple",
        "keywords": [
            "image", "resize", "thumbnail", "crop", "convert", "compress",
            "background", "remove-bg", "rembg", "transparent",
            "video", "ffmpeg", "transcode", "encode", "decode", "stream",
            "audio", "mp3", "wav", "extract", "tts", "text-to-speech", "edge-tts",
            "voice", "speech", "stt", "speech-to-text", "whisper", "transcribe",
            "ocr", "tesseract", "easyocr", "paddleocr", "text-recognition",
            "base64", "webp", "png", "jpg", "gif", "svg",
            "pillow", "opencv", "imagemagick", "sharp",
            "vision", "face", "detection", "recognition"
        ],
        "high_value": True
    },
    "automation": {
        "name": "Automation & Scraping",
        "description": "Web scraping, parsing, webhooks, agents, workflows",
        "icon": "Bot",
        "color": "blue",
        "keywords": [
            "scraper", "scraping", "crawler", "crawl", "spider",
            "html", "parser", "parse", "beautifulsoup", "lxml", "cheerio",
            "pdf", "pdf-to", "html-to-pdf", "screenshot", "webpage",
            "sitemap", "robots", "headers", "http", "request",
            "url", "link", "check", "validate", "ping", "uptime",
            "email", "smtp", "sendgrid", "mailgun",
            "sms", "twilio", "webhook", "notification", "slack", "discord",
            "agent", "agents", "workflow", "automation", "automate", "bot",
            "rag", "retrieval", "augmented", "generation",
            "tool", "tools", "function", "calling"
        ],
        "high_value": True
    },
    "geospatial": {
        "name": "Geospatial & Data",
        "description": "Location, maps, clustering, data processing",
        "icon": "MapPin",
        "color": "green",
        "keywords": [
            "geo", "geospatial", "gis", "map", "maps", "location",
            "lat", "lon", "latitude", "longitude", "coordinate",
            "distance", "haversine", "vincenty",
            "polygon", "geojson", "shapefile", "wkt",
            "cluster", "clustering", "dbscan", "kmeans",
            "heatmap", "density", "spatial", "bbox", "bounding-box",
            "geocode", "reverse-geocode", "address", "osm", "openstreetmap",
            "tile", "tiles", "raster", "vector"
        ],
        "high_value": True
    },
    "devops": {
        "name": "DevOps & Git",
        "description": "Git utilities, code analysis, CI/CD helpers",
        "icon": "GitBranch",
        "color": "orange",
        "keywords": [
            "git", "github", "gitlab", "bitbucket",
            "diff", "patch", "merge", "conflict",
            "changelog", "release", "version", "semver", "semantic",
            "loc", "lines-of-code", "cloc", "tokei",
            "secret", "leak", "detect", "scan", "trufflehog", "gitleaks",
            "clean", "history", "rebase", "squash",
            "ci", "cd", "pipeline", "action", "workflow",
            "docker", "dockerfile", "container", "kubernetes", "k8s",
            "deploy", "deployment", "infrastructure", "terraform", "ansible",
            "cli", "command-line", "terminal", "shell"
        ],
        "high_value": True
    },
    "fintech": {
        "name": "Fintech & Math",
        "description": "Currency, finance calculations, simulations",
        "icon": "DollarSign",
        "color": "emerald",
        "keywords": [
            "currency", "exchange", "rate", "forex", "fx",
            "convert", "converter", "money", "price",
            "finance", "financial", "fintech",
            "irr", "roi", "cagr", "npv", "pv", "fv",
            "black-scholes", "option", "pricing", "derivative",
            "portfolio", "allocation", "optimize", "markowitz",
            "backtest", "trading", "strategy", "quant",
            "interest", "compound", "amortization", "loan", "mortgage",
            "tax", "vat", "invoice", "payment", "crypto", "blockchain"
        ],
        "high_value": True
    },
    "nlp_classic": {
        "name": "NLP Classic",
        "description": "Text processing without LLMs - TF-IDF, similarity, keywords",
        "icon": "FileText",
        "color": "indigo",
        "keywords": [
            "tfidf", "tf-idf", "bm25",
            "keyword", "extract", "extraction", "rake", "yake", "keybert",
            "similarity", "cosine", "jaccard", "levenshtein", "fuzzy",
            "sentiment", "vader", "textblob", "afinn",
            "cluster", "topic", "lda", "nmf",
            "tokenize", "tokenizer", "stem", "lemma", "nltk", "spacy",
            "summarize", "summarization", "extractive",
            "ner", "entity", "pos", "tagging",
            "language", "detect", "langdetect", "fasttext",
            "text", "nlp", "natural-language", "embedding", "embeddings",
            "search", "semantic", "vector", "index"
        ],
        "high_value": True
    },
    "utilities": {
        "name": "Dev Utilities",
        "description": "General purpose tools - format, validate, generate",
        "icon": "Wrench",
        "color": "slate",
        "keywords": [
            "uuid", "guid", "random", "generate", "generator",
            "hash", "md5", "sha", "bcrypt", "encrypt", "decrypt",
            "encode", "decode", "base64", "jwt", "token",
            "validate", "validator", "schema", "json", "yaml", "toml", "xml",
            "format", "formatter", "beautify", "minify", "lint",
            "regex", "regexp", "pattern", "match",
            "date", "time", "timezone", "cron", "schedule",
            "qr", "qrcode", "barcode",
            "markdown", "html", "convert", "render",
            "color", "hex", "rgb", "hsl", "palette",
            "util", "utility", "helper", "lib", "library", "sdk"
        ],
        "high_value": False
    }
}

# =============================================================================
# FUNCTORY FIT SCORING - Évalue si un repo est idéal pour Functory
# =============================================================================
# Functory brille quand il y a :
# ✔ des fonctions qu'on peut appeler à la demande
# ✔ de la compute élastique (GPU/CPU)
# ✔ des coûts à la demande
# ✔ des fonctions monétisables
# ✔ des workloads unitaires (process une image, un texte, une vidéo, etc.)

FUNCTORY_FIT_CRITERIA = {
    # Fonctions appelables à la demande (CLI, API, single function)
    "callable_function": {
        "weight": 25,
        "keywords": [
            "cli", "command-line", "api", "endpoint", "function", "tool",
            "utility", "converter", "processor", "generator", "extractor",
            "parser", "analyzer", "detector", "classifier", "predictor",
            "single", "simple", "lightweight", "minimal", "micro",
            "one-liner", "script", "helper", "wrapper"
        ]
    },
    # Compute élastique (GPU/CPU intensive)
    "elastic_compute": {
        "weight": 20,
        "keywords": [
            "gpu", "cuda", "nvidia", "torch", "pytorch", "tensorflow",
            "ml", "machine-learning", "deep-learning", "neural", "model",
            "inference", "predict", "train", "compute", "parallel",
            "cpu", "multiprocessing", "async", "concurrent", "fast",
            "performance", "optimized", "accelerated", "batch"
        ]
    },
    # Workloads unitaires (process one thing at a time)
    "unit_workload": {
        "weight": 30,
        "keywords": [
            # Media processing
            "image", "photo", "picture", "video", "audio", "voice", "speech",
            "file", "document", "pdf", "text", "url", "webpage",
            # Actions unitaires
            "convert", "transform", "process", "analyze", "extract",
            "resize", "compress", "crop", "trim", "split", "merge",
            "transcribe", "translate", "summarize", "generate", "detect",
            "recognize", "classify", "parse", "validate", "format",
            # Input/Output clair
            "input", "output", "result", "response", "return"
        ]
    },
    # Monétisable (high value, API-ready)
    "monetizable": {
        "weight": 15,
        "keywords": [
            "api", "service", "saas", "cloud", "serverless", "lambda",
            "production", "enterprise", "commercial", "professional",
            "premium", "pro", "business", "client", "customer"
        ]
    },
    # Simplicité de déploiement
    "easy_deploy": {
        "weight": 10,
        "keywords": [
            "docker", "container", "pip", "install", "requirements",
            "standalone", "self-contained", "portable", "easy", "quick",
            "setup", "deploy", "run", "start", "execute"
        ]
    }
}

# Bonus et pénalités pour Functory Fit
FUNCTORY_FIT_BONUSES = {
    # Bonus si dans une catégorie high-value pour Functory
    "category_media": 15,
    "category_automation": 10,
    "category_nlp_classic": 10,
    "category_utilities": 5,
    # Bonus si complexité faible
    "low_complexity": 10,
    # Bonus si a des exemples
    "has_examples": 5,
}

FUNCTORY_FIT_PENALTIES = {
    # Pénalités pour repos non adaptés
    "framework": -20,  # Frameworks complets pas adaptés
    "platform": -15,   # Plateformes complètes
    "infrastructure": -15,
    "database": -10,
    "server": -10,
    "daemon": -10,
    "service_long_running": -10,
    "high_complexity": -10,
}

# Poids du scoring (total = 100%)
SCORING_WEIGHTS = {
    "star_growth": 0.40,      # Croissance des étoiles
    "activity": 0.20,         # Activité récente (commits, issues)
    "api_feasibility": 0.20,  # Faisabilité en tant qu'API
    "buzz_potential": 0.10,   # Potentiel viral
    "historical": 0.10        # Historique trending
}

# Scheduler
SCHEDULE_HOUR = 8  # Heure d'exécution (8h du matin)
SCHEDULE_DAY = "monday"  # Jour d'exécution hebdomadaire

# Logging
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Headers HTTP
DEFAULT_HEADERS = {
    "Accept": "application/vnd.github.v3+json",
    "User-Agent": "GitHubRepoScout/1.0"
}

def get_github_headers():
    """Retourne les headers avec le token si disponible."""
    headers = DEFAULT_HEADERS.copy()
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    return headers
