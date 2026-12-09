
"""Create research chunks table for RAG.

Revision ID: f25a1b2c3d4e
Revises: d4a7c9e21f63
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql


revision = "f25a1b2c3d4e"
down_revision = "d4a7c9e21f63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "research_chunks",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "chunk_type",
            sa.String(length=32),
            nullable=False,
            server_default="source_content",
        ),
        sa.Column(
            "chunk_index",
            sa.Integer(),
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
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "embedding_model",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "task_id",
            "source_id",
            "chunk_type",
            "chunk_index",
            name="uq_research_chunks_task_source_type_index",
        ),
    )

    op.create_index(
        "ix_research_chunks_task_id",
        "research_chunks",
        ["task_id"],
    )

    op.create_index(
        "ix_research_chunks_source_id",
        "research_chunks",
        ["source_id"],
    )

    op.create_index(
        "ix_research_chunks_embedding_hnsw",
        "research_chunks",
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
        "ix_research_chunks_embedding_hnsw",
        table_name="research_chunks",
    )

    op.drop_index(
        "ix_research_chunks_source_id",
        table_name="research_chunks",
    )

    op.drop_index(
        "ix_research_chunks_task_id",
        table_name="research_chunks",
    )

    op.drop_table("research_chunks")
