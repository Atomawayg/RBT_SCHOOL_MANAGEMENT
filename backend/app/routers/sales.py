from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas, services
from ..auth import get_current_user
from ..database import get_db
from ..models import PaymentMethod, Product, Sale, SaleItem, SaleStatus, Student, User, WalletTxnType

router = APIRouter(prefix="/sales", tags=["sales"])


def _generate_receipt_no() -> str:
    return f"RC{uuid4().hex[:10].upper()}"


@router.get("", response_model=list[schemas.SaleOut])
def list_sales(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Sale).order_by(Sale.id.desc()).limit(100).all()


@router.get("/{sale_id}", response_model=schemas.SaleOut)
def get_sale(sale_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sale = db.get(Sale, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบรายการขายนี้")
    return sale


@router.post("", response_model=schemas.SaleOut, status_code=status.HTTP_201_CREATED)
def create_sale(
    payload: schemas.SaleCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ไม่มีรายการสินค้าในตะกร้า")

    student = None
    if payload.payment_method == PaymentMethod.wallet:
        if not payload.student_code:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ต้องระบุรหัสนักเรียนเมื่อจ่ายด้วยเงินในบัญชี")
        student = db.query(Student).filter(Student.student_code == payload.student_code).first()
        if student is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    try:
        line_items: list[tuple[Product, int, float]] = []
        subtotal = 0.0
        for cart_line in payload.items:
            product = db.get(Product, cart_line.product_id)
            if product is None or not product.is_active:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"ไม่พบสินค้ารหัส {cart_line.product_id}")
            if cart_line.qty <= 0:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"จำนวนสินค้า {product.name} ต้องมากกว่า 0")
            if product.stock_qty < cart_line.qty:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"สินค้า {product.name} มีไม่พอ (คงเหลือ {product.stock_qty})")

            # Wallet purchases use the member price, matching the old system's
            # per-item member-price field for card/wallet payments.
            unit_price = float(product.member_price if payload.payment_method == PaymentMethod.wallet else product.price)
            line_items.append((product, cart_line.qty, unit_price))
            subtotal += unit_price * cart_line.qty

        total = subtotal

        if payload.payment_method == PaymentMethod.wallet:
            current_balance = services.get_student_balance(db, student.id)
            if current_balance < total:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ยอดเงินคงเหลือในบัญชีนักเรียนไม่พอ")
            received_amount = total
            change_amount = 0.0
        else:
            if payload.received_amount < total:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="รับเงินไม่พอกับยอดที่ต้องชำระ")
            received_amount = payload.received_amount
            change_amount = received_amount - total

        receipt_no = _generate_receipt_no()
        sale = Sale(
            receipt_no=receipt_no,
            cashier_user_id=current_user.id,
            student_id=student.id if student else None,
            payment_method=payload.payment_method,
            subtotal=subtotal,
            total=total,
            received_amount=received_amount,
            change_amount=change_amount,
            status=SaleStatus.completed,
        )
        db.add(sale)
        db.flush()  # assign sale.id for sale_items and wallet reference_no

        for product, qty, unit_price in line_items:
            product.stock_qty -= qty
            db.add(SaleItem(sale_id=sale.id, product_id=product.id, qty=qty, unit_price=unit_price, line_total=unit_price * qty))

        if payload.payment_method == PaymentMethod.wallet:
            services.record_wallet_transaction(
                db, student, WalletTxnType.purchase, -total, current_user.id, reference_no=receipt_no
            )

        db.commit()
        db.refresh(sale)
        return sale
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.post("/{sale_id}/void", response_model=schemas.SaleOut)
def void_sale(
    sale_id: int,
    payload: schemas.VoidRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="กรุณาระบุเหตุผลที่ยกเลิกรายการ")

    sale = db.get(Sale, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบรายการขายนี้")
    if sale.status == SaleStatus.voided:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="รายการนี้ถูกยกเลิกไปแล้ว")

    for item in sale.items:
        item.product.stock_qty += item.qty

    if sale.payment_method == PaymentMethod.wallet and sale.student_id:
        student = db.get(Student, sale.student_id)
        services.record_wallet_transaction(
            db, student, WalletTxnType.refund, sale.total, current_user.id, reference_no=sale.receipt_no
        )

    sale.status = SaleStatus.voided
    sale.void_reason = payload.reason.strip()
    sale.voided_by_user_id = current_user.id
    db.commit()
    db.refresh(sale)
    return sale
