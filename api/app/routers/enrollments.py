from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from ..database import get_db
from ..models import Enrollment, StudentProgress, Lesson, Module, Course, User, Certificate, Quiz, QuizAttempt, LessonMaterial, UserGamification
from ..schemas.course import EnrollmentResponse, ProgressResponse
from ..schemas.system import CertificateResponse
from ..middleware.auth import get_current_active_user, require_roles
from ..services.certificate_service import certificate_service
from .gamification import award_xp, get_or_create_gamification, check_and_award_badges

router = APIRouter(prefix="/api/v1/enrollments", tags=["Enrollments"])


@router.get("/", response_model=List[EnrollmentResponse])
async def get_user_enrollments(
    status: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    query = db.query(Enrollment).options(
        joinedload(Enrollment.course),
        joinedload(Enrollment.user)
    ).filter(Enrollment.user_id == current_user.id)

    if status:
        query = query.filter(Enrollment.status == status)

    enrollments = query.order_by(Enrollment.enrolled_at.desc()).all()
    return [EnrollmentResponse.model_validate(e) for e in enrollments]


@router.get("/all", response_model=List[EnrollmentResponse])
async def list_all_enrollments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    course_id: Optional[UUID] = None,
    status: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    query = db.query(Enrollment).options(
        joinedload(Enrollment.course),
        joinedload(Enrollment.user)
    )

    if course_id:
        query = query.filter(Enrollment.course_id == course_id)

    if status:
        query = query.filter(Enrollment.status == status)

    enrollments = query.order_by(Enrollment.enrolled_at.desc()).offset(skip).limit(limit).all()
    return [EnrollmentResponse.model_validate(e) for e in enrollments]


@router.get("/course/{course_id}", response_model=EnrollmentResponse)
async def get_enrollment_by_course(
    course_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get the current user's enrollment for a specific course."""
    enrollment = db.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not enrolled in this course"
        )

    return EnrollmentResponse.model_validate(enrollment)


@router.get("/{enrollment_id}", response_model=EnrollmentResponse)
async def get_enrollment(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    # Check if user owns this enrollment or is admin
    user_roles = [role.name for role in current_user.roles]
    if enrollment.user_id != current_user.id and not any(r in user_roles for r in ["superuser", "admin", "lecturer"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this enrollment"
        )

    return EnrollmentResponse.model_validate(enrollment)


@router.get("/{enrollment_id}/progress", response_model=List[ProgressResponse])
async def get_enrollment_progress(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    # Check authorization
    user_roles = [role.name for role in current_user.roles]
    if enrollment.user_id != current_user.id and not any(r in user_roles for r in ["superuser", "admin", "lecturer"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized"
        )

    progress = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id
    ).all()

    return [ProgressResponse.model_validate(p) for p in progress]


@router.get("/{enrollment_id}/lessons/{lesson_id}")
async def get_lesson_details(
    enrollment_id: UUID,
    lesson_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get lesson details for an enrolled student."""
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    # Check authorization - user owns enrollment or is admin/lecturer
    user_roles = [role.name for role in current_user.roles]
    is_staff = any(role in ["superuser", "admin", "lecturer"] for role in user_roles)
    if enrollment.user_id != current_user.id and not is_staff:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Get progress for this lesson
    progress = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id,
        StudentProgress.lesson_id == lesson_id
    ).first()

    # Get all lessons in the course to find prev/next
    course_lessons = db.query(Lesson).join(Module).filter(
        Module.course_id == enrollment.course_id
    ).order_by(Module.order_index, Lesson.order_index).all()

    # Find current lesson index
    current_idx = None
    for idx, l in enumerate(course_lessons):
        if l.id == lesson_id:
            current_idx = idx
            break

    prev_lesson = None
    next_lesson = None
    if current_idx is not None:
        if current_idx > 0:
            prev_lesson = {
                "id": str(course_lessons[current_idx - 1].id),
                "title": course_lessons[current_idx - 1].title
            }
        if current_idx < len(course_lessons) - 1:
            next_lesson = {
                "id": str(course_lessons[current_idx + 1].id),
                "title": course_lessons[current_idx + 1].title
            }

    # Get quiz for this lesson
    quiz = db.query(Quiz).filter(Quiz.lesson_id == lesson_id, Quiz.is_active == True).first()
    quiz_info = None
    quiz_status = None

    if quiz:
        # Get quiz attempts for this user and quiz
        quiz_attempts = db.query(QuizAttempt).filter(
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.enrollment_id == enrollment_id,
            QuizAttempt.completed_at.isnot(None)
        ).order_by(QuizAttempt.completed_at.desc()).all()

        attempts_used = len(quiz_attempts)
        attempts_remaining = max(0, quiz.max_attempts - attempts_used)
        has_passed = any(attempt.passed for attempt in quiz_attempts)
        latest_attempt = quiz_attempts[0] if quiz_attempts else None
        needs_lesson_retake = False

        # Check if student failed the quiz and needs to retake the lesson
        if latest_attempt and not latest_attempt.passed and not has_passed:
            # Check if lesson was re-completed after the failed quiz
            if progress and progress.completed_at:
                if latest_attempt.completed_at and progress.completed_at < latest_attempt.completed_at:
                    needs_lesson_retake = True
            else:
                needs_lesson_retake = True

        quiz_info = {
            "id": str(quiz.id),
            "title": quiz.title,
            "description": quiz.description,
            "time_limit_minutes": quiz.time_limit_minutes,
            "passing_score": quiz.passing_score,
            "max_attempts": quiz.max_attempts
        }

        quiz_status = {
            "attempts_used": attempts_used,
            "attempts_remaining": attempts_remaining,
            "has_passed": has_passed,
            "needs_lesson_retake": needs_lesson_retake,
            "latest_score": float(latest_attempt.percentage) if latest_attempt and latest_attempt.percentage else None,
            "can_take_quiz": (progress.is_completed if progress else False) and not needs_lesson_retake and (has_passed == False) and attempts_remaining > 0,
            "can_proceed_to_next": has_passed or quiz is None
        }

    # Get downloadable materials for this lesson
    materials = db.query(LessonMaterial).filter(
        LessonMaterial.lesson_id == lesson_id
    ).order_by(LessonMaterial.order_index).all()

    materials_list = [{
        "id": str(m.id),
        "title": m.title,
        "description": m.description,
        "file_type": m.file_type,
        "file_url": m.file_url,
        "file_size_bytes": m.file_size_bytes,
        "is_required": m.is_required
    } for m in materials]

    return {
        "id": str(lesson.id),
        "module_id": str(lesson.module_id),
        "title": lesson.title,
        "description": lesson.description,
        "content_type": lesson.content_type,
        "content_url": lesson.content_url,
        "content": lesson.content_text,
        "video_url": lesson.content_url if lesson.content_type == "video" else None,
        "duration_minutes": lesson.duration_minutes,
        "order_index": lesson.order_index,
        "is_completed": progress.is_completed if progress else False,
        "prev_lesson": prev_lesson,
        "next_lesson": next_lesson,
        "quiz": quiz_info,
        "quiz_status": quiz_status,
        "materials": materials_list,
        "can_proceed_to_next": quiz_status["can_proceed_to_next"] if quiz_status else True
    }


@router.post("/{enrollment_id}/lessons/{lesson_id}/complete")
async def mark_lesson_complete(
    enrollment_id: UUID,
    lesson_id: UUID,
    time_spent_seconds: int = 0,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(Enrollment).filter(
        Enrollment.id == enrollment_id,
        Enrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Check if lesson has a quiz that must be passed first
    lesson_quiz = db.query(Quiz).filter(
        Quiz.lesson_id == lesson_id,
        Quiz.quiz_type == "lesson_quiz",
        Quiz.is_active == True
    ).first()

    if lesson_quiz:
        # Check if user passed the quiz
        passed_attempt = db.query(QuizAttempt).filter(
            QuizAttempt.quiz_id == lesson_quiz.id,
            QuizAttempt.enrollment_id == enrollment_id,
            QuizAttempt.passed == True
        ).first()

        if not passed_attempt:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"You must pass the quiz '{lesson_quiz.title}' to complete this lesson"
            )

    # Check or create progress
    progress = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id,
        StudentProgress.lesson_id == lesson_id
    ).first()

    was_already_completed = progress.is_completed if progress else False

    if progress:
        progress.is_completed = True
        progress.completed_at = datetime.utcnow()
        progress.time_spent_seconds += time_spent_seconds
        progress.last_accessed = datetime.utcnow()
    else:
        progress = StudentProgress(
            enrollment_id=enrollment_id,
            lesson_id=lesson_id,
            is_completed=True,
            completed_at=datetime.utcnow(),
            time_spent_seconds=time_spent_seconds,
            last_accessed=datetime.utcnow()
        )
        db.add(progress)

    # Update enrollment progress percentage
    course = db.query(Course).filter(Course.id == enrollment.course_id).first()
    total_lessons = db.query(Lesson).join(Module).filter(
        Module.course_id == course.id
    ).count()

    completed_lessons = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id,
        StudentProgress.is_completed == True
    ).count()

    course_just_completed = False
    if total_lessons > 0:
        enrollment.progress_percentage = int((completed_lessons / total_lessons) * 100)

        # Check if course is completed
        if enrollment.progress_percentage >= 100 and enrollment.status != "completed":
            enrollment.status = "completed"
            enrollment.completed_at = datetime.utcnow()
            course_just_completed = True

    db.commit()

    # Award XP for lesson completion (only if not previously completed)
    xp_earned = 0
    if not was_already_completed:
        try:
            # Award 25 XP for lesson completion
            award_xp(current_user.id, 25, 'lesson_complete', lesson_id, f"Completed lesson: {lesson.title}", db)
            xp_earned = 25

            # Update gamification stats
            gamification = get_or_create_gamification(current_user.id, db)
            gamification.lessons_completed += 1
            gamification.total_time_spent_minutes += (time_spent_seconds // 60)

            # Award course completion XP
            if course_just_completed:
                award_xp(current_user.id, 200, 'course_complete', enrollment.course_id, f"Completed course: {course.title}", db)
                gamification.courses_completed += 1
                xp_earned += 200

            db.commit()
            check_and_award_badges(current_user.id, db)
        except Exception as e:
            # Don't fail the request if gamification fails
            pass

    return {
        "message": "Lesson marked as complete",
        "progress_percentage": enrollment.progress_percentage,
        "xp_earned": xp_earned
    }


@router.post("/{enrollment_id}/lessons/{lesson_id}/access")
async def record_lesson_access(
    enrollment_id: UUID,
    lesson_id: UUID,
    time_spent_seconds: int = 0,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(Enrollment).filter(
        Enrollment.id == enrollment_id,
        Enrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    progress = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id,
        StudentProgress.lesson_id == lesson_id
    ).first()

    if progress:
        progress.time_spent_seconds += time_spent_seconds
        progress.last_accessed = datetime.utcnow()
    else:
        progress = StudentProgress(
            enrollment_id=enrollment_id,
            lesson_id=lesson_id,
            time_spent_seconds=time_spent_seconds,
            last_accessed=datetime.utcnow()
        )
        db.add(progress)

    db.commit()

    return {"message": "Access recorded"}


@router.get("/{enrollment_id}/learning-path")
async def get_learning_path(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get the student's learning path with progress, quiz requirements, and next steps.
    """
    enrollment = db.query(Enrollment).options(
        joinedload(Enrollment.course)
    ).filter(
        Enrollment.id == enrollment_id,
        Enrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Get all modules and lessons
    modules = db.query(Module).filter(
        Module.course_id == enrollment.course_id
    ).order_by(Module.order_index).all()

    # Get student progress
    progress_records = db.query(StudentProgress).filter(
        StudentProgress.enrollment_id == enrollment_id
    ).all()
    progress_map = {str(p.lesson_id): p for p in progress_records}

    # Get quiz attempts
    quiz_attempts = db.query(QuizAttempt).filter(
        QuizAttempt.enrollment_id == enrollment_id
    ).all()
    quiz_passed_map = {}
    for attempt in quiz_attempts:
        quiz_id = str(attempt.quiz_id)
        if attempt.passed and (quiz_id not in quiz_passed_map or not quiz_passed_map[quiz_id]):
            quiz_passed_map[quiz_id] = True

    learning_path = []
    current_lesson = None
    next_lesson = None
    all_lessons_completed = True

    for module in modules:
        lessons = db.query(Lesson).filter(
            Lesson.module_id == module.id
        ).order_by(Lesson.order_index).all()

        module_data = {
            "id": str(module.id),
            "title": module.title,
            "order_index": module.order_index,
            "is_locked": module.is_locked,
            "require_module_test": module.require_module_test,
            "lessons": [],
            "module_test": None
        }

        # Get module test if exists
        module_test = db.query(Quiz).filter(
            Quiz.module_id == module.id,
            Quiz.quiz_type == "module_test",
            Quiz.is_active == True
        ).first()

        if module_test:
            module_data["module_test"] = {
                "id": str(module_test.id),
                "title": module_test.title,
                "passed": quiz_passed_map.get(str(module_test.id), False),
                "required": module.require_module_test
            }

        for lesson in lessons:
            lesson_id = str(lesson.id)
            progress = progress_map.get(lesson_id)
            is_completed = progress.is_completed if progress else False

            # Get lesson quiz
            lesson_quiz = db.query(Quiz).filter(
                Quiz.lesson_id == lesson.id,
                Quiz.quiz_type == "lesson_quiz",
                Quiz.is_active == True
            ).first()

            quiz_info = None
            quiz_passed = False
            if lesson_quiz:
                quiz_passed = quiz_passed_map.get(str(lesson_quiz.id), False)
                quiz_info = {
                    "id": str(lesson_quiz.id),
                    "title": lesson_quiz.title,
                    "passed": quiz_passed,
                    "max_attempts": lesson_quiz.max_attempts,
                    "passing_score": lesson_quiz.passing_score
                }

            # Determine if lesson can be completed
            can_complete = is_completed or (not lesson_quiz) or quiz_passed

            lesson_data = {
                "id": lesson_id,
                "title": lesson.title,
                "order_index": lesson.order_index,
                "is_completed": is_completed,
                "can_complete": can_complete,
                "quiz": quiz_info,
                "is_current": False,
                "is_next": False
            }

            if not is_completed:
                all_lessons_completed = False
                if current_lesson is None:
                    current_lesson = lesson_data
                    lesson_data["is_current"] = True
                elif next_lesson is None:
                    next_lesson = lesson_data
                    lesson_data["is_next"] = True

            module_data["lessons"].append(lesson_data)

        learning_path.append(module_data)

    # Get final exam info
    final_exam = db.query(Quiz).filter(
        Quiz.course_id == enrollment.course_id,
        Quiz.quiz_type == "final_exam",
        Quiz.is_active == True
    ).first()

    final_exam_info = None
    if final_exam:
        final_exam_info = {
            "id": str(final_exam.id),
            "title": final_exam.title,
            "passed": quiz_passed_map.get(str(final_exam.id), False),
            "can_take": all_lessons_completed,
            "passing_score": final_exam.passing_score
        }

    # Get CA score summary
    from .ca_score import get_or_create_ca_score, calculate_student_ca
    try:
        ca_score = calculate_student_ca(enrollment_id, db)
        ca_summary = {
            "ca_score": float(ca_score.ca_score),
            "final_grade": float(ca_score.final_grade) if ca_score.final_grade else None,
            "grade_letter": ca_score.grade_letter,
            "passed": ca_score.passed
        }
    except:
        ca_summary = None

    return {
        "enrollment_id": str(enrollment.id),
        "course_id": str(enrollment.course_id),
        "course_title": enrollment.course.title,
        "progress_percentage": enrollment.progress_percentage,
        "status": enrollment.status,
        "modules": learning_path,
        "current_lesson": current_lesson,
        "next_lesson": next_lesson,
        "final_exam": final_exam_info,
        "ca_summary": ca_summary,
        "all_lessons_completed": all_lessons_completed,
        "ready_for_final_exam": all_lessons_completed and final_exam_info and not final_exam_info["passed"]
    }


@router.get("/{enrollment_id}/certificate", response_model=CertificateResponse)
async def get_certificate(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    # Check authorization
    user_roles = [role.name for role in current_user.roles]
    if enrollment.user_id != current_user.id and not any(r in user_roles for r in ["superuser", "admin"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized"
        )

    if enrollment.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Course not completed yet"
        )

    # Check if certificate exists or create one
    certificate = db.query(Certificate).filter(
        Certificate.enrollment_id == enrollment_id
    ).first()

    if not certificate:
        certificate = certificate_service.create_certificate(db, enrollment_id)

    return CertificateResponse.model_validate(certificate)


@router.put("/{enrollment_id}/status")
async def update_enrollment_status(
    enrollment_id: UUID,
    new_status: str,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    valid_statuses = ["active", "completed", "suspended", "cancelled"]
    if new_status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {valid_statuses}"
        )

    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found"
        )

    enrollment.status = new_status
    if new_status == "completed":
        enrollment.completed_at = datetime.utcnow()

    db.commit()

    return {"message": f"Enrollment status updated to {new_status}"}
