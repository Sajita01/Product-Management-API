import uuid

from sqlalchemy import (
    BigInteger,
    Column,
    String,
    Text,
    Numeric,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Identity,
    Integer,
    func,
    text
)
from sqlalchemy.orm import relationship

from app.core.roles import Role
from app.database.database import Base


# PRODUCT MODEL
class Product(Base):
    __tablename__ = "products"

    # PostgreSQL column: BIGINT. The database generates the number.
    id = Column(
        BigInteger,
        Identity(),
        primary_key=True
    )

    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2), nullable=False)

    quantity = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


# USER MODEL
class User(Base):
    __tablename__ = "users"

    # PostgreSQL column: VARCHAR(36). Python generates the text ID.
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    # Stored as text: 'admin', 'editor' or 'viewer'
    role = Column(
        Enum(
            Role,
            values_callable=lambda roles: [role.value for role in roles],
            native_enum=False,
            create_constraint=True,
            name="ck_users_role",
            length=20
        ),
        nullable=False,
        default=Role.VIEWER,
        server_default=Role.VIEWER.value
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    # One user can have many refresh tokens
    refresh_tokens = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )


# REFRESH TOKEN MODEL
class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(BigInteger, Identity(), primary_key=True)

    user_id = Column(
        String(36),
        ForeignKey(
            "users.id",
            name="fk_refresh_tokens_user_id",
            ondelete="CASCADE"
        ),
        index=True,
        nullable=False
    )

    # Only the SHA-256 hash is stored, never the real token
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    family_id = Column(String(36), index=True, nullable=False)

    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    user = relationship("User", back_populates="refresh_tokens")


# PASSWORD RESET TOKEN MODEL
class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(BigInteger, Identity(), primary_key=True)

    user_id = Column(
        String(36),
        ForeignKey(
            "users.id",
            name="fk_password_reset_tokens_user_id",
            ondelete="CASCADE"
        ),
        index=True,
        nullable=False
    )

    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    user = relationship("User")
