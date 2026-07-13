from sqlalchemy.orm import Session

from .models import Student, WalletTransaction, WalletTxnType


def get_student_balance(db: Session, student_id: int) -> float:
    last_txn = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.student_id == student_id)
        .order_by(WalletTransaction.id.desc())
        .first()
    )
    return float(last_txn.balance_after) if last_txn else 0.0


def record_wallet_transaction(
    db: Session,
    student: Student,
    txn_type: WalletTxnType,
    signed_amount: float,
    operator_user_id: int,
    reference_no: str | None = None,
) -> WalletTransaction:
    """signed_amount: positive for topup/refund, negative for purchase/adjustment-down.
    Caller is responsible for balance-sufficiency checks before calling this for a debit.
    Does not commit — caller controls the transaction boundary.
    """
    signed_amount = float(signed_amount)
    current_balance = get_student_balance(db, student.id)
    new_balance = current_balance + signed_amount
    txn = WalletTransaction(
        student_id=student.id,
        type=txn_type,
        amount=signed_amount,
        balance_after=new_balance,
        reference_no=reference_no,
        operator_user_id=operator_user_id,
    )
    db.add(txn)
    return txn
