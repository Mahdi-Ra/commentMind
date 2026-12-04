"""add smart auto-reply rules

Revision ID: 0017
Revises: 0016
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sites", sa.Column("automation_mode", sa.String(), server_default="manual_only", nullable=False))
    op.add_column("sites", sa.Column("automation_confidence_threshold", sa.Float(), server_default="0.9", nullable=False))
    op.add_column("sites", sa.Column("automation_allowed_intents", sa.JSON(), nullable=True))
    op.add_column("sites", sa.Column("automation_allowed_sentiments", sa.JSON(), nullable=True))
    op.add_column("sites", sa.Column("automation_escalate_complaints", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("sites", sa.Column("automation_notify_owner", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("comments", sa.Column("automation_decision", sa.String(), nullable=True))
    op.add_column("comments", sa.Column("automation_rule", sa.String(), nullable=True))
    op.add_column("comments", sa.Column("automation_reason", sa.Text(), nullable=True))
    op.add_column("comments", sa.Column("automation_evaluation_version", sa.String(), nullable=True))
    op.create_index("ix_comments_site_automation_decision", "comments", ["site_id", "automation_decision"])
    op.create_index(
        "uq_comments_site_external_id",
        "comments",
        ["site_id", "external_id"],
        unique=True,
        postgresql_where=sa.text("external_id IS NOT NULL AND btrim(external_id) <> ''"),
    )


def downgrade() -> None:
    op.drop_index("ix_comments_site_automation_decision", table_name="comments")
    op.drop_index("uq_comments_site_external_id", table_name="comments")
    op.drop_column("comments", "automation_evaluation_version")
    op.drop_column("comments", "automation_reason")
    op.drop_column("comments", "automation_rule")
    op.drop_column("comments", "automation_decision")
    op.drop_column("sites", "automation_notify_owner")
    op.drop_column("sites", "automation_escalate_complaints")
    op.drop_column("sites", "automation_allowed_sentiments")
    op.drop_column("sites", "automation_allowed_intents")
    op.drop_column("sites", "automation_confidence_threshold")
    op.drop_column("sites", "automation_mode")
