from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import os
import aiofiles

from ..database import get_db
from ..models import Assignment, AssignmentSubmission, Enrollment, User, Course
from ..schemas.system import (
    AssignmentCreate, AssignmentResponse,
    SubmissionCreate, SubmissionResponse, GradeSubmission
)
from ..middleware.auth import get_current_active_user, require_roles
from ..config import settings

router = APIRouter(prefix="/api/v1/assignments", tags=["Assignments"])


@router.get("/", response_model=List[AssignmentResponse])
async def list_assignments(
    course_id: Optional[UUID] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    user_roles = [role.name for role in current_user.roles]
    is_admin = any(r in user_roles for r in ["superuser", "admin", "lecturer"])

    if is_admin and course_id:
        assignments = db.query(Assignment).filter(
            Assignment.course_id == course_id
        ).order_by(Assignment.created_at.desc()).all()
    elif is_admin:
        assignments = db.query(Assignment).order_by(Assignment.created_at.desc()).all()
    else:
        # Get enrolled courses
        enrollments = db.query(Enrollment).filter(
            Enrollment.user_id == current_user.id,
            Enrollment.status == "active"
        ).all()

        course_ids = [e.course_id for e in enrollments]

        if course_id and course_id not in course_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enrolled in this course"
            )

        if course_id:
            course_ids = [course_id]

        assignments = db.query(Assignment).filter(
            Assignment.course_id.in_(course_ids)
        ).order_by(Assignment.due_date).all()

    return [AssignmentResponse.model_validate(a) for a in assignments]


@router.get("/{assignment_id}", response_model=AssignmentResponse)
async def get_assignment(
    assignment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )

    return AssignmentResponse.model_validate(assignment)


@router.post("/", response_model=AssignmentResponse)
async def create_assignment(
    assignment_data: AssignmentCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    assignment = Assignment(
        **assignment_data.model_dump(),
        created_by=current_user.id
    )

    db.add(assignment)
    db.commit()
    db.refresh(assignment)

    return AssignmentResponse.model_validate(assignment)


@router.put("/{assignment_id}", response_model=AssignmentResponse)
async def update_assignment(
    assignment_id: UUID,
    assignment_data: AssignmentCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )

    update_data = assignment_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(assignment, field, value)

    db.commit()
    db.refresh(assignment)

    return AssignmentResponse.model_validate(assignment)


@router.delete("/{assignment_id}")
async def delete_assignment(
    assignment_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )

    db.delete(assignment)
    db.commit()

    return {"message": "Assignment deleted successfully"}


@router.post("/{assignment_id}/submit", response_model=SubmissionResponse)
async def submit_assignment(
    assignment_id: UUID,
    submission_data: SubmissionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )

    # Check enrollment
    enrollment = db.query(Enrollment).filter(
        Enrollment.user_id == current_user.id,
        Enrollment.course_id == assignment.course_id,
        Enrollment.status == "active"
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enrolled in this course"
        )

    # Check if already submitted
    existing = db.query(AssignmentSubmission).filter(
        AssignmentSubmission.assignment_id == assignment_id,
        AssignmentSubmission.user_id == current_user.id
    ).first()

    if existing:
        # Update existing submission
        existing.submission_text = submission_data.submission_text
        existing.submission_files = submission_data.submission_files
        existing.submitted_at = datetime.utcnow()
        existing.score = None
        existing.feedback = None
        existing.graded_by = None
        existing.graded_at = None
        db.commit()
        db.refresh(existing)
        return SubmissionResponse.model_validate(existing)

    # Create new submission
    submission = AssignmentSubmission(
        assignment_id=assignment_id,
        user_id=current_user.id,
        submission_text=submission_data.submission_text,
        submission_files=submission_data.submission_files
    )

    db.add(submission)
    db.commit()
    db.refresh(submission)

    return SubmissionResponse.model_validate(submission)


@router.post("/{assignment_id}/submit/file")
async def upload_submission_file(
    assignment_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )

    submissions_dir = os.path.join(settings.UPLOAD_DIR, "submissions", str(assignment_id))
    os.makedirs(submissions_dir, exist_ok=True)

    ext = file.filename.split(".")[-1] if "." in file.filename else "bin"
    filename = f"{current_user.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
    filepath = os.path.join(submissions_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    file_url = f"/uploads/submissions/{assignment_id}/{filename}"

    return {"message": "File uploaded successfully", "url": file_url}


@router.get("/{assignment_id}/submissions", response_model=List[SubmissionResponse])
async def list_submissions(
    assignment_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    submissions = db.query(AssignmentSubmission).filter(
        AssignmentSubmission.assignment_id == assignment_id
    ).order_by(AssignmentSubmission.submitted_at.desc()).all()

    return [SubmissionResponse.model_validate(s) for s in submissions]


@router.get("/{assignment_id}/my-submission", response_model=SubmissionResponse)
async def get_my_submission(
    assignment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    submission = db.query(AssignmentSubmission).filter(
        AssignmentSubmission.assignment_id == assignment_id,
        AssignmentSubmission.user_id == current_user.id
    ).first()

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No submission found"
        )

    return SubmissionResponse.model_validate(submission)


@router.post("/{assignment_id}/submissions/{submission_id}/grade", response_model=SubmissionResponse)
async def grade_submission(
    assignment_id: UUID,
    submission_id: UUID,
    grade_data: GradeSubmission,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    submission = db.query(AssignmentSubmission).filter(
        AssignmentSubmission.id == submission_id,
        AssignmentSubmission.assignment_id == assignment_id
    ).first()

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )

    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()

    if grade_data.score > assignment.max_score:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Score cannot exceed maximum ({assignment.max_score})"
        )

    submission.score = grade_data.score
    submission.feedback = grade_data.feedback
    submission.graded_by = current_user.id
    submission.graded_at = datetime.utcnow()

    db.commit()
    db.refresh(submission)

    return SubmissionResponse.model_validate(submission)
