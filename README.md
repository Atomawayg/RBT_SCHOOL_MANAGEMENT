# ระบบขายขนม (POS) โรงเรียนอนุบาลรัตนบัณฑิต — เวอร์ชันใหม่

เว็บแอปทดแทนระบบเดิม (VB6 desktop, `Pyc8007xx64-009-Server.Exe`) — ตอนนี้มี
Phase 1 (เข้าสู่ระบบ, ขายหน้าร้าน (POS), เติมเงินเข้าบัญชีนักเรียน) และ
Phase 2 (ทะเบียนนักเรียน + คะแนน/เกรด)

## โครงสร้างโปรเจกต์

```
backend/    Python + FastAPI + SQLAlchemy
  app/
    main.py        จุดเริ่มต้นแอป (สร้างตาราง + seed ข้อมูลตัวอย่าง + mount frontend)
    database.py     ตั้งค่าเชื่อมต่อฐานข้อมูล (แก้ DATABASE_URL ที่นี่เมื่อสลับเป็น PostgreSQL)
    models.py        โครงสร้างตาราง (users, products, students, grades, wallet_transactions, sales, sale_items)
    schemas.py         รูปแบบข้อมูลรับ-ส่ง API
    auth.py              รหัสผ่าน (bcrypt) + JWT + ตรวจสิทธิ์ตาม role
    services.py            ตรรกะยอดเงินในบัญชีนักเรียน (ledger แบบ append-only)
    seed.py                  ข้อมูลตัวอย่างสำหรับทดสอบ (สร้างอัตโนมัติเมื่อฐานข้อมูลว่าง)
    routers/                  API แยกตามระบบงาน (auth, products, students, grades, sales, wallet)
frontend/   HTML/CSS/JS ธรรมดา ไม่ต้อง build
  login.html, pos.html, topup.html, products.html, students.html
  shared/api.js (fetch helper + auth), shared/style.css
```

## วิธีรัน (พัฒนา/ทดสอบบนเครื่องตัวเอง)

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

เปิดเบราว์เซอร์ไปที่ `http://localhost:8000`

บัญชีทดสอบ (สร้างอัตโนมัติตอนรันครั้งแรก):
- `admin` / `admin1234` (ผู้ดูแลระบบ — เข้าหน้าจัดการสินค้าได้)
- `staff1` / `staff1234` (พนักงานขาย)

รหัสนักเรียนตัวอย่าง: `10001`, `10002`, `10003` (ยอดเงินเริ่มต้น 0 บาท — เติมเงินก่อนทดสอบจ่ายด้วยเงินในบัญชี)

ระบบจะสร้างไฟล์ฐานข้อมูล SQLite (`backend/pyc_school.db` เมื่อรันจากโฟลเดอร์ `backend/`
ตามคำสั่งด้านบน) พร้อมข้อมูลตัวอย่างให้อัตโนมัติในการรันครั้งแรกเท่านั้น
(ถ้ามีผู้ใช้อยู่แล้วจะไม่ seed ซ้ำ)

หน้า "ทะเบียนนักเรียน" (`/students.html`, เฉพาะ `admin`) ใช้เพิ่ม/แก้ไข/ค้นหา
นักเรียน, เลื่อนชั้นทั้งห้องในคลิกเดียว, และเพิ่ม/ลบคะแนน-เกรดรายวิชาต่อคน

## ขั้นตอนถัดไปเมื่อได้ข้อมูลจริงจากเครื่อง server

1. เปลี่ยน `DATABASE_URL` ใน `backend/app/database.py` เป็น PostgreSQL จริง
2. เปลี่ยน `SECRET_KEY` ใน `backend/app/auth.py` เป็นค่าใหม่ (ห้ามใช้ค่า default ตอน deploy จริง)
3. Import ข้อมูลนักเรียน/สินค้าจริงแทนข้อมูลตัวอย่างใน `seed.py`
4. สร้างบัญชีผู้ใช้งานจริงแทนบัญชีทดสอบ

## แผนพัฒนาต่อ

- ระยะ 1 (เสร็จแล้ว): เข้าสู่ระบบ + POS + เติมเงิน
- ระยะ 2 (เสร็จแล้ว): ทะเบียนนักเรียน (เพิ่ม/แก้ไข/ค้นหา/เลื่อนชั้น) + คะแนน/เกรด
- ระยะ 3: การเงิน/ใบเสร็จ + รายงาน/นำเข้า-ส่งออกข้อมูล

รายละเอียดขอบเขตงานและการวิเคราะห์ระบบเดิม อยู่ที่
`Pyc_School_Project/READ ME.DOC` และ `Pyc_School_Project/03_Documentation/สโคป-MVP-ระบบใหม่.docx`
