
"""Create follow-up researches table.

Revision ID: b7c4e9a12f63
Revises: 8a7c2e91b4d6
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b7c4e9a12f63"
down_revision = "8a7c2e91b4d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "follow_up_researches",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "follow_up_task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "question",
            sa.String(length=500),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "original_task_id != follow_up_task_id",
            name="ck_follow_up_researches_different_tasks",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["research_projects.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["follow_up_task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "follow_up_task_id",
            name="uq_follow_up_researches_follow_up_task_id",
        ),
    )

    op.create_index(
        "ix_follow_up_researches_project_id",
        "follow_up_researches",
        ["project_id"],
    )

    op.create_index(
        "ix_follow_up_researches_original_task_id",
        "follow_up_researches",
        ["original_task_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_follow_up_researches_original_task_id",
        table_name="follow_up_researches",
    )

    op.drop_index(
        "ix_follow_up_researches_project_id",
        table_name="follow_up_researches",
    )

    op.drop_table("follow_up_researches")
