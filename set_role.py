"""Change a user's role from your own computer.

Usage:  python set_role.py someone@example.com admin
"""
import argparse

from sqlalchemy import func

from app.core.roles import Role
from app.database.database import SessionLocal
from app.database.models import User

parser = argparse.ArgumentParser(description="Change a user's role")
parser.add_argument("email")
parser.add_argument("role", choices=[role.value for role in Role])
args = parser.parse_args()

with SessionLocal() as db:
    user = db.query(User).filter(
        func.lower(User.email) == args.email.strip().lower()
    ).first()

    if user is None:
        raise SystemExit("No user has that email. Register first.")

    user.role = Role(args.role)
    db.commit()

print(f"{args.email} is now: {args.role}")
