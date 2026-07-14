from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import Student, User, UserRole

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=list[schemas.StudentOut])
def list_students(
    q: str | None = None,
    class_level: str | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Student)
    if not include_inactive:
        query = query.filter(Student.is_active == True)  # noqa: E712
    if class_level:
        query = query.filter(Student.class_level == class_level)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Student.full_name.like(like), Student.student_code.like(like)))
    return query.order_by(Student.class_level, Student.class_room, Student.full_name).all()


@router.get("/{student_code}", response_model=schemas.StudentOut)
def get_by_code(student_code: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    student = db.query(Student).filter(
        Student.student_code == student_code, Student.is_active == True  # noqa: E712
    ).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")
    return student


@router.post("", response_model=schemas.StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: schemas.StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if db.query(Student).filter(Student.student_code == payload.student_code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="มีรหัสนักเรียนนี้อยู่แล้ว")

    student = Student(**payload.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


@router.put("/id/{student_id}", response_model=schemas.StudentOut)
def update_student(
    student_id: int,
    payload: schemas.StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียน")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)

    db.commit()
    db.refresh(student)
    return student


@router.post("/promote", response_model=schemas.PromoteResult)
def promote_students(
    payload: schemas.PromoteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    moved_count = (
        db.query(Student)
        .filter(
            Student.class_level == payload.from_class_level,
            Student.class_room == payload.from_class_room,
            Student.is_active == True,  # noqa: E712
        )
        .update({"class_level": payload.to_class_level, "class_room": payload.to_class_room})
    )
    db.commit()
    return schemas.PromoteResult(moved_count=moved_count)
