from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Any
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID


class CategoryCreate(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    icon: Optional[str] = None
    parent_id: Optional[UUID] = None
    is_active: bool = True


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: Optional[str]
    icon: Optional[str]
    parent_id: Optional[UUID]
    is_active: bool
    created_at: datetime
    course_count: int = 0

    class Config:
        from_attributes = True


class LessonCreate(BaseModel):
    title: str
    description: Optional[str] = None
    content_type: str  # video, pdf, pptx, document, text
    content_url: Optional[str] = None
    content_text: Optional[str] = None
    duration_minutes: Optional[int] = None
    order_index: int
    is_locked: bool = True
    is_preview: bool = False


class LessonResponse(BaseModel):
    id: UUID
    module_id: UUID
    title: str
    description: Optional[str]
    content_type: str
    content_url: Optional[str]
    content_text: Optional[str]
    duration_minutes: Optional[int]
    order_index: int
    is_locked: bool
    is_preview: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ModuleCreate(BaseModel):
    title: str
    description: Optional[str] = None
    order_index: int
    is_locked: bool = True
    unlock_date: Optional[datetime] = None


class ModuleTestInfo(BaseModel):
    id: UUID
    title: str
    passing_score: Optional[int] = 70
    max_attempts: Optional[int] = 2
    time_limit_minutes: Optional[int] = None
    question_count: int = 0

class ModuleResponse(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    description: Optional[str]
    order_index: int
    is_locked: bool
    unlock_date: Optional[datetime]
    created_at: datetime
    lessons: List[LessonResponse] = []
    require_module_test: bool = False
    module_test: Optional[ModuleTestInfo] = None

    class Config:
        from_attributes = True


class QuizQuestionCreate(BaseModel):
    question_text: str
    question_type: str = "multiple_choice"
    options: Optional[List[dict]] = None  # [{id, text, is_correct}]
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None
    points: int = 1
    order_index: Optional[int] = None


class QuizQuestionResponse(BaseModel):
    id: UUID
    quiz_id: UUID
    question_text: str
    question_type: str
    options: Optional[List[dict]]
    correct_answer: Optional[str]
    explanation: Optional[str]
    points: int
    order_index: int
    created_at: datetime

    class Config:
        from_attributes = True


class QuizCreate(BaseModel):
    lesson_id: Optional[UUID] = None
    module_id: Optional[UUID] = None
    course_id: Optional[UUID] = None
    title: str
    description: Optional[str] = None
    quiz_type: str  # pre_test, lesson_quiz, module_test, final_exam
    time_limit_minutes: Optional[int] = None
    passing_score: int = 70
    max_attempts: int = 3
    shuffle_questions: bool = True
    show_correct_answers: bool = False
    questions: List[QuizQuestionCreate] = []


class QuizResponse(BaseModel):
    id: UUID
    lesson_id: Optional[UUID]
    module_id: Optional[UUID]
    course_id: Optional[UUID]
    title: str
    description: Optional[str]
    quiz_type: str
    time_limit_minutes: Optional[int]
    passing_score: int
    max_attempts: int
    shuffle_questions: bool
    show_correct_answers: bool
    is_active: bool
    created_at: datetime
    questions: List[QuizQuestionResponse] = []

    class Config:
        from_attributes = True


class CourseCreate(BaseModel):
    title: str
    slug: str
    short_description: Optional[str] = None
    full_description: Optional[str] = None
    category_id: Optional[UUID] = None
    price: Decimal
    currency: str = "ZMW"
    discount_price: Optional[Decimal] = None
    duration_hours: Optional[int] = None
    difficulty_level: Optional[str] = None
    delivery_mode: Optional[str] = "online"  # online, physical, blended
    prerequisites: Optional[str] = None
    requirements: Optional[str] = None
    what_you_learn: Optional[List[str]] = None
    target_audience: Optional[str] = None
    enrollment_limit: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class CourseUpdate(BaseModel):
    title: Optional[str] = None
    short_description: Optional[str] = None
    full_description: Optional[str] = None
    category_id: Optional[UUID] = None
    price: Optional[Decimal] = None
    discount_price: Optional[Decimal] = None
    duration_hours: Optional[int] = None
    difficulty_level: Optional[str] = None
    delivery_mode: Optional[str] = None  # online, physical, blended
    prerequisites: Optional[str] = None
    requirements: Optional[str] = None
    what_you_learn: Optional[List[str]] = None
    target_audience: Optional[str] = None
    is_published: Optional[bool] = None
    is_featured: Optional[bool] = None
    enrollment_limit: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class CourseResponse(BaseModel):
    id: UUID
    title: str
    slug: str
    short_description: Optional[str]
    full_description: Optional[str]
    thumbnail: Optional[str]
    preview_video: Optional[str]
    category_id: Optional[UUID]
    price: Decimal
    currency: str
    discount_price: Optional[Decimal]
    duration_hours: Optional[int]
    duration_weeks: Optional[int]
    difficulty_level: Optional[str]
    delivery_mode: Optional[str]
    prerequisites: Optional[str]
    requirements: Optional[str]
    what_you_learn: Optional[List[str]]
    target_audience: Optional[str]
    is_published: bool
    is_featured: bool
    enrollment_limit: Optional[int]
    start_date: Optional[date]
    end_date: Optional[date]
    approval_status: str
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryResponse] = None
    modules: List[ModuleResponse] = []

    class Config:
        from_attributes = True


class CourseListResponse(BaseModel):
    id: UUID
    title: str
    slug: str
    short_description: Optional[str]
    thumbnail: Optional[str]
    price: Decimal
    currency: str
    discount_price: Optional[Decimal]
    duration_hours: Optional[int]
    duration_weeks: Optional[int]
    difficulty_level: Optional[str]
    delivery_mode: Optional[str]
    is_published: bool
    is_featured: bool
    category: Optional[CategoryResponse] = None

    class Config:
        from_attributes = True


class ApplicationCreate(BaseModel):
    course_id: UUID
    applicant_email: EmailStr
    applicant_phone: Optional[str] = None
    applicant_name: str
    applicant_data: Optional[dict] = None  # Additional form fields


class ApplicationResponse(BaseModel):
    id: UUID
    course_id: UUID
    applicant_email: str
    applicant_phone: Optional[str]
    applicant_name: str
    applicant_data: Optional[dict]
    status: str
    rejection_reason: Optional[str]
    reviewed_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class CourseBasicResponse(BaseModel):
    id: UUID
    title: str
    slug: str
    short_description: Optional[str]
    thumbnail: Optional[str]
    duration_hours: Optional[int]
    difficulty_level: Optional[str]
    delivery_mode: Optional[str]

    class Config:
        from_attributes = True


class UserBasicResponse(BaseModel):
    id: UUID
    email: str
    first_name: str
    last_name: str
    phone: Optional[str] = None

    class Config:
        from_attributes = True


class EnrollmentResponse(BaseModel):
    id: UUID
    user_id: UUID
    course_id: UUID
    user: Optional[UserBasicResponse] = None
    course: Optional[CourseBasicResponse] = None
    status: str
    enrolled_at: datetime
    completed_at: Optional[datetime]
    progress_percentage: int

    class Config:
        from_attributes = True


class ProgressResponse(BaseModel):
    id: UUID
    enrollment_id: UUID
    lesson_id: UUID
    is_completed: bool
    completed_at: Optional[datetime]
    time_spent_seconds: int
    last_accessed: Optional[datetime]

    class Config:
        from_attributes = True


class QuizAttemptCreate(BaseModel):
    answers: dict  # {question_id: selected_answer}


class QuizAttemptResponse(BaseModel):
    id: UUID
    quiz_id: UUID
    score: Optional[int]
    max_score: Optional[int]
    percentage: Optional[Decimal]
    passed: Optional[bool]
    time_taken_seconds: Optional[int]
    started_at: datetime
    completed_at: Optional[datetime]
    answers: Optional[dict] = None  # {question_id: selected_answer}

    class Config:
        from_attributes = True
