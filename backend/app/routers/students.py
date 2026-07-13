from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user
from ..database import get_db
from ..models import Student, User

router = APIRouter(prefix="/students", tags=["students"])


@router.get("/{student_code}", response_model=schemas.StudentOut)
def get_by_code(student_code: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    student = db.query(Student).filter(
        Student.student_code == student_code, Student.is_active == True  # noqa: E712
    ).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")
    return student
