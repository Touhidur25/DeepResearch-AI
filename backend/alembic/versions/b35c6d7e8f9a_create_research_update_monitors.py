
"""Create research update monitors.

Revision ID: b35c6d7e8f9a
Revises: a34b5c6d7e8f
"""

from alembic import op
import sqlalchemy as sa


revision = "b35c6d7e8f9a"
down_revision = "a34b5c6d7e8f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_update_monitors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("library_item_id", sa.Uuid(), nullable=False),
        sa.Column(
            "interval_hours",
            sa.Integer(),
            server_default="24",
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column(
            "last_checked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "next_check_at",
            sa.DateTime(timezone=True),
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
            "interval_hours >= 1 AND interval_hours <= 168",
            name="ck_research_update_monitor_interval",
        ),
        sa.ForeignKeyConstraint(
            ["library_item_id"],
            ["research_library_items.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "library_item_id",
            name="uq_research_update_monitor_library_item",
        ),
    )

    op.create_index(
        "ix_research_update_monitors_library_item_id",
        "research_update_monitors",
        ["library_item_id"],
    )
    op.create_index(
        "ix_research_update_monitors_is_active",
        "research_update_monitors",
        ["is_active"],
    )
    op.create_index(
        "ix_research_update_monitors_next_check_at",
        "research_update_monitors",
        ["next_check_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_update_monitors_next_check_at",
        table_name="research_update_monitors",
    )
    op.drop_index(
        "ix_research_update_monitors_is_active",
        table_name="research_update_monitors",
    )
    op.drop_index(
        "ix_research_update_monitors_library_item_id",
        table_name="research_update_monitors",
    )
    op.drop_table("research_update_monitors")
