"""add conversation intelligence insights

Revision ID: 0022
Revises: 0021
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: Union[str, None] = "0021"
branch_labels: Union[str, Sequence[str], None] = None
depends_on = None

def upgrade():
    op.create_table("conversation_insights", sa.Column("id", sa.String(), primary_key=True), sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("site_id", sa.String(), server_default="", nullable=False), sa.Column("category", sa.String(), nullable=False), sa.Column("topic", sa.String(), nullable=False), sa.Column("status", sa.String(), server_default="new", nullable=False), sa.Column("period_start", sa.DateTime(), nullable=False), sa.Column("period_end", sa.DateTime(), nullable=False), sa.Column("payload", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()), sa.UniqueConstraint("owner_id", "site_id", "category", "topic", "period_start", "period_end", name="uq_conversation_insight_period"))
    op.create_index("ix_conversation_insights_owner_id", "conversation_insights", ["owner_id"])
    op.create_index("ix_comments_site_created_at", "comments", ["site_id", "created_at"])
    op.create_index("ix_comments_site_intent_created_at", "comments", ["site_id", "intent", "created_at"])
    op.create_index("ix_leads_owner_created_at", "leads", ["owner_id", "created_at"])

def downgrade():
    op.drop_index("ix_conversation_insights_owner_id", table_name="conversation_insights")
    op.drop_index("ix_leads_owner_created_at", table_name="leads")
    op.drop_index("ix_comments_site_intent_created_at", table_name="comments")
    op.drop_index("ix_comments_site_created_at", table_name="comments")
    op.drop_table("conversation_insights")
