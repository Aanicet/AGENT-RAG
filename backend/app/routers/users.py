import uuid

from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin, get_current_user
from app.core.exceptions import PermissionDeniedError
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import LoginLogOut, PasswordReset, UserCreate, UserOut, UserUpdate
from app.services.user_service import UserService
from app.utils.file_utils import IMAGE_EXTENSIONS, delete_file, save_upload

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserOut], summary="List users (admin only)")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[User]:
    items, _ = UserService(db).list_users(page=page, page_size=page_size)
    return items


@router.post("", response_model=UserOut, status_code=201, summary="Create a user (admin only)")
def create_user(payload: UserCreate, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)) -> User:
    return UserService(db).create_user(payload)


@router.get("/{user_id}", response_model=UserOut, summary="Get a user by ID")
def get_user(user_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    if current_user.id != user_id and current_user.role.value != "admin":
        raise PermissionDeniedError("You can only view your own profile")
    return UserService(db).get_or_404(user_id)


@router.patch("/{user_id}", response_model=UserOut, summary="Update a user (admin only)")
def update_user(
    user_id: uuid.UUID, payload: UserUpdate, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)
) -> User:
    return UserService(db).update_user(user_id, payload)


@router.delete("/{user_id}", status_code=204, summary="Delete a user (admin only)")
def delete_user(user_id: uuid.UUID, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)) -> None:
    UserService(db).delete_user(user_id)


@router.post("/{user_id}/reset-password", response_model=UserOut, summary="Reset a user's password (admin only)")
def reset_password(
    user_id: uuid.UUID, payload: PasswordReset, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)
) -> User:
    return UserService(db).reset_password(user_id, payload.new_password)


@router.get("/{user_id}/login-history", response_model=list[LoginLogOut], summary="Get a user's login history")
def login_history(
    user_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list:
    if current_user.id != user_id and current_user.role.value != "admin":
        raise PermissionDeniedError("You can only view your own login history")
    return UserService(db).login_history(user_id)


@router.post("/{user_id}/profile-picture", response_model=UserOut, summary="Upload a profile picture")
async def upload_profile_picture(
    user_id: uuid.UUID,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if current_user.id != user_id and current_user.role.value != "admin":
        raise PermissionDeniedError("You can only update your own profile picture")

    service = UserService(db)
    user = service.get_or_404(user_id)

    content = await file.read()
    if user.profile_picture_path:
        delete_file(user.profile_picture_path)

    _, absolute_path = save_upload(file, content, allowed_extensions=IMAGE_EXTENSIONS)
    user.profile_picture_path = absolute_path
    return service.repo.update(user)
