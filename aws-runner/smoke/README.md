# 🧪 Smoke Test (end-to-end, local + SQS)

Ce guide lance **tout le pipeline** sur ta machine (API + Agent local) et utilise **SQS** comme tampon.
Il ne crée **pas** d’ASG / scaling (facultatif). Idéal pour vérifier que tout est câblé.

> Prérequis : `awscli`, `jq`, Python3. `config.env` rempli (bucket/prefix/region, rôle IAM déjà créé).

---

## 0) Préparer
```bash
cd ./aws-runner
cp -n config.env.example config.env
# Édite config.env et remplis au minimum:
#   AWS_REGION, S3_BUCKET, S3_PREFIX, SQS_QUEUE_NAME (ou SQS_QUEUE_URL)
```

## 1) Buckets + Rôle + Layers + Runner
```bash
make buckets
make role
make layers && make upload
make package
```

## 2) Créer la queue SQS (si pas déjà faite)
```bash
make queue
# copie la valeur affichée SQS_QUEUE_URL dans config.env pour la suite
```

## 3) Démarrer l’API localement
```bash
make api
# → écoute sur http://localhost:${API_PORT:-8080}
```

> Laisse cette fenêtre ouverte. Ouvre un **nouvel onglet** pour la suite.

## 4) Démarrer l’Agent local (consommation SQS)
Dans un autre onglet terminal :
```bash
make agent-local
```
Il se connecte à SQS et attend les jobs. (Même binaire que sur EC2.)

## 5) Soumettre un job (2 options)

### (A) via l’API
```bash
curl -s -X POST "http://localhost:8080/run" \
  -H 'content-type: application/json' \
  --data-binary @examples/job_spec.python.json | tee /tmp/run.json
RUN_ID=$(jq -r .run_id /tmp/run.json)
echo "RUN_ID=$RUN_ID"
```

### (B) direct SQS (bypass API)
```bash
make enqueue JOB_SPEC=examples/job_spec.python.json
# récupère le run_id affiché
RUN_ID="<coller l'id>"
```

## 6) Suivre le statut
```bash
scripts/poll_status.sh "$RUN_ID"
```
Quand `status` devient `succeeded` ou `failed`, le script s’arrête et affiche `status.json`.
Les logs d’exécution sont dans :
```
s3://${S3_BUCKET}/${S3_PREFIX}/runs/${RUN_ID}/logs.txt
```
Les outputs (si ton job en produit) se trouvent sous le `outputs_s3_prefix` du JobSpec.

---

## 🔁 Variante EC2 Agent (bonus)
Tu peux lancer un agent sur EC2 (au lieu du mode local) :
```bash
make launch-agent
```
Cela démarre une instance, installe `runner.zip`, et lance le service `aws-runner-agent.service`.
Ensuite, reprends à l’étape 5 (soumission de job).

Pour stopper l’instance :
```bash
make terminate INSTANCE_ID=<id>
```

---

## Débogage rapide
- Vérifie `config.env` (erreurs typiques : mauvais bucket/prefix/région).
- Droits IAM de l’Instance Profile (Agent EC2) : S3 Get/Put sur `${S3_PREFIX}/*`, SQS Receive/Delete.
- `agent-local` loggue tout en stdout (tu vois `exec: python -m runner.runner ...`).
- API: `GET /healthz` → infos de config ; `GET /runs/<id>` → proxy de `status.json`.
