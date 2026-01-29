# alembic/env.py
from __future__ import annotations
import os, sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# --- Rendre le paquet racine importable (../)
HERE = os.path.dirname(__file__)
PROJECT_ROOT = os.path.abspath(os.path.join(HERE, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# --- Alembic config (lit le .ini passé avec -c)
config = context.config

# --- Logging depuis le .ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# === IMPORT EXPLICITE DU Base.metadata ===
import core  # <-- ajoute CET import pour forcer le chargement des modèles

from core import Base
target_metadata = Base.metadata

# --- Options neutres (pas d'interpolation problématique)
version_table = config.get_main_option("version_table") or "alembic_version"
version_table_schema = config.get_main_option("version_table_schema") or None

# --- Parser compatible de -x key=value
def _parse_x_args() -> dict:
    args = context.get_x_argument()  # ex: ["url=postgresql://...","flag"]
    out = {}
    for item in args:
        if "=" in item:
            k, v = item.split("=", 1)
            out[k] = v
        else:
            out[item] = True
    return out

xargs = _parse_x_args()
url_from_x = xargs.get("url")
url_from_env = os.getenv("DATABASE_URL")

# --- Lazy read de l'URL depuis le .ini (seulement si nécessaire)
def _get_ini_url() -> str | None:
    try:
        return config.get_main_option("sqlalchemy.url")
    except Exception:
        return None

db_url = url_from_x or url_from_env or _get_ini_url()
if not db_url:
    raise RuntimeError(
        "Aucune URL DB fournie (-x url=..., ou DATABASE_URL, ou sqlalchemy.url dans le .ini)."
    )

# IMPORTANT: ne PAS faire config.set_main_option() -> ça casse avec '%' (interpolation)

def _include_object(obj, name, type_, reflected, compare_to):
    vt_qualified = f"{version_table_schema}.{version_table}" if version_table_schema else version_table
    if type_ == "table" and name in {version_table, vt_qualified}:
        return False
    return True


def run_migrations_offline() -> None:
    """Exécute les migrations en mode 'offline' (sans Engine)."""
    context.configure(
        url=db_url,  # on passe l'URL directement ici
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        include_object=_include_object,
        version_table=version_table,
        version_table_schema=version_table_schema,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Exécute les migrations en mode 'online' (avec Engine/Connection)."""
    # On reconstruit une dict config pour engine_from_config sans toucher au ConfigParser
    configuration = config.get_section(config.config_ini_section, {}) or {}
    configuration["sqlalchemy.url"] = db_url

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_object=_include_object,
            version_table=version_table,
            version_table_schema=version_table_schema,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
