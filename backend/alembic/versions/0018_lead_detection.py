"""add sales leads

Revision ID: 0018
Revises: 0017
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table("leads",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("site_id", sa.String(), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("comment_id", sa.String(), sa.ForeignKey("comments.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("owner_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lead_type", sa.String(), nullable=False), sa.Column("priority", sa.String(), nullable=False), sa.Column("status", sa.String(), nullable=False, server_default="new"),
        sa.Column("summary", sa.Text(), nullable=False), sa.Column("extracted_data", sa.JSON()), sa.Column("recommended_action", sa.Text()), sa.Column("follow_up_notes", sa.Text()),
        sa.Column("assigned_user_id", sa.String(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_leads_owner_status", "leads", ["owner_id", "status"])
    op.create_index("ix_leads_owner_priority", "leads", ["owner_id", "priority"])

def downgrade() -> None:
    op.drop_index("ix_leads_owner_priority", table_name="leads")
    op.drop_index("ix_leads_owner_status", table_name="leads")
    op.drop_table("leads")
