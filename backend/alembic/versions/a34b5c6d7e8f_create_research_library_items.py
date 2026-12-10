
"""Create research library items table.

Revision ID: a34b5c6d7e8f
Revises: d30a1b2c3e4f
"""

from alembic import op
import sqlalchemy as sa


revision = "a34b5c6d7e8f"
down_revision = "d30a1b2c3e4f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_library_items",
        sa.Column(
            "id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["research_tasks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "task_id",
            name="uq_research_library_user_task",
        ),
    )

    op.create_index(
        "ix_research_library_items_user_id",
        "research_library_items",
        ["user_id"],
    )

    op.create_index(
        "ix_research_library_items_task_id",
        "research_library_items",
        ["task_id"],
    )

    op.create_index(
        "ix_research_library_items_created_at",
        "research_library_items",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_library_items_created_at",
        table_name="research_library_items",
    )

    op.drop_index(
        "ix_research_library_items_task_id",
        table_name="research_library_items",
    )

    op.drop_index(
        "ix_research_library_items_user_id",
        table_name="research_library_items",
    )

    op.drop_table("research_library_items")
