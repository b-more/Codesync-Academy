from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
import os
import shutil
import uuid as uuid_lib

from ..database import get_db
from ..models import User, Enrollment, Course
from ..models.system import Payment, StudentFeeAccount
from ..middleware.auth import get_current_active_user, require_roles
from ..services.cgrate_service import get_cgrate_service
from pydantic import BaseModel


router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])

UPLOAD_DIR = "/app/uploads/payments"


# ============================================
# SCHEMAS
# ============================================

class PaymentCreate(BaseModel):
    course_id: UUID
    amount: float
    payment_method: str  # mobile_money, bank_transfer, cash
    mobile_number: Optional[str] = None  # Required for mobile_money


class PaymentResponse(BaseModel):
    id: UUID
    user_id: UUID
    course_id: Optional[UUID]
    enrollment_id: Optional[UUID] = None
    fee_account_id: Optional[UUID] = None
    amount: float
    currency: str
    payment_method: str
    status: str
    reference_number: Optional[str] = None
    receipt_number: Optional[str] = None
    transaction_id: Optional[str] = None
    mobile_number: Optional[str] = None
    proof_of_payment_url: Optional[str] = None
    proof_of_payment_name: Optional[str] = None
    proof_notes: Optional[str] = None
    review_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    payment_date: Optional[datetime] = None
    course_title: Optional[str] = None
    student_name: Optional[str] = None

    class Config:
        from_attributes = True


class PaymentStatusUpdate(BaseModel):
    status: str  # approved, rejected
    review_notes: Optional[str] = None
    rejection_reason: Optional[str] = None


# ============================================
# HELPER FUNCTIONS
# ============================================

def generate_reference_number() -> str:
    """Generate unique payment reference number."""
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    unique_id = uuid_lib.uuid4().hex[:6].upper()
    return f"PAY-{timestamp}-{unique_id}"


def generate_receipt_number() -> str:
    """Generate unique receipt number."""
    timestamp = datetime.utcnow().strftime('%Y%m%d')
    unique_id = uuid_lib.uuid4().hex[:8].upper()
    return f"RCP-{timestamp}-{unique_id}"


# ============================================
# STUDENT PAYMENT ENDPOINTS
# ============================================

@router.post("/initiate", response_model=PaymentResponse)
async def initiate_payment(
    payment: PaymentCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Initiate a new payment for course enrollment."""
    # Verify course exists and get price
    course = db.query(Course).filter(Course.id == payment.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # Check if already enrolled
    existing_enrollment = db.query(Enrollment).filter(
        Enrollment.user_id == current_user.id,
        Enrollment.course_id == payment.course_id,
        Enrollment.status.in_(["active", "completed"])
    ).first()
    if existing_enrollment:
        raise HTTPException(status_code=400, detail="Already enrolled in this course")

    # Validate payment method
    valid_methods = ["mobile_money", "bank_transfer", "cash"]
    if payment.payment_method not in valid_methods:
        raise HTTPException(status_code=400, detail=f"Invalid payment method. Must be one of: {', '.join(valid_methods)}")

    # For mobile money, require phone number
    if payment.payment_method == "mobile_money" and not payment.mobile_number:
        raise HTTPException(status_code=400, detail="Mobile number is required for mobile money payments")

    # Generate reference number
    reference_number = generate_reference_number()

    # Create payment record
    new_payment = Payment(
        user_id=current_user.id,
        course_id=payment.course_id,
        amount=Decimal(str(payment.amount)),
        currency="ZMW",
        payment_method=payment.payment_method,
        payment_provider="cgrate" if payment.payment_method == "mobile_money" else "manual",
        reference_number=reference_number,
        mobile_number=payment.mobile_number,
        status="pending"
    )

    db.add(new_payment)
    db.commit()
    db.refresh(new_payment)

    # For mobile money, initiate CGrate payment
    if payment.payment_method == "mobile_money":
        cgrate = get_cgrate_service()
        result = cgrate.process_customer_payment(
            amount=float(payment.amount),
            customer_mobile=payment.mobile_number,
            payment_reference=reference_number
        )

        if result.get('success'):
            new_payment.status = "processing"
            new_payment.cgrate_payment_id = result.get('paymentID')
            new_payment.cgrate_response_code = result.get('responseCode')
            new_payment.payment_metadata = result
        else:
            new_payment.status = "failed"
            new_payment.cgrate_response_code = result.get('responseCode', 'ERROR')
            new_payment.payment_metadata = result

        db.commit()
        db.refresh(new_payment)
    else:
        # For cash/bank transfer, set status to awaiting proof
        new_payment.status = "awaiting_proof"
        db.commit()
        db.refresh(new_payment)

    response = PaymentResponse.model_validate(new_payment)
    response.course_title = course.title

    return response


@router.post("/{payment_id}/upload-proof")
async def upload_proof_of_payment(
    payment_id: UUID,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Upload proof of payment for cash or bank transfer."""
    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.user_id == current_user.id
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.payment_method == "mobile_money":
        raise HTTPException(status_code=400, detail="Mobile money payments don't require proof upload")

    if payment.status not in ["pending", "awaiting_proof"]:
        raise HTTPException(status_code=400, detail="Cannot upload proof for this payment status")

    # Create upload directory
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # Generate unique filename
    file_ext = os.path.splitext(file.filename)[1]
    unique_filename = f"{payment_id}_{uuid_lib.uuid4().hex[:8]}{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)

    # Save file
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Update payment record
    payment.proof_of_payment_url = f"/uploads/payments/{unique_filename}"
    payment.proof_of_payment_name = file.filename
    payment.proof_notes = notes
    payment.status = "awaiting_approval"
    payment.updated_at = datetime.utcnow()

    db.commit()

    return {
        "message": "Proof of payment uploaded successfully",
        "payment_id": str(payment.id),
        "status": payment.status,
        "file_url": payment.proof_of_payment_url
    }


@router.get("/my-payments", response_model=List[PaymentResponse])
async def get_my_payments(
    status_filter: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user's payment history."""
    query = db.query(Payment).filter(Payment.user_id == current_user.id)

    if status_filter:
        query = query.filter(Payment.status == status_filter)

    payments = query.order_by(Payment.created_at.desc()).all()

    result = []
    for payment in payments:
        response = PaymentResponse.model_validate(payment)
        if payment.course_id:
            course = db.query(Course).filter(Course.id == payment.course_id).first()
            if course:
                response.course_title = course.title
        result.append(response)

    return result


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get a specific payment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    # Check authorization
    is_staff = current_user.has_any_role(["superuser", "admin", "accountant"])
    if not is_staff and payment.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    response = PaymentResponse.model_validate(payment)
    if payment.course_id:
        course = db.query(Course).filter(Course.id == payment.course_id).first()
        if course:
            response.course_title = course.title

    return response


@router.get("/{payment_id}/check-status")
async def check_payment_status(
    payment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Check mobile money payment status."""
    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.user_id == current_user.id
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.payment_method != "mobile_money":
        return {
            "payment_id": str(payment.id),
            "status": payment.status,
            "message": "Not a mobile money payment"
        }

    if payment.status == "completed":
        return {
            "payment_id": str(payment.id),
            "status": "completed",
            "message": "Payment already completed"
        }

    # Query CGrate for status
    cgrate = get_cgrate_service()
    result = cgrate.query_customer_payment(payment.reference_number)

    if result.get('payment_complete'):
        # Update payment status
        payment.status = "completed"
        payment.payment_date = datetime.utcnow()
        payment.receipt_number = generate_receipt_number()
        payment.payment_metadata = {**(payment.payment_metadata or {}), 'status_check': result}

        # Create or activate enrollment
        enrollment = db.query(Enrollment).filter(
            Enrollment.user_id == current_user.id,
            Enrollment.course_id == payment.course_id
        ).first()

        if enrollment:
            enrollment.status = "active"
            enrollment.payment_status = "paid"
        else:
            enrollment = Enrollment(
                user_id=current_user.id,
                course_id=payment.course_id,
                status="active",
                payment_status="paid"
            )
            db.add(enrollment)

        payment.enrollment_id = enrollment.id
        db.commit()

        return {
            "payment_id": str(payment.id),
            "status": "completed",
            "message": "Payment completed successfully",
            "enrollment_id": str(enrollment.id)
        }

    return {
        "payment_id": str(payment.id),
        "status": payment.status,
        "cgrate_status": result.get('payment_status', 'unknown'),
        "message": result.get('message', 'Payment still processing')
    }


# ============================================
# ADMIN PAYMENT MANAGEMENT ENDPOINTS
# ============================================

@router.get("/admin/pending", response_model=List[PaymentResponse])
async def get_pending_payments(
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all payments awaiting approval."""
    payments = db.query(Payment).filter(
        Payment.status == "awaiting_approval"
    ).order_by(Payment.created_at.desc()).all()

    result = []
    for payment in payments:
        response = PaymentResponse.model_validate(payment)
        # Get user info
        user = db.query(User).filter(User.id == payment.user_id).first()
        if user:
            response.student_name = f"{user.first_name} {user.last_name}"
        # Get course info
        if payment.course_id:
            course = db.query(Course).filter(Course.id == payment.course_id).first()
            if course:
                response.course_title = course.title
        result.append(response)

    return result


@router.get("/admin/all", response_model=List[PaymentResponse])
async def get_all_payments(
    status_filter: Optional[str] = None,
    payment_method: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Get all payments with optional filters."""
    query = db.query(Payment)

    if status_filter:
        query = query.filter(Payment.status == status_filter)
    if payment_method:
        query = query.filter(Payment.payment_method == payment_method)

    payments = query.order_by(Payment.created_at.desc()).all()

    result = []
    for payment in payments:
        response = PaymentResponse.model_validate(payment)
        user = db.query(User).filter(User.id == payment.user_id).first()
        if user:
            response.student_name = f"{user.first_name} {user.last_name}"
        if payment.course_id:
            course = db.query(Course).filter(Course.id == payment.course_id).first()
            if course:
                response.course_title = course.title
        result.append(response)

    return result


@router.put("/admin/{payment_id}/approve")
async def approve_payment(
    payment_id: UUID,
    update: PaymentStatusUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Approve a payment and activate enrollment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Cannot approve payment with status: {payment.status}")

    # Update payment status
    payment.status = "completed"
    payment.reviewed_by = current_user.id
    payment.reviewed_at = datetime.utcnow()
    payment.review_notes = update.review_notes
    payment.payment_date = datetime.utcnow()
    payment.receipt_number = generate_receipt_number()

    # Get or create enrollment
    enrollment = db.query(Enrollment).filter(
        Enrollment.user_id == payment.user_id,
        Enrollment.course_id == payment.course_id
    ).first()

    if enrollment:
        enrollment.status = "active"
        enrollment.payment_status = "paid"
    else:
        enrollment = Enrollment(
            user_id=payment.user_id,
            course_id=payment.course_id,
            status="active",
            payment_status="paid"
        )
        db.add(enrollment)
        db.flush()

    payment.enrollment_id = enrollment.id

    # Update fee account if exists
    fee_account = db.query(StudentFeeAccount).filter(
        StudentFeeAccount.enrollment_id == enrollment.id
    ).first()

    if fee_account:
        # Link payment to fee account
        payment.fee_account_id = fee_account.id
        # Update fee account
        fee_account.amount_paid += payment.amount
        fee_account.balance -= payment.amount
        if fee_account.balance <= 0:
            fee_account.balance = Decimal('0')
            fee_account.status = 'paid'
        elif fee_account.amount_paid > 0:
            fee_account.status = 'partial'
        fee_account.last_payment_date = datetime.utcnow()
    else:
        # Create fee account if it doesn't exist
        course = db.query(Course).filter(Course.id == payment.course_id).first()
        if course:
            total_fee = Decimal(str(course.price or 0))
            fee_account = StudentFeeAccount(
                user_id=payment.user_id,
                enrollment_id=enrollment.id,
                course_id=payment.course_id,
                total_fee=total_fee,
                amount_paid=payment.amount,
                balance=max(Decimal('0'), total_fee - payment.amount),
                status='paid' if payment.amount >= total_fee else 'partial',
                payment_plan='full',
                last_payment_date=datetime.utcnow()
            )
            db.add(fee_account)
            db.flush()
            payment.fee_account_id = fee_account.id

    db.commit()

    return {
        "message": "Payment approved successfully",
        "payment_id": str(payment.id),
        "receipt_number": payment.receipt_number,
        "enrollment_id": str(enrollment.id)
    }


@router.put("/admin/{payment_id}/reject")
async def reject_payment(
    payment_id: UUID,
    update: PaymentStatusUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant"])),
    db: Session = Depends(get_db)
):
    """Reject a payment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Cannot reject payment with status: {payment.status}")

    if not update.rejection_reason:
        raise HTTPException(status_code=400, detail="Rejection reason is required")

    # Update payment status
    payment.status = "rejected"
    payment.reviewed_by = current_user.id
    payment.reviewed_at = datetime.utcnow()
    payment.review_notes = update.review_notes
    payment.rejection_reason = update.rejection_reason

    db.commit()

    return {
        "message": "Payment rejected",
        "payment_id": str(payment.id),
        "rejection_reason": payment.rejection_reason
    }


# ============================================
# BANK DETAILS ENDPOINT
# ============================================

@router.get("/bank-details")
async def get_bank_details(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get bank account details for bank transfer payments."""
    return {
        "bank_name": "Zanaco Bank Zambia",
        "account_name": "CodeSync Academy Limited",
        "account_number": "1234567890123",
        "branch": "Lusaka Main Branch",
        "branch_code": "01",
        "swift_code": "ZNCOZMLU",
        "currency": "ZMW",
        "instructions": "Please use your Reference Number as the payment reference when making the transfer."
    }
