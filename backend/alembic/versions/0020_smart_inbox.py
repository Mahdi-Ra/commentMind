"""add smart inbox workflow
Revision ID: 0020
Revises: 0019
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op
revision: str = "0020"; down_revision: Union[str, None] = "0019"; branch_labels: Union[str, Sequence[str], None] = None; depends_on = None
def upgrade():
    op.add_column("comments", sa.Column("workflow_status", sa.String(), server_default="new", nullable=False))
    op.add_column("comments", sa.Column("internal_note", sa.Text(), nullable=True))
    op.create_index("ix_comments_site_workflow_status", "comments", ["site_id", "workflow_status"])
def downgrade():
    op.drop_index("ix_comments_site_workflow_status", table_name="comments"); op.drop_column("comments", "internal_note"); op.drop_column("comments", "workflow_status")
