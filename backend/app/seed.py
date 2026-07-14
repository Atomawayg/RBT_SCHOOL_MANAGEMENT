from datetime import date

from .auth import hash_password
from .database import SessionLocal
from .models import FeeType, Grade, Product, Student, Term, User, UserRole


def run_seed() -> None:
    """Creates test accounts and sample data on first run. No-ops if users already exist."""
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return

        admin = User(username="admin", password_hash=hash_password("admin1234"), full_name="ผู้ดูแลระบบ", role=UserRole.admin)
        db.add_all(
            [
                admin,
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

        student1 = Student(
            student_code="10001",
            full_name="เด็กชายสมชาย ใจดี",
            class_level="ป.1",
            class_room="1",
            guardian_name="นายสมพงษ์ ใจดี",
            guardian_phone="081-234-5678",
        )
        student2 = Student(
            student_code="10002",
            full_name="เด็กหญิงสมหญิง ขยันเรียน",
            class_level="ป.2",
            class_room="2",
            guardian_name="นางสมศรี ขยันเรียน",
            guardian_phone="082-345-6789",
        )
        student3 = Student(student_code="10003", full_name="เด็กชายมานะ พากเพียร", class_level="อ.3", class_room="1")
        db.add_all([student1, student2, student3])

        db.flush()  # assign ids to admin/students before referencing them in grades

        db.add_all(
            [
                Grade(student_id=student1.id, subject="ภาษาไทย", term="1/2568", score=85, grade_letter="4", recorded_by_user_id=admin.id),
                Grade(student_id=student1.id, subject="คณิตศาสตร์", term="1/2568", score=78, grade_letter="3.5", recorded_by_user_id=admin.id),
                Grade(student_id=student2.id, subject="ภาษาไทย", term="1/2568", score=92, grade_letter="4", recorded_by_user_id=admin.id),
            ]
        )

        db.add_all(
            [
                Term(name="1/2568", start_date=date(2025, 5, 16), end_date=date(2025, 10, 10)),
                Term(name="2/2568", start_date=date(2025, 11, 1), end_date=date(2026, 3, 31)),
            ]
        )

        db.add_all(
            [
                FeeType(name="ค่าอาหารกลางวัน", unit_price=25, is_per_day=True),
                FeeType(name="ค่าเทอม", unit_price=3500, is_per_day=False),
                FeeType(name="ค่าประกันอุบัติเหตุ", unit_price=150, is_per_day=False),
            ]
        )

        db.commit()
    finally:
        db.close()
