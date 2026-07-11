"""Create participants_raw and dataset_metadata tables.

Revision ID: 0001
Revises:
Create Date: 2026-07-11
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "participants_raw",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("participant_id", sa.String(16), nullable=False, unique=True, index=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("phone_number", sa.String(20), nullable=False),
        sa.Column("national_id", sa.String(12), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("county", sa.String(60), nullable=False),
        sa.Column("sub_county", sa.String(60), nullable=False),
        sa.Column("ward", sa.String(60), nullable=False),
        sa.Column("settlement", sa.String(80), nullable=False),
        sa.Column("street", sa.String(80), nullable=False),
        sa.Column("occupation", sa.String(80), nullable=False),
        sa.Column("household_size", sa.Integer(), nullable=False),
        sa.Column("education", sa.String(40), nullable=False),
        sa.Column("marital_status", sa.String(30), nullable=False),
        sa.Column("children_count", sa.Integer(), nullable=False),
        sa.Column("monthly_income", sa.Float(), nullable=False),
        sa.Column("savings_balance", sa.Float(), nullable=False),
        sa.Column("debt_balance", sa.Float(), nullable=False),
        sa.Column("loan_amount", sa.Float(), nullable=False),
        sa.Column("health_expenses", sa.Float(), nullable=False),
        sa.Column("chama_name", sa.String(80), nullable=False),
        sa.Column("chama_contribution", sa.Float(), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=False),
        sa.Column("collection_date", sa.Date(), nullable=False),
    )
    op.create_table(
        "dataset_metadata",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(60), nullable=False, unique=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("dataset_metadata")
    op.drop_table("participants_raw")
