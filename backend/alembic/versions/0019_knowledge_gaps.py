"""add knowledge gaps
Revision ID: 0019
Revises: 0018
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op
revision: str = "0019"; down_revision: Union[str, None] = "0018"; branch_labels: Union[str, Sequence[str], None] = None; depends_on = None
def upgrade():
    op.create_table("knowledge_gaps", sa.Column("id", sa.String(), primary_key=True), sa.Column("site_id", sa.String(), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False), sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("topic", sa.String(), nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("example_questions", sa.JSON()), sa.Column("related_comment_ids", sa.JSON()), sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"), sa.Column("knowledge_coverage", sa.String(), nullable=False), sa.Column("priority", sa.String(), nullable=False), sa.Column("status", sa.String(), nullable=False, server_default="open"), sa.Column("suggested_knowledge", sa.Text()), sa.Column("first_detected_at", sa.DateTime(), server_default=sa.func.now()), sa.Column("last_detected_at", sa.DateTime(), server_default=sa.func.now()), sa.Column("resolved_at", sa.DateTime()), sa.UniqueConstraint("site_id", "topic", name="uq_knowledge_gap_site_topic"))
    op.create_index("ix_knowledge_gaps_owner_status", "knowledge_gaps", ["owner_id", "status"])
def downgrade():
    op.drop_index("ix_knowledge_gaps_owner_status", table_name="knowledge_gaps"); op.drop_table("knowledge_gaps")
