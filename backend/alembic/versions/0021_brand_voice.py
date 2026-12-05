"""add brand voice personalization

Revision ID: 0021
Revises: 0020
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: Union[str, None] = "0020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on = None


def upgrade():
    op.add_column("sites", sa.Column("brand_formality", sa.String(), server_default="balanced", nullable=False))
    op.add_column("sites", sa.Column("brand_response_length", sa.String(), server_default="short", nullable=False))
    op.add_column("sites", sa.Column("brand_emoji_usage", sa.String(), server_default="sparingly", nullable=False))
    op.add_column("sites", sa.Column("brand_language_switching", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("sites", sa.Column("brand_preferred_phrases", sa.JSON(), nullable=True))
    op.add_column("sites", sa.Column("brand_avoid_phrases", sa.JSON(), nullable=True))
    op.add_column("sites", sa.Column("brand_guidelines", sa.Text(), nullable=True))
    op.add_column("sites", sa.Column("brand_industry_instructions", sa.Text(), nullable=True))
    op.add_column("sites", sa.Column("brand_escalation_preferences", sa.Text(), nullable=True))
    op.add_column("sites", sa.Column("brand_learning_enabled", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("sites", sa.Column("brand_learned_preferences", sa.JSON(), nullable=True))
    op.create_table(
        "brand_voice_examples",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("site_id", sa.String(), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("example_comment", sa.Text(), nullable=False),
        sa.Column("approved_reply", sa.Text(), nullable=False),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("language", sa.String(), server_default="en", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_brand_voice_examples_site_id", "brand_voice_examples", ["site_id"])
    op.create_table(
        "brand_voice_learning_candidates",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("site_id", sa.String(), sa.ForeignKey("sites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("comment_id", sa.String(), sa.ForeignKey("comments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("preference_key", sa.String(), nullable=False),
        sa.Column("suggested_value", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("site_id", "comment_id", "preference_key", name="uq_brand_voice_candidate_source"),
    )
    op.create_index("ix_brand_voice_learning_candidates_site_id", "brand_voice_learning_candidates", ["site_id"])


def downgrade():
    op.drop_index("ix_brand_voice_learning_candidates_site_id", table_name="brand_voice_learning_candidates")
    op.drop_table("brand_voice_learning_candidates")
    op.drop_index("ix_brand_voice_examples_site_id", table_name="brand_voice_examples")
    op.drop_table("brand_voice_examples")
    for column in ("brand_learned_preferences", "brand_learning_enabled", "brand_escalation_preferences", "brand_industry_instructions", "brand_guidelines", "brand_avoid_phrases", "brand_preferred_phrases", "brand_language_switching", "brand_emoji_usage", "brand_response_length", "brand_formality"):
        op.drop_column("sites", column)
