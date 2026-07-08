from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List, Optional
from uuid import UUID
from datetime import datetime, date
from decimal import Decimal
import uuid as uuid_lib

from ..database import get_db
from ..models import User, Enrollment, Course, StudentFeeAccount, Payment
from ..middleware.auth import get_current_active_user, require_roles
from pydantic import BaseModel


router = APIRouter(prefix="/api/v1/fees", tags=["Fee Collection"])


# ============================================
# SCHEMAS
# ============================================

class FeeAccountResponse(BaseModel):
    id: UUID
    user_id: UUID
    enrollment_id: UUID
    course_id: UUID
    total_fee: float
    amount_paid: float
    balance: float
    currency: str
    status: str
    payment_plan: str
    due_date: Optional[date]
    last_payment_date: Optional[datetime]
    notes: Optional[str]
    waiver_amount: float
    created_at: datetime
    # Related data
    student_name: Optional[str] = None
    student_email: Optional[str] = None
    student_phone: Optional[str] = None
    course_title: Optional[str] = None

    class Config:
        from_attributes = True


class FeeAccountCreate(BaseModel):
    enrollment_id: UUID
    total_fee: Optional[float] = None  # If not provided, use course price
    due_date: Optional[date] = None
    payment_plan: str = "full"
    notes: Optional[str] = None


class CollectPaymentRequest(BaseModel):
    amount: float
    payment_method: str  # cash, bank_transfer, mobile_money
    reference_number: Optional[str] = None
    notes: Optional[str] = None


class WaiverRequest(BaseModel):
    amount: float
    reason: str


class FeeStatistics(BaseModel):
    total_students: int
    total_fees_expected: float
    total_collected: float
    total_outstanding: float
    fully_paid_count: int
    partial_paid_count: int
    unpaid_count: int


# ============================================
# HELPER FUNCTIONS
# ============================================

def generate_receipt_number() -> str:
    """Generate unique receipt number."""
    timestamp = datetime.utcnow().strftime('%Y%m%d')
    unique_id = uuid_lib.uuid4().hex[:8].upper()
    return f"RCP-{timestamp}-{unique_id}"


def create_fee_account_for_enrollment(db: Session, enrollment: Enrollment) -> StudentFeeAccount:
    """Create a fee account for an enrollment."""
    # Get course price
    course = db.query(Course).filter(Course.id == enrollment.course_id).first()
    if not course:
        raise ValueError("Course not found")

    total_fee = Decimal(str(course.price or 0))

    fee_account = StudentFeeAccount(
        user_id=enrollment.user_id,
        enrollment_id=enrollment.id,
        course_id=enrollment.course_id,
        total_fee=total_fee,
        amount_paid=Decimal('0'),
        balance=total_fee,
        status='pending' if total_fee > 0 else 'paid',
        payment_plan='full'
    )

    db.add(fee_account)
    return fee_account


def update_fee_account_status(fee_account: StudentFeeAccount):
    """Update fee account status based on balance."""
    if fee_account.balance <= 0:
        fee_account.status = 'paid'
        fee_account.balance = Decimal('0')
    elif fee_account.amount_paid > 0:
        fee_account.status = 'partial'
    else:
        fee_account.status = 'pending'


# ============================================
# FEE ACCOUNT ENDPOINTS
# ============================================

@router.get("/accounts", response_model=List[FeeAccountResponse])
async def get_all_fee_accounts(
    status_filter: Optional[str] = None,
    course_id: Optional[UUID] = None,
    search: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    month: Optional[int] = None,
    year: Optional[int] = None,
    payment_status: Optional[str] = None,  # has_balance, fully_paid, no_payment
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all student fee accounts with advanced filtering."""
    query = db.query(StudentFeeAccount)

    # Status filter
    if status_filter:
        query = query.filter(StudentFeeAccount.status == status_filter)

    # Course filter
    if course_id:
        query = query.filter(StudentFeeAccount.course_id == course_id)

    # Date range filter (by created_at)
    if date_from:
        query = query.filter(func.date(StudentFeeAccount.created_at) >= date_from)
    if date_to:
        query = query.filter(func.date(StudentFeeAccount.created_at) <= date_to)

    # Month/Year filter
    if month and year:
        query = query.filter(
            func.extract('month', StudentFeeAccount.created_at) == month,
            func.extract('year', StudentFeeAccount.created_at) == year
        )
    elif year:
        query = query.filter(func.extract('year', StudentFeeAccount.created_at) == year)

    # Payment status filter
    if payment_status == 'has_balance':
        query = query.filter(StudentFeeAccount.balance > 0)
    elif payment_status == 'fully_paid':
        query = query.filter(StudentFeeAccount.balance <= 0)
    elif payment_status == 'no_payment':
        query = query.filter(StudentFeeAccount.amount_paid == 0)

    accounts = query.order_by(StudentFeeAccount.created_at.desc()).all()

    result = []
    for account in accounts:
        response = FeeAccountResponse.model_validate(account)
        # Get student info
        user = db.query(User).filter(User.id == account.user_id).first()
        if user:
            response.student_name = f"{user.first_name} {user.last_name}"
            response.student_email = user.email
            response.student_phone = user.phone
        # Get course info
        course = db.query(Course).filter(Course.id == account.course_id).first()
        if course:
            response.course_title = course.title

        # Apply search filter (student name, email, or course title)
        if search:
            search_lower = search.lower()
            if not (
                (response.student_name and search_lower in response.student_name.lower()) or
                (response.student_email and search_lower in response.student_email.lower()) or
                (response.course_title and search_lower in response.course_title.lower())
            ):
                continue

        result.append(response)

    return result


@router.get("/courses-with-accounts")
async def get_courses_with_fee_accounts(
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get list of courses that have fee accounts (for filter dropdown)."""
    course_ids = db.query(StudentFeeAccount.course_id).distinct().all()
    course_ids = [c[0] for c in course_ids]

    courses = db.query(Course).filter(Course.id.in_(course_ids)).order_by(Course.title).all()

    return [{"id": str(c.id), "title": c.title} for c in courses]


@router.get("/accounts/pending", response_model=List[FeeAccountResponse])
async def get_pending_fee_accounts(
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all accounts with outstanding balances."""
    accounts = db.query(StudentFeeAccount).filter(
        StudentFeeAccount.status.in_(['pending', 'partial'])
    ).order_by(StudentFeeAccount.created_at.desc()).all()

    result = []
    for account in accounts:
        response = FeeAccountResponse.model_validate(account)
        user = db.query(User).filter(User.id == account.user_id).first()
        if user:
            response.student_name = f"{user.first_name} {user.last_name}"
            response.student_email = user.email
            response.student_phone = user.phone
        course = db.query(Course).filter(Course.id == account.course_id).first()
        if course:
            response.course_title = course.title
        result.append(response)

    return result


@router.get("/accounts/{account_id}", response_model=FeeAccountResponse)
async def get_fee_account(
    account_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get a specific fee account."""
    account = db.query(StudentFeeAccount).filter(StudentFeeAccount.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Fee account not found")

    response = FeeAccountResponse.model_validate(account)
    user = db.query(User).filter(User.id == account.user_id).first()
    if user:
        response.student_name = f"{user.first_name} {user.last_name}"
        response.student_email = user.email
        response.student_phone = user.phone
    course = db.query(Course).filter(Course.id == account.course_id).first()
    if course:
        response.course_title = course.title

    return response


@router.get("/accounts/student/{user_id}", response_model=List[FeeAccountResponse])
async def get_student_fee_accounts(
    user_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all fee accounts for a specific student."""
    accounts = db.query(StudentFeeAccount).filter(
        StudentFeeAccount.user_id == user_id
    ).order_by(StudentFeeAccount.created_at.desc()).all()

    result = []
    for account in accounts:
        response = FeeAccountResponse.model_validate(account)
        user = db.query(User).filter(User.id == account.user_id).first()
        if user:
            response.student_name = f"{user.first_name} {user.last_name}"
            response.student_email = user.email
        course = db.query(Course).filter(Course.id == account.course_id).first()
        if course:
            response.course_title = course.title
        result.append(response)

    return result


@router.post("/accounts", response_model=FeeAccountResponse)
async def create_fee_account(
    data: FeeAccountCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Manually create a fee account for an enrollment."""
    # Check enrollment exists
    enrollment = db.query(Enrollment).filter(Enrollment.id == data.enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Check if fee account already exists
    existing = db.query(StudentFeeAccount).filter(
        StudentFeeAccount.enrollment_id == data.enrollment_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Fee account already exists for this enrollment")

    # Get course for price if not provided
    course = db.query(Course).filter(Course.id == enrollment.course_id).first()
    total_fee = Decimal(str(data.total_fee)) if data.total_fee else Decimal(str(course.price or 0))

    fee_account = StudentFeeAccount(
        user_id=enrollment.user_id,
        enrollment_id=enrollment.id,
        course_id=enrollment.course_id,
        total_fee=total_fee,
        amount_paid=Decimal('0'),
        balance=total_fee,
        status='pending' if total_fee > 0 else 'paid',
        payment_plan=data.payment_plan,
        due_date=data.due_date,
        notes=data.notes
    )

    db.add(fee_account)
    db.commit()
    db.refresh(fee_account)

    response = FeeAccountResponse.model_validate(fee_account)
    user = db.query(User).filter(User.id == fee_account.user_id).first()
    if user:
        response.student_name = f"{user.first_name} {user.last_name}"
    response.course_title = course.title if course else None

    return response


# ============================================
# PAYMENT COLLECTION ENDPOINTS
# ============================================

@router.post("/accounts/{account_id}/collect")
async def collect_payment(
    account_id: UUID,
    data: CollectPaymentRequest,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Collect a payment against a fee account."""
    fee_account = db.query(StudentFeeAccount).filter(StudentFeeAccount.id == account_id).first()
    if not fee_account:
        raise HTTPException(status_code=404, detail="Fee account not found")

    if fee_account.status == 'paid':
        raise HTTPException(status_code=400, detail="This account is already fully paid")

    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    if Decimal(str(data.amount)) > fee_account.balance:
        raise HTTPException(status_code=400, detail=f"Amount exceeds balance. Outstanding: {fee_account.balance}")

    # Create payment record
    receipt_number = generate_receipt_number()
    payment = Payment(
        user_id=fee_account.user_id,
        enrollment_id=fee_account.enrollment_id,
        course_id=fee_account.course_id,
        fee_account_id=fee_account.id,
        amount=Decimal(str(data.amount)),
        currency=fee_account.currency,
        payment_method=data.payment_method,
        payment_provider='manual',
        reference_number=data.reference_number or f"COL-{uuid_lib.uuid4().hex[:8].upper()}",
        status='completed',
        payment_date=datetime.utcnow(),
        receipt_number=receipt_number,
        review_notes=data.notes,
        reviewed_by=current_user.id,
        reviewed_at=datetime.utcnow()
    )
    db.add(payment)

    # Update fee account
    fee_account.amount_paid += Decimal(str(data.amount))
    fee_account.balance -= Decimal(str(data.amount))
    fee_account.last_payment_date = datetime.utcnow()
    update_fee_account_status(fee_account)

    # If fully paid, activate enrollment if not already active
    if fee_account.status == 'paid':
        enrollment = db.query(Enrollment).filter(Enrollment.id == fee_account.enrollment_id).first()
        if enrollment:
            enrollment.status = 'active'
            enrollment.payment_status = 'paid'

    db.commit()

    return {
        "message": "Payment collected successfully",
        "receipt_number": receipt_number,
        "amount_collected": float(data.amount),
        "new_balance": float(fee_account.balance),
        "account_status": fee_account.status
    }


@router.post("/accounts/{account_id}/waiver")
async def apply_waiver(
    account_id: UUID,
    data: WaiverRequest,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Apply a fee waiver to an account."""
    fee_account = db.query(StudentFeeAccount).filter(StudentFeeAccount.id == account_id).first()
    if not fee_account:
        raise HTTPException(status_code=404, detail="Fee account not found")

    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Waiver amount must be greater than zero")

    if Decimal(str(data.amount)) > fee_account.balance:
        raise HTTPException(status_code=400, detail=f"Waiver exceeds balance. Outstanding: {fee_account.balance}")

    # Apply waiver
    fee_account.waiver_amount += Decimal(str(data.amount))
    fee_account.balance -= Decimal(str(data.amount))
    fee_account.waiver_reason = data.reason
    fee_account.waived_by = current_user.id
    fee_account.waived_at = datetime.utcnow()
    update_fee_account_status(fee_account)

    # If fully paid after waiver, activate enrollment
    if fee_account.status == 'paid':
        enrollment = db.query(Enrollment).filter(Enrollment.id == fee_account.enrollment_id).first()
        if enrollment:
            enrollment.status = 'active'
            enrollment.payment_status = 'paid'

    db.commit()

    return {
        "message": "Waiver applied successfully",
        "waiver_amount": float(data.amount),
        "new_balance": float(fee_account.balance),
        "account_status": fee_account.status
    }


@router.get("/accounts/{account_id}/payments")
async def get_account_payments(
    account_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all payments for a fee account."""
    fee_account = db.query(StudentFeeAccount).filter(StudentFeeAccount.id == account_id).first()
    if not fee_account:
        raise HTTPException(status_code=404, detail="Fee account not found")

    payments = db.query(Payment).filter(
        Payment.fee_account_id == account_id
    ).order_by(Payment.created_at.desc()).all()

    return [{
        "id": str(p.id),
        "amount": float(p.amount),
        "payment_method": p.payment_method,
        "reference_number": p.reference_number,
        "receipt_number": p.receipt_number,
        "status": p.status,
        "payment_date": p.payment_date.isoformat() if p.payment_date else None,
        "notes": p.review_notes
    } for p in payments]


# ============================================
# STATISTICS ENDPOINTS
# ============================================

@router.get("/statistics", response_model=FeeStatistics)
async def get_fee_statistics(
    course_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get fee collection statistics."""
    query = db.query(StudentFeeAccount)
    if course_id:
        query = query.filter(StudentFeeAccount.course_id == course_id)

    accounts = query.all()

    total_students = len(accounts)
    total_fees_expected = sum(float(a.total_fee) for a in accounts)
    total_collected = sum(float(a.amount_paid) for a in accounts)
    total_outstanding = sum(float(a.balance) for a in accounts)
    fully_paid_count = len([a for a in accounts if a.status == 'paid'])
    partial_paid_count = len([a for a in accounts if a.status == 'partial'])
    unpaid_count = len([a for a in accounts if a.status == 'pending'])

    return FeeStatistics(
        total_students=total_students,
        total_fees_expected=total_fees_expected,
        total_collected=total_collected,
        total_outstanding=total_outstanding,
        fully_paid_count=fully_paid_count,
        partial_paid_count=partial_paid_count,
        unpaid_count=unpaid_count
    )


# ============================================
# ENROLLMENT HOOK - Auto-create fee account
# ============================================

@router.post("/create-for-enrollment/{enrollment_id}")
async def create_fee_account_for_enrollment_endpoint(
    enrollment_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Create a fee account for an existing enrollment that doesn't have one."""
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Check if already exists
    existing = db.query(StudentFeeAccount).filter(
        StudentFeeAccount.enrollment_id == enrollment_id
    ).first()
    if existing:
        return {"message": "Fee account already exists", "account_id": str(existing.id)}

    fee_account = create_fee_account_for_enrollment(db, enrollment)
    db.commit()
    db.refresh(fee_account)

    return {
        "message": "Fee account created",
        "account_id": str(fee_account.id),
        "total_fee": float(fee_account.total_fee)
    }
