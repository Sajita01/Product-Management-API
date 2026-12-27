"""Create and use one-time password reset tokens."""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.refresh_tokens import hash_token, revoke_all_for_user
from app.core.security import hash_password
from app.core.settings import settings
from app.database.database import SessionLocal
from app.database.models import PasswordResetToken, User


def cancel_reset_tokens(db: Session, user_id: str) -> None:
    """Mark every unused reset token of a user as used."""

    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user_id,
        PasswordResetToken.used_at.is_(None)
    ).update(
        {PasswordResetToken.used_at: datetime.now(timezone.utc)},
        synchronize_session=False
    )


def deliver_token(email: str, token: str) -> None:
    """Development only: show the token in the server terminal."""

    if settings.ENVIRONMENT != "development":
        return

    print(
        f"\n--- DEVELOPMENT ONLY: password reset for {email} ---\n"
        f"{token}\n"
        f"Valid for {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes\n",
        flush=True
    )


def start_password_reset(email: str) -> None:
    """Runs after the response is sent, so timing reveals nothing."""

    with SessionLocal() as db:
        user = db.query(User).filter(
            func.lower(User.email) == email.lower()
        ).first()

        if user is None or not user.is_active:
            return

        # Only the newest token may work
        cancel_reset_tokens(db, user.id)

        token = secrets.token_urlsafe(32)
        address = user.email

        db.add(PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(timezone.utc) + timedelta(
                minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
            )
        ))
        db.commit()

    deliver_token(address, token)


def finish_password_reset(db: Session, token: str, new_password: str) -> bool:
    """Set the new password. False means the token was refused."""

    # The lock stops two requests from using one token together
    stored = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == hash_token(token)
    ).with_for_update().first()

    if (
        stored is None
        or stored.used_at is not None
        or stored.expires_at <= datetime.now(timezone.utc)
        or not stored.user.is_active
    ):
        return False

    user = stored.user
    user.hashed_password = hash_password(new_password)

    cancel_reset_tokens(db, user.id)
    revoke_all_for_user(db, user.id)
    db.commit()

    return True
