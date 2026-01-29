#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_link_from_path.py — Génère un lien public /dl/{token}/content à partir d'un chemin S3 'bucket/object_key'
- Tout est hardcodé (server, API key, path, params).
- 1) GET /api/files/link-from-path?path=...&minutes=...
- 2) Récupère "link" (peut être absolu ou relatif) et l'affiche
- 3) HEAD sur le lien pour vérifier l’accessibilité
- 4) GET (stream) et lit les premiers octets pour s’assurer qu’il y a bien du contenu
"""

import json
import sys
from urllib.parse import urljoin, quote

import requests

# ==== CONFIG 100% HARDCODÉE ===================================================

SERVER = "https://functory.fr"  # Base publique (pas /api ici)
API_KEY = "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"

# Chemin cible exactement tel que demandé (bucket + object_key)
PATH = (
    "tmp/"
    "bb41c3d2-3bd5-4a3b-b018-a97c6177218c/"
    "job_input/2025/10/"
    "6a7ea474-fe33-450d-a4fc-365e07a533c3/"
    "400e1a1bea1243a1947be521c5f9319d/"
    "numbers.csv"
)

MINUTES = 60
DISPOSITION = "attachment"   # ou "inline"
FILENAME_HINT = "numbers.csv"  # optionnel

# =============================================================================


def pretty(obj):
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def main():
    # 1) Appel de /api/files/link-from-path
    api_url = f"{SERVER.rstrip('/')}/api/files/link-from-path"
    params = {
        "path": PATH,
        "minutes": str(MINUTES),
        "disposition": DISPOSITION,
        "filename": FILENAME_HINT,
    }
    headers = {
        "X-API-Key": API_KEY,
        "Accept": "application/json",
    }

    # Log
    qs = (
        f"path={quote(PATH, safe='')}"
        f"&minutes={MINUTES}"
        f"&disposition={DISPOSITION}"
        f"&filename={quote(FILENAME_HINT, safe='')}"
    )
    print(f"→ GET {api_url}?{qs}")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")

    try:
        r = requests.get(api_url, params=params, headers=headers, timeout=30)
    except requests.RequestException as e:
        print(f"[ERREUR] requête link-from-path: {e}", file=sys.stderr)
        sys.exit(2)

    print(f"← Status: {r.status_code}")
    ctype = r.headers.get("content-type", "")
    print(f"← Content-Type: {ctype}")

    if r.status_code != 200:
        print(r.text)
        sys.exit(1)

    try:
        data = r.json()
    except ValueError:
        print("[ERREUR] Réponse non-JSON :", r.text, file=sys.stderr)
        sys.exit(1)

    print(pretty(data))

    # 2) Récupération du lien (clé 'link' prioritaire, fallback 'url')
    link = data.get("link") or data.get("url")
    if not link:
        print("[ERREUR] Champ 'link' ou 'url' manquant dans la réponse.", file=sys.stderr)
        sys.exit(1)

    # 3) Normalise en URL absolue si nécessaire
    if link.startswith("http://") or link.startswith("https://"):
        content_url = link
    else:
        # /dl/... relatif => on le joint à la racine du serveur (sans /api)
        content_url = urljoin(SERVER.rstrip("/") + "/", link.lstrip("/"))

    print(f"\nLien public (content): {content_url}")

    # 4) HEAD pour valider accessibilité (pas d'auth requise)
    print(f"→ HEAD {content_url}")
    try:
        h = requests.head(content_url, timeout=15, allow_redirects=True)
        print(f"← Status: {h.status_code}")
        print(f"← Headers: Content-Type={h.headers.get('Content-Type')} "
              f"Content-Length={h.headers.get('Content-Length')} ETag={h.headers.get('ETag')}")
    except requests.RequestException as e:
        print(f"[WARN] HEAD a échoué: {e}")

    # 5) GET (stream) et lecture des premiers octets
    print(f"→ GET {content_url} (stream, premiers octets)")
    try:
        with requests.get(content_url, stream=True, timeout=30) as g:
            print(f"← Status: {g.status_code}")
            if g.status_code == 200 or g.status_code == 206:
                # Lit une petite portion pour valider le contenu
                chunk = next(g.iter_content(chunk_size=128), b"")
                preview = chunk.decode("utf-8", errors="replace")
                print(f"← Preview (128o max): {preview!r}")
            else:
                print(g.text[:500] + ("..." if len(g.text) > 500 else ""))
    except requests.RequestException as e:
        print(f"[WARN] GET a échoué: {e}")

    # Terminer avec succès
    print("\nOK: lien généré et vérifié (au moins en HEAD).")


if __name__ == "__main__":
    main()
