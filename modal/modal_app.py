# modal_app.py
import sys, os, runpy, tempfile, shutil, subprocess
from pathlib import Path
import modal

app = modal.App("example-code-runner")

def _exec(code: str, reqs_line: str):
    tmp = tempfile.mkdtemp(prefix="modal-run-")
    try:
        script = Path(tmp) / "script.py"
        script.write_text(code, encoding="utf-8")

        if reqs_line and reqs_line.strip():
            site = Path(tmp) / "site"
            site.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, "-m", "pip", "install",
                "--no-input", "--disable-pip-version-check",
                "--target", str(site),
                *reqs_line.split()
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if r.returncode != 0:
                return {"ok": False, "error": f"pip failed: {r.stderr or r.stdout}"}
            sys.path.insert(0, str(site))

        sys.path.insert(0, tmp)
        ns = runpy.run_path(str(script), run_name="__main__")
        return {"ok": True, "function_return": ns.get("result", ns)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# Images par version Python
img_py312 = modal.Image.from_registry("python:3.12-slim").pip_install("pip==24.2","setuptools","wheel")
img_py311 = modal.Image.from_registry("python:3.11-slim").pip_install("pip==24.2","setuptools","wheel")
img_py310 = modal.Image.from_registry("python:3.10-slim").pip_install("pip==24.2","setuptools","wheel")

@app.function(image=img_py312, timeout=60*15)
def run_script_py312(code: str, requirements_line: str = ""):
    return _exec(code, requirements_line)

@app.function(image=img_py311, timeout=60*15)
def run_script_py311(code: str, requirements_line: str = ""):
    return _exec(code, requirements_line)

@app.function(image=img_py310, timeout=60*15)
def run_script_py310(code: str, requirements_line: str = ""):
    return _exec(code, requirements_line)
