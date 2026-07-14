from datetime import date, datetime, timedelta
from io import BytesIO
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from .. import schemas
from ..auth import require_role
from ..database import get_db
from ..models import Receipt, Sale, Student, User, UserRole, WalletTransaction

router = APIRouter(prefix="/reports", tags=["reports"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _excel_response(headers: list[str], rows: list[list], filename: str) -> StreamingResponse:
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    # Content-Disposition header bytes must be latin-1; Thai filenames need the
    # RFC 5987 filename*= form, with an ASCII fallback for older clients.
    return StreamingResponse(
        buffer,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f"attachment; filename=\"report.xlsx\"; filename*=UTF-8''{quote(filename)}"},
    )


def _date_range(date_from: date | None, date_to: date | None) -> tuple[datetime, datetime]:
    start = datetime.combine(date_from, datetime.min.time()) if date_from else datetime.min
    end = datetime.combine(date_to, datetime.min.time()) + timedelta(days=1) if date_to else datetime.max
    return start, end


@router.get("/sales.xlsx")
def export_sales(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    start, end = _date_range(date_from, date_to)
    sales = (
        db.query(Sale)
        .filter(Sale.created_at >= start, Sale.created_at < end)
        .order_by(Sale.created_at)
        .all()
    )
    rows = [
        [
            s.receipt_no,
            s.created_at.strftime("%Y-%m-%d %H:%M"),
            s.student.full_name if s.student else "",
            s.payment_method.value,
            float(s.subtotal),
            float(s.total),
            s.status.value,
        ]
        for s in sales
    ]
    headers = ["เลขที่ใบเสร็จ", "วันที่เวลา", "นักเรียน", "วิธีชำระ", "ยอดก่อนรวม", "ยอดรวม", "สถานะ"]
    return _excel_response(headers, rows, "รายงานยอดขาย.xlsx")


@router.get("/wallet.xlsx")
def export_wallet(
    date_from: date | None = None,
    date_to: date | None = None,
    student_code: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    start, end = _date_range(date_from, date_to)
    query = db.query(WalletTransaction).filter(
        WalletTransaction.created_at >= start, WalletTransaction.created_at < end
    )
    if student_code:
        query = query.join(Student).filter(Student.student_code == student_code)
    txns = query.order_by(WalletTransaction.created_at).all()

    rows = [
        [
            t.created_at.strftime("%Y-%m-%d %H:%M"),
            t.student.student_code,
            t.student.full_name,
            t.type.value,
            float(t.amount),
            float(t.balance_after),
            t.reference_no or "",
        ]
        for t in txns
    ]
    headers = ["วันที่เวลา", "รหัสนักเรียน", "ชื่อนักเรียน", "ประเภท", "จำนวนเงิน", "คงเหลือหลังทำรายการ", "เลขที่อ้างอิง"]
    return _excel_response(headers, rows, "รายงานเติมเงิน.xlsx")


@router.get("/receipts.xlsx")
def export_receipts(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    start, end = _date_range(date_from, date_to)
    receipts = (
        db.query(Receipt)
        .filter(Receipt.created_at >= start, Receipt.created_at < end)
        .order_by(Receipt.created_at)
        .all()
    )
    rows = [
        [
            r.receipt_no,
            r.created_at.strftime("%Y-%m-%d %H:%M"),
            r.student.student_code,
            r.student.full_name,
            r.term.name if r.term else "",
            float(r.total),
            r.status.value,
        ]
        for r in receipts
    ]
    headers = ["เลขที่ใบเสร็จ", "วันที่เวลา", "รหัสนักเรียน", "ชื่อนักเรียน", "ภาคเรียน", "ยอดรวม", "สถานะ"]
    return _excel_response(headers, rows, "รายงานใบเสร็จ.xlsx")


@router.post("/students/import", response_model=schemas.StudentImportResult)
async def import_students(
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณาอัปโหลดไฟล์ .xlsx เท่านั้น")

    content = await file.read()
    try:
        wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ไม่สามารถอ่านไฟล์ Excel นี้ได้")

    ws = wb.active
    created = 0
    updated = 0
    errors: list[str] = []

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_col=4, values_only=True), start=2):
        student_code, full_name, class_level, class_room = (row + (None, None, None, None))[:4]
        if student_code is None and full_name is None:
            continue  # skip fully blank rows

        student_code = str(student_code).strip() if student_code is not None else ""
        full_name = str(full_name).strip() if full_name is not None else ""
        class_level = str(class_level).strip() if class_level is not None else ""
        class_room = str(class_room).strip() if class_room is not None else ""

        if not student_code or not full_name or not class_level or not class_room:
            errors.append(f"แถวที่ {row_idx}: ข้อมูลไม่ครบ (ต้องมีรหัสนักเรียน, ชื่อ-นามสกุล, ชั้น, ห้อง)")
            continue

        student = db.query(Student).filter(Student.student_code == student_code).first()
        if student:
            student.full_name = full_name
            student.class_level = class_level
            student.class_room = class_room
            updated += 1
        else:
            db.add(Student(student_code=student_code, full_name=full_name, class_level=class_level, class_room=class_room))
            created += 1

    db.commit()
    return schemas.StudentImportResult(created=created, updated=updated, errors=errors)
