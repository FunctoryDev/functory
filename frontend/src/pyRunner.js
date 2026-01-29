// pyRunner.js — robust v3 (multi-file aware)
// -----------------------------------------------------------------------------
// Lightweight Pyodide loader & runner (no npm deps, CDN).
// Exposes: ensurePyodide(), runPythonInBrowser({...})
//
// runPythonInBrowser options:
// - code : string Python. (fallback si pas d'entryPath) — peut définir def main(inputs) ou main(**inputs).
// - inputs : objet JS -> dict Python.
// - files : { "path/to/file.py": "content", ... }  // NEW: tous les fichiers du workspace
// - entryPath : "main.py"                           // NEW: fichier principal à exécuter depuis /work
// - packages : packages PyPI via micropip (pure-python).
// - pyodidePackages : packages précompilés Pyodide (ex: "numpy").
// - timeoutSec, onStdout, onStderr, maxOutputBytes, resetOnTimeout
// - Retourne { stdout, stderr, result, error }.
// -----------------------------------------------------------------------------

const PYODIDE_VERSION = "0.25.1";
const PYODIDE_BASE =
  (globalThis.PYODIDE_BASE && String(globalThis.PYODIDE_BASE).replace(/\/+$/, "") + "/") ||
  `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

let _pyodideReady = null;

export async function ensurePyodide() {
  if (globalThis.__pyodide) return globalThis.__pyodide;
  if (_pyodideReady) return _pyodideReady;

  // Déjà chargé ?
  if (typeof globalThis.loadPyodide === "function") {
    _pyodideReady = globalThis
      .loadPyodide({ indexURL: PYODIDE_BASE })
      .then((py) => (globalThis.__pyodide = py));
    return _pyodideReady;
  }

  _pyodideReady = new Promise((resolve, reject) => {
    const onError = () => reject(new Error("Failed loading pyodide.js"));
    const onLoad = async () => {
      try {
        if (typeof globalThis.loadPyodide !== "function") {
          throw new Error("pyodide.js loaded but `loadPyodide` is missing");
        }
        const py = await globalThis.loadPyodide({ indexURL: PYODIDE_BASE });
        globalThis.__pyodide = py;
        resolve(py);
      } catch (e) {
        reject(e);
      }
    };

    let s = document.querySelector('script[data-pyodide]');
    if (!s) {
      s = document.createElement("script");
      s.src = PYODIDE_BASE + "pyodide.js";
      s.async = true;
      s.setAttribute("data-pyodide", "1");
      document.head.appendChild(s);
    }
    s.addEventListener("load", onLoad, { once: true });
    s.addEventListener("error", onError, { once: true });
  });

  return _pyodideReady;
}

// --------------------- utils JS ---------------------
function normalizeNewlines(s) {
  return String(s ?? "").replace(/\r\n/g, "\n");
}
function safeJSONStringify(value) {
  return JSON.stringify(value, (_, v) => {
    if (typeof v === "bigint") return v.toString();
    if (typeof v === "function" || typeof v === "undefined") return null;
    return v;
  });
}
function isPlainObject(x) {
  return x && typeof x === "object" && !Array.isArray(x);
}

// --------------------- runner -----------------------
/**
 * @param {Object} opts
 * @returns Promise<{ stdout: string, stderr: string, result: any, error: string|null }>
 */
export async function runPythonInBrowser({
  code,
  inputs = {},
  files = undefined,        // NEW
  entryPath = undefined,    // NEW
  packages = [],
  pyodidePackages = [],
  timeoutSec = 0,
  onStdout,
  onStderr,
  maxOutputBytes = 1_000_000,
  resetOnTimeout = false,
} = {}) {
  if ((!code || typeof code !== "string") && !entryPath) {
    throw new Error("runPythonInBrowser: provide `code` (string) or `entryPath` with `files`.");
  }

  const py = await ensurePyodide();

  // Streaming callbacks accessibles via `import js`
  if (typeof onStdout === "function") {
    globalThis.___emit_stdout = (s) => { try { onStdout(String(s ?? "")); } catch {} };
  } else delete globalThis.___emit_stdout;

  if (typeof onStderr === "function") {
    globalThis.___emit_stderr = (s) => { try { onStderr(String(s ?? "")); } catch {} };
  } else delete globalThis.___emit_stderr;

  // Packages Pyodide précompilés
  let installNotes = "";
  if (pyodidePackages && pyodidePackages.length) {
    try {
      await py.loadPackage(pyodidePackages);
    } catch (e) {
      const msg = `Pyodide package load failed (${pyodidePackages.join(", ")}): ${e?.message || e}`;
      console.warn(msg);
      if (onStderr) onStderr(msg + "\n");
      installNotes += msg + "\n";
    }
  }

  // Packages PyPI via micropip
  if (packages && packages.length) {
    try {
      await py.loadPackage("micropip");
      const installBlock = `
import micropip
await micropip.install(${safeJSONStringify(packages)})
`;
      await py.runPythonAsync(installBlock);
    } catch (e) {
      const msg = `micropip install failed (${packages.join(", ")}): ${e?.message || e}`;
      console.warn(msg);
      if (onStderr) onStderr(msg + "\n");
      installNotes += msg + "\n";
    }
  }

  // ---------- NEW: préparer /work avec tous les fichiers ----------
  // On écrit les fichiers AVANT d'exécuter le code Python
  if (files && isPlainObject(files)) {
    const FS = py.FS;

    // helpers
    const ensureDirs = (fullPath) => {
      const parts = String(fullPath).split("/").filter(Boolean);
      let cur = "/";
      for (let i = 0; i < parts.length - 1; i++) {
        cur += (cur.endsWith("/") ? "" : "/") + parts[i];
        try { FS.mkdir(cur); } catch {}
      }
    };
    const writeFile = (path, content) => {
      ensureDirs(path);
      FS.writeFile(path, normalizeNewlines(content ?? ""), { encoding: "utf8" });
    };

    // reset /work
    try { FS.rmdir("/work"); } catch {}
    try { FS.mkdir("/work"); } catch {}

    // write every file under /work
    const paths = Object.keys(files);
    for (const p of paths) {
      const norm = ("/work/" + String(p)).replace(/\/{2,}/g, "/");
      writeFile(norm, files[p]);
    }

    // Ajouter __init__.py vides dans chaque dossier qui contient au moins un .py
    const pkgDirs = new Set();
    for (const p of paths) {
      if (p.endsWith(".py")) {
        const parts = p.split("/").slice(0, -1);
        let acc = "";
        for (const part of parts) {
          acc = acc ? acc + "/" + part : part;
          pkgDirs.add(acc);
        }
      }
    }
    for (const d of pkgDirs) {
      const initPath = "/work/" + d.replace(/\/+$/, "") + "/__init__.py";
      try { FS.stat(initPath); }
      catch { writeFile(initPath, ""); }
    }

    // si entryPath n'est pas fourni mais code est présent:
    // on peut écrire le code dans /work/__scratch__.py pour garder la même mécanique si besoin
    if (!entryPath && code && typeof code === "string") {
      try { writeFile("/work/__scratch__.py", code); } catch {}
    }
  }

  // ---------- programme Python pilote ----------
  const source = normalizeNewlines(code || "");
  // JSON text that we'll decode in Python using json.loads(...)
  const sourceJSON  = safeJSONStringify(source);
  const inputsJSON = safeJSONStringify(inputs ?? {});
  const entryJSON  = safeJSONStringify(
    entryPath ? ("/work/" + String(entryPath)).replace(/\/{2,}/g, "/") : null
  );

  const program = `
import sys, os, json, traceback, inspect, asyncio, warnings, runpy

__JS_INSTALL_NOTES__ = ${safeJSONStringify(installNotes)}
__MAX_STDOUT__ = int(${Math.max(1, Number(maxOutputBytes) | 0)})
__MAX_STDERR__ = int(${Math.max(1, Number(maxOutputBytes) | 0)})

# buffers + tee (avec troncature)
stdout_buf, stderr_buf = [], []
_sys_stdout, _sys_stderr = sys.stdout, sys.stderr

class _Tee:
    def __init__(self, emit, buf, cap):
        self.emit, self.buf, self.cap = emit, buf, int(cap)
        self.len, self.truncated = 0, False
    def write(self, s):
        if not s: return 0
        rem = self.cap - self.len
        if rem <= 0:
            self.truncated = True
            return len(s)
        chunk = s[:rem]
        self.buf.append(chunk)
        self.len += len(chunk)
        if self.emit:
            try: self.emit(chunk)
            except Exception: pass
        if len(chunk) < len(s):
            self.truncated = True
        return len(s)
    def flush(self): pass

try:
    # branchement streaming
    try:
        import js
        _emit_out = getattr(js, "___emit_stdout", None)
        _emit_err = getattr(js, "___emit_stderr", None)
    except Exception:
        _emit_out = _emit_err = None

    sys.stdout = _Tee(_emit_out, stdout_buf, __MAX_STDOUT__)
    sys.stderr = _Tee(_emit_err, stderr_buf, __MAX_STDERR__)

    def _showwarning(message, category, filename, lineno, file=None, line=None):
        try: sys.stderr.write(f"{category.__name__}: {message}\\n")
        except Exception: pass
    warnings.showwarning = _showwarning

    if __JS_INSTALL_NOTES__:
        try: sys.stderr.write(__JS_INSTALL_NOTES__)
        except Exception: pass

    # --- NEW: préparer sys.path et cwd ---
    try:
        if "/work" not in sys.path:
            sys.path.insert(0, "/work")
        os.chdir("/work")
    except Exception:
        pass

    inputs = json.loads(${JSON.stringify(inputsJSON)})
    result = None

    error = None

    # --- NEW: two execution modes ---
    __entry = json.loads(${JSON.stringify(entryJSON)})
    if __entry is not None:
        # Exécuter un fichier (workspace multi)
        try:
            g = runpy.run_path(__entry, run_name="__main__")
            if "main" in g and callable(g["main"]):
                _maybe = None
                try:
                    if isinstance(inputs, dict):
                        _maybe = g["main"](**inputs)
                    else:
                        _maybe = g["main"](inputs)
                except TypeError:
                    _maybe = g["main"](inputs)
                if inspect.isawaitable(_maybe):
                    _maybe = await _maybe
                result = _maybe
        except Exception:
            error = traceback.format_exc()
    else:
        try:
            _src = json.loads(${JSON.stringify(sourceJSON)})
            _code = compile(_src, "<user_code>", "exec")
            _g = globals()
            exec(_code, _g, _g)

            if 'main' in _g and callable(_g['main']):
                _maybe = None
                try:
                    if isinstance(inputs, dict):
                        _maybe = _g['main'](**inputs)
                    else:
                        _maybe = _g['main'](inputs)
                except TypeError:
                    _maybe = _g['main'](inputs)

                if inspect.isawaitable(_maybe):
                    _maybe = await _maybe
                result = _maybe
        except Exception:
            error = traceback.format_exc()

except Exception:
    error = traceback.format_exc()
finally:
    try:
        tee_out = sys.stdout; tee_err = sys.stderr
        sys.stdout, sys.stderr = _sys_stdout, _sys_stderr
        if getattr(tee_out, "truncated", False):
            stdout_buf.append("\\n[[TRUNCATED]]\\n")
        if getattr(tee_err, "truncated", False):
            stderr_buf.append("\\n[[TRUNCATED]]\\n")
    except Exception:
        sys.stdout, sys.stderr = _sys_stdout, _sys_stderr

out = {
    "stdout": "".join(stdout_buf),
    "stderr": "".join(stderr_buf),
    "result": result if "result" in locals() else None,
    "error": error if "error" in locals() else None,
}
_json = json.dumps(out, default=str)
`;

  const runPromise = (async () => {
    const outStr = await py.runPythonAsync(program + "\n_json");
    return JSON.parse(String(outStr || "{}"));
  })();

  if (timeoutSec && timeoutSec > 0) {
    const timeout = new Promise((_, rej) =>
      setTimeout(() => rej(new Error(`Execution timed out after ${timeoutSec}s`)), timeoutSec * 1000)
    );
    try {
      return await Promise.race([runPromise, timeout]);
    } catch (e) {
      if (resetOnTimeout) {
        try { delete globalThis.__pyodide; _pyodideReady = null; } catch {}
      }
      return { stdout: "", stderr: String(e?.message || e), result: null, error: String(e?.message || e) };
    }
  }

  try {
    return await runPromise;
  } catch (e) {
    return { stdout: "", stderr: String(e?.message || e), result: null, error: String(e?.message || e) };
  }
}
