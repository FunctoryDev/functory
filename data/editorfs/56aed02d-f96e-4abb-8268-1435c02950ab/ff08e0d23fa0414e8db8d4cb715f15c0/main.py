#!/usr/bin/env python3
# main.py

import os
from pathlib import Path
from typing import Optional, Dict, Any

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception:
    pass

from PIL import Image, ImageStat, UnidentifiedImageError


def main(image: FilePath) -> Dict[str, Any]:
    """Analyse une image donnée par son chemin et retourne des stats."""

    p = Path(image)
    if not p.exists():
        return {"ok": False, "error": f"fichier introuvable: {p}"}

    try:
        with Image.open(p) as im:
            im.load()

            width, height = im.size
            stats = ImageStat.Stat(im.convert("RGB"))

            return {
                "ok": True,
                "path": str(p),
                "exists": True,
                "file_size_bytes": p.stat().st_size,
                "format": im.format,
                "mode": im.mode,
                "width": width,
                "height": height,
                "megapixels": round((width * height) / 1_000_000, 3),
                "aspect_ratio": round(width / height, 4) if height else None,
                "has_alpha": "A" in im.mode,
                "mean_rgb": [round(v, 2) for v in stats.mean],
                "stddev_rgb": [round(v, 2) for v in stats.stddev],
                "is_animated": getattr(im, "is_animated", False),
                "n_frames": getattr(im, "n_frames", 1),
            }

    except UnidentifiedImageError:
        return {"ok": False, "error": f"format inconnu pour {p}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}