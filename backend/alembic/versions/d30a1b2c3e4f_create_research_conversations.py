
"""Create research conversations and messages.

Revision ID: d30a1b2c3e4f
Revises: c8d5e2f91a34
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "d30a1b2c3e4f"
down_revision = "c8d5e2f91a34"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_conversations",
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
            "task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "title",
            sa.String(length=300),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="active",
            nullable=False,
        ),
        sa.Column(
            "conversation_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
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
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_research_conversations_status",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["research_projects.id"],
            name="fk_research_conversations_project_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["research_tasks.id"],
            name="fk_research_conversations_task_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_research_conversations_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name="pk_research_conversations",
        ),
    )

    op.create_index(
        "ix_research_conversations_project_id",
        "research_conversations",
        ["project_id"],
    )
    op.create_index(
        "ix_research_conversations_task_id",
        "research_conversations",
        ["task_id"],
    )
    op.create_index(
        "ix_research_conversations_user_id",
        "research_conversations",
        ["user_id"],
    )
    op.create_index(
        "ix_research_conversations_user_updated",
        "research_conversations",
        ["user_id", "updated_at"],
    )
    op.create_index(
        "ix_research_conversations_task_created",
        "research_conversations",
        ["task_id", "created_at"],
    )

    op.create_table(
        "research_conversation_messages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "message_index",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=False,
        ),
        sa.Column(
            "content",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "citations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "message_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_research_conversation_messages_role",
        ),
        sa.CheckConstraint(
            "message_index >= 0",
            name="ck_research_conversation_messages_index",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["research_conversations.id"],
            name="fk_research_conversation_messages_conversation_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name="pk_research_conversation_messages",
        ),
    )

    op.create_index(
        "ix_research_conversation_messages_conversation_id",
        "research_conversation_messages",
        ["conversation_id"],
    )
    op.create_index(
        "ix_research_conversation_messages_conversation_created",
        "research_conversation_messages",
        ["conversation_id", "created_at"],
    )
    op.create_index(
        "ix_research_conversation_messages_conversation_index",
        "research_conversation_messages",
        ["conversation_id", "message_index"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_conversation_messages_conversation_index",
        table_name="research_conversation_messages",
    )
    op.drop_index(
        "ix_research_conversation_messages_conversation_created",
        table_name="research_conversation_messages",
    )
    op.drop_index(
        "ix_research_conversation_messages_conversation_id",
        table_name="research_conversation_messages",
    )
    op.drop_table("research_conversation_messages")

    op.drop_index(
        "ix_research_conversations_task_created",
        table_name="research_conversations",
    )
    op.drop_index(
        "ix_research_conversations_user_updated",
        table_name="research_conversations",
    )
    op.drop_index(
        "ix_research_conversations_user_id",
        table_name="research_conversations",
    )
    op.drop_index(
        "ix_research_conversations_task_id",
        table_name="research_conversations",
    )
    op.drop_index(
        "ix_research_conversations_project_id",
        table_name="research_conversations",
    )
    op.drop_table("research_conversations")
