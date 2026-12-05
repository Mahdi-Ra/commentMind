"""separate public browser widget keys from private integration keys

Revision ID: 0025
Revises: 0024
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0025"
down_revision: Union[str, None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on = None


def upgrade() -> None:
    op.add_column("sites", sa.Column("widget_key_hash", sa.String(), nullable=True))
    op.create_unique_constraint("uq_sites_widget_key_hash", "sites", ["widget_key_hash"])


def downgrade() -> None:
    op.drop_constraint("uq_sites_widget_key_hash", "sites", type_="unique")
    op.drop_column("sites", "widget_key_hash")
