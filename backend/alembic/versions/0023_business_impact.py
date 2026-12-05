"""add business impact assumption

Revision ID: 0023
Revises: 0022
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: Union[str, None] = "0022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("manual_comment_handling_seconds", sa.Integer(), server_default="180", nullable=False))
    op.create_index("ix_comments_site_automation_processed_at", "comments", ["site_id", "automation_decision", "processed_at"])

def downgrade():
    op.drop_index("ix_comments_site_automation_processed_at", table_name="comments")
    op.drop_column("users", "manual_comment_handling_seconds")
