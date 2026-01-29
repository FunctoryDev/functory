# apis/modal_adapter.py
from typing import Dict, Any

def transform_payload(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Remappe le body normalisé Functory -> schéma attendu par ton endpoint Modal.
    Par défaut: passthrough.
    Ex: return {"bundle_b64": body["bundle_zip_b64"], "entry": body["entrypoint"], "args": body.get("main_args", []), "kwargs": body.get("main_kwargs", {})}
    """
    return body
