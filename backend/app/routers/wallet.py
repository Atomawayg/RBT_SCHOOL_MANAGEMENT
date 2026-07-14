from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas, services
from ..auth import get_current_user
from ..database import get_db
from ..models import Student, User, WalletTransaction, WalletTxnType

router = APIRouter(prefix="/wallet", tags=["wallet"])

MAX_TOPUP_AMOUNT = 5000  # sanity cap per top-up to catch fat-finger entry errors


@router.get("/{student_code}", response_model=schemas.WalletBalanceOut)
def get_balance(student_code: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    student = db.query(Student).filter(Student.student_code == student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    balance = services.get_student_balance(db, student.id)
    recent = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.student_id == student.id)
        .order_by(WalletTransaction.id.desc())
        .limit(10)
        .all()
    )
    return schemas.WalletBalanceOut(student=student, balance=balance, recent_transactions=recent)


@router.get("/{student_code}/history", response_model=list[schemas.WalletTransactionOut])
def get_history(
    student_code: str,
    date_from: date | None = None,
    date_to: date | None = None,
    txn_type: WalletTxnType | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = db.query(Student).filter(Student.student_code == student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    query = db.query(WalletTransaction).filter(WalletTransaction.student_id == student.id)
    if date_from:
        query = query.filter(WalletTransaction.created_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.filter(
            WalletTransaction.created_at < datetime.combine(date_to, datetime.min.time()) + timedelta(days=1)
        )
    if txn_type:
        query = query.filter(WalletTransaction.type == txn_type)

    return query.order_by(WalletTransaction.created_at.desc()).limit(200).all()


@router.post("/topup", response_model=schemas.WalletBalanceOut)
def topup(
    payload: schemas.WalletTopupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="จำนวนเงินต้องมากกว่า 0")
    if payload.amount > MAX_TOPUP_AMOUNT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"เติมเงินได้ไม่เกิน {MAX_TOPUP_AMOUNT:,} บาทต่อครั้ง กรุณาตรวจสอบจำนวนเงินอีกครั้ง",
        )

    student = db.query(Student).filter(Student.student_code == payload.student_code).first()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ไม่พบนักเรียนรหัสนี้")

    services.record_wallet_transaction(
        db, student, WalletTxnType.topup, payload.amount, current_user.id
    )
    db.commit()

    balance = services.get_student_balance(db, student.id)
    recent = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.student_id == student.id)
        .order_by(WalletTransaction.id.desc())
        .limit(10)
        .all()
    )
    return schemas.WalletBalanceOut(student=student, balance=balance, recent_transactions=recent)
