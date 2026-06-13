"""add audit request id

Revision ID: 20260613_0002
Revises: 20260613_0001
Create Date: 2026-06-13 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20260613_0002"
down_revision: str | None = "20260613_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("request_id", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("audit_logs", "request_id")
