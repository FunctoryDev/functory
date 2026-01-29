#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oui.py — Test d'accès Internet depuis Modal (SDK 1.2.1)
- Essaye d'abord un accès direct à https://www.google.com
- En cas d'échec, retente via ton proxy https://functory.dev/proxy?url=...
"""

import modal

# Image de base avec requests
image = modal.Image.debian_slim().pip_install("requests")

app = modal.App("internet_test_modal_121", image=image)

@app.function()
def fetch_url(url: str, use_proxy: bool = False):
    import requests
    from urllib.parse import quote

    try:
        if use_proxy:
            target = f"https://functory.dev/proxy?url={quote(url, safe='')}"
        else:
            target = url

        print(f"→ GET {target}")
        r = requests.get(target, timeout=12)
        print(f"← Status: {r.status_code}")
        return {
            "ok": True,
            "via_proxy": use_proxy,
            "target": target,
            "status": r.status_code,
            "snippet": r.text[:400]
        }
    except Exception as e:
        return {"ok": False, "via_proxy": use_proxy, "error": str(e)}

if __name__ == "__main__":
    test_url = "https://functory.dev"
    print("→ Exécution du test depuis Modal (SDK 1.2.1)…")
    with app.run():
        # 1) tentative d'accès direct
        res = fetch_url.remote(test_url, use_proxy=False)
        print("← Direct:", res)

        # 2) si échec, retente via proxy Functory
        if not res.get("ok"):
            print("⚠️  Accès direct bloqué. Tentative via proxy Functory…")
            res2 = fetch_url.remote(test_url, use_proxy=True)
            print("← Via proxy:", res2)
