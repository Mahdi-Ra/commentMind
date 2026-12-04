"""store comment classifier version

Revision ID: 0015
Revises: 0014
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("comments", sa.Column("classifier_version", sa.String(), nullable=True))
    op.create_index("ix_comments_site_sentiment", "comments", ["site_id", "sentiment"])


def downgrade() -> None:
    op.drop_index("ix_comments_site_sentiment", table_name="comments")
    op.drop_column("comments", "classifier_version")
