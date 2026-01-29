// src/pages/editor/modelCaching/detectModelUsage.js
// Frontend-only detection of ML/LLM model patterns in Python code

/**
 * Patterns that indicate usage of heavy ML/LLM models
 * Each pattern has a weight (higher = more likely large model)
 */
const MODEL_PATTERNS = [
  // Transformers / HuggingFace
  { pattern: /from\s+transformers\s+import/i, weight: 10, category: "transformers" },
  { pattern: /import\s+transformers/i, weight: 10, category: "transformers" },
  { pattern: /AutoModel\./i, weight: 8, category: "transformers" },
  { pattern: /AutoTokenizer\./i, weight: 5, category: "transformers" },
  { pattern: /pipeline\s*\(\s*["']/i, weight: 7, category: "transformers" },

  // Diffusers
  { pattern: /import\s+diffusers/i, weight: 10, category: "diffusers" },
  { pattern: /from\s+diffusers\s+import/i, weight: 10, category: "diffusers" },
  { pattern: /StableDiffusion/i, weight: 10, category: "diffusers" },
  { pattern: /DiffusionPipeline/i, weight: 10, category: "diffusers" },

  // Whisper (OpenAI)
  { pattern: /import\s+whisper/i, weight: 10, category: "whisper" },
  { pattern: /whisper\.load_model/i, weight: 10, category: "whisper" },

  // Model file extensions
  { pattern: /\.safetensors/i, weight: 9, category: "model_file" },
  { pattern: /\.bin(?=["'\s)])/i, weight: 6, category: "model_file" },
  { pattern: /\.ckpt/i, weight: 8, category: "model_file" },
  { pattern: /\.pt(?=["'\s)])/i, weight: 7, category: "model_file" },
  { pattern: /\.pth(?=["'\s)])/i, weight: 7, category: "model_file" },

  // HuggingFace Hub
  { pattern: /hf_hub_download\s*\(/i, weight: 9, category: "hf_hub" },
  { pattern: /snapshot_download\s*\(/i, weight: 9, category: "hf_hub" },
  { pattern: /from_pretrained\s*\(/i, weight: 8, category: "hf_hub" },
  { pattern: /huggingface_hub/i, weight: 6, category: "hf_hub" },

  // PyTorch model loading
  { pattern: /torch\.hub\.load\s*\(/i, weight: 8, category: "torch" },
  { pattern: /torch\.load\s*\(/i, weight: 7, category: "torch" },
  { pattern: /torch\.jit\.load\s*\(/i, weight: 7, category: "torch" },

  // TensorFlow/Keras
  { pattern: /tf\.saved_model\.load/i, weight: 7, category: "tensorflow" },
  { pattern: /keras\.models\.load_model/i, weight: 7, category: "tensorflow" },

  // ONNX
  { pattern: /onnxruntime/i, weight: 6, category: "onnx" },
  { pattern: /\.onnx/i, weight: 6, category: "onnx" },

  // Sentence Transformers
  { pattern: /SentenceTransformer/i, weight: 8, category: "sentence_transformers" },
  { pattern: /sentence_transformers/i, weight: 8, category: "sentence_transformers" },

  // LangChain / LLM frameworks
  { pattern: /from\s+langchain/i, weight: 5, category: "langchain" },
  { pattern: /llama_cpp/i, weight: 9, category: "llama" },
  { pattern: /llama\.cpp/i, weight: 9, category: "llama" },
  { pattern: /\.gguf/i, weight: 9, category: "llama" },
  { pattern: /\.ggml/i, weight: 9, category: "llama" },

  // vLLM
  { pattern: /from\s+vllm/i, weight: 9, category: "vllm" },
  { pattern: /import\s+vllm/i, weight: 9, category: "vllm" },

  // Rembg (background removal - downloads U2Net models)
  { pattern: /from\s+rembg\s+import/i, weight: 8, category: "rembg" },
  { pattern: /import\s+rembg/i, weight: 8, category: "rembg" },
  { pattern: /rembg\.remove/i, weight: 8, category: "rembg" },

  // Ultralytics / YOLO (object detection models)
  { pattern: /from\s+ultralytics\s+import/i, weight: 9, category: "ultralytics" },
  { pattern: /import\s+ultralytics/i, weight: 9, category: "ultralytics" },
  { pattern: /YOLO\s*\(/i, weight: 9, category: "ultralytics" },
  { pattern: /\.predict\s*\(/i, weight: 3, category: "ultralytics" },

  // OpenCV DNN (deep learning models)
  { pattern: /cv2\.dnn\.readNet/i, weight: 7, category: "opencv_dnn" },
  { pattern: /cv2\.dnn\.readModel/i, weight: 7, category: "opencv_dnn" },

  // Detectron2 (Facebook AI)
  { pattern: /from\s+detectron2/i, weight: 9, category: "detectron2" },
  { pattern: /import\s+detectron2/i, weight: 9, category: "detectron2" },

  // CLIP (OpenAI)
  { pattern: /import\s+clip/i, weight: 8, category: "clip" },
  { pattern: /clip\.load\s*\(/i, weight: 9, category: "clip" },

  // Segment Anything (SAM)
  { pattern: /segment_anything/i, weight: 9, category: "sam" },
  { pattern: /SamPredictor/i, weight: 9, category: "sam" },
  { pattern: /sam_model_registry/i, weight: 9, category: "sam" },

  // TorchVision pretrained models
  { pattern: /torchvision\.models\./i, weight: 6, category: "torchvision" },
  { pattern: /weights\s*=\s*["']?\w+_Weights/i, weight: 7, category: "torchvision" },

  // spaCy NLP models
  { pattern: /spacy\.load\s*\(/i, weight: 7, category: "spacy" },
  { pattern: /import\s+spacy/i, weight: 5, category: "spacy" },

  // Fairseq
  { pattern: /from\s+fairseq/i, weight: 8, category: "fairseq" },
  { pattern: /fairseq\.hub/i, weight: 8, category: "fairseq" },

  // DeepFace
  { pattern: /from\s+deepface/i, weight: 8, category: "deepface" },
  { pattern: /DeepFace\./i, weight: 8, category: "deepface" },

  // InsightFace
  { pattern: /from\s+insightface/i, weight: 8, category: "insightface" },
  { pattern: /insightface\.app/i, weight: 8, category: "insightface" },

  // ESPNet / speech models
  { pattern: /from\s+espnet/i, weight: 8, category: "espnet" },
  { pattern: /espnet_model_zoo/i, weight: 8, category: "espnet" },

  // Bark (text-to-speech)
  { pattern: /from\s+bark/i, weight: 8, category: "bark" },
  { pattern: /bark\.generate_audio/i, weight: 8, category: "bark" },

  // TTS (Coqui)
  { pattern: /from\s+TTS/i, weight: 8, category: "tts" },
  { pattern: /TTS\.api/i, weight: 8, category: "tts" },
];

/**
 * Mapping of known model names/patterns to estimated sizes (in GB)
 * These are rough estimates for common models
 */
const MODEL_SIZE_ESTIMATES = {
  // Stable Diffusion variants
  "stable-diffusion": 4.0,
  "sd-xl": 6.5,
  "sdxl": 6.5,
  "sd-1.5": 4.0,
  "sd-2.1": 5.0,

  // Whisper variants
  "whisper-tiny": 0.04,
  "whisper-base": 0.07,
  "whisper-small": 0.24,
  "whisper-medium": 0.77,
  "whisper-large": 2.9,
  "whisper-large-v2": 2.9,
  "whisper-large-v3": 3.1,

  // LLaMA variants
  "llama-7b": 13.5,
  "llama-13b": 26.0,
  "llama-2-7b": 13.5,
  "llama-2-13b": 26.0,
  "llama-2-70b": 130.0,
  "llama-3": 16.0,

  // Mistral
  "mistral-7b": 14.5,
  "mixtral": 90.0,

  // BERT variants
  "bert-base": 0.44,
  "bert-large": 1.3,
  "distilbert": 0.27,
  "roberta": 0.5,

  // GPT-2 variants
  "gpt2": 0.5,
  "gpt2-medium": 1.4,
  "gpt2-large": 3.1,
  "gpt2-xl": 6.1,

  // Sentence transformers
  "all-minilm": 0.09,
  "all-mpnet": 0.44,

  // Embedding models
  "bge-": 1.3,
  "e5-": 1.3,

  // Rembg / U2Net models
  "rembg": 0.18, // ~176 MB for u2net
  "u2net": 0.18,
  "u2netp": 0.004, // ~4.7 MB for u2netp (lightweight)
  "u2net_human_seg": 0.18,
  "silueta": 0.044, // ~44 MB

  // YOLO / Ultralytics
  "yolov8n": 0.006, // ~6 MB nano
  "yolov8s": 0.022, // ~22 MB small
  "yolov8m": 0.052, // ~52 MB medium
  "yolov8l": 0.087, // ~87 MB large
  "yolov8x": 0.136, // ~136 MB extra large
  "yolov5": 0.03,
  "yolo": 0.05,

  // CLIP
  "clip-vit-b": 0.6,
  "clip-vit-l": 1.7,
  "clip": 0.9,

  // Segment Anything (SAM)
  "sam-vit-h": 2.4,
  "sam-vit-l": 1.2,
  "sam-vit-b": 0.4,
  "sam": 2.4,

  // TorchVision models
  "resnet50": 0.1,
  "resnet101": 0.18,
  "vgg16": 0.53,
  "vgg19": 0.55,
  "efficientnet": 0.02,
  "mobilenet": 0.014,

  // spaCy models
  "en_core_web_sm": 0.012,
  "en_core_web_md": 0.044,
  "en_core_web_lg": 0.56,
  "en_core_web_trf": 0.46,

  // Face recognition
  "deepface": 0.55,
  "insightface": 0.35,
  "arcface": 0.25,

  // TTS models
  "bark": 5.0,
  "coqui-tts": 0.5,
  "tacotron": 0.12,

  // Default for unknown models
  __default: 2.0,
};

/**
 * Detect if code contains ML/LLM model usage patterns
 * @param {string} code - Python source code
 * @returns {object} Detection result with confidence score and details
 */
export function detectModelUsage(code) {
  if (!code || typeof code !== "string") {
    return {
      detected: false,
      confidence: 0,
      patterns: [],
      categories: [],
      estimatedSizeGb: 0,
      modelHints: [],
    };
  }

  const matchedPatterns = [];
  const categories = new Set();
  const modelHints = [];
  let totalWeight = 0;

  // Check each pattern
  for (const { pattern, weight, category } of MODEL_PATTERNS) {
    const matches = code.match(new RegExp(pattern, "gi"));
    if (matches) {
      matchedPatterns.push({
        pattern: pattern.source,
        category,
        weight,
        count: matches.length,
        samples: matches.slice(0, 3),
      });
      categories.add(category);
      totalWeight += weight * Math.min(matches.length, 3);
    }
  }

  // Extract potential model names from the code
  const modelNamePatterns = [
    // HuggingFace model repo format: "owner/model-name"
    /["']([a-zA-Z0-9_-]+\/[a-zA-Z0-9_.-]+)["']/g,
    // from_pretrained("model-name")
    /from_pretrained\s*\(\s*["']([^"']+)["']/gi,
    // load_model("model-name")
    /load_model\s*\(\s*["']([^"']+)["']/gi,
    // pipeline("task", model="model-name")
    /model\s*=\s*["']([^"']+)["']/gi,
  ];

  for (const namePattern of modelNamePatterns) {
    const matches = code.matchAll(namePattern);
    for (const match of matches) {
      if (match[1] && match[1].length > 3) {
        modelHints.push(match[1]);
      }
    }
  }

  // Estimate model size based on detected hints
  const estimatedSizeGb = estimateModelSize(modelHints, Array.from(categories));

  // Calculate confidence (0-100)
  const confidence = Math.min(100, Math.round((totalWeight / 30) * 100));

  return {
    detected: totalWeight >= 5,
    confidence,
    patterns: matchedPatterns,
    categories: Array.from(categories),
    estimatedSizeGb,
    modelHints: [...new Set(modelHints)],
  };
}

/**
 * Estimate the total model size based on detected model hints
 * @param {string[]} modelHints - Detected model names/paths
 * @param {string[]} categories - Detected categories
 * @returns {number} Estimated size in GB
 */
function estimateModelSize(modelHints, categories) {
  if (!modelHints.length && !categories.length) return 0;

  let maxEstimate = 0;

  // Check model hints against known sizes
  for (const hint of modelHints) {
    const lowerHint = hint.toLowerCase();
    for (const [key, size] of Object.entries(MODEL_SIZE_ESTIMATES)) {
      if (key !== "__default" && lowerHint.includes(key)) {
        maxEstimate = Math.max(maxEstimate, size);
      }
    }
  }

  // If no specific model found, use category-based estimates
  if (maxEstimate === 0 && categories.length) {
    const categoryDefaults = {
      diffusers: 4.5,
      transformers: 2.0,
      whisper: 1.5,
      torch: 1.5,
      tensorflow: 1.5,
      hf_hub: 2.0,
      sentence_transformers: 0.5,
      vllm: 14.0,
      llama: 14.0,
      langchain: 1.0,
      onnx: 1.0,
      model_file: 2.0,
      // New categories
      rembg: 0.18,
      ultralytics: 0.05,
      opencv_dnn: 0.2,
      detectron2: 0.35,
      clip: 0.9,
      sam: 2.4,
      torchvision: 0.1,
      spacy: 0.3,
      fairseq: 1.0,
      deepface: 0.55,
      insightface: 0.35,
      espnet: 0.5,
      bark: 5.0,
      tts: 0.5,
    };

    for (const cat of categories) {
      maxEstimate = Math.max(maxEstimate, categoryDefaults[cat] || 1.0);
    }
  }

  // Fallback to default
  if (maxEstimate === 0) {
    maxEstimate = MODEL_SIZE_ESTIMATES.__default;
  }

  // Round to 1 decimal place
  return Math.round(maxEstimate * 10) / 10;
}

/**
 * Check if the selected compute backend is Modal
 * @param {object} projectMeta - Project metadata
 * @returns {boolean}
 */
export function isModalBackend(projectMeta) {
  if (!projectMeta) return false;

  // Check various places where backend might be stored
  const backendKeys = [
    projectMeta.computeBackend,
    projectMeta.backend,
    projectMeta.runtime,
    projectMeta.infrastructure,
    projectMeta.hardware?.backend,
  ];

  for (const val of backendKeys) {
    if (typeof val === "string") {
      const lower = val.toLowerCase();
      if (lower.includes("modal")) return true;
    }
  }

  // For now, assume Modal if GPU hardware is selected (common pattern)
  const hw = projectMeta.hardware;
  if (hw && (hw.gpuType || hw.gpuMemGb)) {
    return true;
  }

  // Default: treat all cloud functions as potentially Modal-backed
  // This is a frontend-only assumption until backend confirms
  return true;
}

/**
 * Calculate pricing for model caching
 * @param {number} sizeGb - Model size in GB
 * @returns {object} Pricing breakdown
 */
export function calculateCachingPrice(sizeGb) {
  const FREE_TIER_GB = 1;
  const PRICE_PER_GB_MONTH = 0.20;

  const billableGb = Math.max(0, sizeGb - FREE_TIER_GB);
  const monthlyPrice = billableGb * PRICE_PER_GB_MONTH;

  return {
    totalSizeGb: sizeGb,
    freeTierGb: FREE_TIER_GB,
    billableGb,
    pricePerGbMonth: PRICE_PER_GB_MONTH,
    monthlyPrice,
    monthlyCost: monthlyPrice.toFixed(2),
    isFree: billableGb === 0,
  };
}

/**
 * Hook-style function to analyze code and determine if caching suggestion should show
 * @param {string} code - Python source code
 * @param {object} projectMeta - Project metadata
 * @returns {object} Full analysis with display recommendation
 */
export function analyzeForCachingSuggestion(code, projectMeta) {
  const detection = detectModelUsage(code);
  const isModal = isModalBackend(projectMeta);
  const pricing = calculateCachingPrice(detection.estimatedSizeGb);

  const shouldSuggest = detection.detected && detection.confidence >= 30 && isModal;

  return {
    ...detection,
    isModalBackend: isModal,
    pricing,
    shouldSuggest,
    dismissible: true,
  };
}

export default {
  detectModelUsage,
  isModalBackend,
  calculateCachingPrice,
  analyzeForCachingSuggestion,
};
