from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from ..database import get_db
from ..models import CourseApplication, Course, User, Role, UserRole, Enrollment, StudentFeeAccount
from decimal import Decimal
from ..schemas.course import ApplicationCreate, ApplicationResponse
from ..utils.security import get_password_hash, generate_temp_password, generate_reference_number
from ..middleware.auth import get_current_active_user, require_roles
from ..services.notification_service import notification_service

router = APIRouter(prefix="/api/v1/applications", tags=["Applications"])


@router.post("/", response_model=ApplicationResponse)
async def submit_application(
    application_data: ApplicationCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    # Check if course exists and is published
    course = db.query(Course).filter(
        Course.id == application_data.course_id,
        Course.is_published == True
    ).first()

    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found or not available"
        )

    # Check if already applied
    existing = db.query(CourseApplication).filter(
        CourseApplication.course_id == application_data.course_id,
        CourseApplication.applicant_email == application_data.applicant_email,
        CourseApplication.status == "pending"
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have a pending application for this course"
        )

    # Create application
    application = CourseApplication(
        course_id=application_data.course_id,
        applicant_email=application_data.applicant_email,
        applicant_phone=application_data.applicant_phone,
        applicant_name=application_data.applicant_name,
        applicant_data=application_data.applicant_data
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    reference_number = generate_reference_number("APP")

    # Send notifications in background
    background_tasks.add_task(
        notification_service.send_application_notifications,
        db,
        application.applicant_email,
        application.applicant_phone,
        application.applicant_name,
        course.title,
        reference_number
    )

    return ApplicationResponse.model_validate(application)


@router.get("/", response_model=List[ApplicationResponse])
async def list_applications(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    course_id: Optional[UUID] = None,
    search: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "supervisor"])),
    db: Session = Depends(get_db)
):
    query = db.query(CourseApplication)

    if status:
        query = query.filter(CourseApplication.status == status)

    if course_id:
        query = query.filter(CourseApplication.course_id == course_id)

    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            (CourseApplication.applicant_name.ilike(search_filter)) |
            (CourseApplication.applicant_email.ilike(search_filter))
        )

    applications = query.order_by(
        CourseApplication.created_at.desc()
    ).offset(skip).limit(limit).all()

    return [ApplicationResponse.model_validate(app) for app in applications]


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "supervisor"])),
    db: Session = Depends(get_db)
):
    application = db.query(CourseApplication).filter(
        CourseApplication.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )

    return ApplicationResponse.model_validate(application)


@router.post("/{application_id}/approve")
async def approve_application(
    application_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    application = db.query(CourseApplication).filter(
        CourseApplication.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )

    if application.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Application is not pending"
        )

    course = db.query(Course).filter(Course.id == application.course_id).first()

    # Check if user already exists
    existing_user = db.query(User).filter(
        User.email == application.applicant_email
    ).first()

    temp_password = generate_temp_password()

    if existing_user:
        student = existing_user
        # Update password for existing user so they can login with the new credentials
        student.password_hash = get_password_hash(temp_password)
        student.must_change_password = True
        student.is_active = True
        student.is_verified = True
    else:
        # Extract name parts
        name_parts = application.applicant_name.split(" ", 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        # Create student account
        student = User(
            email=application.applicant_email,
            password_hash=get_password_hash(temp_password),
            first_name=first_name,
            last_name=last_name,
            phone=application.applicant_phone,
            must_change_password=True,
            is_verified=True,
            is_active=True
        )

        # Add additional data from application
        if application.applicant_data:
            if "date_of_birth" in application.applicant_data:
                student.date_of_birth = application.applicant_data["date_of_birth"]
            if "gender" in application.applicant_data:
                student.gender = application.applicant_data["gender"]
            if "address" in application.applicant_data:
                student.address = application.applicant_data["address"]
            if "city" in application.applicant_data:
                student.city = application.applicant_data["city"]
            if "national_id" in application.applicant_data:
                student.national_id = application.applicant_data["national_id"]

        db.add(student)
        db.flush()

    # Assign student role if not already assigned
    student_role = db.query(Role).filter(Role.name == "student").first()
    if student_role:
        existing_role = db.query(UserRole).filter(
            UserRole.user_id == student.id,
            UserRole.role_id == student_role.id
        ).first()
        if not existing_role:
            user_role = UserRole(
                user_id=student.id,
                role_id=student_role.id,
                assigned_by=current_user.id
            )
            db.add(user_role)

    # Create enrollment
    enrollment = Enrollment(
        user_id=student.id,
        course_id=application.course_id,
        application_id=application.id,
        status="pending"  # Pending until payment
    )
    db.add(enrollment)
    db.flush()  # Get enrollment ID

    # Create fee account for the enrollment
    total_fee = Decimal(str(course.price or 0))
    fee_account = StudentFeeAccount(
        user_id=student.id,
        enrollment_id=enrollment.id,
        course_id=application.course_id,
        total_fee=total_fee,
        amount_paid=Decimal('0'),
        balance=total_fee,
        status='pending' if total_fee > 0 else 'paid',
        payment_plan='full'
    )
    db.add(fee_account)

    # If course is free, activate enrollment immediately
    if total_fee <= 0:
        enrollment.status = "active"

    # Update application status
    application.status = "approved"
    application.reviewed_by = current_user.id
    application.reviewed_at = datetime.utcnow()

    db.commit()

    # Send notifications
    duration = f"{course.duration_hours} hours" if course.duration_hours else "Self-paced"
    start_date = course.start_date.strftime("%B %d, %Y") if course.start_date else "Upon enrollment"

    background_tasks.add_task(
        notification_service.send_approval_notifications,
        db,
        application.applicant_email,
        application.applicant_phone,
        application.applicant_name,
        course.title,
        start_date,
        duration,
        str(course.price),
        course.currency,
        temp_password,
        course.prerequisites or "",
        course.requirements or ""
    )

    return {
        "message": "Application approved successfully",
        "student_id": str(student.id),
        "enrollment_id": str(enrollment.id)
    }


@router.post("/{application_id}/reject")
async def reject_application(
    application_id: UUID,
    rejection_reason: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    application = db.query(CourseApplication).filter(
        CourseApplication.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )

    if application.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Application is not pending"
        )

    course = db.query(Course).filter(Course.id == application.course_id).first()

    application.status = "rejected"
    application.rejection_reason = rejection_reason
    application.reviewed_by = current_user.id
    application.reviewed_at = datetime.utcnow()

    db.commit()

    # Send notifications
    background_tasks.add_task(
        notification_service.send_rejection_notifications,
        db,
        application.applicant_email,
        application.applicant_phone,
        application.applicant_name,
        course.title,
        rejection_reason
    )

    return {"message": "Application rejected successfully"}
