"""create product and user tables

Revision ID: a87a6381df7c
Revises: 9f0b1c2d3e4a
Create Date: 2026-12-21
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a87a6381df7c"
down_revision: Union[str, Sequence[str], None] = "9f0b1c2d3e4a"
branch_labels = None
depends_on = None


def upgrade() -> None:

    # Create users table
    op.create_table(
        "users",

        sa.Column(
            "id",
            sa.String(length=36),
            nullable=False
        ),

        sa.Column(
            "name",
            sa.String(length=100),
            nullable=False
        ),

        sa.Column(
            "email",
            sa.String(length=100),
            nullable=False
        ),

        sa.Column(
            "hashed_password",
            sa.String(length=255),
            nullable=False
        ),

        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True
        ),

        sa.PrimaryKeyConstraint("id")
    )

    # Unique email index
    op.create_index(
        "ix_users_email",
        "users",
        ["email"],
        unique=True
    )

    # Add quantity to existing products table
    # Existing products receive quantity = 0
    op.add_column(
        "products",
        sa.Column(
            "quantity",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False
        )
    )


def downgrade() -> None:

    # Remove quantity column
    op.drop_column("products", "quantity")

    # Remove users table
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
