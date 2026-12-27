from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import User
from app.schemas.user import (
    ChangePassword,
    ForgotPassword,
    ResetPassword,
    UserCreate,
    UserResponse
)
from app.core.dependencies import get_current_user
from app.core.refresh_tokens import (
    create_refresh_token,
    revoke_all_for_user,
    revoke_refresh_token,
    rotate_refresh_token
)
from app.core.password_reset import finish_password_reset, start_password_reset
from app.core.security import hash_password
from app.core.settings import settings

from fastapi.security import OAuth2PasswordRequestForm

from app.schemas.token import RefreshTokenRequest, Token
from app.core.security import verify_password, create_access_token

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):

    # Check whether email already exists
    existing_user = db.query(User).filter(
        func.lower(User.email) == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered"
        )

    # Hash the password
    hashed_password = hash_password(user_data.password)

    # Create new user
    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hashed_password
    )

    # Save user
    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        # Two requests used the same email at the same moment.
        # The unique index in PostgreSQL rejected the second one.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered"
        )

    db.refresh(new_user)

    return new_user


@router.post("/login", response_model=Token)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    # Find user using email
    user = db.query(User).filter(
        func.lower(User.email) == form_data.username.strip().lower()
    ).first()

    # Check whether user exists and password is correct
    if not user or not verify_password(
        form_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Check whether account is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )

    # Generate JWT access token
    access_token = create_access_token(
        data={"sub": str(user.id)}
    )

    # Generate refresh token and save its hash
    refresh_token = create_refresh_token(db, user.id)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh", response_model=Token)
def refresh_tokens(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):

    result = rotate_refresh_token(db, data.refresh_token)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user, new_refresh_token = result

    return {
        "access_token": create_access_token(data={"sub": str(user.id)}),
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }


@router.post("/logout")
def logout_user(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):

    revoke_refresh_token(db, data.refresh_token)

    # Same answer for a valid or unknown token
    return {
        "message": "Logged out successfully"
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):

    return current_user


@router.post("/change-password")
def change_password(
    data: ChangePassword,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Knowing the old password proves it is really the account owner
    if not verify_password(
        data.current_password,
        current_user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    if data.new_password == data.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different"
        )

    current_user.hashed_password = hash_password(data.new_password)

    # Every device must log in again with the new password
    revoke_all_for_user(db, current_user.id)
    db.commit()

    return {
        "message": "Password changed. Please log in again."
    }


@router.post("/forgot-password")
def forgot_password(
    data: ForgotPassword,
    background_tasks: BackgroundTasks
):

    # No email service is connected, so this works in development only
    if settings.ENVIRONMENT != "development":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset by email is not set up"
        )

    background_tasks.add_task(start_password_reset, data.email)

    # Same answer whether or not the account exists
    return {
        "message": "If that account exists, reset instructions were sent."
    }


@router.post("/reset-password")
def reset_password(
    data: ResetPassword,
    db: Session = Depends(get_db)
):

    if not finish_password_reset(db, data.token, data.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )

    return {
        "message": "Password reset. Please log in."
    }
