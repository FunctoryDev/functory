import os
from pathlib import Path

# Minimal FilePath: juste un fin wrapper Path ; la résolution a déjà
# été faite côté worker (args transformés en chemins locaux avant l'appel).
class FilePath(os.PathLike):
    def __init__(self, value):
        if isinstance(value, FilePath):
            self._path = value._path
        elif isinstance(value, Path):
            self._path = value
        else:
            self._path = Path(value)
    def __fspath__(self): return str(self._path)
    def __str__(self):    return str(self._path)
    def __getattr__(self, name): return getattr(self._path, name)

# main.py exécuté côté worker
import pandas as pd

def main(p: FilePath = "tmp/duffing.csv", n: int = 5):
    # À ce stade, le worker/sidecar a transformé le 'p' logique
    # en chemin local matérialisé si nécessaire.
    print(f"[demo] p={p} | exists? {p.exists()}")
    if not p.exists():
        raise FileNotFoundError(f"chemin non résolu/non accessible: {p}")
    df = pd.read_csv(p)
    print("[demo] shape:", tuple(df.shape))
    print("[demo] head:")
    print(df.head(int(n)).to_string(index=False))
    return {"rows": int(len(df)), "cols": int(df.shape[1])}