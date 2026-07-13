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

class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_code: str
    full_name: str
    class_level: str
    class_room: str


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
