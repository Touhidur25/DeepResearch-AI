
"""Create research documents table.

Revision ID: d57e8f9a0b1c
Revises: c46d7e8f9a0b
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa


revision = "d57e8f9a0b1c"
down_revision = "c46d7e8f9a0b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_documents",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_filename",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "stored_filename",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "storage_key",
            sa.String(length=500),
            nullable=False,
        ),
        sa.Column(
            "mime_type",
            sa.String(length=100),
            server_default="application/pdf",
            nullable=False,
        ),
        sa.Column(
            "file_size",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "page_count",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "sha256",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "extracted_text",
            sa.Text(),
            server_default="",
            nullable=False,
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
            "file_size > 0",
            name="ck_research_documents_file_size",
        ),
        sa.CheckConstraint(
            "page_count >= 0",
            name="ck_research_documents_page_count",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["research_projects.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "storage_key",
            name="uq_research_documents_storage_key",
        ),
    )

    op.create_index(
        op.f("ix_research_documents_project_id"),
        "research_documents",
        ["project_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_research_documents_sha256"),
        "research_documents",
        ["sha256"],
        unique=False,
    )

    op.create_index(
        op.f("ix_research_documents_created_at"),
        "research_documents",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_research_documents_created_at"),
        table_name="research_documents",
    )

    op.drop_index(
        op.f("ix_research_documents_sha256"),
        table_name="research_documents",
    )

    op.drop_index(
        op.f("ix_research_documents_project_id"),
        table_name="research_documents",
    )

    op.drop_table("research_documents")
