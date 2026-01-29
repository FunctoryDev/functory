# Prompt de Transformation : Blogs Zombies → Growth Marketing Server

## Contexte du Projet Existant

Tu travailles sur le projet `blogs_zombies_v2` qui est actuellement un système automatisé de génération de contenu blog. Il possède:

### Architecture Actuelle
```
blogs_zombies_v2/
├── backend/
│   ├── api/main.py              # FastAPI REST endpoints
│   ├── models/                  # SQLAlchemy models (events, articles, classifications, etc.)
│   ├── scrapers/                # 7 scrapers (HN, GitHub, Reddit, ProductHunt, RSS, etc.)
│   ├── classifier/              # Claude Haiku classification
│   ├── generator/               # Article generation (Haiku outline + Sonnet content)
│   ├── validator/               # Quality validation (SEO, content, structure)
│   ├── publisher/               # Publication database
│   ├── pipeline.py              # Orchestration des 5 étapes
│   └── scheduler.py             # Background task runner (4h intervals)
├── frontend/                    # React + Vite + TailwindCSS dashboard
├── config/
│   ├── blogs.yaml               # 10 blogs configurés
│   └── pipeline_config.yaml     # Settings pipeline
└── zb                           # CLI tool
```

### Fonctionnalités Existantes
- Pipeline 5 étapes : SCRAPE → CLASSIFY → GENERATE → VALIDATE → PUBLISH
- 7 scrapers de sources (HN, GitHub, Reddit, ProductHunt, StackOverflow, RSS)
- Classification IA avec Claude Haiku
- Génération d'articles avec Claude Sonnet
- Validation multi-critères (SEO, structure, code)
- Scheduler qui tourne toutes les 4h
- Dashboard React avec stats, articles, blogs
- Tracking des coûts API Claude
- 10 blogs configurés avec profils éditoriaux

---

## Objectif de la Transformation

Transformer ce projet en **Growth Marketing Server** où:
1. La gestion des blogs zombies devient **UN module parmi d'autres**
2. Le système central devient une **plateforme d'automatisations extensible**
3. Facile d'ajouter de nouvelles automatisations sans modifier le core

---

## Architecture Cible

```
blogs_zombies_v2/  → Renommer en: growth_marketing_server/
├── backend/
│   ├── api/
│   │   ├── main.py                    # FastAPI principal + router global
│   │   └── routes/
│   │       ├── automations.py         # CRUD automatisations
│   │       ├── executions.py          # Historique & logs d'exécution
│   │       ├── triggers.py            # Gestion des triggers
│   │       └── modules/
│   │           ├── zombie_blogs.py    # Routes actuelles blogs zombies
│   │           ├── email_sequences.py # Routes email marketing
│   │           ├── social_posting.py  # Routes réseaux sociaux
│   │           └── lead_scoring.py    # Routes lead scoring
│   │
│   ├── models/
│   │   ├── database.py                # Setup DB existant
│   │   ├── core/                      # NOUVEAU: Models core
│   │   │   ├── automations.py         # Automation, AutomationStep, AutomationRun
│   │   │   ├── triggers.py            # Trigger (cron, webhook, event)
│   │   │   ├── actions.py             # Action registry & logs
│   │   │   └── connections.py         # Connexions externes (API keys, OAuth)
│   │   │
│   │   └── modules/                   # Models par module
│   │       ├── zombie/                # Models actuels (events, articles, etc.)
│   │       ├── email/                 # EmailSequence, EmailStep, Subscriber
│   │       ├── social/                # SocialAccount, ScheduledPost
│   │       └── leads/                 # Lead, LeadScore, LeadAction
│   │
│   ├── core/                          # NOUVEAU: Engine d'automatisation
│   │   ├── engine.py                  # AutomationEngine - exécute les workflows
│   │   ├── registry.py                # ActionRegistry - enregistre les actions disponibles
│   │   ├── triggers/
│   │   │   ├── base.py                # BaseTrigger abstract
│   │   │   ├── cron.py                # CronTrigger (schedule)
│   │   │   ├── webhook.py             # WebhookTrigger
│   │   │   ├── event.py               # EventTrigger (internal events)
│   │   │   └── manual.py              # ManualTrigger
│   │   ├── actions/
│   │   │   ├── base.py                # BaseAction abstract avec interface standard
│   │   │   ├── builtin/               # Actions built-in
│   │   │   │   ├── http_request.py    # Faire des requêtes HTTP
│   │   │   │   ├── send_email.py      # Envoyer email (SMTP/API)
│   │   │   │   ├── ai_generate.py     # Générer du contenu IA
│   │   │   │   ├── delay.py           # Attendre X temps
│   │   │   │   ├── condition.py       # Branching conditionnel
│   │   │   │   ├── transform.py       # Transformer des données
│   │   │   │   └── notify.py          # Notifications (Slack, Discord, etc.)
│   │   │   └── modules/               # Actions spécifiques aux modules
│   │   │       ├── zombie_actions.py  # scrape, classify, generate, publish
│   │   │       ├── email_actions.py   # add_to_sequence, send_sequence_email
│   │   │       ├── social_actions.py  # post_to_twitter, post_to_linkedin
│   │   │       └── lead_actions.py    # score_lead, tag_lead, assign_lead
│   │   └── scheduler.py               # Scheduler unifié pour tous les triggers
│   │
│   ├── modules/                       # Modules de fonctionnalités
│   │   ├── base.py                    # BaseModule interface
│   │   ├── zombie_blogs/              # Module blogs zombies (code actuel refactoré)
│   │   │   ├── __init__.py
│   │   │   ├── scrapers/              # Scrapers existants
│   │   │   ├── classifier/
│   │   │   ├── generator/
│   │   │   ├── validator/
│   │   │   ├── publisher/
│   │   │   └── pipeline.py
│   │   ├── email_marketing/           # NOUVEAU: Email sequences
│   │   ├── social_media/              # NOUVEAU: Social posting
│   │   └── lead_management/           # NOUVEAU: Lead scoring
│   │
│   └── config/
│       ├── settings.py                # Settings globaux
│       └── modules/
│           ├── zombie_blogs.yaml      # Config blogs (existant)
│           └── ...
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   │   ├── DashboardLayout.jsx
│   │   │   ├── automation/            # NOUVEAU: Composants automation
│   │   │   │   ├── AutomationBuilder.jsx   # Visual workflow builder
│   │   │   │   ├── TriggerConfig.jsx       # Configuration triggers
│   │   │   │   ├── ActionNode.jsx          # Node d'action dans le builder
│   │   │   │   ├── ExecutionLog.jsx        # Logs d'exécution
│   │   │   │   └── ActionPalette.jsx       # Palette d'actions disponibles
│   │   │   └── modules/
│   │   │       ├── zombie/            # Composants actuels
│   │   │       └── ...
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx          # Dashboard global (stats toutes automations)
│   │   │   ├── Automations.jsx        # NOUVEAU: Liste des automatisations
│   │   │   ├── AutomationDetail.jsx   # NOUVEAU: Détail + builder
│   │   │   ├── AutomationRuns.jsx     # NOUVEAU: Historique exécutions
│   │   │   ├── Connections.jsx        # NOUVEAU: Gérer connexions externes
│   │   │   └── modules/
│   │   │       ├── zombie/            # Pages actuelles (BlogsList, ArticlesList, etc.)
│   │   │       └── ...
│   │   └── utils/
│   │       └── api.js
│
└── cli.py                             # CLI unifié (remplace zb)
```

---

## Nouveaux Models Core à Créer

### 1. Automation (automation.py)

```python
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, Enum, ForeignKey
from sqlalchemy.orm import relationship
import enum

class AutomationStatus(enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"

class Automation(Base):
    __tablename__ = "gm_automations"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    description = Column(String(1000))
    module = Column(String(100))  # zombie_blogs, email_marketing, etc. ou null si cross-module

    status = Column(Enum(AutomationStatus), default=AutomationStatus.DRAFT)

    # Workflow definition (JSON)
    # Format: { "nodes": [...], "edges": [...], "variables": {...} }
    workflow = Column(JSON, nullable=False, default=dict)

    # Trigger configuration
    trigger_type = Column(String(50))  # cron, webhook, event, manual
    trigger_config = Column(JSON, default=dict)  # Dépend du type

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
    last_run_at = Column(DateTime)
    run_count = Column(Integer, default=0)

    # Settings
    max_concurrent_runs = Column(Integer, default=1)
    timeout_seconds = Column(Integer, default=3600)
    retry_on_failure = Column(Boolean, default=False)
    max_retries = Column(Integer, default=3)

    # Relations
    steps = relationship("AutomationStep", back_populates="automation")
    runs = relationship("AutomationRun", back_populates="automation")


class AutomationStep(Base):
    __tablename__ = "gm_automation_steps"

    id = Column(Integer, primary_key=True)
    automation_id = Column(Integer, ForeignKey("gm_automations.id"))

    step_order = Column(Integer, nullable=False)
    action_type = Column(String(100), nullable=False)  # http_request, send_email, ai_generate, etc.
    action_config = Column(JSON, default=dict)  # Paramètres de l'action

    # Conditions
    condition = Column(JSON)  # Condition pour exécuter ce step
    on_success = Column(String(50))  # next, goto:step_id, end
    on_failure = Column(String(50))  # retry, skip, abort, goto:step_id

    # Metadata
    name = Column(String(255))
    description = Column(String(500))

    automation = relationship("Automation", back_populates="steps")


class AutomationRun(Base):
    __tablename__ = "gm_automation_runs"

    id = Column(Integer, primary_key=True)
    automation_id = Column(Integer, ForeignKey("gm_automations.id"))

    status = Column(String(50))  # pending, running, completed, failed, cancelled
    trigger_type = Column(String(50))  # Ce qui a déclenché ce run
    trigger_data = Column(JSON)  # Données du trigger (webhook payload, etc.)

    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)

    # Results
    steps_completed = Column(Integer, default=0)
    steps_failed = Column(Integer, default=0)
    output = Column(JSON)  # Résultat final
    error = Column(String(2000))

    # Context passé entre les steps
    context = Column(JSON, default=dict)

    automation = relationship("Automation", back_populates="runs")
    step_logs = relationship("AutomationStepLog", back_populates="run")


class AutomationStepLog(Base):
    __tablename__ = "gm_automation_step_logs"

    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey("gm_automation_runs.id"))
    step_id = Column(Integer, ForeignKey("gm_automation_steps.id"))

    status = Column(String(50))  # pending, running, completed, failed, skipped
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_ms = Column(Integer)

    input_data = Column(JSON)
    output_data = Column(JSON)
    error = Column(String(2000))

    run = relationship("AutomationRun", back_populates="step_logs")
```

### 2. Trigger (triggers.py)

```python
class Trigger(Base):
    __tablename__ = "gm_triggers"

    id = Column(Integer, primary_key=True)
    automation_id = Column(Integer, ForeignKey("gm_automations.id"), unique=True)

    trigger_type = Column(String(50), nullable=False)
    enabled = Column(Boolean, default=True)

    # Cron config
    cron_expression = Column(String(100))  # "0 */4 * * *" = toutes les 4h
    timezone = Column(String(50), default="UTC")

    # Webhook config
    webhook_path = Column(String(255))  # /webhooks/abc123
    webhook_secret = Column(String(255))
    allowed_ips = Column(JSON)  # Liste d'IPs autorisées

    # Event config
    event_name = Column(String(100))  # article_published, lead_scored, etc.
    event_filter = Column(JSON)  # Filtres sur l'event

    # Stats
    last_triggered_at = Column(DateTime)
    trigger_count = Column(Integer, default=0)


class WebhookLog(Base):
    __tablename__ = "gm_webhook_logs"

    id = Column(Integer, primary_key=True)
    trigger_id = Column(Integer, ForeignKey("gm_triggers.id"))

    received_at = Column(DateTime, default=datetime.utcnow)
    method = Column(String(10))
    path = Column(String(255))
    headers = Column(JSON)
    body = Column(JSON)
    ip_address = Column(String(50))

    processed = Column(Boolean, default=False)
    automation_run_id = Column(Integer)
```

### 3. Connection (connections.py)

```python
class ConnectionType(enum.Enum):
    API_KEY = "api_key"
    OAUTH2 = "oauth2"
    SMTP = "smtp"
    DATABASE = "database"
    WEBHOOK = "webhook"

class Connection(Base):
    __tablename__ = "gm_connections"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    service = Column(String(100), nullable=False)  # anthropic, openai, smtp, twitter, etc.
    connection_type = Column(Enum(ConnectionType))

    # Credentials (encrypted)
    credentials = Column(JSON)  # { "api_key": "...", "secret": "..." }

    # OAuth specific
    oauth_access_token = Column(String(2000))
    oauth_refresh_token = Column(String(2000))
    oauth_expires_at = Column(DateTime)

    # Status
    is_valid = Column(Boolean, default=True)
    last_used_at = Column(DateTime)
    last_error = Column(String(500))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
```

---

## Core Engine à Créer

### 1. ActionRegistry (registry.py)

```python
from typing import Dict, Type, List
from .actions.base import BaseAction

class ActionRegistry:
    """Registre central de toutes les actions disponibles"""

    _actions: Dict[str, Type[BaseAction]] = {}

    @classmethod
    def register(cls, action_type: str):
        """Décorateur pour enregistrer une action"""
        def decorator(action_class: Type[BaseAction]):
            cls._actions[action_type] = action_class
            return action_class
        return decorator

    @classmethod
    def get(cls, action_type: str) -> Type[BaseAction]:
        if action_type not in cls._actions:
            raise ValueError(f"Unknown action type: {action_type}")
        return cls._actions[action_type]

    @classmethod
    def list_actions(cls) -> List[dict]:
        """Liste toutes les actions avec leur schéma"""
        return [
            {
                "type": action_type,
                "name": action_class.name,
                "description": action_class.description,
                "module": action_class.module,
                "config_schema": action_class.config_schema,
                "input_schema": action_class.input_schema,
                "output_schema": action_class.output_schema,
            }
            for action_type, action_class in cls._actions.items()
        ]

    @classmethod
    def list_by_module(cls, module: str) -> List[dict]:
        """Liste les actions d'un module spécifique"""
        return [
            a for a in cls.list_actions()
            if a["module"] == module or a["module"] == "core"
        ]
```

### 2. BaseAction (actions/base.py)

```python
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from pydantic import BaseModel

class ActionResult(BaseModel):
    success: bool
    output: Dict[str, Any] = {}
    error: Optional[str] = None
    logs: list = []

class BaseAction(ABC):
    """Interface de base pour toutes les actions"""

    name: str = "Base Action"
    description: str = "Base action description"
    module: str = "core"  # ou zombie_blogs, email_marketing, etc.

    # JSON Schema pour la configuration
    config_schema: dict = {}

    # JSON Schema pour les inputs attendus (du context)
    input_schema: dict = {}

    # JSON Schema pour les outputs produits
    output_schema: dict = {}

    def __init__(self, config: dict, connections: Dict[str, "Connection"] = None):
        self.config = config
        self.connections = connections or {}
        self.validate_config()

    def validate_config(self):
        """Valide la configuration contre le schema"""
        # Implémenter validation JSON Schema
        pass

    @abstractmethod
    async def execute(self, context: dict) -> ActionResult:
        """
        Exécute l'action.

        Args:
            context: Dictionnaire avec les données des steps précédents
                     et les variables de l'automation

        Returns:
            ActionResult avec success, output, et éventuellement error
        """
        pass

    def get_connection(self, service: str) -> "Connection":
        """Récupère une connexion par service"""
        if service not in self.connections:
            raise ValueError(f"Connection not found: {service}")
        return self.connections[service]
```

### 3. AutomationEngine (engine.py)

```python
import asyncio
from datetime import datetime
from typing import Optional
from .registry import ActionRegistry
from ..models.core.automations import Automation, AutomationRun, AutomationStepLog

class AutomationEngine:
    """Moteur d'exécution des automatisations"""

    def __init__(self, db_session):
        self.db = db_session
        self.running_automations: Dict[int, asyncio.Task] = {}

    async def execute(
        self,
        automation: Automation,
        trigger_type: str = "manual",
        trigger_data: dict = None,
        initial_context: dict = None
    ) -> AutomationRun:
        """
        Exécute une automation complète.

        Args:
            automation: L'automation à exécuter
            trigger_type: Ce qui a déclenché l'exécution
            trigger_data: Données du trigger (webhook payload, etc.)
            initial_context: Contexte initial optionnel

        Returns:
            AutomationRun avec les résultats
        """
        # Créer le run
        run = AutomationRun(
            automation_id=automation.id,
            status="running",
            trigger_type=trigger_type,
            trigger_data=trigger_data or {},
            started_at=datetime.utcnow(),
            context=initial_context or {}
        )
        self.db.add(run)
        self.db.commit()

        try:
            # Exécuter chaque step
            steps = sorted(automation.steps, key=lambda s: s.step_order)
            context = dict(initial_context or {})
            context["trigger"] = trigger_data or {}

            for step in steps:
                # Vérifier la condition
                if step.condition and not self._evaluate_condition(step.condition, context):
                    self._log_step(run, step, "skipped")
                    continue

                # Exécuter l'action
                result = await self._execute_step(step, context, run)

                if result.success:
                    # Merger l'output dans le context
                    context[f"step_{step.id}"] = result.output
                    context["last_output"] = result.output
                    run.steps_completed += 1

                    # Gérer on_success
                    if step.on_success == "end":
                        break
                else:
                    run.steps_failed += 1

                    # Gérer on_failure
                    if step.on_failure == "abort":
                        run.status = "failed"
                        run.error = result.error
                        break
                    elif step.on_failure == "retry":
                        # Retry logic
                        pass

            if run.status != "failed":
                run.status = "completed"

            run.output = context.get("last_output", {})

        except Exception as e:
            run.status = "failed"
            run.error = str(e)

        finally:
            run.completed_at = datetime.utcnow()
            run.duration_seconds = (run.completed_at - run.started_at).total_seconds()
            self.db.commit()

        # Émettre event de fin
        await self._emit_event(f"automation_{run.status}", {
            "automation_id": automation.id,
            "run_id": run.id,
            "status": run.status
        })

        return run

    async def _execute_step(
        self,
        step: "AutomationStep",
        context: dict,
        run: AutomationRun
    ) -> "ActionResult":
        """Exécute un step individuel"""

        step_log = AutomationStepLog(
            run_id=run.id,
            step_id=step.id,
            status="running",
            started_at=datetime.utcnow(),
            input_data=self._extract_inputs(step, context)
        )
        self.db.add(step_log)
        self.db.commit()

        try:
            # Récupérer la classe d'action
            action_class = ActionRegistry.get(step.action_type)

            # Instancier avec config et connections
            action = action_class(
                config=self._resolve_variables(step.action_config, context),
                connections=self._get_connections(step.action_config)
            )

            # Exécuter
            result = await action.execute(context)

            step_log.status = "completed" if result.success else "failed"
            step_log.output_data = result.output
            step_log.error = result.error

        except Exception as e:
            result = ActionResult(success=False, error=str(e))
            step_log.status = "failed"
            step_log.error = str(e)

        finally:
            step_log.completed_at = datetime.utcnow()
            step_log.duration_ms = int(
                (step_log.completed_at - step_log.started_at).total_seconds() * 1000
            )
            self.db.commit()

        return result

    def _resolve_variables(self, config: dict, context: dict) -> dict:
        """
        Résout les variables dans la config.
        Ex: "{{trigger.email}}" → valeur du context
        """
        import re

        def replace_var(match):
            var_path = match.group(1)
            value = context
            for key in var_path.split("."):
                value = value.get(key, "")
            return str(value)

        def process(obj):
            if isinstance(obj, str):
                return re.sub(r"\{\{([^}]+)\}\}", replace_var, obj)
            elif isinstance(obj, dict):
                return {k: process(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [process(item) for item in obj]
            return obj

        return process(config)

    async def _emit_event(self, event_name: str, data: dict):
        """Émet un event interne pour déclencher d'autres automations"""
        # Trouver les automations avec ce trigger event
        automations = self.db.query(Automation).join(Trigger).filter(
            Trigger.trigger_type == "event",
            Trigger.event_name == event_name,
            Trigger.enabled == True,
            Automation.status == AutomationStatus.ACTIVE
        ).all()

        for automation in automations:
            # Vérifier le filtre
            trigger = automation.trigger
            if trigger.event_filter:
                if not self._match_filter(trigger.event_filter, data):
                    continue

            # Déclencher l'automation
            asyncio.create_task(self.execute(
                automation,
                trigger_type="event",
                trigger_data={"event": event_name, "data": data}
            ))
```

---

## Actions Built-in à Créer

### 1. HTTP Request

```python
@ActionRegistry.register("http_request")
class HttpRequestAction(BaseAction):
    name = "HTTP Request"
    description = "Make an HTTP request to any URL"
    module = "core"

    config_schema = {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]},
            "headers": {"type": "object"},
            "body": {"type": ["object", "string"]},
            "timeout": {"type": "integer", "default": 30}
        },
        "required": ["url", "method"]
    }

    async def execute(self, context: dict) -> ActionResult:
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=self.config["method"],
                url=self.config["url"],
                headers=self.config.get("headers", {}),
                json=self.config.get("body"),
                timeout=self.config.get("timeout", 30)
            )

            return ActionResult(
                success=response.is_success,
                output={
                    "status_code": response.status_code,
                    "headers": dict(response.headers),
                    "body": response.json() if "json" in response.headers.get("content-type", "") else response.text
                }
            )
```

### 2. AI Generate

```python
@ActionRegistry.register("ai_generate")
class AIGenerateAction(BaseAction):
    name = "AI Generate"
    description = "Generate content using Claude AI"
    module = "core"

    config_schema = {
        "type": "object",
        "properties": {
            "model": {"type": "string", "enum": ["haiku", "sonnet", "opus"], "default": "sonnet"},
            "prompt": {"type": "string"},
            "system_prompt": {"type": "string"},
            "max_tokens": {"type": "integer", "default": 4096},
            "temperature": {"type": "number", "default": 0.7}
        },
        "required": ["prompt"]
    }

    async def execute(self, context: dict) -> ActionResult:
        from anthropic import AsyncAnthropic

        connection = self.get_connection("anthropic")
        client = AsyncAnthropic(api_key=connection.credentials["api_key"])

        model_map = {
            "haiku": "claude-3-haiku-20240307",
            "sonnet": "claude-sonnet-4-20250514",
            "opus": "claude-opus-4-20250514"
        }

        response = await client.messages.create(
            model=model_map[self.config.get("model", "sonnet")],
            max_tokens=self.config.get("max_tokens", 4096),
            system=self.config.get("system_prompt", ""),
            messages=[{"role": "user", "content": self.config["prompt"]}]
        )

        return ActionResult(
            success=True,
            output={
                "content": response.content[0].text,
                "model": response.model,
                "usage": {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens
                }
            }
        )
```

### 3. Send Email

```python
@ActionRegistry.register("send_email")
class SendEmailAction(BaseAction):
    name = "Send Email"
    description = "Send an email via SMTP or API"
    module = "core"

    config_schema = {
        "type": "object",
        "properties": {
            "to": {"type": "array", "items": {"type": "string"}},
            "subject": {"type": "string"},
            "body_html": {"type": "string"},
            "body_text": {"type": "string"},
            "from_name": {"type": "string"},
            "reply_to": {"type": "string"}
        },
        "required": ["to", "subject"]
    }

    async def execute(self, context: dict) -> ActionResult:
        # Implémenter avec SMTP ou Resend/SendGrid API
        pass
```

### 4. Delay

```python
@ActionRegistry.register("delay")
class DelayAction(BaseAction):
    name = "Delay"
    description = "Wait for a specified duration"
    module = "core"

    config_schema = {
        "type": "object",
        "properties": {
            "duration": {"type": "integer", "description": "Duration in seconds"},
            "until": {"type": "string", "format": "date-time", "description": "Wait until specific time"}
        }
    }

    async def execute(self, context: dict) -> ActionResult:
        import asyncio

        if "duration" in self.config:
            await asyncio.sleep(self.config["duration"])
        elif "until" in self.config:
            # Calculer le délai
            pass

        return ActionResult(success=True)
```

### 5. Condition (Branching)

```python
@ActionRegistry.register("condition")
class ConditionAction(BaseAction):
    name = "Condition"
    description = "Evaluate a condition for branching"
    module = "core"

    config_schema = {
        "type": "object",
        "properties": {
            "conditions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string"},
                        "operator": {"type": "string", "enum": ["eq", "ne", "gt", "lt", "contains", "exists"]},
                        "value": {}
                    }
                }
            },
            "logic": {"type": "string", "enum": ["and", "or"], "default": "and"}
        }
    }

    async def execute(self, context: dict) -> ActionResult:
        result = self._evaluate(context)
        return ActionResult(
            success=True,
            output={"result": result, "branch": "true" if result else "false"}
        )
```

---

## Actions Module Zombie Blogs

Convertir les fonctionnalités existantes en actions:

```python
@ActionRegistry.register("zombie_scrape")
class ZombieScrapeAction(BaseAction):
    name = "Scrape Sources"
    description = "Scrape content from configured sources (HN, GitHub, Reddit, etc.)"
    module = "zombie_blogs"

    config_schema = {
        "type": "object",
        "properties": {
            "sources": {"type": "array", "items": {"type": "string"}},
            "max_items": {"type": "integer", "default": 30}
        }
    }

    async def execute(self, context: dict) -> ActionResult:
        from ..modules.zombie_blogs.scrapers.manager import ScraperManager

        manager = ScraperManager()
        events = await manager.scrape_all(
            sources=self.config.get("sources"),
            max_items=self.config.get("max_items", 30)
        )

        return ActionResult(
            success=True,
            output={
                "events_count": len(events),
                "events": [e.to_dict() for e in events[:10]]  # Limiter pour le context
            }
        )


@ActionRegistry.register("zombie_classify")
class ZombieClassifyAction(BaseAction):
    name = "Classify Events"
    description = "Classify scraped events using Claude AI"
    module = "zombie_blogs"


@ActionRegistry.register("zombie_generate")
class ZombieGenerateAction(BaseAction):
    name = "Generate Article"
    description = "Generate a full article from a classification"
    module = "zombie_blogs"


@ActionRegistry.register("zombie_validate")
class ZombieValidateAction(BaseAction):
    name = "Validate Article"
    description = "Validate article quality (SEO, content, structure)"
    module = "zombie_blogs"


@ActionRegistry.register("zombie_publish")
class ZombiePublishAction(BaseAction):
    name = "Publish Article"
    description = "Publish a validated article"
    module = "zombie_blogs"
```

---

## Nouvelles Routes API

### /api/automations

```python
from fastapi import APIRouter, Depends
from typing import List

router = APIRouter(prefix="/automations", tags=["automations"])

@router.get("/", response_model=List[AutomationResponse])
async def list_automations(
    module: str = None,
    status: str = None,
    db = Depends(get_db)
):
    """Liste toutes les automatisations"""
    pass

@router.post("/", response_model=AutomationResponse)
async def create_automation(
    automation: AutomationCreate,
    db = Depends(get_db)
):
    """Créer une nouvelle automatisation"""
    pass

@router.get("/{id}", response_model=AutomationDetailResponse)
async def get_automation(id: int, db = Depends(get_db)):
    """Détails d'une automatisation avec workflow"""
    pass

@router.put("/{id}", response_model=AutomationResponse)
async def update_automation(id: int, data: AutomationUpdate, db = Depends(get_db)):
    """Mettre à jour une automatisation"""
    pass

@router.post("/{id}/run", response_model=AutomationRunResponse)
async def run_automation(id: int, context: dict = None, db = Depends(get_db)):
    """Exécuter manuellement une automatisation"""
    pass

@router.post("/{id}/toggle", response_model=AutomationResponse)
async def toggle_automation(id: int, db = Depends(get_db)):
    """Activer/désactiver une automatisation"""
    pass

@router.get("/{id}/runs", response_model=List[AutomationRunResponse])
async def list_runs(id: int, limit: int = 50, db = Depends(get_db)):
    """Historique des exécutions"""
    pass

@router.get("/runs/{run_id}", response_model=AutomationRunDetailResponse)
async def get_run(run_id: int, db = Depends(get_db)):
    """Détails d'une exécution avec logs des steps"""
    pass
```

### /api/actions

```python
router = APIRouter(prefix="/actions", tags=["actions"])

@router.get("/", response_model=List[ActionSchema])
async def list_actions(module: str = None):
    """Liste toutes les actions disponibles avec leurs schémas"""
    if module:
        return ActionRegistry.list_by_module(module)
    return ActionRegistry.list_actions()

@router.get("/{action_type}", response_model=ActionSchema)
async def get_action_schema(action_type: str):
    """Schéma détaillé d'une action"""
    pass
```

### /api/webhooks

```python
router = APIRouter(prefix="/webhooks", tags=["webhooks"])

@router.post("/{webhook_path}")
async def receive_webhook(webhook_path: str, request: Request, db = Depends(get_db)):
    """Endpoint pour recevoir les webhooks"""
    # Trouver le trigger associé
    # Valider la signature si configurée
    # Déclencher l'automation
    pass
```

### /api/connections

```python
router = APIRouter(prefix="/connections", tags=["connections"])

@router.get("/", response_model=List[ConnectionResponse])
async def list_connections(db = Depends(get_db)):
    """Liste les connexions configurées"""
    pass

@router.post("/", response_model=ConnectionResponse)
async def create_connection(data: ConnectionCreate, db = Depends(get_db)):
    """Ajouter une connexion"""
    pass

@router.post("/{id}/test")
async def test_connection(id: int, db = Depends(get_db)):
    """Tester une connexion"""
    pass

@router.delete("/{id}")
async def delete_connection(id: int, db = Depends(get_db)):
    """Supprimer une connexion"""
    pass
```

---

## Frontend - Nouvelles Pages

### 1. Automations List (pages/Automations.jsx)

```jsx
// Liste des automatisations avec:
// - Filtres par module, status
// - Cards avec: nom, description, module, status, last run, run count
// - Toggle on/off
// - Quick actions: Run, Edit, Delete
// - Bouton "New Automation"
```

### 2. Automation Builder (pages/AutomationDetail.jsx)

```jsx
// Visual workflow builder avec:
// - Trigger configuration (cron, webhook, event, manual)
// - Drag & drop des actions depuis une palette
// - Canvas avec nodes et edges
// - Configuration panel pour chaque node
// - Variables panel (définir et utiliser {{variable}})
// - Test & Debug mode
// - Logs d'exécution récents
```

### 3. Execution Logs (pages/AutomationRuns.jsx)

```jsx
// Timeline des exécutions avec:
// - Status badges
// - Duration
// - Steps completed/failed
// - Expand pour voir les logs détaillés de chaque step
// - Re-run avec même contexte
```

### 4. Connections (pages/Connections.jsx)

```jsx
// Gestion des connexions externes:
// - Add connection wizard
// - OAuth flow pour services supportés
// - Test connection
// - Show last used
```

---

## Migration des Données

### 1. Garder les tables existantes

Les tables `zombie_*` restent intactes. On ajoute les nouvelles tables `gm_*` (growth marketing).

### 2. Créer l'automation par défaut "Zombie Blog Pipeline"

```python
# Créer l'automation qui reproduit le comportement actuel
default_automation = Automation(
    name="Zombie Blog Pipeline",
    description="Full pipeline: Scrape → Classify → Generate → Validate → Publish",
    module="zombie_blogs",
    status=AutomationStatus.ACTIVE,
    trigger_type="cron",
    workflow={
        "nodes": [
            {"id": "1", "type": "zombie_scrape", "config": {}},
            {"id": "2", "type": "zombie_classify", "config": {"batch_size": 20}},
            {"id": "3", "type": "zombie_generate", "config": {"max_articles": 10}},
            {"id": "4", "type": "zombie_validate", "config": {}},
            {"id": "5", "type": "zombie_publish", "config": {"auto_publish": False}}
        ],
        "edges": [
            {"from": "1", "to": "2"},
            {"from": "2", "to": "3"},
            {"from": "3", "to": "4"},
            {"from": "4", "to": "5"}
        ]
    }
)

default_trigger = Trigger(
    automation_id=default_automation.id,
    trigger_type="cron",
    cron_expression="0 */4 * * *",  # Toutes les 4 heures
    enabled=True
)
```

---

## Étapes d'Implémentation Recommandées

### Phase 1: Core Engine (Priorité Haute)
1. Créer les models core (automations, triggers, connections)
2. Implémenter ActionRegistry et BaseAction
3. Implémenter AutomationEngine
4. Créer les actions built-in (http_request, ai_generate, delay, condition)
5. Créer le scheduler unifié

### Phase 2: Migration Zombie Blogs
6. Refactorer le code zombie en module
7. Créer les actions zombie (scrape, classify, generate, validate, publish)
8. Créer l'automation par défaut
9. Tester que le comportement est identique

### Phase 3: API & Frontend
10. Créer les routes API (/automations, /actions, /webhooks, /connections)
11. Créer les pages frontend (Automations, AutomationDetail, Runs, Connections)
12. Implémenter le workflow builder visuel

### Phase 4: Extensions
13. Ajouter les triggers webhook et event
14. Ajouter plus d'actions built-in (send_email, notify)
15. Documenter comment créer de nouvelles actions

---

## Exemple d'Utilisation Finale

Une fois implémenté, tu pourras créer des automatisations comme:

**1. "New Article Notification"**
- Trigger: Event `article_published`
- Steps:
  1. `ai_generate`: Créer un tweet/post LinkedIn
  2. `http_request`: Poster sur Twitter API
  3. `send_email`: Notifier l'équipe

**2. "Lead Scoring on Signup"**
- Trigger: Webhook (from signup form)
- Steps:
  1. `http_request`: Enrichir données avec Clearbit
  2. `condition`: Score > 50?
  3. `send_email`: Email de bienvenue personnalisé
  4. `http_request`: Ajouter à CRM

**3. "Weekly Content Digest"**
- Trigger: Cron `0 9 * * 1` (Lundi 9h)
- Steps:
  1. `http_request`: Récupérer articles de la semaine
  2. `ai_generate`: Créer résumé
  3. `send_email`: Envoyer newsletter

---

## Notes Importantes

1. **Backward Compatibility**: Le système actuel continue de fonctionner pendant la migration
2. **Extensibilité**: Ajouter une action = créer une classe qui hérite de BaseAction
3. **Isolation des Modules**: Chaque module peut avoir ses propres actions, models, et routes
4. **Variables Dynamiques**: `{{trigger.data}}`, `{{step_1.output}}`, etc.
5. **Error Handling**: Chaque step a son propre handling (retry, skip, abort)
6. **Cost Tracking**: Intégré dans le core engine, pas juste pour Claude
