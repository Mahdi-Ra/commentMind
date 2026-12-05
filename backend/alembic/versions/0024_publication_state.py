"""track confirmed reply publication

Revision ID: 0024
Revises: 0023
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0024"
down_revision: Union[str, None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "comments",
        sa.Column("publication_state", sa.String(), server_default="unknown", nullable=False),
    )
    op.create_index(
        "ix_comments_site_publication_state",
        "comments",
        ["site_id", "publication_state"],
    )


def downgrade() -> None:
    op.drop_index("ix_comments_site_publication_state", table_name="comments")
    op.drop_column("comments", "publication_state")
