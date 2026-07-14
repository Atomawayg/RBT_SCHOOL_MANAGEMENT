from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import hash_password, require_role
from ..database import get_db
from ..models import User, UserRole

router = APIRouter(prefix="/users", tags=["users"])

MIN_PASSWORD_LENGTH = 6


@router.get("", response_model=list[schemas.UserOut])
def list_users(db: Session = Depends(get_db), current_user: User = Depends(require_role(UserRole.admin))):
    return db.query(User).order_by(User.username).all()


@router.post("", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if len(payload.password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"รหัสผ่านต้องมีอย่างน้อย {MIN_PASSWORD_LENGTH} ตัวอักษร",
        )
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="มีชื่อผู้ใช้นี้อยู่แล้ว")

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _would_remove_last_admin(db: Session, user: User) -> bool:
    if user.role != UserRole.admin:
        return False
    remaining = (
        db.query(User)
        .filter(User.role == UserRole.admin, User.is_active == True, User.id != user.id)  # noqa: E712
        .count()
    )
    return remaining == 0


@router.put("/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบผู้ใช้งานนี้")

    data = payload.model_dump(exclude_unset=True)
    is_demoting_or_deactivating = data.get("is_active") is False or data.get("role") == UserRole.staff

    if user.id == current_user.id and is_demoting_or_deactivating:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="ไม่สามารถปิดใช้งานหรือลดสิทธิ์บัญชีของตัวเองได้"
        )
    if is_demoting_or_deactivating and _would_remove_last_admin(db, user):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="ต้องมีผู้ดูแลระบบที่ใช้งานอยู่อย่างน้อย 1 คนเสมอ"
        )

    for field, value in data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/reset-password", response_model=schemas.UserOut)
def reset_password(
    user_id: int,
    payload: schemas.PasswordResetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบผู้ใช้งานนี้")
    if len(payload.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"รหัสผ่านต้องมีอย่างน้อย {MIN_PASSWORD_LENGTH} ตัวอักษร",
        )

    user.password_hash = hash_password(payload.new_password)
    db.commit()
    db.refresh(user)
    return user
