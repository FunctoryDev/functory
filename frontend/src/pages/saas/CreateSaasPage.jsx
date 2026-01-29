// src/pages/saas/CreateSaasPage.jsx
// Create a new SaaS product - modern monochrome design with fluid animations

import React, { useState, useCallback, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  Plus,
  Trash2,
  Sparkles,
  DollarSign,
  Zap,
  Check,
  X,
  ImagePlus,
  Loader2,
  AlertCircle,
  ChevronRight,
} from "lucide-react";

import { useAuth, apiFetch, useToast } from "@/app-ctx";
import { backendURL } from "@/lib/config";

// Animation constants - same as Home.jsx
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

const FADE_UP = {
  hidden: { opacity: 0, y: 30 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: EASE_OUT_EXPO },
  },
};

const FADE_IN = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { duration: 0.4, ease: EASE_OUT_EXPO },
  },
};

const STAGGER = {
  visible: {
    transition: {
      staggerChildren: 0.08,
    },
  },
};

const SCALE_UP = {
  hidden: { opacity: 0, scale: 0.95 },
  visible: {
    opacity: 1,
    scale: 1,
    transition: { duration: 0.4, ease: EASE_OUT_EXPO },
  },
};

// Steps
const STEPS = [
  { id: "functions", label: "Functions", icon: Zap },
  { id: "plans", label: "Pricing Plans", icon: DollarSign },
  { id: "details", label: "SaaS Details", icon: Sparkles },
];

// GridPattern background component
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 overflow-hidden">
    {/* Subtle grid */}
    <div
      className="absolute inset-0 opacity-[0.02]"
      style={{
        backgroundImage: `linear-gradient(to right, black 1px, transparent 1px),
                          linear-gradient(to bottom, black 1px, transparent 1px)`,
        backgroundSize: "60px 60px",
      }}
    />

    {/* Floating orbs */}
    <motion.div
      animate={{
        y: [0, -20, 0],
        opacity: [0.3, 0.5, 0.3],
      }}
      transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-[10%] right-[10%] w-[400px] h-[400px] rounded-full bg-gradient-to-br from-black/[0.02] to-transparent blur-3xl"
    />
    <motion.div
      animate={{
        y: [0, 15, 0],
        opacity: [0.2, 0.4, 0.2],
      }}
      transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
      className="absolute bottom-[20%] left-[5%] w-[300px] h-[300px] rounded-full bg-gradient-to-tr from-black/[0.02] to-transparent blur-3xl"
    />
  </div>
);

// File upload helper
async function uploadFile(file, jwt, assetKind = "saas_branding") {
  const sessionRes = await apiFetch("/files/sessions", {
    method: "POST",
    jwt,
    json: {
      filename: file.name,
      content_type: file.type,
      size_hint: file.size,
      asset_kind: assetKind,
      target_bucket: "public",
    },
  });

  const { session_id, file_id } = sessionRes;

  const signRes = await apiFetch(`/files/sessions/${session_id}/sign-part?part_number=1`, {
    method: "POST",
    jwt,
  });

  const uploadRes = await fetch(signRes.url, {
    method: "PUT",
    body: file,
    headers: { "Content-Type": file.type },
  });

  if (!uploadRes.ok) throw new Error("Upload failed");

  const etag = uploadRes.headers.get("ETag")?.replace(/"/g, "") || "";

  await apiFetch(`/files/sessions/${session_id}/complete`, {
    method: "POST",
    jwt,
    json: { parts: [{ PartNumber: 1, ETag: etag }] },
  });

  return file_id;
}

// FileUploadZone component with modern styling
function FileUploadZone({ label, value, onChange, accept = "image/*", jwt }) {
  const fileInputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [preview, setPreview] = useState(null);

  useEffect(() => {
    if (value && typeof value === "string" && value.startsWith("http")) {
      setPreview(value);
    }
  }, [value]);

  const handleFile = async (file) => {
    if (!file) return;

    const isImage = /^image\/(png|jpe?g|webp|gif|svg\+xml)$/i.test(file.type);
    if (!isImage) {
      alert("Please select an image file (png, jpg, webp, gif, svg)");
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => setPreview(e.target.result);
    reader.readAsDataURL(file);

    setUploading(true);
    try {
      const fileId = await uploadFile(file, jwt);
      const publicUrl = backendURL(`/files/${fileId}`);
      onChange({ file_id: fileId, url: publicUrl });
    } catch (err) {
      console.error("Upload failed:", err);
      setPreview(null);
      alert("Upload failed: " + err.message);
    } finally {
      setUploading(false);
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFile(file);
  };

  const onFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
    e.target.value = "";
  };

  const handleRemove = () => {
    setPreview(null);
    onChange(null);
  };

  return (
    <div className="space-y-2">
      <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wide">
        {label}
      </label>
      <motion.div
        onDrop={onDrop}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={(e) => { e.preventDefault(); setDragOver(false); }}
        whileHover={{ scale: 1.01 }}
        className={`relative border-2 border-dashed rounded-2xl transition-all duration-300 ${
          dragOver
            ? "border-black bg-neutral-50"
            : preview
            ? "border-neutral-200 bg-neutral-50"
            : "border-neutral-200 hover:border-neutral-300"
        }`}
      >
        {preview ? (
          <div className="relative p-3">
            <img
              src={preview}
              alt="Preview"
              className="w-full h-28 object-contain rounded-xl"
            />
            <motion.button
              whileHover={{ scale: 1.1 }}
              whileTap={{ scale: 0.9 }}
              onClick={handleRemove}
              className="absolute top-1 right-1 p-1.5 bg-black text-white rounded-full hover:bg-neutral-800 transition-colors"
            >
              <X size={12} />
            </motion.button>
          </div>
        ) : (
          <div
            onClick={() => fileInputRef.current?.click()}
            className="flex flex-col items-center justify-center py-8 px-4 cursor-pointer"
          >
            {uploading ? (
              <Loader2 size={24} className="text-black animate-spin" />
            ) : (
              <>
                <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center mb-3">
                  <ImagePlus size={18} className="text-neutral-400" />
                </div>
                <p className="text-sm text-neutral-600 font-medium">Drop an image or click</p>
                <p className="text-xs text-neutral-400 mt-1">PNG, JPG, WebP, SVG</p>
              </>
            )}
          </div>
        )}
        <input
          ref={fileInputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={onFileSelect}
        />
      </motion.div>
    </div>
  );
}

// Step indicator component
function StepIndicator({ steps, currentStep, onStepClick }) {
  return (
    <div className="flex items-center justify-center gap-2">
      {steps.map((step, index) => {
        const Icon = step.icon;
        const isActive = index === currentStep;
        const isCompleted = index < currentStep;

        return (
          <React.Fragment key={step.id}>
            <motion.button
              onClick={() => isCompleted && onStepClick(index)}
              whileHover={isCompleted ? { scale: 1.02 } : {}}
              whileTap={isCompleted ? { scale: 0.98 } : {}}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-xl transition-all duration-300 ${
                isActive
                  ? "bg-black text-white shadow-lg"
                  : isCompleted
                  ? "bg-neutral-100 text-black cursor-pointer hover:bg-neutral-200"
                  : "bg-neutral-50 text-neutral-300 cursor-not-allowed"
              }`}
            >
              {isCompleted ? (
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  className="w-4 h-4 rounded-full bg-black flex items-center justify-center"
                >
                  <Check className="w-2.5 h-2.5 text-white" />
                </motion.div>
              ) : (
                <Icon className="w-4 h-4" />
              )}
              <span className="text-sm font-medium">{step.label}</span>
            </motion.button>
            {index < steps.length - 1 && (
              <ChevronRight className={`w-4 h-4 ${isCompleted ? "text-black" : "text-neutral-200"}`} />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}

// Function card component
function FunctionCard({ func, selected, onToggle }) {
  return (
    <motion.label
      whileHover={{ scale: 1.01, y: -2 }}
      whileTap={{ scale: 0.99 }}
      className={`flex items-center gap-4 p-4 border-2 rounded-2xl cursor-pointer transition-all duration-300 w-full ${
        selected
          ? "border-black bg-neutral-50 shadow-sm"
          : "border-neutral-100 hover:border-neutral-200 bg-white"
      }`}
    >
      <div
        className={`w-5 h-5 flex-shrink-0 rounded-lg border-2 flex items-center justify-center transition-all duration-300 ${
          selected ? "border-black bg-black" : "border-neutral-300"
        }`}
      >
        <AnimatePresence>
          {selected && (
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0 }}
            >
              <Check className="w-3 h-3 text-white" />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <div className="flex-1 min-w-0">
        <div className="font-medium text-neutral-900 truncate">{func.name}</div>
        {func.description && (
          <div className="text-sm text-neutral-500 truncate mt-0.5">
            {func.description}
          </div>
        )}
      </div>
      <input
        type="checkbox"
        checked={selected}
        onChange={onToggle}
        className="sr-only"
      />
    </motion.label>
  );
}

// Plan card component - Compact horizontal layout with dopamine animations
function PlanCard({ plan, index, onUpdate, onRemove, canRemove, selectedFunctions, myFunctions, onUpdateLimit }) {
  const isFree = plan.price_monthly_cents === 0;

  return (
    <motion.div
      layout="position"
      layoutId={`plan-${index}-${plan.name}`}
      initial={{ opacity: 0, scale: 0.8, y: 20 }}
      animate={{
        opacity: 1,
        scale: 1,
        y: 0,
      }}
      exit={{
        opacity: 0,
        scale: 0.8,
        y: -20,
        transition: {
          duration: 0.25,
          ease: [0.4, 0, 1, 1]
        }
      }}
      transition={{
        type: "spring",
        stiffness: 500,
        damping: 30,
        mass: 0.8,
        layout: {
          type: "spring",
          stiffness: 400,
          damping: 30
        }
      }}
      whileHover={{
        y: -4,
        scale: 1.02,
        boxShadow: "0 20px 40px -15px rgba(0,0,0,0.15)",
        transition: { duration: 0.2 }
      }}
      className={`relative bg-white border-2 rounded-2xl overflow-hidden flex-shrink-0 w-[280px] cursor-default ${
        isFree ? "border-black shadow-lg" : "border-neutral-100"
      }`}
    >
      {/* Header */}
      <div className={`px-4 py-3 ${isFree ? "bg-black" : "bg-neutral-50"}`}>
        <div className="flex items-center justify-between">
          <input
            type="text"
            value={plan.name}
            onChange={(e) => onUpdate(index, "name", e.target.value)}
            className={`font-semibold bg-transparent border-none outline-none focus:ring-0 p-0 w-full max-w-[140px] ${
              isFree ? "text-white placeholder-white/50" : "text-black placeholder-neutral-400"
            }`}
            placeholder="Plan name"
          />
          {canRemove && (
            <motion.button
              whileHover={{ scale: 1.2, rotate: 10 }}
              whileTap={{ scale: 0.8, rotate: -10 }}
              onClick={() => onRemove(index)}
              className={`p-1.5 rounded-lg transition-colors ${
                isFree
                  ? "text-white/50 hover:text-white hover:bg-white/10"
                  : "text-neutral-300 hover:text-red-500 hover:bg-red-50"
              }`}
            >
              <Trash2 className="w-4 h-4" />
            </motion.button>
          )}
        </div>
      </div>

      {/* Price section */}
      <div className="px-4 py-4 border-b border-neutral-100">
        {isFree ? (
          <div className="text-center">
            <span className="text-3xl font-bold text-black">Free</span>
            <p className="text-xs text-neutral-400 mt-1">Default plan</p>
          </div>
        ) : (
          <div className="flex items-center justify-center gap-1">
            <span className="text-neutral-400 text-lg">$</span>
            <input
              type="text"
              inputMode="decimal"
              value={(plan.price_monthly_cents / 100).toFixed(2).replace(/\.00$/, '').replace(/(\.\d)0$/, '$1')}
              onChange={(e) => {
                const value = e.target.value.replace(',', '.');
                if (/^\d*\.?\d{0,2}$/.test(value) || value === '') {
                  const cents = Math.round(parseFloat(value || 0) * 100);
                  onUpdate(index, "price_monthly_cents", cents);
                }
              }}
              className="text-3xl font-bold text-black bg-transparent border-none outline-none focus:ring-0 p-0 w-24 text-center"
              placeholder="0"
            />
            <span className="text-neutral-400 text-sm self-end mb-1">/mo</span>
          </div>
        )}
      </div>

      {/* Usage limits */}
      <div className="px-4 py-3">
        <p className="text-xs font-medium text-neutral-400 uppercase tracking-wide mb-2">
          Monthly Limits
        </p>
        <div className="space-y-2">
          {selectedFunctions.map((funcId) => {
            const func = myFunctions.find((f) => f.id === funcId);
            const limit = plan.limits[funcId] ?? 100;

            return (
              <div
                key={funcId}
                className="flex items-center gap-2"
              >
                <span className="flex-1 text-xs text-neutral-600 truncate">
                  {func?.name || funcId}
                </span>
                <div className="w-16 py-1 text-xs font-medium rounded-lg bg-neutral-100 text-neutral-600">
                  <input
                    type="number"
                    min="1"
                    value={limit}
                    onChange={(e) => {
                      onUpdateLimit(index, funcId, Math.max(1, parseInt(e.target.value) || 1));
                    }}
                    className="w-full bg-transparent text-center outline-none"
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </motion.div>
  );
}

export default function CreateSaasPage() {
  const { jwt, me, meLoading } = useAuth();
  const { push } = useToast();
  const navigate = useNavigate();

  const [currentStep, setCurrentStep] = useState(0);
  const [isCreating, setIsCreating] = useState(false);
  const [showDescriptionTip, setShowDescriptionTip] = useState(false);
  const [hasShownDescriptionTip, setHasShownDescriptionTip] = useState(false);

  // Form state
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [selectedFunctions, setSelectedFunctions] = useState([]);
  const [branding, setBranding] = useState({
    primary_color: "#000000",
    secondary_color: "#6366f1",
    logo: null,
    hero_image: null,
  });
  const [plans, setPlans] = useState([
    {
      name: "Free",
      price_monthly_cents: 0,
      is_default: true,
      limits: {},
    },
    {
      name: "Pro",
      price_monthly_cents: 900,
      is_default: false,
      limits: {},
    },
    {
      name: "Business",
      price_monthly_cents: 2900,
      is_default: false,
      limits: {},
    },
  ]);

  // Fetch user's functions - using direct apiFetch like MyFunctionsPage
  const [myFunctions, setMyFunctions] = useState([]);
  const [functionsLoading, setFunctionsLoading] = useState(true);
  const [functionsError, setFunctionsError] = useState(null);

  useEffect(() => {
    const fetchFunctions = async () => {
      if (!me || !jwt) {
        setFunctionsLoading(false);
        return;
      }

      setFunctionsLoading(true);
      setFunctionsError(null);

      try {
        const data = await apiFetch("/me/functions", { jwt });
        setMyFunctions(data?.items || data || []);
      } catch (err) {
        console.error("Failed to fetch functions:", err);
        setFunctionsError(err?.message || "Failed to load functions");
        setMyFunctions([]);
      } finally {
        setFunctionsLoading(false);
      }
    };

    fetchFunctions();
  }, [me, jwt]);

  // Auto-set name when only one function is selected
  useEffect(() => {
    if (selectedFunctions.length === 1) {
      const func = myFunctions.find((f) => f.id === selectedFunctions[0]);
      if (func?.name) {
        setName(func.name);
      }
    }
  }, [selectedFunctions, myFunctions]);

  // Update limits when functions change
  useEffect(() => {
    if (selectedFunctions.length > 0) {
      setPlans((prev) =>
        prev.map((plan, index) => {
          // Default limits based on plan tier
          const getDefaultLimit = () => {
            if (plan.price_monthly_cents === 0) return 1; // Free: 1 call
            if (index === 1 || plan.name === "Pro") return 50; // Pro: 50 calls
            if (index === 2 || plan.name === "Business") return 200; // Business: 200 calls
            return 50 * (index + 1); // Other plans: scale with index
          };

          return {
            ...plan,
            limits: selectedFunctions.reduce((acc, fid) => {
              acc[fid] = plan.limits[fid] !== undefined ? plan.limits[fid] : getDefaultLimit();
              return acc;
            }, {}),
          };
        })
      );
    }
  }, [selectedFunctions]);

  const handleToggleFunction = useCallback((funcId) => {
    setSelectedFunctions((prev) =>
      prev.includes(funcId) ? prev.filter((id) => id !== funcId) : [...prev, funcId]
    );
  }, []);

  const handleAddPlan = useCallback(() => {
    const planNumber = plans.length + 1;
    const basePrice = planNumber === 2 ? 9 : planNumber === 3 ? 29 : planNumber * 10;
    setPlans((prev) => [
      ...prev,
      {
        name: planNumber === 2 ? "Pro" : planNumber === 3 ? "Business" : `Plan ${planNumber}`,
        price_monthly_cents: basePrice * 100,
        is_default: false,
        limits: selectedFunctions.reduce((acc, fid) => {
          acc[fid] = 100 * planNumber;
          return acc;
        }, {}),
      },
    ]);
  }, [selectedFunctions, plans.length]);

  const handleRemovePlan = useCallback((index) => {
    setPlans((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const handleUpdatePlan = useCallback((index, field, value) => {
    setPlans((prev) =>
      prev.map((plan, i) => (i === index ? { ...plan, [field]: value } : plan))
    );
  }, []);

  const handleUpdatePlanLimit = useCallback((planIndex, funcId, value) => {
    setPlans((prev) =>
      prev.map((plan, i) =>
        i === planIndex
          ? { ...plan, limits: { ...plan.limits, [funcId]: parseInt(value) || 0 } }
          : plan
      )
    );
  }, []);

  const handleCreate = useCallback(async () => {
    if (!name.trim()) {
      push("Please enter a name", "error");
      return;
    }
    if (!description.trim()) {
      push("Please provide a description - it will be used to generate your SaaS", "error");
      return;
    }
    if (selectedFunctions.length === 0) {
      push("Please select at least one function", "error");
      return;
    }

    setIsCreating(true);
    try {
      const brandingPayload = {
        primary_color: branding.primary_color,
        secondary_color: branding.secondary_color,
      };

      if (branding.logo?.file_id) {
        brandingPayload.logo_file_id = branding.logo.file_id;
        brandingPayload.logo_url = branding.logo.url;
      }
      if (branding.hero_image?.file_id) {
        brandingPayload.hero_image_file_id = branding.hero_image.file_id;
        brandingPayload.hero_image_url = branding.hero_image.url;
      }

      const payload = {
        name: name.trim(),
        description: description.trim(),
        function_ids: selectedFunctions,
        branding: brandingPayload,
        gemini_prompt: description.trim(),
        plans: plans.map((p) => ({
          name: p.name,
          price_monthly_cents: p.price_monthly_cents,
          is_default: p.is_default,
          limits: p.limits,
          features: [], // Empty features array
        })),
      };

      await apiFetch("/api/saas/create", {
        method: "POST",
        json: payload,
        jwt,
      });

      push("SaaS created successfully! Generating your template...", "success");
      navigate(`/my-saas`);
    } catch (err) {
      push(err.message || "Failed to create SaaS", "error");
    } finally {
      setIsCreating(false);
    }
  }, [name, description, selectedFunctions, branding, plans, jwt, push, navigate]);

  const canProceed = () => {
    switch (STEPS[currentStep].id) {
      case "functions":
        return selectedFunctions.length > 0;
      case "plans":
        return plans.length > 0;
      case "details":
        return name.trim().length > 0 && description.trim().length >= 50;
      default:
        return true;
    }
  };

  // Loading state
  if (meLoading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <Loader2 className="w-8 h-8 text-black" />
        </motion.div>
      </div>
    );
  }

  // Not logged in
  if (!me) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <motion.div
          initial="hidden"
          animate="visible"
          variants={FADE_UP}
        >
          <div className="text-center">
            <div className="w-16 h-16 rounded-2xl bg-neutral-100 flex items-center justify-center mx-auto mb-4">
              <AlertCircle className="w-8 h-8 text-neutral-400" />
            </div>
            <p className="text-neutral-600">Please log in to create a SaaS.</p>
          </div>
        </motion.div>
      </div>
    );
  }

  // Handle description tip notification
  const handleDescriptionChange = (e) => {
    const newValue = e.target.value;
    setDescription(newValue);

    // Show tip only once, when user starts typing for the first time
    if (newValue.length > 0 && !hasShownDescriptionTip) {
      setHasShownDescriptionTip(true);
      setShowDescriptionTip(true);

      // Auto-hide after 5 seconds
      setTimeout(() => {
        setShowDescriptionTip(false);
      }, 5000);
    }
  };

  return (
    <div className="min-h-screen bg-neutral-50 relative">
      <GridPattern />

      
      {/* Main content */}
      <div className="relative px-4 sm:px-6 lg:px-8 py-12">
        <motion.div
          initial="hidden"
          animate="visible"
          variants={STAGGER}
          layout
          className={`mx-auto transition-all duration-500 ease-out ${
            STEPS[currentStep].id === "plans" ? "max-w-6xl" : "max-w-4xl"
          }`}
        >
          {/* Header */}
          <motion.div variants={FADE_UP} className="text-center mb-8">
            <h1 className="text-3xl font-bold text-black tracking-tight">Create Your SaaS</h1>
            <p className="text-neutral-500 mt-2">
              Turn your functions into a monetizable product
            </p>
          </motion.div>

          {/* Step Indicator */}
          <motion.div variants={FADE_UP} className="mb-8">
            <StepIndicator
              steps={STEPS}
              currentStep={currentStep}
              onStepClick={setCurrentStep}
            />
          </motion.div>

          {/* Step Content */}
          <motion.div
            layout
            variants={FADE_UP}
            className="bg-white/80 backdrop-blur-sm border border-neutral-100 rounded-3xl p-8 shadow-xl"
          >
            <AnimatePresence mode="wait">
              {/* Step 1: Functions */}
              {STEPS[currentStep].id === "functions" && (
                <motion.div
                  key="functions"
                  initial="hidden"
                  animate="visible"
                  exit="hidden"
                  variants={FADE_IN}
                  className="space-y-6"
                >
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-10 h-10 rounded-xl bg-black flex items-center justify-center">
                      <Zap className="w-5 h-5 text-white" />
                    </div>
                    <div>
                      <h2 className="text-xl font-semibold text-black">Select Your Functions</h2>
                      <p className="text-sm text-neutral-500">
                        Choose which functions to include in this SaaS
                      </p>
                    </div>
                  </div>

                  {functionsLoading ? (
                    <div className="flex items-center justify-center py-12">
                      <Loader2 className="w-6 h-6 text-black animate-spin" />
                    </div>
                  ) : functionsError ? (
                    <motion.div
                      variants={SCALE_UP}
                      className="text-center py-12 bg-red-50 rounded-2xl border border-red-100"
                    >
                      <div className="w-12 h-12 rounded-xl bg-red-100 flex items-center justify-center mx-auto mb-4">
                        <AlertCircle className="w-6 h-6 text-red-500" />
                      </div>
                      <p className="text-red-600 font-medium">Failed to load functions</p>
                      <p className="text-red-400 text-sm mt-1">{functionsError}</p>
                    </motion.div>
                  ) : myFunctions.length === 0 ? (
                    <motion.div
                      variants={SCALE_UP}
                      className="text-center py-12 bg-neutral-50 rounded-2xl border border-neutral-100"
                    >
                      <div className="w-12 h-12 rounded-xl bg-neutral-100 flex items-center justify-center mx-auto mb-4">
                        <Zap className="w-6 h-6 text-neutral-400" />
                      </div>
                      <p className="text-neutral-600 font-medium">No functions yet</p>
                      <p className="text-neutral-400 text-sm mt-1">
                        <a href="/editor" className="text-black hover:underline">
                          Create a function first
                        </a>
                      </p>
                    </motion.div>
                  ) : (
                    <div className="flex flex-col gap-3 max-h-[400px] overflow-y-auto overflow-x-hidden p-4 border border-neutral-100 rounded-2xl bg-neutral-50/50">
                      {myFunctions.map((func, index) => (
                        <motion.div
                          key={func.id}
                          initial={{ opacity: 0, y: 20 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ duration: 0.3, delay: index * 0.05 }}
                        >
                          <FunctionCard
                            func={func}
                            selected={selectedFunctions.includes(func.id)}
                            onToggle={() => handleToggleFunction(func.id)}
                          />
                        </motion.div>
                      ))}
                    </div>
                  )}

                  {selectedFunctions.length > 0 && (
                    <motion.p
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className="text-sm text-neutral-500 mt-3"
                    >
                      {selectedFunctions.length} function{selectedFunctions.length > 1 ? "s" : ""} selected
                    </motion.p>
                  )}
                </motion.div>
              )}

              {/* Step 2: Pricing Plans */}
              {STEPS[currentStep].id === "plans" && (
                <motion.div
                  key="plans"
                  initial="hidden"
                  animate="visible"
                  exit="hidden"
                  variants={FADE_IN}
                  className="space-y-6"
                >
                  {/* Header */}
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-xl bg-black flex items-center justify-center">
                        <DollarSign className="w-5 h-5 text-white" />
                      </div>
                      <div>
                        <h2 className="text-xl font-semibold text-black">Pricing Plans</h2>
                        <p className="text-sm text-neutral-500">
                          {selectedFunctions.length} function{selectedFunctions.length > 1 ? "s" : ""} • {plans.length} plan{plans.length > 1 ? "s" : ""}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Plans grid - wrap on overflow */}
                  <motion.div
                    layout
                    className="flex flex-wrap gap-4 justify-center"
                  >
                    <AnimatePresence mode="popLayout">
                      {plans.map((plan, index) => (
                        <PlanCard
                          key={`plan-${plan.name}-${index}`}
                          plan={plan}
                          index={index}
                          onUpdate={handleUpdatePlan}
                          onRemove={handleRemovePlan}
                          canRemove={plans.length > 1}
                          selectedFunctions={selectedFunctions}
                          myFunctions={myFunctions}
                          onUpdateLimit={handleUpdatePlanLimit}
                        />
                      ))}
                    </AnimatePresence>

                    {/* Add plan button */}
                    <motion.button
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      whileHover={{
                        scale: 1.03,
                        borderColor: "rgba(0,0,0,0.3)",
                        backgroundColor: "rgba(0,0,0,0.02)",
                        transition: { duration: 0.2 }
                      }}
                      whileTap={{ scale: 0.97 }}
                      onClick={handleAddPlan}
                      className="flex-shrink-0 w-[280px] min-h-[200px] border-2 border-dashed border-neutral-200 rounded-2xl flex flex-col items-center justify-center gap-3 text-neutral-400 hover:text-neutral-600 transition-colors"
                    >
                      <motion.div
                        className="w-14 h-14 rounded-2xl bg-neutral-100 flex items-center justify-center"
                        whileHover={{
                          rotate: 90,
                          scale: 1.1,
                          backgroundColor: "rgb(0,0,0)",
                          color: "white",
                          transition: { type: "spring", stiffness: 400, damping: 15 }
                        }}
                      >
                        <Plus className="w-7 h-7" />
                      </motion.div>
                      <span className="font-medium">Add Plan</span>
                    </motion.button>
                  </motion.div>

                  {/* Tip */}
                  <div className="flex items-center gap-2 text-xs text-neutral-400 bg-neutral-50 rounded-xl px-4 py-3">
                    <Sparkles className="w-4 h-4 flex-shrink-0" />
                    <span>Tip: Start with a free plan, then add paid tiers. Click on prices to edit them directly.</span>
                  </div>
                </motion.div>
              )}

              {/* Step 3: Details */}
              {STEPS[currentStep].id === "details" && (
                <motion.div
                  key="details"
                  initial="hidden"
                  animate="visible"
                  exit="hidden"
                  variants={FADE_IN}
                  className="space-y-8"
                >

                  {/* Name */}
                  <motion.div variants={FADE_UP} className="max-w-lg">
                    <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wide mb-2">
                      SaaS Name
                    </label>
                    <input
                      type="text"
                      placeholder="My Awesome SaaS"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="w-full border border-neutral-200 rounded-xl px-4 py-3 text-base focus:outline-none focus:ring-2 focus:ring-black/10 focus:border-black transition-all"
                    />
                  </motion.div>

                  {/* Description (THE PROMPT) */}
                  <motion.div variants={FADE_UP} className="relative">
                    <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wide mb-2">
                      Description & Generation Instructions
                      <span className="text-red-500 ml-1">*</span>
                    </label>
                    <p className="text-xs text-neutral-400 mb-3">
                      Minimum 50 characters. This will generate your entire SaaS template.
                    </p>

                    {/* Floating tip notification - positioned next to textarea */}
                    <AnimatePresence>
                      {showDescriptionTip && (
                        <motion.div
                          initial={{ opacity: 0, x: 20, scale: 0.95 }}
                          animate={{ opacity: 1, x: 0, scale: 1 }}
                          exit={{ opacity: 0, x: 20, scale: 0.95 }}
                          transition={{
                            type: "spring",
                            stiffness: 400,
                            damping: 25,
                            mass: 0.8
                          }}
                          className="absolute -right-4 top-8 translate-x-full z-50 w-72 hidden xl:block"
                        >
                          <motion.div
                            className="relative bg-black text-white rounded-2xl p-4 shadow-2xl shadow-black/20"
                            animate={{
                              boxShadow: [
                                "0 25px 50px -12px rgba(0, 0, 0, 0.25)",
                                "0 30px 60px -15px rgba(0, 0, 0, 0.35)",
                                "0 25px 50px -12px rgba(0, 0, 0, 0.25)"
                              ]
                            }}
                            transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                          >
                            {/* Arrow pointing left */}
                            <div className="absolute left-0 top-6 -translate-x-full">
                              <div className="w-0 h-0 border-t-8 border-b-8 border-r-8 border-transparent border-r-black" />
                            </div>

                            {/* Gradient overlay */}
                            <div className="absolute inset-0 rounded-2xl bg-gradient-to-br from-white/[0.08] to-transparent pointer-events-none" />

                            {/* Close button */}
                            <motion.button
                              whileHover={{ scale: 1.1, rotate: 90 }}
                              whileTap={{ scale: 0.9 }}
                              onClick={() => setShowDescriptionTip(false)}
                              className="absolute top-2 right-2 p-1 rounded-lg bg-white/10 hover:bg-white/20 transition-colors"
                            >
                              <X className="w-3.5 h-3.5 text-white/70" />
                            </motion.button>

                            {/* Content */}
                            <div className="flex gap-3 pr-6">
                              <motion.div
                                className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center flex-shrink-0"
                                animate={{ scale: [1, 1.05, 1] }}
                                transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                              >
                                <Sparkles className="w-5 h-5 text-white" />
                              </motion.div>
                              <div>
                                <h3 className="font-semibold text-white text-sm">
                                  This generates everything
                                </h3>
                                <p className="text-xs text-white/70 mt-1 leading-relaxed">
                                  Be detailed! Describe design, layout, colors, features, UX.
                                </p>
                              </div>
                            </div>

                            {/* Progress bar */}
                            <motion.div
                              className="absolute bottom-0 left-0 h-0.5 bg-white/30 rounded-b-2xl"
                              initial={{ width: "100%" }}
                              animate={{ width: "0%" }}
                              transition={{ duration: 5, ease: "linear" }}
                            />
                          </motion.div>
                        </motion.div>
                      )}
                    </AnimatePresence>

                    <textarea
                      className="w-full border border-neutral-200 rounded-xl px-4 py-3 text-sm min-h-[200px] focus:outline-none focus:ring-2 focus:ring-black/10 focus:border-black transition-all resize-none"
                      placeholder={`Example:
Create a modern, professional SaaS landing page with:
- A stunning hero section with gradient background
- Clean, minimal design with lots of white space
- Animated function cards showing what each tool does
- A pricing section with plans displayed as cards
- A beautiful form to test the main function
- Smooth scroll animations and hover effects
- Mobile-responsive design
- Dark header with logo
- Footer with links

The design should feel premium and tech-forward.`}
                      value={description}
                      onChange={handleDescriptionChange}
                    />
                    <div className="flex justify-between items-center mt-2">
                      <div />
                      <span className={`text-xs ${description.length >= 50 ? "text-green-600" : "text-neutral-400"}`}>
                        {description.length}/50 characters minimum
                        {description.length >= 50 && <Check className="w-3 h-3 inline ml-1" />}
                      </span>
                    </div>
                  </motion.div>

                  {/* Branding Assets */}
                  <motion.div variants={FADE_UP} className="border-t border-neutral-100 pt-8">
                    <div className="flex items-center gap-3 mb-6">
                      <div className="w-10 h-10 rounded-xl bg-black flex items-center justify-center">
                        <Sparkles className="w-5 h-5 text-white" />
                      </div>
                      <div>
                        <h3 className="text-lg font-semibold text-black">Branding Assets</h3>
                        <p className="text-sm text-neutral-500">Optional customizations</p>
                      </div>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-8">
                      {/* Colors */}
                      <div className="space-y-5">
                        <div>
                          <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wide mb-2">
                            Primary Color
                          </label>
                          <div className="flex items-center gap-3">
                            <input
                              type="color"
                              value={branding.primary_color}
                              onChange={(e) =>
                                setBranding((prev) => ({ ...prev, primary_color: e.target.value }))
                              }
                              className="w-12 h-12 rounded-xl cursor-pointer border-2 border-neutral-200"
                            />
                            <input
                              type="text"
                              value={branding.primary_color}
                              onChange={(e) =>
                                setBranding((prev) => ({ ...prev, primary_color: e.target.value }))
                              }
                              className="flex-1 border border-neutral-200 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-black/10 focus:border-black transition-all"
                            />
                          </div>
                        </div>

                        <div>
                          <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wide mb-2">
                            Secondary Color
                          </label>
                          <div className="flex items-center gap-3">
                            <input
                              type="color"
                              value={branding.secondary_color}
                              onChange={(e) =>
                                setBranding((prev) => ({ ...prev, secondary_color: e.target.value }))
                              }
                              className="w-12 h-12 rounded-xl cursor-pointer border-2 border-neutral-200"
                            />
                            <input
                              type="text"
                              value={branding.secondary_color}
                              onChange={(e) =>
                                setBranding((prev) => ({ ...prev, secondary_color: e.target.value }))
                              }
                              className="flex-1 border border-neutral-200 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-black/10 focus:border-black transition-all"
                            />
                          </div>
                        </div>
                      </div>

                      {/* File uploads */}
                      <div className="space-y-5">
                        <FileUploadZone
                          label="Logo (optional)"
                          value={branding.logo}
                          onChange={(val) => setBranding((prev) => ({ ...prev, logo: val }))}
                          jwt={jwt}
                        />

                        <FileUploadZone
                          label="Hero Image (optional)"
                          value={branding.hero_image}
                          onChange={(val) => setBranding((prev) => ({ ...prev, hero_image: val }))}
                          jwt={jwt}
                        />
                      </div>
                    </div>
                  </motion.div>

                  {/* Summary */}
                  <motion.div
                    variants={SCALE_UP}
                    className="bg-neutral-50 border border-neutral-200 rounded-2xl p-6"
                  >
                    <h3 className="font-semibold text-black mb-3">Ready to generate?</h3>
                    <p className="text-sm text-neutral-600 mb-4">
                      Click "Create SaaS" to generate your AI-powered template. This may take up to a minute.
                    </p>
                    <div className="grid sm:grid-cols-2 gap-2">
                      {[
                        { label: "Name", value: name || "(not set)", check: name.trim() },
                        { label: "Functions", value: `${selectedFunctions.length} selected`, check: true },
                        { label: "Plans", value: `${plans.length} defined`, check: true },
                        { label: "Description", value: description.length >= 50 ? "Ready" : `${description.length}/50 chars`, check: description.length >= 50 },
                      ].map((item) => (
                        <div key={item.label} className="flex items-center gap-2 text-sm">
                          <div
                            className={`w-5 h-5 rounded-full flex items-center justify-center ${
                              item.check ? "bg-black" : "bg-neutral-200"
                            }`}
                          >
                            {item.check && <Check className="w-3 h-3 text-white" />}
                          </div>
                          <span className="text-neutral-600">
                            {item.label}: <span className="font-medium text-black">{item.value}</span>
                          </span>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>

          {/* Navigation */}
          <motion.div
            variants={FADE_UP}
            className="flex items-center justify-between mt-8"
          >
            <motion.button
              whileHover={{ scale: currentStep > 0 ? 1.02 : 1 }}
              whileTap={{ scale: currentStep > 0 ? 0.98 : 1 }}
              onClick={() => currentStep > 0 && setCurrentStep(currentStep - 1)}
              disabled={currentStep === 0}
              className={`flex items-center gap-2 px-5 py-3 rounded-xl font-medium transition-all ${
                currentStep === 0
                  ? "bg-neutral-100 text-neutral-300 cursor-not-allowed"
                  : "bg-neutral-100 text-black hover:bg-neutral-200"
              }`}
            >
              <ArrowLeft className="w-4 h-4" />
              Back
            </motion.button>

            {currentStep < STEPS.length - 1 ? (
              <motion.button
                whileHover={{ scale: canProceed() ? 1.02 : 1 }}
                whileTap={{ scale: canProceed() ? 0.98 : 1 }}
                onClick={() => canProceed() && setCurrentStep(currentStep + 1)}
                disabled={!canProceed()}
                className={`flex items-center gap-2 px-6 py-3 rounded-xl font-medium transition-all ${
                  canProceed()
                    ? "bg-black text-white hover:bg-neutral-800 shadow-lg"
                    : "bg-neutral-200 text-neutral-400 cursor-not-allowed"
                }`}
              >
                Next
                <ArrowRight className="w-4 h-4" />
              </motion.button>
            ) : (
              <motion.button
                whileHover={{ scale: canProceed() && !isCreating ? 1.02 : 1 }}
                whileTap={{ scale: canProceed() && !isCreating ? 0.98 : 1 }}
                onClick={handleCreate}
                disabled={isCreating || !canProceed()}
                className={`flex items-center gap-2 px-6 py-3 rounded-xl font-medium transition-all ${
                  canProceed() && !isCreating
                    ? "bg-black text-white hover:bg-neutral-800 shadow-lg"
                    : "bg-neutral-200 text-neutral-400 cursor-not-allowed"
                }`}
              >
                {isCreating ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Generating...
                  </>
                ) : (
                  <>
                    <Zap className="w-4 h-4" />
                    Create SaaS
                  </>
                )}
              </motion.button>
            )}
          </motion.div>
        </motion.div>
      </div>
    </div>
  );
}
