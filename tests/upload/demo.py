#!/usr/bin/env python3
# demo_upload_e2e.py
# Teste l'API d'upload multipart de bout en bout :
# - crée une session
# - présigne et envoie les parts
# - liste les parts
# - complète l'upload
# - récupère une URL de download propriétaire et lit quelques octets
# - génère un lien public /dl/{token} et vérifie la redirection
# - crée une 2e session (courte) et l'abandonne (abort)

import argparse
import os
import sys
import time
import tempfile
import hashlib
from typing import List, Dict, Any, Tuple, Optional

try:
    import requests
except ImportError:
    print("Le module 'requests' est requis. Installez-le avec: pip install requests", file=sys.stderr)
    sys.exit(1)


DEFAULT_API_KEY = "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ"


def human(n: int) -> str:
    u = ["B", "KiB", "MiB", "GiB", "TiB"]
    f = float(n)
    for unit in u:
        if f < 1024 or unit == u[-1]:
            return f"{f:.2f} {unit}"
        f /= 1024.0
    return f"{f:.2f} {u[-1]}"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def make_temp_file(size_mb: int = 16) -> Tuple[str, int]:
    fd, path = tempfile.mkstemp(prefix="upload-demo-", suffix=".bin")
    os.close(fd)
    size = size_mb * 1024 * 1024
    print(f"[+] Génération d’un fichier temporaire de test: {path} ({human(size)})")
    # Remplis avec des octets pseudo-aléatoires (rapide)
    with open(path, "wb") as f:
        remaining = size
        block = os.urandom(1024 * 1024)
        while remaining > 0:
            w = min(remaining, len(block))
            f.write(block[:w])
            remaining -= w
    return path, size


def chunk_iter(path: str, part_size: int):
    with open(path, "rb") as f:
        part_number = 1
        while True:
            data = f.read(part_size)
            if not data:
                break
            yield part_number, data
            part_number += 1


def api_post(base: str, path: str, api_key: str, **kwargs):
    url = base.rstrip("/") + path
    headers = kwargs.pop("headers", {})
    headers.setdefault("X-API-Key", api_key)
    r = requests.post(url, headers=headers, **kwargs)
    if not r.ok:
        raise RuntimeError(f"POST {path} -> {r.status_code} {r.text}")
    return r


def api_get(base: str, path: str, api_key: str, **kwargs):
    url = base.rstrip("/") + path
    headers = kwargs.pop("headers", {})
    headers.setdefault("X-API-Key", api_key)
    r = requests.get(url, headers=headers, **kwargs)
    if not r.ok:
        raise RuntimeError(f"GET {path} -> {r.status_code} {r.text}")
    return r


def test_abort_flow(base_url: str, api_key: str):
    print("\n[ABORT] Création d’une petite session à abandonner…")
    payload = {
        "filename": "abort-demo.bin",
        "content_type": "application/octet-stream",
        "size_hint": 1024,  # 1 KiB
    }
    r = api_post(base_url, "/files/sessions", api_key, json=payload)
    j = r.json()
    session_id = j["session_id"]
    file_id = j["file_id"]
    print(f"[ABORT] session_id={session_id} file_id={file_id}")

    # Abort
    r2 = api_post(base_url, f"/files/sessions/{session_id}/abort", api_key)
    print(f"[ABORT] Réponse: {r2.json()}")


def main():
    p = argparse.ArgumentParser(description="Test E2E de l'API d'upload multipart → MinIO")
    p.add_argument("--base-url", default="http://localhost:8000", help="Base URL de l'API FastAPI")
    p.add_argument("--api-key", default=os.getenv("SK_API_KEY", DEFAULT_API_KEY), help="Clé API (X-API-Key)")
    p.add_argument("--file", default=None, help="Chemin d’un fichier à téléverser (sinon, fichier temporaire)")
    p.add_argument("--part-size-mb", type=int, default=8, help="Taille d’une part en MiB (défaut 8)")
    p.add_argument("--inline", action="store_true", help="Tester le download en inline (sinon attachment)")
    args = p.parse_args()

    base_url = args.base_url.rstrip("/")
    api_key = args.api_key.strip()

    if not api_key or "." not in api_key:
        print("[-] Clé API invalide. Fournis --api-key ou SK_API_KEY.", file=sys.stderr)
        sys.exit(2)

    # Prépare le fichier
    if args.file:
        path = args.file
        if not os.path.isfile(path):
            print(f"[-] Fichier introuvable: {path}", file=sys.stderr)
            sys.exit(2)
        size = os.path.getsize(path)
        tmp_made = False
    else:
        path, size = make_temp_file(16)
        tmp_made = True

    print(f"[+] Fichier prêt: {path} ({human(size)})")
    digest = sha256_file(path)
    print(f"[+] SHA-256: {digest}")

    # 1) Créer la session
    payload = {
        "filename": os.path.basename(path),
        "content_type": "application/octet-stream",
        "size_hint": size,
    }
    print("\n[1] Création de la session…")
    r = api_post(base_url, "/files/sessions", api_key, json=payload)
    js = r.json()
    session_id = js["session_id"]
    file_id = js["file_id"]
    bucket = js["bucket"]
    object_key = js["object_key"]
    upload_id = js["upload_id"]
    print(f"[1] OK session_id={session_id} file_id={file_id}\n    s3://{bucket}/{object_key}\n    upload_id={upload_id}")

    # 2) Upload des parts via URLs présignées
    part_size = args.part_size_mb * 1024 * 1024
    parts: List[Dict[str, Any]] = []
    sent_bytes = 0

    print("\n[2] Upload des parts…")
    for part_number, data in chunk_iter(path, part_size):
        # a) présigner la part
        r2 = api_post(
            base_url,
            f"/files/sessions/{session_id}/sign-part",
            api_key,
            params={"part_number": part_number},
        )
        url = r2.json()["url"]

        # b) PUT direct vers S3/MinIO
        up = requests.put(url, data=data)
        if up.status_code not in (200, 201, 204):
            raise RuntimeError(f"PUT part {part_number} -> {up.status_code} {up.text}")

        etag = up.headers.get("ETag", "").strip('"')
        if not etag:
            # S3/MinIO doivent renvoyer ETag — sans ETag on ne peut pas compléter
            raise RuntimeError(f"ETag manquant sur la part {part_number}")
        parts.append({"ETag": etag, "PartNumber": part_number})
        sent_bytes += len(data)
        print(f"    - Part {part_number:>3} envoyée ({human(len(data))}), ETag={etag}")

    print(f"[2] Total envoyé: {human(sent_bytes)} en {len(parts)} parts")

    # 3) (Optionnel) Lister les parts reçues côté S3
    print("\n[3] Listing des parts (S3)…")
    r3 = api_get(base_url, f"/files/sessions/{session_id}/parts", api_key)
    listed = r3.json().get("parts", [])
    print(f"[3] Parts listées: {len(listed)}")

    # 4) Compléter l’upload
    print("\n[4] Complétion…")
    r4 = api_post(base_url, f"/files/sessions/{session_id}/complete", api_key, json={"parts": parts})
    comp = r4.json()
    print(f"[4] Réponse: {comp}")

    # 5) Récupérer une URL de download propriétaire et lire quelques octets
    disp = "inline" if args.inline else "attachment"
    print("\n[5] URL de download propriétaire…")
    r5 = api_get(base_url, f"/files/{file_id}/download", api_key, params={"disposition": disp})
    dl_url = r5.json()["url"]
    print(f"[5] URL: {dl_url}")

    # Lecture partielle (Range) pour éviter de tout rapatrier
    print("[5] Lecture de 16 octets (Range 0-15)…")
    head = {"Range": "bytes=0-15", "X-API-Key": api_key}
    dl = requests.get(dl_url, headers=head, stream=True)
    if dl.status_code not in (200, 206):
        raise RuntimeError(f"Download test a échoué: {dl.status_code}")
    data = dl.content
    print(f"[5] Octets lus: {len(data)} → {data[:8].hex()}…")

    # 6) Lien public time-boxed /dl/{token}
    print("\n[6] Lien public (share)…")
    r6 = api_post(base_url, f"/files/{file_id}/share", api_key, params={"minutes": 5})
    j6 = r6.json()
    public_link = j6["link"]
    print(f"[6] Lien: {public_link}")

    # Vérifier la redirection sans suivre (on s’attend à un 307/302 vers S3)
    print("[6] Vérification de la redirection du lien public…")
    pub = requests.get(base_url.rstrip("/") + public_link if public_link.startswith("/") else public_link,
                       allow_redirects=False)
    if pub.status_code not in (302, 303, 307, 308):
        raise RuntimeError(f"Lien public inattendu: {pub.status_code} {pub.text}")
    location = pub.headers.get("Location")
    print(f"[6] Redirige vers: {location}")

    # (Optionnel) HEAD sur l’URL S3 cible
    if location:
        h = requests.head(location)
        print(f"[6] HEAD S3 -> {h.status_code}, Content-Length={h.headers.get('Content-Length')}")

    # 7) Scénario abort sur une autre session
    test_abort_flow(base_url, api_key)

    print("\n[✓] Test E2E terminé avec succès.")


if __name__ == "__main__":
    try:
        main()
    finally:
        pass
