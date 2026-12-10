
"""Add custom URLs to research tasks.

Revision ID: f38c9d2a1b7e
Revises: d57e8f9a0b1c
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "f38c9d2a1b7e"
down_revision = "d57e8f9a0b1c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "research_tasks",
        sa.Column(
            "custom_urls",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "research_tasks",
        "custom_urls",
    )
