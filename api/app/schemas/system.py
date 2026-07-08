from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID


class PaymentCreate(BaseModel):
    course_id: UUID
    amount: Decimal
    currency: str = "ZMW"
    payment_method: str  # mobile_money, bank_transfer, cash, card


class PaymentResponse(BaseModel):
    id: UUID
    user_id: Optional[UUID]
    enrollment_id: Optional[UUID]
    course_id: Optional[UUID]
    amount: Decimal
    currency: str
    payment_method: Optional[str]
    payment_provider: Optional[str]
    transaction_id: Optional[str]
    status: str
    payment_date: Optional[datetime]
    receipt_number: Optional[str]
    invoice_number: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationResponse(BaseModel):
    id: UUID
    user_id: UUID
    title: str
    message: str
    notification_type: Optional[str]
    is_read: bool
    link: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationCreate(BaseModel):
    user_id: UUID
    title: str
    message: str
    notification_type: Optional[str] = None
    link: Optional[str] = None


class SettingUpdate(BaseModel):
    setting_value: str
    setting_type: Optional[str] = None
    description: Optional[str] = None


class SettingResponse(BaseModel):
    id: UUID
    setting_key: str
    setting_value: Optional[str]
    setting_type: str
    category: Optional[str]
    description: Optional[str]
    is_sensitive: bool
    updated_at: datetime

    class Config:
        from_attributes = True


class AttendanceCreate(BaseModel):
    course_id: UUID
    user_id: UUID
    session_date: date
    status: str = "present"  # present, absent, late, excused
    notes: Optional[str] = None


class AttendanceResponse(BaseModel):
    id: UUID
    course_id: UUID
    user_id: UUID
    session_date: date
    status: str
    notes: Optional[str]
    marked_by: Optional[UUID]
    created_at: datetime

    class Config:
        from_attributes = True


class CertificateResponse(BaseModel):
    id: UUID
    enrollment_id: UUID
    user_id: UUID
    course_id: UUID
    certificate_number: str
    issue_date: date
    final_grade: Optional[Decimal]
    certificate_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class AssignmentCreate(BaseModel):
    course_id: UUID
    module_id: Optional[UUID] = None
    title: str
    description: Optional[str] = None
    instructions: Optional[str] = None
    due_date: Optional[datetime] = None
    max_score: int = 100


class AssignmentResponse(BaseModel):
    id: UUID
    course_id: UUID
    module_id: Optional[UUID]
    title: str
    description: Optional[str]
    instructions: Optional[str]
    due_date: Optional[datetime]
    max_score: int
    created_by: Optional[UUID]
    created_at: datetime

    class Config:
        from_attributes = True


class SubmissionCreate(BaseModel):
    submission_text: Optional[str] = None
    submission_files: Optional[List[str]] = None


class SubmissionResponse(BaseModel):
    id: UUID
    assignment_id: UUID
    user_id: UUID
    submission_text: Optional[str]
    submission_files: Optional[List[str]]
    score: Optional[int]
    feedback: Optional[str]
    graded_by: Optional[UUID]
    graded_at: Optional[datetime]
    submitted_at: datetime

    class Config:
        from_attributes = True


class GradeSubmission(BaseModel):
    score: int
    feedback: Optional[str] = None


class LecturerCommentCreate(BaseModel):
    enrollment_id: UUID
    comment: str
    comment_type: Optional[str] = "general"
    is_private: bool = False


class LecturerCommentResponse(BaseModel):
    id: UUID
    enrollment_id: UUID
    lecturer_id: UUID
    comment: str
    comment_type: Optional[str]
    is_private: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DashboardStats(BaseModel):
    total_students: int
    total_courses: int
    total_enrollments: int
    total_revenue: Decimal
    pending_applications: int
    active_courses: int


class ReportFilters(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    course_id: Optional[UUID] = None
    status: Optional[str] = None
