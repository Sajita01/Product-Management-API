"""Create, replace and cancel refresh tokens.

The user receives the real token once. The database keeps only its hash.
"""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.settings import settings
from app.database.models import RefreshToken, User


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_refresh_token(
    db: Session,
    user_id: str,
    family_id: str | None = None
) -> str:
    """Add a new refresh token. The caller must commit."""

    token = secrets.token_urlsafe(32)

    db.add(RefreshToken(
        user_id=user_id,
        token_hash=hash_token(token),
        # Every token that comes from the same login shares one family
        family_id=family_id or str(uuid.uuid4()),
        expires_at=datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
    ))

    return token


def revoke_family(db: Session, family_id: str) -> None:
    """Cancel every token from one login. The caller must commit."""

    db.query(RefreshToken).filter(
        RefreshToken.family_id == family_id,
        RefreshToken.revoked_at.is_(None)
    ).update(
        {RefreshToken.revoked_at: datetime.now(timezone.utc)},
        synchronize_session=False
    )


def revoke_all_for_user(db: Session, user_id: str) -> None:
    """Cancel every login of one user. The caller must commit."""

    db.query(RefreshToken).filter(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked_at.is_(None)
    ).update(
        {RefreshToken.revoked_at: datetime.now(timezone.utc)},
        synchronize_session=False
    )


def find_and_lock(db: Session, token: str) -> RefreshToken | None:
    """Find a token and lock its row until commit or rollback."""

    return db.query(RefreshToken).filter(
        RefreshToken.token_hash == hash_token(token)
    ).with_for_update().first()


def rotate_refresh_token(db: Session, token: str) -> tuple[User, str] | None:
    """Swap an old refresh token for a new one. None means refused."""

    stored = find_and_lock(db, token)

    if stored is None:
        return None

    # Used or cancelled before: it may be stolen, so cancel the whole login
    if stored.revoked_at is not None:
        revoke_family(db, stored.family_id)
        db.commit()
        return None

    now = datetime.now(timezone.utc)
    user = stored.user

    if stored.expires_at <= now or not user.is_active:
        return None

    stored.revoked_at = now
    new_token = create_refresh_token(db, user.id, stored.family_id)
    db.commit()

    return user, new_token


def revoke_refresh_token(db: Session, token: str) -> None:
    """Log out: cancel the login that this token belongs to."""

    stored = find_and_lock(db, token)

    if stored is not None:
        revoke_family(db, stored.family_id)

    db.commit()
