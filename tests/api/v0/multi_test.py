#!/usr/bin/env python3
# multi_test.py — Tests v0 (nouveau schéma)
# - Auth:      X-API-Key: <prefix>.<secret>
# - Search:    GET  /v0/functions/search?q=...
# - Manifest:  GET  /v0/functions/{slug_or_id}/manifest
# - Run:       POST /v0/functions/{slug_or_id}/run  { inputs, exec_seconds, stream }
# - RunStatus: GET  /v0/runs/{run_id}
# - Upload:    POST /v0/files/upload  (multipart/form-data)
#
# Astuce: on force stream=False pour recevoir un JSON (sinon la gateway peut faire du SSE).

import os
import json
import time
import tempfile
import requests
from typing import Any, Dict, Optional, Tuple, List

# ================== CONFIG ==================
API_V0 = os.getenv("API_V0", "http://localhost:8000/v0").rstrip("/")
API_KEY = os.getenv("API_KEY", "2fd7a5ae.l3fhhfcDdu0wKiFZdGkq3BZwuvjOTs2s-QK1qD6UxXs")

# (optionnel) cible explicite
FN_SLUG_OR_ID: Optional[str] = os.getenv("FN_SLUG_OR_ID") or None

# Requêtes de recherche
SEARCH_QUERIES: List[str] = ["echo", "test", "demo", "hello", "sample", "functory"]

# Démo recherche (configurable via env)
SEARCH_DEMO_QUERY: str = os.getenv("SEARCH_DEMO_QUERY", "image")
SEARCH_DEMO_LIMIT: int = int(os.getenv("SEARCH_DEMO_LIMIT", "8"))

# Corps d'exécution — NOUVEAU SCHÉMA
# "inputs" dépend de la fonction; on laisse vide par défaut
RUN_BODY: Dict[str, Any] = {
    "inputs": {},        # ex: {"text": "Hello", "repeat": 2}
    "exec_seconds": 2,
    "stream": False      # False => on s'attend à une réponse JSON
}
# ============================================

def j(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)[:2000]
    except Exception:
        return str(obj)

def _short(s: Optional[str], maxlen: int = 24) -> str:
    if s is None:
        return ""
    s = str(s)
    return s if len(s) <= maxlen else s[: maxlen - 1] + "…"

def _pick_best(item: Dict[str, Any], keys: List[str]) -> Optional[str]:
    for k in keys:
        v = item.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return None

class V0Tester:
    def __init__(self) -> None:
        self.base = API_V0
        self.s = requests.Session()
        self.s.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-API-Key": API_KEY,
        })
        print(f"[v0] using base: {self.base}")

    def _req(
        self,
        method: str,
        path: str,
        *,
        params=None,
        json_body=None,
        extra_headers: Optional[Dict[str, str]] = None,
        timeout=30
    ) -> Tuple[bool, Any, int, Optional[str]]:
        if not path.startswith("/"):
            path = "/" + path
        url = f"{self.base}{path}"

        headers = dict(self.s.headers)
        if extra_headers:
            # Retirer explicitement certaines clés si la valeur est None
            for k, v in list(extra_headers.items()):
                if v is None and k in headers:
                    headers.pop(k, None)
            headers.update({k: v for k, v in extra_headers.items() if v is not None})

        try:
            r = self.s.request(method, url, params=params, json=json_body, headers=headers, timeout=timeout)
        except Exception as e:
            return False, {"error": str(e)}, 0, "request_error"

        ctype = (r.headers.get("content-type") or "").lower()
        if "application/json" in ctype:
            try:
                data = r.json()
            except Exception:
                data = r.text
        else:
            data = r.text

        ok = 200 <= r.status_code < 300
        return ok, data, r.status_code, None

    # 1) Tokens
    def test_tokens(self):
        print("\n[1] GET /v0/me/tokens")
        ok, data, code, _ = self._req("GET", "/me/tokens")
        if not isinstance(data, dict):
            print("  ⚠️ Réponse non-JSON (HTML ?).")
        print(("  ✅" if ok else "  ❌"), code, "\n  ↳", j(data))
        return ok, data

    # 2) Search (nouvel output: query/total/items) — renvoie bool + picked
    def test_search(self, query: str, limit: int = 10):
        print(f"\n[2] GET /v0/functions/search?q={query}")
        ok, data, code, _ = self._req("GET", "/functions/search", params={"q": query, "limit": limit})
        if not ok:
            print("  ❌", code, "\n  ↳", j(data))
            return False, None
        if not isinstance(data, dict):
            print("  ⚠️ Non-JSON (probablement frontend HTML).")
            return False, None

        items = (data or {}).get("items") or []
        total = (data or {}).get("total")
        print("  ✅", code, f"total={total}, items={len(items)}")
        if items:
            print("  ↳ first:", j(items[0]))
            picked = items[0].get("slug") or items[0].get("id") or items[0].get("function_id")
            return True, picked
        return True, None

    # 2bis) Étape démo: simuler une recherche et AFFICHER le résultat sous forme de tableau lisible
    def step_search_demo(self, query: str, limit: int = 8) -> List[Dict[str, Any]]:
        print(f"\n[2bis] SEARCH DEMO — /v0/functions/search?q={query}&limit={limit}")
        ok, data, code, _ = self._req("GET", "/functions/search", params={"q": query, "limit": limit})
        if not ok or not isinstance(data, dict):
            print(("  ❌" if not ok else "  ⚠️"), code, "\n  ↳", j(data))
            return []

        items: List[Dict[str, Any]] = list((data or {}).get("items") or [])
        total = (data or {}).get("total")
        print(f"  ✅ {code} — total={total}, showing up to {len(items)} item(s)")

        # Préparer une table propre : rank | id | slug | title | visibility
        header = f"    {'#':>2}  {'id':<14}  {'slug':<24}  {'title':<28}  {'vis':<8}"
        print(header)
        print("    " + "-" * (len(header) - 4))
        for i, it in enumerate(items, 1):
            _id = _pick_best(it, ["id", "function_id"])
            _slug = _pick_best(it, ["public_slug", "slug", "path"]) or ""
            _title = _pick_best(it, ["title", "display_name", "name"]) or ""
            _vis = str(it.get("visibility") or "")
            print(f"    {i:>2}  {_short(_id, 14):<14}  {_short(_slug, 24):<24}  {_short(_title, 28):<28}  {_short(_vis, 8):<8}")

        # Retourne la liste brute si tu veux l'exploiter ensuite
        return items

    # 3) Manifest (inchangé côté usage)
    def test_manifest(self, fn: str):
        print(f"\n[3] GET /v0/functions/{fn}/manifest")
        ok, data, code, _ = self._req("GET", f"/functions/{fn}/manifest")
        print(("  ✅" if ok else "  ❌"), code, "\n  ↳", j(data))
        return ok, data

    # 4) Run (NOUVEAU SCHÉMA: inputs/exec_seconds/stream)
    def test_run(self, fn: str, run_body: Optional[Dict[str, Any]] = None):
        body = run_body or RUN_BODY
        print(f"\n[4] POST /v0/functions/{fn}/run  (stream={body.get('stream')})")
        ok, data, code, _ = self._req("POST", f"/functions/{fn}/run", json_body=body)
        note = " (gateway not wired?)" if code == 501 else ""
        print(("  ✅" if ok else "  ⚠️" if code in (401,403,404,409,422,501) else "  ❌"), code, note, "\n  ↳", j(data))

        run_id = None
        if isinstance(data, dict):
            # Try common keys
            run_id = data.get("run_id") or data.get("id") or data.get("run", {}).get("id")
            if run_id:
                print(f"  🆔 Run ID: {run_id}")
        return ok, data, run_id

    # 5) Upload d’un fichier aléatoire de 10 Mo (multipart -> /v0/files/upload)
    def test_upload_random_10mb(self):
        print("\n[5] POST /v0/files/upload  (multipart 10 MiB)")
        # Crée un fichier temporaire de 10 MiB avec contenu aléatoire
        tmp_path = None
        fh = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="v0_upload_", suffix=".bin")
            with os.fdopen(fd, "wb") as tmpf:
                size = 10 * 1024 * 1024  # 10 MiB
                # Écrit en 1 bloc (10 MiB) — OK pour un test local
                import os as _os
                tmpf.write(_os.urandom(size))
                tmpf.flush()

            url = f"{self.base}/files/upload"

            # IMPORTANT: ne PAS envoyer 'Content-Type: application/json'
            # On n'utilise PAS la session self.s ici pour éviter l'en-tête global Content-Type
            headers = {
                "Accept": "application/json",
                "X-API-Key": API_KEY,
            }

            data = {
                "asset_kind": "user_upload",
                "target_bucket": "tmp",
                "part_size_mb": "8",  # force multipart (8 MiB + 2 MiB)
                # "make_share_link_minutes": "2",  # décommente pour tester un lien public time-boxé
            }

            fh = open(tmp_path, "rb")
            files = {
                "file": (os.path.basename(tmp_path), fh, "application/octet-stream"),
            }

            r = requests.post(url, headers=headers, data=data, files=files, timeout=300)
            ctype = (r.headers.get("content-type") or "").lower()
            if "application/json" in ctype:
                try:
                    resp = r.json()
                except Exception:
                    resp = r.text
            else:
                resp = r.text

            ok = 200 <= r.status_code < 300
            print(("  ✅" if ok else "  ❌"), r.status_code, "\n  ↳", j(resp))

            # Optionnel: si on veut vérifier la lecture, on peut suivre download_url si présent
            if ok and isinstance(resp, dict) and resp.get("download_url"):
                try:
                    dl = requests.get(resp["download_url"], headers={"X-API-Key": API_KEY}, stream=True, timeout=60)
                    print("  ↳ download_url check:", "✅" if dl.status_code == 200 else f"❌ ({dl.status_code})")
                    dl.close()
                except Exception as e:
                    print("  ↳ download_url check: ⚠️", str(e))

            return ok, resp

        finally:
            # Ferme le handle si ouvert
            try:
                if fh and not fh.closed:
                    fh.close()
            except Exception:
                pass
            # Supprime le fichier local pour ne pas polluer l'espace disque
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                    print("  🧹 fichier temporaire supprimé")
                except Exception as e:
                    print("  ⚠️ impossible de supprimer le fichier temporaire:", e)

    # 6) Run status (nouvelle route)
    def test_run_status(self, run_id: str):
        print(f"\n[6] GET /v0/runs/{run_id}")
        ok, data, code, _ = self._req("GET", f"/runs/{run_id}")
        print(("  ✅" if ok else "  ❌"), code, "\n  ↳", j(data))
        return ok, data


def main():
    t = V0Tester()

    # 1) Tokens
    t.test_tokens()

    # 2bis) Démo de recherche lisible (table) avec une requête représentative
    demo_items = t.step_search_demo(SEARCH_DEMO_QUERY, limit=SEARCH_DEMO_LIMIT)

    # 2) Choisir une fonction cible
    target = os.getenv("FN_SLUG_OR_ID") or None
    if not target:
        # Si la démo a renvoyé des items, on prend le premier slug/ID
        if demo_items:
            first = demo_items[0]
            target = first.get("slug") or first.get("public_slug") or first.get("id") or first.get("function_id")
            if target:
                print("  → Selected function from demo:", target)

    if not target:
        # Sinon on tente la boucle historique des requêtes
        for q in SEARCH_QUERIES:
            ok, picked = t.test_search(q, limit=10)
            if picked:
                target = picked
                print("  → Selected function:", target)
                break

    if not target:
        print("\n⛔ Aucune fonction trouvée. Manifest/Run sautés.")
    else:
        # 3) Manifest
        t.test_manifest(target)

        # 4) Run (avec le nouveau schéma de body tel qu'utilisé par ce test)
        ok, data, run_id = t.test_run(target, run_body=RUN_BODY)

        # 6) (optionnel) Lire l'état du run si on a un run_id
        if run_id:
            # petit délai éventuel si la persistence est asynchrone
            time.sleep(0.5)
            t.test_run_status(run_id)

    # 5) Upload multipart 10 MiB (indépendant du run)
    # t.test_upload_random_10mb()


if __name__ == "__main__":
    main()
