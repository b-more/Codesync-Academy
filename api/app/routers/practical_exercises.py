from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
import os
import shutil

from ..database import get_db
from ..models import User, Enrollment, Course, Module, Lesson
from ..models.course import PracticalExercise, PracticalSubmission, StudentCAScore, CourseAssessmentConfig, StudentProgress
from ..middleware.auth import get_current_active_user, require_roles
from pydantic import BaseModel


router = APIRouter(prefix="/api/v1/practical-exercises", tags=["Practical Exercises"])

UPLOAD_DIR = "/app/uploads/exercises"


# ============================================
# SCHEMAS
# ============================================

class UnlockSettings(BaseModel):
    unlock_type: str = 'manual'  # manual, scheduled, prerequisite, always_unlocked
    unlock_date: Optional[datetime] = None
    prerequisite_lesson_id: Optional[UUID] = None
    prerequisite_module_id: Optional[UUID] = None


class PracticalExerciseCreate(BaseModel):
    course_id: UUID
    module_id: Optional[UUID] = None
    lesson_id: Optional[UUID] = None
    title: str
    description: Optional[str] = None
    instructions: str
    max_score: int = 100
    weight_percentage: int = 10
    due_date: Optional[datetime] = None
    is_required: bool = True
    allow_late_submission: bool = False
    late_penalty_percentage: int = 10
    order_index: int = 0
    unlock_type: str = 'manual'
    unlock_date: Optional[datetime] = None
    prerequisite_lesson_id: Optional[UUID] = None
    prerequisite_module_id: Optional[UUID] = None


class PracticalExerciseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[str] = None
    max_score: Optional[int] = None
    weight_percentage: Optional[int] = None
    due_date: Optional[datetime] = None
    is_required: Optional[bool] = None
    allow_late_submission: Optional[bool] = None
    late_penalty_percentage: Optional[int] = None
    order_index: Optional[int] = None
    is_active: Optional[bool] = None
    unlock_type: Optional[str] = None
    unlock_date: Optional[datetime] = None
    prerequisite_lesson_id: Optional[UUID] = None
    prerequisite_module_id: Optional[UUID] = None


class LockStatusResponse(BaseModel):
    is_locked: bool
    unlock_type: str
    lock_reason: Optional[str] = None
    unlock_date: Optional[datetime] = None
    prerequisite_title: Optional[str] = None


class PracticalExerciseResponse(BaseModel):
    id: UUID
    course_id: UUID
    module_id: Optional[UUID]
    lesson_id: Optional[UUID]
    title: str
    description: Optional[str]
    instructions: str
    exercise_file_url: Optional[str]
    exercise_file_name: Optional[str]
    max_score: int
    weight_percentage: int
    due_date: Optional[datetime]
    is_required: bool
    allow_late_submission: bool
    late_penalty_percentage: int
    order_index: int
    is_active: bool
    created_at: datetime
    # Unlock fields
    unlock_type: str = 'manual'
    is_manually_unlocked: bool = False
    unlock_date: Optional[datetime] = None
    prerequisite_lesson_id: Optional[UUID] = None
    prerequisite_module_id: Optional[UUID] = None
    # Computed fields
    is_locked: bool = True
    lock_reason: Optional[str] = None
    prerequisite_title: Optional[str] = None
    submission: Optional[dict] = None

    class Config:
        from_attributes = True


class SubmissionGrade(BaseModel):
    score: int
    feedback: Optional[str] = None


class SubmissionResponse(BaseModel):
    id: UUID
    exercise_id: UUID
    user_id: UUID
    enrollment_id: UUID
    submission_file_url: Optional[str]
    submission_file_name: Optional[str]
    submission_notes: Optional[str]
    submitted_at: datetime
    is_late: bool
    score: Optional[int]
    feedback: Optional[str]
    graded_by: Optional[UUID]
    graded_at: Optional[datetime]
    status: str
    exercise_title: Optional[str] = None
    student_name: Optional[str] = None
    student_email: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================
# HELPER FUNCTIONS
# ============================================

def check_exercise_lock_status(exercise: PracticalExercise, user_id: UUID, db: Session) -> dict:
    """
    Check if an exercise is locked for a specific user.
    Returns dict with is_locked, lock_reason, and prerequisite_title.
    """
    unlock_type = exercise.unlock_type or 'manual'

    # Always unlocked type
    if unlock_type == 'always_unlocked':
        return {
            'is_locked': False,
            'lock_reason': None,
            'prerequisite_title': None
        }

    # Manual unlock type
    if unlock_type == 'manual':
        if exercise.is_manually_unlocked:
            return {
                'is_locked': False,
                'lock_reason': None,
                'prerequisite_title': None
            }
        return {
            'is_locked': True,
            'lock_reason': 'Waiting for instructor to unlock',
            'prerequisite_title': None
        }

    # Scheduled unlock type
    if unlock_type == 'scheduled':
        if exercise.unlock_date and datetime.utcnow() >= exercise.unlock_date:
            return {
                'is_locked': False,
                'lock_reason': None,
                'prerequisite_title': None
            }
        unlock_str = exercise.unlock_date.strftime('%B %d, %Y at %H:%M') if exercise.unlock_date else 'TBD'
        return {
            'is_locked': True,
            'lock_reason': f'Opens on {unlock_str}',
            'prerequisite_title': None
        }

    # Prerequisite unlock type
    if unlock_type == 'prerequisite':
        # Get user's enrollment for this course
        enrollment = db.query(Enrollment).filter(
            Enrollment.user_id == user_id,
            Enrollment.course_id == exercise.course_id
        ).first()

        if not enrollment:
            return {
                'is_locked': True,
                'lock_reason': 'Not enrolled in this course',
                'prerequisite_title': None
            }

        # Check if prerequisite lesson is completed
        if exercise.prerequisite_lesson_id:
            lesson = db.query(Lesson).filter(Lesson.id == exercise.prerequisite_lesson_id).first()
            lesson_title = lesson.title if lesson else 'Unknown Lesson'

            # Check if user has completed the lesson
            progress = db.query(StudentProgress).filter(
                StudentProgress.lesson_id == exercise.prerequisite_lesson_id,
                StudentProgress.enrollment_id == enrollment.id,
                StudentProgress.is_completed == True
            ).first()

            if progress:
                return {
                    'is_locked': False,
                    'lock_reason': None,
                    'prerequisite_title': None
                }
            return {
                'is_locked': True,
                'lock_reason': f'Complete "{lesson_title}" to unlock',
                'prerequisite_title': lesson_title
            }

        # Check if prerequisite module is completed
        if exercise.prerequisite_module_id:
            module = db.query(Module).filter(Module.id == exercise.prerequisite_module_id).first()
            module_title = module.title if module else 'Unknown Module'

            # Check if all lessons in the module are completed
            module_lessons = db.query(Lesson).filter(Lesson.module_id == exercise.prerequisite_module_id).all()

            if module_lessons:
                completed_count = db.query(StudentProgress).filter(
                    StudentProgress.lesson_id.in_([l.id for l in module_lessons]),
                    StudentProgress.enrollment_id == enrollment.id,
                    StudentProgress.is_completed == True
                ).count()

                if completed_count >= len(module_lessons):
                    return {
                        'is_locked': False,
                        'lock_reason': None,
                        'prerequisite_title': None
                    }

            return {
                'is_locked': True,
                'lock_reason': f'Complete "{module_title}" module to unlock',
                'prerequisite_title': module_title
            }

        # No prerequisite set, treat as unlocked
        return {
            'is_locked': False,
            'lock_reason': None,
            'prerequisite_title': None
        }

    # Default: locked
    return {
        'is_locked': True,
        'lock_reason': 'Exercise not available',
        'prerequisite_title': None
    }


def build_exercise_response(exercise: PracticalExercise, user_id: UUID, db: Session) -> PracticalExerciseResponse:
    """Build a complete exercise response with lock status."""
    lock_status = check_exercise_lock_status(exercise, user_id, db)

    response = PracticalExerciseResponse(
        id=exercise.id,
        course_id=exercise.course_id,
        module_id=exercise.module_id,
        lesson_id=exercise.lesson_id,
        title=exercise.title,
        description=exercise.description,
        instructions=exercise.instructions,
        exercise_file_url=exercise.exercise_file_url,
        exercise_file_name=exercise.exercise_file_name,
        max_score=exercise.max_score,
        weight_percentage=exercise.weight_percentage,
        due_date=exercise.due_date,
        is_required=exercise.is_required,
        allow_late_submission=exercise.allow_late_submission,
        late_penalty_percentage=exercise.late_penalty_percentage,
        order_index=exercise.order_index,
        is_active=exercise.is_active,
        created_at=exercise.created_at,
        unlock_type=exercise.unlock_type or 'manual',
        is_manually_unlocked=exercise.is_manually_unlocked or False,
        unlock_date=exercise.unlock_date,
        prerequisite_lesson_id=exercise.prerequisite_lesson_id,
        prerequisite_module_id=exercise.prerequisite_module_id,
        is_locked=lock_status['is_locked'],
        lock_reason=lock_status['lock_reason'],
        prerequisite_title=lock_status['prerequisite_title']
    )

    return response


# ============================================
# LECTURER/ADMIN ENDPOINTS
# ============================================

@router.post("/", response_model=PracticalExerciseResponse)
async def create_practical_exercise(
    exercise: PracticalExerciseCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Create a new practical exercise for a course."""
    # Verify course exists
    course = db.query(Course).filter(Course.id == exercise.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    new_exercise = PracticalExercise(
        course_id=exercise.course_id,
        module_id=exercise.module_id,
        lesson_id=exercise.lesson_id,
        title=exercise.title,
        description=exercise.description,
        instructions=exercise.instructions,
        max_score=exercise.max_score,
        weight_percentage=exercise.weight_percentage,
        due_date=exercise.due_date,
        is_required=exercise.is_required,
        allow_late_submission=exercise.allow_late_submission,
        late_penalty_percentage=exercise.late_penalty_percentage,
        order_index=exercise.order_index,
        unlock_type=exercise.unlock_type,
        unlock_date=exercise.unlock_date,
        prerequisite_lesson_id=exercise.prerequisite_lesson_id,
        prerequisite_module_id=exercise.prerequisite_module_id,
        created_by=current_user.id
    )

    db.add(new_exercise)
    db.commit()
    db.refresh(new_exercise)

    return build_exercise_response(new_exercise, current_user.id, db)


@router.post("/{exercise_id}/upload-file")
async def upload_exercise_file(
    exercise_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Upload the exercise file (template, starter files, etc.)."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    # Create upload directory if not exists
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # Generate unique filename
    file_ext = os.path.splitext(file.filename)[1]
    unique_filename = f"{exercise_id}_exercise{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)

    # Save file
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Update exercise record
    exercise.exercise_file_url = f"/uploads/exercises/{unique_filename}"
    exercise.exercise_file_name = file.filename
    db.commit()

    return {
        "message": "Exercise file uploaded successfully",
        "file_url": exercise.exercise_file_url,
        "file_name": exercise.exercise_file_name
    }


@router.put("/{exercise_id}", response_model=PracticalExerciseResponse)
async def update_practical_exercise(
    exercise_id: UUID,
    updates: PracticalExerciseUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update a practical exercise."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    update_data = updates.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(exercise, key, value)

    exercise.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(exercise)

    return build_exercise_response(exercise, current_user.id, db)


@router.put("/{exercise_id}/unlock-settings")
async def update_unlock_settings(
    exercise_id: UUID,
    settings: UnlockSettings,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update the unlock settings for a practical exercise."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    # Validate unlock type
    valid_types = ['manual', 'scheduled', 'prerequisite', 'always_unlocked']
    if settings.unlock_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Invalid unlock type. Must be one of: {', '.join(valid_types)}")

    # Update settings
    exercise.unlock_type = settings.unlock_type
    exercise.unlock_date = settings.unlock_date if settings.unlock_type == 'scheduled' else None
    exercise.prerequisite_lesson_id = settings.prerequisite_lesson_id if settings.unlock_type == 'prerequisite' else None
    exercise.prerequisite_module_id = settings.prerequisite_module_id if settings.unlock_type == 'prerequisite' else None

    # Reset manual unlock when changing type
    if settings.unlock_type != 'manual':
        exercise.is_manually_unlocked = False

    exercise.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(exercise)

    lock_status = check_exercise_lock_status(exercise, current_user.id, db)

    return {
        "message": "Unlock settings updated successfully",
        "unlock_type": exercise.unlock_type,
        "is_locked": lock_status['is_locked'],
        "lock_reason": lock_status['lock_reason']
    }


@router.delete("/{exercise_id}")
async def delete_practical_exercise(
    exercise_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Delete a practical exercise."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    db.delete(exercise)
    db.commit()

    return {"message": "Exercise deleted successfully"}


@router.put("/{exercise_id}/toggle-lock")
async def toggle_exercise_lock(
    exercise_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Toggle the manual lock status of a practical exercise (only for manual unlock type)."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    # If unlock type is not manual, switch to manual first
    if exercise.unlock_type != 'manual':
        exercise.unlock_type = 'manual'

    exercise.is_manually_unlocked = not exercise.is_manually_unlocked
    exercise.updated_at = datetime.utcnow()
    db.commit()

    lock_status = check_exercise_lock_status(exercise, current_user.id, db)

    return {
        "message": f"Exercise {'unlocked' if exercise.is_manually_unlocked else 'locked'} successfully",
        "is_locked": lock_status['is_locked'],
        "is_manually_unlocked": exercise.is_manually_unlocked,
        "unlock_type": exercise.unlock_type
    }


@router.get("/course/{course_id}", response_model=List[PracticalExerciseResponse])
async def get_course_exercises(
    course_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all practical exercises for a course."""
    exercises = db.query(PracticalExercise).filter(
        PracticalExercise.course_id == course_id,
        PracticalExercise.is_active == True
    ).order_by(PracticalExercise.order_index).all()

    result = []
    for ex in exercises:
        ex_response = build_exercise_response(ex, current_user.id, db)

        # Get user's submission
        submission = db.query(PracticalSubmission).filter(
            PracticalSubmission.exercise_id == ex.id,
            PracticalSubmission.user_id == current_user.id
        ).first()
        if submission:
            ex_response.submission = {
                "id": str(submission.id),
                "status": submission.status,
                "score": submission.score,
                "is_late": submission.is_late,
                "feedback": submission.feedback,
                "submitted_at": submission.submitted_at.isoformat() if submission.submitted_at else None,
                "graded_at": submission.graded_at.isoformat() if submission.graded_at else None,
                "submission_file_url": submission.submission_file_url,
                "submission_file_name": submission.submission_file_name
            }

        result.append(ex_response)

    return result


@router.get("/{exercise_id}", response_model=PracticalExerciseResponse)
async def get_exercise(
    exercise_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get a specific practical exercise."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    ex_response = build_exercise_response(exercise, current_user.id, db)

    # Get user's submission
    submission = db.query(PracticalSubmission).filter(
        PracticalSubmission.exercise_id == exercise.id,
        PracticalSubmission.user_id == current_user.id
    ).first()
    if submission:
        ex_response.submission = {
            "id": str(submission.id),
            "status": submission.status,
            "score": submission.score,
            "is_late": submission.is_late,
            "feedback": submission.feedback,
            "submitted_at": submission.submitted_at.isoformat() if submission.submitted_at else None,
            "graded_at": submission.graded_at.isoformat() if submission.graded_at else None,
            "submission_file_url": submission.submission_file_url,
            "submission_file_name": submission.submission_file_name
        }

    return ex_response


@router.get("/{exercise_id}/lock-status")
async def get_exercise_lock_status(
    exercise_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get the lock status of an exercise for the current user."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    lock_status = check_exercise_lock_status(exercise, current_user.id, db)

    return {
        "exercise_id": str(exercise.id),
        "unlock_type": exercise.unlock_type,
        "is_locked": lock_status['is_locked'],
        "lock_reason": lock_status['lock_reason'],
        "prerequisite_title": lock_status['prerequisite_title'],
        "unlock_date": exercise.unlock_date.isoformat() if exercise.unlock_date else None
    }


# ============================================
# STUDENT SUBMISSION ENDPOINTS
# ============================================

@router.post("/{exercise_id}/submit")
async def submit_exercise(
    exercise_id: UUID,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Submit a practical exercise."""
    exercise = db.query(PracticalExercise).filter(PracticalExercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    # Check if exercise is locked
    lock_status = check_exercise_lock_status(exercise, current_user.id, db)
    if lock_status['is_locked']:
        raise HTTPException(
            status_code=403,
            detail=f"This exercise is locked. {lock_status['lock_reason'] or 'Please wait for it to be unlocked.'}"
        )

    # Check enrollment
    enrollment = db.query(Enrollment).filter(
        Enrollment.user_id == current_user.id,
        Enrollment.course_id == exercise.course_id,
        Enrollment.status == "active"
    ).first()

    if not enrollment:
        raise HTTPException(status_code=403, detail="Not enrolled in this course")

    # Check for existing submission
    existing = db.query(PracticalSubmission).filter(
        PracticalSubmission.exercise_id == exercise_id,
        PracticalSubmission.user_id == current_user.id
    ).first()

    if existing and existing.status == "graded":
        raise HTTPException(status_code=400, detail="Exercise already graded. Cannot resubmit.")

    # Check if late
    is_late = False
    if exercise.due_date and datetime.utcnow() > exercise.due_date:
        if not exercise.allow_late_submission:
            raise HTTPException(status_code=400, detail="Submission deadline has passed")
        is_late = True

    # Save uploaded file
    os.makedirs(f"{UPLOAD_DIR}/submissions", exist_ok=True)
    file_ext = os.path.splitext(file.filename)[1]
    unique_filename = f"{exercise_id}_{current_user.id}{file_ext}"
    file_path = os.path.join(f"{UPLOAD_DIR}/submissions", unique_filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    submission_url = f"/uploads/exercises/submissions/{unique_filename}"

    if existing:
        # Update existing submission
        existing.submission_file_url = submission_url
        existing.submission_file_name = file.filename
        existing.submission_notes = notes
        existing.submitted_at = datetime.utcnow()
        existing.is_late = is_late
        existing.status = "submitted"
        db.commit()
        db.refresh(existing)
        submission = existing
    else:
        # Create new submission
        submission = PracticalSubmission(
            exercise_id=exercise_id,
            user_id=current_user.id,
            enrollment_id=enrollment.id,
            submission_file_url=submission_url,
            submission_file_name=file.filename,
            submission_notes=notes,
            is_late=is_late,
            status="submitted"
        )
        db.add(submission)
        db.commit()
        db.refresh(submission)

    return {
        "message": "Exercise submitted successfully",
        "submission_id": str(submission.id),
        "is_late": is_late
    }


@router.get("/{exercise_id}/my-submission", response_model=SubmissionResponse)
async def get_my_submission(
    exercise_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user's submission for an exercise."""
    submission = db.query(PracticalSubmission).filter(
        PracticalSubmission.exercise_id == exercise_id,
        PracticalSubmission.user_id == current_user.id
    ).first()

    if not submission:
        raise HTTPException(status_code=404, detail="No submission found")

    return SubmissionResponse.model_validate(submission)


# ============================================
# LECTURER GRADING ENDPOINTS
# ============================================

@router.get("/{exercise_id}/submissions", response_model=List[SubmissionResponse])
async def get_exercise_submissions(
    exercise_id: UUID,
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get all submissions for an exercise (for grading)."""
    query = db.query(PracticalSubmission).options(
        joinedload(PracticalSubmission.user),
        joinedload(PracticalSubmission.exercise)
    ).filter(PracticalSubmission.exercise_id == exercise_id)

    if status_filter:
        query = query.filter(PracticalSubmission.status == status_filter)

    submissions = query.order_by(PracticalSubmission.submitted_at.desc()).all()

    result = []
    for sub in submissions:
        sub_dict = SubmissionResponse.model_validate(sub)
        sub_dict.exercise_title = sub.exercise.title if sub.exercise else None
        sub_dict.student_name = f"{sub.user.first_name} {sub.user.last_name}" if sub.user else None
        sub_dict.student_email = sub.user.email if sub.user else None
        result.append(sub_dict)

    return result


@router.get("/course/{course_id}/submissions", response_model=List[SubmissionResponse])
async def get_course_submissions(
    course_id: UUID,
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get all submissions for a course's exercises."""
    query = db.query(PracticalSubmission).options(
        joinedload(PracticalSubmission.user),
        joinedload(PracticalSubmission.exercise)
    ).join(PracticalExercise).filter(PracticalExercise.course_id == course_id)

    if status_filter:
        query = query.filter(PracticalSubmission.status == status_filter)

    submissions = query.order_by(PracticalSubmission.submitted_at.desc()).all()

    result = []
    for sub in submissions:
        sub_dict = SubmissionResponse.model_validate(sub)
        sub_dict.exercise_title = sub.exercise.title if sub.exercise else None
        sub_dict.student_name = f"{sub.user.first_name} {sub.user.last_name}" if sub.user else None
        sub_dict.student_email = sub.user.email if sub.user else None
        result.append(sub_dict)

    return result


@router.put("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: UUID,
    grade: SubmissionGrade,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Grade a student's submission."""
    submission = db.query(PracticalSubmission).options(
        joinedload(PracticalSubmission.exercise)
    ).filter(PracticalSubmission.id == submission_id).first()

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    # Validate score
    if grade.score < 0 or grade.score > submission.exercise.max_score:
        raise HTTPException(
            status_code=400,
            detail=f"Score must be between 0 and {submission.exercise.max_score}"
        )

    # Apply late penalty if applicable
    final_score = grade.score
    if submission.is_late and submission.exercise.late_penalty_percentage:
        penalty = grade.score * (submission.exercise.late_penalty_percentage / 100)
        final_score = max(0, grade.score - penalty)

    submission.score = int(final_score)
    submission.feedback = grade.feedback
    submission.graded_by = current_user.id
    submission.graded_at = datetime.utcnow()
    submission.status = "graded"
    submission.updated_at = datetime.utcnow()

    db.commit()

    # Recalculate CA score for the student
    from .ca_score import calculate_student_ca
    calculate_student_ca(submission.enrollment_id, db)

    return {
        "message": "Submission graded successfully",
        "original_score": grade.score,
        "final_score": int(final_score),
        "late_penalty_applied": submission.is_late
    }


@router.get("/submissions/{submission_id}", response_model=SubmissionResponse)
async def get_submission(
    submission_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get a specific submission."""
    submission = db.query(PracticalSubmission).options(
        joinedload(PracticalSubmission.user),
        joinedload(PracticalSubmission.exercise)
    ).filter(PracticalSubmission.id == submission_id).first()

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    # Users can only view their own submissions unless they are staff
    is_staff = current_user.has_any_role(["superuser", "admin", "lecturer"])
    if not is_staff and submission.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    sub_dict = SubmissionResponse.model_validate(submission)
    sub_dict.exercise_title = submission.exercise.title if submission.exercise else None
    sub_dict.student_name = f"{submission.user.first_name} {submission.user.last_name}" if submission.user else None
    sub_dict.student_email = submission.user.email if submission.user else None

    return sub_dict
