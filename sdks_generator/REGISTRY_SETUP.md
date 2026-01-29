# Configuration des Registries pour Functory SDKs

Ce guide explique comment créer les comptes et obtenir les tokens API pour chaque registry.

## Secrets GitHub à configurer

Une fois tous les tokens obtenus, les ajouter dans :
**GitHub → Settings → Secrets and variables → Actions → New repository secret**

---

## 1. PyPI (Python)

### Compte Live (pypi.org)
1. Aller sur https://pypi.org/account/register/
2. Créer un compte avec email `dev@functory.dev`
3. Vérifier l'email
4. Aller sur https://pypi.org/manage/account/token/
5. Créer un token avec scope "Entire account" (ou projet spécifique après première publication)
6. **Secret GitHub:** `PYPI_TOKEN`

### Compte Testnet (test.pypi.org)
1. Aller sur https://test.pypi.org/account/register/ (compte séparé!)
2. Créer un compte
3. Créer un token sur https://test.pypi.org/manage/account/token/
4. **Secret GitHub:** `TEST_PYPI_TOKEN`

---

## 2. npm (TypeScript/JavaScript)

1. Aller sur https://www.npmjs.com/signup
2. Créer un compte avec email `dev@functory.dev`
3. Créer une organisation: https://www.npmjs.com/org/create → `@functory`
4. Aller sur https://www.npmjs.com/settings/USERNAME/tokens
5. Cliquer "Generate New Token" → "Classic Token" → "Automation"
6. **Secret GitHub:** `NPM_TOKEN`

---

## 3. crates.io (Rust)

1. Aller sur https://crates.io/
2. Se connecter avec GitHub
3. Aller sur https://crates.io/settings/tokens
4. Créer un nouveau token avec scope "publish-new" et "publish-update"
5. **Secret GitHub:** `CRATES_IO_TOKEN`

---

## 4. NuGet (C#/.NET)

1. Aller sur https://www.nuget.org/
2. Se connecter avec un compte Microsoft
3. Aller sur https://www.nuget.org/account/apikeys
4. Créer une clé API avec:
   - Key Name: `functory-sdk-publish`
   - Expiration: 365 days
   - Scopes: Push new packages and package versions
   - Glob pattern: `FunctorySdk*`
5. **Secret GitHub:** `NUGET_TOKEN`

---

## 5. Maven Central (Java/Kotlin)

C'est le plus complexe. Nécessite:

### 5.1 Créer un compte Sonatype OSSRH
1. Aller sur https://issues.sonatype.org/secure/Signup!default.jspa
2. Créer un compte
3. Créer un ticket JIRA pour demander le namespace `dev.functory`:
   - Project: Community Support - Open Source Project Repository Hosting
   - Issue Type: New Project
   - Group Id: `dev.functory`
   - Project URL: `https://github.com/functory-dev/sdks`
   - SCM URL: `https://github.com/functory-dev/sdks.git`
4. Attendre validation (peut prendre 1-2 jours ouvrés)
5. **Secrets GitHub:** `OSSRH_USERNAME`, `OSSRH_TOKEN`

### 5.2 Créer une clé GPG pour signer les packages
```bash
gpg --full-generate-key
# Choisir RSA and RSA, 4096 bits
# Email: dev@functory.dev

# Exporter la clé privée
gpg --armor --export-secret-keys dev@functory.dev > private-key.asc

# Publier la clé publique
gpg --keyserver keyserver.ubuntu.com --send-keys <KEY_ID>
```
6. **Secrets GitHub:**
   - `MAVEN_GPG_PRIVATE_KEY`: contenu de private-key.asc
   - `MAVEN_GPG_PASSPHRASE`: passphrase de la clé

---

## 6. RubyGems (Ruby)

1. Aller sur https://rubygems.org/sign_up
2. Créer un compte avec email `dev@functory.dev`
3. Aller sur https://rubygems.org/profile/api_keys
4. Créer une clé API avec scope "Push rubygems"
5. **Secret GitHub:** `RUBYGEMS_TOKEN`

---

## 7. pub.dev (Dart)

1. Se connecter sur https://pub.dev/ avec un compte Google
2. Les credentials sont stockés dans un fichier JSON après `dart pub login`
3. Exécuter localement:
```bash
dart pub login
cat ~/.config/dart/pub-credentials.json
```
4. Copier le contenu JSON complet
5. **Secret GitHub:** `PUB_CREDENTIALS` (le JSON complet)

---

## 8. Hex.pm (Elixir)

1. Aller sur https://hex.pm/signup
2. Créer un compte avec email `dev@functory.dev`
3. Aller sur https://hex.pm/settings → API Keys
4. Créer une clé avec permissions "api:write"
5. **Secret GitHub:** `HEX_API_KEY`

---

## 9. LuaRocks (Lua)

1. Aller sur https://luarocks.org/register
2. Créer un compte avec email `dev@functory.dev`
3. Aller sur https://luarocks.org/settings/api-keys
4. Créer une clé API
5. **Secret GitHub:** `LUAROCKS_API_KEY`

---

## 10. Packagist (PHP)

1. Aller sur https://packagist.org/register/
2. Créer un compte avec email `dev@functory.dev`
3. Lier le repo GitHub: https://packagist.org/packages/submit
4. Configurer le webhook GitHub pour auto-update:
   - GitHub repo → Settings → Webhooks → Add webhook
   - Payload URL: `https://packagist.org/api/github?username=VOTRE_USERNAME`
   - Content type: `application/json`
   - Secret: votre API token Packagist
   - Events: Just the push event
5. **Aucun secret GitHub nécessaire** (webhook suffit)

---

## Résumé des Secrets GitHub

| Secret Name | Registry | Notes |
|-------------|----------|-------|
| `PYPI_TOKEN` | PyPI | Live Python packages |
| `TEST_PYPI_TOKEN` | TestPyPI | Beta Python packages |
| `NPM_TOKEN` | npm | TypeScript packages |
| `CRATES_IO_TOKEN` | crates.io | Rust packages |
| `NUGET_TOKEN` | NuGet | C# packages |
| `OSSRH_USERNAME` | Maven Central | Java/Kotlin username |
| `OSSRH_TOKEN` | Maven Central | Java/Kotlin password |
| `MAVEN_GPG_PRIVATE_KEY` | Maven Central | GPG key for signing |
| `MAVEN_GPG_PASSPHRASE` | Maven Central | GPG passphrase |
| `RUBYGEMS_TOKEN` | RubyGems | Ruby packages |
| `PUB_CREDENTIALS` | pub.dev | Dart (JSON file content) |
| `HEX_API_KEY` | Hex.pm | Elixir packages |
| `LUAROCKS_API_KEY` | LuaRocks | Lua packages |

---

## Commandes de release

### Release Testnet (beta)
```bash
./scripts/release.sh 0.1.0 --testnet
```
Crée le tag `v0.1.0-beta.YYYYMMDDHHM` et publie sur les registries de test.

### Release Live
```bash
./scripts/release.sh 1.0.0
```
Crée le tag `v1.0.0` et publie sur tous les registries de production.

---

## Ordre de création recommandé

1. **GitHub** - Créer le repo `functory-dev/sdks`
2. **npm** - Simple, création rapide
3. **PyPI** + TestPyPI - Simple
4. **crates.io** - Via GitHub, très simple
5. **RubyGems** - Simple
6. **NuGet** - Simple
7. **Hex.pm** - Simple
8. **LuaRocks** - Simple
9. **pub.dev** - Nécessite Google account
10. **Packagist** - Juste webhook
11. **Maven Central** - Le plus complexe, faire en dernier
