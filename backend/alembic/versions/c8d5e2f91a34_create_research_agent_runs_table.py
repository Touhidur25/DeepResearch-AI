
"""Create research agent runs table.

Revision ID: c8d5e2f91a34
Revises: b7c4e9a12f63
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "c8d5e2f91a34"
down_revision = "b7c4e9a12f63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_agent_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "agent_name",
            sa.String(length=100),
            nullable=False,
        ),
        sa.Column(
            "agent_role",
            sa.String(length=150),
            nullable=False,
        ),
        sa.Column(
            "execution_type",
            sa.String(length=30),
            server_default="agent",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="running",
            nullable=False,
        ),
        sa.Column(
            "current_activity",
            sa.String(length=500),
            nullable=True,
        ),
        sa.Column(
            "input_summary",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "output_summary",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "error_type",
            sa.String(length=200),
            nullable=True,
        ),
        sa.Column(
            "prompt_tokens",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "completion_tokens",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "total_tokens",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "duration_ms",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "run_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'failed', 'skipped')",
            name="ck_research_agent_runs_status",
        ),
        sa.CheckConstraint(
            "prompt_tokens IS NULL OR prompt_tokens >= 0",
            name="ck_research_agent_runs_prompt_tokens",
        ),
        sa.CheckConstraint(
            "completion_tokens IS NULL OR completion_tokens >= 0",
            name="ck_research_agent_runs_completion_tokens",
        ),
        sa.CheckConstraint(
            "total_tokens IS NULL OR total_tokens >= 0",
            name="ck_research_agent_runs_total_tokens",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="ck_research_agent_runs_duration_ms",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_research_agent_runs_task_id",
        "research_agent_runs",
        ["task_id"],
    )

    op.create_index(
        "ix_research_agent_runs_status",
        "research_agent_runs",
        ["status"],
    )

    op.create_index(
        "ix_research_agent_runs_task_created",
        "research_agent_runs",
        ["task_id", "created_at"],
    )

    op.create_index(
        "ix_research_agent_runs_task_status",
        "research_agent_runs",
        ["task_id", "status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_agent_runs_task_status",
        table_name="research_agent_runs",
    )

    op.drop_index(
        "ix_research_agent_runs_task_created",
        table_name="research_agent_runs",
    )

    op.drop_index(
        "ix_research_agent_runs_status",
        table_name="research_agent_runs",
    )

    op.drop_index(
        "ix_research_agent_runs_task_id",
        table_name="research_agent_runs",
    )

    op.drop_table("research_agent_runs")
