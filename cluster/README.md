# Functory Cluster Gateway — API README (FR)

> **Version**: 1.0 — couvre `cluster_gateway.py` + le client Ray `FunctoryRayClient` exposé par l’API  
> **Base URL par défaut**: `http://<host>:8787` (configurable via `SK_GATEWAY_PORT`)  
> **Auth**: clé API via `X-API-Key` **ou** `Authorization: Bearer <TOKEN>` (activable via `SK_REQUIRE_API_KEY`).  
> **CORS**: permis pour toutes origines (dev-friendly).  
> **Streaming**: SSE (Server-Sent Events) sur certains endpoints (voir `stream=true`).

---

## 🧠 Vue d’ensemble

Cette API est une passerelle HTTP qui **emballe et soumet** des jobs Python à un **cluster Ray**.  
Elle gère 3 modes d’exécution principaux :

1. **Code inline** (une chaîne Python exécutée côté worker)  
2. **Bundle** (un dossier / `.py` / `.zip` zippé côté API, envoyé et exécuté)  
3. **Appel direct de fonction** dans un bundle (`pkg.module:func(args, kwargs)`)

En prime, elle expose des **métriques cluster** (workers/nodes/ressources) et des **helpers** pour publier des **images “golden”** de dépendances (conda/pip) afin d’accélérer les runs suivants.

Le **client Ray** utilisé par l’API (côté serveur, *pas côté client HTTP*) est `FunctoryRayClient`. C’est lui qui :
- zippe vos bundles,
- choisit une base micromamba / “golden”,
- installe deps via conda-forge/pip si besoin,
- exécute votre code,
- **(optionnel)** publie une image “golden” (`explicit`, `lz4`, `sqsh`) pour réutilisation.

---

## 🔐 Authentification & Sécurité

- **En-têtes acceptés** :
  - `X-API-Key: <clé>`
  - ou `Authorization: Bearer <clé>`
- **Activation** : `SK_REQUIRE_API_KEY=1` (défaut: `1`).  
- **Clé statique** (démo) : `SK_API_KEY="<clé>"`.  
- **Filtrage IP** (optionnel) : `SK_TRUSTED_CIDRS="10.0.0.0/8,192.168.0.0/16,..."`.  
  - Si vide → tous clients autorisés (et `127.0.0.1/::1` en tout état de cause).

> **Note** : Le **stream SSE sur POST** exige de **passer les en‑têtes** `X-API-Key`/`Authorization` dans la requête `fetch()` (voir exemples plus bas).

---

## ⚙️ Variables d’environnement (serveur)

| Nom | Défaut | Rôle |
|---|---|---|
| `SK_APP_NAME` | `Functory Cluster Gateway (Executor)` | Titre FastAPI |
| `SK_GATEWAY_PORT` | `8787` | Port d’écoute |
| `SK_TRUSTED_CIDRS` | *(vide)* | Liste de CIDR autorisés |
| `SK_REQUIRE_API_KEY` | `1` | Exige une clé API |
| `SK_API_KEY` | *(vide)* | Clé API simple (option) |
| `SK_RAY_ADDR` | `ray://localhost:31001` | Adresse Ray |
| `SK_MICROMAMBA_BIN` | `/usr/local/bin/micromamba` | Binaire micromamba |
| `SK_GOLDEN_ROOT` | `/opt/conda/golden-envs-zipped` | NAS / dossier “golden” |
| `SK_ENV_ROOT` | `/tmp/functory-envs` | Préfixes conda clones |
| `SK_TMP_ROOT` | `/tmp/functory-tmp` | Temp & caches |
| `SK_DEFAULT_PYVER` | `3.12.3` | Version Python par défaut |
| `SK_DEFAULT_REQS` | `numpy==2.1.1 pandas==2.2.2` | Deps par défaut |
| `SK_PUBLISH_AFTER_RUN` | `1` | Publier après run si deps installées |
| `SK_PUBLISH_MODE` | `explicit+sqsh` | `none` \| `explicit` \| `explicit+lz4` \| `explicit+sqsh` \| `all` |
| `SK_CLEANUP` | `1` | Nettoyage des préfixes temporaires |

---

## 📚 Endpoints (sommaire)

| Méthode | Chemin | Description |
|---|---|---|
| GET | **/gateway/health** | Ping & config basique |
| GET | **/gateway/ray/workers/summary** | Snapshot détaillé des workers |
| GET | **/gateway/ray/workers/counts** | Compteur workers total/occupé/dispo |
| GET | **/gateway/ray/resources** | Agrégats `CPU`/`GPU` (total/used/free) |
| GET | **/gateway/ray/nodes** | Détails “nodes” Ray |
| POST | **/gateway/submit** | **Submit générique** (code/bundle/func) |
| POST | **/gateway/submit-file** | Lire un `.py` côté API => code inline |
| POST | **/gateway/submit-bundle** | Exécuter **script** d’un bundle |
| POST | **/gateway/submit-func** | **Appeler une fonction** d’un bundle |
| POST | **/gateway/submit-main-bundle** | Alias: appeler `main()` d’un bundle |
| POST | **/gateway/submit-main-file** | Alias: appeler `main()` d’un fichier `.py` |
| POST | **/gateway/push-golden** | **Construire/Publier** une “golden” |

> Tous les endpoints **POST** acceptent `application/json` et renvoient du JSON.  
> Le **streaming** SSE est disponible sur **/gateway/submit** via `?stream=true` (voir section *Streaming*).

---

## 🔎 Détails par endpoint

### 1) `GET /gateway/health`

**Réponse 200** (JSON) :
```json
{
  "ok": true,
  "app": "Functory Cluster Gateway (Executor)",
  "ray_addr": "ray://localhost:31001",
  "require_api_key": true,
  "trusted_cidrs": ["*"]
}
```

---

### 2) `GET /gateway/ray/workers/summary`  *(auth requise)*

**Description** : Snapshot détaillé côté cluster.  
**Réponse 200** (JSON) — exemple :
```json
{
  "ok": true,
  "timestamp": "2025-09-18T08:00:00Z",
  "workers_total": 5,
  "workers_busy": 2,
  "workers_idle": 3,
  "cpu": {"total": 40.0, "used": 12.0, "free": 28.0},
  "gpu": {"total": 0.0, "used": 0.0, "free": 0.0},
  "by_node": [
    {
      "node_id": "abc...",
      "hostname": "worker-1",
      "ip": "localhost",
      "cpu_total": 8.0,
      "cpu_free": 6.0,
      "gpu_total": 0.0,
      "gpu_free": 0.0,
      "busy": false,
      "alive": true
    }
  ]
}
```

**En‑têtes** : `X-API-Key` ou `Authorization: Bearer`

---

### 3) `GET /gateway/ray/workers/counts`  *(auth requise)*

**Description** : Résumé minimal.  
**Réponse 200** :
```json
{
  "ok": true,
  "workers_total": 5,
  "workers_busy": 2,
  "workers_available": 3
}
```

---

### 4) `GET /gateway/ray/resources?name=CPU`  *(auth requise)*

**Query** :
- `name`: `"CPU"` (défaut) ou `"GPU"`

**Réponse 200** :
```json
{
  "ok": true,
  "resource": "CPU",
  "total": 40.0,
  "available": 28.0,
  "used": 12.0
}
```

---

### 5) `GET /gateway/ray/nodes`  *(auth requise)*

**Description** : Infos niveau “node”.  
**Réponse 200** :
```json
{
  "ok": true,
  "items": [
    {
      "node_id": "abc...",
      "ip": "localhost",
      "hostname": "worker-1",
      "alive": true,
      "is_head": false,
      "resources_total": {"CPU": 8.0},
      "resources_available": {"CPU": 6.0}
    }
  ]
}
```

---

### 6) `POST /gateway/submit` — **Submit générique**  *(auth requise)*

**Description** : endpoint le plus flexible — *code inline*, *bundle script*, ou *appel de fonction dans bundle*.

**Query** :
- `stream`: `false` *(défaut)* \| `true` → si `true`, **réponse SSE** (voir section *Streaming*)

**Body (JSON)** — champs **optionnels**, selon le mode choisi :

#### a) Mode **Code inline**
- `code`: `str` — le code Python à exécuter
- `pyver`: `str` (ex : `"3.12.3"`), `reqs`: `str` (ex : `"numpy==2.1.1 pandas==2.2.2"`)

#### b) Mode **Bundle Script**
- `bundle_path`: `str` — chemin **côté API** vers un **dossier/.py/.zip**
  - ⚠️ Le **chemin doit exister sur la machine de l’API** (c’est elle qui zippe).
- `entrypoint`: `str` — fichier script dans le bundle (défaut `"main.py"`)
- `run_args`: `list[str]` — args passés à `python entrypoint`

#### c) Mode **Appel de fonction** dans un bundle
- `bundle_path`: `str` — idem ci‑dessus
- `function`: `str` — `"pkg.mod:func"` **ou** `"main"` (si vous laissez le module déduit via `entrypoint`)
- `entrypoint`: `str` — défaut `"main.py"` (sert à déduire le module si vous n’indiquez pas `pkg.mod`)
- `func_args`: `list` — args positionnels pour la fonction
- `func_kwargs`: `object` — kwargs pour la fonction

#### Options communes
- `pyver`: `str` — version de Python cible (ex `"3.12.3"`).  
- `reqs`: `str` — dépendances espace‑séparées, format pip/conda (ex `"numpy==2.1.1 pandas==2.2.2"`).  
  - **Complet (avec `==`)** → “golden EXACT” possible
  - **Partiel (sans toutes versions)** → tentative conda, puis fallback pip  
- `publish_mode`: `str` — `"none" | "explicit" | "explicit+lz4" | "explicit+sqsh" | "all"`  
- `force_publish`: `bool` — forcer publication après run même si pas d’installs
- `only_main`: `bool` — alias rapide pour appeler `main()` (équiv. `function="main"`)
- `main_args`, `main_kwargs` — alias pour `func_args/kwargs` quand `only_main=true`

**Réponse 200 (JSON)** — **mode non‑stream** :
```json
{
  "ok": true,
  "result": "stdout du script/fonction (si succès)",
  "logs": "logs complets (stderr/stream fusionnés)",
  "error": "",
  "meta": {
    "host": "worker-hostname",
    "chosen": "BASE(sqsh+clone)",
    "prefix_used": "/tmp/functory-envs/clone-py-3.12.3-...",
    "python": "3.12.3",
    "deps_installed": {"numpy": "2.1.1", "pandas": "2.2.2"},
    "golden_exact_name": "py-3.12.3[numpy 2.1.1,pandas 2.2.2]",
    "timings": {"run_code_s": 1.23, "total_in_worker_s": 3.45},
    "published": {
      "explicit": true, "lz4": false, "sqsh": true,
      "pip_sidecar": true, "meta": true, "name": "py-3.12.3[...]"
    },
    "publish_errors": [],
    "started_at": "2025-09-18T08:00:00Z",
    "returncode": 0,
    "function_return": null
  },
  "raw": { "...": "réponse complète du worker (debug)" }
}
```

**Erreurs** : `ok=false`, champ `error` rempli, `logs` utiles pour le diagnostic.  
**En‑têtes** : `X-API-Key` ou `Authorization: Bearer`.

---

### 7) `POST /gateway/submit-file`  *(auth requise)*

**Description** : lit un fichier `.py` **sur le serveur API**, en extrait le code, et l’exécute en **mode code inline**.

**Body** :
- `path`: `str` — chemin du `.py` (sur la machine API)
- `pyver`, `reqs` — idem
- `stream`: `bool` — par défaut `true` (mais la réponse reste du JSON non‑SSE pour cet endpoint)

**Réponse** : même schéma que `/gateway/submit` (non‑stream).

---

### 8) `POST /gateway/submit-bundle`  *(auth requise)*

**Description** : exécution **script** depuis un **bundle** (dossier / `.py` / `.zip`).

**Body** :
- `bundle_path`: `str` — chemin côté API
- `entrypoint`: `str` — défaut `"main.py"`
- `run_args`: `list[str]` — args du script
- `only_main`: `bool` — si `true`, appelle `main()` au lieu du script
- `main_args`, `main_kwargs` — payload pour `main()`
- `pyver`, `reqs`, `stream` — idem

**Réponse** : même schéma JSON standard.

---

### 9) `POST /gateway/submit-func`  *(auth requise)*

**Description** : **appel direct d’une fonction** dans un bundle.

**Body** :
- `bundle_path`: `str` *(requis)*
- `function`: `str` *(requis)* — `"pkg.mod:func"` **ou** `"main"` (module déduit de `entrypoint`)
- `entrypoint`: `str` — défaut `"main.py"`
- `func_args`: `list`, `func_kwargs`: `object`
- `pyver`, `reqs`, `stream` — idem

**Réponse** : JSON standard.  
> **Retour de fonction** : la valeur de retour Python (si JSON‑sérialisable) est renvoyée dans `meta.function_return`.

---

### 10) `POST /gateway/submit-main-bundle`  *(auth requise)*

**Description** : alias pratique pour **appeler `main()`** d’un bundle.

**Body** :
- `bundle_path`: `str` *(requis)*
- `entrypoint`: `str` — défaut `"main.py"`
- `main_args`: `list`, `main_kwargs`: `object`
- `pyver`, `reqs`, `stream` — idem

**Réponse** : JSON standard.

---

### 11) `POST /gateway/submit-main-file`  *(auth requise)*

**Description** : alias pratique pour **appeler `main()`** d’un fichier `.py` isolé.

**Body** :
- `file_path`: `str` *(requis)* — chemin du `.py` **sur la machine API**
- `main_args`: `list`, `main_kwargs`: `object`
- `pyver`, `reqs`, `stream` — idem

**Réponse** : JSON standard.

---

### 12) `POST /gateway/push-golden`  *(auth requise)*

**Description** : construit et publie une **image “golden”** (en base micromamba) pour (`pyver`, `reqs`).

**Body** :
- `pyver`: `str` *(requis)*
- `reqs`: `str` — ex `"numpy==2.1.1 pandas==2.2.3"`
- `publish_mode`: `str` — ex `"explicit+sqsh"`

**Réponse** : JSON standard (comme un run très court) avec `published.*` renseigné.

---

## 🧩 Résolution de **fichiers** dans `func_args` / `func_kwargs`

Le worker comprend des **marqueurs** pour transformer automatiquement vos arguments en **chemins locaux** lisibles :

- **Alias string** :
  - `skpath:/mnt/nas/monfichier.parquet` → vérifie whitelist (`/mnt/nas`, `/data`) et existence
  - `s3://mon-bucket/chemin/objet.bin` → **télécharge** (cache local), nécessite boto3 ou `aws` CLI
- **Objet** :
  - `{"kind":"path","path":"/mnt/nas/..."}`
  - `{"kind":"s3","url":"s3://bucket/key","filename":"opt","sha256":"opt"}`

> **Important** : la whitelist par défaut côté worker est `ALLOWED_PATH_PREFIXES=["/mnt/nas", "/data"]`.  
> Les remappings automatiques (`PATH_REMAPPINGS`) gèrent par exemple `"/Volumes/data" → "/mnt/nas"`.

Ces marqueurs peuvent être **imbriqués** dans des listes/dicos. La résolution a lieu **avant** l’appel de la fonction.

---

## 🛰️ Streaming SSE (Server‑Sent Events)

Seul **`POST /gateway/submit?stream=true`** renvoie un **flux SSE**.  
Le flux est une suite de lignes **`data: {...}\n\n`**. Chaque “message” est un JSON avec :

- `type`: `"event"` **ou** `"final"`  
- `data`:  
  - si `type="event"` → **événement de progression** (émis par le worker)  
  - si `type="final"` → **résultat complet** (même JSON que la réponse non‑stream)

**Événements worker** (exemples de `data` quand `type="event"`) :
```json
{
  "t": 1695020000.123,
  "stage": "install_deps",
  "kind": "phase",
  "msg": "conda-forge ['numpy==2.1.1','pandas==2.2.2']"
}
```
Champs fréquents :
- `t`: timestamp epoch (float)
- `stage`: e.g. `start`, `preflight`, `bootstrap`, `clone_from_sqsh`, `reproduce`, `install_deps`, `pip_install`, `create_base`, `run_code`, `download`, `download_done`, `file_resolved`, `select`, `publish`, `publish_lz4`, `publish_sqsh`, `done`, `error`
- `kind`: `"phase"` \| `"event"` \| `"log"`  
- `msg`: message simple  
- `data`: p‑ex `{ "bytes": 1048576, "total": 524288000 }` pour un download

#### 🔧 Exemple `curl` (SSE)
```bash
curl -N -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <VOTRE_CLE>" \
  -X POST "http://<host>:8787/gateway/submit?stream=true" \
  -d '{"code":"print(\"hello\")","pyver":"3.12.3","reqs":""}'
```

#### 🔧 Exemple navigateur (SSE en POST avec `fetch()`)
```js
const resp = await fetch("http://<host>:8787/gateway/submit?stream=true", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "text/event-stream",
    "X-API-Key": "<VOTRE_CLE>"
  },
  body: JSON.stringify({
    bundle_path: "/path/cote/api/demo",
    function: "main",
    entrypoint: "main.py",
    func_args: [{"kind":"path","path":"/mnt/nas/data.csv"}],
    reqs: "pandas==2.2.2"
  })
});

const reader = resp.body.getReader();
const decoder = new TextDecoder();
let buffer = "";
while (true) {
  const { value, done } = await reader.read();
  if (done) break;
  buffer += decoder.decode(value, { stream: true });
  let idx;
  while ((idx = buffer.indexOf("\n\n")) >= 0) {
    const chunk = buffer.slice(0, idx).trim();
    buffer = buffer.slice(idx + 2);
    if (chunk.startsWith("data:")) {
      const payload = JSON.parse(chunk.slice(5).trim());
      if (payload.type === "event") {
        console.log("evt:", payload.data);
      } else if (payload.type === "final") {
        console.log("FINAL:", payload.data);
      }
    }
  }
}
```

---

## 🧪 Exemples rapides (non‑stream, JSON)

### a) **Code inline**
```bash
curl -s -X POST "http://<host>:8787/gateway/submit" \
  -H "Content-Type: application/json" -H "X-API-Key: <CLE>" \
  -d '{"code":"import sys; print(sys.executable)","pyver":"3.12.3","reqs":""}'
```

### b) **Bundle script**
```bash
curl -s -X POST "http://<host>:8787/gateway/submit-bundle" \
  -H "Content-Type: application/json" -H "X-API-Key: <CLE>" \
  -d '{"bundle_path":"/srv/myjob","entrypoint":"run.py","run_args":["--foo","bar"]}'
```

### c) **Appel de fonction** (`main(args, kwargs)`)
```bash
curl -s -X POST "http://<host>:8787/gateway/submit-func" \
  -H "Content-Type: application/json" -H "X-API-Key: <CLE>" \
  -d '{"bundle_path":"/srv/job","function":"main","entrypoint":"main.py","func_args":[1,2],"func_kwargs":{"opt":true}}'
```

### d) **Golden**
```bash
curl -s -X POST "http://<host>:8787/gateway/push-golden" \
  -H "Content-Type: application/json" -H "X-API-Key: <CLE>" \
  -d '{"pyver":"3.12.3","reqs":"numpy==2.1.1 pandas==2.2.2","publish_mode":"explicit+sqsh"}'
```

---

## 📦 Détails `reqs` & publication

- `reqs` accepte une ligne style **pip**/conda-forge (espace‑séparée).  
  - **Exacts** (`==`) → nom d’image “golden exact”: `py-<pyver>[pkg ver, pkg ver]`
  - **Partiels** → tentative `micromamba install` puis **fallback** `pip install`
- Publication (`publish_mode`) :
  - `explicit` → sidecar `.explicit.txt` + `.pip-requirements.txt` + `meta.json`
  - `explicit+lz4` → ci‑dessus + **archive `.tar.lz4`**
  - `explicit+sqsh` → ci‑dessus + **image `.sqsh`** (montage rapide)
  - `all` → LZ4 **et** SQSH
  - `none` → rien
- **Skips intelligents** :
  - si l’env n’a **pas changé**, heavy pack à partir d’un **prefix propre** (pre/post reproduce)  
  - si une **golden identique existe déjà**, **skip** publication (évite doublons)

Champs `meta.published` :
```json
{
  "explicit": true,
  "lz4": false,
  "sqsh": true,
  "pip_sidecar": true,
  "meta": true,
  "name": "py-3.12.3[numpy 2.1.1,pandas 2.2.2]"
}
```

---

## 🚨 Erreurs communes

- **401 Unauthorized** → clé absente/mauvaise (`X-API-Key` ou `Authorization: Bearer`)
- **403 Forbidden** → IP non autorisée (`SK_TRUSTED_CIDRS`)
- **400 Bad Request** → champs manquants (`bundle_path`, `file_path`, `function`, …)
- **500 Internal Server Error** → souvent une **URL cible mal formée** côté client, ou une erreur d’exécution dans le worker (voir `logs` / `error` / `meta.returncode`).

Côté JSON standard (non‑SSE) en cas d’échec run :
```json
{
  "ok": false,
  "result": "",
  "logs": "trace/logs complets",
  "error": "[run] <stderr du process>",
  "meta": { "returncode": 1, "...": "..." },
  "raw": { "...": "réponse brute worker" }
}
```

---

## 🧭 Bonnes pratiques & notes

- Les **chemins** (bundle/file) sont **vus par la machine API**, pas par le navigateur.  
- Pour l’**accès données** dans vos fonctions, utilisez les **marqueurs de fichiers** (`skpath:`, `s3://`, `{kind:path|s3}`) dans `func_args/kwargs`.  
- Si vous ciblez **SQSH**, assurez‑vous que les workers ont `squashfuse` **ou** support kernel `squashfs`.  
- Les **timings** utiles sont dans `meta.timings` (`install_deps_s`, `run_code_s`, `total_in_worker_s`, …).  
- **Retour de fonction**: `meta.function_return` (si JSON‑sérialisable).  
- En **dev**, CORS est permissif; en prod, placez l’API derrière un gateway/ingress qui filtre.

---

## 🧰 Schémas récapitulés

### Requête commune (headers)
```
Content-Type: application/json
Accept: application/json          (ou text/event-stream pour stream)
X-API-Key: <clé>                  (ou Authorization: Bearer <clé>)
```

### Réponse standard (non‑stream)
```json
{
  "ok": true|false,
  "result": "string (stdout utile)",
  "logs": "string (logs complets)",
  "error": "string (si échec)",
  "meta": {
    "host": "string",
    "chosen": "string",
    "prefix_used": "string",
    "python": "string",
    "deps_installed": {"name":"version", "...":"..."},
    "golden_exact_name": "string",
    "timings": {"phase_s": 0.0, "...": 0.0},
    "published": {"explicit":true,"lz4":false,"sqsh":true,"pip_sidecar":true,"meta":true,"name":"..."},
    "publish_errors": ["..."],
    "started_at": "ISO8601",
    "returncode": 0,
    "function_return": null
  },
  "raw": { "..." : "réponse complète worker" }
}
```

### Message SSE (stream)
```
// Événement de progression
data: {"type":"event","data":{"t":..., "stage":"run_code","kind":"log","msg":"..."}}

// Résultat final (terminaison du stream)
data: {"type":"final","data":{ ... même JSON que la réponse standard ... }}
```

---

## 📞 Support

- Implémentation FastAPI : `cluster_gateway.py`  
- Client Ray côté serveur : `FunctoryRayClient` (voir `client_ray/client/functory_ray_client.py`)

Si vous avez besoin d’un **exemple minimal reproductible** (bundle + main.py + curl), utilisez les blocs “Exemples rapides” ci‑dessus et adaptez `bundle_path`/`file_path` à votre environnement serveur.
