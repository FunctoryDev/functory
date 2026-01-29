// src/pages/editor/PublishModal.jsx
import React from "react";
import { useAuth, apiFetch, useToast } from "@/App";
import { motion, AnimatePresence } from "framer-motion";
import { trackEvent } from "@/lib/analytics";
import {
  X, Globe, DollarSign, Tag as TagIcon,
  CheckCircle2, AlertCircle, Sparkles, Calculator,
  Code2, FileText, HelpCircle, Wand2, Loader2, Eye, RefreshCw,
  Maximize2, ChevronDown
} from "lucide-react";
import RichTextEditor, { ExpandedRichTextEditor } from "@/components/RichTextEditor";
import LogoImg from "@/assets/logo.png";

/**
 * Extrait la signature de def main(...) depuis le code Python
 * Retourne les paramètres sous forme de string (ex: "file: UploadFile, options: dict")
 * Retourne null si pas de paramètres (fonction sans arguments)
 */
function extractMainSignature(code) {
  if (!code) return null;

  // Regex pour capturer def main(...) avec les paramètres (supporte multi-lignes)
  const mainRegex = /def\s+main\s*\(([\s\S]*?)\)\s*(?:->[\s\S]*?)?\s*:/;
  const match = code.match(mainRegex);

  if (!match) return null;

  // Normalise les espaces/retours à la ligne
  const params = match[1].replace(/\s+/g, ' ').trim();

  // Si pas de paramètres, retourne null (pas de pricing dynamique possible)
  if (!params) return null;

  return params;
}

/**
 * Vérifie si la fonction main() a des arguments
 */
function hasMainArguments(code) {
  return extractMainSignature(code) !== null;
}

/**
 * Analyse les types de paramètres pour générer des exemples de pricing pertinents
 * Distingue les paramètres singuliers (UploadFile) des paramètres multiples (List[UploadFile])
 */
function analyzeSignatureTypes(signature) {
  if (!signature) return { hasFile: false, hasText: false, hasList: false, fileParams: [], textParams: [], listParams: [], isFileList: false, isTextList: false, isImageList: false };

  const lower = signature.toLowerCase();

  // Détection des listes de fichiers (List[UploadFile], list[FilePath], etc.)
  const listFilePatterns = /(\w+)\s*:\s*(?:list|array|sequence)\s*\[\s*(uploadfile|filepath|file|bytes)/gi;
  const listFileParams = [];
  let match;
  while ((match = listFilePatterns.exec(signature)) !== null) {
    listFileParams.push(match[1]);
  }

  // Détection des fichiers singuliers (UploadFile, FilePath, file, pdf, audio, video, image)
  // Exclure ceux qui sont déjà dans listFileParams
  const filePatterns = /(\w+)\s*:\s*(uploadfile|filepath|file|bytes|binaryio)/gi;
  const fileParams = [];
  while ((match = filePatterns.exec(signature)) !== null) {
    if (!listFileParams.includes(match[1])) {
      fileParams.push(match[1]);
    }
  }

  // Détection des listes de textes (List[str], list[string], etc.)
  const listTextPatterns = /(\w+)\s*:\s*(?:list|array|sequence)\s*\[\s*(str|text|string)/gi;
  const listTextParams = [];
  while ((match = listTextPatterns.exec(signature)) !== null) {
    listTextParams.push(match[1]);
  }

  // Détection des textes singuliers
  const textPatterns = /(\w+)\s*:\s*(str|text|string)/gi;
  const textParams = [];
  while ((match = textPatterns.exec(signature)) !== null) {
    if (!listTextParams.includes(match[1])) {
      textParams.push(match[1]);
    }
  }

  // Détection des listes génériques
  const listPatterns = /(\w+)\s*:\s*(list|array)/gi;
  const listParams = [];
  while ((match = listPatterns.exec(signature)) !== null) {
    listParams.push(match[1]);
  }

  // Détection par nom de paramètre (heuristique)
  const paramNames = signature.match(/(\w+)\s*:/g) || [];
  for (const p of paramNames) {
    const name = p.replace(':', '').trim().toLowerCase();
    if (['file', 'pdf', 'document', 'audio', 'video', 'image', 'img', 'photo'].includes(name) && !fileParams.includes(name) && !listFileParams.includes(name)) {
      fileParams.push(name);
    }
    if (['text', 'content', 'message', 'prompt', 'query', 'input'].includes(name) && !textParams.includes(name) && !listTextParams.includes(name)) {
      textParams.push(name);
    }
    if (['items', 'rows', 'data', 'entries', 'records'].includes(name) && !listParams.includes(name)) {
      listParams.push(name);
    }
  }

  // Détecter si les fichiers images sont des listes
  const isImageList = listFileParams.some(p =>
    p.toLowerCase().includes('image') || p.toLowerCase().includes('img') || p.toLowerCase().includes('photo')
  ) || (lower.includes('list[') && (lower.includes('image') || lower.includes('img') || lower.includes('photo')));

  return {
    hasFile: fileParams.length > 0 || listFileParams.length > 0,
    hasText: textParams.length > 0 || listTextParams.length > 0,
    hasList: listParams.length > 0,
    fileParams,
    textParams,
    listParams,
    // Nouveaux champs pour distinguer singulier vs liste
    listFileParams,
    listTextParams,
    isFileList: listFileParams.length > 0,
    isTextList: listTextParams.length > 0,
    isImageList,
    // Détection spécifique du type de fichier
    isPdf: lower.includes('pdf'),
    isAudio: lower.includes('audio') || lower.includes('mp3') || lower.includes('wav'),
    isVideo: lower.includes('video') || lower.includes('mp4'),
    isImage: lower.includes('image') || lower.includes('img') || lower.includes('photo') || lower.includes('png') || lower.includes('jpg'),
  };
}

/**
 * Génère un template de script de pricing basé sur la signature de main()
 * Le template utilise EXACTEMENT la même signature que la fonction main()
 * Distingue les paramètres singuliers (prix fixe ou basé sur contenu) des listes (prix par élément)
 */
function generatePricingTemplate(mainSignature) {
  // Si pas de signature, pas de pricing dynamique possible
  if (!mainSignature) {
    return null;
  }

  const types = analyzeSignatureTypes(mainSignature);

  // Générer des exemples pertinents basés sur les types détectés
  let examples = [];

  // LISTES DE FICHIERS - pricing par élément OK
  if (types.isFileList) {
    const listFileParam = types.listFileParams[0] || 'files';

    if (types.isImageList) {
      examples.push(`    # Pricing par image (liste d'images)
    # num_images = len(${listFileParam}) if ${listFileParam} else 0
    # return max(0.05, num_images * 0.08)  # $0.08/image, min $0.05`);
    } else if (types.isPdf) {
      examples.push(`    # Pricing par page PDF (liste de PDFs)
    # total_pages = 0
    # for f in ${listFileParam}:
    #     if hasattr(f, 'file_b64'):
    #         import base64, fitz
    #         pdf_bytes = base64.b64decode(f.file_b64)
    #         doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    #         total_pages += len(doc)
    # return max(0.05, total_pages * 0.05)  # $0.05/page, min $0.05`);
    } else {
      examples.push(`    # Pricing par fichier (liste de fichiers)
    # num_files = len(${listFileParam}) if ${listFileParam} else 0
    # return max(0.05, num_files * 0.05)  # $0.05/fichier, min $0.05`);
    }
  }

  // FICHIERS SINGULIERS - pricing basé sur le contenu, PAS sur le "nombre"
  if (types.hasFile && types.fileParams.length > 0) {
    const fileParam = types.fileParams[0] || 'file';

    if (types.isPdf) {
      examples.push(`    # Pricing par page PDF (fichier singulier)
    # if hasattr(${fileParam}, 'file_b64'):
    #     import base64, fitz
    #     pdf_bytes = base64.b64decode(${fileParam}.file_b64)
    #     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    #     num_pages = len(doc)
    #     return max(0.05, num_pages * 0.05)  # $0.05/page, min $0.05`);
    } else if (types.isAudio) {
      examples.push(`    # Pricing par durée audio (fichier singulier)
    # if hasattr(${fileParam}, 'file_b64'):
    #     import base64
    #     from pydub import AudioSegment
    #     import io
    #     audio_bytes = base64.b64decode(${fileParam}.file_b64)
    #     audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
    #     duration_minutes = len(audio) / 60000
    #     return max(0.05, duration_minutes * 0.10)  # $0.10/minute, min $0.05`);
    } else if (types.isVideo) {
      examples.push(`    # Pricing par taille vidéo (fichier singulier)
    # import base64
    # file_size_mb = len(base64.b64decode(${fileParam}.file_b64)) / (1024 * 1024)
    # return max(0.10, file_size_mb * 0.05)  # $0.05/MB, min $0.10`);
    } else if (types.isImage) {
      // Image SINGULIÈRE - prix FIXE par exécution, pas "/image" !
      examples.push(`    # Pricing fixe par exécution (1 image singulière)
    # Note: PAS de pricing "/image" car il y a toujours 1 seule image
    # return 0.10  # $0.10/run (prix fixe par exécution)`);
    } else {
      examples.push(`    # Pricing par taille de fichier (fichier singulier)
    # if hasattr(${fileParam}, 'file_b64'):
    #     import base64
    #     file_size_kb = len(base64.b64decode(${fileParam}.file_b64)) / 1024
    #     return max(0.05, file_size_kb * 0.001)  # $0.001/KB, min $0.05`);
    }
  }

  // LISTES DE TEXTES - pricing par élément OK
  if (types.isTextList) {
    const listTextParam = types.listTextParams[0] || 'texts';
    examples.push(`    # Pricing par texte (liste de textes)
    # num_texts = len(${listTextParam}) if ${listTextParam} else 0
    # return max(0.05, num_texts * 0.02)  # $0.02/texte, min $0.05`);
  }

  // TEXTES SINGULIERS - pricing par exécution ou longueur
  if (types.hasText && types.textParams.length > 0) {
    const textParam = types.textParams[0] || 'text';
    examples.push(`    # Pricing fixe par exécution (texte singulier)
    # Note: Pour un texte court, préférer un prix fixe
    # return 0.05  # $0.05/run (prix fixe par exécution)

    # OU pricing par longueur si texte long:
    # char_count = len(${textParam}) if ${textParam} else 0
    # return max(0.05, char_count * 0.0001)  # $0.0001/caractère, min $0.05`);
  }

  // LISTES GÉNÉRIQUES
  if (types.hasList && !types.isFileList && !types.isTextList) {
    const listParam = types.listParams[0] || 'items';
    examples.push(`    # Pricing par nombre d'éléments (liste)
    # item_count = len(${listParam}) if ${listParam} else 0
    # return max(0.05, item_count * 0.02)  # $0.02/élément, min $0.05`);
  }

  // Si aucun type détecté, donner un exemple générique
  if (examples.length === 0) {
    examples.push(`    # Votre logique de pricing ici
    # Exemple: prix fixe par exécution
    # return 0.05  # $0.05/run`);
  }

  const examplesStr = examples.join('\n\n');

  return `def calculate_price(${mainSignature}) -> float:
    """
    Calcule le prix en fonction des inputs.
    Retourne le prix en dollars ($).

    Paramètres identiques à votre fonction main():
    ${mainSignature}
    """
${examplesStr}

    return 0.05  # Prix par défaut (minimum recommandé)
`;
}

/**
 * Génère un hash simple du code pour détecter les changements substantiels
 */
function getCodeFingerprint(code) {
  if (!code) return "";
  // Extraire la signature de main() et compter les lignes non-vides
  const signature = extractMainSignature(code) || "";
  const nonEmptyLines = code.split('\n').filter(l => l.trim() && !l.trim().startsWith('#')).length;
  // Hash simple basé sur la signature + nombre de lignes + longueur du code
  return `${signature}|${nonEmptyLines}|${code.length}`;
}

/**
 * Calcule la différence entre deux fingerprints pour déterminer si le code a substantiellement changé
 * Retourne true si le changement est significatif (>20% de différence)
 */
function hasCodeChangedSubstantially(oldFingerprint, newFingerprint) {
  if (!oldFingerprint || !newFingerprint) return false;

  const [oldSig, oldLines, oldLen] = oldFingerprint.split('|');
  const [newSig, newLines, newLen] = newFingerprint.split('|');

  // Si la signature a changé, c'est un changement substantiel
  if (oldSig !== newSig) return true;

  // Calculer le pourcentage de changement
  const linesDiff = Math.abs(parseInt(oldLines) - parseInt(newLines));
  const lenDiff = Math.abs(parseInt(oldLen) - parseInt(newLen));

  const linesChangePercent = (linesDiff / Math.max(parseInt(oldLines), 1)) * 100;
  const lenChangePercent = (lenDiff / Math.max(parseInt(oldLen), 1)) * 100;

  // Changement substantiel si >20% de lignes ou >30% de longueur
  return linesChangePercent > 20 || lenChangePercent > 30;
}

/**
 * Clé localStorage pour un repo donné
 */
function getStorageKey(repoId) {
  return `publish_modal_draft_${repoId}`;
}

/**
 * Sauvegarde les données du modal dans localStorage
 */
function saveDraftToStorage(repoId, data) {
  if (!repoId) return;
  try {
    localStorage.setItem(getStorageKey(repoId), JSON.stringify({
      ...data,
      savedAt: Date.now(),
    }));
  } catch (e) {
    console.warn("Failed to save publish draft:", e);
  }
}

/**
 * Charge les données du modal depuis localStorage
 */
function loadDraftFromStorage(repoId) {
  if (!repoId) return null;
  try {
    const raw = localStorage.getItem(getStorageKey(repoId));
    if (!raw) return null;
    const data = JSON.parse(raw);
    // Ignorer les drafts de plus de 7 jours
    if (data.savedAt && Date.now() - data.savedAt > 7 * 24 * 60 * 60 * 1000) {
      localStorage.removeItem(getStorageKey(repoId));
      return null;
    }
    return data;
  } catch (e) {
    console.warn("Failed to load publish draft:", e);
    return null;
  }
}

/**
 * Supprime le draft du localStorage
 */
function clearDraftFromStorage(repoId) {
  if (!repoId) return;
  try {
    localStorage.removeItem(getStorageKey(repoId));
  } catch (e) {
    console.warn("Failed to clear publish draft:", e);
  }
}


/**
 * PublishModal — ID-only publish
 * Supporte le pricing fixe OU le pricing dynamique (script personnalisé)
 */
export default function PublishModal({
  open,
  onClose,
  onSubmit,
  initial = {},
  repoId,
  entrypoint,
  jwt,
  code = "",
  pyproject = "",
}) {
  const { jwt: ctxJwt } = useAuth() || {};
  const authJwt = jwt || ctxJwt || "";
  const { push: notify } = useToast();

  const [name, setName] = React.useState(initial.name || "");
  const [description, setDescription] = React.useState(initial.description || "");
  const [tagsCsv, setTagsCsv] = React.useState(initial.tagsCsv || "");

  // Prix fixe (mode fixed)
  const [marginPerSec, setMarginPerSec] = React.useState(
    Number.isFinite(initial.marginPerSec) ? String(initial.marginPerSec) : "0"
  );
  const [fixedFee, setFixedFee] = React.useState(
    Number.isFinite(initial.fixedFee) ? String(initial.fixedFee) : "0"
  );

  // Pricing dynamique (mode dynamic)
  const [pricingMode, setPricingMode] = React.useState("fixed"); // "fixed" | "dynamic"
  const [pricingCode, setPricingCode] = React.useState("");
  const [pricingSummary, setPricingSummary] = React.useState(""); // Ex: "$0.01/row"
  const [pricingDescription, setPricingDescription] = React.useState("");
  const [showExample, setShowExample] = React.useState(false);

  // Génération AI du pricing
  const [aiGenerating, setAiGenerating] = React.useState(false);
  const [aiError, setAiError] = React.useState("");
  const [aiRateLimited, setAiRateLimited] = React.useState(false); // Limite de requêtes atteinte
  const [userPricingPrompt, setUserPricingPrompt] = React.useState(""); // Prompt personnalisé pour régénérer le pricing

  // Visibility & parsed pricing
  const [showComments, setShowComments] = React.useState(false); // Mode compact par défaut (sans commentaires)
  const [hasAiGenerated, setHasAiGenerated] = React.useState(false);
  const [priceValue, setPriceValue] = React.useState("0.05");
  const [priceUnit, setPriceUnit] = React.useState("row");

  // Fonction pour filtrer les commentaires du code (mode compact)
  const getDisplayCode = React.useCallback((code, showComments) => {
    if (!code || showComments) return code;
    // Filtrer les lignes qui sont uniquement des commentaires (commencent par #)
    // Garder les lignes de code même si elles ont un commentaire en fin de ligne
    return code
      .split('\n')
      .filter(line => {
        const trimmed = line.trim();
        // Garder les lignes vides, les lignes de code, les docstrings
        return !trimmed.startsWith('#') || trimmed.startsWith('#!');
      })
      .join('\n');
  }, []);

  // Code affiché (avec ou sans commentaires)
  const displayedPricingCode = React.useMemo(
    () => getDisplayCode(pricingCode, showComments),
    [pricingCode, showComments, getDisplayCode]
  );

  // Draft & code change detection
  const [showCodeChangeWarning, setShowCodeChangeWarning] = React.useState(false);
  const [draftLoaded, setDraftLoaded] = React.useState(false);
  const [showCustomizePricing, setShowCustomizePricing] = React.useState(false);

  // Description editor
  const [showExpandedDescription, setShowExpandedDescription] = React.useState(false);

  // Pricing script collapsible section
  const [pricingScriptOpen, setPricingScriptOpen] = React.useState(false);

  // Extraire la signature de main() du code
  const mainSignature = React.useMemo(() => extractMainSignature(code), [code]);
  const pricingTemplate = React.useMemo(() => generatePricingTemplate(mainSignature), [mainSignature]);

  // Liste des unités de pricing disponibles
  const pricingUnits = ["row", "page", "char", "word", "minute", "second", "MB", "KB", "item", "request"];

  // Ref pour le code actuel (évite les closures périmées)
  const pricingCodeRef = React.useRef(pricingCode);
  React.useEffect(() => {
    pricingCodeRef.current = pricingCode;
  }, [pricingCode]);

  // Ref pour stocker l'ancien prix (pour le remplacement)
  const lastPriceRef = React.useRef(priceValue);
  const lastUnitRef = React.useRef(priceUnit);

  // Ref pour éviter les boucles infinies
  const isUpdatingFromInputs = React.useRef(false);

  // Fonction simple pour remplacer l'ancien prix par le nouveau dans tout le code
  const updatePricingCodeWithPrice = (oldPrice, newPrice, oldUnit, newUnit, currentCode) => {
    if (!currentCode || !oldPrice || !newPrice) return currentCode;

    let updatedCode = currentCode;

    // Remplacer toutes les occurrences de l'ancien prix par le nouveau
    // Pattern: nombre décimal (ex: 0.05, 0.10, etc.)
    const oldPriceRegex = new RegExp(`\\b${oldPrice.replace('.', '\\.')}\\b`, 'g');
    updatedCode = updatedCode.replace(oldPriceRegex, newPrice);

    // Remplacer l'unité dans les commentaires (format: $X.XX/unit)
    if (oldUnit !== newUnit) {
      const unitRegex = new RegExp(`(\\$[\\d.]+\\/)${oldUnit}\\b`, 'g');
      updatedCode = updatedCode.replace(unitRegex, `$1${newUnit}`);
    }

    return updatedCode;
  };

  // Sync le prix vers les autres champs et le code quand il change
  const handlePriceChange = (newPrice) => {
    const oldPrice = lastPriceRef.current;
    setPriceValue(newPrice);
    setPricingSummary(`$${newPrice}/${priceUnit}`);

    // Mettre à jour le code Python en remplaçant l'ancien prix par le nouveau
    if (hasAiGenerated && pricingCodeRef.current && oldPrice && oldPrice !== newPrice) {
      isUpdatingFromInputs.current = true;
      const updatedCode = updatePricingCodeWithPrice(oldPrice, newPrice, priceUnit, priceUnit, pricingCodeRef.current);
      if (updatedCode !== pricingCodeRef.current) {
        setPricingCode(updatedCode);
      }
    }

    lastPriceRef.current = newPrice;
  };

  // Sync l'unité vers les autres champs et le code quand elle change
  const handleUnitChange = (newUnit) => {
    const oldUnit = lastUnitRef.current;
    setPriceUnit(newUnit);
    setPricingSummary(`$${priceValue}/${newUnit}`);

    // Mettre à jour le code Python en remplaçant l'ancienne unité par la nouvelle
    if (hasAiGenerated && pricingCodeRef.current && oldUnit && oldUnit !== newUnit) {
      isUpdatingFromInputs.current = true;
      const updatedCode = updatePricingCodeWithPrice(priceValue, priceValue, oldUnit, newUnit, pricingCodeRef.current);
      if (updatedCode !== pricingCodeRef.current) {
        setPricingCode(updatedCode);
      }
    }

    lastUnitRef.current = newUnit;
  };

  // Effect pour extraire le prix du code quand il change (édition manuelle du code)
  React.useEffect(() => {
    // Skip si c'est nous qui avons mis à jour le code
    if (isUpdatingFromInputs.current) {
      isUpdatingFromInputs.current = false;
      return;
    }
    if (!pricingCode) return;

    // Extraire le prix du commentaire # $X.XX/unit
    const priceMatch = pricingCode.match(/#[^$]*\$([\d.]+)\/([\w]+)/);
    if (priceMatch) {
      const [, extractedPrice, extractedUnit] = priceMatch;
      if (extractedPrice !== priceValue || extractedUnit !== priceUnit) {
        setPriceValue(extractedPrice);
        setPriceUnit(extractedUnit);
        setPricingSummary(`$${extractedPrice}/${extractedUnit}`);
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pricingCode]);

  // Le pricing dynamique n'est disponible que si la fonction a des arguments
  const canUseDynamicPricing = mainSignature !== null;

  const [busy, setBusy] = React.useState(false);

  // UI helpers
  const [simOpen, setSimOpen] = React.useState(false);
  const [ack, setAck] = React.useState(false);
  const [attempted, setAttempted] = React.useState(false);
  const [showMini, setShowMini] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState("");

  // ---------- Inferences ----------
  const inferRepoIdFromURL = React.useCallback(() => {
    try {
      const qs = new URLSearchParams(window.location.search);
      const fromQS = qs.get("repoId") ?? qs.get("rid") ?? qs.get("repo");
      if (fromQS) return fromQS;
      const parts = window.location.pathname.split("/").filter(Boolean);
      const tail = parts[parts.length - 1];
      if (tail && /^(?:\d+|[a-f0-9]{10,})$/i.test(tail)) return tail;
    } catch {}
    return null;
  }, []);

  const effectiveRepoId = repoId ?? initial.repoId ?? inferRepoIdFromURL();
  const effectiveEntrypoint = (entrypoint ?? initial.entrypoint) || "main.py";

  React.useEffect(() => {
    if (!open) return;

    // Essayer de charger un draft sauvegardé
    const draft = loadDraftFromStorage(effectiveRepoId);

    if (draft) {
      // Restaurer les données du draft
      setName(draft.name || initial.name || "");
      setDescription(draft.description || initial.description || "");
      setTagsCsv(draft.tagsCsv || initial.tagsCsv || "");
      setMarginPerSec(draft.marginPerSec || (Number.isFinite(initial.marginPerSec) ? String(initial.marginPerSec) : "0"));
      setFixedFee(draft.fixedFee || (Number.isFinite(initial.fixedFee) ? String(initial.fixedFee) : "0"));
      setPricingMode(draft.pricingMode || "fixed");
      setPricingCode(draft.pricingCode || "");
      setPricingSummary(draft.pricingSummary || "");
      setPricingDescription(draft.pricingDescription || "");
      const restoredPrice = draft.priceValue || "0.05";
      const restoredUnit = draft.priceUnit || "row";
      setPriceValue(restoredPrice);
      setPriceUnit(restoredUnit);
      // Mettre à jour les refs pour le remplacement
      lastPriceRef.current = restoredPrice;
      lastUnitRef.current = restoredUnit;
      setHasAiGenerated(!!draft.pricingCode);
      setDraftLoaded(true);

      // Vérifier si le code a substantiellement changé
      const currentFingerprint = getCodeFingerprint(code);
      if (draft.codeFingerprint && hasCodeChangedSubstantially(draft.codeFingerprint, currentFingerprint)) {
        setShowCodeChangeWarning(true);
      } else {
        setShowCodeChangeWarning(false);
      }
    } else {
      // Pas de draft, utiliser les valeurs par défaut
      setName(initial.name || "");
      setDescription(initial.description || "");
      setTagsCsv(initial.tagsCsv || "");
      setMarginPerSec(Number.isFinite(initial.marginPerSec) ? String(initial.marginPerSec) : "0");
      setFixedFee(Number.isFinite(initial.fixedFee) ? String(initial.fixedFee) : "0");
      setPricingMode("fixed");
      setPricingCode("");
      setPricingSummary("");
      setPricingDescription("");
      setPriceValue("0.05");
      setPriceUnit("row");
      // Mettre à jour les refs pour le remplacement
      lastPriceRef.current = "0.05";
      lastUnitRef.current = "row";
      setHasAiGenerated(false);
      setDraftLoaded(false);
      setShowCodeChangeWarning(false);
    }

    // Toujours réinitialiser ces états
    setShowExample(false);
    setAiGenerating(false);
    setAiError("");
    setAiRateLimited(false);
    setUserPricingPrompt("");
    setShowComments(false);
    setShowCustomizePricing(false);
    setShowExpandedDescription(false);
    setPricingScriptOpen(false);
    setBusy(false);
    setSimOpen(false);
    setAck(false);
    setAttempted(false);
    setShowMini(false);
    setErrorMsg("");
  }, [open, initial, effectiveRepoId, code]);

  // Sauvegarder automatiquement le draft quand les données changent
  React.useEffect(() => {
    if (!open || !effectiveRepoId) return;

    // Debounce la sauvegarde pour éviter trop d'écritures
    const timer = setTimeout(() => {
      saveDraftToStorage(effectiveRepoId, {
        name,
        description,
        tagsCsv,
        marginPerSec,
        fixedFee,
        pricingMode,
        pricingCode,
        pricingSummary,
        pricingDescription,
        priceValue,
        priceUnit,
        codeFingerprint: getCodeFingerprint(code),
      });
    }, 500);

    return () => clearTimeout(timer);
  }, [
    open, effectiveRepoId, name, description, tagsCsv,
    marginPerSec, fixedFee, pricingMode, pricingCode,
    pricingSummary, pricingDescription, priceValue, priceUnit, code
  ]);

  // Fonction pour générer le pricing avec l'AI
  const generatePricingWithAI = async () => {
    if (!code || !authJwt) {
      notify("Code required for AI generation", "error");
      return;
    }

    trackEvent("ai_pricing_generate_start");
    setAiGenerating(true);
    setAiError("");

    try {
      const res = await apiFetch("/functions/pricing/generate", {
        method: "POST",
        json: {
          code: code,
          function_name: name || "",
          function_description: description || "",
          user_pricing_prompt: userPricingPrompt || "",
        },
        jwt: authJwt,
      });

      if (res.success) {
        trackEvent("ai_pricing_generate_success");
        const summary = res.pricing_summary || "";
        setPricingSummary(summary);
        setPricingDescription(res.pricing_description || "");
        setPricingCode(res.pricing_code || "");
        setHasAiGenerated(true);
        setAiRateLimited(false);
        setUserPricingPrompt(""); // Réinitialiser le prompt pour permettre une nouvelle personnalisation

        // Parse le pricing summary pour extraire prix et unité (format: $X.XX/unit)
        const priceMatch = summary.match(/\$?([\d.]+)\s*\/\s*(\w+)/);
        if (priceMatch) {
          const extractedPrice = priceMatch[1];
          const extractedUnit = priceMatch[2];
          setPriceValue(extractedPrice);
          setPriceUnit(extractedUnit);
          // Mettre à jour les refs pour le prochain remplacement
          lastPriceRef.current = extractedPrice;
          lastUnitRef.current = extractedUnit;
        }

        // ⚠️ INTENTIONALLY REMOVED: Do NOT add a success notification here!
        // The notification was causing UX issues (modal closing, unwanted popups).
        // The UI updates (price fields) are sufficient feedback for the user.
        // If you're reading this and thinking of adding a notification back - DON'T.
      } else {
        // Vérifier si c'est un rate limit
        if (res.rate_limited) {
          trackEvent("ai_pricing_rate_limited");
          setAiRateLimited(true);
          setAiError("");
          // ⚠️ INTENTIONALLY NO NOTIFICATION: notifications were causing modal to close.
          // The UI state (aiRateLimited) is sufficient feedback. DO NOT add notify() here.
        } else {
          trackEvent("ai_pricing_generate_error", { error: res.error });
          setAiError(res.error || "Failed to generate pricing");
          // ⚠️ INTENTIONALLY NO NOTIFICATION: notifications were causing modal to close.
          // The aiError state is displayed in the UI. DO NOT add notify() here.
        }
      }
    } catch (err) {
      const msg = err?.message || "Failed to generate pricing";
      trackEvent("ai_pricing_generate_error", { error: msg });
      setAiError(msg);
      // ⚠️ INTENTIONALLY NO NOTIFICATION: notifications were causing modal to close.
      // The aiError state is displayed in the UI. DO NOT add notify() here.
    } finally {
      setAiGenerating(false);
    }
  };

  // Auto-launch Smart Pricing when modal opens and no pricing exists
  const hasAutoLaunchedRef = React.useRef(false);

  React.useEffect(() => {
    // Reset ref when modal closes
    if (!open) {
      hasAutoLaunchedRef.current = false;
      return;
    }

    // Only auto-launch once per modal open
    if (hasAutoLaunchedRef.current) return;

    // Wait for initial state to settle (draft loading)
    const timer = setTimeout(() => {
      // Don't auto-launch if:
      // - Already have pricing code (from draft)
      // - Can't use dynamic pricing (no function arguments)
      // - Already generating
      // - Rate limited
      // - No code to analyze
      if (
        pricingCode.trim() ||
        !canUseDynamicPricing ||
        aiGenerating ||
        aiRateLimited ||
        !code
      ) {
        return;
      }

      // Auto-switch to dynamic mode and generate
      hasAutoLaunchedRef.current = true;
      setPricingMode("dynamic");
      generatePricingWithAI();
    }, 300); // Small delay to let draft loading complete

    return () => clearTimeout(timer);
  }, [open, canUseDynamicPricing, pricingCode, aiGenerating, aiRateLimited, code]);

  // Auto-expand pricing script section when there's an error or validation fails
  React.useEffect(() => {
    if (attempted && pricingMode === "dynamic" && !pricingCode.trim()) {
      setPricingScriptOpen(true);
    }
  }, [attempted, pricingMode, pricingCode]);

  // Auto-expand when AI is generating
  React.useEffect(() => {
    if (aiGenerating) {
      setPricingScriptOpen(true);
    }
  }, [aiGenerating]);

  React.useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape" && !busy) {
        if (showMini) setShowMini(false);
        else onClose?.();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy, showMini, onClose]);

  const rawMargin = Number(marginPerSec);
  const rawFixed = Number(fixedFee);
  const hasNeg =
    (Number.isFinite(rawMargin) && rawMargin < 0) ||
    (Number.isFinite(rawFixed) && rawFixed < 0);

  const nMargin = Math.max(0, Number(marginPerSec) || 0);
  const nFixed = Math.max(0, Number(fixedFee) || 0);

  const fmt = (n) => (Math.round(n * 100) / 100).toFixed(2);

  // 30% platform fee on creator profit
  const breakdown = (seconds) => {
    const base = seconds * 1;
    const varProfit = seconds * nMargin;
    const fixProfit = nFixed;
    const grossProfit = varProfit + fixProfit;
    const platformFee = grossProfit * 0.30;
    const creatorNet = grossProfit - platformFee;
    const userPays = base + grossProfit;
    return { base, varProfit, fixProfit, grossProfit, platformFee, creatorNet, userPays };
  };

  const nameInvalid = !name.trim();
  const ackInvalid = !ack;
  const dynamicCodeInvalid = pricingMode === "dynamic" && !pricingCode.trim();

  const submit = async () => {
    setAttempted(true);
    setErrorMsg("");

    if (nameInvalid || ackInvalid || dynamicCodeInvalid) {
      setShowMini(true);
      return;
    }
    if (pricingMode === "fixed" && hasNeg) return;

    if (!authJwt) {
      setErrorMsg("You must be signed in to publish. Please log in first.");
      notify("Login required to publish.", "error");
      return;
    }
    if (!effectiveRepoId) {
      setErrorMsg("Missing project ID (repo_id).");
      notify("Missing repo_id.", "error");
      return;
    }

    setBusy(true);
    try {
      // Construire l'objet pricing selon le mode
      let pricingObj;
      if (pricingMode === "dynamic") {
        pricingObj = {
          pricing_mode: "dynamic",
          pricing_code: pricingCode.trim(),
          pricing_summary: pricingSummary.trim() || null,
          pricing_description: pricingDescription.trim() || null,
        };
      } else {
        pricingObj = {
          pricing_mode: "fixed",
          margin_per_sec: nMargin,
          fixed_fee: nFixed,
        };
      }

      const publish_meta = {
        name: name.trim(),
        visibility: "public",
        description: description.trim() || null,
        tags: tagsCsv.split(",").map(t => t.trim()).filter(Boolean),
        pricing: pricingObj,
      };

      const body = {
        repo_id: String(effectiveRepoId),
        entrypoint: effectiveEntrypoint,
        publish_meta,
      };

      const res = await apiFetch("/functions/publish", {
        method: "POST",
        json: body,
        jwt: authJwt,
      });

      // Track successful publish
      trackEvent("function_publish", {
        pricing_mode: pricingMode,
        has_tags: tagsCsv.trim().length > 0,
        function_id: res?.id || res?.function_id,
      });

      try { await onSubmit?.(res); } catch {}

      // Supprimer le draft après publication réussie
      clearDraftFromStorage(effectiveRepoId);

      try {
        const id = res?.id || res?.function?.id || res?.published?.id;
        const slug = res?.slug || res?.function?.slug || res?.published?.slug;
        const target = id || slug;
        if (target) window.location.assign(`/f/${encodeURIComponent(target)}`);
      } catch {}

      onClose?.();
      notify("Published successfully!", "success");
    } catch (err) {
      const detail = err?.data?.detail;
      let msg =
        (Array.isArray(detail) && detail.length)
          ? detail.map(d => d?.msg || d?.type || JSON.stringify(d)).join("; ")
          : (typeof detail === "string" ? detail : (err?.message || "Publish failed."));

      if (err?.status === 401) {
        msg = "Not authorized (401). Session expired.";
      }

      trackEvent("function_publish_error", { error: msg });
      setErrorMsg(msg);
      notify(msg, "error");
    } finally {
      setBusy(false);
    }
  };

  // Styles communs
  const inputBase = `
    w-full bg-white border rounded-xl py-3 px-4 text-base
    transition-all duration-200 outline-none
    focus:ring-2 focus:ring-black/5 focus:border-black
    placeholder:text-slate-300
  `;
  const invalidClass = "border-red-400 bg-red-50/50 text-red-900 focus:ring-red-200";
  const validClass = "border-slate-200 text-slate-900 hover:border-slate-300";

  // Simulator Row
  const Row = ({ seconds }) => {
    const b = breakdown(seconds);
    return (
      <div className="grid grid-cols-5 gap-4 text-xs py-3 border-b border-slate-100 last:border-0 hover:bg-slate-50 transition-colors">
        <div className="font-mono font-medium text-slate-500">{seconds}s</div>
        <div className="font-mono text-slate-400">{fmt(b.base)}</div>
        <div className="font-mono font-bold text-slate-700">{fmt(b.userPays)}</div>
        <div className="font-mono font-bold text-emerald-600">+{fmt(b.creatorNet)}</div>
        <div className="font-mono text-slate-400">{fmt(b.platformFee)}</div>
      </div>
    );
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6" role="dialog" aria-modal="true">

          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/60 transition-opacity"
            onClick={busy ? undefined : onClose}
          />

          {/* Modal Card */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            transition={{ type: "spring", duration: 0.5, bounce: 0.2 }}
            className="
              relative w-full max-w-5xl max-h-[90vh]
              bg-white rounded-[2rem] shadow-2xl overflow-hidden flex flex-col
              selection:bg-black selection:text-white
            "
          >
            {/* Header */}
            <div className="px-8 py-6 border-b border-slate-100 flex items-start justify-between bg-white shrink-0 z-20">
              <div>
                <h2 className="text-3xl md:text-4xl font-bold tracking-tighter text-black flex items-center gap-3">
                  <Sparkles className="w-6 h-6 md:w-8 md:h-8 text-black fill-black/5" />
                  Functorize it.
                </h2>
                <p className="mt-2 text-slate-500 font-medium">
                  Turn your code into a monetized product instantly.
                </p>
              </div>
              <button
                onClick={onClose}
                disabled={busy}
                className="p-2 rounded-full hover:bg-slate-100 text-slate-400 hover:text-black transition-colors"
              >
                <X size={24} />
              </button>
            </div>

            {/* Scrollable Body */}
            <div className="overflow-y-auto px-8 py-8 space-y-8 custom-scrollbar">

              {/* Error Alert */}
              {errorMsg && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }}
                  className="rounded-2xl bg-red-50 border border-red-100 p-4 flex items-start gap-3 text-sm text-red-600"
                >
                  <AlertCircle size={18} className="shrink-0 mt-0.5" />
                  <div>{errorMsg}</div>
                </motion.div>
              )}

              {/* Negative Price Alert */}
              {pricingMode === "fixed" && hasNeg && (
                <div className="rounded-2xl bg-red-50 border border-red-100 p-4 flex gap-3 text-sm text-red-700">
                  <AlertCircle size={18} />
                  <span>Prices cannot be negative.</span>
                </div>
              )}

              {/* Main Inputs */}
              <div className="grid md:grid-cols-2 gap-8">
                {/* Left Column: Info */}
                <div className="space-y-6">
                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                      Function Name
                    </label>
                    <div className="relative">
                      <input
                        className={`${inputBase} ${attempted && !name.trim() ? invalidClass : validClass} text-xl md:text-2xl font-bold tracking-tight py-4`}
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="e.g. PDF Page Counter"
                        disabled={busy}
                        autoFocus
                      />
                      <div className="absolute right-4 top-1/2 -translate-y-1/2 text-slate-300 pointer-events-none">
                        <Globe size={20} />
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                      Description
                    </label>
                    <RichTextEditor
                      value={description}
                      onChange={setDescription}
                      onExpand={() => setShowExpandedDescription(true)}
                      placeholder="Describe what your function does..."
                      disabled={busy}
                      minHeight="120px"
                      maxHeight="250px"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                      Tags
                    </label>
                    <div className="relative">
                      <input
                        className={`${inputBase} ${validClass} pl-10`}
                        value={tagsCsv}
                        onChange={(e) => setTagsCsv(e.target.value)}
                        placeholder="pdf, conversion, ai, utility"
                        disabled={busy}
                      />
                      <TagIcon size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                    </div>
                  </div>
                </div>

                {/* Right Column: Pricing */}
                <div className="space-y-4">
                  <div className="bg-slate-50 rounded-3xl p-6 border border-slate-100">
                    <div className="flex items-center gap-2 mb-4">
                      <div className="p-2 bg-white rounded-full border border-slate-200 shadow-sm text-black">
                        <DollarSign size={18} />
                      </div>
                      <h3 className="font-bold text-slate-900">Pricing Strategy</h3>
                    </div>

                    {/* Toggle Mode - Dynamic seulement si la fonction a des arguments */}
                    {canUseDynamicPricing ? (
                      <div className="flex gap-2 mb-5">
                        <button
                          type="button"
                          onClick={() => setPricingMode("dynamic")}
                          disabled={busy}
                          className={`flex-1 py-2.5 px-3 rounded-xl text-xs font-semibold transition-all flex items-center justify-center gap-1.5 ${
                            pricingMode === "dynamic"
                              ? "bg-black text-white shadow-lg"
                              : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
                          }`}
                        >
                          <Code2 size={14} />
                          Smart Pricing
                        </button>
                        <button
                          type="button"
                          onClick={() => setPricingMode("fixed")}
                          disabled={busy}
                          className={`flex-1 py-2.5 px-3 rounded-xl text-xs font-semibold transition-all flex items-center justify-center gap-1.5 ${
                            pricingMode === "fixed"
                              ? "bg-black text-white shadow-lg"
                              : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
                          }`}
                        >
                          <Calculator size={14} />
                          Fixed Price
                        </button>
                      </div>
                    ) : (
                      /* Pas d'arguments = pas de pricing dynamique */
                      <div className="mb-5">
                        <div className="bg-slate-100 rounded-xl py-2.5 px-3 text-xs font-medium text-slate-500 flex items-center justify-center gap-1.5">
                          <Calculator size={14} />
                          Fixed Price Only
                        </div>
                        <div className="text-[10px] text-slate-400 mt-1.5 text-center">
                          Smart pricing requires function arguments (e.g. <code className="bg-slate-100 px-1 rounded">file: UploadFile</code>)
                        </div>
                      </div>
                    )}

                    {pricingMode === "fixed" ? (
                      /* Fixed Pricing */
                      <div className="space-y-4">
                        <div>
                          <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                            Variable Margin ($/sec)
                          </label>
                          <input
                            type="number"
                            step="0.01"
                            className={`${inputBase} border-slate-200 font-mono text-right`}
                            value={marginPerSec}
                            onChange={(e) => setMarginPerSec(e.target.value)}
                            disabled={busy}
                          />
                        </div>
                        <div>
                          <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                            Fixed Fee ($/run)
                          </label>
                          <input
                            type="number"
                            step="0.01"
                            className={`${inputBase} border-slate-200 font-mono text-right`}
                            value={fixedFee}
                            onChange={(e) => setFixedFee(e.target.value)}
                            disabled={busy}
                          />
                        </div>
                        <div className="pt-3 border-t border-slate-200/60">
                          <div className="text-[10px] text-slate-400 leading-tight">
                            Simple pricing: fixed fee + time-based cost.
                          </div>
                        </div>
                      </div>
                    ) : (
                      /* Dynamic Pricing */
                      <div className="space-y-4">
                        {/* Loader noir avec logo Functory pendant la génération AI */}
                        {aiGenerating ? (
                          <motion.div
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            className="flex flex-col items-center justify-center py-10 bg-black rounded-2xl mx-2 my-2"
                          >
                            {/* Logo Functory qui tourne */}
                            <div className="relative w-14 h-14 mb-5">
                              <motion.img
                                src={LogoImg}
                                alt="Functory"
                                className="w-full h-full object-contain"
                                animate={{ rotate: 360 }}
                                transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                              />
                            </div>

                            {/* Texte animé */}
                            <motion.div
                              className="text-center"
                              initial={{ opacity: 0, y: 10 }}
                              animate={{ opacity: 1, y: 0 }}
                              transition={{ delay: 0.2 }}
                            >
                              <div className="text-sm font-semibold text-white mb-1">
                                Analyzing your code...
                              </div>
                              <motion.div
                                className="text-xs text-white/50"
                                animate={{ opacity: [0.4, 0.8, 0.4] }}
                                transition={{ duration: 2, repeat: Infinity }}
                              >
                                Generating optimal pricing strategy
                              </motion.div>
                            </motion.div>

                            {/* Barre de progression minimaliste */}
                            <div className="w-full max-w-[180px] mt-5 h-0.5 bg-white/10 rounded-full overflow-hidden">
                              <motion.div
                                className="h-full bg-white rounded-full"
                                initial={{ width: "0%" }}
                                animate={{ width: "100%" }}
                                transition={{ duration: 3, ease: "easeInOut" }}
                              />
                            </div>
                          </motion.div>
                        ) : !hasAiGenerated ? (
                          /* Info box - seulement si pas encore généré et pas en cours */
                          <>
                            <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 text-xs text-emerald-700">
                              <div className="flex items-start gap-2">
                                <HelpCircle size={14} className="shrink-0 mt-0.5" />
                                <div>
                                  <strong>Dynamic pricing</strong> lets you define a price based on inputs.
                                  <br />
                                  Click <strong>Generate with AI</strong> to auto-configure.
                                </div>
                              </div>
                            </div>

                            {/* Champ simple prix/unité quand pas généré */}
                            <div>
                              <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                                Price Format
                              </label>
                              <div className="flex items-center gap-2">
                                <div className="flex-1 flex items-center bg-white border border-slate-200 rounded-xl overflow-hidden">
                                  <span className="px-3 text-slate-500 font-mono">$</span>
                                  <input
                                    type="text"
                                    className="flex-1 py-3 px-1 font-mono text-sm font-bold focus:outline-none"
                                    value={priceValue}
                                    onChange={(e) => handlePriceChange(e.target.value)}
                                    placeholder="0.01"
                                    disabled={busy}
                                  />
                                  <span className="px-2 text-slate-400 font-mono">/</span>
                                  <select
                                    className="py-3 pr-3 font-mono text-sm font-bold text-slate-700 bg-transparent focus:outline-none cursor-pointer"
                                    value={priceUnit}
                                    onChange={(e) => handleUnitChange(e.target.value)}
                                    disabled={busy}
                                  >
                                    {pricingUnits.map((unit) => (
                                      <option key={unit} value={unit}>{unit}</option>
                                    ))}
                                  </select>
                                </div>
                              </div>
                              <div className="text-[10px] text-slate-400 mt-1">
                                Format: $X.XX/unit — e.g. $0.01/row
                              </div>
                            </div>
                          </>
                        ) : (
                          /* Champs complets après génération AI */
                          <>
                            {/* Prix simple éditable */}
                            <div>
                              <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                                Price Format
                              </label>
                              <div className="flex items-center gap-2">
                                <div className="flex-1 flex items-center bg-white border border-slate-200 rounded-xl overflow-hidden">
                                  <span className="px-3 text-slate-500 font-mono">$</span>
                                  <input
                                    type="text"
                                    className="flex-1 py-3 px-1 font-mono text-sm font-bold focus:outline-none"
                                    value={priceValue}
                                    onChange={(e) => handlePriceChange(e.target.value)}
                                    placeholder="0.01"
                                    disabled={busy}
                                  />
                                  <span className="px-2 text-slate-400 font-mono">/</span>
                                  <span className="py-3 pr-3 font-mono text-sm font-bold text-slate-700 bg-slate-50">
                                    {priceUnit}
                                  </span>
                                </div>
                              </div>
                            </div>

                            {/* Price Display */}
                            <div>
                              <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                                Price Display <span className="text-emerald-600 font-bold">(shown in cards)</span>
                              </label>
                              <input
                                className={`${inputBase} ${validClass} text-sm font-mono font-bold`}
                                value={pricingSummary}
                                onChange={(e) => setPricingSummary(e.target.value)}
                                placeholder="e.g. $0.01/row, $0.1/page"
                                disabled={busy}
                                maxLength={100}
                              />
                            </div>

                            {/* Pricing Details */}
                            <div>
                              <label className="text-xs font-medium text-slate-500 mb-1.5 block">
                                Pricing Details
                              </label>
                              <textarea
                                className={`${inputBase} ${validClass} text-sm min-h-[60px] resize-none`}
                                value={pricingDescription}
                                onChange={(e) => setPricingDescription(e.target.value)}
                                placeholder="Explanation of pricing calculation..."
                                disabled={busy}
                              />
                            </div>
                          </>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Dynamic Pricing Code Editor - Collapsible - In Right Column */}
                  {pricingMode === "dynamic" && (
                    <div className="border border-slate-200 rounded-2xl overflow-hidden">
                      {/* Collapsible Header */}
                      <button
                        type="button"
                        onClick={() => setPricingScriptOpen(!pricingScriptOpen)}
                        className="w-full bg-slate-50 px-4 py-3 flex items-center justify-between hover:bg-slate-100 transition-colors"
                      >
                        <div className="flex items-center gap-2">
                          <Code2 size={16} className="text-slate-500" />
                          <span className="text-sm font-semibold text-slate-700">Pricing Script</span>
                          {/* Show status badge when collapsed */}
                          {!pricingScriptOpen && pricingCode.trim() && (
                            <span className="ml-1 px-2 py-0.5 bg-emerald-100 text-emerald-700 text-[10px] font-semibold rounded-full">
                              Configured
                            </span>
                          )}
                          {!pricingScriptOpen && !pricingCode.trim() && (
                            <span className="ml-1 px-2 py-0.5 bg-amber-100 text-amber-700 text-[10px] font-semibold rounded-full">
                              Not configured
                            </span>
                          )}
                        </div>
                        <ChevronDown
                          size={18}
                          className={`text-slate-400 transition-transform duration-200 ${pricingScriptOpen ? "rotate-180" : ""}`}
                        />
                      </button>

                      {/* Collapsible Content */}
                      <AnimatePresence>
                        {pricingScriptOpen && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: "auto", opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            transition={{ duration: 0.2 }}
                            className="overflow-hidden border-t border-slate-200"
                          >
                            {/* Toolbar */}
                            <div className="bg-slate-50 px-3 py-2 border-b border-slate-200 flex items-center justify-end gap-2 flex-wrap">
                              {/* Bouton Generate with AI */}
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  generatePricingWithAI();
                                }}
                                disabled={busy || aiGenerating || !code || aiRateLimited}
                                title={aiRateLimited ? "Daily limit reached (5/day)" : ""}
                                className={`
                                  relative overflow-hidden px-2.5 py-1.5 rounded-lg text-xs font-semibold
                                  flex items-center gap-1.5 transition-all duration-300
                                  ${aiGenerating
                                    ? "bg-slate-200 text-slate-600 cursor-wait"
                                    : aiRateLimited
                                      ? "bg-slate-100 text-slate-400 cursor-not-allowed"
                                      : "bg-black text-white hover:bg-slate-800"
                                  }
                                  ${(!code || busy) ? "opacity-50 cursor-not-allowed" : ""}
                                  group
                                `}
                              >
                                {aiGenerating ? (
                                  <>
                                    <Loader2 size={12} className="animate-spin" />
                                    <span className="hidden sm:inline">Generating...</span>
                                  </>
                                ) : aiRateLimited ? (
                                  <>
                                    <AlertCircle size={12} />
                                    <span className="hidden sm:inline">Limit</span>
                                  </>
                                ) : (
                                  <>
                                    <Wand2 size={12} />
                                    <span className="hidden sm:inline">AI Generate</span>
                                  </>
                                )}
                              </button>
                              {/* Toggle commentaires */}
                              {hasAiGenerated && pricingCode.trim() && (
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setShowComments(!showComments);
                                  }}
                                  className={`text-xs flex items-center gap-1 px-2 py-1 rounded-lg border transition-all ${
                                    showComments
                                      ? "text-emerald-700 border-emerald-300 bg-emerald-50"
                                      : "text-slate-500 border-slate-200 bg-white hover:border-slate-300"
                                  }`}
                                  title={showComments ? "Hide comments" : "Show all code with comments"}
                                >
                                  <Eye size={12} />
                                  {showComments ? "Edit" : "View all"}
                                </button>
                              )}
                            </div>

                            {/* Afficher le rate limit si atteint */}
                            {aiRateLimited && (
                              <div className="bg-amber-50 border-b border-amber-200 px-3 py-2 text-xs text-amber-800">
                                <div className="flex items-start gap-2">
                                  <AlertCircle size={14} className="text-amber-600 flex-shrink-0 mt-0.5" />
                                  <div className="flex-1">
                                    <p className="font-semibold text-xs">Daily AI limit reached</p>
                                    <p className="text-[10px] text-amber-700 mt-0.5">
                                      Configure pricing manually or come back tomorrow.
                                    </p>
                                  </div>
                                  <button
                                    type="button"
                                    onClick={() => setAiRateLimited(false)}
                                    className="text-amber-500 hover:text-amber-700 p-0.5"
                                  >
                                    <X size={12} />
                                  </button>
                                </div>
                              </div>
                            )}

                            {/* Afficher l'erreur AI si présente */}
                            {aiError && !aiRateLimited && (
                              <div className="bg-red-50 border-b border-red-200 px-3 py-2 text-xs text-red-600 flex items-center gap-2">
                                <AlertCircle size={12} />
                                <span className="flex-1 truncate">AI Error: {aiError}</span>
                                <button
                                  type="button"
                                  onClick={() => setAiError("")}
                                  className="text-red-400 hover:text-red-600"
                                >
                                  <X size={12} />
                                </button>
                              </div>
                            )}

                            {/* Bouton pour personnaliser le pricing */}
                            {hasAiGenerated && !showCustomizePricing && !aiRateLimited && (
                              <button
                                type="button"
                                onClick={() => setShowCustomizePricing(true)}
                                className="w-full border-b border-slate-200 px-3 py-2 text-xs text-slate-500 hover:text-slate-700 hover:bg-slate-50 transition-colors flex items-center justify-center gap-1.5"
                              >
                                <RefreshCw size={12} />
                                Customize pricing
                              </button>
                            )}

                            {/* Formulaire de personnalisation du pricing */}
                            {hasAiGenerated && showCustomizePricing && (
                              <div className="bg-slate-50 border-b border-slate-200 px-3 py-2">
                                <div className="flex items-center justify-between mb-1.5">
                                  <label className="text-xs font-semibold text-slate-700 flex items-center gap-1">
                                    <Wand2 size={10} />
                                    Customize
                                  </label>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setShowCustomizePricing(false);
                                      setUserPricingPrompt("");
                                    }}
                                    className="text-slate-400 hover:text-slate-600 transition-colors"
                                  >
                                    <X size={12} />
                                  </button>
                                </div>
                                <div className="flex gap-2">
                                  <input
                                    type="text"
                                    value={userPricingPrompt}
                                    onChange={(e) => setUserPricingPrompt(e.target.value)}
                                    placeholder="Ex: $0.10 per page..."
                                    className="flex-1 px-2 py-1.5 text-xs border border-slate-300 rounded-lg bg-white focus:ring-1 focus:ring-slate-400 focus:border-slate-500 transition-all placeholder:text-slate-400"
                                    disabled={busy || aiGenerating}
                                  />
                                  <button
                                    type="button"
                                    onClick={() => {
                                      generatePricingWithAI();
                                      setShowCustomizePricing(false);
                                    }}
                                    disabled={busy || aiGenerating || !userPricingPrompt.trim()}
                                    className={`
                                      px-2 py-1.5 rounded-lg text-xs font-semibold
                                      flex items-center gap-1 transition-all whitespace-nowrap
                                      ${aiGenerating
                                        ? "bg-slate-200 text-slate-600 cursor-wait"
                                        : userPricingPrompt.trim()
                                          ? "bg-black text-white hover:bg-slate-800"
                                          : "bg-slate-200 text-slate-400 cursor-not-allowed"
                                      }
                                    `}
                                  >
                                    {aiGenerating ? (
                                      <Loader2 size={10} className="animate-spin" />
                                    ) : (
                                      <RefreshCw size={10} />
                                    )}
                                  </button>
                                </div>
                              </div>
                            )}

                            {/* Code Editor - Always visible */}
                            {hasAiGenerated && !showComments ? (
                              // Mode compact : code filtré en lecture seule
                              <pre
                                className={`w-full p-3 font-mono text-xs bg-slate-50 border-0 overflow-x-auto max-h-[150px] overflow-y-auto whitespace-pre-wrap ${
                                  attempted && !pricingCode.trim() ? "bg-red-50" : ""
                                }`}
                                onClick={() => setShowComments(true)}
                                title="Click to edit"
                                style={{ cursor: "pointer" }}
                              >
                                {displayedPricingCode || "# Click to edit..."}
                              </pre>
                            ) : (
                              // Mode complet : textarea éditable
                              <textarea
                                className={`w-full p-3 font-mono text-xs bg-white border-0 resize-none min-h-[100px] max-h-[200px] focus:ring-0 focus:outline-none ${
                                  attempted && !pricingCode.trim() ? "bg-red-50" : ""
                                }`}
                                value={pricingCode}
                                onChange={(e) => setPricingCode(e.target.value)}
                                placeholder="def calculate_price(...) -> float:&#10;    # Your pricing logic here&#10;    return 0.05"
                                disabled={busy}
                                spellCheck={false}
                              />
                            )}

                            {attempted && !pricingCode.trim() && (
                              <div className="px-3 py-2 bg-red-50 border-t border-red-200 text-xs text-red-600">
                                Pricing script required
                              </div>
                            )}
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>
                  )}

                  {/* Simulator Section (only for fixed pricing) - In Right Column */}
                  {pricingMode === "fixed" && (
                    <div className="border border-slate-200 rounded-2xl overflow-hidden transition-all duration-300">
                      <button
                        type="button"
                        onClick={() => setSimOpen(!simOpen)}
                        className="w-full flex items-center justify-between p-3 bg-slate-50 hover:bg-slate-100 transition-colors text-left"
                      >
                        <div className="flex items-center gap-2">
                          <Calculator size={14} className="text-slate-500" />
                          <span className="text-sm font-semibold text-slate-700">Earnings Simulator</span>
                        </div>
                        <div className={`transform transition-transform duration-200 ${simOpen ? "rotate-180" : ""}`}>
                          <span className="text-slate-400 text-xs">▼</span>
                        </div>
                      </button>

                      <AnimatePresence>
                        {simOpen && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: "auto", opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            className="overflow-hidden bg-white"
                          >
                            <div className="p-3 border-t border-slate-100">
                              <div className="grid grid-cols-5 gap-2 text-[9px] uppercase tracking-wider font-bold text-slate-400 mb-2">
                                <div>Time</div>
                                <div>Compute</div>
                                <div>User</div>
                                <div>Profit</div>
                                <div>Fee</div>
                              </div>
                              <Row seconds={1} />
                              <Row seconds={10} />
                              <Row seconds={60} />
                              <div className="mt-2 text-[9px] text-slate-400 italic text-center">
                                *Estimates. 30% fee on profit.
                              </div>
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>
                  )}
                </div>
              </div>

              {/* Warning si le code a changé substantiellement */}
              {showCodeChangeWarning && pricingMode === "dynamic" && draftLoaded && (
                <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-start gap-3">
                  <AlertCircle size={20} className="text-amber-500 flex-shrink-0 mt-0.5" />
                  <div className="flex-1">
                    <p className="text-sm font-semibold text-amber-800">
                      Your code has changed significantly
                    </p>
                    <p className="text-xs text-amber-700 mt-1">
                      The function signature or structure has changed since you last configured the pricing.
                      Would you like to regenerate the pricing to match your updated code?
                    </p>
                    <div className="flex gap-2 mt-3">
                      <button
                        type="button"
                        onClick={() => {
                          setShowCodeChangeWarning(false);
                          generatePricingWithAI();
                        }}
                        disabled={busy || aiGenerating}
                        className="px-3 py-1.5 bg-amber-600 text-white text-xs font-semibold rounded-lg hover:bg-amber-700 transition-colors"
                      >
                        Regenerate Pricing
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowCodeChangeWarning(false)}
                        className="px-3 py-1.5 bg-white text-amber-700 text-xs font-semibold rounded-lg border border-amber-300 hover:bg-amber-50 transition-colors"
                      >
                        Keep Current Pricing
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {/* Acknowledgement */}
              <div
                className={`
                  p-4 rounded-xl border transition-colors duration-300
                  ${attempted && !ack ? "border-red-200 bg-red-50" : "border-slate-100 bg-slate-50"}
                `}
              >
                <div className="flex items-start gap-3">
                  <div className="relative flex items-center">
                    <input
                      id="ack"
                      type="checkbox"
                      className="peer h-5 w-5 cursor-pointer appearance-none rounded-md border border-slate-300 bg-white checked:border-black checked:bg-black transition-all"
                      checked={ack}
                      onChange={(e) => setAck(e.target.checked)}
                      disabled={busy}
                    />
                    <CheckCircle2 className="pointer-events-none absolute left-0.5 top-0.5 h-4 w-4 text-white opacity-0 peer-checked:opacity-100" />
                  </div>
                  <div className="flex-1">
                    <label htmlFor="ack" className="block text-sm font-medium text-slate-700 cursor-pointer select-none">
                      I accept the <span className="text-black font-bold">Immutable Policy</span>
                    </label>
                    <p className="text-xs text-slate-500 mt-1">
                      Published functions cannot be deleted, only hidden. You can lower prices later, but never raise them.
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="p-6 md:px-8 border-t border-slate-100 bg-white flex items-center justify-end gap-4 shrink-0 z-20">
              <button
                onClick={onClose}
                disabled={busy}
                className="px-6 py-3.5 rounded-xl text-sm font-semibold text-slate-500 hover:bg-slate-50 hover:text-black transition-all"
              >
                Cancel
              </button>
              <button
                onClick={submit}
                disabled={busy || (pricingMode === "fixed" && hasNeg)}
                className={`
                  relative overflow-hidden group px-8 py-3.5 rounded-xl text-sm font-bold text-white shadow-lg
                  transition-all duration-300
                  ${busy || (pricingMode === "fixed" && hasNeg) ? "bg-slate-300 cursor-not-allowed" : "bg-black hover:bg-slate-900 hover:shadow-xl hover:-translate-y-0.5"}
                `}
              >
                <span className="relative z-10 flex items-center gap-2">
                  {busy ? (
                    <>
                      <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      Publishing...
                    </>
                  ) : (
                    <>Functorize it <Sparkles size={16} /></>
                  )}
                </span>
                {!busy && !(pricingMode === "fixed" && hasNeg) && (
                  <div className="absolute inset-0 -translate-x-full group-hover:animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-white/20 to-transparent z-0" />
                )}
              </button>
            </div>

          </motion.div>

          {/* Mini Warn Modal */}
          {showMini && (
            <MiniWarnModal
              nameInvalid={nameInvalid}
              ackInvalid={ackInvalid}
              dynamicCodeInvalid={dynamicCodeInvalid}
              onClose={() => setShowMini(false)}
            />
          )}

          {/* Expanded Description Modal */}
          <ExpandedRichTextEditor
            open={showExpandedDescription}
            onClose={() => setShowExpandedDescription(false)}
            value={description}
            onChange={setDescription}
            disabled={busy}
          />
        </div>
      )}
    </AnimatePresence>
  );
}

/** Mini modal pour les erreurs bloquantes */
function MiniWarnModal({ nameInvalid, ackInvalid, dynamicCodeInvalid, onClose }) {
  return (
    <div className="fixed inset-0 z-[150] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/20" onClick={onClose} />
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="relative w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl border border-slate-100"
      >
        <div className="flex items-center gap-3 mb-4">
          <div className="p-2 bg-red-100 rounded-full text-red-600">
            <AlertCircle size={20} />
          </div>
          <h4 className="font-bold text-slate-900">Wait a second!</h4>
        </div>

        <div className="space-y-3 mb-6">
          {nameInvalid && (
            <div className="flex items-center gap-2 text-sm text-slate-600">
              <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
              <span>Please enter a <strong className="text-black">Function Name</strong>.</span>
            </div>
          )}
          {dynamicCodeInvalid && (
            <div className="flex items-center gap-2 text-sm text-slate-600">
              <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
              <span>Please provide a <strong className="text-black">Pricing Script</strong>.</span>
            </div>
          )}
          {ackInvalid && (
            <div className="flex items-center gap-2 text-sm text-slate-600">
              <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
              <span>Accept the <strong className="text-black">Policy Checkbox</strong>.</span>
            </div>
          )}
        </div>

        <button
          onClick={onClose}
          className="w-full py-3 rounded-xl bg-slate-100 text-slate-900 font-bold hover:bg-slate-200 transition-colors"
        >
          Okay, got it
        </button>
      </motion.div>
    </div>
  );
}
