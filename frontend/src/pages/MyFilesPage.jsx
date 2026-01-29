// src/pages/MyFilesPage.jsx
import React, { useState, useEffect, useCallback, useRef } from "react";
import { Navigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  File,
  FileImage,
  FileText,
  FileVideo,
  FileAudio,
  FileArchive,
  FileCode,
  FileSpreadsheet,
  Folder,
  Download,
  Share2,
  Trash2,
  Eye,
  Copy,
  Check,
  HardDrive,
  Clock,
  Filter,
  Search,
  ChevronDown,
  X,
  ExternalLink,
  RefreshCw,
  MoreVertical,
  Grid3X3,
  List,
} from "lucide-react";
import * as XLSX from "xlsx";

import { useAuth, useApi, apiFetch, cls, fmtDate } from "@/app-ctx";
import { useSettings } from "@/settings";

// ============================================================================
// Helpers
// ============================================================================

const EASE_OUT = [0.16, 1, 0.3, 1];

function formatBytes(bytes, decimals = 2) {
  if (!bytes || bytes === 0) return "0 B";
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
}

function getFileIcon(contentType, size = 20) {
  if (!contentType) return <File size={size} />;
  if (contentType.startsWith("image/")) return <FileImage size={size} />;
  if (contentType.startsWith("video/")) return <FileVideo size={size} />;
  if (contentType.startsWith("audio/")) return <FileAudio size={size} />;
  if (contentType.startsWith("text/")) return <FileText size={size} />;
  if (contentType.includes("pdf")) return <FileText size={size} />;
  if (contentType.includes("csv") || contentType.includes("excel") || contentType.includes("spreadsheet"))
    return <FileSpreadsheet size={size} />;
  if (contentType.includes("zip") || contentType.includes("tar") || contentType.includes("rar"))
    return <FileArchive size={size} />;
  if (contentType.includes("json") || contentType.includes("javascript") || contentType.includes("xml"))
    return <FileCode size={size} />;
  return <File size={size} />;
}

function isPreviewable(contentType) {
  if (!contentType) return false;
  return (
    contentType.startsWith("image/") ||
    contentType.startsWith("video/") ||
    contentType.startsWith("audio/") ||
    contentType.includes("pdf") ||
    contentType.startsWith("text/") ||
    contentType.includes("csv") ||
    contentType.includes("excel") ||
    contentType.includes("spreadsheet")
  );
}

function isSpreadsheet(contentType) {
  if (!contentType) return false;
  return (
    contentType.includes("csv") ||
    contentType.includes("excel") ||
    contentType.includes("spreadsheet") ||
    contentType === "application/vnd.ms-excel" ||
    contentType === "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
  );
}

function timeAgo(dateStr) {
  if (!dateStr) return "";
  const date = new Date(dateStr);
  const now = new Date();
  const seconds = Math.floor((now - date) / 1000);

  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
  return fmtDate(dateStr);
}

// ============================================================================
// Components
// ============================================================================

function StorageCard({ stats, loading }) {
  const usedPercent = stats?.total_size_mb ? Math.min((stats.total_size_mb / 1024) * 100, 100) : 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: EASE_OUT }}
      className="bg-white border border-neutral-200 rounded-2xl p-6 shadow-sm"
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-neutral-100 rounded-xl">
            <HardDrive size={20} className="text-neutral-700" />
          </div>
          <div>
            <h3 className="font-semibold text-neutral-900">Storage</h3>
            <p className="text-sm text-neutral-500">
              {loading ? "..." : `${stats?.total_files || 0} files`}
            </p>
          </div>
        </div>
        <div className="text-right">
          <p className="text-2xl font-bold text-neutral-900">
            {loading ? "..." : formatBytes(stats?.total_size_bytes || 0)}
          </p>
          <p className="text-xs text-neutral-400">of 1 GB</p>
        </div>
      </div>

      {/* Progress bar */}
      <div className="h-2 bg-neutral-100 rounded-full overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${usedPercent}%` }}
          transition={{ duration: 0.8, ease: EASE_OUT, delay: 0.2 }}
          className="h-full bg-neutral-900 rounded-full"
        />
      </div>

      {/* Breakdown */}
      {stats?.by_bucket && Object.keys(stats.by_bucket).length > 0 && (
        <div className="mt-4 pt-4 border-t border-neutral-100">
          <p className="text-xs font-medium text-neutral-400 uppercase tracking-wider mb-2">
            By Location
          </p>
          <div className="flex flex-wrap gap-2">
            {Object.entries(stats.by_bucket).map(([bucket, data]) => (
              <span
                key={bucket}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-neutral-50 border border-neutral-100 rounded-lg text-xs"
              >
                <Folder size={12} className="text-neutral-400" />
                <span className="font-medium text-neutral-700">{bucket}</span>
                <span className="text-neutral-400">{formatBytes(data.size_bytes)}</span>
              </span>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}

function FileCard({ file, onPreview, onShare, onDelete, onDownload, index }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    function handleClickOutside(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: EASE_OUT, delay: index * 0.05 }}
      className="group relative bg-white border border-neutral-200 rounded-xl p-4 hover:border-neutral-300 hover:shadow-md transition-all duration-300"
    >
      {/* File icon + info */}
      <div className="flex items-start gap-3">
        <div className="p-2.5 bg-neutral-50 rounded-xl text-neutral-600 group-hover:bg-neutral-100 transition-colors">
          {getFileIcon(file.content_type, 22)}
        </div>

        <div className="flex-1 min-w-0">
          <h4 className="font-medium text-neutral-900 truncate" title={file.filename}>
            {file.filename || "Unnamed file"}
          </h4>
          <div className="flex items-center gap-2 mt-1 text-xs text-neutral-500">
            <span>{formatBytes(file.size_bytes)}</span>
            <span className="w-1 h-1 rounded-full bg-neutral-300" />
            <span>{timeAgo(file.created_at)}</span>
          </div>
        </div>

        {/* Actions menu */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen(!menuOpen)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-600 hover:bg-neutral-100 transition-colors"
          >
            <MoreVertical size={16} />
          </button>

          <AnimatePresence>
            {menuOpen && (
              <motion.div
                initial={{ opacity: 0, scale: 0.95, y: -5 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.95, y: -5 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 top-full mt-1 z-50 bg-white border border-neutral-200 rounded-xl shadow-xl py-1.5 min-w-[140px]"
              >
                {isPreviewable(file.content_type) && (
                  <button
                    onClick={() => {
                      setMenuOpen(false);
                      onPreview(file);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors"
                  >
                    <Eye size={14} />
                    Preview
                  </button>
                )}
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onDownload(file);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors"
                >
                  <Download size={14} />
                  Download
                </button>
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onShare(file);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors"
                >
                  <Share2 size={14} />
                  Share Link
                </button>
                <div className="my-1 border-t border-neutral-100" />
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    onDelete(file);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors"
                >
                  <Trash2 size={14} />
                  Delete
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* Bottom info */}
      <div className="mt-3 pt-3 border-t border-neutral-100 flex items-center justify-between">
        <span className="text-xs px-2 py-0.5 bg-neutral-100 rounded-md text-neutral-500 font-mono">
          {file.bucket}
        </span>
        <span className="text-xs text-neutral-400 truncate max-w-[120px]" title={file.content_type}>
          {file.content_type?.split("/")[1] || "unknown"}
        </span>
      </div>
    </motion.div>
  );
}

function FileListRow({ file, onPreview, onShare, onDelete, onDownload, index }) {
  return (
    <motion.tr
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.3, ease: EASE_OUT, delay: index * 0.03 }}
      className="group hover:bg-neutral-50 transition-colors"
    >
      <td className="py-3 px-4">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-neutral-50 rounded-lg text-neutral-600 group-hover:bg-neutral-100">
            {getFileIcon(file.content_type, 18)}
          </div>
          <div className="min-w-0">
            <p className="font-medium text-neutral-900 truncate max-w-[200px]" title={file.filename}>
              {file.filename || "Unnamed"}
            </p>
            <p className="text-xs text-neutral-400 font-mono truncate max-w-[200px]">
              {file.content_type}
            </p>
          </div>
        </div>
      </td>
      <td className="py-3 px-4 text-sm text-neutral-600">{formatBytes(file.size_bytes)}</td>
      <td className="py-3 px-4 text-sm text-neutral-500">{timeAgo(file.created_at)}</td>
      <td className="py-3 px-4">
        <span className="text-xs px-2 py-0.5 bg-neutral-100 rounded text-neutral-600">{file.bucket}</span>
      </td>
      <td className="py-3 px-4">
        <div className="flex items-center gap-1">
          {isPreviewable(file.content_type) && (
            <button
              onClick={() => onPreview(file)}
              className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-700 hover:bg-neutral-100 transition-colors"
              title="Preview"
            >
              <Eye size={16} />
            </button>
          )}
          <button
            onClick={() => onDownload(file)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-700 hover:bg-neutral-100 transition-colors"
            title="Download"
          >
            <Download size={16} />
          </button>
          <button
            onClick={() => onShare(file)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-700 hover:bg-neutral-100 transition-colors"
            title="Share"
          >
            <Share2 size={16} />
          </button>
          <button
            onClick={() => onDelete(file)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-red-600 hover:bg-red-50 transition-colors"
            title="Delete"
          >
            <Trash2 size={16} />
          </button>
        </div>
      </td>
    </motion.tr>
  );
}

function ShareModal({ file, onClose, jwt }) {
  const [loading, setLoading] = useState(false);
  const [shareUrl, setShareUrl] = useState(null);
  const [copied, setCopied] = useState(false);
  const [minutes, setMinutes] = useState(60);

  const generateLink = async () => {
    setLoading(true);
    try {
      const res = await apiFetch(`/me/files/${file.id}/share?minutes=${minutes}`, {
        method: "POST",
        jwt,
      });
      setShareUrl(res.share_url);
    } catch (e) {
      console.error("Failed to generate share link:", e);
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = () => {
    if (shareUrl) {
      navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        transition={{ duration: 0.2, ease: EASE_OUT }}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl shadow-2xl w-full max-w-md overflow-hidden"
      >
        <div className="p-6 border-b border-neutral-100">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-semibold text-neutral-900">Share File</h3>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-600 hover:bg-neutral-100 transition-colors"
            >
              <X size={18} />
            </button>
          </div>
          <p className="mt-1 text-sm text-neutral-500 truncate">{file.filename}</p>
        </div>

        <div className="p-6 space-y-4">
          {!shareUrl ? (
            <>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-2">
                  Link expires in
                </label>
                <select
                  value={minutes}
                  onChange={(e) => setMinutes(Number(e.target.value))}
                  className="w-full px-3 py-2 border border-neutral-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-neutral-900 focus:border-transparent"
                >
                  <option value={15}>15 minutes</option>
                  <option value={60}>1 hour</option>
                  <option value={1440}>24 hours</option>
                  <option value={10080}>7 days</option>
                </select>
              </div>

              <button
                onClick={generateLink}
                disabled={loading}
                className="w-full py-3 px-4 bg-neutral-900 text-white rounded-xl font-medium hover:bg-neutral-800 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
              >
                {loading ? (
                  <RefreshCw size={18} className="animate-spin" />
                ) : (
                  <Share2 size={18} />
                )}
                Generate Share Link
              </button>
            </>
          ) : (
            <>
              <div>
                <label className="block text-sm font-medium text-neutral-700 mb-2">
                  Share URL
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    readOnly
                    value={shareUrl}
                    className="flex-1 px-3 py-2 border border-neutral-200 rounded-xl text-sm bg-neutral-50 font-mono"
                  />
                  <button
                    onClick={copyToClipboard}
                    className="px-4 py-2 border border-neutral-200 rounded-xl text-sm font-medium hover:bg-neutral-50 transition-colors flex items-center gap-2"
                  >
                    {copied ? <Check size={16} className="text-green-500" /> : <Copy size={16} />}
                  </button>
                </div>
              </div>

              <div className="flex gap-2">
                <button
                  onClick={() => setShareUrl(null)}
                  className="flex-1 py-2.5 px-4 border border-neutral-200 rounded-xl text-sm font-medium hover:bg-neutral-50 transition-colors"
                >
                  Generate New
                </button>
                <a
                  href={shareUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex-1 py-2.5 px-4 bg-neutral-900 text-white rounded-xl text-sm font-medium hover:bg-neutral-800 transition-colors flex items-center justify-center gap-2"
                >
                  <ExternalLink size={16} />
                  Open
                </a>
              </div>
            </>
          )}
        </div>
      </motion.div>
    </motion.div>
  );
}

// Spreadsheet table component
function SpreadsheetPreview({ data, sheetNames, activeSheet, onSheetChange }) {
  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-neutral-500">
        No data to display
      </div>
    );
  }

  const headers = data[0] || [];
  const rows = data.slice(1);

  return (
    <div className="w-full h-[60vh] flex flex-col">
      {/* Sheet tabs */}
      {sheetNames && sheetNames.length > 1 && (
        <div className="flex gap-1 mb-3 overflow-x-auto pb-1">
          {sheetNames.map((name) => (
            <button
              key={name}
              onClick={() => onSheetChange(name)}
              className={cls(
                "px-3 py-1.5 text-sm rounded-lg whitespace-nowrap transition-colors",
                activeSheet === name
                  ? "bg-neutral-900 text-white"
                  : "bg-neutral-100 text-neutral-600 hover:bg-neutral-200"
              )}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      {/* Table */}
      <div className="flex-1 overflow-auto border border-neutral-200 rounded-lg">
        <table className="w-full text-sm">
          <thead className="bg-neutral-100 sticky top-0">
            <tr>
              <th className="px-3 py-2 text-left text-xs font-semibold text-neutral-500 border-b border-r border-neutral-200 bg-neutral-50 w-12">
                #
              </th>
              {headers.map((header, i) => (
                <th
                  key={i}
                  className="px-3 py-2 text-left text-xs font-semibold text-neutral-700 border-b border-r border-neutral-200 whitespace-nowrap"
                >
                  {header || `Col ${i + 1}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex} className="hover:bg-neutral-50">
                <td className="px-3 py-1.5 text-xs text-neutral-400 border-b border-r border-neutral-100 bg-neutral-50">
                  {rowIndex + 1}
                </td>
                {headers.map((_, colIndex) => (
                  <td
                    key={colIndex}
                    className="px-3 py-1.5 text-neutral-700 border-b border-r border-neutral-100 whitespace-nowrap max-w-xs truncate"
                    title={row[colIndex] != null ? String(row[colIndex]) : ""}
                  >
                    {row[colIndex] != null ? String(row[colIndex]) : ""}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-2 text-xs text-neutral-400">
        {rows.length} rows × {headers.length} columns
      </div>
    </div>
  );
}

function PreviewModal({ file, onClose, jwt }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [textContent, setTextContent] = useState(null);
  const [spreadsheetData, setSpreadsheetData] = useState(null);
  const [sheetNames, setSheetNames] = useState([]);
  const [activeSheet, setActiveSheet] = useState("");
  const [workbook, setWorkbook] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    let objectUrl = null;

    const fetchContent = async () => {
      try {
        // Fetch the file content directly with JWT auth
        const API_BASE = import.meta.env.VITE_API_BASE || "";
        const response = await fetch(`${API_BASE}/me/files/${file.id}/content?disposition=inline`, {
          headers: {
            Authorization: `Bearer ${jwt}`,
          },
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const ct = file.content_type || "";

        // Handle spreadsheet files (CSV, Excel)
        if (isSpreadsheet(ct)) {
          const arrayBuffer = await response.arrayBuffer();
          const wb = XLSX.read(arrayBuffer, { type: "array" });

          if (!cancelled) {
            setWorkbook(wb);
            setSheetNames(wb.SheetNames);
            const firstSheet = wb.SheetNames[0];
            setActiveSheet(firstSheet);
            const data = XLSX.utils.sheet_to_json(wb.Sheets[firstSheet], { header: 1 });
            setSpreadsheetData(data);
          }
        }
        // For text files, read as text
        else if (ct.startsWith("text/") || ct.includes("json") || ct.includes("xml")) {
          const text = await response.text();
          if (!cancelled) {
            setTextContent(text);
          }
        } else {
          // For binary files (images, videos, etc.), create blob URL
          const blob = await response.blob();
          if (!cancelled) {
            objectUrl = URL.createObjectURL(blob);
            setBlobUrl(objectUrl);
          }
        }
      } catch (e) {
        console.error("Failed to load file content:", e);
        if (!cancelled) {
          setError(e.message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    fetchContent();

    return () => {
      cancelled = true;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [file.id, jwt, file.content_type]);

  // Handle sheet change for Excel files
  const handleSheetChange = (sheetName) => {
    if (workbook && workbook.Sheets[sheetName]) {
      setActiveSheet(sheetName);
      const data = XLSX.utils.sheet_to_json(workbook.Sheets[sheetName], { header: 1 });
      setSpreadsheetData(data);
    }
  };

  // Cleanup blob URL on unmount
  useEffect(() => {
    return () => {
      if (blobUrl) {
        URL.revokeObjectURL(blobUrl);
      }
    };
  }, [blobUrl]);

  const renderPreview = () => {
    if (loading) {
      return (
        <div className="flex items-center justify-center h-64">
          <RefreshCw size={24} className="animate-spin text-neutral-400" />
        </div>
      );
    }

    if (error) {
      return (
        <div className="flex items-center justify-center h-64 text-neutral-500">
          Failed to load preview: {error}
        </div>
      );
    }

    const ct = file.content_type || "";

    // Spreadsheet content (CSV, Excel)
    if (spreadsheetData !== null) {
      return (
        <SpreadsheetPreview
          data={spreadsheetData}
          sheetNames={sheetNames}
          activeSheet={activeSheet}
          onSheetChange={handleSheetChange}
        />
      );
    }

    // Text content
    if (textContent !== null) {
      return (
        <pre className="w-full h-[60vh] overflow-auto p-4 bg-neutral-50 rounded-lg border border-neutral-200 text-sm font-mono whitespace-pre-wrap">
          {textContent}
        </pre>
      );
    }

    if (!blobUrl) {
      return (
        <div className="flex items-center justify-center h-64 text-neutral-500">
          Failed to load preview
        </div>
      );
    }

    if (ct.startsWith("image/")) {
      return (
        <img
          src={blobUrl}
          alt={file.filename}
          className="max-w-full max-h-[60vh] object-contain mx-auto rounded-lg"
        />
      );
    }

    if (ct.startsWith("video/")) {
      return (
        <video controls className="max-w-full max-h-[60vh] mx-auto rounded-lg">
          <source src={blobUrl} type={ct} />
        </video>
      );
    }

    if (ct.startsWith("audio/")) {
      return (
        <audio controls className="w-full mt-8">
          <source src={blobUrl} type={ct} />
        </audio>
      );
    }

    if (ct.includes("pdf")) {
      return (
        <iframe
          src={blobUrl}
          className="w-full h-[60vh] rounded-lg border border-neutral-200"
          title={file.filename}
        />
      );
    }

    // Fallback for other binary types
    return (
      <div className="flex flex-col items-center justify-center h-64 text-neutral-500">
        <File size={48} className="mb-4 text-neutral-300" />
        <p>Preview not available for this file type</p>
        <p className="text-sm text-neutral-400 mt-1">{ct}</p>
      </div>
    );
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        transition={{ duration: 0.2, ease: EASE_OUT }}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl shadow-2xl w-full max-w-4xl max-h-[90vh] overflow-hidden"
      >
        <div className="p-4 border-b border-neutral-100 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-neutral-100 rounded-lg">
              {getFileIcon(file.content_type, 18)}
            </div>
            <div>
              <h3 className="font-medium text-neutral-900">{file.filename}</h3>
              <p className="text-xs text-neutral-500">{formatBytes(file.size_bytes)}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-neutral-400 hover:text-neutral-600 hover:bg-neutral-100 transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        <div className="p-6 overflow-auto">{renderPreview()}</div>
      </motion.div>
    </motion.div>
  );
}

function DeleteModal({ file, onClose, onConfirm, loading }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        transition={{ duration: 0.2, ease: EASE_OUT }}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl shadow-2xl w-full max-w-sm overflow-hidden"
      >
        <div className="p-6 text-center">
          <div className="w-12 h-12 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <Trash2 size={24} className="text-red-600" />
          </div>
          <h3 className="text-lg font-semibold text-neutral-900 mb-2">Delete File</h3>
          <p className="text-sm text-neutral-500 mb-6">
            Are you sure you want to delete <span className="font-medium">{file.filename}</span>?
            This action cannot be undone.
          </p>
          <div className="flex gap-3">
            <button
              onClick={onClose}
              className="flex-1 py-2.5 px-4 border border-neutral-200 rounded-xl text-sm font-medium hover:bg-neutral-50 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={onConfirm}
              disabled={loading}
              className="flex-1 py-2.5 px-4 bg-red-600 text-white rounded-xl text-sm font-medium hover:bg-red-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
            >
              {loading && <RefreshCw size={16} className="animate-spin" />}
              Delete
            </button>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}

// ============================================================================
// Main Page Component
// ============================================================================

export default function MyFilesPage() {
  const { me, jwt, meLoading } = useAuth();
  const { settings } = useSettings() || {};
  const isDev = !!settings?.["ui.is_developer"];

  const [files, setFiles] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [statsLoading, setStatsLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [limit] = useState(24);
  const [search, setSearch] = useState("");
  const [bucket, setBucket] = useState("");
  const [viewMode, setViewMode] = useState("grid");

  // Modals
  const [shareFile, setShareFile] = useState(null);
  const [previewFile, setPreviewFile] = useState(null);
  const [deleteFile, setDeleteFile] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  // Fetch files
  const fetchFiles = useCallback(async () => {
    if (!jwt) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({
        offset: String(offset),
        limit: String(limit),
      });
      if (bucket) params.set("bucket", bucket);

      const res = await apiFetch(`/me/files?${params.toString()}`, { jwt });
      setFiles(res.items || []);
      setTotal(res.total || 0);
    } catch (e) {
      console.error("Failed to fetch files:", e);
    } finally {
      setLoading(false);
    }
  }, [jwt, offset, limit, bucket]);

  // Fetch stats
  const fetchStats = useCallback(async () => {
    if (!jwt) return;
    setStatsLoading(true);
    try {
      const res = await apiFetch("/me/files/stats", { jwt });
      setStats(res);
    } catch (e) {
      console.error("Failed to fetch stats:", e);
    } finally {
      setStatsLoading(false);
    }
  }, [jwt]);

  useEffect(() => {
    fetchFiles();
    fetchStats();
  }, [fetchFiles, fetchStats]);

  // Handle delete
  const handleDelete = async () => {
    if (!deleteFile) return;
    setDeleteLoading(true);
    try {
      await apiFetch(`/me/files/${deleteFile.id}`, { method: "DELETE", jwt });
      setDeleteFile(null);
      fetchFiles();
      fetchStats();
    } catch (e) {
      console.error("Failed to delete file:", e);
    } finally {
      setDeleteLoading(false);
    }
  };

  // Handle download
  const handleDownload = async (file) => {
    try {
      const API_BASE = import.meta.env.VITE_API_BASE || "";
      const response = await fetch(`${API_BASE}/me/files/${file.id}/content?disposition=attachment`, {
        headers: {
          Authorization: `Bearer ${jwt}`,
        },
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      // Create a temporary link and click it to trigger download
      const a = document.createElement("a");
      a.href = url;
      a.download = file.filename || "download";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);

      // Cleanup
      URL.revokeObjectURL(url);
    } catch (e) {
      console.error("Failed to download file:", e);
    }
  };

  // Filter files by search
  const filteredFiles = files.filter((f) => {
    if (!search) return true;
    const s = search.toLowerCase();
    return (
      (f.filename || "").toLowerCase().includes(s) ||
      (f.content_type || "").toLowerCase().includes(s)
    );
  });

  // Auth check
  if (meLoading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <RefreshCw size={24} className="animate-spin text-neutral-400" />
      </div>
    );
  }

  if (!me) {
    return <Navigate to="/waitlist" replace />;
  }

  // Developer check
  if (!isDev) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* Header */}
      <div className="bg-white border-b border-neutral-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: EASE_OUT }}
          >
            <h1 className="text-3xl font-bold text-neutral-900 tracking-tight">My Files</h1>
            <p className="mt-2 text-neutral-500">
              Manage your uploaded files, create share links, and monitor storage usage.
            </p>
          </motion.div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        {/* Stats card */}
        <div className="mb-8">
          <StorageCard stats={stats} loading={statsLoading} />
        </div>

        {/* Filters & search */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: EASE_OUT, delay: 0.1 }}
          className="bg-white border border-neutral-200 rounded-xl p-4 mb-6 flex flex-col sm:flex-row items-stretch sm:items-center gap-3"
        >
          {/* Search */}
          <div className="relative flex-1">
            <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search files..."
              className="w-full pl-10 pr-4 py-2.5 border border-neutral-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-neutral-900 focus:border-transparent"
            />
          </div>

          {/* Bucket filter */}
          <div className="relative">
            <Filter size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
            <select
              value={bucket}
              onChange={(e) => {
                setBucket(e.target.value);
                setOffset(0);
              }}
              className="pl-9 pr-8 py-2.5 border border-neutral-200 rounded-xl text-sm appearance-none bg-white focus:outline-none focus:ring-2 focus:ring-neutral-900 focus:border-transparent cursor-pointer"
            >
              <option value="">All buckets</option>
              <option value="public">Public</option>
              <option value="private">Private</option>
              <option value="tmp">Temporary</option>
            </select>
            <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 pointer-events-none" />
          </div>

          {/* View toggle */}
          <div className="flex items-center border border-neutral-200 rounded-xl overflow-hidden">
            <button
              onClick={() => setViewMode("grid")}
              className={cls(
                "p-2.5 transition-colors",
                viewMode === "grid" ? "bg-neutral-900 text-white" : "text-neutral-400 hover:bg-neutral-50"
              )}
            >
              <Grid3X3 size={18} />
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={cls(
                "p-2.5 transition-colors",
                viewMode === "list" ? "bg-neutral-900 text-white" : "text-neutral-400 hover:bg-neutral-50"
              )}
            >
              <List size={18} />
            </button>
          </div>

          {/* Refresh */}
          <button
            onClick={() => {
              fetchFiles();
              fetchStats();
            }}
            className="p-2.5 border border-neutral-200 rounded-xl text-neutral-600 hover:bg-neutral-50 transition-colors"
          >
            <RefreshCw size={18} className={loading ? "animate-spin" : ""} />
          </button>
        </motion.div>

        {/* Files grid/list */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <RefreshCw size={24} className="animate-spin text-neutral-400" />
          </div>
        ) : filteredFiles.length === 0 ? (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-center py-20"
          >
            <div className="w-16 h-16 bg-neutral-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <File size={28} className="text-neutral-400" />
            </div>
            <h3 className="font-medium text-neutral-900 mb-1">No files found</h3>
            <p className="text-sm text-neutral-500">
              {search ? "Try adjusting your search" : "Files you upload will appear here"}
            </p>
          </motion.div>
        ) : viewMode === "grid" ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {filteredFiles.map((file, i) => (
              <FileCard
                key={file.id}
                file={file}
                index={i}
                onPreview={setPreviewFile}
                onShare={setShareFile}
                onDelete={setDeleteFile}
                onDownload={handleDownload}
              />
            ))}
          </div>
        ) : (
          <div className="bg-white border border-neutral-200 rounded-xl overflow-hidden">
            <table className="w-full">
              <thead className="bg-neutral-50 border-b border-neutral-200">
                <tr>
                  <th className="py-3 px-4 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">
                    File
                  </th>
                  <th className="py-3 px-4 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">
                    Size
                  </th>
                  <th className="py-3 px-4 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">
                    Created
                  </th>
                  <th className="py-3 px-4 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">
                    Bucket
                  </th>
                  <th className="py-3 px-4 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {filteredFiles.map((file, i) => (
                  <FileListRow
                    key={file.id}
                    file={file}
                    index={i}
                    onPreview={setPreviewFile}
                    onShare={setShareFile}
                    onDelete={setDeleteFile}
                    onDownload={handleDownload}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {total > limit && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.3 }}
            className="mt-6 flex items-center justify-between"
          >
            <p className="text-sm text-neutral-500">
              Showing {offset + 1}-{Math.min(offset + limit, total)} of {total} files
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => setOffset(Math.max(0, offset - limit))}
                disabled={offset === 0}
                className="px-4 py-2 border border-neutral-200 rounded-xl text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed hover:bg-neutral-50 transition-colors"
              >
                Previous
              </button>
              <button
                onClick={() => setOffset(offset + limit)}
                disabled={offset + limit >= total}
                className="px-4 py-2 border border-neutral-200 rounded-xl text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed hover:bg-neutral-50 transition-colors"
              >
                Next
              </button>
            </div>
          </motion.div>
        )}
      </div>

      {/* Modals */}
      <AnimatePresence>
        {shareFile && <ShareModal file={shareFile} onClose={() => setShareFile(null)} jwt={jwt} />}
        {previewFile && <PreviewModal file={previewFile} onClose={() => setPreviewFile(null)} jwt={jwt} />}
        {deleteFile && (
          <DeleteModal
            file={deleteFile}
            onClose={() => setDeleteFile(null)}
            onConfirm={handleDelete}
            loading={deleteLoading}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
