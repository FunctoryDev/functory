// src/pages/ProfileDetail/AvatarModal.jsx
import React, { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { backendURL } from "@/lib/config";
import { X, Upload, ImagePlus, Trash2, ZoomIn, Check, Loader2 } from "lucide-react";

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

async function readFileAsDataURL(file) {
  return await new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(fr.result);
    fr.onerror = reject;
    fr.readAsDataURL(file);
  });
}

async function getImageSize(dataURL) {
  const img = await new Promise((resolve, reject) => {
    const i = new Image();
    i.onload = () => resolve(i);
    i.onerror = reject;
    i.src = dataURL;
  });
  return { width: img.naturalWidth || img.width, height: img.naturalHeight || img.height, img };
}

async function cropToBlob(dataURL, pixelCrop) {
  const { img } = await getImageSize(dataURL);
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(pixelCrop.width));
  canvas.height = Math.max(1, Math.round(pixelCrop.height));
  const ctx = canvas.getContext("2d");
  ctx.drawImage(
    img,
    pixelCrop.x, pixelCrop.y, pixelCrop.width, pixelCrop.height,
    0, 0, canvas.width, canvas.height
  );
  return await new Promise((resolve) => canvas.toBlob((b) => resolve(b), "image/png", 0.92));
}

export default function AvatarModal({
  open,
  initialHasAvatar = false,
  onClose,
  onUploaded,
  onRemoved,
  jwt,
  userId,
  push,
  initialFile = null,
}) {
  const fileInputRef = useRef(null);
  const [Cropper, setCropper] = useState(null);
  const [dataURL, setDataURL] = useState(null);
  const [crop, setCrop] = useState({ x: 0, y: 0 });
  const [zoom, setZoom] = useState(1);
  const [croppedPixels, setCroppedPixels] = useState(null);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  useEffect(() => {
    if (!open) {
      setDataURL(null);
      setCrop({ x: 0, y: 0 });
      setZoom(1);
      setCroppedPixels(null);
      setBusy(false);
      setDragOver(false);
      return;
    }
    (async () => {
      try {
        const mod = await import("react-easy-crop").catch(() => null);
        setCropper(() => (mod ? mod.default : null));
      } catch {
        setCropper(null);
      }
    })();
  }, [open]);

  useEffect(() => {
    if (open && initialFile) {
      onSelectFile(initialFile);
    }
  }, [open, initialFile]);

  const onSelectFile = async (file) => {
    if (!file) return;
    const ok = /^image\/(png|jpe?g|webp|avif)$/i.test(file.type);
    if (!ok) { push("Please select an image (png/jpg/webp/avif).", "error"); return; }
    const url = await readFileAsDataURL(file);
    setDataURL(url);
  };

  const onFileInputChange = async (e) => {
    const f = e.target.files?.[0];
    if (f) await onSelectFile(f);
    e.target.value = "";
  };

  const onDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragOver(false);
    const f = e.dataTransfer?.files?.[0];
    if (f) await onSelectFile(f);
  };

  async function uploadAvatarBlob(blob) {
    const res = await fetch(backendURL(`/profiles/upload/avatar?user_id=${encodeURIComponent(userId || "")}`), {
      method: "POST",
      headers: {
        "Authorization": jwt ? `Bearer ${jwt}` : "",
        "Content-Type": "image/png",
        "X-Filename": "avatar.png",
      },
      body: blob,
    });
    if (!res.ok) throw new Error((await res.text().catch(() => "")) || `HTTP ${res.status}`);
    const j = await res.json().catch(() => ({}));
    return j.file_id || j.id || j.fileId || null;
  }

  const saveAvatar = async () => {
    if (!dataURL) { push("Pick an image first.", "error"); return; }
    setBusy(true);
    try {
      let cropRect = croppedPixels;
      if (!Cropper || !croppedPixels) {
        const { width, height } = await getImageSize(dataURL);
        const side = Math.min(width, height);
        cropRect = {
          x: Math.floor((width - side) / 2),
          y: Math.floor((height - side) / 2),
          width: side,
          height: side,
        };
      }
      const blob = await cropToBlob(dataURL, cropRect);
      if (!blob) throw new Error("Crop failed.");
      const fileId = await uploadAvatarBlob(blob);
      if (!fileId) throw new Error("Upload did not return file_id.");
      await onUploaded?.(fileId);
      push("Profile photo updated.", "success");
      onClose?.();
    } catch (e) {
      push(`Avatar upload failed: ${e?.message || e}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const removeAvatar = async () => {
    try {
      setBusy(true);
      await onRemoved?.();
      push("Profile photo removed.", "success");
      onClose?.();
    } catch (e) {
      push(`Remove failed: ${e?.message || e}`, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-[200] flex items-center justify-center p-4"
        >
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={onClose}
          />

          {/* Modal */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            transition={{ duration: 0.3, ease: EASE_OUT_EXPO }}
            className="relative w-full max-w-lg bg-white rounded-3xl shadow-2xl overflow-hidden"
          >
            {/* Header */}
            <div className="px-6 py-5 flex items-center justify-between">
              <div>
                <h2 className="text-lg font-bold text-black">Update photo</h2>
                <p className="text-sm text-neutral-500 mt-0.5">Choose a new profile picture</p>
              </div>
              <motion.button
                whileHover={{ scale: 1.1, rotate: 90 }}
                whileTap={{ scale: 0.9 }}
                onClick={onClose}
                className="p-2 rounded-full bg-neutral-100 text-neutral-500 hover:bg-neutral-200 hover:text-neutral-700 transition-colors"
              >
                <X size={18} />
              </motion.button>
            </div>

            {/* Content */}
            <div className="px-6 pb-6 space-y-5">
              {/* Dropzone / Preview */}
              <motion.div
                onDrop={onDrop}
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={(e) => { e.preventDefault(); setDragOver(false); }}
                animate={dragOver ? { scale: 1.02 } : { scale: 1 }}
                className={`relative aspect-square rounded-2xl overflow-hidden transition-all ${
                  dragOver
                    ? "bg-neutral-100 ring-2 ring-black ring-offset-2"
                    : dataURL
                    ? "bg-neutral-900"
                    : "bg-neutral-50"
                }`}
              >
                <AnimatePresence mode="wait">
                  {!dataURL ? (
                    <motion.div
                      key="empty"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="absolute inset-0 flex flex-col items-center justify-center p-8 text-center"
                    >
                      <motion.div
                        animate={{ y: [0, -8, 0] }}
                        transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                        className="w-16 h-16 rounded-2xl bg-neutral-100 flex items-center justify-center mb-4"
                      >
                        <ImagePlus size={28} className="text-neutral-400" />
                      </motion.div>
                      <p className="text-sm font-medium text-neutral-700 mb-1">
                        Drag & drop an image
                      </p>
                      <p className="text-xs text-neutral-400 mb-4">
                        or click to browse
                      </p>
                      <motion.button
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => fileInputRef.current?.click()}
                        className="px-5 py-2.5 bg-black text-white text-sm font-semibold rounded-full"
                      >
                        Choose image
                      </motion.button>
                      <p className="text-[10px] text-neutral-400 mt-3 uppercase tracking-wider">
                        PNG, JPG, WEBP or AVIF
                      </p>
                    </motion.div>
                  ) : Cropper ? (
                    <motion.div
                      key="cropper"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="absolute inset-0"
                    >
                      <Cropper
                        image={dataURL}
                        crop={crop}
                        zoom={zoom}
                        aspect={1}
                        cropShape="round"
                        showGrid={false}
                        onCropChange={setCrop}
                        onZoomChange={setZoom}
                        onCropComplete={(_, areaPixels) => setCroppedPixels(areaPixels)}
                        style={{
                          containerStyle: { borderRadius: '1rem' },
                          cropAreaStyle: { border: '3px solid white' }
                        }}
                      />
                    </motion.div>
                  ) : (
                    <motion.img
                      key="preview"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      src={dataURL}
                      alt="preview"
                      className="w-full h-full object-contain"
                    />
                  )}
                </AnimatePresence>
              </motion.div>

              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                className="hidden"
                onChange={onFileInputChange}
              />

              {/* Zoom slider */}
              <AnimatePresence>
                {dataURL && Cropper && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: "auto" }}
                    exit={{ opacity: 0, height: 0 }}
                    className="overflow-hidden"
                  >
                    <div className="flex items-center gap-4 py-2">
                      <div className="p-2 bg-neutral-100 rounded-xl">
                        <ZoomIn size={16} className="text-neutral-500" />
                      </div>
                      <input
                        type="range"
                        min={1}
                        max={3}
                        step={0.01}
                        value={zoom}
                        onChange={(e) => setZoom(parseFloat(e.target.value))}
                        className="flex-1 h-2 bg-neutral-200 rounded-full appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4 [&::-webkit-slider-thumb]:bg-black [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:cursor-pointer [&::-webkit-slider-thumb]:shadow-md"
                      />
                      <span className="text-xs font-medium text-neutral-500 w-10 text-right">
                        {Math.round(zoom * 100)}%
                      </span>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Actions */}
              <div className="flex items-center justify-between pt-2">
                {initialHasAvatar ? (
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={removeAvatar}
                    disabled={busy}
                    className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-red-600 hover:bg-red-50 rounded-full transition-colors disabled:opacity-50"
                  >
                    <Trash2 size={16} />
                    Remove photo
                  </motion.button>
                ) : <div />}

                <div className="flex items-center gap-2">
                  {dataURL && (
                    <motion.button
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => fileInputRef.current?.click()}
                      className="px-4 py-2.5 bg-neutral-100 text-neutral-700 text-sm font-medium rounded-full hover:bg-neutral-200 transition-colors"
                    >
                      Change
                    </motion.button>
                  )}
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={saveAvatar}
                    disabled={busy || !dataURL}
                    className="flex items-center gap-2 px-5 py-2.5 bg-black text-white text-sm font-semibold rounded-full disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {busy ? (
                      <>
                        <Loader2 size={16} className="animate-spin" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <Check size={16} />
                        Save photo
                      </>
                    )}
                  </motion.button>
                </div>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
