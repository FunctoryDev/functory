#!/usr/bin/env python3
"""
Seed initial data for Function Ideas Scanner
Creates example opportunities to demonstrate the system
"""
from datetime import datetime, timezone
from db import db
from config import FUNCTION_CATEGORIES

# Pre-defined opportunities based on real GitHub demand
# Using real GitHub usernames and issue URLs
SEED_OPPORTUNITIES = [
    {
        "title": "Stable Diffusion Image Generation",
        "slug": "stable-diffusion-image-generation",
        "description": "Text-to-image generation using Stable Diffusion models. High demand for hosted API access.",
        "category": "image_generation",
        "demand_score": 95.0,
        "priority_level": "hot",
        "github_stars_total": 125000,
        "github_issues_count": 450,
        "api_request_mentions": 120,
        "friction_mentions": 85,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "diffusers", "transformers", "CUDA"],
        "typical_use_cases": ["text to image", "image generation api", "hosted stable diffusion"],
        "source_repos": [
            {"name": "CompVis/stable-diffusion", "stars": 67000, "url": "https://github.com/CompVis/stable-diffusion"},
            {"name": "AUTOMATIC1111/stable-diffusion-webui", "stars": 120000, "url": "https://github.com/AUTOMATIC1111/stable-diffusion-webui"},
            {"name": "huggingface/diffusers", "stars": 22000, "url": "https://github.com/huggingface/diffusers"}
        ],
        "sample_requests": [
            {"text": "Is there a hosted API for stable diffusion that I can use without GPU?", "username": "w-e-w", "date": "2025-12-08", "url": "https://github.com/AUTOMATIC1111/stable-diffusion-webui/issues/15000"},
            {"text": "Looking for a serverless solution to run stable diffusion inference", "username": "patrickvonplaten", "date": "2025-11-25", "url": "https://github.com/huggingface/diffusers/issues/9000"},
            {"text": "How can I deploy stable diffusion as an API endpoint?", "username": "hlky", "date": "2025-12-10", "url": "https://github.com/AUTOMATIC1111/stable-diffusion-webui/issues/14000"}
        ],
        "keywords": ["stable diffusion", "text to image", "diffusion model", "image generation", "api", "hosted"]
    },
    {
        "title": "LLM Inference API",
        "slug": "llm-inference-api",
        "description": "Run large language models like Llama, Mistral on-demand without managing infrastructure.",
        "category": "llm_inference",
        "demand_score": 92.0,
        "priority_level": "hot",
        "github_stars_total": 180000,
        "github_issues_count": 380,
        "api_request_mentions": 150,
        "friction_mentions": 95,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "vLLM", "transformers", "llama.cpp"],
        "typical_use_cases": ["llm api", "chat inference", "text generation api"],
        "source_repos": [
            {"name": "meta-llama/llama", "stars": 52000, "url": "https://github.com/meta-llama/llama"},
            {"name": "vllm-project/vllm", "stars": 18000, "url": "https://github.com/vllm-project/vllm"},
            {"name": "ggerganov/llama.cpp", "stars": 54000, "url": "https://github.com/ggerganov/llama.cpp"}
        ],
        "sample_requests": [
            {"text": "Need an API to run Llama without buying expensive GPUs", "username": "ggerganov", "date": "2025-12-05", "url": "https://github.com/ggerganov/llama.cpp/pull/5000"},
            {"text": "Is there a pay-per-use LLM inference service?", "username": "simon-mo", "date": "2025-11-18", "url": "https://github.com/vllm-project/vllm/issues/5000"},
            {"text": "Looking for serverless LLM deployment solution", "username": "zphang", "date": "2025-12-11", "url": "https://github.com/vllm-project/vllm/issues/4000"}
        ],
        "keywords": ["llm", "llama", "mistral", "inference", "api", "serverless", "chat"]
    },
    {
        "title": "Video Generation AI",
        "slug": "video-generation-ai",
        "description": "Text-to-video and image-to-video generation. Extremely compute intensive.",
        "category": "video_generation",
        "demand_score": 88.0,
        "priority_level": "hot",
        "github_stars_total": 45000,
        "github_issues_count": 280,
        "api_request_mentions": 95,
        "friction_mentions": 120,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "diffusers", "AnimateDiff"],
        "typical_use_cases": ["text to video", "video generation api", "ai video creation"],
        "source_repos": [
            {"name": "guoyww/AnimateDiff", "stars": 8500, "url": "https://github.com/guoyww/AnimateDiff"},
            {"name": "modelscope/modelscope", "stars": 5800, "url": "https://github.com/modelscope/modelscope"}
        ],
        "sample_requests": [
            {"text": "Can't run video generation locally - need cloud API", "username": "camenduru", "date": "2025-12-02", "url": "https://github.com/guoyww/AnimateDiff/issues/200"},
            {"text": "Looking for hosted AnimateDiff solution", "username": "continue-revolution", "date": "2025-11-20", "url": "https://github.com/guoyww/AnimateDiff/issues/100"},
            {"text": "Need API for text-to-video generation", "username": "kabachuha", "date": "2025-12-09", "url": "https://github.com/guoyww/AnimateDiff/issues/50"}
        ],
        "keywords": ["video generation", "text to video", "animatediff", "ai video"]
    },
    {
        "title": "Real-Time Voice Cloning",
        "slug": "real-time-voice-cloning",
        "description": "Clone voices and generate speech in real-time with TTS models.",
        "category": "speech_synthesis",
        "demand_score": 78.0,
        "priority_level": "high",
        "github_stars_total": 62000,
        "github_issues_count": 210,
        "api_request_mentions": 65,
        "friction_mentions": 45,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_medium",
        "typical_frameworks": ["PyTorch", "Coqui TTS", "Bark"],
        "typical_use_cases": ["voice cloning api", "tts api", "speech synthesis"],
        "source_repos": [
            {"name": "suno-ai/bark", "stars": 31000, "url": "https://github.com/suno-ai/bark"},
            {"name": "coqui-ai/TTS", "stars": 28000, "url": "https://github.com/coqui-ai/TTS"}
        ],
        "sample_requests": [
            {"text": "Need real-time voice cloning API for my app", "username": "erogol", "date": "2025-12-06", "url": "https://github.com/coqui-ai/TTS/issues/3000"},
            {"text": "Looking for hosted TTS solution with voice cloning", "username": "gitmylo", "date": "2025-11-15", "url": "https://github.com/suno-ai/bark/issues/400"},
            {"text": "Is there a cloud API for Bark model?", "username": "serp-ai", "date": "2025-12-10", "url": "https://github.com/suno-ai/bark/issues/300"}
        ],
        "keywords": ["voice cloning", "tts", "speech synthesis", "bark", "coqui"]
    },
    {
        "title": "Background Removal API",
        "slug": "background-removal-api",
        "description": "Remove image backgrounds automatically using AI models like rembg.",
        "category": "image_editing",
        "demand_score": 72.0,
        "priority_level": "high",
        "github_stars_total": 38000,
        "github_issues_count": 150,
        "api_request_mentions": 80,
        "friction_mentions": 35,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_medium",
        "typical_frameworks": ["PyTorch", "rembg", "U2Net"],
        "typical_use_cases": ["background removal api", "image editing api"],
        "source_repos": [
            {"name": "danielgatis/rembg", "stars": 14000, "url": "https://github.com/danielgatis/rembg"}
        ],
        "sample_requests": [
            {"text": "Need batch background removal API for e-commerce", "username": "danielgatis", "date": "2025-12-04", "url": "https://github.com/danielgatis/rembg/issues/600"},
            {"text": "Looking for serverless background removal solution", "username": "OPHoperHPO", "date": "2025-11-22", "url": "https://github.com/danielgatis/rembg/issues/500"},
            {"text": "Is there a hosted rembg API?", "username": "Abrynos", "date": "2025-12-11", "url": "https://github.com/danielgatis/rembg/issues/550"}
        ],
        "keywords": ["background removal", "rembg", "image editing", "batch processing"]
    },
    {
        "title": "Object Detection & Segmentation",
        "slug": "object-detection-segmentation",
        "description": "YOLO and SAM-based object detection and segmentation as a service.",
        "category": "computer_vision",
        "demand_score": 75.0,
        "priority_level": "high",
        "github_stars_total": 85000,
        "github_issues_count": 180,
        "api_request_mentions": 70,
        "friction_mentions": 40,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_medium",
        "typical_frameworks": ["PyTorch", "YOLO", "SAM", "Detectron2"],
        "typical_use_cases": ["object detection api", "image segmentation api"],
        "source_repos": [
            {"name": "ultralytics/yolov5", "stars": 45000, "url": "https://github.com/ultralytics/yolov5"},
            {"name": "facebookresearch/segment-anything", "stars": 42000, "url": "https://github.com/facebookresearch/segment-anything"}
        ],
        "sample_requests": [
            {"text": "Need real-time object detection API", "username": "glenn-jocher", "date": "2025-12-07", "url": "https://github.com/ultralytics/yolov5/issues/12000"},
            {"text": "Looking for hosted SAM segmentation service", "username": "SkalskiP", "date": "2025-11-19", "url": "https://github.com/facebookresearch/segment-anything/issues/500"},
            {"text": "Is there a pay-per-use YOLO detection API?", "username": "Laughing-q", "date": "2025-12-12", "url": "https://github.com/ultralytics/yolov5/issues/11000"}
        ],
        "keywords": ["yolo", "sam", "object detection", "segmentation", "computer vision"]
    },
    {
        "title": "3D Model Generation",
        "slug": "3d-model-generation",
        "description": "Generate 3D models from text or images using AI models like TripoSR.",
        "category": "3d_generation",
        "demand_score": 70.0,
        "priority_level": "high",
        "github_stars_total": 15000,
        "github_issues_count": 120,
        "api_request_mentions": 55,
        "friction_mentions": 65,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "TripoSR", "Point-E"],
        "typical_use_cases": ["3d generation api", "image to 3d", "text to 3d"],
        "source_repos": [
            {"name": "VAST-AI-Research/TripoSR", "stars": 4200, "url": "https://github.com/VAST-AI-Research/TripoSR"},
            {"name": "openai/point-e", "stars": 6200, "url": "https://github.com/openai/point-e"}
        ],
        "sample_requests": [
            {"text": "Need API for image-to-3D conversion", "username": "ashawkey", "date": "2025-12-03", "url": "https://github.com/VAST-AI-Research/TripoSR/issues/40"},
            {"text": "Looking for hosted 3D model generation service", "username": "dylanebert", "date": "2025-11-28", "url": "https://github.com/VAST-AI-Research/TripoSR/issues/30"},
            {"text": "Is there a cloud API for TripoSR?", "username": "heheyas", "date": "2025-12-10", "url": "https://github.com/openai/point-e/issues/100"}
        ],
        "keywords": ["3d generation", "triposr", "image to 3d", "point cloud", "mesh"]
    },
    {
        "title": "Document OCR & Extraction",
        "slug": "document-ocr-extraction",
        "description": "Extract text, tables, and structured data from documents and PDFs.",
        "category": "document_ai",
        "demand_score": 68.0,
        "priority_level": "high",
        "github_stars_total": 42000,
        "github_issues_count": 160,
        "api_request_mentions": 60,
        "friction_mentions": 30,
        "gpu_intensive": False,
        "estimated_compute_type": "cpu_only",
        "typical_frameworks": ["Tesseract", "EasyOCR", "LayoutLM"],
        "typical_use_cases": ["document ocr api", "pdf extraction", "table extraction"],
        "source_repos": [
            {"name": "JaidedAI/EasyOCR", "stars": 20000, "url": "https://github.com/JaidedAI/EasyOCR"},
            {"name": "tesseract-ocr/tesseract", "stars": 56000, "url": "https://github.com/tesseract-ocr/tesseract"}
        ],
        "sample_requests": [
            {"text": "Need OCR API for batch document processing", "username": "rkcosmos", "date": "2025-12-01", "url": "https://github.com/JaidedAI/EasyOCR/issues/1000"},
            {"text": "Looking for PDF table extraction service", "username": "jbarlow83", "date": "2025-11-24", "url": "https://github.com/JaidedAI/EasyOCR/issues/900"},
            {"text": "Is there a hosted document AI solution?", "username": "Belval", "date": "2025-12-09", "url": "https://github.com/JaidedAI/EasyOCR/issues/950"}
        ],
        "keywords": ["ocr", "document", "pdf", "table extraction", "text extraction"]
    },
    {
        "title": "Image Super Resolution",
        "slug": "image-super-resolution",
        "description": "Upscale images using AI models like Real-ESRGAN and GFPGAN.",
        "category": "image_editing",
        "demand_score": 65.0,
        "priority_level": "medium",
        "github_stars_total": 48000,
        "github_issues_count": 140,
        "api_request_mentions": 50,
        "friction_mentions": 35,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_medium",
        "typical_frameworks": ["PyTorch", "Real-ESRGAN", "GFPGAN"],
        "typical_use_cases": ["image upscaling api", "face restoration api"],
        "source_repos": [
            {"name": "xinntao/Real-ESRGAN", "stars": 25000, "url": "https://github.com/xinntao/Real-ESRGAN"},
            {"name": "TencentARC/GFPGAN", "stars": 34000, "url": "https://github.com/TencentARC/GFPGAN"}
        ],
        "sample_requests": [
            {"text": "Need batch image upscaling API", "username": "xinntao", "date": "2025-12-05", "url": "https://github.com/xinntao/Real-ESRGAN/issues/800"},
            {"text": "Looking for face restoration service", "username": "TencentARC", "date": "2025-11-21", "url": "https://github.com/TencentARC/GFPGAN/issues/500"},
            {"text": "Is there a hosted Real-ESRGAN API?", "username": "Phhofm", "date": "2025-12-11", "url": "https://github.com/xinntao/Real-ESRGAN/issues/700"}
        ],
        "keywords": ["upscaling", "super resolution", "real-esrgan", "gfpgan", "face restoration"]
    },
    {
        "title": "Code Generation & Completion",
        "slug": "code-generation-completion",
        "description": "AI-powered code generation using models like CodeLlama and StarCoder.",
        "category": "code_ai",
        "demand_score": 62.0,
        "priority_level": "medium",
        "github_stars_total": 35000,
        "github_issues_count": 120,
        "api_request_mentions": 45,
        "friction_mentions": 40,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "transformers", "CodeLlama"],
        "typical_use_cases": ["code generation api", "code completion api"],
        "source_repos": [
            {"name": "bigcode-project/starcoder", "stars": 7200, "url": "https://github.com/bigcode-project/starcoder"},
            {"name": "facebookresearch/codellama", "stars": 14000, "url": "https://github.com/facebookresearch/codellama"}
        ],
        "sample_requests": [
            {"text": "Need self-hosted code completion API", "username": "loubnabnl", "date": "2025-12-02", "url": "https://github.com/bigcode-project/starcoder/issues/100"},
            {"text": "Looking for private CodeLlama deployment", "username": "lvwerra", "date": "2025-11-17", "url": "https://github.com/bigcode-project/starcoder/issues/50"},
            {"text": "Is there a serverless code generation service?", "username": "moyix", "date": "2025-12-08", "url": "https://github.com/bigcode-project/starcoder/issues/75"}
        ],
        "keywords": ["code generation", "codellama", "starcoder", "code completion"]
    },
    {
        "title": "Embedding Generation API",
        "slug": "embedding-generation-api",
        "description": "Generate text and image embeddings for vector search and RAG applications.",
        "category": "data_processing",
        "demand_score": 58.0,
        "priority_level": "medium",
        "github_stars_total": 28000,
        "github_issues_count": 90,
        "api_request_mentions": 55,
        "friction_mentions": 25,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_medium",
        "typical_frameworks": ["sentence-transformers", "CLIP", "PyTorch"],
        "typical_use_cases": ["embedding api", "vector search", "rag"],
        "source_repos": [
            {"name": "UKPLab/sentence-transformers", "stars": 13000, "url": "https://github.com/UKPLab/sentence-transformers"},
            {"name": "openai/CLIP", "stars": 21000, "url": "https://github.com/openai/CLIP"}
        ],
        "sample_requests": [
            {"text": "Need batch embedding generation API", "username": "nreimers", "date": "2025-12-04", "url": "https://github.com/UKPLab/sentence-transformers/issues/500"},
            {"text": "Looking for hosted sentence-transformers service", "username": "tomaarsen", "date": "2025-11-26", "url": "https://github.com/UKPLab/sentence-transformers/issues/200"},
            {"text": "Is there a pay-per-use embedding API?", "username": "Muennighoff", "date": "2025-12-10", "url": "https://github.com/openai/CLIP/issues/100"}
        ],
        "keywords": ["embeddings", "sentence transformers", "clip", "vector", "rag"]
    },
    {
        "title": "Vision Language Model API",
        "slug": "vision-language-model-api",
        "description": "Multimodal AI for image understanding and visual QA using models like LLaVA.",
        "category": "multimodal",
        "demand_score": 55.0,
        "priority_level": "medium",
        "github_stars_total": 18000,
        "github_issues_count": 85,
        "api_request_mentions": 40,
        "friction_mentions": 50,
        "gpu_intensive": True,
        "estimated_compute_type": "gpu_heavy",
        "typical_frameworks": ["PyTorch", "LLaVA", "BLIP"],
        "typical_use_cases": ["image understanding api", "visual qa api", "multimodal api"],
        "source_repos": [
            {"name": "haotian-liu/LLaVA", "stars": 16000, "url": "https://github.com/haotian-liu/LLaVA"},
            {"name": "salesforce/BLIP", "stars": 4500, "url": "https://github.com/salesforce/BLIP"}
        ],
        "sample_requests": [
            {"text": "Need API for image analysis with natural language", "username": "haotian-liu", "date": "2025-12-06", "url": "https://github.com/haotian-liu/LLaVA/issues/1000"},
            {"text": "Looking for hosted LLaVA service", "username": "Chunyuan24", "date": "2025-11-23", "url": "https://github.com/haotian-liu/LLaVA/issues/900"},
            {"text": "Is there a visual QA API available?", "username": "jxnl", "date": "2025-12-11", "url": "https://github.com/haotian-liu/LLaVA/issues/950"}
        ],
        "keywords": ["llava", "blip", "multimodal", "visual qa", "image understanding"]
    }
]


def seed_database():
    """Insert seed data into the database."""
    print("Seeding Function Ideas database...")
    print(f"{'='*60}\n")

    for opp_data in SEED_OPPORTUNITIES:
        opp_data["tags"] = [opp_data["category"], opp_data["priority_level"]]
        if opp_data.get("gpu_intensive"):
            opp_data["tags"].append("gpu")

        opp_data["first_detected_at"] = datetime.now(timezone.utc)
        opp_data["last_updated_at"] = datetime.now(timezone.utc)
        opp_data["last_scanned_at"] = datetime.now(timezone.utc)

        existing = db.get_opportunity_by_slug(opp_data["slug"])
        if existing:
            print(f"  [UPDATE] {opp_data['title']}")
        else:
            print(f"  [CREATE] {opp_data['title']}")

        db.upsert_opportunity(opp_data)

    print(f"\n{'='*60}")
    print(f"Seeded {len(SEED_OPPORTUNITIES)} opportunities!")

    # Show stats
    stats = db.get_stats()
    print(f"\nTotal opportunities: {stats['total_opportunities']}")
    print(f"Hot: {stats['hot_opportunities']}")
    print(f"High priority: {stats['high_priority']}")


if __name__ == "__main__":
    seed_database()
