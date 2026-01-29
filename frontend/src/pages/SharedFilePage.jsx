// src/pages/SharedFilePage.jsx
import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Download,
  FileText,
  Image,
  Film,
  Music,
  File,
  Clock,
  AlertCircle,
  CheckCircle2,
  ArrowRight,
  Zap,
  Globe,
  Box,
  Sparkles,
  RefreshCw,
} from "lucide-react";
import { cls } from "@/app-ctx";
import { API_BASE } from "@/lib/config";
import Logo from "../assets/logo.png";

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

// Format file size
function formatSize(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let size = bytes;
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024;
    i++;
  }
  return `${size.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

// Format relative time
function formatTimeRemaining(expiresAt) {
  if (!expiresAt) return null;
  const now = new Date();
  const exp = new Date(expiresAt);
  const diff = exp - now;

  if (diff <= 0) return "Expired";

  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);

  if (days > 0) return `${days}d ${hours % 24}h remaining`;
  if (hours > 0) return `${hours}h ${minutes % 60}m remaining`;
  return `${minutes}m remaining`;
}

// Get file icon based on content type
function FileIcon({ contentType, className }) {
  if (contentType?.startsWith("image/")) {
    return <Image className={className} />;
  }
  if (contentType?.startsWith("video/")) {
    return <Film className={className} />;
  }
  if (contentType?.startsWith("audio/")) {
    return <Music className={className} />;
  }
  if (contentType?.startsWith("text/") || contentType === "application/pdf") {
    return <FileText className={className} />;
  }
  return <File className={className} />;
}

// Grid background pattern
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
    <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
    <div
      className="absolute h-full w-full"
      style={{
        backgroundImage: `
          linear-gradient(to right, rgba(0,0,0,0.04) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(0,0,0,0.04) 1px, transparent 1px)
        `,
        backgroundSize: '40px 40px',
        maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
      }}
    />
    <motion.div
      animate={{
        y: [0, -30, 0],
        opacity: [0.3, 0.5, 0.3],
        scale: [1, 1.1, 1]
      }}
      transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-black/[0.03] to-transparent blur-3xl"
    />
    <motion.div
      animate={{
        y: [0, 20, 0],
        opacity: [0.2, 0.4, 0.2],
        scale: [1, 1.05, 1]
      }}
      transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
      className="absolute top-[20%] right-[5%] w-[150px] h-[150px] md:w-[300px] md:h-[300px] md:right-[10%] md:top-[30%] rounded-full bg-gradient-to-bl from-black/[0.03] to-transparent blur-3xl"
    />
  </div>
);

// Feature badge
const FeatureBadge = ({ icon: Icon, text }) => (
  <motion.div
    whileHover={{ scale: 1.05 }}
    className="flex items-center gap-2 text-xs font-medium text-neutral-500 uppercase tracking-widest"
  >
    <Icon size={14} className="text-black" />
    {text}
  </motion.div>
);

export default function SharedFilePage() {
  const { token } = useParams();
  const [fileInfo, setFileInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [downloaded, setDownloaded] = useState(false);

  useEffect(() => {
    async function fetchFileInfo() {
      try {
        const res = await fetch(`${API_BASE}/me/files/share/${token}/info`);
        if (!res.ok) {
          if (res.status === 410) {
            throw new Error("expired");
          }
          throw new Error("invalid");
        }
        const data = await res.json();
        setFileInfo(data);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }
    fetchFileInfo();
  }, [token]);

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const response = await fetch(`${API_BASE}/me/files/share/${token}/content?disposition=attachment`);
      if (!response.ok) throw new Error("Download failed");

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileInfo?.filename || "download";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setDownloaded(true);
    } catch (e) {
      console.error("Download failed:", e);
    } finally {
      setDownloading(false);
    }
  };

  // Preview URL for inline display
  const previewUrl = fileInfo?.preview?.can_preview
    ? `${API_BASE}/me/files/share/${token}/content?disposition=inline`
    : null;

  // Loading state
  if (loading) {
    return (
      <div className="min-h-screen bg-white flex items-center justify-center">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
        >
          <RefreshCw size={32} className="text-neutral-400" />
        </motion.div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="min-h-screen bg-white relative overflow-hidden">
        <GridPattern />
        <div className="max-w-2xl mx-auto px-5 py-20 flex flex-col items-center text-center relative z-10">
          <Link to="/" className="mb-12">
            <img src={Logo} alt="Functory" className="h-8" />
          </Link>

          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="w-20 h-20 rounded-full bg-red-50 flex items-center justify-center mb-6"
          >
            <AlertCircle size={40} className="text-red-500" />
          </motion.div>

          <h1 className="text-2xl md:text-3xl font-bold text-black mb-4">
            {error === "expired" ? "Link Expired" : "Invalid Link"}
          </h1>
          <p className="text-neutral-500 mb-8 max-w-md">
            {error === "expired"
              ? "This download link has expired. Please ask the sender for a new link."
              : "This download link is invalid or the file is no longer available."}
          </p>

          <Link to="/catalog">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="px-6 py-3 bg-black text-white rounded-xl font-medium flex items-center gap-2"
            >
              Explore Functory <ArrowRight size={18} />
            </motion.button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-white relative overflow-hidden">
      <GridPattern />

      <div className="max-w-4xl mx-auto px-5 py-12 md:py-20 relative z-10">
        {/* Header */}
        <div className="flex items-center justify-between mb-12">
          <Link to="/">
            <img src={Logo} alt="Functory" className="h-7 md:h-8" />
          </Link>
          <Link to="/catalog">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="text-sm font-medium text-neutral-600 hover:text-black transition-colors flex items-center gap-1"
            >
              Explore tools <ArrowRight size={14} />
            </motion.button>
          </Link>
        </div>

        {/* Main content */}
        <div className="grid md:grid-cols-2 gap-8 md:gap-12 items-start">
          {/* Left: File info & download */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
          >
            {/* File card */}
            <div className="bg-white rounded-3xl border border-neutral-200 p-6 md:p-8 shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)]">
              {/* File icon & type */}
              <div className="flex items-start justify-between mb-6">
                <div className="w-16 h-16 rounded-2xl bg-neutral-100 flex items-center justify-center">
                  <FileIcon contentType={fileInfo?.content_type} className="w-8 h-8 text-neutral-600" />
                </div>
                {fileInfo?.expires_at && (
                  <div className="flex items-center gap-1.5 text-xs text-neutral-500 bg-neutral-100 px-3 py-1.5 rounded-full">
                    <Clock size={12} />
                    {formatTimeRemaining(fileInfo.expires_at)}
                  </div>
                )}
              </div>

              {/* File name */}
              <h1 className="text-xl md:text-2xl font-bold text-black mb-2 break-all">
                {fileInfo?.filename}
              </h1>

              {/* File meta */}
              <div className="flex flex-wrap items-center gap-3 text-sm text-neutral-500 mb-8">
                <span>{formatSize(fileInfo?.size_bytes)}</span>
                <span className="w-1 h-1 rounded-full bg-neutral-300" />
                <span className="uppercase text-xs tracking-wider">
                  {fileInfo?.content_type?.split("/")[1] || "file"}
                </span>
              </div>

              {/* Download button */}
              <motion.button
                onClick={handleDownload}
                disabled={downloading}
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
                className={cls(
                  "w-full py-4 px-6 rounded-2xl font-semibold text-lg flex items-center justify-center gap-3 transition-all duration-300",
                  downloaded
                    ? "bg-green-500 text-white"
                    : "bg-black text-white shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] hover:shadow-[0_15px_50px_-10px_rgba(0,0,0,0.5)]"
                )}
              >
                {downloading ? (
                  <>
                    <RefreshCw size={20} className="animate-spin" />
                    Downloading...
                  </>
                ) : downloaded ? (
                  <>
                    <CheckCircle2 size={20} />
                    Downloaded!
                  </>
                ) : (
                  <>
                    <Download size={20} />
                    Download File
                  </>
                )}
              </motion.button>

              {downloaded && (
                <motion.button
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  onClick={() => {
                    setDownloaded(false);
                    handleDownload();
                  }}
                  className="w-full mt-3 py-2 text-sm text-neutral-500 hover:text-black transition-colors"
                >
                  Download again
                </motion.button>
              )}
            </div>

            {/* Security note */}
            <p className="text-xs text-neutral-400 text-center mt-4">
              This file was shared via Functory. Downloads are secure and encrypted.
            </p>
          </motion.div>

          {/* Right: Preview or Functory promo */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1, ease: EASE_OUT_EXPO }}
            className="space-y-6"
          >
            {/* Preview section */}
            {previewUrl && (
              <div className="bg-neutral-50 rounded-3xl border border-neutral-200 overflow-hidden">
                <div className="p-4 border-b border-neutral-200">
                  <span className="text-xs font-medium text-neutral-500 uppercase tracking-wider">
                    Preview
                  </span>
                </div>
                <div className="p-4 flex items-center justify-center min-h-[200px] max-h-[400px] overflow-hidden">
                  {fileInfo?.preview?.is_image && (
                    <img
                      src={previewUrl}
                      alt={fileInfo?.filename}
                      className="max-w-full max-h-[380px] rounded-lg object-contain"
                    />
                  )}
                  {fileInfo?.preview?.is_video && (
                    <video
                      src={previewUrl}
                      controls
                      className="max-w-full max-h-[380px] rounded-lg"
                    />
                  )}
                  {fileInfo?.preview?.is_audio && (
                    <audio src={previewUrl} controls className="w-full" />
                  )}
                  {fileInfo?.preview?.is_pdf && (
                    <iframe
                      src={previewUrl}
                      className="w-full h-[380px] rounded-lg"
                      title="PDF Preview"
                    />
                  )}
                </div>
              </div>
            )}

            {/* Functory promo */}
            <div className="bg-gradient-to-br from-neutral-900 to-black rounded-3xl p-6 md:p-8 text-white">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center">
                  <Box size={20} />
                </div>
                <span className="text-sm font-medium text-neutral-400">Powered by</span>
              </div>

              <h2 className="text-2xl md:text-3xl font-bold mb-3">
                Functory
              </h2>
              <p className="text-neutral-400 mb-6 leading-relaxed">
                The universal compute layer. Discover powerful ready-to-use tools,
                or build and monetize your own. No infrastructure needed.
              </p>

              <div className="flex flex-wrap gap-4 mb-6">
                <FeatureBadge icon={Zap} text="Instant" />
                <FeatureBadge icon={Globe} text="Global" />
                <FeatureBadge icon={Sparkles} text="AI-Ready" />
              </div>

              <Link to="/catalog">
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  className="w-full py-3 px-6 bg-white text-black rounded-xl font-semibold flex items-center justify-center gap-2"
                >
                  Explore Tools <ArrowRight size={18} />
                </motion.button>
              </Link>
            </div>

            {/* Quick features */}
            <div className="grid grid-cols-2 gap-3">
              <div className="bg-neutral-50 rounded-2xl p-4 border border-neutral-100">
                <FileText size={20} className="text-neutral-600 mb-2" />
                <p className="text-sm font-medium text-black">Clean files</p>
                <p className="text-xs text-neutral-500">Remove duplicates, fix data</p>
              </div>
              <div className="bg-neutral-50 rounded-2xl p-4 border border-neutral-100">
                <Sparkles size={20} className="text-neutral-600 mb-2" />
                <p className="text-sm font-medium text-black">AI tools</p>
                <p className="text-xs text-neutral-500">Generate, analyze, transform</p>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
