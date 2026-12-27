"""add role to users

Revision ID: b3f1c2d4e5a6
Revises: a87a6381df7c
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3f1c2d4e5a6"
down_revision: Union[str, Sequence[str], None] = "a87a6381df7c"
branch_labels = None
depends_on = None


def upgrade() -> None:

    # Existing users receive role = 'viewer'
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            server_default="viewer",
            nullable=False
        )
    )

    # PostgreSQL itself refuses any other role
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('admin', 'editor', 'viewer')"
    )


def downgrade() -> None:

    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_column("users", "role")
