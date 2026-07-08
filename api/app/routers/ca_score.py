from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal

from ..database import get_db
from ..models import User, Enrollment, Course, Quiz, QuizAttempt, Module
from ..models.course import PracticalExercise, PracticalSubmission, StudentCAScore, CourseAssessmentConfig
from ..models.system import Attendance, Certificate, Notification, SystemSetting
from ..middleware.auth import get_current_active_user, require_roles
from ..services.certificate_service import certificate_service
from pydantic import BaseModel


router = APIRouter(prefix="/api/v1/ca-scores", tags=["CA Scores"])


# ============================================
# SCHEMAS
# ============================================

class CAScoreResponse(BaseModel):
    enrollment_id: UUID
    course_id: UUID
    course_title: str

    # Component scores
    quiz_average_score: float
    quiz_weight: float
    quiz_weighted_score: float

    practical_average_score: float
    practical_weight: float
    practical_weighted_score: float

    module_test_average_score: float
    module_test_weight: float
    module_test_weighted_score: float

    final_exam_score: Optional[float]
    final_exam_weight: float
    final_exam_weighted_score: float

    # Attendance
    attendance_percentage: float
    attendance_met: bool

    # Totals
    ca_score: float  # Before final exam
    final_grade: Optional[float]  # After final exam
    grade_letter: Optional[str]
    passed: Optional[bool]

    # Completion status
    all_quizzes_passed: bool
    all_practicals_completed: bool
    module_tests_passed: bool
    final_exam_passed: Optional[bool]

    last_calculated: datetime


class AssessmentConfigResponse(BaseModel):
    course_id: UUID
    quiz_weight_percentage: int
    require_all_quizzes_passed: bool
    quiz_passing_score: int
    module_test_required: bool
    module_test_weight_percentage: int
    practical_weight_percentage: int
    require_all_practicals: bool
    final_exam_required: bool
    final_exam_weight_percentage: int
    final_exam_passing_score: int
    attendance_required: bool
    minimum_attendance_percentage: int
    show_attendance_to_students: bool
    overall_passing_score: int

    class Config:
        from_attributes = True


class AssessmentConfigUpdate(BaseModel):
    quiz_weight_percentage: Optional[int] = None
    require_all_quizzes_passed: Optional[bool] = None
    quiz_passing_score: Optional[int] = None
    module_test_required: Optional[bool] = None
    module_test_weight_percentage: Optional[int] = None
    practical_weight_percentage: Optional[int] = None
    require_all_practicals: Optional[bool] = None
    final_exam_required: Optional[bool] = None
    final_exam_weight_percentage: Optional[int] = None
    final_exam_passing_score: Optional[int] = None
    attendance_required: Optional[bool] = None
    minimum_attendance_percentage: Optional[int] = None
    show_attendance_to_students: Optional[bool] = None
    overall_passing_score: Optional[int] = None


# ============================================
# HELPER FUNCTIONS
# ============================================

def get_grade_letter(percentage: float) -> str:
    """Convert percentage to grade letter."""
    if percentage >= 80:
        return "A"
    elif percentage >= 70:
        return "B"
    elif percentage >= 60:
        return "C"
    elif percentage >= 50:
        return "D"
    else:
        return "F"


def get_or_create_assessment_config(course_id: UUID, db: Session) -> CourseAssessmentConfig:
    """Get or create assessment configuration for a course."""
    config = db.query(CourseAssessmentConfig).filter(
        CourseAssessmentConfig.course_id == course_id
    ).first()

    if not config:
        config = CourseAssessmentConfig(course_id=course_id)
        db.add(config)
        db.commit()
        db.refresh(config)

    return config


def get_or_create_ca_score(enrollment_id: UUID, db: Session) -> StudentCAScore:
    """Get or create CA score record for an enrollment."""
    ca_score = db.query(StudentCAScore).filter(
        StudentCAScore.enrollment_id == enrollment_id
    ).first()

    if not ca_score:
        ca_score = StudentCAScore(enrollment_id=enrollment_id)
        db.add(ca_score)
        db.commit()
        db.refresh(ca_score)

    return ca_score


def calculate_student_ca(enrollment_id: UUID, db: Session) -> StudentCAScore:
    """Calculate and update a student's CA score."""
    enrollment = db.query(Enrollment).options(
        joinedload(Enrollment.course)
    ).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise ValueError(f"Enrollment {enrollment_id} not found")

    config = get_or_create_assessment_config(enrollment.course_id, db)
    ca_score = get_or_create_ca_score(enrollment_id, db)

    # ========================================
    # Calculate Quiz Scores (lesson quizzes)
    # ========================================
    quiz_attempts = db.query(QuizAttempt).join(Quiz).filter(
        QuizAttempt.enrollment_id == enrollment_id,
        QuizAttempt.completed_at != None,
        Quiz.quiz_type.in_(["lesson", "lesson_quiz"])
    ).all()

    total_quizzes = db.query(Quiz).filter(
        Quiz.course_id == enrollment.course_id,
        Quiz.quiz_type.in_(["lesson", "lesson_quiz"]),
        Quiz.is_active == True
    ).count()

    if quiz_attempts:
        # Get best attempt per quiz
        best_scores = {}
        for attempt in quiz_attempts:
            quiz_id = str(attempt.quiz_id)
            if quiz_id not in best_scores or (attempt.percentage and attempt.percentage > best_scores[quiz_id]):
                best_scores[quiz_id] = float(attempt.percentage) if attempt.percentage else 0

        quiz_avg = sum(best_scores.values()) / len(best_scores) if best_scores else 0
        all_passed = all(score >= config.quiz_passing_score for score in best_scores.values())
    else:
        quiz_avg = 0
        all_passed = False if total_quizzes > 0 else True

    ca_score.quiz_average_score = Decimal(str(quiz_avg))
    ca_score.quiz_total_weight = Decimal(str(quiz_avg * config.quiz_weight_percentage / 100))
    ca_score.all_quizzes_passed = all_passed

    # ========================================
    # Calculate Practical Exercise Scores
    # ========================================
    practical_submissions = db.query(PracticalSubmission).join(PracticalExercise).filter(
        PracticalSubmission.enrollment_id == enrollment_id,
        PracticalSubmission.status == "graded",
        PracticalExercise.course_id == enrollment.course_id
    ).all()

    total_practicals = db.query(PracticalExercise).filter(
        PracticalExercise.course_id == enrollment.course_id,
        PracticalExercise.is_required == True,
        PracticalExercise.is_active == True
    ).count()

    if practical_submissions:
        practical_scores = []
        for sub in practical_submissions:
            if sub.score is not None and sub.exercise.max_score > 0:
                practical_scores.append((sub.score / sub.exercise.max_score) * 100)

        practical_avg = sum(practical_scores) / len(practical_scores) if practical_scores else 0
        all_practicals = len(practical_submissions) >= total_practicals
    else:
        practical_avg = 0
        all_practicals = False if total_practicals > 0 else True

    ca_score.practical_average_score = Decimal(str(practical_avg))
    ca_score.practical_total_weight = Decimal(str(practical_avg * config.practical_weight_percentage / 100))
    ca_score.all_practicals_completed = all_practicals

    # ========================================
    # Calculate Module Test Scores
    # ========================================
    module_attempts = db.query(QuizAttempt).join(Quiz).filter(
        QuizAttempt.enrollment_id == enrollment_id,
        QuizAttempt.completed_at != None,
        Quiz.quiz_type.in_(["module", "module_test"])
    ).all()

    total_module_tests = db.query(Quiz).filter(
        Quiz.course_id == enrollment.course_id,
        Quiz.quiz_type.in_(["module", "module_test"]),
        Quiz.is_active == True
    ).count()

    if module_attempts:
        best_module_scores = {}
        for attempt in module_attempts:
            quiz_id = str(attempt.quiz_id)
            if quiz_id not in best_module_scores or (attempt.percentage and attempt.percentage > best_module_scores[quiz_id]):
                best_module_scores[quiz_id] = float(attempt.percentage) if attempt.percentage else 0

        module_avg = sum(best_module_scores.values()) / len(best_module_scores) if best_module_scores else 0
        module_passed = all(score >= config.quiz_passing_score for score in best_module_scores.values())
    else:
        module_avg = 0
        module_passed = False if total_module_tests > 0 and config.module_test_required else True

    ca_score.module_test_average_score = Decimal(str(module_avg))
    ca_score.module_test_total_weight = Decimal(str(module_avg * config.module_test_weight_percentage / 100))
    ca_score.module_tests_passed = module_passed

    # ========================================
    # Calculate Final Exam Score
    # ========================================
    final_exam_attempt = db.query(QuizAttempt).join(Quiz).filter(
        QuizAttempt.enrollment_id == enrollment_id,
        QuizAttempt.completed_at != None,
        Quiz.quiz_type == "final_exam"
    ).order_by(QuizAttempt.percentage.desc()).first()

    if final_exam_attempt and final_exam_attempt.percentage:
        final_score = float(final_exam_attempt.percentage)
        ca_score.final_exam_score = Decimal(str(final_score))
        ca_score.final_exam_weight = Decimal(str(final_score * config.final_exam_weight_percentage / 100))
        ca_score.final_exam_passed = final_score >= config.final_exam_passing_score
    else:
        ca_score.final_exam_score = None
        ca_score.final_exam_weight = Decimal("0")
        ca_score.final_exam_passed = None

    # ========================================
    # Calculate Attendance
    # ========================================
    attendance_records = db.query(Attendance).filter(
        Attendance.course_id == enrollment.course_id,
        Attendance.user_id == enrollment.user_id
    ).all()

    if attendance_records:
        present_count = sum(1 for a in attendance_records if a.status in ["present", "late"])
        attendance_pct = (present_count / len(attendance_records)) * 100 if attendance_records else 100
    else:
        attendance_pct = 100  # No attendance records = 100%

    ca_score.attendance_percentage = Decimal(str(attendance_pct))
    ca_score.attendance_met = attendance_pct >= config.minimum_attendance_percentage if config.attendance_required else True

    # ========================================
    # Calculate Total CA Score (before final)
    # ========================================
    ca_total = (
        float(ca_score.quiz_total_weight) +
        float(ca_score.practical_total_weight) +
        float(ca_score.module_test_total_weight)
    )
    ca_score.ca_score = Decimal(str(ca_total))

    # ========================================
    # Calculate Final Grade (with final exam)
    # ========================================
    if ca_score.final_exam_score is not None:
        final_grade = ca_total + float(ca_score.final_exam_weight)
        ca_score.final_grade = Decimal(str(final_grade))
        ca_score.grade_letter = get_grade_letter(final_grade)

        # Check if passed
        passed = (
            final_grade >= config.overall_passing_score and
            (not config.require_all_quizzes_passed or ca_score.all_quizzes_passed) and
            (not config.require_all_practicals or ca_score.all_practicals_completed) and
            (not config.module_test_required or ca_score.module_tests_passed) and
            (not config.final_exam_required or ca_score.final_exam_passed) and
            ca_score.attendance_met
        )
        ca_score.passed = passed
    elif not config.final_exam_required:
        # No final exam required - use CA score as final grade
        ca_score.final_grade = Decimal(str(ca_total))
        ca_score.grade_letter = get_grade_letter(ca_total)

        passed = (
            ca_total >= config.overall_passing_score and
            (not config.require_all_quizzes_passed or ca_score.all_quizzes_passed) and
            (not config.require_all_practicals or ca_score.all_practicals_completed) and
            (not config.module_test_required or ca_score.module_tests_passed) and
            ca_score.attendance_met
        )
        ca_score.passed = passed
    else:
        ca_score.final_grade = None
        ca_score.grade_letter = None
        ca_score.passed = None

    ca_score.last_calculated = datetime.utcnow()
    ca_score.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(ca_score)

    return ca_score


def check_and_complete_course(enrollment_id: UUID, db: Session) -> bool:
    """
    Check if a student has completed all requirements and mark course as completed.
    Returns True if course was just completed, False otherwise.
    """
    enrollment = db.query(Enrollment).options(
        joinedload(Enrollment.course),
        joinedload(Enrollment.user)
    ).filter(Enrollment.id == enrollment_id).first()

    if not enrollment or enrollment.status == "completed":
        return False

    config = get_or_create_assessment_config(enrollment.course_id, db)
    ca_score = calculate_student_ca(enrollment_id, db)

    # Check if all requirements are met
    requirements_met = (
        ca_score.all_quizzes_passed and
        (not config.require_all_practicals or ca_score.all_practicals_completed) and
        (not config.module_test_required or ca_score.module_tests_passed) and
        (not config.final_exam_required or ca_score.final_exam_passed) and
        ca_score.attendance_met and
        ca_score.passed == True
    )

    if requirements_met:
        # Mark course as completed
        enrollment.status = "completed"
        enrollment.completed_at = datetime.utcnow()
        enrollment.progress_percentage = 100

        # Generate certificate
        try:
            certificate_service.create_certificate(
                db=db,
                enrollment_id=enrollment.id,
                final_grade=float(ca_score.final_grade) if ca_score.final_grade else None
            )
        except Exception as e:
            print(f"Error creating certificate: {e}")

        # Create notification
        notification = Notification(
            user_id=enrollment.user_id,
            title="Course Completed! 🎉",
            message=f"Congratulations! You have successfully completed {enrollment.course.title}. Your certificate is now available.",
            notification_type="course_complete",
            link=f"/certificates"
        )
        db.add(notification)

        db.commit()
        return True

    return False


# ============================================
# API ENDPOINTS
# ============================================

@router.get("/enrollment/{enrollment_id}", response_model=CAScoreResponse)
async def get_enrollment_ca_score(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get CA score for an enrollment."""
    enrollment = db.query(Enrollment).options(
        joinedload(Enrollment.course)
    ).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Students can only view their own CA
    is_staff = current_user.has_any_role(["superuser", "admin", "lecturer"])
    if not is_staff and enrollment.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Check if CA should be visible to students
    if not is_staff:
        setting = db.query(SystemSetting).filter(
            SystemSetting.setting_key == "show_ca_to_students"
        ).first()
        if setting and setting.setting_value.lower() == "false":
            raise HTTPException(status_code=403, detail="CA scores are not visible to students")

    config = get_or_create_assessment_config(enrollment.course_id, db)
    ca_score = calculate_student_ca(enrollment_id, db)

    return CAScoreResponse(
        enrollment_id=enrollment.id,
        course_id=enrollment.course_id,
        course_title=enrollment.course.title,
        quiz_average_score=float(ca_score.quiz_average_score),
        quiz_weight=config.quiz_weight_percentage,
        quiz_weighted_score=float(ca_score.quiz_total_weight),
        practical_average_score=float(ca_score.practical_average_score),
        practical_weight=config.practical_weight_percentage,
        practical_weighted_score=float(ca_score.practical_total_weight),
        module_test_average_score=float(ca_score.module_test_average_score),
        module_test_weight=config.module_test_weight_percentage,
        module_test_weighted_score=float(ca_score.module_test_total_weight),
        final_exam_score=float(ca_score.final_exam_score) if ca_score.final_exam_score else None,
        final_exam_weight=config.final_exam_weight_percentage,
        final_exam_weighted_score=float(ca_score.final_exam_weight),
        attendance_percentage=float(ca_score.attendance_percentage),
        attendance_met=ca_score.attendance_met,
        ca_score=float(ca_score.ca_score),
        final_grade=float(ca_score.final_grade) if ca_score.final_grade else None,
        grade_letter=ca_score.grade_letter,
        passed=ca_score.passed,
        all_quizzes_passed=ca_score.all_quizzes_passed,
        all_practicals_completed=ca_score.all_practicals_completed,
        module_tests_passed=ca_score.module_tests_passed,
        final_exam_passed=ca_score.final_exam_passed,
        last_calculated=ca_score.last_calculated
    )


@router.post("/enrollment/{enrollment_id}/recalculate")
async def recalculate_ca_score(
    enrollment_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Manually recalculate CA score for an enrollment."""
    ca_score = calculate_student_ca(enrollment_id, db)

    # Check for course completion
    completed = check_and_complete_course(enrollment_id, db)

    return {
        "message": "CA score recalculated",
        "ca_score": float(ca_score.ca_score),
        "final_grade": float(ca_score.final_grade) if ca_score.final_grade else None,
        "passed": ca_score.passed,
        "course_completed": completed
    }


@router.get("/course/{course_id}/config", response_model=AssessmentConfigResponse)
async def get_assessment_config(
    course_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get assessment configuration for a course."""
    config = get_or_create_assessment_config(course_id, db)
    return AssessmentConfigResponse.model_validate(config)


@router.put("/course/{course_id}/config", response_model=AssessmentConfigResponse)
async def update_assessment_config(
    course_id: UUID,
    updates: AssessmentConfigUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Update assessment configuration for a course."""
    config = get_or_create_assessment_config(course_id, db)

    update_data = updates.model_dump(exclude_unset=True)

    # Validate weights sum to 100
    weights = {
        "quiz_weight_percentage": config.quiz_weight_percentage,
        "practical_weight_percentage": config.practical_weight_percentage,
        "module_test_weight_percentage": config.module_test_weight_percentage,
        "final_exam_weight_percentage": config.final_exam_weight_percentage
    }
    weights.update({k: v for k, v in update_data.items() if k in weights})

    total_weight = sum(weights.values())
    if total_weight != 100:
        raise HTTPException(
            status_code=400,
            detail=f"Assessment weights must sum to 100% (currently {total_weight}%)"
        )

    for key, value in update_data.items():
        setattr(config, key, value)

    config.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(config)

    return AssessmentConfigResponse.model_validate(config)


@router.get("/course/{course_id}/students", response_model=List[CAScoreResponse])
async def get_course_ca_scores(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get CA scores for all students in a course."""
    enrollments = db.query(Enrollment).options(
        joinedload(Enrollment.course)
    ).filter(
        Enrollment.course_id == course_id,
        Enrollment.status.in_(["active", "completed"])
    ).all()

    config = get_or_create_assessment_config(course_id, db)
    results = []

    for enrollment in enrollments:
        ca_score = calculate_student_ca(enrollment.id, db)

        results.append(CAScoreResponse(
            enrollment_id=enrollment.id,
            course_id=enrollment.course_id,
            course_title=enrollment.course.title,
            quiz_average_score=float(ca_score.quiz_average_score),
            quiz_weight=config.quiz_weight_percentage,
            quiz_weighted_score=float(ca_score.quiz_total_weight),
            practical_average_score=float(ca_score.practical_average_score),
            practical_weight=config.practical_weight_percentage,
            practical_weighted_score=float(ca_score.practical_total_weight),
            module_test_average_score=float(ca_score.module_test_average_score),
            module_test_weight=config.module_test_weight_percentage,
            module_test_weighted_score=float(ca_score.module_test_total_weight),
            final_exam_score=float(ca_score.final_exam_score) if ca_score.final_exam_score else None,
            final_exam_weight=config.final_exam_weight_percentage,
            final_exam_weighted_score=float(ca_score.final_exam_weight),
            attendance_percentage=float(ca_score.attendance_percentage),
            attendance_met=ca_score.attendance_met,
            ca_score=float(ca_score.ca_score),
            final_grade=float(ca_score.final_grade) if ca_score.final_grade else None,
            grade_letter=ca_score.grade_letter,
            passed=ca_score.passed,
            all_quizzes_passed=ca_score.all_quizzes_passed,
            all_practicals_completed=ca_score.all_practicals_completed,
            module_tests_passed=ca_score.module_tests_passed,
            final_exam_passed=ca_score.final_exam_passed,
            last_calculated=ca_score.last_calculated
        ))

    return results


@router.post("/course/{course_id}/recalculate-all")
async def recalculate_all_ca_scores(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Recalculate CA scores for all students in a course."""
    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.status.in_(["active", "completed"])
    ).all()

    completed_count = 0
    for enrollment in enrollments:
        calculate_student_ca(enrollment.id, db)
        if check_and_complete_course(enrollment.id, db):
            completed_count += 1

    return {
        "message": f"Recalculated CA for {len(enrollments)} students",
        "newly_completed": completed_count
    }
