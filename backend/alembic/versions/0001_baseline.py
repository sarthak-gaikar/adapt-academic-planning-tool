"""Initial baseline schema for ADAPT

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-26
"""
from typing import Sequence, Union
from alembic import op
from sqlalchemy import text

from app.database import Base
import app.models  # noqa: F401

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if "postgresql" in bind.dialect.name.lower():
        bind.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
