import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Boolean, DateTime, Date, Text, ForeignKey, Integer, Numeric, Time
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from ..database import Base


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_date = Column(Date, nullable=False)
    status = Column(String(20), default="present")  # present, absent, late, excused
    notes = Column(Text)
    marked_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        {"sqlite_autoincrement": True},
    )


class LecturerComment(Base):
    __tablename__ = "lecturer_comments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False)
    lecturer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    comment = Column(Text, nullable=False)
    comment_type = Column(String(20))  # performance, feedback, general
    is_private = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    enrollment = relationship("Enrollment", back_populates="comments")


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    certificate_number = Column(String(50), unique=True, nullable=False)
    issue_date = Column(Date, default=date.today)
    final_grade = Column(Numeric(5, 2))
    certificate_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    enrollment = relationship("Enrollment", back_populates="certificate")
    user = relationship("User", back_populates="certificates")
    course = relationship("Course", back_populates="certificates")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id"))
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"))
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="ZMW")
    payment_method = Column(String(50))  # mobile_money, bank_transfer, cash
    payment_provider = Column(String(50))  # cgrate, manual
    transaction_id = Column(String(100))
    reference_number = Column(String(100), unique=True)  # Internal reference for tracking
    status = Column(String(20), default="pending")  # pending, processing, awaiting_approval, completed, failed, refunded
    payment_date = Column(DateTime)
    receipt_number = Column(String(50), unique=True)
    invoice_number = Column(String(50), unique=True)
    payment_metadata = Column(JSONB)

    # Mobile money specific fields
    mobile_number = Column(String(20))
    cgrate_payment_id = Column(String(100))
    cgrate_response_code = Column(String(20))

    # Proof of payment fields (for cash/bank transfer)
    proof_of_payment_url = Column(String(500))
    proof_of_payment_name = Column(String(255))
    proof_notes = Column(Text)  # Notes from student about the payment

    # Admin review fields
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewed_at = Column(DateTime)
    review_notes = Column(Text)  # Admin notes on approval/rejection
    rejection_reason = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="payments", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    enrollment = relationship("Enrollment", backref="payments")
    fee_account = relationship("StudentFeeAccount", back_populates="payments")
    fee_account_id = Column(UUID(as_uuid=True), ForeignKey("student_fee_accounts.id"))


class StudentFeeAccount(Base):
    """Student fee account - tracks fees owed and paid per enrollment."""
    __tablename__ = "student_fee_accounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False, unique=True)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)

    # Fee details
    total_fee = Column(Numeric(10, 2), nullable=False)  # Total course fee
    amount_paid = Column(Numeric(10, 2), default=0)  # Total amount paid
    balance = Column(Numeric(10, 2), nullable=False)  # Outstanding balance
    currency = Column(String(3), default="ZMW")

    # Status
    status = Column(String(20), default="pending")  # pending, partial, paid, waived, cancelled
    payment_plan = Column(String(20), default="full")  # full, installment

    # Dates
    due_date = Column(Date)  # Payment due date
    last_payment_date = Column(DateTime)

    # Admin fields
    notes = Column(Text)
    waiver_reason = Column(Text)
    waiver_amount = Column(Numeric(10, 2), default=0)
    waived_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    waived_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", foreign_keys=[user_id], backref="fee_accounts")
    enrollment = relationship("Enrollment", backref="fee_account", uselist=False)
    course = relationship("Course", backref="fee_accounts")
    payments = relationship("Payment", back_populates="fee_account")
    waiver_admin = relationship("User", foreign_keys=[waived_by])


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    setting_key = Column(String(100), unique=True, nullable=False)
    setting_value = Column(Text)
    setting_type = Column(String(20), default="string")  # string, number, boolean, json
    category = Column(String(50))  # general, email, sms, payment, security
    description = Column(Text)
    is_sensitive = Column(Boolean, default=False)
    updated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    action = Column(String(100), nullable=False)
    entity_type = Column(String(50))
    entity_id = Column(UUID(as_uuid=True))
    old_values = Column(JSONB)
    new_values = Column(JSONB)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50))
    is_read = Column(Boolean, default=False)
    link = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="notifications")


class TeachingSchedule(Base):
    __tablename__ = "teaching_schedule"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    lecturer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day_of_week = Column(Integer)  # 0=Monday, 6=Sunday
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    room_location = Column(String(100))
    is_online = Column(Boolean, default=False)
    meeting_link = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)


class JobPosition(Base):
    __tablename__ = "job_positions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(200), nullable=False)
    department = Column(String(100), nullable=False)
    location = Column(String(200), default="Lusaka, Zambia")
    job_type = Column(String(50), default="Full-time")  # Full-time, Part-time, Contract, Internship
    experience = Column(String(100))  # e.g., "3+ years", "Entry level"
    description = Column(Text, nullable=False)
    requirements = Column(Text)  # Detailed requirements
    responsibilities = Column(Text)  # Job responsibilities
    skills = Column(JSONB)  # JSON array of required skills
    salary_range = Column(String(100))  # Optional salary range
    application_email = Column(String(255), default="careers@codesync.co.zm")
    application_deadline = Column(Date)
    display_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship to applications
    applications = relationship("JobApplication", back_populates="position")


class JobApplicant(Base):
    """Job applicant profile with uploaded documents."""
    __tablename__ = "job_applicants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Personal Information
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    phone = Column(String(20))
    date_of_birth = Column(Date)
    gender = Column(String(20))
    nrc_number = Column(String(50))  # National Registration Card number
    address = Column(Text)
    city = Column(String(100))

    # Professional Information
    current_occupation = Column(String(200))
    years_of_experience = Column(Integer, default=0)
    highest_qualification = Column(String(200))
    skills_summary = Column(Text)
    linkedin_url = Column(String(500))

    # Document URLs
    nrc_document_url = Column(String(500))  # Copy of NRC
    grade12_results_url = Column(String(500))  # G12 results
    qualification_url = Column(String(500))  # Qualification certificates
    cover_letter_url = Column(String(500))  # Cover letter
    cv_url = Column(String(500))  # CV/Resume

    # Status
    profile_complete = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    email_verified = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime)

    # Relationships
    applications = relationship("JobApplication", back_populates="applicant")


class JobApplication(Base):
    """Job application linking applicant to position."""
    __tablename__ = "job_applications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    applicant_id = Column(UUID(as_uuid=True), ForeignKey("job_applicants.id", ondelete="CASCADE"), nullable=False)
    position_id = Column(UUID(as_uuid=True), ForeignKey("job_positions.id", ondelete="CASCADE"), nullable=False)

    # Application specific
    cover_message = Column(Text)  # Optional message with application
    status = Column(String(50), default="pending")  # pending, reviewing, shortlisted, interviewed, offered, rejected, withdrawn

    # Admin notes
    admin_notes = Column(Text)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewed_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    applicant = relationship("JobApplicant", back_populates="applications")
    position = relationship("JobPosition", back_populates="applications")


class Instructor(Base):
    __tablename__ = "instructors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug = Column(String(100), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    title = Column(String(255), nullable=False)
    specialty = Column(String(100))
    tagline = Column(Text)
    image_url = Column(String(500))
    years_experience = Column(Integer, default=0)
    students_trained = Column(String(50))
    bio_full = Column(Text)  # JSON array of paragraphs
    certifications = Column(JSONB)  # JSON array of certifications
    skills = Column(JSONB)  # JSON array of skills
    courses_taught = Column(JSONB)  # JSON array of course objects
    quote = Column(Text)
    linkedin_url = Column(String(500))
    twitter_url = Column(String(500))
    email = Column(String(255))
    display_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================
# ACCOUNTING / EXPENSE MANAGEMENT
# ============================================

class AccountCategory(Base):
    """Chart of accounts categories for double-entry accounting."""
    __tablename__ = "account_categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    code = Column(String(20), unique=True, nullable=False)  # e.g., 1000, 2000, 5000
    account_type = Column(String(20), nullable=False)  # asset, liability, equity, income, expense
    parent_id = Column(UUID(as_uuid=True), ForeignKey("account_categories.id"))
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Self-referential relationship
    parent = relationship("AccountCategory", remote_side=[id], backref="subcategories")
    transactions = relationship("AccountTransaction", back_populates="category")


class ExpenseCategory(Base):
    """Expense categories for easier expense tracking."""
    __tablename__ = "expense_categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    code = Column(String(20), unique=True)
    description = Column(Text)
    icon = Column(String(50))  # Bootstrap icon name
    color = Column(String(20))  # Color code for UI
    budget_limit = Column(Numeric(12, 2))  # Optional monthly budget limit
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    expenses = relationship("Expense", back_populates="category")


class Expense(Base):
    """Expense records."""
    __tablename__ = "expenses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category_id = Column(UUID(as_uuid=True), ForeignKey("expense_categories.id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), default="ZMW")
    description = Column(String(500), nullable=False)
    vendor = Column(String(200))  # Supplier/Vendor name
    reference_number = Column(String(100))  # Invoice/Receipt number
    expense_date = Column(Date, nullable=False)
    payment_method = Column(String(50))  # cash, bank_transfer, cheque, mobile_money
    payment_status = Column(String(20), default="paid")  # paid, pending, partial
    receipt_url = Column(String(500))  # Uploaded receipt
    notes = Column(Text)
    
    # Approval workflow
    requires_approval = Column(Boolean, default=False)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approved_at = Column(DateTime)
    
    # Audit
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    category = relationship("ExpenseCategory", back_populates="expenses")
    creator = relationship("User", foreign_keys=[created_by])
    approver = relationship("User", foreign_keys=[approved_by])
    journal_entries = relationship("AccountTransaction", back_populates="expense")


class AccountTransaction(Base):
    """Double-entry accounting transactions (journal entries)."""
    __tablename__ = "account_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_date = Column(Date, nullable=False)
    reference_number = Column(String(50), unique=True)  # JE-YYYYMMDD-XXXX
    description = Column(String(500), nullable=False)
    
    # Account entry
    category_id = Column(UUID(as_uuid=True), ForeignKey("account_categories.id"), nullable=False)
    debit_amount = Column(Numeric(12, 2), default=0)
    credit_amount = Column(Numeric(12, 2), default=0)
    
    # Links to source documents
    expense_id = Column(UUID(as_uuid=True), ForeignKey("expenses.id"))
    payment_id = Column(UUID(as_uuid=True), ForeignKey("payments.id"))
    
    # Grouping for double-entry (all entries with same group_id are part of one transaction)
    journal_group_id = Column(UUID(as_uuid=True), nullable=False)
    
    # Audit
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_reconciled = Column(Boolean, default=False)
    reconciled_at = Column(DateTime)

    # Relationships
    category = relationship("AccountCategory", back_populates="transactions")
    expense = relationship("Expense", back_populates="journal_entries")
    creator = relationship("User", foreign_keys=[created_by])


class IncomeRecord(Base):
    """Track all income sources beyond student payments."""
    __tablename__ = "income_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(100), nullable=False)  # tuition, donation, grant, other
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), default="ZMW")
    description = Column(String(500))
    reference_number = Column(String(100))
    income_date = Column(Date, nullable=False)
    payment_id = Column(UUID(as_uuid=True), ForeignKey("payments.id"))  # Link to student payment if applicable
    
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    creator = relationship("User", foreign_keys=[created_by])
