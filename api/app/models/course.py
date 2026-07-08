import uuid
from datetime import datetime
from decimal import Decimal
from sqlalchemy import Column, String, Boolean, DateTime, Date, Text, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, backref
from ..database import Base


class CourseCategory(Base):
    __tablename__ = "course_categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    icon = Column(String(100))
    parent_id = Column(UUID(as_uuid=True), ForeignKey("course_categories.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    parent = relationship("CourseCategory", remote_side=[id], backref="subcategories")
    courses = relationship("Course", back_populates="category")


class Course(Base):
    __tablename__ = "courses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, nullable=False)
    short_description = Column(Text)
    full_description = Column(Text)
    thumbnail = Column(String(500))
    preview_video = Column(String(500))
    category_id = Column(UUID(as_uuid=True), ForeignKey("course_categories.id"))
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="ZMW")
    discount_price = Column(Numeric(10, 2))
    duration_hours = Column(Integer)
    duration_weeks = Column(Integer)  # Course duration in weeks
    difficulty_level = Column(String(20))  # beginner, intermediate, advanced
    delivery_mode = Column(String(20), default="online")  # online, physical, blended
    prerequisites = Column(Text)
    requirements = Column(Text)
    what_you_learn = Column(JSONB)
    target_audience = Column(Text)
    is_published = Column(Boolean, default=False)
    is_featured = Column(Boolean, default=False)
    enrollment_limit = Column(Integer)
    start_date = Column(Date)
    end_date = Column(Date)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approval_status = Column(String(20), default="pending")  # pending, approved, rejected
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    category = relationship("CourseCategory", back_populates="courses")
    modules = relationship("Module", back_populates="course", order_by="Module.order_index")
    enrollments = relationship("Enrollment", back_populates="course")
    applications = relationship("CourseApplication", back_populates="course")
    lecturers = relationship("User", secondary="course_lecturers", backref="teaching_courses")
    quizzes = relationship("Quiz", back_populates="course")
    assignments = relationship("Assignment", back_populates="course")
    certificates = relationship("Certificate", back_populates="course")

    @property
    def current_price(self):
        if self.discount_price and self.discount_price < self.price:
            return self.discount_price
        return self.price


class CourseLecturer(Base):
    __tablename__ = "course_lecturers"

    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    lecturer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    is_primary = Column(Boolean, default=False)
    assigned_at = Column(DateTime, default=datetime.utcnow)


class Module(Base):
    __tablename__ = "modules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    order_index = Column(Integer, nullable=False)
    is_locked = Column(Boolean, default=True)
    unlock_date = Column(DateTime)
    require_module_test = Column(Boolean, default=False)  # Must pass module test to proceed
    module_test_passing_score = Column(Integer, default=70)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    course = relationship("Course", back_populates="modules")
    lessons = relationship("Lesson", back_populates="module", order_by="Lesson.order_index")
    quizzes = relationship("Quiz", back_populates="module")


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    module_id = Column(UUID(as_uuid=True), ForeignKey("modules.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    content_type = Column(String(20), nullable=False)  # video, pdf, pptx, document, text
    content_url = Column(String(500))
    content_text = Column(Text)
    duration_minutes = Column(Integer)
    order_index = Column(Integer, nullable=False)
    is_locked = Column(Boolean, default=True)
    is_preview = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    module = relationship("Module", back_populates="lessons")
    progress = relationship("StudentProgress", back_populates="lesson")
    quizzes = relationship("Quiz", back_populates="lesson")
    materials = relationship("LessonMaterial", back_populates="lesson", order_by="LessonMaterial.order_index")


class LessonMaterial(Base):
    __tablename__ = "lesson_materials"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    file_type = Column(String(50))  # pdf, docx, xlsx, zip, etc.
    file_url = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer)
    order_index = Column(Integer, default=0)
    is_required = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    lesson = relationship("Lesson", back_populates="materials")


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"))
    module_id = Column(UUID(as_uuid=True), ForeignKey("modules.id", ondelete="CASCADE"))
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"))
    title = Column(String(255), nullable=False)
    description = Column(Text)
    quiz_type = Column(String(20), nullable=False)  # pre_test, lesson_quiz, module_test, final_exam
    time_limit_minutes = Column(Integer)
    passing_score = Column(Integer, default=70)
    max_attempts = Column(Integer, default=3)
    shuffle_questions = Column(Boolean, default=True)
    show_correct_answers = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    lesson = relationship("Lesson", back_populates="quizzes")
    module = relationship("Module", back_populates="quizzes")
    course = relationship("Course", back_populates="quizzes")
    questions = relationship("QuizQuestion", back_populates="quiz", order_by="QuizQuestion.order_index")
    attempts = relationship("QuizAttempt", back_populates="quiz")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quiz_id = Column(UUID(as_uuid=True), ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    question_text = Column(Text, nullable=False)
    question_type = Column(String(20), default="multiple_choice")  # multiple_choice, true_false, short_answer
    options = Column(JSONB)  # Array of {id, text, is_correct}
    correct_answer = Column(Text)
    explanation = Column(Text)
    points = Column(Integer, default=1)
    order_index = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    quiz = relationship("Quiz", back_populates="questions")


class CourseApplication(Base):
    __tablename__ = "course_applications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    applicant_email = Column(String(255), nullable=False)
    applicant_phone = Column(String(20))
    applicant_name = Column(String(200), nullable=False)
    applicant_data = Column(JSONB)  # Additional form fields
    status = Column(String(20), default="pending")  # pending, approved, rejected
    rejection_reason = Column(Text)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    course = relationship("Course", back_populates="applications")
    enrollment = relationship("Enrollment", back_populates="application", uselist=False)


class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    application_id = Column(UUID(as_uuid=True), ForeignKey("course_applications.id"))
    status = Column(String(20), default="active")  # active, completed, suspended, cancelled
    enrolled_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    progress_percentage = Column(Integer, default=0)

    # Relationships
    user = relationship("User", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")
    application = relationship("CourseApplication", back_populates="enrollment")
    progress = relationship("StudentProgress", back_populates="enrollment")
    quiz_attempts = relationship("QuizAttempt", back_populates="enrollment")
    comments = relationship("LecturerComment", back_populates="enrollment")
    certificate = relationship("Certificate", back_populates="enrollment", uselist=False)


class StudentProgress(Base):
    __tablename__ = "student_progress"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime)
    time_spent_seconds = Column(Integer, default=0)
    last_accessed = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    enrollment = relationship("Enrollment", back_populates="progress")
    lesson = relationship("Lesson", back_populates="progress")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    quiz_id = Column(UUID(as_uuid=True), ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"))
    score = Column(Integer)
    max_score = Column(Integer)
    percentage = Column(Numeric(5, 2))
    passed = Column(Boolean)
    time_taken_seconds = Column(Integer)
    answers = Column(JSONB)  # {question_id: selected_answer}
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

    # Relationships
    user = relationship("User", back_populates="quiz_attempts")
    quiz = relationship("Quiz", back_populates="attempts")
    enrollment = relationship("Enrollment", back_populates="quiz_attempts")


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    module_id = Column(UUID(as_uuid=True), ForeignKey("modules.id"))
    title = Column(String(255), nullable=False)
    description = Column(Text)
    instructions = Column(Text)
    due_date = Column(DateTime)
    max_score = Column(Integer, default=100)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    course = relationship("Course", back_populates="assignments")
    submissions = relationship("AssignmentSubmission", back_populates="assignment")


class AssignmentSubmission(Base):
    __tablename__ = "assignment_submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assignment_id = Column(UUID(as_uuid=True), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    submission_text = Column(Text)
    submission_files = Column(JSONB)  # Array of file URLs
    score = Column(Integer)
    feedback = Column(Text)
    graded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    graded_at = Column(DateTime)
    submitted_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    assignment = relationship("Assignment", back_populates="submissions")
    user = relationship("User", back_populates="assignment_submissions", foreign_keys=[user_id])


# ============================================
# GAMIFICATION & ENGAGEMENT MODELS
# ============================================

class UserGamification(Base):
    """Track user's XP, level, and streaks"""
    __tablename__ = "user_gamification"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    total_xp = Column(Integer, default=0)
    level = Column(Integer, default=1)
    current_streak = Column(Integer, default=0)
    longest_streak = Column(Integer, default=0)
    last_activity_date = Column(Date)
    lessons_completed = Column(Integer, default=0)
    quizzes_passed = Column(Integer, default=0)
    courses_completed = Column(Integer, default=0)
    total_time_spent_minutes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="gamification")
    badges = relationship("UserBadge", back_populates="user_gamification")


class Badge(Base):
    """Available badges/achievements"""
    __tablename__ = "badges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(Text)
    icon = Column(String(50))  # Bootstrap icon name or emoji
    color = Column(String(20), default="primary")  # Badge color theme
    category = Column(String(50))  # learning, streak, social, achievement
    requirement_type = Column(String(50))  # lessons_completed, streak_days, quizzes_passed, etc.
    requirement_value = Column(Integer)  # Number required to earn
    xp_reward = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserBadge(Base):
    """Badges earned by users"""
    __tablename__ = "user_badges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_gamification_id = Column(UUID(as_uuid=True), ForeignKey("user_gamification.id", ondelete="CASCADE"), nullable=False)
    badge_id = Column(UUID(as_uuid=True), ForeignKey("badges.id", ondelete="CASCADE"), nullable=False)
    earned_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user_gamification = relationship("UserGamification", back_populates="badges")
    badge = relationship("Badge")


class XPTransaction(Base):
    """Track XP gains for history/analytics"""
    __tablename__ = "xp_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    amount = Column(Integer, nullable=False)
    source = Column(String(50))  # lesson_complete, quiz_pass, streak_bonus, badge_earned
    source_id = Column(UUID(as_uuid=True))  # Reference to lesson/quiz/badge
    description = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)


class LessonBookmark(Base):
    """User bookmarks for lessons"""
    __tablename__ = "lesson_bookmarks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Unique constraint
    __table_args__ = (
        UniqueConstraint('user_id', 'lesson_id', name='unique_user_lesson_bookmark'),
    )


class LessonNote(Base):
    """User notes for lessons"""
    __tablename__ = "lesson_notes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    timestamp_seconds = Column(Integer)  # For video lessons - note at specific time
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DiscussionPost(Base):
    """Discussion forum posts for lessons"""
    __tablename__ = "discussion_posts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    parent_id = Column(UUID(as_uuid=True), ForeignKey("discussion_posts.id", ondelete="CASCADE"))  # For replies
    content = Column(Text, nullable=False)
    is_pinned = Column(Boolean, default=False)
    is_answered = Column(Boolean, default=False)  # For Q&A style
    upvotes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User")
    replies = relationship("DiscussionPost", backref=backref("parent", remote_side=[id]))


class Flashcard(Base):
    """Flashcards for spaced repetition learning"""
    __tablename__ = "flashcards"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"))
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    front = Column(Text, nullable=False)  # Question/term
    back = Column(Text, nullable=False)   # Answer/definition
    is_public = Column(Boolean, default=True)  # Shared with all students
    created_at = Column(DateTime, default=datetime.utcnow)


class UserFlashcardProgress(Base):
    """Track user's flashcard learning progress"""
    __tablename__ = "user_flashcard_progress"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    flashcard_id = Column(UUID(as_uuid=True), ForeignKey("flashcards.id", ondelete="CASCADE"), nullable=False)
    ease_factor = Column(Numeric(3, 2), default=2.5)  # Spaced repetition algorithm
    interval_days = Column(Integer, default=1)
    next_review = Column(DateTime)
    review_count = Column(Integer, default=0)
    last_reviewed = Column(DateTime)


class DailyChallenge(Base):
    """Daily learning challenges"""
    __tablename__ = "daily_challenges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    date = Column(Date, nullable=False, unique=True)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    challenge_type = Column(String(50))  # quiz, lesson, flashcard, discussion
    target_value = Column(Integer, default=1)  # How many to complete
    xp_reward = Column(Integer, default=50)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow)


class UserDailyChallenge(Base):
    """Track user completion of daily challenges"""
    __tablename__ = "user_daily_challenges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    challenge_id = Column(UUID(as_uuid=True), ForeignKey("daily_challenges.id", ondelete="CASCADE"), nullable=False)
    progress = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    completed_at = Column(DateTime)


class UserPreferences(Base):
    """User preferences for UI and learning"""
    __tablename__ = "user_preferences"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    dark_mode = Column(Boolean, default=False)
    video_playback_speed = Column(Numeric(2, 1), default=1.0)
    email_notifications = Column(Boolean, default=True)
    push_notifications = Column(Boolean, default=True)
    weekly_report = Column(Boolean, default=True)
    language = Column(String(10), default="en")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================
# PRACTICAL EXERCISE MODELS
# ============================================

class PracticalExercise(Base):
    """Practical exercises that students download, complete, and upload"""
    __tablename__ = "practical_exercises"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    module_id = Column(UUID(as_uuid=True), ForeignKey("modules.id", ondelete="SET NULL"))
    lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"))
    title = Column(String(255), nullable=False)
    description = Column(Text)
    instructions = Column(Text, nullable=False)  # Detailed instructions for the exercise
    exercise_file_url = Column(String(500))  # File to download (template, starter files, etc.)
    exercise_file_name = Column(String(255))
    max_score = Column(Integer, default=100)
    weight_percentage = Column(Integer, default=10)  # Weight in CA calculation (e.g., 10%)
    due_date = Column(DateTime)
    is_required = Column(Boolean, default=True)  # Required for course completion
    allow_late_submission = Column(Boolean, default=False)
    late_penalty_percentage = Column(Integer, default=10)  # Penalty per day late
    order_index = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)

    # Unlock settings
    unlock_type = Column(String(20), default='manual')  # manual, scheduled, prerequisite, always_unlocked
    is_manually_unlocked = Column(Boolean, default=False)  # For manual unlock type
    unlock_date = Column(DateTime)  # For scheduled unlock type
    prerequisite_lesson_id = Column(UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"))
    prerequisite_module_id = Column(UUID(as_uuid=True), ForeignKey("modules.id", ondelete="SET NULL"))

    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    course = relationship("Course", backref="practical_exercises")
    module = relationship("Module", foreign_keys=[module_id], backref="practical_exercises")
    lesson = relationship("Lesson", foreign_keys=[lesson_id], backref="practical_exercises")
    prerequisite_lesson = relationship("Lesson", foreign_keys=[prerequisite_lesson_id])
    prerequisite_module = relationship("Module", foreign_keys=[prerequisite_module_id])
    submissions = relationship("PracticalSubmission", back_populates="exercise", cascade="all, delete-orphan")


class PracticalSubmission(Base):
    """Student submissions for practical exercises"""
    __tablename__ = "practical_submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id = Column(UUID(as_uuid=True), ForeignKey("practical_exercises.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False)

    # Submission details
    submission_file_url = Column(String(500))  # Uploaded file
    submission_file_name = Column(String(255))
    submission_notes = Column(Text)  # Student's notes about their submission
    submitted_at = Column(DateTime, default=datetime.utcnow)
    is_late = Column(Boolean, default=False)

    # Grading
    score = Column(Integer)  # 0 to max_score
    feedback = Column(Text)  # Lecturer's feedback
    graded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    graded_at = Column(DateTime)
    status = Column(String(20), default="submitted")  # submitted, grading, graded, returned

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    exercise = relationship("PracticalExercise", back_populates="submissions")
    user = relationship("User", foreign_keys=[user_id], backref="practical_submissions")
    grader = relationship("User", foreign_keys=[graded_by])
    enrollment = relationship("Enrollment", backref="practical_submissions")

    __table_args__ = (
        UniqueConstraint('exercise_id', 'user_id', name='unique_exercise_submission'),
    )


# ============================================
# COURSE ASSESSMENT CONFIGURATION
# ============================================

class CourseAssessmentConfig(Base):
    """Configuration for course assessment requirements"""
    __tablename__ = "course_assessment_config"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, unique=True)

    # Quiz requirements
    quiz_weight_percentage = Column(Integer, default=30)  # Weight in final grade
    require_all_quizzes_passed = Column(Boolean, default=True)
    quiz_passing_score = Column(Integer, default=50)  # Minimum score to pass

    # Module test requirements
    module_test_required = Column(Boolean, default=False)  # Make module tests mandatory
    module_test_weight_percentage = Column(Integer, default=20)

    # Practical exercise requirements
    practical_weight_percentage = Column(Integer, default=20)
    require_all_practicals = Column(Boolean, default=True)

    # Final exam requirements
    final_exam_required = Column(Boolean, default=True)
    final_exam_weight_percentage = Column(Integer, default=30)
    final_exam_passing_score = Column(Integer, default=50)

    # Attendance requirements
    attendance_required = Column(Boolean, default=False)
    minimum_attendance_percentage = Column(Integer, default=75)
    show_attendance_to_students = Column(Boolean, default=True)

    # Overall passing
    overall_passing_score = Column(Integer, default=50)  # Final grade needed to pass

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    course = relationship("Course", backref="assessment_config", uselist=False)


class StudentCAScore(Base):
    """Track student's Continuous Assessment scores"""
    __tablename__ = "student_ca_scores"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    enrollment_id = Column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False, unique=True)

    # Individual component scores (percentages)
    quiz_average_score = Column(Numeric(5, 2), default=0)
    quiz_total_weight = Column(Numeric(5, 2), default=0)  # Weighted score

    practical_average_score = Column(Numeric(5, 2), default=0)
    practical_total_weight = Column(Numeric(5, 2), default=0)

    module_test_average_score = Column(Numeric(5, 2), default=0)
    module_test_total_weight = Column(Numeric(5, 2), default=0)

    final_exam_score = Column(Numeric(5, 2))
    final_exam_weight = Column(Numeric(5, 2), default=0)

    # Attendance
    attendance_percentage = Column(Numeric(5, 2), default=0)
    attendance_met = Column(Boolean, default=True)

    # Overall CA (before final exam)
    ca_score = Column(Numeric(5, 2), default=0)  # Sum of quiz + practical + module test weights

    # Final grade (CA + final exam)
    final_grade = Column(Numeric(5, 2))
    grade_letter = Column(String(2))  # A, B, C, D, F
    passed = Column(Boolean)

    # Completion tracking
    all_quizzes_passed = Column(Boolean, default=False)
    all_practicals_completed = Column(Boolean, default=False)
    module_tests_passed = Column(Boolean, default=False)
    final_exam_passed = Column(Boolean)

    last_calculated = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    enrollment = relationship("Enrollment", backref="ca_score", uselist=False)
