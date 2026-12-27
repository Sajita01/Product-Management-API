from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.roles import Role
from app.database.database import get_db
from app.database.models import User
from app.schemas.user import RoleUpdate, UserResponse


# Every route in this file is for admins only
router = APIRouter(
    tags=["Administration"],
    dependencies=[Depends(require_roles(Role.ADMIN))]
)


def protect_last_admin(db: Session, user_id: str) -> None:
    """Refuse if this user is the only active admin."""

    # Lock the admin rows, so two requests at the same moment
    # cannot each remove one of the last two admins.
    admins = db.query(User).filter(
        User.role == Role.ADMIN,
        User.is_active.is_(True)
    ).order_by(User.id).with_for_update().all()

    if [admin.id for admin in admins] == [user_id]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This is the last admin. Make another user admin first."
        )


def get_user_or_404(db: Session, user_id: str) -> User:

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return user


# LIST USERS
@router.get("/users/", response_model=list[UserResponse])
def get_users(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):

    return db.query(User).order_by(
        User.created_at, User.id
    ).offset(offset).limit(limit).all()


# CHANGE A USER'S ROLE
@router.patch("/users/{user_id}/role", response_model=UserResponse)
def change_role(
    user_id: UUID,
    data: RoleUpdate,
    db: Session = Depends(get_db)
):

    if data.role != Role.ADMIN:
        protect_last_admin(db, str(user_id))

    user = get_user_or_404(db, str(user_id))
    user.role = data.role

    db.commit()
    db.refresh(user)

    return user


# DELETE A USER
@router.delete("/auth/users/{user_id}")
def delete_user(
    user_id: UUID,
    db: Session = Depends(get_db)
):

    protect_last_admin(db, str(user_id))

    user = get_user_or_404(db, str(user_id))

    db.delete(user)
    db.commit()

    return {
        "message": "User deleted successfully"
    }
