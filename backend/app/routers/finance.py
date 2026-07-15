from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import Charge, ChargeStatus, FeeType, Receipt, ReceiptItem, ReceiptStatus, Student, Term, User, UserRole

router = APIRouter(prefix="/finance", tags=["finance"])


# --- Terms (ภาคเรียน) ---

@router.get("/terms", response_model=list[schemas.TermOut])
def list_terms(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Term).order_by(Term.start_date.desc()).all()


@router.post("/terms", response_model=schemas.TermOut, status_code=status.HTTP_201_CREATED)
def create_term(
    payload: schemas.TermCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="วันที่สิ้นสุดต้องไม่ก่อนวันที่เริ่มต้น")
    if db.query(Term).filter(Term.name == payload.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="มีภาคเรียนชื่อนี้อยู่แล้ว")

    term = Term(**payload.model_dump())
    db.add(term)
    db.commit()
    db.refresh(term)
    return term


@router.put("/terms/{term_id}", response_model=schemas.TermOut)
def update_term(
    term_id: int,
    payload: schemas.TermUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    term = db.get(Term, term_id)
    if term is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบภาคเรียนนี้")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(term, field, value)

    if term.end_date < term.start_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="วันที่สิ้นสุดต้องไม่ก่อนวันที่เริ่มต้น")

    db.commit()
    db.refresh(term)
    return term


@router.get("/terms/{term_id}/days", response_model=schemas.TermDaysOut)
def term_days(
    term_id: int,
    from_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    term = db.get(Term, term_id)
    if term is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบภาคเรียนนี้")

    effective_from = from_date or term.start_date
    if effective_from < term.start_date:
        effective_from = term.start_date

    total_days = (term.end_date - term.start_date).days + 1
    days_from_date_to_end = max(0, (term.end_date - effective_from).days + 1)
    return schemas.TermDaysOut(total_days=total_days, days_from_date_to_end=days_from_date_to_end)


# --- Fee types (ประเภทค่าใช้จ่าย) ---

@router.get("/fee-types", response_model=list[schemas.FeeTypeOut])
def list_fee_types(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(FeeType).filter(FeeType.is_active == True).order_by(FeeType.name).all()  # noqa: E712


@router.post("/fee-types", response_model=schemas.FeeTypeOut, status_code=status.HTTP_201_CREATED)
def create_fee_type(
    payload: schemas.FeeTypeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    fee_type = FeeType(**payload.model_dump())
    db.add(fee_type)
    db.commit()
    db.refresh(fee_type)
    return fee_type


@router.put("/fee-types/{fee_type_id}", response_model=schemas.FeeTypeOut)
def update_fee_type(
    fee_type_id: int,
    payload: schemas.FeeTypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    fee_type = db.get(FeeType, fee_type_id)
    if fee_type is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบประเภทค่าใช้จ่ายนี้")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(fee_type, field, value)

    db.commit()
    db.refresh(fee_type)
    return fee_type


# --- Receipts (ใบเสร็จรับเงิน) ---

def _generate_receipt_no(db: Session) -> str:
    """Format confirmed from a photo of an actual issued receipt in the old
    program: "69-000761" = 2-digit Buddhist year - 6-digit running number,
    reset each year. There may still be a separate เล่มที่ (book number) on the
    real บก.20 paper form that this doesn't capture — revisit if a printed
    receipt surfaces showing one."""
    be_year_2d = (datetime.utcnow().year + 543) % 100
    prefix = f"{be_year_2d:02d}-"
    count = db.query(Receipt).filter(Receipt.receipt_no.like(f"{prefix}%")).count()
    return f"{prefix}{count + 1:06d}"


@router.get("/receipts", response_model=list[schemas.ReceiptOut])
def list_receipts(
    student_code: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Receipt)
    if student_code:
        query = query.join(Student).filter(Student.student_code == student_code)
    return query.order_by(Receipt.id.desc()).limit(200).all()


@router.get("/receipts/{receipt_id}", response_model=schemas.ReceiptOut)
def get_receipt(receipt_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    receipt = db.get(Receipt, receipt_id)
    if receipt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบใบเสร็จนี้")
    return receipt


@router.post("/receipts", response_model=schemas.ReceiptOut, status_code=status.HTTP_201_CREATED)
def create_receipt(
    payload: schemas.ReceiptCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if not payload.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ไม่มีรายการค่าใช้จ่าย")

    student = db.query(Student).filter(Student.student_code == payload.student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    if payload.term_id is not None and db.get(Term, payload.term_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบภาคเรียนนี้")

    line_items: list[ReceiptItem] = []
    total = 0.0
    for line in payload.items:
        fee_type = db.get(FeeType, line.fee_type_id)
        if fee_type is None or not fee_type.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"ไม่พบประเภทค่าใช้จ่ายรหัส {line.fee_type_id}")
        if line.qty_days <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"จำนวนของ {fee_type.name} ต้องมากกว่า 0")

        line_total = float(fee_type.unit_price) * line.qty_days
        line_items.append(
            ReceiptItem(
                fee_type_id=fee_type.id,
                description=fee_type.name,
                qty_days=line.qty_days,
                unit_price=fee_type.unit_price,
                line_total=line_total,
            )
        )
        total += line_total

    receipt = Receipt(
        receipt_no=_generate_receipt_no(db),
        student_id=student.id,
        term_id=payload.term_id,
        issued_by_user_id=current_user.id,
        total=total,
        status=ReceiptStatus.issued,
    )
    db.add(receipt)
    db.flush()
    for item in line_items:
        item.receipt_id = receipt.id
        db.add(item)

    db.commit()
    db.refresh(receipt)
    return receipt


@router.post("/receipts/{receipt_id}/void", response_model=schemas.ReceiptOut)
def void_receipt(
    receipt_id: int,
    payload: schemas.VoidRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if not payload.reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณาระบุเหตุผลที่ยกเลิกใบเสร็จ")

    receipt = db.get(Receipt, receipt_id)
    if receipt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบใบเสร็จนี้")
    if receipt.status == ReceiptStatus.voided:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ใบเสร็จนี้ถูกยกเลิกไปแล้ว")

    receipt.status = ReceiptStatus.voided
    receipt.void_reason = payload.reason.strip()
    receipt.voided_by_user_id = current_user.id

    for item in receipt.items:
        if item.charge_id is None:
            continue
        charge = db.get(Charge, item.charge_id)
        if charge is None or charge.status == ChargeStatus.voided:
            continue
        charge.amount_paid = max(0.0, float(charge.amount_paid) - float(item.line_total) - float(item.discount))
        charge.status = ChargeStatus.paid if _remaining(charge) <= 0.01 else (
            ChargeStatus.partial if float(charge.amount_paid) > 0 else ChargeStatus.unpaid
        )

    db.commit()
    db.refresh(receipt)
    return receipt


# --- Charges (ยอดค้างชำระ) ---

def _remaining(charge: Charge) -> float:
    return round(float(charge.amount) - float(charge.amount_paid), 2)


@router.get("/charges/student/{student_code}", response_model=list[schemas.ChargeOut])
def list_student_charges(
    student_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = db.query(Student).filter(Student.student_code == student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")
    return (
        db.query(Charge)
        .filter(Charge.student_id == student.id)
        .order_by(Charge.created_at.desc())
        .all()
    )


@router.post("/charges", response_model=schemas.ChargeOut, status_code=status.HTTP_201_CREATED)
def create_charge(
    payload: schemas.ChargeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    student = db.query(Student).filter(Student.student_code == payload.student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    fee_type = db.get(FeeType, payload.fee_type_id)
    if fee_type is None or not fee_type.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบประเภทค่าใช้จ่ายนี้")

    if payload.term_id is not None and db.get(Term, payload.term_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบภาคเรียนนี้")

    if payload.amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="จำนวนเงินต้องมากกว่า 0")

    charge = Charge(
        student_id=student.id,
        term_id=payload.term_id,
        fee_type_id=fee_type.id,
        description=payload.description or fee_type.name,
        amount=payload.amount,
        amount_paid=0,
        status=ChargeStatus.unpaid,
        created_by_user_id=current_user.id,
    )
    db.add(charge)
    db.commit()
    db.refresh(charge)
    return charge


@router.post("/charges/{charge_id}/void", response_model=schemas.ChargeOut)
def void_charge(
    charge_id: int,
    payload: schemas.VoidRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if not payload.reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณาระบุเหตุผลที่ยกเลิกรายการค้างชำระ")

    charge = db.get(Charge, charge_id)
    if charge is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบรายการค้างชำระนี้")
    if charge.status == ChargeStatus.voided:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="รายการนี้ถูกยกเลิกไปแล้ว")
    if float(charge.amount_paid) > 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="รายการนี้ถูกชำระไปแล้วบางส่วน ไม่สามารถยกเลิกได้ ให้ยกเลิกใบเสร็จที่เกี่ยวข้องแทน")

    charge.status = ChargeStatus.voided
    charge.void_reason = payload.reason.strip()
    db.commit()
    db.refresh(charge)
    return charge


@router.post("/charges/pay", response_model=schemas.ReceiptOut, status_code=status.HTTP_201_CREATED)
def pay_charges(
    payload: schemas.ChargePayRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if not payload.lines:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณาเลือกรายการค้างชำระที่จะรับชำระ")

    student_id: int | None = None
    line_items: list[ReceiptItem] = []
    total = 0.0

    for line in payload.lines:
        charge = db.get(Charge, line.charge_id)
        if charge is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"ไม่พบรายการค้างชำระรหัส {line.charge_id}")
        if charge.status in (ChargeStatus.paid, ChargeStatus.voided):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"รายการ \"{charge.description}\" ไม่สามารถรับชำระได้")
        if student_id is None:
            student_id = charge.student_id
        elif charge.student_id != student_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="รายการค้างชำระทั้งหมดต้องเป็นของนักเรียนคนเดียวกัน")

        pay_amount = round(line.pay_amount, 2)
        discount = round(line.discount, 2)
        if pay_amount < 0 or discount < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="จำนวนเงินและส่วนลดต้องไม่ติดลบ")
        remaining = _remaining(charge)
        if pay_amount + discount - remaining > 0.01:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"รายการ \"{charge.description}\" ค้างชำระอยู่ {remaining:.2f} บาท ไม่สามารถรับชำระ/ลดรวมเกินจำนวนนี้ได้",
            )
        if pay_amount == 0 and discount == 0:
            continue

        charge.amount_paid = float(charge.amount_paid) + pay_amount + discount
        charge.status = ChargeStatus.paid if _remaining(charge) <= 0.01 else ChargeStatus.partial

        line_items.append(
            ReceiptItem(
                fee_type_id=charge.fee_type_id,
                charge_id=charge.id,
                description=charge.description,
                qty_days=1,
                unit_price=pay_amount + discount,
                line_total=pay_amount,
                discount=discount,
            )
        )
        total += pay_amount

    if not line_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ไม่มีจำนวนเงินที่จะรับชำระ")

    student = db.get(Student, student_id)
    receipt = Receipt(
        receipt_no=_generate_receipt_no(db),
        student_id=student.id,
        term_id=None,
        issued_by_user_id=current_user.id,
        total=total,
        received_amount=payload.received_amount,
        change_amount=max(0.0, payload.received_amount - total),
        status=ReceiptStatus.issued,
    )
    db.add(receipt)
    db.flush()
    for item in line_items:
        item.receipt_id = receipt.id
        db.add(item)

    db.commit()
    db.refresh(receipt)
    return receipt
