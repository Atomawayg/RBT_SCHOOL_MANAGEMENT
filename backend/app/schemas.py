from datetime import datetime

from pydantic import BaseModel, ConfigDict

from .models import PaymentMethod, SaleStatus, UserRole, WalletTxnType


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
