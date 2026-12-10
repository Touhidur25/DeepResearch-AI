
"""Create research update items.

Revision ID: c46d7e8f9a0b
Revises: b35c6d7e8f9a
"""

from alembic import op
import sqlalchemy as sa


revision = "c46d7e8f9a0b"
down_revision = "b35c6d7e8f9a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_update_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("monitor_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=1000), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("published_date", sa.String(length=100), nullable=True),
        sa.Column(
            "is_read",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["monitor_id"],
            ["research_update_monitors.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "monitor_id",
            "url",
            name="uq_research_update_item_monitor_url",
        ),
    )

    op.create_index(
        "ix_research_update_items_monitor_id",
        "research_update_items",
        ["monitor_id"],
    )
    op.create_index(
        "ix_research_update_items_is_read",
        "research_update_items",
        ["is_read"],
    )
    op.create_index(
        "ix_research_update_items_detected_at",
        "research_update_items",
        ["detected_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_update_items_detected_at",
        table_name="research_update_items",
    )
    op.drop_index(
        "ix_research_update_items_is_read",
        table_name="research_update_items",
    )
    op.drop_index(
        "ix_research_update_items_monitor_id",
        table_name="research_update_items",
    )
    op.drop_table("research_update_items")
