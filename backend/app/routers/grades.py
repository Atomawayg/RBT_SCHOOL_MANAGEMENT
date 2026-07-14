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


@router.get("/student/{student_id}/summary", response_model=schemas.GradeSummaryOut)
def grade_summary(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    grades = db.query(Grade).filter(Grade.student_id == student_id).all()

    scores = [g.score for g in grades if g.score is not None]
    overall_average_score = round(sum(scores) / len(scores), 2) if scores else None

    grade_points = []
    for g in grades:
        if g.grade_letter is not None:
            try:
                grade_points.append(float(g.grade_letter))
            except ValueError:
                pass
    overall_average_grade_point = round(sum(grade_points) / len(grade_points), 2) if grade_points else None

    by_term: dict[str, list[Grade]] = {}
    for g in grades:
        by_term.setdefault(g.term, []).append(g)

    terms = []
    for term, term_grades in sorted(by_term.items(), reverse=True):
        term_scores = [g.score for g in term_grades if g.score is not None]
        terms.append(
            schemas.TermGradeSummary(
                term=term,
                average_score=round(sum(term_scores) / len(term_scores), 2) if term_scores else None,
                subject_count=len(term_grades),
            )
        )

    return schemas.GradeSummaryOut(
        overall_average_score=overall_average_score,
        overall_average_grade_point=overall_average_grade_point,
        terms=terms,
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
