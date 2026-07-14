from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from .models import PaymentMethod, ReceiptStatus, SaleStatus, UserRole, WalletTxnType


# --- Auth ---

class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    full_name: str


# --- Products ---

class ProductBase(BaseModel):
    barcode: str
    name: str
    unit: str = "ชิ้น"
    price: float
    member_price: float
    stock_qty: int = 0


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = None
    price: float | None = None
    member_price: float | None = None
    stock_qty: int | None = None
    is_active: bool | None = None


class ProductOut(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool


# --- Students ---

class StudentCreate(BaseModel):
    student_code: str
    full_name: str
    class_level: str
    class_room: str


class StudentUpdate(BaseModel):
    full_name: str | None = None
    class_level: str | None = None
    class_room: str | None = None
    is_active: bool | None = None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_code: str
    full_name: str
    class_level: str
    class_room: str
    is_active: bool


class PromoteRequest(BaseModel):
    from_class_level: str
    from_class_room: str
    to_class_level: str
    to_class_room: str


class PromoteResult(BaseModel):
    moved_count: int


# --- Grades ---

class GradeCreate(BaseModel):
    subject: str
    term: str
    score: float | None = None
    grade_letter: str | None = None
    note: str | None = None


class GradeUpdate(BaseModel):
    subject: str | None = None
    term: str | None = None
    score: float | None = None
    grade_letter: str | None = None
    note: str | None = None


class GradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject: str
    term: str
    score: float | None
    grade_letter: str | None
    note: str | None
    created_at: datetime


# --- Wallet ---

class WalletTopupRequest(BaseModel):
    student_code: str
    amount: float


class WalletTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: WalletTxnType
    amount: float
    balance_after: float
    reference_no: str | None
    created_at: datetime


class WalletBalanceOut(BaseModel):
    student: StudentOut
    balance: float
    recent_transactions: list[WalletTransactionOut]


# --- Sales ---

class SaleItemIn(BaseModel):
    product_id: int
    qty: int


class SaleCreateRequest(BaseModel):
    items: list[SaleItemIn]
    payment_method: PaymentMethod
    student_code: str | None = None
    received_amount: float = 0


class SaleItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    qty: int
    unit_price: float
    line_total: float


class SaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_no: str
    payment_method: PaymentMethod
    student_id: int | None
    subtotal: float
    total: float
    received_amount: float
    change_amount: float
    status: SaleStatus
    created_at: datetime
    items: list[SaleItemOut]


# --- Finance: terms, fee types, receipts ---

class TermCreate(BaseModel):
    name: str
    start_date: date
    end_date: date


class TermUpdate(BaseModel):
    name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class TermOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_date: date
    end_date: date
    is_active: bool


class TermDaysOut(BaseModel):
    total_days: int
    days_from_date_to_end: int


class FeeTypeCreate(BaseModel):
    name: str
    unit_price: float
    is_per_day: bool = False


class FeeTypeUpdate(BaseModel):
    name: str | None = None
    unit_price: float | None = None
    is_per_day: bool | None = None
    is_active: bool | None = None


class FeeTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    unit_price: float
    is_per_day: bool
    is_active: bool


class ReceiptItemIn(BaseModel):
    fee_type_id: int
    qty_days: int = 1


class ReceiptCreateRequest(BaseModel):
    student_code: str
    term_id: int | None = None
    items: list[ReceiptItemIn]


class ReceiptItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fee_type_id: int
    description: str
    qty_days: int
    unit_price: float
    line_total: float


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_no: str
    student_id: int
    term_id: int | None
    total: float
    status: ReceiptStatus
    created_at: datetime
    items: list[ReceiptItemOut]
    student: StudentOut


# --- Reports / import ---

class StudentImportResult(BaseModel):
    created: int
    updated: int
    errors: list[str]
