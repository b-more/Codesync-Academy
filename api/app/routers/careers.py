from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import json
import os
import aiofiles
from datetime import datetime
from passlib.context import CryptContext
from jose import jwt, JWTError
import logging

from ..database import get_db
from ..models import JobPosition, JobApplicant, JobApplication, User
from ..middleware.auth import get_current_active_user, require_roles
from ..config import settings
from ..services.email_service import email_service
from ..services.sms_service import sms_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/careers", tags=["Careers"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_applicant_token(applicant_id: str) -> str:
    """Create JWT token for applicant."""
    payload = {
        "sub": applicant_id,
        "type": "applicant",
        "exp": datetime.utcnow().timestamp() + (24 * 60 * 60 * 7)  # 7 days
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def get_current_applicant(token: str, db: Session) -> JobApplicant:
    """Decode token and get applicant."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        if payload.get("type") != "applicant":
            raise HTTPException(status_code=401, detail="Invalid token type")
        applicant_id = payload.get("sub")
        applicant = db.query(JobApplicant).filter(JobApplicant.id == applicant_id).first()
        if not applicant:
            raise HTTPException(status_code=401, detail="Applicant not found")
        return applicant
    except JWTError as e:
        if "expired" in str(e).lower():
            raise HTTPException(status_code=401, detail="Token expired")
        raise HTTPException(status_code=401, detail="Invalid token")


# ==================== JOB POSITIONS (Public) ====================

@router.get("/positions", response_model=None)
async def list_positions(
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """List all job positions (public endpoint)."""
    query = db.query(JobPosition)

    if active_only:
        query = query.filter(JobPosition.is_active == True)

    positions = query.order_by(JobPosition.display_order, JobPosition.created_at.desc()).all()

    result = []
    for pos in positions:
        result.append({
            "id": str(pos.id),
            "title": pos.title,
            "department": pos.department,
            "location": pos.location,
            "type": pos.job_type,
            "experience": pos.experience,
            "description": pos.description,
            "requirements": pos.requirements,
            "responsibilities": pos.responsibilities,
            "skills": pos.skills or [],
            "salary_range": pos.salary_range,
            "application_email": pos.application_email,
            "application_deadline": pos.application_deadline.isoformat() if pos.application_deadline else None,
            "display_order": pos.display_order,
            "is_active": pos.is_active,
            "created_at": pos.created_at.isoformat() if pos.created_at else None
        })

    return result


@router.get("/positions/{position_id}")
async def get_position(
    position_id: UUID,
    db: Session = Depends(get_db)
):
    """Get a specific job position."""
    position = db.query(JobPosition).filter(JobPosition.id == position_id).first()

    if not position:
        raise HTTPException(status_code=404, detail="Position not found")

    return {
        "id": str(position.id),
        "title": position.title,
        "department": position.department,
        "location": position.location,
        "type": position.job_type,
        "experience": position.experience,
        "description": position.description,
        "requirements": position.requirements,
        "responsibilities": position.responsibilities,
        "skills": position.skills or [],
        "salary_range": position.salary_range,
        "application_email": position.application_email,
        "application_deadline": position.application_deadline.isoformat() if position.application_deadline else None,
        "display_order": position.display_order,
        "is_active": position.is_active,
        "created_at": position.created_at.isoformat() if position.created_at else None
    }


# ==================== ADMIN: Position Management ====================

@router.post("/positions")
async def create_position(
    title: str,
    department: str,
    description: str,
    location: str = "Lusaka, Zambia",
    job_type: str = "Full-time",
    experience: Optional[str] = None,
    requirements: Optional[str] = None,
    responsibilities: Optional[str] = None,
    skills: Optional[str] = None,
    salary_range: Optional[str] = None,
    application_email: str = "careers@codesync.co.zm",
    application_deadline: Optional[str] = None,
    display_order: int = 0,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Create a new job position (admin only)."""
    position = JobPosition(
        title=title,
        department=department,
        location=location,
        job_type=job_type,
        experience=experience,
        description=description,
        requirements=requirements,
        responsibilities=responsibilities,
        skills=json.loads(skills) if skills else [],
        salary_range=salary_range,
        application_email=application_email,
        application_deadline=datetime.strptime(application_deadline, "%Y-%m-%d").date() if application_deadline else None,
        display_order=display_order
    )

    db.add(position)
    db.commit()
    db.refresh(position)

    return {"message": "Position created successfully", "id": str(position.id)}


@router.put("/positions/{position_id}")
async def update_position(
    position_id: UUID,
    title: Optional[str] = None,
    department: Optional[str] = None,
    location: Optional[str] = None,
    job_type: Optional[str] = None,
    experience: Optional[str] = None,
    description: Optional[str] = None,
    requirements: Optional[str] = None,
    responsibilities: Optional[str] = None,
    skills: Optional[str] = None,
    salary_range: Optional[str] = None,
    application_email: Optional[str] = None,
    application_deadline: Optional[str] = None,
    display_order: Optional[int] = None,
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Update a job position (admin only)."""
    position = db.query(JobPosition).filter(JobPosition.id == position_id).first()

    if not position:
        raise HTTPException(status_code=404, detail="Position not found")

    if title is not None:
        position.title = title
    if department is not None:
        position.department = department
    if location is not None:
        position.location = location
    if job_type is not None:
        position.job_type = job_type
    if experience is not None:
        position.experience = experience
    if description is not None:
        position.description = description
    if requirements is not None:
        position.requirements = requirements
    if responsibilities is not None:
        position.responsibilities = responsibilities
    if skills is not None:
        position.skills = json.loads(skills) if skills else []
    if salary_range is not None:
        position.salary_range = salary_range
    if application_email is not None:
        position.application_email = application_email
    if application_deadline is not None:
        position.application_deadline = datetime.strptime(application_deadline, "%Y-%m-%d").date() if application_deadline else None
    if display_order is not None:
        position.display_order = display_order
    if is_active is not None:
        position.is_active = is_active

    db.commit()
    return {"message": "Position updated successfully", "id": str(position.id)}


@router.delete("/positions/{position_id}")
async def delete_position(
    position_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Delete a job position (admin only)."""
    position = db.query(JobPosition).filter(JobPosition.id == position_id).first()

    if not position:
        raise HTTPException(status_code=404, detail="Position not found")

    db.delete(position)
    db.commit()

    return {"message": "Position deleted successfully"}


# ==================== APPLICANT: Registration & Auth ====================

@router.post("/applicants/register")
async def register_applicant(
    background_tasks: BackgroundTasks,
    email: str = Form(...),
    password: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    phone: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Register a new job applicant account."""
    # Check if email already exists
    existing = db.query(JobApplicant).filter(JobApplicant.email == email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    applicant = JobApplicant(
        email=email.lower(),
        password_hash=hash_password(password),
        first_name=first_name,
        last_name=last_name,
        phone=phone
    )

    db.add(applicant)
    db.commit()
    db.refresh(applicant)

    token = create_applicant_token(str(applicant.id))

    # Send welcome notifications in background
    async def send_welcome():
        # Send email
        try:
            await email_service.send_job_applicant_welcome(
                to_email=applicant.email,
                applicant_name=f"{applicant.first_name} {applicant.last_name}",
                db=db
            )
            logger.info(f"Welcome email sent to job applicant: {applicant.email}")
        except Exception as e:
            logger.error(f"Failed to send welcome email to {applicant.email}: {e}")

        # Send SMS if phone provided
        if applicant.phone:
            try:
                await sms_service.send_sms(
                    phone=applicant.phone,
                    message=f"Welcome {applicant.first_name}! Your CodeSync Academy job applicant account is ready. Login to complete your profile and apply for positions.",
                    db=db
                )
                logger.info(f"Welcome SMS sent to job applicant: {applicant.phone}")
            except Exception as e:
                logger.error(f"Failed to send welcome SMS to {applicant.phone}: {e}")

    background_tasks.add_task(send_welcome)

    return {
        "message": "Registration successful",
        "token": token,
        "applicant": {
            "id": str(applicant.id),
            "email": applicant.email,
            "first_name": applicant.first_name,
            "last_name": applicant.last_name
        }
    }


@router.post("/applicants/login")
async def login_applicant(
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Login for job applicants."""
    applicant = db.query(JobApplicant).filter(JobApplicant.email == email.lower()).first()

    if not applicant or not verify_password(password, applicant.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not applicant.is_active:
        raise HTTPException(status_code=401, detail="Account is deactivated")

    # Update last login
    applicant.last_login = datetime.utcnow()
    db.commit()

    token = create_applicant_token(str(applicant.id))

    return {
        "message": "Login successful",
        "token": token,
        "applicant": {
            "id": str(applicant.id),
            "email": applicant.email,
            "first_name": applicant.first_name,
            "last_name": applicant.last_name,
            "profile_complete": applicant.profile_complete
        }
    }


@router.get("/applicants/profile")
async def get_applicant_profile(
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    """Get current applicant's profile."""
    applicant = get_current_applicant(token, db)

    return {
        "id": str(applicant.id),
        "email": applicant.email,
        "first_name": applicant.first_name,
        "last_name": applicant.last_name,
        "phone": applicant.phone,
        "date_of_birth": applicant.date_of_birth.isoformat() if applicant.date_of_birth else None,
        "gender": applicant.gender,
        "nrc_number": applicant.nrc_number,
        "address": applicant.address,
        "city": applicant.city,
        "current_occupation": applicant.current_occupation,
        "years_of_experience": applicant.years_of_experience,
        "highest_qualification": applicant.highest_qualification,
        "skills_summary": applicant.skills_summary,
        "linkedin_url": applicant.linkedin_url,
        "nrc_document_url": applicant.nrc_document_url,
        "grade12_results_url": applicant.grade12_results_url,
        "qualification_url": applicant.qualification_url,
        "cover_letter_url": applicant.cover_letter_url,
        "cv_url": applicant.cv_url,
        "profile_complete": applicant.profile_complete,
        "created_at": applicant.created_at.isoformat() if applicant.created_at else None
    }


@router.put("/applicants/profile")
async def update_applicant_profile(
    token: str = Form(...),
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    phone: Optional[str] = Form(None),
    date_of_birth: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    nrc_number: Optional[str] = Form(None),
    address: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    current_occupation: Optional[str] = Form(None),
    years_of_experience: Optional[int] = Form(None),
    highest_qualification: Optional[str] = Form(None),
    skills_summary: Optional[str] = Form(None),
    linkedin_url: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Update applicant profile."""
    applicant = get_current_applicant(token, db)

    if first_name:
        applicant.first_name = first_name
    if last_name:
        applicant.last_name = last_name
    if phone:
        applicant.phone = phone
    if date_of_birth:
        applicant.date_of_birth = datetime.strptime(date_of_birth, "%Y-%m-%d").date()
    if gender:
        applicant.gender = gender
    if nrc_number:
        applicant.nrc_number = nrc_number
    if address:
        applicant.address = address
    if city:
        applicant.city = city
    if current_occupation:
        applicant.current_occupation = current_occupation
    if years_of_experience is not None:
        applicant.years_of_experience = years_of_experience
    if highest_qualification:
        applicant.highest_qualification = highest_qualification
    if skills_summary:
        applicant.skills_summary = skills_summary
    if linkedin_url:
        applicant.linkedin_url = linkedin_url

    # Check if profile is complete
    applicant.profile_complete = all([
        applicant.first_name,
        applicant.last_name,
        applicant.phone,
        applicant.nrc_number,
        applicant.cv_url
    ])

    db.commit()
    return {"message": "Profile updated successfully"}


@router.post("/applicants/upload-document")
async def upload_applicant_document(
    token: str = Form(...),
    document_type: str = Form(...),  # nrc, grade12, qualification, cover_letter, cv
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload a document for applicant profile."""
    applicant = get_current_applicant(token, db)

    # Validate document type
    valid_types = ["nrc", "grade12", "qualification", "cover_letter", "cv"]
    if document_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Invalid document type. Must be one of: {valid_types}")

    # Validate file type
    allowed_extensions = [".pdf", ".jpg", ".jpeg", ".png", ".doc", ".docx"]
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Invalid file type. Allowed: {allowed_extensions}")

    # Create directory
    applicant_dir = os.path.join(settings.UPLOAD_DIR, "applicants", str(applicant.id))
    os.makedirs(applicant_dir, exist_ok=True)

    # Save file
    filename = f"{document_type}{file_ext}"
    filepath = os.path.join(applicant_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    # Update applicant record
    url = f"/uploads/applicants/{applicant.id}/{filename}"

    if document_type == "nrc":
        applicant.nrc_document_url = url
    elif document_type == "grade12":
        applicant.grade12_results_url = url
    elif document_type == "qualification":
        applicant.qualification_url = url
    elif document_type == "cover_letter":
        applicant.cover_letter_url = url
    elif document_type == "cv":
        applicant.cv_url = url

    # Check if profile is complete
    applicant.profile_complete = all([
        applicant.first_name,
        applicant.last_name,
        applicant.phone,
        applicant.nrc_number,
        applicant.cv_url
    ])

    db.commit()

    return {"message": "Document uploaded successfully", "url": url}


# ==================== APPLICANT: Job Applications ====================

@router.post("/apply/{position_id}")
async def apply_for_position(
    position_id: UUID,
    background_tasks: BackgroundTasks,
    token: str = Form(...),
    cover_message: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Apply for a job position."""
    applicant = get_current_applicant(token, db)

    # Check position exists and is active
    position = db.query(JobPosition).filter(JobPosition.id == position_id, JobPosition.is_active == True).first()
    if not position:
        raise HTTPException(status_code=404, detail="Position not found or not accepting applications")

    # Check if already applied
    existing = db.query(JobApplication).filter(
        JobApplication.applicant_id == applicant.id,
        JobApplication.position_id == position_id
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="You have already applied for this position")

    # Check if profile has CV
    if not applicant.cv_url:
        raise HTTPException(status_code=400, detail="Please upload your CV before applying")

    application = JobApplication(
        applicant_id=applicant.id,
        position_id=position_id,
        cover_message=cover_message,
        status="pending"
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    # Send application confirmation in background
    async def send_confirmation():
        # Send email
        try:
            await email_service.send_job_application_submitted(
                to_email=applicant.email,
                applicant_name=f"{applicant.first_name} {applicant.last_name}",
                position_title=position.title,
                department=position.department or "CodeSync Academy",
                db=db
            )
            logger.info(f"Application confirmation email sent to: {applicant.email} for position: {position.title}")
        except Exception as e:
            logger.error(f"Failed to send application confirmation to {applicant.email}: {e}")

        # Send SMS if phone provided
        if applicant.phone:
            try:
                await sms_service.send_sms(
                    phone=applicant.phone,
                    message=f"Hi {applicant.first_name}, your application for {position.title} at CodeSync Academy has been received. We'll review and contact you soon.",
                    db=db
                )
                logger.info(f"Application confirmation SMS sent to: {applicant.phone}")
            except Exception as e:
                logger.error(f"Failed to send application SMS to {applicant.phone}: {e}")

    background_tasks.add_task(send_confirmation)

    return {
        "message": "Application submitted successfully",
        "application_id": str(application.id)
    }


@router.get("/my-applications")
async def get_my_applications(
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    """Get applicant's job applications."""
    applicant = get_current_applicant(token, db)

    applications = db.query(JobApplication).filter(
        JobApplication.applicant_id == applicant.id
    ).order_by(JobApplication.created_at.desc()).all()

    result = []
    for app in applications:
        position = db.query(JobPosition).filter(JobPosition.id == app.position_id).first()
        result.append({
            "id": str(app.id),
            "position": {
                "id": str(position.id),
                "title": position.title,
                "department": position.department
            } if position else None,
            "status": app.status,
            "cover_message": app.cover_message,
            "created_at": app.created_at.isoformat() if app.created_at else None
        })

    return result


# ==================== ADMIN: View Applicants & Applications ====================

@router.get("/admin/applicants")
async def list_applicants(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """List all job applicants (admin only)."""
    applicants = db.query(JobApplicant).order_by(JobApplicant.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for a in applicants:
        apps_count = db.query(JobApplication).filter(JobApplication.applicant_id == a.id).count()
        result.append({
            "id": str(a.id),
            "email": a.email,
            "first_name": a.first_name,
            "last_name": a.last_name,
            "phone": a.phone,
            "city": a.city,
            "current_occupation": a.current_occupation,
            "years_of_experience": a.years_of_experience,
            "highest_qualification": a.highest_qualification,
            "profile_complete": a.profile_complete,
            "applications_count": apps_count,
            "cv_url": a.cv_url,
            "nrc_document_url": a.nrc_document_url,
            "grade12_results_url": a.grade12_results_url,
            "qualification_url": a.qualification_url,
            "is_active": a.is_active,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "last_login": a.last_login.isoformat() if a.last_login else None
        })

    return result


@router.get("/admin/applicants/{applicant_id}")
async def get_applicant_details(
    applicant_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Get full applicant details (admin only)."""
    applicant = db.query(JobApplicant).filter(JobApplicant.id == applicant_id).first()

    if not applicant:
        raise HTTPException(status_code=404, detail="Applicant not found")

    return {
        "id": str(applicant.id),
        "email": applicant.email,
        "first_name": applicant.first_name,
        "last_name": applicant.last_name,
        "phone": applicant.phone,
        "date_of_birth": applicant.date_of_birth.isoformat() if applicant.date_of_birth else None,
        "gender": applicant.gender,
        "nrc_number": applicant.nrc_number,
        "address": applicant.address,
        "city": applicant.city,
        "current_occupation": applicant.current_occupation,
        "years_of_experience": applicant.years_of_experience,
        "highest_qualification": applicant.highest_qualification,
        "skills_summary": applicant.skills_summary,
        "linkedin_url": applicant.linkedin_url,
        "nrc_document_url": applicant.nrc_document_url,
        "grade12_results_url": applicant.grade12_results_url,
        "qualification_url": applicant.qualification_url,
        "cover_letter_url": applicant.cover_letter_url,
        "cv_url": applicant.cv_url,
        "profile_complete": applicant.profile_complete,
        "is_active": applicant.is_active,
        "created_at": applicant.created_at.isoformat() if applicant.created_at else None,
        "last_login": applicant.last_login.isoformat() if applicant.last_login else None
    }


@router.get("/admin/applications")
async def list_applications(
    position_id: Optional[UUID] = None,
    applicant_id: Optional[UUID] = None,
    status: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """List job applications (admin only)."""
    query = db.query(JobApplication)

    if position_id:
        query = query.filter(JobApplication.position_id == position_id)
    if applicant_id:
        query = query.filter(JobApplication.applicant_id == applicant_id)
    if status:
        query = query.filter(JobApplication.status == status)

    applications = query.order_by(JobApplication.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for app in applications:
        applicant = db.query(JobApplicant).filter(JobApplicant.id == app.applicant_id).first()
        position = db.query(JobPosition).filter(JobPosition.id == app.position_id).first()

        result.append({
            "id": str(app.id),
            "applicant": {
                "id": str(applicant.id),
                "first_name": applicant.first_name,
                "last_name": applicant.last_name,
                "email": applicant.email,
                "phone": applicant.phone,
                "cv_url": applicant.cv_url,
                "nrc_document_url": applicant.nrc_document_url
            } if applicant else None,
            "position": {
                "id": str(position.id),
                "title": position.title,
                "department": position.department
            } if position else None,
            "status": app.status,
            "cover_message": app.cover_message,
            "admin_notes": app.admin_notes,
            "created_at": app.created_at.isoformat() if app.created_at else None
        })

    return result


@router.put("/admin/applications/{application_id}")
async def update_application_status(
    application_id: UUID,
    status: Optional[str] = None,
    admin_notes: Optional[str] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Update application status (admin only)."""
    application = db.query(JobApplication).filter(JobApplication.id == application_id).first()

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    valid_statuses = ["pending", "reviewing", "shortlisted", "interviewed", "offered", "rejected", "withdrawn"]

    if status:
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")
        application.status = status

    if admin_notes is not None:
        application.admin_notes = admin_notes

    application.reviewed_by = current_user.id
    application.reviewed_at = datetime.utcnow()

    db.commit()

    return {"message": "Application updated successfully"}
