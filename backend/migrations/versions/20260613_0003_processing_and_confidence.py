"""processing status and parser confidence

Revision ID: 20260613_0003
Revises: 20260613_0002
Create Date: 2026-06-13 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20260613_0003"
down_revision: str | None = "20260613_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("processing_error", sa.Text(), nullable=True))
    op.add_column(
        "lab_results",
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.0"),
    )


def downgrade() -> None:
    op.drop_column("lab_results", "confidence_score")
    op.drop_column("reports", "processing_error")
