# run_modal_test.py
import os, json

# Charge .env si présent
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Normalise tes variables d’auth
if not os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_token_id"):
    os.environ["MODAL_TOKEN_ID"] = os.environ["MODAL_token_id"].strip('"\'')

if not os.getenv("MODAL_TOKEN_SECRET") and os.getenv("MODAL_token_secret"):
    os.environ["MODAL_TOKEN_SECRET"] = os.environ["MODAL_token_secret"].strip('"\'')

# Environnement Modal
env = os.getenv("FUNCTORY_MODAL_ENV") or os.getenv("MODAL_ENVIRONMENT") or "main"
os.environ["MODAL_ENVIRONMENT"] = env

import modal

APP = os.getenv("FUNCTORY_MODAL_APP", "example-code-runner")

# -------- API simple --------
def run_remote(code: str, requirements: list[str], python_version: str = "3.12"):
    """
    requirements: liste pinée, ex: ["requests==2.32.3", "numpy==2.1.2"]
    python_version: "3.12" | "3.11" | "3.10"
    """
    func_by_py = {
        "3.12": "run_script_py312",
        "3.11": "run_script_py311",
        "3.10": "run_script_py310",
    }
    fn_name = func_by_py.get(python_version)
    if not fn_name:
        raise ValueError(f"python_version non supportée: {python_version}")

    reqs_line = " ".join(requirements or [])
    fn = modal.Function.from_name(APP, fn_name)
    return fn.remote(code, reqs_line)

# -------- Exemple d’usage --------
if __name__ == "__main__":
    code = """
import sys, requests
def main():
    # prouve que requests est bien installé et que la version de Python est celle demandée
    return {"py": sys.version.split()[0], "requests": requests.__version__}
result = main()
"""d
    res = run_remote(
        code=code,
        requirements=["requests==2.32.3"],
        python_version="3.12",
    )
    print(json.dumps({"ok": True, "env": env, "return": res}, ensure_ascii=False, indent=2))
