"""
demo.py — script de test des endpoints de l'Upload API (multipart proxy → MinIO).

Usage rapide :
  python demo.py --base-url http://localhost:8811 --file ./gros_fichier.bin --object uploads/demo.bin --part-size-mb 8

Sans --file, le script génère un fichier temporaire aléatoire (~16 MiB) et le téléverse.
"""

import argparse
import os
import sys
import time
import tempfile
import hashlib
from datetime import datetime
from typing import List, Dict, Any, Tuple

try:
    import requests
except ImportError:
    print("Le module 'requests' est requis. Installez-le avec: pip install requests", file=sys.stderr)
    sys.exit(1)


def human(n: int) -> str:
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if n < 1024 or unit == "TiB":
            return f"{n:.2f} {unit}"
        n /= 1024.0
    return f"{n:.2f} B"


def get_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Demo client pour l'Upload API (multipart).")
    p.add_argument("--base-url", default=os.environ.get("UPLOAD_API_BASE_URL", "http://localhost:8811").rstrip("/"),
                   help="Base URL de l'API (défaut: http://localhost:8811)")
    p.add_argument("--file", "-f", default=None, help="Chemin du fichier à uploader. Si omis, un fichier temporaire est généré (~16 MiB).")
    p.add_argument("--object", "-o", dest="object_name", default=None, help="Nom d'objet (clé) dans le bucket (ex: user42/demo.bin).")
    p.add_argument("--part-size-mb", type=int, default=int(os.environ.get("PART_SIZE_MB", "8")),
                   help="Taille d'une part en MiB (>= 5 MiB, défaut: 8)")
    p.add_argument("--timeout", type=int, default=120, help="Timeout HTTP (secondes)")
    p.add_argument("--abort", action="store_true", help="Déclencher un abort au lieu du complete (test).")
    return p.parse_args()


def healthz(base_url: str, timeout: int) -> Dict[str, Any]:
    r = requests.get(f"{base_url}/healthz", timeout=timeout)
    r.raise_for_status()
    return r.json()


def initiate_upload(base_url: str, object_name: str, content_type: str, total_size: int, timeout: int) -> str:
    payload = {
        "object_name": object_name,
        "content_type": content_type or "application/octet-stream",
        "total_size": total_size
    }
    r = requests.post(f"{base_url}/multipart/initiate", json=payload, timeout=timeout)
    if not r.ok:
        # Aide au debug : retourne corps d'erreur serveur
        sys.stderr.write(f"[!] initiate HTTP {r.status_code}\n{r.text}\n")
        r.raise_for_status()
    data = r.json()
    if "uploadId" not in data:
        raise RuntimeError(f"Réponse inattendue à initiate: {data}")
    return data["uploadId"]


def upload_part(base_url: str, object_name: str, upload_id: str, part_number: int, blob: bytes, is_last: bool, timeout: int) -> Tuple[str, int]:
    params = {
        "object_name": object_name,
        "upload_id": upload_id,
        "part_number": part_number,
        "is_last": 1 if is_last else 0,
    }
    r = requests.put(f"{base_url}/multipart/part", params=params, data=blob, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    etag = data.get("etag")
    if not etag:
        raise RuntimeError(f"ETag manquant sur part {part_number}: {data}")
    size = int(data.get("bytes", len(blob)))
    return etag, size


def complete_upload(base_url: str, object_name: str, upload_id: str, parts: List[Dict[str, Any]], timeout: int) -> Dict[str, Any]:
    payload = {
        "object_name": object_name,
        "upload_id": upload_id,
        "parts": parts
    }
    r = requests.post(f"{base_url}/multipart/complete", json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


def abort_upload(base_url: str, object_name: str, upload_id: str, timeout: int) -> Dict[str, Any]:
    payload = {
        "object_name": object_name,
        "upload_id": upload_id
    }
    r = requests.post(f"{base_url}/multipart/abort", json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


def list_parts(base_url: str, object_name: str, upload_id: str, timeout: int) -> List[Dict[str, Any]]:
    params = {"object_name": object_name, "upload_id": upload_id}
    r = requests.get(f"{base_url}/multipart/list-parts", params=params, timeout=timeout)
    r.raise_for_status()
    return r.json().get("parts", [])


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    args = get_args()
    base = args.base_url
    part_size = max(args.part_size_mb, 5) * 1024 * 1024  # >= 5 MiB
    timeout = args.timeout

    print(f"[i] Base URL: {base}")
    print("[i] Healthcheck…")
    try:
        hz = healthz(base, timeout)
        print(f"[✓] /healthz → {hz}")
    except Exception as e:
        print(f"[x] /healthz KO: {e}", file=sys.stderr)
        sys.exit(2)

    # Prépare le fichier source
    if args.file:
        src_path = args.file
        if not os.path.isfile(src_path):
            print(f"[x] Fichier introuvable: {src_path}", file=sys.stderr)
            sys.exit(3)
        generated = False
    else:
        # Génère un fichier temporaire ~16 MiB
        fd, src_path = tempfile.mkstemp(prefix="upload-demo-", suffix=".bin")
        os.close(fd)
        size = 16 * 1024 * 1024
        print(f"[i] Génération d'un fichier temporaire de test: {src_path} ({human(size)})")
        with open(src_path, "wb") as f:
            f.write(os.urandom(size))
        generated = True

    total = os.path.getsize(src_path)
    ctype = "application/octet-stream"
    object_name = args.object_name or f"demo/{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}-{os.path.basename(src_path)}"

    print(f"[i] Fichier: {src_path} ({human(total)}) → objet: {object_name}")
    print("[i] Initiate…")
    upload_id = initiate_upload(base, object_name, ctype, total, timeout)
    print(f"[✓] uploadId={upload_id}")

    # Upload en parts
    parts_for_complete: List[Dict[str, Any]] = []
    sent = 0
    part_no = 1
    t0 = time.time()

    with open(src_path, "rb") as f:
        while sent < total:
            to_read = min(part_size, total - sent)
            blob = f.read(to_read)
            is_last = (sent + to_read) == total
            etag, returned_size = upload_part(base, object_name, upload_id, part_no, blob, is_last, timeout)
            parts_for_complete.append({"ETag": etag, "PartNumber": part_no})
            sent += to_read
            print(f"[→] part {part_no:04d}  size={human(to_read)}  is_last={is_last}  etag={etag}")
            part_no += 1

    dt = time.time() - t0
    print(f"[i] Upload terminé: {human(total)} en {dt:.2f}s ({human(total/dt)}/s)")

    # Liste des parts (debug)
    lp = list_parts(base, object_name, upload_id, timeout)
    print(f"[i] Parts vues par le serveur: {len(lp)}")

    if args.abort:
        print("[i] Abort demandé (mode test)…")
        res = abort_upload(base, object_name, upload_id, timeout)
        print(f"[✓] Abort → {res}")
    else:
        print("[i] Complete…")
        # L'API attend les parts triées par PartNumber
        parts_for_complete.sort(key=lambda p: p["PartNumber"])
        res = complete_upload(base, object_name, upload_id, parts_for_complete, timeout)
        print(f"[✓] Complete → {res}")

    # Hash local (utile pour comparer côté MinIO si vous le téléchargez ensuite)
    if total <= 256 * 1024 * 1024:  # évite un hash long sur des fichiers énormes par défaut
        digest = sha256_file(src_path)
        print(f"[i] SHA-256 local: {digest}")

    if generated:
        try:
            os.remove(src_path)
        except Exception:
            pass


if __name__ == "__main__":
    main()