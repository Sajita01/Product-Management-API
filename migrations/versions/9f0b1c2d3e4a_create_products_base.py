"""create products table (starting point)

This table was first made by hand in Supabase, so no migration
created it. This file lets an empty database be built from zero.
Databases already at a later revision skip it.

Revision ID: 9f0b1c2d3e4a
Revises:
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9f0b1c2d3e4a"
down_revision: Union[str, Sequence[str], None] = None
branch_labels = None
depends_on = None


def upgrade() -> None:

    # The next migration adds the quantity column
    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True
        ),
        sa.PrimaryKeyConstraint("id")
    )

    op.execute("ALTER TABLE products ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:

    # Never delete the products table automatically
    raise RuntimeError("Refusing to drop the products table")
