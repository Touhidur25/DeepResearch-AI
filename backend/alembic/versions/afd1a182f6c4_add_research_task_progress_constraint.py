
"""add research task progress constraint

Revision ID: afd1a182f6c4
Revises: 152c82cb9d3a
Create Date: 2026-12-06 14:43:56.975917

"""

from typing import Sequence, Union

from alembic import op


revision: str = "afd1a182f6c4"
down_revision: Union[str, Sequence[str], None] = "152c82cb9d3a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_research_tasks_progress",
        "research_tasks",
        "progress BETWEEN 0 AND 100",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_research_tasks_progress",
        "research_tasks",
        type_="check",
    )
