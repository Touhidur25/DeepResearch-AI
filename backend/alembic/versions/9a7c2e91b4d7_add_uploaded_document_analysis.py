"""Add saved AI analysis fields to uploaded research documents.

Revision ID: 9a7c2e91b4d7
Revises: f38c9d2a1b7e
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "9a7c2e91b4d7"
down_revision = "f38c9d2a1b7e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "research_documents",
        sa.Column(
            "analysis",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "research_documents",
        sa.Column("analysis_model", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "research_documents",
        sa.Column(
            "analysis_version",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "research_documents",
        sa.Column(
            "analysis_source_sha256",
            sa.String(length=64),
            nullable=True,
        ),
    )
    op.add_column(
        "research_documents",
        sa.Column(
            "analysis_generated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("research_documents", "analysis_generated_at")
    op.drop_column("research_documents", "analysis_source_sha256")
    op.drop_column("research_documents", "analysis_version")
    op.drop_column("research_documents", "analysis_model")
    op.drop_column("research_documents", "analysis")