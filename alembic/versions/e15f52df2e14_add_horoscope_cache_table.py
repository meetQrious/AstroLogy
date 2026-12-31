"""add horoscope_cache table

Revision ID: e15f52df2e14
Revises: bae8fbc0d2ba
Create Date: 2026-12-29 17:26:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e15f52df2e14"
down_revision: Union[str, None] = "bae8fbc0d2ba"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "horoscope_cache",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rashi_index", sa.Integer(), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("period_key", sa.String(length=24), nullable=False),
        sa.Column("ayanamsa", sa.String(length=24), nullable=False),
        sa.Column("transits_json", sa.JSON(), nullable=False),
        sa.Column("prediction_json", sa.JSON(), nullable=False),
        sa.Column("generated_by", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "rashi_index",
            "period_type",
            "period_key",
            "ayanamsa",
            name="uq_horoscope_sign_period_ayanamsa",
        ),
    )
    op.create_index(
        op.f("ix_horoscope_cache_rashi_index"),
        "horoscope_cache",
        ["rashi_index"],
        unique=False,
    )
    op.create_index(
        op.f("ix_horoscope_cache_period_type"),
        "horoscope_cache",
        ["period_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_horoscope_cache_period_key"),
        "horoscope_cache",
        ["period_key"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_horoscope_cache_period_key"), table_name="horoscope_cache")
    op.drop_index(op.f("ix_horoscope_cache_period_type"), table_name="horoscope_cache")
    op.drop_index(op.f("ix_horoscope_cache_rashi_index"), table_name="horoscope_cache")
    op.drop_table("horoscope_cache")
