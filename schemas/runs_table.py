# schemas/runs_table.py
from sqlalchemy import (
    Column, Text, Integer, TIMESTAMP, Index, text
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from core import Base

class RunsV2(Base):
    __tablename__ = "runs_v2"  # garde runs_v2 pour éviter tout clash avec core.Run

    id                   = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    tenant_id            = Column(Text, nullable=False)
    user_id              = Column(Text, nullable=True)
    api_key_id           = Column(Text, nullable=True)

    deployment_name      = Column(Text, nullable=True)
    parameters           = Column(JSONB, nullable=True)

    idempotency_key      = Column(Text, nullable=True)
    parent_run_id        = Column(UUID(as_uuid=True), nullable=True)
    prefect_flow_run_id  = Column(Text, nullable=True)

    status               = Column(Text, nullable=False, server_default=text("'submitted'"))
    error                = Column(Text, nullable=True)

    submitted_at         = Column(TIMESTAMP(timezone=True), nullable=False, server_default=func.now())
    started_at           = Column(TIMESTAMP(timezone=True))
    finished_at          = Column(TIMESTAMP(timezone=True))

    billed_seconds       = Column(Integer)
    billed_tokens        = Column(Integer)

    # <-- NOUVEAU: fourre-tout JSONB pour stocker des données additionnelles
    extras               = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    __table_args__ = (
        Index("ix_runs_v2_idempotency_key", "idempotency_key"),
        Index("ix_runs_v2_parent_run_id", "parent_run_id"),
        Index("ix_runs_v2_prefect_flow_run_id", "prefect_flow_run_id"),
        Index("ix_runs_v2_status", "status"),
        # Index GIN pour les requêtes sur extras (contains/->/->>)
        Index("ix_runs_v2_extras_gin", "extras", postgresql_using="gin"),
    )
