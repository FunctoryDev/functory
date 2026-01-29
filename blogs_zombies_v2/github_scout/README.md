# GitHubRepoScout

Outil de détection et ranking des repos GitHub Python viraux/trending pour identifier des opportunités de growth.

## Fonctionnalités

- **Scraping des trending** : Récupère les repos Python trending de GitHub (daily/weekly/monthly)
- **Analyse automatique** : Évalue chaque repo sur plusieurs critères
- **Scoring intelligent** : Score pondéré basé sur viralité, activité, faisabilité API
- **Base de données** : Historique complet avec suivi des scores
- **Scheduler** : Exécution automatique quotidienne/hebdomadaire
- **CLI complète** : Interface en ligne de commande pour toutes les opérations

## Installation

### Prérequis

- Python 3.11+
- pip

### Installation des dépendances

```bash
cd blogs_zombies_v2/github_scout
pip install -r requirements.txt
```

### Configuration (optionnel)

Créer un fichier `.env` ou exporter les variables :

```bash
# Token GitHub (optionnel mais recommandé pour éviter le rate limiting)
export GITHUB_TOKEN="ghp_xxxxxxxxxxxxxxxxxxxx"

# Niveau de log (DEBUG, INFO, WARNING, ERROR)
export LOG_LEVEL="INFO"
```

## Utilisation

### Commandes CLI

```bash
# Récupérer les repos trending du jour
python main.py trending

# Trending de la semaine
python main.py trending --period weekly

# Analyse rapide (sans appels API supplémentaires)
python main.py trending --quick

# Afficher le top 10 des repos
python main.py top

# Afficher le top 20
python main.py top --limit 20

# Détails d'un repo spécifique
python main.py inspect langchain-ai/langchain

# Rechercher des repos
python main.py search "image processing"

# Statistiques de la base
python main.py stats
```

### Scheduler automatique

```bash
# Démarrer le scheduler (quotidien à 8h + hebdomadaire lundi 8h)
python main.py schedule

# Personnaliser les horaires
python main.py schedule --daily-hour 9 --weekly-day tuesday --weekly-hour 10

# Exécuter immédiatement puis démarrer le scheduler
python main.py schedule --run-now daily

# Désactiver le job quotidien
python main.py schedule --no-daily
```

### Mode verbose

```bash
python main.py -v trending
```

## Architecture

```
github_scout/
├── main.py              # Point d'entrée principal
├── cli.py               # Interface ligne de commande
├── config.py            # Configuration et constantes
├── db.py                # Base de données SQLite
├── github_fetcher.py    # Récupération des repos trending
├── analyzer.py          # Analyse des repos
├── scoring.py           # Système de scoring
├── scheduler.py         # Planification des tâches
├── requirements.txt     # Dépendances Python
├── README.md            # Documentation
├── data/                # Base de données (créé automatiquement)
│   └── repos.db
└── logs/                # Fichiers de log (créé automatiquement)
    └── scout.log
```

## Système de Scoring

Le score final (0-100) est calculé selon les critères pondérés suivants :

| Critère | Poids | Description |
|---------|-------|-------------|
| Star Growth | 40% | Croissance des étoiles (today + week + total) |
| Activity | 20% | Commits, issues, forks récents |
| API Feasibility | 20% | Faisabilité de transformation en API |
| Buzz Potential | 10% | Ratio stars/forks, domaines tendance |
| Historical | 10% | Historique trending, nouveauté |

### Pénalités appliquées

- Repo archivé : -90%
- Repo désactivé : -95%
- Pas de description : -15%
- Très peu d'étoiles (<10) : -50%
- Peu d'étoiles (<50) : -20%
- Pas d'activité depuis 6 mois : -30%
- Pas d'activité depuis 3 mois : -15%

## API Feasibility

Le score de faisabilité API évalue si un repo peut être transformé en fonction/API simple.

**Facteurs positifs :**
- Mots-clés API-friendly (tool, converter, extractor, etc.)
- Domaines à haute valeur (AI, ML, image, PDF, etc.)
- Complexité faible (peu de fichiers)
- Présence d'exemples/notebooks
- Nom simple et clair

**Facteurs négatifs :**
- Trop complexe (framework, platform, etc.)
- Beaucoup de dépendances
- Pas d'exemples

## Déploiement sur serveur

### Avec systemd

Créer `/etc/systemd/system/github-scout.service` :

```ini
[Unit]
Description=GitHub Repo Scout
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/blogs_zombies_v2/github_scout
Environment=GITHUB_TOKEN=ghp_xxxxx
ExecStart=/usr/bin/python3 main.py schedule
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable github-scout
sudo systemctl start github-scout
```

### Avec cron (alternative simple)

```bash
# Éditer crontab
crontab -e

# Ajouter (tous les jours à 8h)
0 8 * * * cd /path/to/github_scout && /usr/bin/python3 main.py trending --quick

# Analyse complète le lundi à 8h
0 8 * * 1 cd /path/to/github_scout && /usr/bin/python3 main.py trending --period weekly
```

## Exemple de sortie

```
============================================================
  GitHub Trending Repos (daily)
============================================================

Récupération des repos trending...
Trouvé: 25 repos

Analyse et scoring en cours...

  [1/25] langchain-ai/langchain... score: 82.4
  [2/25] openai/whisper... score: 78.1
  ...

============================================================
  TOP 10 REPOS
============================================================

   1. 🔥 langchain-ai/langchain
      Score: 82.4 | Stars: 45,230 (+342)
      Building applications with LLMs through composability...

   2. ⭐ openai/whisper
      Score: 78.1 | Stars: 38,100 (+128)
      Robust Speech Recognition via Large-Scale Weak Superv...

   ...
```

## Développement

### Structure des données

```python
# RepoRecord (db.py)
{
    "full_name": "owner/repo",
    "stars": 10000,
    "stars_today": 150,
    "score": 75.5,
    "api_feasibility_score": 68.0,
    "keywords": ["ai", "llm", "api"],
    "domain_tags": ["ai", "nlp"],
    ...
}
```

### Ajouter un nouveau critère de scoring

1. Éditer `scoring.py`
2. Ajouter la méthode `_score_new_criteria()`
3. Mettre à jour les poids dans `config.py`

### Ajouter un nouveau domaine

Éditer `config.py` :
```python
HIGH_VALUE_DOMAINS = [
    "ai", "ml", ..., "nouveau_domaine"
]
```

## Licence

Interne - Functory / Functory
