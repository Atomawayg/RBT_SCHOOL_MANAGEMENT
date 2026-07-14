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
from ..models import PaymentMethod, Product, Receipt, Sale, SaleItem, SaleStatus, Student, User, UserRole, WalletTransaction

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


@router.get("/dashboard", response_model=schemas.DashboardOut)
def dashboard(db: Session = Depends(get_db), current_user: User = Depends(require_role(UserRole.admin))):
    today_start = datetime.combine(date.today(), datetime.min.time())
    today_end = today_start + timedelta(days=1)

    today_sales = (
        db.query(Sale)
        .filter(Sale.created_at >= today_start, Sale.created_at < today_end, Sale.status == SaleStatus.completed)
        .all()
    )
    cash_total = sum(float(s.total) for s in today_sales if s.payment_method == PaymentMethod.cash)
    wallet_total = sum(float(s.total) for s in today_sales if s.payment_method == PaymentMethod.wallet)

    thirty_days_ago = today_start - timedelta(days=30)
    recent_items = (
        db.query(SaleItem)
        .join(Sale)
        .filter(Sale.created_at >= thirty_days_ago, Sale.status == SaleStatus.completed)
        .all()
    )
    qty_by_product: dict[int, int] = {}
    name_by_product: dict[int, str] = {}
    for item in recent_items:
        qty_by_product[item.product_id] = qty_by_product.get(item.product_id, 0) + item.qty
        name_by_product[item.product_id] = item.product.name
    top_products = sorted(qty_by_product.items(), key=lambda kv: kv[1], reverse=True)[:5]

    low_stock = (
        db.query(Product)
        .filter(Product.is_active == True, Product.stock_qty <= Product.low_stock_threshold)  # noqa: E712
        .order_by(Product.stock_qty)
        .all()
    )

    active_students_count = db.query(Student).filter(Student.is_active == True).count()  # noqa: E712

    return schemas.DashboardOut(
        today_sales_count=len(today_sales),
        today_cash_total=round(cash_total, 2),
        today_wallet_total=round(wallet_total, 2),
        today_total=round(cash_total + wallet_total, 2),
        top_products=[
            schemas.TopProductOut(product_name=name_by_product[pid], qty_sold=qty) for pid, qty in top_products
        ],
        low_stock_products=low_stock,
        active_students_count=active_students_count,
    )


def _sales_report(db: Session, date_from: date | None, date_to: date | None) -> tuple[list[str], list[list]]:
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
    return headers, rows


def _wallet_report(
    db: Session, date_from: date | None, date_to: date | None, student_code: str | None
) -> tuple[list[str], list[list]]:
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
    return headers, rows


def _receipts_report(db: Session, date_from: date | None, date_to: date | None) -> tuple[list[str], list[list]]:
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
    return headers, rows


@router.get("/sales.xlsx")
def export_sales(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _sales_report(db, date_from, date_to)
    return _excel_response(headers, rows, "รายงานยอดขาย.xlsx")


@router.get("/sales.json", response_model=schemas.TableReportOut)
def view_sales(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _sales_report(db, date_from, date_to)
    return schemas.TableReportOut(title="รายงานยอดขาย", headers=headers, rows=rows)


@router.get("/wallet.xlsx")
def export_wallet(
    date_from: date | None = None,
    date_to: date | None = None,
    student_code: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _wallet_report(db, date_from, date_to, student_code)
    return _excel_response(headers, rows, "รายงานเติมเงิน.xlsx")


@router.get("/wallet.json", response_model=schemas.TableReportOut)
def view_wallet(
    date_from: date | None = None,
    date_to: date | None = None,
    student_code: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _wallet_report(db, date_from, date_to, student_code)
    return schemas.TableReportOut(title="รายงานเติมเงิน", headers=headers, rows=rows)


@router.get("/receipts.xlsx")
def export_receipts(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _receipts_report(db, date_from, date_to)
    return _excel_response(headers, rows, "รายงานใบเสร็จ.xlsx")


@router.get("/receipts.json", response_model=schemas.TableReportOut)
def view_receipts(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    headers, rows = _receipts_report(db, date_from, date_to)
    return schemas.TableReportOut(title="รายงานใบเสร็จ", headers=headers, rows=rows)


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

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_col=6, values_only=True), start=2):
        student_code, full_name, class_level, class_room, guardian_name, guardian_phone = (
            row + (None, None, None, None, None, None)
        )[:6]
        if student_code is None and full_name is None:
            continue  # skip fully blank rows

        student_code = str(student_code).strip() if student_code is not None else ""
        full_name = str(full_name).strip() if full_name is not None else ""
        class_level = str(class_level).strip() if class_level is not None else ""
        class_room = str(class_room).strip() if class_room is not None else ""
        guardian_name = str(guardian_name).strip() if guardian_name is not None else None
        guardian_phone = str(guardian_phone).strip() if guardian_phone is not None else None

        if not student_code or not full_name or not class_level or not class_room:
            errors.append(f"แถวที่ {row_idx}: ข้อมูลไม่ครบ (ต้องมีรหัสนักเรียน, ชื่อ-นามสกุล, ชั้น, ห้อง)")
            continue

        student = db.query(Student).filter(Student.student_code == student_code).first()
        if student:
            student.full_name = full_name
            student.class_level = class_level
            student.class_room = class_room
            if guardian_name is not None:
                student.guardian_name = guardian_name
            if guardian_phone is not None:
                student.guardian_phone = guardian_phone
            updated += 1
        else:
            db.add(
                Student(
                    student_code=student_code,
                    full_name=full_name,
                    class_level=class_level,
                    class_room=class_room,
                    guardian_name=guardian_name,
                    guardian_phone=guardian_phone,
                )
            )
            created += 1

    db.commit()
    return schemas.StudentImportResult(created=created, updated=updated, errors=errors)
