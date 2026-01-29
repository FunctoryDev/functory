import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { getProjectMeta, setProjectMeta } from "./projects/projectStore";
import ConfirmModal from "./ConfirmModal";
import { isKnownPythonPatch, latestPatchFor } from "./versions/pythonPatches";

// ---- UI Libraries for the "Epic Look" ----
import { motion, AnimatePresence } from "framer-motion";
import {
  Terminal, Box, Plus, Trash2,
  ChevronRight, ChevronDown, X,
  AlertCircle, AlertTriangle, CheckCircle2, Search,
  Package, ClipboardPaste, Loader2, FileText,
  Wand2, Sparkles, ArrowRight, RefreshCw, Zap, Check, Copy,
  Link, ExternalLink, Cpu
} from "lucide-react";

// ---- Pip Index URL Presets ----
const PIP_INDEX_PRESETS = [
  {
    id: "pytorch-cu121",
    name: "PyTorch CUDA 12.1",
    url: "https://download.pytorch.org/whl/cu121",
    description: "For torch, torchvision, torchaudio with CUDA 12.1",
    packages: ["torch", "torchvision", "torchaudio"]
  },
  {
    id: "pytorch-cu118",
    name: "PyTorch CUDA 11.8",
    url: "https://download.pytorch.org/whl/cu118",
    description: "For torch, torchvision, torchaudio with CUDA 11.8",
    packages: ["torch", "torchvision", "torchaudio"]
  },
  {
    id: "pytorch-cpu",
    name: "PyTorch CPU",
    url: "https://download.pytorch.org/whl/cpu",
    description: "For torch, torchvision, torchaudio CPU only",
    packages: ["torch", "torchvision", "torchaudio"]
  },
];

// ---- Python version helpers (GitHub CPython tags) ----
const VERSION_RE = /^\d+\.\d+\.\d+$/; // X.Y.Z
const PY_CACHE = new Map(); // "3.x.y" -> true|false|null
const MM_CACHE = new Map(); // "3.11" -> "3.11.9" (latest patch of series)

// ---- Semver-ish helpers ----
function parseNumVersion(v, pad = 3) {
  const parts = String(v || "")
    .split(".")
    .map((x) => parseInt(x, 10))
    .filter((n) => Number.isFinite(n));
  while (parts.length < pad) parts.push(0);
  return parts.slice(0, pad);
}
function cmpVersion(a, b) {
  const A = parseNumVersion(a);
  const B = parseNumVersion(b);
  for (let i = 0; i < Math.max(A.length, B.length); i++) {
    const x = A[i] ?? 0, y = B[i] ?? 0;
    if (x < y) return -1;
    if (x > y) return 1;
  }
  return 0;
}
function extractMajorMinor(v) {
  const m = /^(\d+)\.(\d+)\.\d+$/.exec(String(v || ""));
  return m ? `${m[1]}.${m[2]}` : null;
}

async function checkPythonPatchExists(v) {
  return isKnownPythonPatch(v); // true | false
}

/** Return latest patch in a major.minor series (e.g. "3.11" -> "3.11.9") */
async function fetchLatestPythonPatch(majorMinor) {
  return latestPatchFor(majorMinor); // string | null
}

// --- PyPI helpers ---
// ===== PyPI (hybride offline + réseau) =====
const PYPI_CACHE = new Map();
const PYPI_CACHE_LS_KEY = "ws_pypi_cache_v1";
const PYPI_CACHE_TTL_MS = 1000 * 60 * 60 * 24; // 24h

function _now() { return Date.now(); }
function _readLsCache() {
  try { const raw = localStorage.getItem(PYPI_CACHE_LS_KEY); return raw ? JSON.parse(raw) : {}; } catch { return {}; }
}
function _writeLsCache(obj) {
  try { localStorage.setItem(PYPI_CACHE_LS_KEY, JSON.stringify(obj)); } catch {}
}
let _pypiLsCache = null;
function _getLsCache() { if (!_pypiLsCache) _pypiLsCache = _readLsCache(); return _pypiLsCache; }

function _putCache(name, data) {
  const key = String(name || "").toLowerCase();
  const entry = { data, ts: _now() };
  PYPI_CACHE.set(key, entry);
  const store = _getLsCache(); store[key] = entry; _writeLsCache(store);
}
function _getCache(name) {
  const key = String(name || "").toLowerCase();
  const mem = PYPI_CACHE.get(key);
  const entry = mem || _getLsCache()[key];
  if (!entry) return null;
  if (_now() - entry.ts > PYPI_CACHE_TTL_MS) return null; // expiré
  return entry.data;
}
function _wrapOk(data)  { return { ok: true,  status: 200, json: async () => data }; }
function _wrapFail(st=0){ return { ok: false, status: st,  json: async () => null }; }

/** Offline d'abord : renvoie un "Response-like" (ok/json()) depuis le cache si dispo; sinon tente le réseau et met en cache. */
async function pypiResp(name) {
  // 1) cache mémoire / localStorage
  const cached = _getCache(name);
  if (cached) return _wrapOk(cached);

  // 2) réseau en secours
  const url = `https://pypi.org/pypi/${encodeURIComponent(name)}/json`;
  try {
    const resp = await fetch(url, { method: "GET" });
    if (resp.ok) {
      const data = await resp.json();
      _putCache(name, data);
      return _wrapOk(data); // renvoie une réponse basée sur les données déjà parsées
    }
    return _wrapFail(resp.status);
  } catch {
    return _wrapFail(0);
  }
}

/** Stable = uniquement chiffres et points (pas de rc/a/b/post/dev) */
function isStableVersion(ver) {
  return /^[0-9]+(\.[0-9]+)*$/.test(String(ver || ""));
}

// ===== APT package validation (for CLI deps) =====
const APT_CACHE = new Map();
const APT_CACHE_LS_KEY = "ws_apt_cache_v1";
const APT_CACHE_TTL_MS = 1000 * 60 * 60 * 24 * 7; // 7 days

// Common apt packages that are known to exist (fallback list)
const KNOWN_APT_PACKAGES = new Set([
  // Media/Graphics
  "ffmpeg", "imagemagick", "ghostscript", "poppler-utils", "libmagickwand-dev",
  "libvips", "libvips-tools", "graphviz", "inkscape", "gimp",
  // Audio
  "sox", "lame", "flac", "vorbis-tools", "opus-tools", "libsndfile1",
  // Video
  "libav-tools", "mencoder", "mplayer", "vlc", "x264", "x265",
  // PDF/Documents
  "pandoc", "texlive", "texlive-full", "texlive-latex-extra", "wkhtmltopdf",
  "libreoffice", "calibre", "pdftk", "qpdf",
  // Development
  "build-essential", "gcc", "g++", "make", "cmake", "autoconf", "automake",
  "pkg-config", "libtool", "bison", "flex", "gdb", "valgrind",
  // Libraries
  "libssl-dev", "libffi-dev", "libxml2-dev", "libxslt1-dev", "zlib1g-dev",
  "libbz2-dev", "libreadline-dev", "libsqlite3-dev", "libncurses5-dev",
  "libgdbm-dev", "liblzma-dev", "uuid-dev", "libcurl4-openssl-dev",
  // Network/Web
  "curl", "wget", "httpie", "aria2", "rsync", "openssh-client", "netcat",
  "nmap", "tcpdump", "iperf", "socat",
  // Utils
  "git", "vim", "nano", "emacs", "tmux", "screen", "htop", "tree", "jq",
  "zip", "unzip", "p7zip-full", "rar", "unrar", "gzip", "bzip2", "xz-utils",
  "file", "bc", "dc", "time", "parallel", "pv", "pigz",
  // Databases
  "sqlite3", "postgresql-client", "mysql-client", "redis-tools", "mongodb-clients",
  // OCR/ML
  "tesseract-ocr", "tesseract-ocr-fra", "tesseract-ocr-eng", "leptonica-progs",
  // Other
  "chromium-browser", "firefox", "xvfb", "ca-certificates", "gnupg", "locales",
]);

function _getAptLsCache() {
  try {
    const raw = localStorage.getItem(APT_CACHE_LS_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch { return {}; }
}
function _writeAptLsCache(obj) {
  try { localStorage.setItem(APT_CACHE_LS_KEY, JSON.stringify(obj)); } catch {}
}

function _putAptCache(name, exists) {
  const key = String(name || "").toLowerCase().trim();
  const entry = { exists, ts: _now() };
  APT_CACHE.set(key, entry);
  const store = _getAptLsCache();
  store[key] = entry;
  _writeAptLsCache(store);
}

function _getAptCache(name) {
  const key = String(name || "").toLowerCase().trim();
  const mem = APT_CACHE.get(key);
  const entry = mem || _getAptLsCache()[key];
  if (!entry) return null;
  if (_now() - entry.ts > APT_CACHE_TTL_MS) return null;
  return entry.exists;
}

/**
 * Check if an apt package exists.
 * Uses Ubuntu packages API with fallback to known packages list.
 * Returns: true (exists), false (not found), null (can't verify)
 */
async function checkAptPackageExists(name) {
  const pkg = String(name || "").toLowerCase().trim();
  if (!pkg) return false;

  // Check cache first
  const cached = _getAptCache(pkg);
  if (cached !== null) return cached;

  // Known packages (instant validation)
  if (KNOWN_APT_PACKAGES.has(pkg)) {
    _putAptCache(pkg, true);
    return true;
  }

  // Try Ubuntu packages API (search endpoint)
  // Using packages.ubuntu.com search which returns HTML, we check if package exists
  try {
    // Use a CORS proxy or direct API if available
    // Ubuntu's API is not CORS-friendly, so we use the search page
    const url = `https://packages.ubuntu.com/search?keywords=${encodeURIComponent(pkg)}&searchon=names&exact=1&suite=jammy&section=all`;

    const resp = await fetch(url, {
      method: "GET",
      mode: "cors",
    }).catch(() => null);

    if (resp && resp.ok) {
      const html = await resp.text();
      // Check if package was found (the page contains the package name in results)
      const found = html.includes(`Package ${pkg}`) ||
                    html.includes(`>${pkg}</a>`) ||
                    html.includes(`<h1>Package: ${pkg}`);
      _putAptCache(pkg, found);
      return found;
    }
  } catch {
    // Network error - can't verify
  }

  // Fallback: try Debian API
  try {
    const debUrl = `https://sources.debian.org/api/search/${encodeURIComponent(pkg)}/`;
    const resp = await fetch(debUrl, { method: "GET" }).catch(() => null);
    if (resp && resp.ok) {
      const data = await resp.json();
      const found = data?.results?.exact?.name === pkg ||
                    (Array.isArray(data?.results?.other) && data.results.other.some(r => r.name === pkg));
      _putAptCache(pkg, found);
      return found;
    }
  } catch {
    // Network error
  }

  // Can't verify - return null (unknown)
  return null;
}

/** Minimal evaluator for requires_python (supports ~=, >=, >, <=, <, ==, != with optional .*) */
function satisfiesRequiresPython(pyVersion, requires) {
  if (!requires) return true; // unspecified → assume compatible
  const py = parseNumVersion(pyVersion, 3);
  const lhsStr = `${py[0]}.${py[1]}.${py[2]}`;
  const clauses = String(requires).split(",").map((s) => s.trim()).filter(Boolean);

  for (const c of clauses) {
    let op = null, rhs = null;
    for (const cand of ["~=", ">=", "<=", "==", "!=", ">", "<"]) {
      if (c.startsWith(cand)) { op = cand; rhs = c.slice(cand.length).trim(); break; }
    }
    if (!op) continue;

    const wildcard = rhs.endsWith(".*");
    const rhsClean = wildcard ? rhs.slice(0, -2) : rhs;
    const cmp = cmpVersion(lhsStr, rhsClean);

    if (op === "==") {
      if (wildcard) { if (!lhsStr.startsWith(rhsClean + ".")) return false; }
      else if (cmp !== 0) return false;
    } else if (op === "!=") {
      if (wildcard) { if (lhsStr.startsWith(rhsClean + ".")) return false; }
      else if (cmp === 0) return false;
    } else if (op === ">=") { if (cmp < 0) return false;
    } else if (op === "<=") { if (cmp > 0) return false;
    } else if (op === ">")  { if (cmp <= 0) return false;
    } else if (op === "<")  { if (cmp >= 0) return false;
    } else if (op === "~=") {
      const base = parseNumVersion(rhsClean, 3);
      const lowerOk = cmpVersion(lhsStr, `${base[0]}.${base[1]}.${base[2]}`) >= 0;
      const upper = `${base[0]}.${base[1] + 1}.0`;
      const upperOk = cmpVersion(lhsStr, upper) < 0;
      if (!(lowerOk && upperOk)) return false;
    }
  }
  return true;
}

/** Latest STABLE version compatible with a given Python version */
async function latestStableCompatiblePackageVersion(pkgName, pyVersion) {
  try {
    const resp = await pypiResp(pkgName);
    if (!resp.ok) return null;
    const data = await resp.json();
    const releases = data?.releases || {};
    const versions = Object.keys(releases).filter(isStableVersion);
    if (!versions.length) return null;

    versions.sort((a, b) => cmpVersion(a, b)); // asc
    for (let i = versions.length - 1; i >= 0; i--) {
      const v = versions[i];
      const files = releases[v] || [];
      if (!files.length) return v; // no metadata → assume ok
      const ok = files.some((f) => satisfiesRequiresPython(pyVersion, f?.requires_python));
      if (ok) return v;
    }
    return null;
  } catch {
    return null;
  }
}

// ---- Package dependency compatibility checking ----

/** Parse a dependency specifier like "numpy>=1.0,<2.0" into { name, specifiers } */
function parseDependencySpec(depStr) {
  if (!depStr) return null;
  const str = String(depStr).trim();
  // Handle extras like "package[extra]>=1.0"
  const match = str.match(/^([A-Za-z0-9._-]+)(\[[^\]]+\])?\s*(.*)$/);
  if (!match) return null;
  const name = match[1].toLowerCase();
  const specPart = (match[3] || "").trim();
  const specifiers = specPart ? specPart.split(",").map(s => s.trim()).filter(Boolean) : [];
  return { name, specifiers };
}

/** Check if a version satisfies a single specifier (>=1.0, <2.0, ==1.5, etc.) */
function satisfiesSingleSpec(version, spec) {
  if (!spec) return true;
  let op = null, rhs = null;
  for (const cand of ["~=", ">=", "<=", "==", "!=", ">", "<"]) {
    if (spec.startsWith(cand)) {
      op = cand;
      rhs = spec.slice(cand.length).trim();
      break;
    }
  }
  if (!op || !rhs) return true; // no valid operator → assume ok

  const wildcard = rhs.endsWith(".*");
  const rhsClean = wildcard ? rhs.slice(0, -2) : rhs;
  const cmp = cmpVersion(version, rhsClean);

  if (op === "==") {
    if (wildcard) return version.startsWith(rhsClean + ".") || version === rhsClean;
    return cmp === 0;
  } else if (op === "!=") {
    if (wildcard) return !version.startsWith(rhsClean + ".") && version !== rhsClean;
    return cmp !== 0;
  } else if (op === ">=") return cmp >= 0;
  else if (op === "<=") return cmp <= 0;
  else if (op === ">") return cmp > 0;
  else if (op === "<") return cmp < 0;
  else if (op === "~=") {
    const base = parseNumVersion(rhsClean, 3);
    const lowerOk = cmpVersion(version, `${base[0]}.${base[1]}.${base[2]}`) >= 0;
    const upper = `${base[0]}.${base[1] + 1}.0`;
    const upperOk = cmpVersion(version, upper) < 0;
    return lowerOk && upperOk;
  }
  return true;
}

/** Check if a version satisfies all specifiers */
function satisfiesAllSpecs(version, specifiers) {
  if (!specifiers || !specifiers.length) return true;
  return specifiers.every(spec => satisfiesSingleSpec(version, spec));
}

/** Get package dependencies from PyPI data for a specific version */
async function getPackageDependencies(pkgName, version) {
  try {
    const resp = await pypiResp(pkgName);
    if (!resp.ok) return [];
    const data = await resp.json();
    const releases = data?.releases || {};
    const files = releases[version] || [];

    // Find requires_dist from the release files
    for (const file of files) {
      if (file?.requires_dist && Array.isArray(file.requires_dist)) {
        // Filter out conditional dependencies (those with ; markers)
        return file.requires_dist
          .filter(dep => !dep.includes(";") || dep.includes("extra"))
          .map(dep => {
            // Remove environment markers
            const cleaned = dep.split(";")[0].trim();
            return parseDependencySpec(cleaned);
          })
          .filter(Boolean);
      }
    }

    // Fallback: check info.requires_dist
    const infoDeps = data?.info?.requires_dist;
    if (infoDeps && Array.isArray(infoDeps)) {
      return infoDeps
        .filter(dep => !dep.includes(";") || dep.includes("extra"))
        .map(dep => {
          const cleaned = dep.split(";")[0].trim();
          return parseDependencySpec(cleaned);
        })
        .filter(Boolean);
    }

    return [];
  } catch {
    return [];
  }
}

/** Check compatibility of a package with other requirements */
async function checkPackageCompatibility(pkgName, pkgVersion, otherRequirements, pyVersion) {
  const conflicts = [];
  const warnings = [];

  try {
    // 1. Get dependencies of the package being checked
    const deps = await getPackageDependencies(pkgName, pkgVersion);

    // 2. Check if any of its dependencies conflict with other requirements
    for (const dep of deps) {
      if (!dep?.name) continue;

      // Find if this dependency is in other requirements
      const otherReq = otherRequirements.find(r =>
        r?.name?.toLowerCase() === dep.name && r?.version
      );

      if (otherReq && dep.specifiers.length > 0) {
        const isCompatible = satisfiesAllSpecs(otherReq.version, dep.specifiers);
        if (!isCompatible) {
          conflicts.push({
            type: 'version_conflict',
            package: pkgName,
            requires: `${dep.name} ${dep.specifiers.join(", ")}`,
            but: `${otherReq.name}==${otherReq.version}`,
            message: `${pkgName} requires ${dep.name} ${dep.specifiers.join(", ")}, but ${otherReq.version} is specified`
          });
        }
      }
    }

    // 3. Check if other packages' dependencies conflict with this package
    for (const other of otherRequirements) {
      if (!other?.name || !other?.version) continue;
      if (other.name.toLowerCase() === pkgName.toLowerCase()) continue;

      const otherDeps = await getPackageDependencies(other.name, other.version);

      for (const otherDep of otherDeps) {
        if (!otherDep?.name) continue;
        if (otherDep.name.toLowerCase() !== pkgName.toLowerCase()) continue;

        if (otherDep.specifiers.length > 0) {
          const isCompatible = satisfiesAllSpecs(pkgVersion, otherDep.specifiers);
          if (!isCompatible) {
            conflicts.push({
              type: 'reverse_conflict',
              package: other.name,
              requires: `${pkgName} ${otherDep.specifiers.join(", ")}`,
              but: `${pkgName}==${pkgVersion}`,
              message: `${other.name} requires ${pkgName} ${otherDep.specifiers.join(", ")}, but ${pkgVersion} is specified`
            });
          }
        }
      }
    }

  } catch (e) {
    // Silently fail compatibility check
  }

  return { conflicts, warnings };
}

/**
 * Check compatibility of ALL requirements against each other.
 * Also checks if versions exist on PyPI.
 * Returns a map of { [idx]: string[] } with warnings per package.
 */
async function checkAllDependenciesCompatibility(requirements, validPkgs, pyVersion) {
  const allWarnings = {}; // { [idx]: string[] }

  // Check all packages with name and version
  const reqs = requirements
    .map((r, idx) => ({
      name: (r?.name || "").trim(),
      version: (r?.version || "").trim(),
      idx
    }))
    .filter(r => r.name && r.version);

  if (reqs.length === 0) {
    return allWarnings;
  }

  // First, verify that all versions exist on PyPI
  const validatedReqs = [];
  for (const pkg of reqs) {
    try {
      const resp = await pypiResp(pkg.name);
      if (!resp.ok) continue;

      const data = await resp.json();
      const releases = data?.releases || {};
      const exists = Object.prototype.hasOwnProperty.call(releases, pkg.version);

      if (!exists) {
        // Version doesn't exist - add warning
        allWarnings[pkg.idx] = [`Version ${pkg.version} does not exist on PyPI`];
      } else {
        // Version exists - add to validated list for compatibility check
        validatedReqs.push(pkg);
      }
    } catch {
      // Continue on error
    }
  }

  // Then check compatibility between validated packages
  if (validatedReqs.length >= 2) {
    for (const pkg of validatedReqs) {
      const otherReqs = validatedReqs.filter(r => r.idx !== pkg.idx);

      try {
        const { conflicts } = await checkPackageCompatibility(
          pkg.name,
          pkg.version,
          otherReqs,
          pyVersion
        );

        if (conflicts.length > 0) {
          const existingWarnings = allWarnings[pkg.idx] || [];
          allWarnings[pkg.idx] = [...existingWarnings, ...conflicts.map(c => c.message)];
        }
      } catch {
        // Silently continue
      }
    }
  }

  return allWarnings;
}

/**
 * Automatically resolve dependency conflicts by finding compatible versions.
 * Also detects versions that don't exist on PyPI.
 * Returns a resolution plan with proposed version changes.
 */
async function resolveAllConflicts(requirements, validPkgs, pyVersion, onProgress) {
  const resolution = {
    success: false,
    changes: [], // [{ idx, name, oldVersion, newVersion, reason }]
    unchanged: [], // [{ idx, name, version }]
    failed: [], // [{ idx, name, version, error }]
  };

  // 1. Gather all packages with name and version (even if not "validated" by blur)
  const pkgList = requirements
    .map((r, idx) => ({
      name: (r?.name || "").trim(),
      version: (r?.version || "").trim(),
      idx
    }))
    .filter(r => r.name && r.version);

  if (pkgList.length === 0) {
    resolution.success = true;
    return resolution;
  }

  // 2. First pass: check if all versions exist on PyPI and collect releases data
  const pkgData = {}; // { name: { releases, versions } }
  const versionIssues = []; // packages with non-existent versions

  onProgress?.({ phase: "analyzing", current: 0, total: pkgList.length });

  for (let i = 0; i < pkgList.length; i++) {
    const pkg = pkgList[i];
    onProgress?.({ phase: "analyzing", current: i + 1, total: pkgList.length, package: pkg.name });

    try {
      const resp = await pypiResp(pkg.name);
      if (!resp.ok) {
        resolution.failed.push({
          idx: pkg.idx,
          name: pkg.name,
          version: pkg.version,
          error: "Package not found on PyPI"
        });
        continue;
      }

      const data = await resp.json();
      const releases = data?.releases || {};
      const versions = Object.keys(releases).filter(isStableVersion);
      versions.sort((a, b) => cmpVersion(b, a)); // Descending (newest first)

      pkgData[pkg.name.toLowerCase()] = { releases, versions };

      // Check if the specified version exists
      const versionExists = Object.prototype.hasOwnProperty.call(releases, pkg.version);
      if (!versionExists) {
        versionIssues.push({
          ...pkg,
          reason: `Version ${pkg.version} does not exist on PyPI`
        });
      }
    } catch {
      resolution.failed.push({
        idx: pkg.idx,
        name: pkg.name,
        version: pkg.version,
        error: "Failed to fetch package info"
      });
    }

    await new Promise(r => setTimeout(r, 30));
  }

  // 3. Build constraint map from packages with valid versions
  const constraints = {}; // { packageName: [{ from: "pkg", specifiers: [...] }] }

  for (const pkg of pkgList) {
    const data = pkgData[pkg.name.toLowerCase()];
    if (!data) continue;

    // Skip packages with non-existent versions for dependency analysis
    const versionExists = Object.prototype.hasOwnProperty.call(data.releases, pkg.version);
    if (!versionExists) continue;

    try {
      const deps = await getPackageDependencies(pkg.name, pkg.version);

      for (const dep of deps) {
        if (!dep?.name) continue;
        const depName = dep.name.toLowerCase();

        if (!constraints[depName]) {
          constraints[depName] = [];
        }

        if (dep.specifiers?.length > 0) {
          constraints[depName].push({
            from: pkg.name,
            fromVersion: pkg.version,
            specifiers: dep.specifiers
          });
        }
      }
    } catch {
      // Continue on error
    }
  }

  // 4. For each package, check constraints and version existence
  onProgress?.({ phase: "resolving", current: 0, total: pkgList.length });

  for (let i = 0; i < pkgList.length; i++) {
    const pkg = pkgList[i];
    const pkgNameLower = pkg.name.toLowerCase();
    const data = pkgData[pkgNameLower];

    onProgress?.({ phase: "resolving", current: i + 1, total: pkgList.length, package: pkg.name });

    // Skip if already failed
    if (resolution.failed.some(f => f.idx === pkg.idx)) continue;

    if (!data) continue;

    const { releases, versions } = data;
    const pkgConstraints = constraints[pkgNameLower] || [];

    // Check if version exists
    const versionExists = Object.prototype.hasOwnProperty.call(releases, pkg.version);

    // Check if current version satisfies all constraints
    const unsatisfied = versionExists
      ? pkgConstraints.filter(c => !satisfiesAllSpecs(pkg.version, c.specifiers))
      : [];

    // Check Python compatibility for current version
    let pyCompatible = true;
    if (versionExists && pyVersion) {
      const files = releases[pkg.version] || [];
      pyCompatible = files.length === 0 || files.some(f => satisfiesRequiresPython(pyVersion, f?.requires_python));
    }

    // If version exists, is compatible, and satisfies constraints -> unchanged
    if (versionExists && pyCompatible && unsatisfied.length === 0) {
      resolution.unchanged.push({
        idx: pkg.idx,
        name: pkg.name,
        version: pkg.version
      });
      continue;
    }

    // Need to find a better version
    let foundVersion = null;
    let reason = "";

    if (!versionExists) {
      reason = `Version ${pkg.version} does not exist`;
    } else if (!pyCompatible) {
      reason = `Incompatible with Python ${pyVersion}`;
    } else {
      reason = unsatisfied.map(c => `${c.from} requires ${c.specifiers.join(", ")}`).join("; ");
    }

    // Try to find a compatible version
    for (const candidateVersion of versions) {
      // Check Python compatibility
      if (pyVersion) {
        const files = releases[candidateVersion] || [];
        const pyOk = files.length === 0 || files.some(f => satisfiesRequiresPython(pyVersion, f?.requires_python));
        if (!pyOk) continue;
      }

      // Check if this version satisfies ALL constraints from other packages
      const allSatisfied = pkgConstraints.every(c => satisfiesAllSpecs(candidateVersion, c.specifiers));
      if (allSatisfied) {
        foundVersion = candidateVersion;
        break;
      }
    }

    if (foundVersion && foundVersion !== pkg.version) {
      resolution.changes.push({
        idx: pkg.idx,
        name: pkg.name,
        oldVersion: pkg.version,
        newVersion: foundVersion,
        reason
      });
    } else if (foundVersion) {
      resolution.unchanged.push({
        idx: pkg.idx,
        name: pkg.name,
        version: pkg.version
      });
    } else {
      resolution.failed.push({
        idx: pkg.idx,
        name: pkg.name,
        version: pkg.version,
        error: `No compatible version found: ${reason}`
      });
    }

    await new Promise(r => setTimeout(r, 30));
  }

  resolution.success = resolution.failed.length === 0 && resolution.changes.length === 0;
  onProgress?.({ phase: "done", changes: resolution.changes.length });

  return resolution;
}

// ---- Parse requirements.txt format ----
/**
 * Parse a requirements.txt style string into array of {name, version}
 * Supports: package==1.0.0, package>=1.0, package~=1.0, package (no version)
 * Lines starting with # are ignored, as well as -r, -e, etc.
 */
function parseRequirementsTxt(text) {
  if (!text) return [];
  const lines = text.split(/\r?\n/);
  const result = [];

  for (const rawLine of lines) {
    const line = rawLine.trim();
    // Skip empty lines, comments, and special directives
    if (!line || line.startsWith("#") || line.startsWith("-")) continue;

    // Handle inline comments: package==1.0  # some comment
    const noComment = line.split("#")[0].trim();
    if (!noComment) continue;

    // Parse package name and version
    // Match: name[extras]<op>version or just name
    // Operators: ==, >=, <=, ~=, !=, >, <
    const match = noComment.match(/^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*(?:(==|>=|<=|~=|!=|>|<)\s*([^\s,;]+))?/);
    if (match) {
      const name = match[1];
      const op = match[2];
      const version = match[3];

      // For == we take the exact version, for others we'll try to resolve later
      if (op === "==" && version) {
        result.push({ name, version });
      } else if (version) {
        // For other operators, just use the version as-is (will be validated)
        result.push({ name, version });
      } else {
        // No version specified
        result.push({ name, version: "" });
      }
    }
  }

  return result;
}

// ---- helpers to reindex hints/valid/popovers after deletion ----
function reindexAfterRemoval(oldPkgsHints, oldPkgsValid, oldPopovers, removedIdx, newLen) {
  const newHints = {};
  const newValid = {};
  const newPop = {};
  for (let i = 0; i < newLen; i++) {
    const from = i < removedIdx ? i : i + 1;
    newHints[i] = { ...(oldPkgsHints?.[from] || { name: null, version: null }) };
    newValid[i] = { ...(oldPkgsValid?.[from] || { name: false, version: false }) };
    if (oldPopovers?.[from]) newPop[i] = { ...oldPopovers[from] };
  }
  return { newHints, newValid, newPop };
}

export default function RequirementsPanel({
  projectId,
  isSingle = false,
  onCloseSingle,
  onUpsertFile,       // écriture FS (local + remote via parent)
  onMetaChange,       // callback quand le meta change (pour persist côté serveur)
  reloadKey = 0,      // ⬅️ force reload/hydratation depuis TOML
}) {
  const [meta, setMeta] = useState(() => getProjectMeta(projectId));
  const [hints, setHints] = useState({
    python: null,   // string | null
    pkgs: {},       // { [idx]: { name?: string|null, version?: string|null, compat?: string|null } }
  });
  const [valid, setValid] = useState({
    python: false,
    pkgs: {},       // { [idx]: { name?: boolean, version?: boolean } }
  });

  // État pour les conflits de compatibilité (warnings, pas des erreurs bloquantes)
  const [compatWarnings, setCompatWarnings] = useState({}); // { [idx]: string[] }

  // États pour la validation des CLI deps (apt packages)
  const [cliHints, setCliHints] = useState({}); // { [idx]: string | null }
  const [cliValid, setCliValid] = useState({}); // { [idx]: boolean }

  // États pour la modal "Paste requirements"
  const [pasteModalOpen, setPasteModalOpen] = useState(false);
  const [pasteText, setPasteText] = useState("");
  const [importing, setImporting] = useState(false);
  const [importProgress, setImportProgress] = useState([]); // [{ name, version, status: "pending"|"validating"|"ok"|"error", hint? }]

  // État pour l'import direct depuis clipboard
  const [clipboardError, setClipboardError] = useState(null); // null | string

  // États pour le modal de résolution automatique des conflits
  const [resolveModalOpen, setResolveModalOpen] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [resolveProgress, setResolveProgress] = useState({ phase: "idle", current: 0, total: 0, package: "" });
  const [resolveResult, setResolveResult] = useState(null); // { success, changes, unchanged, failed }
  const [applyingFix, setApplyingFix] = useState(false);
  const [fixApplied, setFixApplied] = useState(false);

  // État pour le feedback de copie des requirements
  const [copied, setCopied] = useState(false);

  // Copier les requirements au format requirements.txt
  const copyRequirements = async () => {
    const reqs = (meta.requirements || [])
      .filter(r => r?.name && r?.version)
      .map(r => `${r.name}==${r.version}`)
      .join("\n");
    if (!reqs) return;
    try {
      await navigator.clipboard.writeText(reqs);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {}
  };

  // 🔧 Always-read-latest snapshots to avoid stale closures in debounced syncs
  const metaRef = useRef(meta);
  const validRef = useRef(valid);
  useEffect(() => { metaRef.current = meta; }, [meta]);
  useEffect(() => { validRef.current = valid; }, [valid]);

  // refs pour focus direct sur le champ "name" après +Add
  const nameRefs = useRef({}); // { [idx]: HTMLInputElement }

  // Popover “Last: x.y.z” au-dessus du champ version
  const [popovers, setPopovers] = useState({}); // { [idx]: { text: string, visible: boolean } }
  const popTimersRef = useRef({}); // { [idx]: number }

  const showVersionPopover = (idx, text) => {
    if (!text) return;
    const timers = popTimersRef.current || {};
    if (timers[idx]) { clearTimeout(timers[idx]); delete timers[idx]; }
    setPopovers((p) => ({ ...p, [idx]: { text, visible: true } }));
    timers[idx] = setTimeout(() => {
      setPopovers((p) => ({ ...p, [idx]: { ...(p[idx] || {}), visible: false } }));
      delete timers[idx];
    }, 2000);
    popTimersRef.current = timers;
  };

  useEffect(() => {
    return () => {
      const timers = popTimersRef.current || {};
      Object.values(timers).forEach((t) => clearTimeout(t));
      popTimersRef.current = {};
    };
  }, []);

  // ---- Sync pyproject.toml (debounce court) ----
  const SYNC_DEBOUNCE_MS = 150;
  const syncTimerRef = useRef(null);
  const VERSION_RE_LOCAL = VERSION_RE; // alias

  const buildPyprojectTOML = (m, v) => {
    const py = (m?.python || "").trim();
    const isValidPy = (v?.python === true) && VERSION_RE_LOCAL.test(py);
    // ⚠️ n'écrire que les lignes *validées* (nom + version OK)
    const depsPins = (m?.requirements || []).map((r, idx) => ({
      n: (r?.name || "").trim(),
      v: (r?.version || "").trim(),
      ok: Boolean(v?.pkgs?.[idx]?.name) && Boolean(v?.pkgs?.[idx]?.version),
    }))
    .filter(x => x.ok && x.n && x.v)
    .map(x => `${x.n}==${x.v}`);

    const lines = [];
    lines.push("[project]");
    if (isValidPy) lines.push(`requires-python = "==${py}"`);
    lines.push("dependencies = [");
    if (depsPins.length) lines.push("  " + depsPins.map(d => `"${d}"`).join(",\n  "));
    lines.push("]");

    // ---- Hardware, CLI & Pip Index URLs Functory ----
    const hw = m?.hardware;
    const cliDeps = (m?.cliDeps || []).filter(p => p && p.trim());
    const pipIndexUrls = (m?.pipIndexUrls || []).filter(u => u && u.trim());
    const hasHw = hw && (hw.key || hw.cpu != null || hw.memoryMb != null || hw.gpuType || hw.gpuMemGb != null);
    const hasCli = cliDeps.length > 0;
    const hasIndexUrls = pipIndexUrls.length > 0;

    if (hasHw || hasCli || hasIndexUrls) {
      lines.push("");
      lines.push("[tool.functory]");
      if (hw?.key)              lines.push(`compute_tier_key = "${hw.key}"`);
      if (hw?.cpu != null)      lines.push(`cpu = ${hw.cpu}`);
      if (hw?.memoryMb != null) lines.push(`memory_mb = ${hw.memoryMb}`);
      if (hw?.gpuType)          lines.push(`gpu_type = "${hw.gpuType}"`);
      if (hw?.gpuMemGb != null) lines.push(`gpu_memory_gb = ${hw.gpuMemGb}`);
      if (hasIndexUrls) {
        lines.push(`pip_index_urls = [`);
        lines.push("  " + pipIndexUrls.map(u => `"${u.trim()}"`).join(",\n  "));
        lines.push(`]`);
      }
      if (hasCli) {
        lines.push(`cli_apt = [`);
        lines.push("  " + cliDeps.map(p => `"${p.trim()}"`).join(",\n  "));
        lines.push(`]`);
      }
    }

    return lines.join("\n");
  };

  const schedulePySync = (nextMeta = null, nextValid = null) => {
    if (!onUpsertFile) return; // pas d’écriture si handler absent
    if (syncTimerRef.current) clearTimeout(syncTimerRef.current);
    syncTimerRef.current = setTimeout(() => {
      const m = nextMeta || metaRef.current;
      const v = nextValid || validRef.current;
      const toml = buildPyprojectTOML(m, v);
      onUpsertFile?.("pyproject.toml", toml);
    }, SYNC_DEBOUNCE_MS);
  };

  useEffect(() => {
    return () => { if (syncTimerRef.current) clearTimeout(syncTimerRef.current); };
  }, []);

  const save = (patch) => {
    const next = setProjectMeta(projectId, patch);
    setMeta(next);
    // toute modif « meta » → sync TOML
    schedulePySync(next, valid);
    // Notifier le parent que le meta a changé (pour persist côté serveur)
    onMetaChange?.(next);
  };

  const toggleOpen = () => save({ reqPanelOpen: !meta.reqPanelOpen });

  // ---- Duplicate helper (case-insensitive, trimmed) ----
  const findDuplicateName = (name, selfIdx) => {
    const nm = (name || "").trim().toLowerCase();
    if (!nm) return -1;
    const list = meta.requirements || [];
    for (let i = 0; i < list.length; i++) {
      if (i === selfIdx) continue;
      const other = (list[i]?.name || "").trim().toLowerCase();
      if (other && other === nm) return i;
    }
    return -1;
  };

  const focusNameNextTick = (idx) => {
    // Attendre le re-render pour que l'input existe, puis focus + select
    setTimeout(() => {
      const el = nameRefs.current?.[idx];
      if (el && typeof el.focus === "function") {
        el.focus();
        try { el.select?.(); } catch {}
      }
    }, 0);
  };

  const addRequirement = () => {
    const list = Array.isArray(meta.requirements) ? meta.requirements.slice() : [];
    list.push({ name: "", version: "" });
    save({ requirements: list });
    const idx = list.length - 1;
    setHints((h) => ({ ...h, pkgs: { ...h.pkgs, [idx]: { name: null, version: null } } }));
    setValid((v) => ({ ...v, pkgs: { ...v.pkgs, [idx]: { name: false, version: false } } }));
    setPopovers((p) => ({ ...p, [idx]: { text: "", visible: false } }));
    focusNameNextTick(idx); // ⟵ focus direct sur le champ name
  };

  const updateReq = (idx, patch) => {
    const list = (meta.requirements || []).slice();
    list[idx] = { ...(list[idx] || { name: "", version: "" }), ...patch };
    save({ requirements: list });
  };

  const [confirmIdx, setConfirmIdx] = useState(null);
  const askRemove = (idx) => setConfirmIdx(idx);

  const removeReqConfirmed = async () => {
    if (confirmIdx == null) return;
    const idx = confirmIdx;
    const list = (meta.requirements || []).slice();
    list.splice(idx, 1);
    save({ requirements: list });

    const { newHints, newValid, newPop } = reindexAfterRemoval(hints.pkgs, valid.pkgs, popovers, idx, list.length);
    setHints((h) => ({ ...h, pkgs: newHints }));
    setValid((v) => ({ ...v, pkgs: newValid }));
    setPopovers(newPop);

    // Réindexer les compatWarnings après suppression
    const reindexedWarnings = {};
    Object.keys(compatWarnings).forEach((k) => {
      const i = Number(k);
      if (i < idx) {
        reindexedWarnings[i] = compatWarnings[k];
      } else if (i > idx) {
        reindexedWarnings[i - 1] = compatWarnings[k];
      }
      // Si i === idx, on l'ignore (package supprimé)
    });
    setCompatWarnings(reindexedWarnings);

    const timers = popTimersRef.current || {};
    if (timers[idx]) { clearTimeout(timers[idx]); delete timers[idx]; }
    popTimersRef.current = timers;

    // Nettoie ref du champ name supprimé et compacte les index suivants
    const refMap = nameRefs.current || {};
    delete refMap[idx];
    const reindexed = {};
    Object.keys(refMap).forEach((k) => {
      const i = Number(k);
      reindexed[i < idx ? i : i - 1] = refMap[k];
    });
    nameRefs.current = reindexed;

    setConfirmIdx(null);

    // 🔍 Revérifier la compatibilité globale avec les packages restants
    const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;
    try {
      const allWarnings = await checkAllDependenciesCompatibility(list, newValid, pyV);
      setCompatWarnings(allWarnings);
    } catch {
      // Silently continue
    }
  };

  // ---- Résolution automatique des conflits ----
  const startResolveConflicts = async () => {
    setResolveModalOpen(true);
    setResolving(true);
    setResolveResult(null);
    setFixApplied(false);
    setResolveProgress({ phase: "starting", current: 0, total: 0, package: "" });

    const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;

    try {
      const result = await resolveAllConflicts(
        meta.requirements || [],
        valid.pkgs,
        pyV,
        (progress) => setResolveProgress(progress)
      );
      setResolveResult(result);
    } catch (err) {
      setResolveResult({
        success: false,
        changes: [],
        unchanged: [],
        failed: [{ name: "Resolution", error: err.message || "Unknown error" }]
      });
    } finally {
      setResolving(false);
    }
  };

  const applyResolutionChanges = async () => {
    if (!resolveResult?.changes?.length) return;

    setApplyingFix(true);

    // Apply all version changes
    const newList = [...(meta.requirements || [])];
    const newPkgsValid = { ...valid.pkgs };

    for (const change of resolveResult.changes) {
      if (newList[change.idx]) {
        newList[change.idx] = {
          ...newList[change.idx],
          version: change.newVersion
        };
        newPkgsValid[change.idx] = { name: true, version: true };
      }
    }

    // Save the changes
    save({ requirements: newList });
    setValid(v => ({ ...v, pkgs: newPkgsValid }));

    // Clear compat warnings and re-check
    const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;
    try {
      const allWarnings = await checkAllDependenciesCompatibility(newList, newPkgsValid, pyV);
      setCompatWarnings(allWarnings);
    } catch {
      setCompatWarnings({});
    }

    // Sync TOML
    schedulePySync({ ...meta, requirements: newList }, { ...valid, pkgs: newPkgsValid });

    setApplyingFix(false);
    setFixApplied(true);

    // Close modal after showing success
    setTimeout(() => {
      setResolveModalOpen(false);
      setResolveResult(null);
      setFixApplied(false);
    }, 2000);
  };

  const closeResolveModal = () => {
    if (!resolving && !applyingFix) {
      setResolveModalOpen(false);
      setResolveResult(null);
      setFixApplied(false);
    }
  };

  // ---- Import requirements from pasted text ----
  const importRequirementsFromText = async (text) => {
    const parsed = parseRequirementsTxt(text);
    if (!parsed.length) {
      setPasteModalOpen(false);
      setPasteText("");
      return;
    }

    // Open modal to show progress
    setPasteModalOpen(true);
    setPasteText(text);
    setImporting(true);
    const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;

    // Initialize progress with all packages as pending
    setImportProgress(parsed.map((p) => ({ ...p, status: "pending", hint: null })));

    const existingNames = new Set((meta.requirements || []).map((r) => (r?.name || "").trim().toLowerCase()));
    const validPackages = [];

    for (let i = 0; i < parsed.length; i++) {
      const { name, version } = parsed[i];

      // Mark as validating
      setImportProgress((prev) => prev.map((p, idx) => idx === i ? { ...p, status: "validating" } : p));

      // Check for duplicates
      if (existingNames.has(name.toLowerCase())) {
        setImportProgress((prev) => prev.map((p, idx) =>
          idx === i ? { ...p, status: "error", hint: "Already in list" } : p
        ));
        continue;
      }

      try {
        const resp = await pypiResp(name);
        if (!resp.ok) {
          setImportProgress((prev) => prev.map((p, idx) =>
            idx === i ? { ...p, status: "error", hint: "Not found on PyPI" } : p
          ));
          continue;
        }

        const data = await resp.json();
        const releases = data?.releases || {};
        let finalVersion = version;

        // If no version or non-pinned version, find latest compatible
        if (!version || !/^\d/.test(version)) {
          const latestCompat = pyV
            ? await latestStableCompatiblePackageVersion(name, pyV)
            : Object.keys(releases).filter(isStableVersion).sort((a, b) => cmpVersion(b, a))[0];
          if (latestCompat) {
            finalVersion = latestCompat;
          } else {
            setImportProgress((prev) => prev.map((p, idx) =>
              idx === i ? { ...p, status: "error", hint: "No compatible version" } : p
            ));
            continue;
          }
        } else {
          // Check if pinned version exists
          const exists = Object.prototype.hasOwnProperty.call(releases, version);
          if (!exists) {
            // Try to find latest compatible
            const latestCompat = pyV
              ? await latestStableCompatiblePackageVersion(name, pyV)
              : null;
            if (latestCompat) {
              finalVersion = latestCompat;
              setImportProgress((prev) => prev.map((p, idx) =>
                idx === i ? { ...p, version: finalVersion, status: "validating", hint: `${version} not found, using ${latestCompat}` } : p
              ));
            } else {
              setImportProgress((prev) => prev.map((p, idx) =>
                idx === i ? { ...p, status: "error", hint: `Version ${version} not found` } : p
              ));
              continue;
            }
          }

          // Check Python compatibility
          if (pyV) {
            const files = releases[finalVersion] || [];
            const ok = files.length
              ? files.some((f) => satisfiesRequiresPython(pyV, f?.requires_python))
              : true;
            if (!ok) {
              const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
              if (latestCompat) {
                finalVersion = latestCompat;
                setImportProgress((prev) => prev.map((p, idx) =>
                  idx === i ? { ...p, version: finalVersion, hint: `Using ${latestCompat} (compatible with Python ${pyV})` } : p
                ));
              } else {
                setImportProgress((prev) => prev.map((p, idx) =>
                  idx === i ? { ...p, status: "error", hint: `Incompatible with Python ${pyV}` } : p
                ));
                continue;
              }
            }
          }
        }

        // Success - mark as ok
        setImportProgress((prev) => prev.map((p, idx) =>
          idx === i ? { ...p, version: finalVersion, status: "ok" } : p
        ));

        validPackages.push({ name, version: finalVersion });
        existingNames.add(name.toLowerCase());

      } catch (err) {
        setImportProgress((prev) => prev.map((p, idx) =>
          idx === i ? { ...p, status: "error", hint: "Network error" } : p
        ));
      }

      // Small delay for visual feedback
      await new Promise((r) => setTimeout(r, 80));
    }

    // Add all valid packages to the requirements
    if (validPackages.length) {
      const currentList = meta.requirements || [];
      const baseIdx = currentList.length;
      const newList = [...currentList, ...validPackages];
      save({ requirements: newList });

      // Update hints/valid for new packages
      const newPkgsHints = { ...hints.pkgs };
      const newPkgsValid = { ...valid.pkgs };
      validPackages.forEach((_, i) => {
        const idx = baseIdx + i;
        newPkgsHints[idx] = { name: null, version: null };
        newPkgsValid[idx] = { name: true, version: true };
      });
      setHints((h) => ({ ...h, pkgs: newPkgsHints }));
      setValid((v) => ({ ...v, pkgs: newPkgsValid }));

      // Sync TOML
      schedulePySync({ ...meta, requirements: newList }, { ...valid, pkgs: newPkgsValid });

      // 🔍 Vérifier la compatibilité globale après l'import
      try {
        const allWarnings = await checkAllDependenciesCompatibility(newList, newPkgsValid, pyV);
        setCompatWarnings(allWarnings);
      } catch {
        // Silently continue
      }
    }

    setImporting(false);
    // Close modal after a short delay if all succeeded
    setTimeout(() => {
      setPasteModalOpen(false);
      setPasteText("");
      setImportProgress([]);
    }, validPackages.length === parsed.length ? 600 : 1500);
  };

  // Wrapper for modal "Import & Validate" button
  const importRequirements = () => importRequirementsFromText(pasteText);

  // ---- Paste directly from clipboard (without modal) ----
  const [isPastingDirectly, setIsPastingDirectly] = useState(false);
  const [pasteResult, setPasteResult] = useState(null); // { success: number, failed: number } | null

  const pasteFromClipboard = async () => {
    if (isPastingDirectly) return;

    setClipboardError(null);
    setIsPastingDirectly(true);
    setPasteResult(null);

    try {
      const text = await navigator.clipboard.readText();
      if (!text || !text.trim()) {
        setClipboardError("Clipboard is empty");
        setTimeout(() => setClipboardError(null), 3000);
        setIsPastingDirectly(false);
        return;
      }

      const parsed = parseRequirementsTxt(text.trim());
      if (!parsed.length) {
        setClipboardError("No valid requirements found in clipboard");
        setTimeout(() => setClipboardError(null), 3000);
        setIsPastingDirectly(false);
        return;
      }

      const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;
      const existingNames = new Set((meta.requirements || []).map((r) => (r?.name || "").trim().toLowerCase()));
      const validPackages = [];
      let failedCount = 0;

      for (const { name, version } of parsed) {
        // Skip duplicates
        if (existingNames.has(name.toLowerCase())) {
          failedCount++;
          continue;
        }

        try {
          const resp = await pypiResp(name);
          if (!resp.ok) {
            failedCount++;
            continue;
          }

          const data = await resp.json();
          const releases = data?.releases || {};
          let finalVersion = version;

          // If no version or non-pinned version, find latest compatible
          if (!version || !/^\d/.test(version)) {
            const latestCompat = pyV
              ? await latestStableCompatiblePackageVersion(name, pyV)
              : Object.keys(releases).filter(isStableVersion).sort((a, b) => cmpVersion(b, a))[0];
            if (latestCompat) {
              finalVersion = latestCompat;
            } else {
              failedCount++;
              continue;
            }
          } else {
            // Check if pinned version exists
            const exists = Object.prototype.hasOwnProperty.call(releases, version);
            if (!exists) {
              const latestCompat = pyV
                ? await latestStableCompatiblePackageVersion(name, pyV)
                : null;
              if (latestCompat) {
                finalVersion = latestCompat;
              } else {
                failedCount++;
                continue;
              }
            } else if (pyV) {
              // Check Python compatibility
              const files = releases[finalVersion] || [];
              const ok = files.length
                ? files.some((f) => satisfiesRequiresPython(pyV, f?.requires_python))
                : true;
              if (!ok) {
                const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
                if (latestCompat) {
                  finalVersion = latestCompat;
                } else {
                  failedCount++;
                  continue;
                }
              }
            }
          }

          validPackages.push({ name, version: finalVersion });
          existingNames.add(name.toLowerCase());
        } catch {
          failedCount++;
        }
      }

      // Add all valid packages
      if (validPackages.length) {
        const currentList = meta.requirements || [];
        const baseIdx = currentList.length;
        const newList = [...currentList, ...validPackages];
        save({ requirements: newList });

        // Update hints/valid for new packages
        const newPkgsHints = { ...hints.pkgs };
        const newPkgsValid = { ...valid.pkgs };
        validPackages.forEach((_, i) => {
          const idx = baseIdx + i;
          newPkgsHints[idx] = { name: null, version: null };
          newPkgsValid[idx] = { name: true, version: true };
        });
        setHints((h) => ({ ...h, pkgs: newPkgsHints }));
        setValid((v) => ({ ...v, pkgs: newPkgsValid }));
        schedulePySync({ ...meta, requirements: newList }, { ...valid, pkgs: newPkgsValid });

        // 🔍 Vérifier la compatibilité globale après l'import
        try {
          const allWarnings = await checkAllDependenciesCompatibility(newList, newPkgsValid, pyV);
          setCompatWarnings(allWarnings);
        } catch {
          // Silently continue
        }
      }

      setPasteResult({ success: validPackages.length, failed: failedCount });

      // Clear result after 3 seconds
      setTimeout(() => setPasteResult(null), 3000);

    } catch (err) {
      console.warn("Could not read clipboard:", err);
      setClipboardError("Could not access clipboard. Please allow clipboard access.");
      setTimeout(() => setClipboardError(null), 3000);
    } finally {
      setIsPastingDirectly(false);
    }
  };

  // ---- CLI deps handlers ----
  const addCliDep = () => {
    const list = Array.isArray(meta.cliDeps) ? meta.cliDeps.slice() : [];
    const idx = list.length;
    list.push("");
    save({ cliDeps: list });
    setCliHints((h) => ({ ...h, [idx]: null }));
    setCliValid((v) => ({ ...v, [idx]: false }));
    schedulePySync({ ...meta, cliDeps: list });
  };

  const updateCliDep = (idx, value) => {
    const list = (meta.cliDeps || []).slice();
    list[idx] = value;
    save({ cliDeps: list });
    // Reset validation state while typing
    setCliHints((h) => ({ ...h, [idx]: null }));
    setCliValid((v) => ({ ...v, [idx]: false }));
  };

  const removeCliDep = (idx) => {
    const list = (meta.cliDeps || []).slice();
    list.splice(idx, 1);
    save({ cliDeps: list });

    // Reindex hints and valid states
    const newHints = {};
    const newValid = {};
    for (let i = 0; i < list.length; i++) {
      const from = i < idx ? i : i + 1;
      newHints[i] = cliHints[from] ?? null;
      newValid[i] = cliValid[from] ?? false;
    }
    setCliHints(newHints);
    setCliValid(newValid);

    schedulePySync({ ...meta, cliDeps: list });
  };

  const onBlurCliDep = async (idx) => {
    const pkg = (meta.cliDeps?.[idx] || "").trim();

    if (!pkg) {
      setCliHints((h) => ({ ...h, [idx]: null }));
      setCliValid((v) => ({ ...v, [idx]: false }));
      schedulePySync();
      return;
    }

    // Check for duplicate
    const lowerPkg = pkg.toLowerCase();
    const dupIdx = (meta.cliDeps || []).findIndex((p, i) => i !== idx && (p || "").trim().toLowerCase() === lowerPkg);
    if (dupIdx >= 0) {
      setCliHints((h) => ({ ...h, [idx]: `Already added (line ${dupIdx + 1}).` }));
      setCliValid((v) => ({ ...v, [idx]: false }));
      schedulePySync();
      return;
    }

    // Validate apt package
    try {
      const exists = await checkAptPackageExists(pkg);
      if (exists === true) {
        setCliHints((h) => ({ ...h, [idx]: null }));
        setCliValid((v) => ({ ...v, [idx]: true }));
      } else if (exists === false) {
        setCliHints((h) => ({ ...h, [idx]: `Package "${pkg}" not found in apt repositories.` }));
        setCliValid((v) => ({ ...v, [idx]: false }));
      } else {
        // null = can't verify
        setCliHints((h) => ({ ...h, [idx]: `Can't verify "${pkg}". It may still work.` }));
        setCliValid((v) => ({ ...v, [idx]: true })); // Allow it anyway with warning
      }
    } catch {
      setCliHints((h) => ({ ...h, [idx]: "Can't verify package right now." }));
      setCliValid((v) => ({ ...v, [idx]: true })); // Allow it anyway
    }

    schedulePySync();
  };

  // ---- Pip Index URLs handlers ----
  const addPipIndexUrl = (url = "") => {
    const list = Array.isArray(meta.pipIndexUrls) ? meta.pipIndexUrls.slice() : [];
    list.push(url);
    save({ pipIndexUrls: list });
    schedulePySync({ ...meta, pipIndexUrls: list });
  };

  const updatePipIndexUrl = (idx, value) => {
    const list = (meta.pipIndexUrls || []).slice();
    list[idx] = value;
    save({ pipIndexUrls: list });
  };

  const removePipIndexUrl = (idx) => {
    const list = (meta.pipIndexUrls || []).slice();
    list.splice(idx, 1);
    save({ pipIndexUrls: list });
    schedulePySync({ ...meta, pipIndexUrls: list });
  };

  const addPresetIndexUrl = (presetId) => {
    const preset = PIP_INDEX_PRESETS.find(p => p.id === presetId);
    if (!preset) return;
    const currentUrls = meta.pipIndexUrls || [];
    // Don't add if already exists
    if (currentUrls.includes(preset.url)) return;
    addPipIndexUrl(preset.url);
  };

  // ⟵ ENTER pour confirmer le modal (et ESC pour annuler)
  useEffect(() => {
    if (confirmIdx === null) return;
    const onKey = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        removeReqConfirmed();
      } else if (e.key === "Escape") {
        e.preventDefault();
        setConfirmIdx(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [confirmIdx]);

  // ---- helpers to set hints/valid for pkgs ----
  const setPkgHint = (idx, key, msg) => {
    setHints((h) => ({
      ...h,
      pkgs: { ...h.pkgs, [idx]: { ...(h.pkgs[idx] || {}), [key]: msg } },
    }));
  };
  const setPkgValid = (idx, key, ok) => {
    setValid((v) => ({
      ...v,
      pkgs: { ...v.pkgs, [idx]: { ...(v.pkgs[idx] || {}), [key]: Boolean(ok) } },
    }));
  };

  // ---- Revalidate all packages against a (new) Python version ----
  const revalidateAllPackages = async (pyV) => {
    const reqs = meta.requirements || [];
    const nextHintsPkgs = {};
    const nextValidPkgs = {};

    for (let idx = 0; idx < reqs.length; idx++) {
      const r = reqs[idx] || {};
      const name = (r.name || "").trim();
      const ver  = (r.version || "").trim();

      nextHintsPkgs[idx] = { name: null, version: null };
      nextValidPkgs[idx] = { name: false, version: false };

      if (!name) continue;

      // Skip remote checks if duplicate name → mark as invalid name
      const dupAt = findDuplicateName(name, idx);
      if (dupAt >= 0) {
        nextHintsPkgs[idx].name = `Already added (line ${dupAt + 1}).`;
        nextValidPkgs[idx].name = false;
        nextHintsPkgs[idx].version = null;
        nextValidPkgs[idx].version = false;
        continue;
      }

      try {
        const resp = await pypiResp(name);
        const nameOk = resp.ok;
        nextValidPkgs[idx].name = nameOk;
        if (!nameOk) {
          nextHintsPkgs[idx].name = "Package not found on PyPI.";
          nextHintsPkgs[idx].version = null;
          nextValidPkgs[idx].version = false;
          continue;
        }

        if (!ver) {
          nextHintsPkgs[idx].version = null;
          nextValidPkgs[idx].version = false;
          continue;
        }

        const data = await resp.json();
        const releases = data?.releases || {};
        const exists = Object.prototype.hasOwnProperty.call(releases, ver);

        if (exists) {
          const files = releases[ver] || [];
          const ok = files.length
            ? files.some((f) => satisfiesRequiresPython(pyV, f?.requires_python))
            : true;
          if (ok) {
            nextValidPkgs[idx].version = true;
            nextHintsPkgs[idx].version = null;
          } else {
            const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
            nextValidPkgs[idx].version = false;
            nextHintsPkgs[idx].version = latestCompat
              ? `Incompatible with ${pyV}. Last for ${pyV}: ${latestCompat}.`
              : `Incompatible with ${pyV}.`;
          }
        } else {
          nextValidPkgs[idx].version = false;
          const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
          nextHintsPkgs[idx].version = latestCompat
            ? `Not found. Last for ${pyV}: ${latestCompat}.`
            : "Not found.";
        }
      } catch {
        nextHintsPkgs[idx].name = "Can't verify package right now.";
        nextValidPkgs[idx].name = false;
        nextHintsPkgs[idx].version = null;
        nextValidPkgs[idx].version = false;
      }
    }

    setHints((h) => ({ ...h, pkgs: nextHintsPkgs }));
    setValid((v) => ({ ...v, pkgs: nextValidPkgs }));
  };

  // ---- Validations on blur ----
  const onBlurPython = async (value, { skipSync = false } = {}) => {
    const vtxt = (value || "").trim();

    if (!vtxt) {
      setHints((h) => ({ ...h, python: null }));
      setValid((val) => ({ ...val, python: false }));
      return;
    }

    if (!VERSION_RE.test(vtxt)) {
      const cleaned = vtxt.replace(/[^\d.]/g, "");
      const mmGuess = extractMajorMinor(`${cleaned}.0`.replace(/\.0\.0$/, ".0.0"));
      const latest = mmGuess ? await fetchLatestPythonPatch(mmGuess) : null;
      setHints((h) => ({ ...h, python: latest ? `Use X.Y.Z. Last for ${mmGuess}: ${latest}.` : "Use X.Y.Z." }));
      setValid((val) => ({ ...val, python: false }));
      return;
    }

    const exists = await checkPythonPatchExists(vtxt);
    if (exists === true) {
      setHints((h) => ({ ...h, python: null }));
      setValid((val) => ({ ...val, python: true }));
      await revalidateAllPackages(vtxt); // re-check all pkgs
      if (!skipSync) schedulePySync({ ...meta, python: vtxt }, { ...valid, python: true });
    } else if (exists === false) {
      const mm = extractMajorMinor(vtxt);
      const latest = await fetchLatestPythonPatch(mm);
      setHints((h) => ({ ...h, python: latest ? `Unknown release. Last for ${mm}: ${latest}.` : "Unknown release." }));
      setValid((val) => ({ ...val, python: false }));
      if (!skipSync) schedulePySync({ ...meta, python: vtxt }, { ...valid, python: false });
    } else {
      const mm = extractMajorMinor(vtxt);
      const latest = await fetchLatestPythonPatch(mm);
      setHints((h) => ({ ...h, python: latest ? `Can't verify. Last for ${mm}: ${latest}.` : "Can't verify." }));
      setValid((val) => ({ ...val, python: false }));
      if (!skipSync) schedulePySync({ ...meta, python: vtxt }, { ...valid, python: false });
    }
  };

  const onBlurPkgName = async (idx) => {
    const r = meta.requirements?.[idx] || {};
    const name = (r.name || "").trim();

    if (!name) {
      setPkgHint(idx, "name", null);
      setPkgValid(idx, "name", false);
      return;
    }

    // Doublon local ⇒ message + invalid, pas de requête réseau
    const dupAt = findDuplicateName(name, idx);
    if (dupAt >= 0) {
      setPkgHint(idx, "name", `Already added (line ${dupAt + 1}).`);
      setPkgValid(idx, "name", false);
      setPkgHint(idx, "version", null);
      setPkgValid(idx, "version", false);
      return;
    }

    try {
      const resp = await pypiResp(name);
      const ok = resp.ok;
      setPkgHint(idx, "name", ok ? null : "Package not found on PyPI.");
      setPkgValid(idx, "name", ok);

      // Mini popover "Last: X.Y.Z" (uniquement si Python au format X.Y.Z)
      const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;
      if (ok && pyV) {
        const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
        if (latestCompat) showVersionPopover(idx, `Last: ${latestCompat}`);
      }

      // Re-check version si déjà remplie
      const ver = (r.version || "").trim();
      if (ok && ver) {
        await onBlurPkgVersion(idx);
      } else {
        setPkgHint(idx, "version", null);
        setPkgValid(idx, "version", false);
        // Sync avec l'état de validation mis à jour pour le nom
        const updatedValid = {
          ...validRef.current,
          pkgs: { ...validRef.current.pkgs, [idx]: { ...(validRef.current.pkgs[idx] || {}), name: ok, version: false } }
        };
        schedulePySync(null, updatedValid);
      }
    } catch {
      setPkgHint(idx, "name", "Can't verify package right now.");
      setPkgValid(idx, "name", false);
      schedulePySync();
    }
  };

  const onBlurPkgVersion = async (idx) => {
    const r = meta.requirements?.[idx] || {};
    const name = (r.name || "").trim();
    const ver  = (r.version || "").trim();

    // Helper pour créer l'état de validation mis à jour
    const buildUpdatedValid = (versionOk) => ({
      ...validRef.current,
      pkgs: {
        ...validRef.current.pkgs,
        [idx]: { ...(validRef.current.pkgs[idx] || {}), version: versionOk }
      }
    });

    if (!ver) {
      setPkgHint(idx, "version", null);
      setPkgValid(idx, "version", false);
      schedulePySync(null, buildUpdatedValid(false));
      return;
    }
    if (!name) {
      setPkgHint(idx, "version", "Fill the package name first.");
      setPkgValid(idx, "version", false);
      schedulePySync(null, buildUpdatedValid(false));
      return;
    }

    // Si le nom est en doublon, ne pas tenter de valider la version
    if (findDuplicateName(name, idx) >= 0) {
      setPkgHint(idx, "version", null);
      setPkgValid(idx, "version", false);
      schedulePySync(null, buildUpdatedValid(false));
      return;
    }

    try {
      const resp = await pypiResp(name);

      if (!resp.ok) {
        setPkgValid(idx, "version", false);
        setPkgHint(idx, "version", null);
        setCompatWarnings((w) => ({ ...w, [idx]: [] }));
        schedulePySync(null, buildUpdatedValid(false));
        return;
      }

      const data = await resp.json();
      const releases = data?.releases || {};
      const exists = Object.prototype.hasOwnProperty.call(releases, ver);

      const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;

      let versionValid = false;

      if (exists) {
        if (!pyV) {
          setPkgHint(idx, "version", null);
          setPkgValid(idx, "version", true);
          versionValid = true;
        } else {
          const files = releases[ver] || [];
          const ok = files.length
            ? files.some((f) => satisfiesRequiresPython(pyV, f?.requires_python))
            : true;
          if (ok) {
            setPkgHint(idx, "version", null);
            setPkgValid(idx, "version", true);
            versionValid = true;
          } else {
            const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
            setPkgHint(idx, "version", latestCompat ? `Incompatible with Python ${pyV}. Latest compatible: ${latestCompat}.` : `Incompatible with Python ${pyV}.`);
            setPkgValid(idx, "version", false);
            versionValid = false;
          }
        }
      } else {
        if (pyV) {
          const latestCompat = await latestStableCompatiblePackageVersion(name, pyV);
          setPkgHint(idx, "version", latestCompat ? `Version not found. Latest for Python ${pyV}: ${latestCompat}.` : "Version not found.");
        } else {
          setPkgHint(idx, "version", "Version not found.");
        }
        setPkgValid(idx, "version", false);
        versionValid = false;
      }

      // 🔍 Vérification de compatibilité globale entre TOUTES les dépendances
      // Met à jour les warnings pour tous les packages, pas seulement celui modifié
      const updatedValidPkgs = {
        ...validRef.current?.pkgs,
        [idx]: { ...(validRef.current?.pkgs?.[idx] || {}), version: versionValid }
      };

      const allWarnings = await checkAllDependenciesCompatibility(
        meta.requirements || [],
        updatedValidPkgs,
        pyV
      );

      // Mettre à jour les warnings pour TOUS les packages (remplace l'état complet)
      setCompatWarnings(allWarnings)

      schedulePySync(null, buildUpdatedValid(versionValid));
    } catch {
      setPkgHint(idx, "version", "Can't verify version right now.");
      setPkgValid(idx, "version", false);
      // En cas d'erreur, on revérifie la compatibilité globale sans ce package
      const updatedValidPkgs = {
        ...validRef.current?.pkgs,
        [idx]: { ...(validRef.current?.pkgs?.[idx] || {}), version: false }
      };
      const pyV = (meta.python && VERSION_RE.test(meta.python)) ? meta.python : null;
      checkAllDependenciesCompatibility(meta.requirements || [], updatedValidPkgs, pyV)
        .then(allWarnings => setCompatWarnings(allWarnings))
        .catch(() => {});
      schedulePySync(null, buildUpdatedValid(false));
    }
  };

  // ---- UI Styling Constants for "Functory" Look ----
  const baseInput = "w-full transition-all duration-200 bg-slate-50 border border-slate-200 text-slate-900 placeholder:text-slate-400 rounded-lg focus:bg-white focus:border-black focus:ring-1 focus:ring-black outline-none px-3 py-2 text-sm font-medium tracking-tight shadow-sm hover:border-slate-300";
  const okBorder = "border-emerald-500 ring-1 ring-emerald-500/20 bg-emerald-50/50 focus:border-emerald-600 focus:ring-emerald-600";
  const badBorder = "border-rose-500 ring-1 ring-rose-500/20 bg-rose-50/50 focus:border-rose-600 focus:ring-rose-600";
  const warnBorder = "border-slate-400 ring-1 ring-slate-400/20 bg-slate-50/50 focus:border-slate-500 focus:ring-slate-500";

  // ===== Persistance de l'état UI (hints/valid) dans meta.reqUI pour reload fidèle =====
  const persistUiTimerRef = useRef(null);
  useEffect(() => {
    if (persistUiTimerRef.current) clearTimeout(persistUiTimerRef.current);
    persistUiTimerRef.current = setTimeout(() => {
      // On écrit reqUI uniquement (n'active pas de sync TOML, évite les boucles)
      const current = getProjectMeta(projectId);
      const next = { ...current, reqUI: { hints, valid, cliHints, cliValid } };
      setProjectMeta(projectId, next);
      // Notifier le parent pour persist côté serveur
      onMetaChange?.(next);
    }, 80);
    return () => { if (persistUiTimerRef.current) clearTimeout(persistUiTimerRef.current); };
  }, [projectId, hints, valid, cliHints, cliValid, onMetaChange]);

  // ♻️ (Re)hydrate depuis le store quand projectId *ou* reloadKey changent
  useEffect(() => {
    const m = getProjectMeta(projectId);
    setMeta(m);

    let loadedValid;
    if (m?.reqUI) {
      const n = (m.requirements || []).length;
      const nextHintsPkgs = {};
      const nextValidPkgs = {};
      for (let i = 0; i < n; i++) {
        nextHintsPkgs[i] = { ...(m.reqUI.hints?.pkgs?.[i] || { name: null, version: null }) };
        nextValidPkgs[i] = { ...(m.reqUI.valid?.pkgs?.[i] || { name: false, version: false }) };
      }
      setHints({ python: m.reqUI.hints?.python ?? null, pkgs: nextHintsPkgs });
      loadedValid = { python: !!m.reqUI.valid?.python, pkgs: nextValidPkgs };
      setValid(loadedValid);

      // Restore CLI hints/valid states
      if (m.reqUI.cliHints || m.reqUI.cliValid) {
        setCliHints(m.reqUI.cliHints || {});
        setCliValid(m.reqUI.cliValid || {});
      } else {
        // Reset CLI states
        const cliN = (m.cliDeps || []).length;
        const emptyCliHints = {};
        const emptyCliValid = {};
        for (let i = 0; i < cliN; i++) {
          emptyCliHints[i] = null;
          emptyCliValid[i] = false;
        }
        setCliHints(emptyCliHints);
        setCliValid(emptyCliValid);
      }
    } else {
      // reset hints/valid si pas de reqUI
      const n = (m.requirements || []).length;
      const emptyPkgs = {}; for (let i=0;i<n;i++) { emptyPkgs[i] = { name:null, version:null }; }
      const emptyValid = {}; for (let i=0;i<n;i++) { emptyValid[i] = { name:false, version:false }; }
      setHints({ python: null, pkgs: emptyPkgs });
      loadedValid = { python: false, pkgs: emptyValid };
      setValid(loadedValid);

      // Reset CLI states
      const cliN = (m?.cliDeps || []).length;
      const emptyCliHints = {};
      const emptyCliValid = {};
      for (let i = 0; i < cliN; i++) {
        emptyCliHints[i] = null;
        emptyCliValid[i] = false;
      }
      setCliHints(emptyCliHints);
      setCliValid(emptyCliValid);
    }

    // (ré)évalue automatiquement la version Python importée (ce qui revalide les packages)
    if (m?.python) onBlurPython(m.python, { skipSync: true });

    // Sync TOML après rechargement (pour s'assurer que le hardware et les deps sont cohérents)
    // On passe le meta et valid chargés pour éviter les closures stale
    if (onUpsertFile) {
      schedulePySync(m, loadedValid);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, reloadKey]);


  if (!projectId) return null;

  return (
    <motion.div 
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden"
    >
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 bg-white relative z-10">
        <div className="flex items-center gap-2 text-black">
          <Box size={18} className="text-slate-900" />
          <h3 className="text-sm font-bold tracking-tight text-slate-900">Project Requirements</h3>
        </div>
        
        {isSingle ? (
          <button
            type="button"
            className="p-1.5 rounded-full hover:bg-slate-100 text-slate-400 hover:text-slate-600 transition-colors"
            title="Close"
            onClick={() => {
              if (onCloseSingle) onCloseSingle();
              else save({ reqPanelOpen: false });
            }}
          >
            <X size={16} />
          </button>
        ) : (
          <button
            type="button"
            className="p-1.5 rounded-full hover:bg-slate-100 text-slate-400 hover:text-black transition-colors"
            title={meta.reqPanelOpen ? "Collapse" : "Expand"}
            onClick={toggleOpen}
          >
            {meta.reqPanelOpen ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
          </button>
        )}
      </div>

      <AnimatePresence>
        {(isSingle || meta.reqPanelOpen) && (
          <motion.div 
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }} // Bezier curve like Home
            className="overflow-hidden bg-white"
          >
            <div className="p-5 space-y-6">
              
              {/* Python version */}
              <div className="group">
                <div className="flex items-center gap-2 mb-2">
                   <Terminal size={14} className="text-slate-400 group-focus-within:text-black transition-colors" />
                   <label className="text-xs font-bold uppercase tracking-wider text-slate-500 group-focus-within:text-black transition-colors">Runtime</label>
                </div>
                <div className="relative">
                  <input
                    type="text"
                    className={`${baseInput} ${valid.python ? okBorder : hints.python ? badBorder : ""} pl-9 font-mono`}
                    placeholder="3.11.9"
                    value={meta.python || ""}
                    onChange={(e) => {
                      save({ python: e.target.value });
                      setHints((h) => ({ ...h, python: null }));
                      setValid((v) => ({ ...v, python: false }));
                    }}
                    onBlur={(e) => onBlurPython(e.target.value)}
                  />
                  <div className="absolute left-3 top-2.5 text-slate-400 pointer-events-none text-xs font-mono">py</div>
                  
                  {valid.python && (
                    <div className="absolute right-3 top-2.5 text-emerald-500 animate-in fade-in zoom-in duration-200">
                      <CheckCircle2 size={16} />
                    </div>
                  )}
                  {hints.python && (
                     <div className="absolute right-3 top-2.5 text-rose-500">
                      <AlertCircle size={16} />
                     </div>
                  )}
                </div>
                
                {hints.python && (
                  <motion.p initial={{opacity:0, y:-5}} animate={{opacity:1, y:0}} className="mt-1.5 text-xs font-medium text-rose-600 flex items-center gap-1.5">
                    {hints.python}
                  </motion.p>
                )}
              </div>

              <div className="h-px bg-slate-100 w-full" />

              {/* Requirements list */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <label className="text-xs font-bold uppercase tracking-wider text-slate-500">Dependencies</label>
                    {(meta.requirements?.length > 0) && (
                      <button
                        type="button"
                        onClick={copyRequirements}
                        className="hidden sm:flex items-center justify-center p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded transition-all"
                        title="Copy requirements"
                      >
                        {copied ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
                      </button>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={addRequirement}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-full text-[7px] font-bold bg-slate-50 hover:bg-black text-slate-600 hover:text-white transition-all duration-300 shadow-sm hover:shadow border border-slate-200 hover:border-black"
                  >
                    <Plus size={10} /> Add Package
                  </button>
                </div>

                {/* Global compatibility warning banner */}
                <AnimatePresence>
                  {Object.keys(compatWarnings).some(k => compatWarnings[k]?.length > 0) && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      className="mb-4 p-4 bg-gradient-to-r from-slate-50 to-white border border-slate-200 rounded-xl overflow-hidden"
                    >
                      <div className="flex items-center gap-3 mb-3">
                        <div className="p-2 bg-slate-900 rounded-lg shadow-lg shadow-slate-900/25">
                          <AlertTriangle size={16} className="text-white" />
                        </div>
                        <p className="text-sm font-bold text-slate-900">Incompatible version requirements</p>
                      </div>
                      <motion.button
                        type="button"
                        onClick={startResolveConflicts}
                        whileHover={{ scale: 1.02, y: -1 }}
                        whileTap={{ scale: 0.98 }}
                        className="w-full flex items-center justify-center gap-2 px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold rounded-lg shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30 transition-all duration-200"
                      >
                        <Wand2 size={14} />
                        Auto-fix
                      </motion.button>
                    </motion.div>
                  )}
                </AnimatePresence>

                {/* Empty state with paste button */}
                {(!meta.requirements || meta.requirements.length === 0) && (
                  <motion.div
                    initial={{ opacity: 0, y: 5 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex flex-col items-center justify-center py-8 px-4 rounded-xl border-2 border-dashed transition-all ${
                      isPastingDirectly
                        ? "border-blue-300 bg-blue-50/50 cursor-wait"
                        : clipboardError
                          ? "border-rose-300 bg-rose-50/50"
                          : pasteResult
                            ? pasteResult.success > 0
                              ? "border-emerald-300 bg-emerald-50/50"
                              : "border-rose-300 bg-rose-50/50"
                            : "border-slate-200 bg-slate-50/50 hover:border-slate-300 hover:bg-slate-50 cursor-pointer group"
                    }`}
                    onClick={!isPastingDirectly ? pasteFromClipboard : undefined}
                  >
                    {isPastingDirectly ? (
                      <>
                        <div className="p-3 rounded-full bg-white border border-blue-200 shadow-sm mb-3">
                          <Loader2 size={20} className="text-blue-500 animate-spin" />
                        </div>
                        <p className="text-sm font-semibold text-blue-600">Importing packages...</p>
                      </>
                    ) : clipboardError ? (
                      <>
                        <div className="p-3 rounded-full bg-white border border-rose-200 shadow-sm mb-3">
                          <AlertCircle size={20} className="text-rose-500" />
                        </div>
                        <p className="text-sm font-semibold text-rose-600">{clipboardError}</p>
                      </>
                    ) : pasteResult ? (
                      <>
                        <div className={`p-3 rounded-full bg-white border shadow-sm mb-3 ${pasteResult.success > 0 ? "border-emerald-200" : "border-rose-200"}`}>
                          {pasteResult.success > 0 ? (
                            <CheckCircle2 size={20} className="text-emerald-500" />
                          ) : (
                            <AlertCircle size={20} className="text-rose-500" />
                          )}
                        </div>
                        <p className={`text-sm font-semibold ${pasteResult.success > 0 ? "text-emerald-600" : "text-rose-600"}`}>
                          {pasteResult.success > 0
                            ? `Added ${pasteResult.success} package${pasteResult.success > 1 ? "s" : ""}`
                            : "No packages could be imported"
                          }
                        </p>
                        {pasteResult.failed > 0 && pasteResult.success > 0 && (
                          <p className="text-xs text-amber-600 mt-1">{pasteResult.failed} skipped (duplicates or invalid)</p>
                        )}
                      </>
                    ) : (
                      <>
                        <div className="p-3 rounded-full bg-white border border-slate-200 shadow-sm mb-3 group-hover:shadow-md group-hover:border-slate-300 transition-all">
                          <ClipboardPaste size={20} className="text-slate-400 group-hover:text-black transition-colors" />
                        </div>
                        <p className="text-sm font-semibold text-slate-600 group-hover:text-black transition-colors">
                          Paste your requirements
                        </p>
                        <p className="text-xs text-slate-400 mt-1">Click to import from clipboard</p>
                      </>
                    )}
                  </motion.div>
                )}

                <div className="space-y-3">
                  <AnimatePresence initial={false}>
                    {(meta.requirements || []).map((r, idx) => {
                      const nameValid = !!valid.pkgs[idx]?.name;
                      const nameHint = hints.pkgs[idx]?.name || null;
                      const versionHint = nameHint ? null : (hints.pkgs[idx]?.version || null);
                      const hasCompatWarning = compatWarnings[idx]?.length > 0;

                      const nameInputBorder = nameValid ? okBorder : nameHint ? badBorder : "";
                      // Version: green si valid sans warning, amber si valid avec warning, rouge si erreur
                      const versionInputBorder = valid.pkgs[idx]?.version
                        ? (hasCompatWarning ? warnBorder : okBorder)
                        : (versionHint ? badBorder : "");

                      return (
                        <motion.div 
                          key={idx}
                          layout="position"
                          initial={{ opacity: 0, scale: 0.98 }}
                          animate={{ opacity: 1, scale: 1 }}
                          exit={{ opacity: 0, scale: 0.98 }}
                          transition={{ duration: 0.2 }} // Fast layout transition for Firefox
                          className="group relative bg-white"
                        >
                          <div className="flex gap-2 items-start">
                            {/* Package Name Input */}
                            <div className="relative flex-grow-[3]">
                              <input
                                ref={(el) => { nameRefs.current[idx] = el; }}
                                className={`${baseInput} ${nameInputBorder} pr-8`}
                                placeholder="numpy"
                                value={r?.name ?? ""}
                                onChange={(e) => {
                                  const val = e.target.value;
                                  updateReq(idx, { name: val });
                                  setPkgHint(idx, "name", null);
                                  setPkgValid(idx, "name", false);
                                  setPkgHint(idx, "version", null);
                                  setPkgValid(idx, "version", false);
                                  setCompatWarnings((w) => ({ ...w, [idx]: [] }));
                                  const dupAt = findDuplicateName(val, idx);
                                  if (dupAt >= 0) {
                                    setPkgHint(idx, "name", `Already added (line ${dupAt + 1}).`);
                                    setPkgValid(idx, "name", false);
                                  }
                                }}
                                onBlur={() => onBlurPkgName(idx)}
                              />
                              {nameValid && <div className="absolute right-2.5 top-2.5 text-emerald-500 pointer-events-none"><CheckCircle2 size={14} /></div>}
                              {!nameValid && !nameHint && <div className="absolute right-2.5 top-2.5 text-slate-300 pointer-events-none"><Search size={14} /></div>}
                            </div>

                            {/* Version Input */}
                            <div className="relative flex-grow-[2]">
                               {popovers[idx]?.visible && popovers[idx]?.text && (
                                <motion.div 
                                  initial={{opacity:0, y:5}} animate={{opacity:1, y:0}} exit={{opacity:0}}
                                  className="absolute -top-8 left-1/2 -translate-x-1/2 bg-black text-white text-[10px] font-bold px-2 py-1 rounded shadow-lg whitespace-nowrap z-20"
                                >
                                  {popovers[idx].text}
                                  <div className="absolute -bottom-1 left-1/2 -translate-x-1/2 w-2 h-2 bg-black rotate-45"></div>
                                </motion.div>
                              )}
                              <input
                                className={`${baseInput} ${versionInputBorder}`}
                                placeholder="latest"
                                value={r?.version ?? ""}
                                onChange={(e) => {
                                  updateReq(idx, { version: e.target.value });
                                  setPkgHint(idx, "version", null);
                                  setPkgValid(idx, "version", false);
                                  setCompatWarnings((w) => ({ ...w, [idx]: [] }));
                                }}
                                onBlur={() => onBlurPkgVersion(idx)}
                              />
                            </div>

                            {/* Remove Button */}
                            <button
                              type="button"
                              onClick={() => askRemove(idx)}
                              className="mt-2 text-slate-300 hover:text-rose-500 transition-colors p-1"
                              title="Remove"
                            >
                              <Trash2 size={16} />
                            </button>
                          </div>

                          {/* Error Messages */}
                          <AnimatePresence>
                            {(nameHint || versionHint) && (
                              <motion.div
                                initial={{height:0, opacity:0}} animate={{height:"auto", opacity:1}} exit={{height:0, opacity:0}}
                                className="overflow-hidden"
                              >
                                <div className="mt-1.5 ml-1 text-xs font-medium text-rose-600 flex flex-col gap-0.5">
                                  {nameHint && <span className="flex items-center gap-1"><AlertCircle size={12}/> {nameHint}</span>}
                                  {versionHint && <span className="flex items-center gap-1"><AlertCircle size={12}/> {versionHint}</span>}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>

                          {/* Compatibility Warnings */}
                          <AnimatePresence>
                            {compatWarnings[idx]?.length > 0 && (
                              <motion.div
                                initial={{height:0, opacity:0}} animate={{height:"auto", opacity:1}} exit={{height:0, opacity:0}}
                                className="overflow-hidden"
                              >
                                <div className="mt-2 flex flex-wrap gap-1.5">
                                  {[...new Set(compatWarnings[idx])].map((warning, wIdx) => (
                                    <span
                                      key={wIdx}
                                      className="inline-flex items-center gap-1 px-2 py-1 bg-slate-100 border border-slate-200 rounded text-[10px] text-slate-600 font-medium"
                                    >
                                      <AlertTriangle size={10} className="text-slate-500 flex-shrink-0" />
                                      {warning}
                                    </span>
                                  ))}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </motion.div>
                      );
                    })}
                  </AnimatePresence>
                </div>
              </div>

              <div className="h-px bg-slate-100 w-full" />

              {/* Pip Index URLs (for PyTorch CUDA, etc.) */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Link size={14} className="text-slate-400" />
                    <label className="text-xs font-bold uppercase tracking-wider text-slate-500">Pip Index</label>
                    <span className="text-[9px] font-medium text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded">CUDA</span>
                  </div>
                </div>

                {/* Preset buttons */}
                <div className="flex flex-wrap gap-2 mb-3">
                  {PIP_INDEX_PRESETS.map((preset) => {
                    const isActive = (meta.pipIndexUrls || []).includes(preset.url);
                    return (
                      <motion.button
                        key={preset.id}
                        type="button"
                        onClick={() => isActive ? removePipIndexUrl((meta.pipIndexUrls || []).indexOf(preset.url)) : addPresetIndexUrl(preset.id)}
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 ${
                          isActive
                            ? "bg-slate-900 text-white shadow-lg shadow-slate-900/25"
                            : "bg-slate-50 text-slate-600 border border-slate-200 hover:border-slate-300 hover:bg-slate-100"
                        }`}
                        title={preset.description}
                      >
                        <Cpu size={12} />
                        {preset.name}
                        {isActive && <Check size={12} />}
                      </motion.button>
                    );
                  })}
                </div>

                {/* Custom URLs list */}
                {(meta.pipIndexUrls || []).length > 0 && (
                  <div className="space-y-2">
                    <AnimatePresence initial={false}>
                      {(meta.pipIndexUrls || []).map((url, idx) => {
                        const preset = PIP_INDEX_PRESETS.find(p => p.url === url);
                        return (
                          <motion.div
                            key={idx}
                            layout="position"
                            initial={{ opacity: 0, scale: 0.98 }}
                            animate={{ opacity: 1, scale: 1 }}
                            exit={{ opacity: 0, scale: 0.98 }}
                            transition={{ duration: 0.2 }}
                            className="flex items-center gap-2 p-2 bg-slate-50 border border-slate-200 rounded-lg group"
                          >
                            <ExternalLink size={12} className="text-slate-400 flex-shrink-0" />
                            <span className="flex-1 text-xs font-mono text-slate-600 truncate" title={url}>
                              {preset ? preset.name : url}
                            </span>
                            <button
                              type="button"
                              onClick={() => removePipIndexUrl(idx)}
                              className="text-slate-300 hover:text-rose-500 transition-colors p-0.5 opacity-0 group-hover:opacity-100"
                              title="Remove"
                            >
                              <X size={14} />
                            </button>
                          </motion.div>
                        );
                      })}
                    </AnimatePresence>
                  </div>
                )}

                {/* Empty state */}
                {(meta.pipIndexUrls || []).length === 0 && (
                  <p className="text-xs text-slate-400 italic">Select a preset above for GPU packages (torch, etc.)</p>
                )}
              </div>

              <div className="h-px bg-slate-100 w-full" />

              {/* CLI Dependencies (apt packages for Modal) */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Package size={14} className="text-slate-400" />
                    <label className="text-xs font-bold uppercase tracking-wider text-slate-500">CLI Tools</label>
                    <span className="text-[9px] font-medium text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded">apt</span>
                  </div>
                  <button
                    type="button"
                    onClick={addCliDep}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-full text-[7px] font-bold bg-slate-50 hover:bg-black text-slate-600 hover:text-white transition-all duration-300 shadow-sm hover:shadow border border-slate-200 hover:border-black"
                  >
                    <Plus size={10} /> Add CLI
                  </button>
                </div>

                <div className="space-y-3">
                  <AnimatePresence initial={false}>
                    {(meta.cliDeps || []).map((pkg, idx) => {
                      const isValid = !!cliValid[idx];
                      const hint = cliHints[idx] || null;
                      const isWarning = hint && isValid; // Warning but still valid (can't verify)
                      const isError = hint && !isValid;  // Error - invalid package
                      const inputBorder = isValid && !hint
                        ? okBorder
                        : isWarning
                          ? warnBorder
                          : isError
                            ? badBorder
                            : "";

                      return (
                        <motion.div
                          key={idx}
                          layout="position"
                          initial={{ opacity: 0, scale: 0.98 }}
                          animate={{ opacity: 1, scale: 1 }}
                          exit={{ opacity: 0, scale: 0.98 }}
                          transition={{ duration: 0.2 }}
                          className="group"
                        >
                          <div className="flex gap-2 items-center">
                            <div className="relative flex-1">
                              <input
                                className={`${baseInput} ${inputBorder} font-mono pr-8`}
                                placeholder="ffmpeg"
                                value={pkg || ""}
                                onChange={(e) => updateCliDep(idx, e.target.value)}
                                onBlur={() => onBlurCliDep(idx)}
                              />
                              {isValid && !hint && (
                                <div className="absolute right-2.5 top-2.5 text-emerald-500 pointer-events-none animate-in fade-in zoom-in duration-200">
                                  <CheckCircle2 size={14} />
                                </div>
                              )}
                              {isWarning && (
                                <div className="absolute right-2.5 top-2.5 text-amber-500 pointer-events-none">
                                  <AlertTriangle size={14} />
                                </div>
                              )}
                              {isError && (
                                <div className="absolute right-2.5 top-2.5 text-rose-500 pointer-events-none">
                                  <AlertCircle size={14} />
                                </div>
                              )}
                            </div>
                            <button
                              type="button"
                              onClick={() => removeCliDep(idx)}
                              className="text-slate-300 hover:text-rose-500 transition-colors p-1"
                              title="Remove"
                            >
                              <Trash2 size={16} />
                            </button>
                          </div>

                          {/* Error/Warning Messages */}
                          <AnimatePresence>
                            {hint && (
                              <motion.div
                                initial={{height:0, opacity:0}}
                                animate={{height:"auto", opacity:1}}
                                exit={{height:0, opacity:0}}
                                className="overflow-hidden"
                              >
                                <div className={`mt-1.5 ml-1 text-xs font-medium flex items-center gap-1 ${isError ? "text-rose-600" : "text-amber-600"}`}>
                                  {isError ? <AlertCircle size={12}/> : <AlertTriangle size={12}/>}
                                  {hint}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </motion.div>
                      );
                    })}
                  </AnimatePresence>
                </div>

                <p className="mt-2 text-[10px] text-slate-400 leading-relaxed">
                  CLI tools are installed via <code className="bg-slate-100 px-1 rounded text-slate-500">apt-get</code> in the Modal container.
                </p>
              </div>
            </div>

            {/* Footer gradient hint */}
            <div className="h-1.5 w-full bg-gradient-to-r from-slate-100 via-white to-slate-100" />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Paste requirements modal */}
      <AnimatePresence>
        {pasteModalOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4"
            onClick={() => !importing && (setPasteModalOpen(false), setPasteText(""), setImportProgress([]))}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0, y: 10 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.95, opacity: 0, y: 10 }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
              className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <FileText size={18} className="text-slate-600" />
                  <h3 className="text-sm font-bold tracking-tight text-black">Import Requirements</h3>
                </div>
                {!importing && (
                  <button
                    onClick={() => { setPasteModalOpen(false); setPasteText(""); setImportProgress([]); }}
                    className="p-1.5 rounded-full hover:bg-slate-100 text-slate-400 hover:text-slate-600 transition-colors"
                  >
                    <X size={16} />
                  </button>
                )}
              </div>

              {/* Content */}
              <div className="p-5">
                {!importing && importProgress.length === 0 ? (
                  <>
                    <p className="text-xs text-slate-500 mb-3">
                      Paste your <code className="bg-slate-100 px-1 rounded">requirements.txt</code> content below.
                      Each package will be validated against PyPI.
                    </p>
                    <textarea
                      autoFocus
                      className="w-full h-48 p-3 text-sm font-mono bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-black focus:ring-1 focus:ring-black outline-none resize-none transition-all"
                      placeholder={`# Example:\nhuggingface-hub==0.25.2\ntorch==2.4.1\ntransformers==4.45.2\nnumpy>=1.26`}
                      value={pasteText}
                      onChange={(e) => setPasteText(e.target.value)}
                    />
                  </>
                ) : (
                  <div className="space-y-2 max-h-80 overflow-y-auto">
                    {importProgress.map((pkg, i) => (
                      <motion.div
                        key={i}
                        initial={{ opacity: 0, x: -10 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: i * 0.03 }}
                        className={`flex items-center justify-between p-2.5 rounded-lg border ${
                          pkg.status === "ok" ? "bg-emerald-50/50 border-emerald-200" :
                          pkg.status === "error" ? "bg-rose-50/50 border-rose-200" :
                          pkg.status === "validating" ? "bg-blue-50/50 border-blue-200" :
                          "bg-slate-50 border-slate-200"
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          {pkg.status === "validating" && <Loader2 size={14} className="text-blue-500 animate-spin flex-shrink-0" />}
                          {pkg.status === "ok" && <CheckCircle2 size={14} className="text-emerald-500 flex-shrink-0" />}
                          {pkg.status === "error" && <AlertCircle size={14} className="text-rose-500 flex-shrink-0" />}
                          {pkg.status === "pending" && <div className="w-3.5 h-3.5 rounded-full border-2 border-slate-300 flex-shrink-0" />}
                          <div className="min-w-0">
                            <span className="font-mono text-sm font-medium text-slate-800 truncate block">{pkg.name}</span>
                            {pkg.hint && (
                              <span className={`text-[10px] ${pkg.status === "error" ? "text-rose-500" : "text-slate-400"}`}>
                                {pkg.hint}
                              </span>
                            )}
                          </div>
                        </div>
                        <span className="font-mono text-xs text-slate-500 ml-2 flex-shrink-0">
                          {pkg.version || "latest"}
                        </span>
                      </motion.div>
                    ))}
                  </div>
                )}
              </div>

              {/* Footer */}
              {!importing && importProgress.length === 0 && (
                <div className="flex items-center justify-end gap-2 px-5 py-4 border-t border-slate-100 bg-slate-50/50">
                  <button
                    onClick={() => { setPasteModalOpen(false); setPasteText(""); }}
                    className="px-4 py-2 text-sm font-medium text-slate-600 hover:text-slate-800 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={importRequirements}
                    disabled={!pasteText.trim()}
                    className="px-4 py-2 text-sm font-bold text-white bg-black rounded-lg hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-all shadow-sm hover:shadow"
                  >
                    Import & Validate
                  </button>
                </div>
              )}

              {importing && (
                <div className="flex items-center justify-center gap-2 px-5 py-4 border-t border-slate-100 bg-slate-50/50">
                  <Loader2 size={16} className="animate-spin text-slate-500" />
                  <span className="text-sm text-slate-500 font-medium">Validating packages...</span>
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Confirm removal modal */}
      <ConfirmModal
        open={confirmIdx !== null}
        title="Remove Package"
        message={
          confirmIdx !== null
            ? `Are you sure you want to remove ${
                (meta.requirements?.[confirmIdx]?.name || "").trim() || "this package"
              }?`
            : ""
        }
        confirmText="Yes, remove it"
        cancelText="Cancel"
        onConfirm={removeReqConfirmed}
        onCancel={() => setConfirmIdx(null)}
      />

      {/* Auto-fix Resolution Modal - rendered in portal to escape overflow constraints */}
      {typeof document !== "undefined" && createPortal(
        <AnimatePresence>
          {resolveModalOpen && (
            <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="absolute inset-0 bg-black/50 backdrop-blur-sm"
              onClick={closeResolveModal}
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ type: "spring", damping: 25, stiffness: 300 }}
              className="relative w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden"
            >
              {/* Header */}
              <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
                <div className="flex items-center gap-4">
                  <motion.div
                    initial={{ rotate: -180, scale: 0 }}
                    animate={{ rotate: resolving ? 360 : 0, scale: 1 }}
                    transition={resolving
                      ? { duration: 2, repeat: Infinity, ease: "linear" }
                      : { type: "spring", damping: 15, stiffness: 200, delay: 0.1 }
                    }
                    className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
                  >
                    {fixApplied ? (
                      <CheckCircle2 size={20} />
                    ) : resolving ? (
                      <RefreshCw size={20} />
                    ) : (
                      <Wand2 size={20} />
                    )}
                  </motion.div>
                  <div className="flex-1">
                    <motion.h3
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.15 }}
                      className="text-lg font-bold text-slate-900"
                    >
                      {fixApplied ? "Conflicts Resolved" : resolving ? "Analyzing..." : "Resolve Conflicts"}
                    </motion.h3>
                    <motion.p
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.2 }}
                      className="text-xs text-slate-500"
                    >
                      {fixApplied ? "Your dependencies are now compatible" : resolving ? "Finding compatible versions" : "Review and apply proposed changes"}
                    </motion.p>
                  </div>
                  {!resolving && !applyingFix && (
                    <motion.button
                      initial={{ opacity: 0, scale: 0 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: 0.25 }}
                      whileHover={{ scale: 1.1, rotate: 90 }}
                      whileTap={{ scale: 0.9 }}
                      onClick={closeResolveModal}
                      className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                    >
                      <X size={16} />
                    </motion.button>
                  )}
                </div>

                {/* Progress bar when resolving */}
                {resolving && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-4"
                  >
                    <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
                      <span className="font-medium">
                        {resolveProgress.phase === "analyzing" ? "Analyzing" : "Resolving"}: <span className="text-slate-900">{resolveProgress.package || "..."}</span>
                      </span>
                      <span className="font-mono">{resolveProgress.current}/{resolveProgress.total}</span>
                    </div>
                    <div className="h-1.5 bg-slate-200 rounded-full overflow-hidden">
                      <motion.div
                        className="h-full bg-slate-900 rounded-full"
                        initial={{ width: 0 }}
                        animate={{
                          width: resolveProgress.total > 0
                            ? `${(resolveProgress.current / resolveProgress.total) * 100}%`
                            : "5%"
                        }}
                        transition={{ duration: 0.3 }}
                      />
                    </div>
                  </motion.div>
                )}
              </div>

              {/* Content */}
              <div className="px-6 py-5 max-h-[350px] overflow-y-auto">
                {resolving ? (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex flex-col items-center justify-center py-8"
                  >
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1.5, repeat: Infinity, ease: "linear" }}
                      className="p-3 bg-slate-100 rounded-full"
                    >
                      <Loader2 size={28} className="text-slate-900" />
                    </motion.div>
                    <p className="text-sm font-medium text-slate-900 mt-4">Analyzing dependency tree...</p>
                    <p className="text-xs text-slate-500 mt-1">This may take a few seconds</p>
                  </motion.div>
                ) : fixApplied ? (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.9 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="flex flex-col items-center justify-center py-8 relative"
                  >
                    <motion.div
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: "spring", damping: 12, stiffness: 200, delay: 0.1 }}
                      className="p-4 bg-slate-900 rounded-full mb-4 shadow-lg shadow-slate-900/25"
                    >
                      <motion.div
                        initial={{ scale: 0, rotate: -180 }}
                        animate={{ scale: 1, rotate: 0 }}
                        transition={{ type: "spring", delay: 0.3 }}
                      >
                        <CheckCircle2 size={32} className="text-white" />
                      </motion.div>
                    </motion.div>
                    <motion.p
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.4 }}
                      className="text-lg font-bold text-slate-900"
                    >
                      All conflicts resolved!
                    </motion.p>
                    <motion.p
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ delay: 0.5 }}
                      className="text-sm text-slate-500 mt-1"
                    >
                      {resolveResult?.changes?.length || 0} package{(resolveResult?.changes?.length || 0) !== 1 ? "s" : ""} updated
                    </motion.p>

                    {/* Subtle confetti effect - monochrome */}
                    <div className="absolute inset-0 pointer-events-none overflow-hidden">
                      {[...Array(12)].map((_, i) => (
                        <motion.div
                          key={i}
                          className="absolute w-1.5 h-1.5 rounded-full bg-slate-400"
                          style={{ left: `${15 + Math.random() * 70}%` }}
                          initial={{ y: 150, opacity: 0, scale: 0 }}
                          animate={{
                            y: -50,
                            opacity: [0, 0.6, 0],
                            scale: [0, 1, 0.5],
                            x: (Math.random() - 0.5) * 80,
                          }}
                          transition={{
                            duration: 1.2,
                            delay: 0.3 + i * 0.05,
                            ease: "easeOut",
                          }}
                        />
                      ))}
                    </div>
                  </motion.div>
                ) : resolveResult ? (
                  <div className="space-y-5">
                    {/* Changes section */}
                    {resolveResult.changes?.length > 0 && (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.1 }}
                      >
                        <div className="flex items-center gap-2 mb-3">
                          <div className="p-1.5 bg-slate-900 rounded-lg">
                            <Zap size={12} className="text-white" />
                          </div>
                          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                            Proposed Changes ({resolveResult.changes.length})
                          </h3>
                        </div>
                        <div className="space-y-2">
                          {resolveResult.changes.map((change, i) => (
                            <motion.div
                              key={i}
                              initial={{ opacity: 0, x: -10 }}
                              animate={{ opacity: 1, x: 0 }}
                              transition={{ delay: 0.15 + i * 0.05 }}
                              className="p-3 bg-slate-50 border border-slate-200 rounded-xl hover:border-slate-300 transition-colors"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-semibold text-slate-900">{change.name}</span>
                                <div className="flex items-center gap-2">
                                  <span className="px-2 py-0.5 bg-slate-200 text-slate-600 text-xs font-mono rounded line-through">
                                    {change.oldVersion}
                                  </span>
                                  <ArrowRight size={12} className="text-slate-400" />
                                  <span className="px-2 py-0.5 bg-slate-900 text-white text-xs font-mono rounded font-semibold">
                                    {change.newVersion}
                                  </span>
                                </div>
                              </div>
                              {change.reason && (
                                <p className="text-[10px] text-slate-500 mt-1.5 line-clamp-1">
                                  {change.reason}
                                </p>
                              )}
                            </motion.div>
                          ))}
                        </div>
                      </motion.div>
                    )}

                    {/* Unchanged section */}
                    {resolveResult.unchanged?.length > 0 && (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.2 }}
                      >
                        <div className="flex items-center gap-2 mb-2">
                          <Check size={12} className="text-slate-400" />
                          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                            Already Compatible ({resolveResult.unchanged.length})
                          </h3>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {resolveResult.unchanged.map((pkg, i) => (
                            <span
                              key={i}
                              className="px-2 py-1 bg-slate-100 text-slate-500 text-[10px] font-mono rounded"
                            >
                              {pkg.name}
                            </span>
                          ))}
                        </div>
                      </motion.div>
                    )}

                    {/* Failed section */}
                    {resolveResult.failed?.length > 0 && (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.25 }}
                      >
                        <div className="flex items-center gap-2 mb-2">
                          <AlertCircle size={12} className="text-slate-600" />
                          <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
                            Could Not Resolve ({resolveResult.failed.length})
                          </h3>
                        </div>
                        <div className="space-y-2">
                          {resolveResult.failed.map((pkg, i) => (
                            <div
                              key={i}
                              className="p-2.5 bg-slate-100 border border-slate-200 rounded-lg"
                            >
                              <span className="text-xs font-semibold text-slate-900">{pkg.name}</span>
                              <p className="text-[10px] text-slate-500 mt-0.5">{pkg.error}</p>
                            </div>
                          ))}
                        </div>
                      </motion.div>
                    )}

                    {/* No changes needed */}
                    {resolveResult.changes?.length === 0 && resolveResult.failed?.length === 0 && (
                      <motion.div
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="flex flex-col items-center justify-center py-8"
                      >
                        <div className="p-3 bg-slate-900 rounded-full mb-4 shadow-lg shadow-slate-900/25">
                          <CheckCircle2 size={24} className="text-white" />
                        </div>
                        <p className="text-sm font-semibold text-slate-900">All dependencies are already compatible!</p>
                        <p className="text-xs text-slate-500 mt-1">No changes needed</p>
                      </motion.div>
                    )}
                  </div>
                ) : null}
              </div>

              {/* Footer with action buttons */}
              {!resolving && resolveResult && !fixApplied && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.3 }}
                  className="px-6 py-4 bg-slate-50 border-t border-slate-100"
                >
                  <div className="flex items-center justify-end gap-3">
                    <button
                      onClick={closeResolveModal}
                      className="px-4 py-2 text-sm font-medium text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-xl transition-all"
                    >
                      Cancel
                    </button>
                    {resolveResult.changes?.length > 0 && (
                      <motion.button
                        onClick={applyResolutionChanges}
                        disabled={applyingFix}
                        whileHover={{ scale: 1.02, y: -1 }}
                        whileTap={{ scale: 0.98 }}
                        className="flex items-center gap-2 px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold rounded-xl shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
                      >
                        {applyingFix ? (
                          <>
                            <Loader2 size={14} className="animate-spin" />
                            Applying...
                          </>
                        ) : (
                          <>
                            Apply {resolveResult.changes.length} Change{resolveResult.changes.length !== 1 ? "s" : ""}
                          </>
                        )}
                      </motion.button>
                    )}
                  </div>
                </motion.div>
              )}
            </motion.div>
          </div>
        )}
      </AnimatePresence>,
      document.body
    )}
    </motion.div>
  );
}