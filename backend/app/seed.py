from .auth import hash_password
from .database import SessionLocal
from .models import Product, Student, User, UserRole


def run_seed() -> None:
    """Creates test accounts and sample data on first run. No-ops if users already exist."""
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return

        db.add_all(
            [
                User(username="admin", password_hash=hash_password("admin1234"), full_name="ผู้ดูแลระบบ", role=UserRole.admin),
                User(username="staff1", password_hash=hash_password("staff1234"), full_name="พนักงานขาย", role=UserRole.staff),
            ]
        )

        db.add_all(
            [
                Product(barcode="8850001000019", name="น้ำเปล่า 500ml", unit="ขวด", price=10, member_price=9, stock_qty=100),
                Product(barcode="8850001000026", name="นมกล่อง", unit="กล่อง", price=12, member_price=11, stock_qty=80),
                Product(barcode="8850001000033", name="ขนมปังไส้สังขยา", unit="ชิ้น", price=15, member_price=14, stock_qty=50),
                Product(barcode="8850001000040", name="ลูกชิ้นทอด", unit="ไม้", price=10, member_price=10, stock_qty=60),
                Product(barcode="8850001000057", name="ข้าวเหนียวหมูปิ้ง", unit="ชุด", price=20, member_price=18, stock_qty=40),
            ]
        )

        db.add_all(
            [
                Student(student_code="10001", full_name="เด็กชายสมชาย ใจดี", class_level="ป.1", class_room="1"),
                Student(student_code="10002", full_name="เด็กหญิงสมหญิง ขยันเรียน", class_level="ป.2", class_room="2"),
                Student(student_code="10003", full_name="เด็กชายมานะ พากเพียร", class_level="อ.3", class_room="1"),
            ]
        )

        db.commit()
    finally:
        db.close()
