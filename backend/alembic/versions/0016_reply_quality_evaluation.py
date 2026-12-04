"""add reply quality evaluation metadata

Revision ID: 0016
Revises: 0015
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("comments", sa.Column("reply_confidence", sa.Float(), nullable=True))
    op.add_column("comments", sa.Column("knowledge_coverage", sa.String(), nullable=True))
    op.add_column("comments", sa.Column("reply_safety_state", sa.String(), nullable=True))
    op.add_column("comments", sa.Column("reply_safety_reason", sa.Text(), nullable=True))
    op.add_column("comments", sa.Column("evidence_references", sa.JSON(), nullable=True))
    op.add_column("comments", sa.Column("reply_evaluation_version", sa.String(), nullable=True))
    op.create_index("ix_comments_site_reply_safety_state", "comments", ["site_id", "reply_safety_state"])


def downgrade() -> None:
    op.drop_index("ix_comments_site_reply_safety_state", table_name="comments")
    op.drop_column("comments", "reply_evaluation_version")
    op.drop_column("comments", "evidence_references")
    op.drop_column("comments", "reply_safety_reason")
    op.drop_column("comments", "reply_safety_state")
    op.drop_column("comments", "knowledge_coverage")
    op.drop_column("comments", "reply_confidence")
