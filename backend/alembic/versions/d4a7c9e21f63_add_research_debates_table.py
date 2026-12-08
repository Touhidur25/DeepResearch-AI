
"""add research debates table

Revision ID: d4a7c9e21f63
Revises: e7b4c91a2d60
Create Date: 2026-12-08

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d4a7c9e21f63"
down_revision: Union[str, Sequence[str], None] = "e7b4c91a2d60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "research_debates",
        sa.Column(
            "id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "proposition",
            sa.String(length=1000),
            nullable=False,
        ),
        sa.Column(
            "focus",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "result",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="ck_research_debates_status",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_research_debates_task_id"),
        "research_debates",
        ["task_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_research_debates_status"),
        "research_debates",
        ["status"],
        unique=False,
    )

    op.create_index(
        "ix_research_debates_task_created",
        "research_debates",
        ["task_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_debates_task_created",
        table_name="research_debates",
    )

    op.drop_index(
        op.f("ix_research_debates_status"),
        table_name="research_debates",
    )

    op.drop_index(
        op.f("ix_research_debates_task_id"),
        table_name="research_debates",
    )

    op.drop_table("research_debates")
