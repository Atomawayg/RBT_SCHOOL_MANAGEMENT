from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from .models import ChargeStatus, PaymentMethod, ReceiptStatus, SaleStatus, UserRole, WalletTxnType


# --- Auth ---

class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    full_name: str
    user_id: int


# --- Users ---

class UserCreate(BaseModel):
    username: str
    password: str
    full_name: str
    role: UserRole = UserRole.staff


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class PasswordResetRequest(BaseModel):
    new_password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


# --- Products ---

class ProductBase(BaseModel):
    barcode: str
    name: str
    category: str | None = None
    unit: str = "ชิ้น"
    price: float
    member_price: float
    stock_qty: int = 0
    low_stock_threshold: int = 10


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    price: float | None = None
    member_price: float | None = None
    stock_qty: int | None = None
    low_stock_threshold: int | None = None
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
    guardian_name: str | None = None
    guardian_phone: str | None = None


class StudentUpdate(BaseModel):
    full_name: str | None = None
    class_level: str | None = None
    class_room: str | None = None
    guardian_name: str | None = None
    guardian_phone: str | None = None
    is_active: bool | None = None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_code: str
    full_name: str
    class_level: str
    class_room: str
    guardian_name: str | None = None
    guardian_phone: str | None = None
    photo_filename: str | None = None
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


class HealthRecordCreate(BaseModel):
    record_date: date
    height_cm: float | None = None
    weight_kg: float | None = None
    note: str | None = None


class HealthRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    record_date: date
    height_cm: float | None
    weight_kg: float | None
    note: str | None
    created_at: datetime


class TermGradeSummary(BaseModel):
    term: str
    average_score: float | None
    subject_count: int


class GradeSummaryOut(BaseModel):
    overall_average_score: float | None
    overall_average_grade_point: float | None
    terms: list[TermGradeSummary]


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


class VoidRequest(BaseModel):
    reason: str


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
    void_reason: str | None = None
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


class ChargeCreate(BaseModel):
    student_code: str
    fee_type_id: int
    term_id: int | None = None
    description: str | None = None
    amount: float


class ChargeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    term_id: int | None
    fee_type_id: int
    description: str
    amount: float
    amount_paid: float
    status: ChargeStatus
    created_at: datetime
    void_reason: str | None = None


class ChargePayLine(BaseModel):
    charge_id: int
    pay_amount: float
    discount: float = 0


class ChargePayRequest(BaseModel):
    lines: list[ChargePayLine]
    payment_method: PaymentMethod = PaymentMethod.cash
    received_amount: float = 0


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
    charge_id: int | None = None
    description: str
    qty_days: int
    unit_price: float
    line_total: float
    discount: float = 0


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_no: str
    student_id: int
    term_id: int | None
    total: float
    received_amount: float = 0
    change_amount: float = 0
    status: ReceiptStatus
    created_at: datetime
    void_reason: str | None = None
    items: list[ReceiptItemOut]
    student: StudentOut


# --- Reports / import ---

class StudentImportResult(BaseModel):
    created: int
    updated: int
    errors: list[str]


class TopProductOut(BaseModel):
    product_name: str
    qty_sold: int


class TableReportOut(BaseModel):
    title: str
    headers: list[str]
    rows: list[list]


class DashboardOut(BaseModel):
    today_sales_count: int
    today_cash_total: float
    today_wallet_total: float
    today_total: float
    top_products: list[TopProductOut]
    low_stock_products: list[ProductOut]
    active_students_count: int
