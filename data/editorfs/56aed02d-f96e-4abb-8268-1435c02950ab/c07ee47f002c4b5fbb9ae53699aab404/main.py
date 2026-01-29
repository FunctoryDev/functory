import os
from pathlib import Path
import pandas as pd

def main(p: FilePath, n: int = 5):
    df = pd.read_csv(p)
    print("[demo] shape:", tuple(df.shape))
    print("[demo] head:")
    print(df.head(int(n)).to_string(index=False))
    return {"rows": int(len(df)), "cols": int(df.shape[1])}