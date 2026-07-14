from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import Grade, Student, User, UserRole

router = APIRouter(prefix="/grades", tags=["grades"])


@router.get("/student/{student_id}", response_model=list[schemas.GradeOut])
def list_grades(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(Grade)
        .filter(Grade.student_id == student_id)
        .order_by(Grade.term.desc(), Grade.subject)
        .all()
    )


@router.post("/student/{student_id}", response_model=schemas.GradeOut, status_code=status.HTTP_201_CREATED)
def create_grade(
    student_id: int,
    payload: schemas.GradeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียน")

    grade = Grade(student_id=student_id, recorded_by_user_id=current_user.id, **payload.model_dump())
    db.add(grade)
    db.commit()
    db.refresh(grade)
    return grade


@router.put("/{grade_id}", response_model=schemas.GradeOut)
def update_grade(
    grade_id: int,
    payload: schemas.GradeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    grade = db.get(Grade, grade_id)
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบข้อมูลคะแนนนี้")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(grade, field, value)

    db.commit()
    db.refresh(grade)
    return grade


@router.delete("/{grade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_grade(
    grade_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    grade = db.get(Grade, grade_id)
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบข้อมูลคะแนนนี้")

    db.delete(grade)
    db.commit()
