import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import HealthRecord, Student, User, UserRole

router = APIRouter(prefix="/students", tags=["students"])

UPLOADS_STUDENTS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "students"
UPLOADS_STUDENTS_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_PHOTO_SIZE = 2 * 1024 * 1024  # 2 MB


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


@router.post("/{student_id}/photo", response_model=schemas.StudentOut)
async def upload_photo(
    student_id: int,
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียน")

    ext = ALLOWED_PHOTO_TYPES.get(file.content_type)
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="รองรับเฉพาะไฟล์รูปภาพ JPEG, PNG หรือ WEBP เท่านั้น"
        )

    content = await file.read()
    if len(content) > MAX_PHOTO_SIZE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ไฟล์รูปภาพต้องมีขนาดไม่เกิน 2MB")

    if student.photo_filename:
        (UPLOADS_STUDENTS_DIR / student.photo_filename).unlink(missing_ok=True)

    filename = f"{student_id}_{uuid.uuid4().hex}.{ext}"
    (UPLOADS_STUDENTS_DIR / filename).write_bytes(content)

    student.photo_filename = filename
    db.commit()
    db.refresh(student)
    return student


@router.get("/{student_id}/health", response_model=list[schemas.HealthRecordOut])
def list_health_records(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if db.get(Student, student_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียน")
    return (
        db.query(HealthRecord)
        .filter(HealthRecord.student_id == student_id)
        .order_by(HealthRecord.record_date.desc())
        .all()
    )


@router.post("/{student_id}/health", response_model=schemas.HealthRecordOut, status_code=status.HTTP_201_CREATED)
def create_health_record(
    student_id: int,
    payload: schemas.HealthRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียน")
    if payload.height_cm is None and payload.weight_kg is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณากรอกส่วนสูงหรือน้ำหนักอย่างน้อย 1 อย่าง")

    record = HealthRecord(
        student_id=student_id,
        record_date=payload.record_date,
        height_cm=payload.height_cm,
        weight_kg=payload.weight_kg,
        note=payload.note,
        recorded_by_user_id=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/health/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_health_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    record = db.get(HealthRecord, record_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบข้อมูลนี้")

    db.delete(record)
    db.commit()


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
