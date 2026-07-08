from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import os
import aiofiles
import json
from slugify import slugify

from ..database import get_db
from ..models import Instructor, User
from ..middleware.auth import get_current_active_user, require_roles
from ..config import settings

router = APIRouter(prefix="/api/v1/instructors", tags=["Instructors"])


@router.get("/", response_model=None)
async def list_instructors(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """List all instructors (public endpoint)."""
    query = db.query(Instructor)

    if active_only:
        query = query.filter(Instructor.is_active == True)

    instructors = query.order_by(Instructor.display_order, Instructor.name).offset(skip).limit(limit).all()

    result = []
    for inst in instructors:
        result.append({
            "id": str(inst.id),
            "slug": inst.slug,
            "name": inst.name,
            "title": inst.title,
            "specialty": inst.specialty,
            "tagline": inst.tagline,
            "image_url": inst.image_url,
            "years_experience": inst.years_experience,
            "students_trained": inst.students_trained,
            "bio_full": json.loads(inst.bio_full) if inst.bio_full else [],
            "certifications": inst.certifications or [],
            "skills": inst.skills or [],
            "courses_taught": inst.courses_taught or [],
            "quote": inst.quote,
            "linkedin_url": inst.linkedin_url,
            "twitter_url": inst.twitter_url,
            "email": inst.email,
            "display_order": inst.display_order,
            "is_active": inst.is_active
        })

    return result


@router.get("/{slug}")
async def get_instructor(
    slug: str,
    db: Session = Depends(get_db)
):
    """Get instructor by slug (public endpoint)."""
    instructor = db.query(Instructor).filter(Instructor.slug == slug).first()

    if not instructor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instructor not found"
        )

    return {
        "id": str(instructor.id),
        "slug": instructor.slug,
        "name": instructor.name,
        "title": instructor.title,
        "specialty": instructor.specialty,
        "tagline": instructor.tagline,
        "image_url": instructor.image_url,
        "years_experience": instructor.years_experience,
        "students_trained": instructor.students_trained,
        "bio_full": json.loads(instructor.bio_full) if instructor.bio_full else [],
        "certifications": instructor.certifications or [],
        "skills": instructor.skills or [],
        "courses_taught": instructor.courses_taught or [],
        "quote": instructor.quote,
        "linkedin_url": instructor.linkedin_url,
        "twitter_url": instructor.twitter_url,
        "email": instructor.email,
        "display_order": instructor.display_order,
        "is_active": instructor.is_active
    }


@router.get("/by-id/{instructor_id}")
async def get_instructor_by_id(
    instructor_id: UUID,
    db: Session = Depends(get_db)
):
    """Get instructor by ID (for admin)."""
    instructor = db.query(Instructor).filter(Instructor.id == instructor_id).first()

    if not instructor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instructor not found"
        )

    return {
        "id": str(instructor.id),
        "slug": instructor.slug,
        "name": instructor.name,
        "title": instructor.title,
        "specialty": instructor.specialty,
        "tagline": instructor.tagline,
        "image_url": instructor.image_url,
        "years_experience": instructor.years_experience,
        "students_trained": instructor.students_trained,
        "bio_full": json.loads(instructor.bio_full) if instructor.bio_full else [],
        "certifications": instructor.certifications or [],
        "skills": instructor.skills or [],
        "courses_taught": instructor.courses_taught or [],
        "quote": instructor.quote,
        "linkedin_url": instructor.linkedin_url,
        "twitter_url": instructor.twitter_url,
        "email": instructor.email,
        "display_order": instructor.display_order,
        "is_active": instructor.is_active
    }


@router.post("/")
async def create_instructor(
    name: str,
    title: str,
    specialty: Optional[str] = None,
    tagline: Optional[str] = None,
    years_experience: int = 0,
    students_trained: Optional[str] = None,
    bio_full: Optional[str] = None,  # JSON array string
    certifications: Optional[str] = None,  # JSON array string
    skills: Optional[str] = None,  # JSON array string
    courses_taught: Optional[str] = None,  # JSON array string
    quote: Optional[str] = None,
    linkedin_url: Optional[str] = None,
    twitter_url: Optional[str] = None,
    email: Optional[str] = None,
    display_order: int = 0,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Create a new instructor."""
    # Generate slug from name
    base_slug = slugify(name)
    slug = base_slug
    counter = 1
    while db.query(Instructor).filter(Instructor.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    instructor = Instructor(
        slug=slug,
        name=name,
        title=title,
        specialty=specialty,
        tagline=tagline,
        years_experience=years_experience,
        students_trained=students_trained,
        bio_full=bio_full,
        certifications=json.loads(certifications) if certifications else [],
        skills=json.loads(skills) if skills else [],
        courses_taught=json.loads(courses_taught) if courses_taught else [],
        quote=quote,
        linkedin_url=linkedin_url,
        twitter_url=twitter_url,
        email=email,
        display_order=display_order
    )

    db.add(instructor)
    db.commit()
    db.refresh(instructor)

    return {
        "message": "Instructor created successfully",
        "id": str(instructor.id),
        "slug": instructor.slug
    }


@router.put("/{instructor_id}")
async def update_instructor(
    instructor_id: UUID,
    name: Optional[str] = None,
    title: Optional[str] = None,
    specialty: Optional[str] = None,
    tagline: Optional[str] = None,
    years_experience: Optional[int] = None,
    students_trained: Optional[str] = None,
    bio_full: Optional[str] = None,
    certifications: Optional[str] = None,
    skills: Optional[str] = None,
    courses_taught: Optional[str] = None,
    quote: Optional[str] = None,
    linkedin_url: Optional[str] = None,
    twitter_url: Optional[str] = None,
    email: Optional[str] = None,
    display_order: Optional[int] = None,
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Update an instructor."""
    instructor = db.query(Instructor).filter(Instructor.id == instructor_id).first()

    if not instructor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instructor not found"
        )

    if name is not None:
        instructor.name = name
        # Update slug if name changes
        base_slug = slugify(name)
        slug = base_slug
        counter = 1
        while db.query(Instructor).filter(Instructor.slug == slug, Instructor.id != instructor_id).first():
            slug = f"{base_slug}-{counter}"
            counter += 1
        instructor.slug = slug

    if title is not None:
        instructor.title = title
    if specialty is not None:
        instructor.specialty = specialty
    if tagline is not None:
        instructor.tagline = tagline
    if years_experience is not None:
        instructor.years_experience = years_experience
    if students_trained is not None:
        instructor.students_trained = students_trained
    if bio_full is not None:
        instructor.bio_full = bio_full
    if certifications is not None:
        instructor.certifications = json.loads(certifications) if certifications else []
    if skills is not None:
        instructor.skills = json.loads(skills) if skills else []
    if courses_taught is not None:
        instructor.courses_taught = json.loads(courses_taught) if courses_taught else []
    if quote is not None:
        instructor.quote = quote
    if linkedin_url is not None:
        instructor.linkedin_url = linkedin_url
    if twitter_url is not None:
        instructor.twitter_url = twitter_url
    if email is not None:
        instructor.email = email
    if display_order is not None:
        instructor.display_order = display_order
    if is_active is not None:
        instructor.is_active = is_active

    db.commit()
    db.refresh(instructor)

    return {
        "message": "Instructor updated successfully",
        "id": str(instructor.id)
    }


@router.post("/{instructor_id}/image")
async def upload_instructor_image(
    instructor_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Upload instructor profile image."""
    instructor = db.query(Instructor).filter(Instructor.id == instructor_id).first()

    if not instructor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instructor not found"
        )

    # Validate file type
    allowed_types = ['image/jpeg', 'image/png', 'image/webp', 'image/jpg']
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Allowed: JPG, PNG, WEBP"
        )

    # Create directory
    instructors_dir = os.path.join(settings.UPLOAD_DIR, "instructors")
    os.makedirs(instructors_dir, exist_ok=True)

    # Save file
    ext = file.filename.split(".")[-1].lower() if "." in file.filename else "jpg"
    filename = f"{instructor_id}.{ext}"
    filepath = os.path.join(instructors_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    # Update instructor
    instructor.image_url = f"/uploads/instructors/{filename}"
    db.commit()

    return {
        "message": "Image uploaded successfully",
        "url": instructor.image_url
    }


@router.delete("/{instructor_id}")
async def delete_instructor(
    instructor_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Delete an instructor."""
    instructor = db.query(Instructor).filter(Instructor.id == instructor_id).first()

    if not instructor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Instructor not found"
        )

    db.delete(instructor)
    db.commit()

    return {"message": "Instructor deleted successfully"}
