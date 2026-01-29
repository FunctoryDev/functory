// src/pages/DetailFunction/ShareCard.jsx
// Optimized for Safari - CSS transitions only
import React, { useState, useEffect, useRef, useCallback } from "react";
import { cls } from "@/App";
import Logo from "@/assets/logo.png";
import { Download, Check, Copy, Share2, QrCode, Link as LinkIcon, X, Loader2 } from "lucide-react";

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

function loadImage(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function roundRect(ctx, x, y, w, h, r) {
  const radius = Math.max(0, Math.min(r, Math.min(w, h) / 2));
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
}

function useQrCode({ value, isOpen, logoSrc = Logo, cssSize }) {
  const canvasRef = useRef(null);
  const [isReady, setIsReady] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isOpen || !value || !cssSize) {
      setIsReady(false);
      return;
    }

    let cancelled = false;

    async function generate() {
      await new Promise((r) => setTimeout(r, 50));

      const canvas = canvasRef.current;
      if (!canvas) {
        if (!cancelled) setTimeout(generate, 100);
        return;
      }

      try {
        const [{ default: QRCode }, logoImg] = await Promise.all([
          import("qrcode"),
          loadImage(logoSrc),
        ]);

        if (cancelled) return;

        canvas.style.width = `${cssSize}px`;
        canvas.style.height = `${cssSize}px`;

        const dpr = Math.max(1, Math.floor(window.devicePixelRatio || 1));
        const px = cssSize * dpr;

        canvas.width = px;
        canvas.height = px;

        await QRCode.toCanvas(canvas, value, {
          errorCorrectionLevel: "H",
          margin: 1,
          width: px,
          color: { dark: "#0f172a", light: "#ffffff" },
        });

        if (logoImg) {
          const ctx = canvas.getContext("2d");
          const logoRatio = 0.20;
          const logoSize = Math.floor(px * logoRatio);
          const cw = logoSize + Math.floor(logoSize * 0.2);
          const ch = cw;
          const cx = Math.floor((px - cw) / 2);
          const cy = Math.floor((px - ch) / 2);

          ctx.save();
          ctx.fillStyle = "#ffffff";
          ctx.shadowColor = "rgba(15,23,42,0.1)";
          ctx.shadowBlur = Math.floor(px * 0.02);
          ctx.shadowOffsetY = Math.floor(px * 0.01);
          roundRect(ctx, cx, cy, cw, ch, Math.floor(cw * 0.25));
          ctx.fill();
          ctx.restore();

          const lx = Math.floor((px - logoSize) / 2);
          const ly = Math.floor((px - logoSize) / 2);
          ctx.drawImage(logoImg, lx, ly, logoSize, logoSize);
        }

        if (!cancelled) setIsReady(true);
      } catch (e) {
        if (!cancelled) {
          console.error("QR Error:", e);
          setError(e);
          setIsReady(false);
        }
      }
    }

    generate();
    return () => { cancelled = true; };
  }, [value, isOpen, logoSrc, cssSize]);

  const downloadPng = useCallback((fileName = "qr_code.png") => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const link = document.createElement("a");
    link.download = fileName;
    link.href = canvas.toDataURL("image/png");
    link.click();
  }, []);

  return { canvasRef, isReady, error, downloadPng };
}

const OFFICIAL_LOGOS = {
  Facebook: "https://www.facebook.com/images/fb_icon_325x325.png",
  X: "https://upload.wikimedia.org/wikipedia/commons/c/ce/X_logo_2023.svg",
  WhatsApp: "https://upload.wikimedia.org/wikipedia/commons/6/6b/WhatsApp.svg",
  LinkedIn: "https://upload.wikimedia.org/wikipedia/commons/8/81/LinkedIn_icon.svg",
  Telegram: "https://telegram.org/img/t_logo.svg",
  Reddit: "https://upload.wikimedia.org/wikipedia/commons/b/b4/Reddit_logo.svg",
};

function SocialLogoImg({ name }) {
  const src = OFFICIAL_LOGOS[name];
  if (!src) return <Share2 className="text-slate-400" size={18} />;
  return (
    <img
      src={src}
      alt={`${name} logo`}
      loading="lazy"
      referrerPolicy="no-referrer"
      className="h-5 w-5 object-contain shrink-0 transition-transform duration-200 group-hover:scale-110"
    />
  );
}

function fileSafeName(s) {
  return (s || "functory")
    .toString()
    .trim()
    .replace(/\s+/g, "_")
    .replace(/[^a-zA-Z0-9._-]/g, "")
    .slice(0, 50);
}

function buildShareLinks({ url, title }) {
  const enc = encodeURIComponent;
  const text = `${title} — ${url}`;
  return [
    { name: "X", href: `https://x.com/intent/post?url=${enc(url)}&text=${enc(title)}` },
    { name: "WhatsApp", href: `https://wa.me/?text=${enc(text)}` },
    { name: "LinkedIn", href: `https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}` },
    { name: "Facebook", href: `https://www.facebook.com/sharer/sharer.php?u=${enc(url)}` },
    { name: "Telegram", href: `https://t.me/share/url?url=${enc(url)}&text=${enc(title)}` },
    { name: "Reddit", href: `https://www.reddit.com/submit?url=${enc(url)}&title=${enc(title)}` },
  ];
}

export default function ShareCard({ shareAbsolute, shareId, functionName = null }) {
  const { copied: linkCopied, copy: copyLink } = useClipboard();
  const [showQr, setShowQr] = useState(false);

  const QR_CSS_SIZE = 170;

  const { canvasRef, isReady: qrReady, downloadPng } = useQrCode({
    value: shareAbsolute,
    isOpen: showQr,
    logoSrc: Logo,
    cssSize: QR_CSS_SIZE,
  });

  const fileBase = fileSafeName(functionName || shareId || "functory");
  const qrFileName = `${fileBase}_qr.png`;

  const socialLinks = React.useMemo(() => {
    const title = functionName || "Check this function on Functory";
    return buildShareLinks({ url: shareAbsolute, title });
  }, [shareAbsolute, functionName]);

  return (
    <div className="w-full flex flex-col gap-6">

      {/* 1. URL & SOCIALS */}
      <div className="bg-white rounded-[1.5rem] border border-slate-200 p-6 shadow-sm">

        <div className="flex items-center gap-2 mb-4 text-xs font-bold uppercase tracking-wider text-slate-400">
            <Share2 size={12} /> Share URL
        </div>

        {/* Input Link */}
        <div className="relative group mb-6">
            <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                <LinkIcon size={16} />
            </div>
            <input
                readOnly
                value={shareAbsolute}
                className="w-full pl-10 pr-32 py-4 bg-slate-50 border border-slate-200 rounded-2xl text-sm font-medium text-slate-700 outline-none focus:ring-2 focus:ring-slate-200 focus:border-slate-300 transition-all truncate"
                onClick={(e) => e.target.select()}
            />
            <div className="absolute top-1.5 bottom-1.5 right-1.5">
                <button
                    onClick={() => copyLink(shareAbsolute)}
                    className={cls(
                        "h-full px-5 rounded-xl flex items-center gap-2 font-bold text-xs transition-all shadow-sm active:scale-95",
                        linkCopied
                            ? "bg-slate-900 text-white shadow-slate-200"
                            : "bg-slate-900 text-white hover:bg-black shadow-slate-200"
                    )}
                >
                    {linkCopied ? <Check size={14} /> : <Copy size={14} />}
                    {linkCopied ? "Copied" : "Copy"}
                </button>
            </div>
        </div>

        {/* Actions Row */}
        <div className="flex items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-2">
                {socialLinks.map((s) => (
                    <a
                        key={s.name}
                        href={s.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="group flex items-center justify-center h-10 w-10 rounded-full bg-white border border-slate-200 text-slate-400 hover:border-slate-300 hover:shadow-md hover:bg-slate-50 transition-all duration-200 cursor-pointer hover:scale-105 hover:-translate-y-0.5"
                        title={`Share on ${s.name}`}
                    >
                        <SocialLogoImg name={s.name} />
                    </a>
                ))}
            </div>

            <div className="w-px h-8 bg-slate-100 mx-2 hidden sm:block"></div>

            <button
                onClick={() => setShowQr(!showQr)}
                className={cls(
                    "flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-bold border transition-all duration-200 whitespace-nowrap active:scale-95",
                    showQr
                        ? "bg-slate-100 border-slate-200 text-slate-900"
                        : "bg-slate-50 border-slate-200 text-slate-600 hover:bg-white hover:border-slate-300 hover:shadow-sm"
                )}
            >
                {showQr ? <X size={14} /> : <QrCode size={14} />}
                {showQr ? "Close" : "QR Code"}
            </button>
        </div>
      </div>

      {/* 2. QR CODE EXPANDABLE */}
      {showQr && (
          <div className="bg-slate-900 rounded-[1.5rem] p-6 sm:p-8 text-white flex flex-col-reverse sm:flex-row items-center justify-between gap-8 relative overflow-hidden">

              <div className="absolute top-0 right-0 w-64 h-64 bg-slate-800 rounded-full opacity-50 -translate-y-1/2 translate-x-1/2 pointer-events-none" />

              <div className="relative z-10 flex-1 text-center sm:text-left w-full sm:w-auto">
                  <div className="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-white/10 border border-white/5 mb-4 text-white">
                      <QrCode size={20} />
                  </div>
                  <h3 className="text-lg sm:text-xl font-bold mb-2">Mobile Access</h3>
                  <p className="text-slate-400 text-xs sm:text-sm leading-relaxed max-w-sm mx-auto sm:mx-0">
                      Scan this code with your phone camera to open this function instantly on mobile.
                  </p>

                  <div className="mt-6 flex justify-center sm:justify-start">
                       <button
                          type="button"
                          onClick={() => qrReady && downloadPng(qrFileName)}
                          disabled={!qrReady}
                          className={cls(
                              "inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-bold transition-all duration-200 border active:scale-95",
                              qrReady
                                  ? "bg-white text-slate-900 border-white hover:bg-slate-200 shadow-lg shadow-white/10"
                                  : "bg-white/10 text-white/50 border-white/10 cursor-not-allowed"
                          )}
                      >
                          {qrReady ? <Download size={14} /> : <Loader2 size={14} className="animate-spin" />}
                          {qrReady ? "Download QR Code" : "Generating..."}
                      </button>
                  </div>
              </div>

              <div className="relative z-10 shrink-0">
                   <div className="bg-white rounded-2xl shadow-2xl shadow-black/50 sm:rotate-2 sm:hover:rotate-0 transition-transform duration-300 overflow-hidden box-border">
                       <div style={{ width: QR_CSS_SIZE, height: QR_CSS_SIZE }}
                            className="flex items-center justify-center bg-slate-50 relative max-w-full max-h-full overflow-hidden">
                          <canvas
                              ref={canvasRef}
                              className={cls("block max-w-full max-h-full object-contain", !qrReady && "opacity-0")}
                          />
                          {!qrReady && (
                              <div className="absolute inset-0 flex items-center justify-center">
                                  <Loader2 className="animate-spin text-slate-300" size={24} />
                              </div>
                          )}
                      </div>
                  </div>
              </div>

          </div>
      )}
    </div>
  );
}
