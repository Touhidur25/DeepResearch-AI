
"""add research task events and queued status

Revision ID: fd9fe7ea4097
Revises: 9662c74dccd6
Create Date: 2026-12-06 13:50:07.724585

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# Revision identifiers
revision: str = "fd9fe7ea4097"
down_revision: Union[str, Sequence[str], None] = "9662c74dccd6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Update research task status constraint
    op.drop_constraint(
        "ck_research_tasks_status",
        "research_tasks",
        type_="check",
    )

    op.create_check_constraint(
        "ck_research_tasks_status",
        "research_tasks",
        "status IN ('pending', 'queued', 'running', 'completed', 'failed', 'cancelled')",
    )

    # Create research task events table
    op.create_table(
        "research_task_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column(
            "event_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IS NULL OR status IN "
            "('pending', 'queued', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_research_task_events_status",
        ),
        sa.CheckConstraint(
            "progress IS NULL OR progress BETWEEN 0 AND 100",
            name="ck_research_task_events_progress",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes
    op.create_index(
        "ix_research_task_events_task_created",
        "research_task_events",
        ["task_id", "created_at"],
        unique=False,
    )

    op.create_index(
        op.f("ix_research_task_events_task_id"),
        "research_task_events",
        ["task_id"],
        unique=False,
    )


def downgrade() -> None:
    # Drop research task events indexes and table
    op.drop_index(
        op.f("ix_research_task_events_task_id"),
        table_name="research_task_events",
    )

    op.drop_index(
        "ix_research_task_events_task_created",
        table_name="research_task_events",
    )

    op.drop_table("research_task_events")

    # Restore previous research task status constraint
    op.drop_constraint(
        "ck_research_tasks_status",
        "research_tasks",
        type_="check",
    )

    op.create_check_constraint(
        "ck_research_tasks_status",
        "research_tasks",
        "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
    )
