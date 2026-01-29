// src/pages/DetailFunction/SimpleShareCard.jsx
import React, { useState, useCallback } from "react";
import { cls } from "@/App";
import { motion } from "framer-motion";
import { Check, Copy, Share2, Link as LinkIcon } from "lucide-react";

/**
 * SimpleShareCard - Version simplifiee du partage
 * Affiche uniquement l'URL de partage avec bouton copier
 * Sans QR code ni reseaux sociaux pour garder l'interface epuree
 */

function useClipboard(timeout = 1500) {
  const [ok, setOk] = useState(false);
  const copy = useCallback(async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      setOk(true);
      setTimeout(() => setOk(false), timeout);
    } catch {
      setOk(false);
    }
  }, [timeout]);
  return { copied: ok, copy };
}

const BASE_ORIGIN = "https://functory.dev";

function isUUID(str) {
  if (!str || typeof str !== "string") return false;
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
    str.trim()
  );
}

export default function SimpleShareCard({
  slug,
  canonicalSlug = null,
  fnId = null,
}) {
  const { copied: linkCopied, copy: copyLink } = useClipboard();

  const shareId = fnId || (isUUID(slug) ? slug : null) || canonicalSlug || slug || "";
  const sharePath = `/f/${encodeURIComponent(shareId)}`;
  const shareAbsolute = `${BASE_ORIGIN}${sharePath}`;

  return (
    <div className="w-full">
      {/* Header */}
      <div className="flex items-center gap-2 mb-4 text-xs font-bold uppercase tracking-wider text-slate-400">
        <Share2 size={12} /> Share URL
      </div>

      {/* URL Input with Copy Button */}
      <div className="relative group">
        <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
          <LinkIcon size={16} />
        </div>
        <input
          readOnly
          value={shareAbsolute}
          className="w-full pl-10 pr-28 py-4 bg-slate-50 border border-slate-200 rounded-2xl text-sm font-medium text-slate-700 outline-none focus:ring-2 focus:ring-slate-200 focus:border-slate-300 transition-all truncate"
          onClick={(e) => e.target.select()}
        />
        <div className="absolute top-1.5 bottom-1.5 right-1.5">
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={() => copyLink(shareAbsolute)}
            className={cls(
              "h-full px-5 rounded-xl flex items-center gap-2 font-bold text-xs transition-all shadow-sm",
              linkCopied
                ? "bg-emerald-500 text-white shadow-emerald-200"
                : "bg-slate-900 text-white hover:bg-black shadow-slate-200"
            )}
          >
            {linkCopied ? <Check size={14} /> : <Copy size={14} />}
            {linkCopied ? "Copied!" : "Copy"}
          </motion.button>
        </div>
      </div>

      {/* Helper text */}
      <p className="mt-3 text-xs text-slate-400 text-center">
        Share this link to let others use this tool
      </p>
    </div>
  );
}
