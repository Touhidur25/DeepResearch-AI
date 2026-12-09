
"""Create project-scoped research memories.

Revision ID: 8a7c2e91b4d6
Revises: f25a1b2c3d4e
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql


revision = "8a7c2e91b4d6"
down_revision = "f25a1b2c3d4e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_memories",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "memory_type",
            sa.String(length=32),
            nullable=False,
        ),
        sa.Column(
            "content",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "content_hash",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "embedding",
            Vector(384),
            nullable=False,
        ),
        sa.Column(
            "source_references",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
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
            "memory_type IN ('finding', 'conclusion', 'context', 'open_question')",
            name="ck_research_memories_memory_type",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_research_memories_confidence",
        ),
        sa.UniqueConstraint(
            "project_id",
            "content_hash",
            name="uq_research_memories_project_content_hash",
        ),
    )

    op.create_index(
        "ix_research_memories_project_id",
        "research_memories",
        ["project_id"],
    )

    op.create_index(
        "ix_research_memories_task_id",
        "research_memories",
        ["task_id"],
    )

    op.create_index(
        "ix_research_memories_project_type",
        "research_memories",
        ["project_id", "memory_type"],
    )

    op.create_index(
        "ix_research_memories_embedding_hnsw",
        "research_memories",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={
            "m": 16,
            "ef_construction": 64,
        },
        postgresql_ops={
            "embedding": "vector_cosine_ops",
        },
    )


def downgrade() -> None:
    op.drop_index(
        "ix_research_memories_embedding_hnsw",
        table_name="research_memories",
    )

    op.drop_index(
        "ix_research_memories_project_type",
        table_name="research_memories",
    )

    op.drop_index(
        "ix_research_memories_task_id",
        table_name="research_memories",
    )

    op.drop_index(
        "ix_research_memories_project_id",
        table_name="research_memories",
    )

    op.drop_table("research_memories")
