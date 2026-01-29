# Functory Ray Client — Guide d’utilisation

Ce document explique comment **interagir** avec `backend/functory_ray_client.py` pour soumettre du code/bundles vers un **Ray Cluster**, suivre la progression en temps réel, **résoudre des fichiers** (NAS/S3) et **publier** automatiquement des environnements “golden” (explicit, lz4, squashfs).

---

## Sommaire
- [Prérequis](#prérequis)
- [Installation & import](#installation--import)
- [Configuration (valeurs par défaut)](#configuration-valeurs-par-défaut)
- [Démarrage rapide (TL;DR)](#démarrage-rapide-tldr)
- [API haut niveau](#api-haut-niveau)
  - [submit(...)](#submit)
  - [Helpers](#helpers)
  - [Métriques cluster](#métriques-cluster)
- [Exemples](#exemples)
  - [Inline code](#inline-code)
  - [Exécuter un dossier comme script](#exécuter-un-dossier-comme-script)
  - [Appeler une fonction dans un bundle](#appeler-une-fonction-dans-un-bundle)
  - [Résolution NAS / S3 dans les args](#résolution-nas--s3-dans-les-args)
  - [Mode only_main sur un fichier](#mode-only_main-sur-un-fichier)
  - [Streaming des événements](#streaming-des-événements)
- [Structure de sortie](#structure-de-sortie)
- [Images “golden” & publication](#images-golden--publication)
- [Bonnes pratiques & perfs](#bonnes-pratiques--perfs)
- [Dépannage rapide](#dépannage-rapide)
- [Sécurité](#sécurité)

---

## Prérequis

Côté **cluster/worker** :
- **Ray** (accessible via Ray Client, ex. `ray://localhost:31001`).
- **micromamba** disponible : `/usr/local/bin/micromamba`.
- (Recommandé pour la publication) :
  - `lz4` (CLI) pour archives `.tar.lz4`,
  - `squashfs-tools` (`mksquashfs`) + FUSE **ou** support kernel `squashfs` pour `.sqsh`.
- (Optionnel) **boto3** ou **AWS CLI** pour télécharger `s3://...`.

Les workers doivent pouvoir écrire/lire :
- `GOLDEN_ROOT` (ex: `/opt/conda/golden-envs-zipped`)
- `ENV_ROOT` (ex: `/tmp/functory-envs`)
- `TMP_ROOT` (ex: `/tmp/functory-tmp`)

> Si FUSE n’est pas dispo, le montage `.sqsh` tente un fallback kernel (`mount -t squashfs`).

---

## Installation & import

Placez `backend/functory_ray_client.py` dans votre projet et importez :

```python
from backend.functory_ray_client import FunctoryRayClient
```

Le client renseigne automatiquement `runtime_env={"working_dir": <dossier du module>}` côté Ray.

---

## Configuration (valeurs par défaut)

Extraits du script (surchargables via le constructeur) :

- `RAY_ADDR = "ray://localhost:31001"`
- `PYVER = "3.12.3"`
- `REQS  = "numpy==2.1.1 pandas==2.2."` *(exemple, ajustez vos versions)*
- `MICROMAMBA_BIN = "/usr/local/bin/micromamba"`
- `GOLDEN_ROOT = "/opt/conda/golden-envs-zipped"`
- `ENV_ROOT = "/tmp/functory-envs"`
- `TMP_ROOT = "/tmp/functory-tmp"`
- `PUBLISH_AFTER_RUN = True`
- `PUBLISH_MODE = "explicit+sqsh"`  
  Options : `"none" | "explicit" | "explicit+lz4" | "explicit+sqsh" | "all"`
- Résolution fichiers :  
  `ALLOWED_PATH_PREFIXES = ["/mnt/nas", "/data"]`  
  `PATH_REMAPPINGS = [("/Volumes/data", "/mnt/nas")]`

---

## Démarrage rapide (TL;DR)

```python
from backend.functory_ray_client import FunctoryRayClient

cli = FunctoryRayClient(ray_addr="ray://localhost:31001")

res = cli.submit(
    code='print("hello from Ray")',
    pyver="3.12.3",
    reqs="numpy==2.1.1 pandas==2.2"
)
print(res["ok"], res["result"])

# État des workers
print(cli.get_worker_counts())  # {'workers_total': ..., 'workers_busy': ..., 'workers_available': ...}
```

---

## API haut niveau

```python
cli = FunctoryRayClient(
    ray_addr="ray://localhost:31001",
    default_pyver="3.12.3",
    default_reqs="numpy==2.1.1 pandas==2.2",
    publish_after_run=True,
    publish_mode="explicit+sqsh",
    auto_init_ray=True,
)
```

### `submit(...)`
- **Inline** : `submit(code=...)`
- **Bundle script** : `submit(bundle_path=..., entrypoint="main.py", run_args=[...])`
- **Appel de fonction** : `submit(function="pkg.mod:func", func_args=[...], func_kwargs={...})`
- **only_main** : `submit(only_main=True, main_args=[...], main_kwargs={...})`
- **Streaming** : `stream=True`, `on_event=callable`
- **Env** : `pyver`, `reqs`, `publish_mode`, `force_publish`

### Helpers
- `submit_file(path, ...)`
- `submit_bundle(bundle_path, entrypoint="main.py", ...)`
- `submit_func(bundle_path, function="pkg.mod:main", ...)`
- `submit_main_bundle(bundle_path, ...)`
- `submit_main_file(file_path, ...)`
- `push_golden(pyver, reqs, publish_mode=None)` – prépare une image “golden” réutilisable.

### Métriques cluster
- `get_worker_counts()` → `{"workers_total","workers_busy","workers_available"}`
- `current_worker_snapshot()` → détail par nœud (CPU/GPU total/free, busy/idle, etc.)

---

## Exemples

### Inline code
```python
res = cli.submit(
    code="import numpy as np, pandas as pd; print(np.__version__, pd.__version__)",
    pyver="3.12.3",
    reqs="numpy==2.1.1 pandas==2.2",
    stream=True,
    on_event=lambda e: print(f"[{e.get('stage')}] {e.get('msg','')}".rstrip()),
)
print(res["ok"], res["result"])
```

### Exécuter un dossier comme script
```
myjob/
  main.py
  mypkg/
    __init__.py
    util.py
```
```python
res = cli.submit_bundle(
    bundle_path="myjob",
    entrypoint="main.py",
    pyver="3.12.3",
    reqs="numpy==2.1.1 pandas==2.2",
    run_args=["--epochs", "3"],
    stream=True,
)
```

### Appeler une fonction dans un bundle
```python
res = cli.submit_func(
    bundle_path="myjob",
    function="mypkg.util:train_model",   # ou "main" si la fonction est dans main.py
    entrypoint="main.py",
    func_args=[128, 0.01],
    func_kwargs={"epochs": 5},
    pyver="3.12.3",
    reqs="numpy==2.1.1 pandas==2.2 scikit-learn==1.5.2",
    stream=True,
)
print("Return value:", res["meta"]["function_return"])
```

### Résolution NAS / S3 dans les args
```python
res = cli.submit_func(
    bundle_path="myjob",
    function="mypkg.data:ingest",
    func_kwargs={
        "csv_path": "skpath:/mnt/nas/datasets/train.csv",       # NAS autorisé
        "weights": {"kind":"s3","url":"s3://bucket/models/w.bin","sha256":"<opt>"},
    },
    reqs="pandas==2.2 boto3==1.35",
    stream=True,
)
```

> Les chemins doivent appartenir à `ALLOWED_PATH_PREFIXES`. Les S3 sont cachés sous `${TMP_ROOT}/filecache`.

### Mode `only_main` sur un fichier
```python
res = cli.submit_main_file(
    file_path="script.py",
    main_args=[42],
    main_kwargs={"debug": True},
    reqs="numpy==2.1.1",
)
```

### Streaming des événements
Stages fréquents : `start`, `preflight`, `bootstrap`, `clone_from_sqsh`, `reproduce`, `install_deps`, `run_code`, `download`, `publish`, `done`, `error`.
```python
def on_evt(e):
    print(f"[{e['stage']}] {e.get('msg','')}".rstrip())

res = cli.submit_bundle("myjob", entrypoint="main.py", stream=True, on_event=on_evt)
```

---

## Structure de sortie

Les `submit*` renvoient un dict **simplifié** :
```python
{
  "ok": True/False,
  "result": "...",        # stdout de votre code si succès
  "logs": "...",          # logs détaillés (bootstrap/install/publish...)
  "error": "...",         # stderr si échec
  "meta": {
    "host": "...",
    "chosen": "EXACT(sqsh)|BASE(sqsh+clone)|...",
    "prefix_used": "...",
    "python": "3.12.3",
    "deps_installed": {"numpy":"2.1.1", ...},
    "golden_exact_name": "py-3.12.3[numpy 2.1.1,pandas 2.2.0]",
    "timings": {...},
    "published": {"explicit": True, "lz4": True, "sqsh": True, ...},
    "publish_errors": [...],
    "returncode": 0,
    "function_return": <valeur JSON-serializable ou str>,
    "started_at": "YYYY-MM-DDTHH:MM:SSZ",
  },
  "raw": {...}  # payload complet
}
```

---

## Images “golden” & publication

- **Bootstrap rapide** : si une image `.sqsh` **EXACTE** existe pour (python + versions exactes), elle est montée en lecture seule et utilisée directement.
- **Sidecars** : le worker écrit un `@EXPLICIT`, un requirements **pip pinné**, et un **meta JSON**.
- **Modes** :
  - `explicit` : sidecar uniquement,
  - `explicit+lz4` : archive `.tar.lz4`,
  - `explicit+sqsh` : image SquashFS,
  - `all` : lz4 + sqsh.

Créer/publier une golden :
```python
cli.push_golden(pyver="3.12.3", reqs="numpy==2.1.1 pandas==2.2 pyarrow==17.0.0", publish_mode="all")
```

> Si vous fournissez des `reqs` **sans versions**, le worker fige les versions installées dans le sidecar pip. Si une golden EXACT correspondante existe déjà (sqsh/arch/sidecar), la publication lourde est **skippée** pour éviter les doublons.

---

## Bonnes pratiques & perfs

- Pinnez vos versions (`numpy==... pandas==...`) pour profiter des images **EXACT** réutilisables.
- Ne packez pas les datasets dans les bundles : utilisez `skpath:` (NAS) ou `s3://`.
- Laissez `PUBLISH_AFTER_RUN=True` + `explicit+sqsh` pour amortir les installations.
- Vérifiez `mksquashfs`/`lz4` et le support **FUSE/squashfs** sur les images workers.

---

## Dépannage rapide

- **Connexion Ray** : erreurs `ray.init()` → vérifiez `ray://host:port` et les **ports** Ray Client exposés.
- **mksquashfs/lz4 manquants** : la publication `.sqsh`/`.lz4` est sautée.
- **FUSE indisponible** : fallback kernel si possible ; sinon pas de montage `.sqsh`.
- **Chemins refusés** : ajustez `ALLOWED_PATH_PREFIXES` ou passez par S3.
- **AWS** : configurez `aws configure` ou les variables `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`.

---

## Sécurité

- Seuls les chemins dans `ALLOWED_PATH_PREFIXES` sont autorisés côté worker.
- Les credentials S3 proviennent de votre environnement/role – ne stockez pas de secrets dans les bundles.
- Les bundles doivent rester **code only** (pas de données/confidentialité).

---

> Besoin d’un exemple adapté à votre infra (NAS/ports Ray) ? Copiez ce fichier et remplacez les valeurs par défaut selon votre cluster.
