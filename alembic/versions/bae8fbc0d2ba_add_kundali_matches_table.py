"""add kundali_matches table

Revision ID: bae8fbc0d2ba
Revises: 8cd1ebadb016
Create Date: 2026-12-29 13:48:39.708616
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "bae8fbc0d2ba"
down_revision: Union[str, None] = "8cd1ebadb016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kundali_matches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("boy_profile_id", sa.Uuid(), nullable=True),
        sa.Column("girl_profile_id", sa.Uuid(), nullable=True),
        sa.Column("boy_name", sa.String(length=120), nullable=False),
        sa.Column("girl_name", sa.String(length=120), nullable=False),
        sa.Column("boy_input_json", sa.JSON(), nullable=False),
        sa.Column("girl_input_json", sa.JSON(), nullable=False),
        sa.Column("boy_chart_json", sa.JSON(), nullable=False),
        sa.Column("girl_chart_json", sa.JSON(), nullable=False),
        sa.Column("total_score", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("verdict", sa.String(length=60), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["boy_profile_id"], ["birth_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["girl_profile_id"], ["birth_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_kundali_matches_user_id"), "kundali_matches", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_kundali_matches_user_id"), table_name="kundali_matches")
    op.drop_table("kundali_matches")
