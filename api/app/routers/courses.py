from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import os
import aiofiles
from slugify import slugify

from ..database import get_db
from ..models import Course, CourseCategory, Module, Lesson, CourseLecturer, User, LessonMaterial, Quiz, QuizQuestion
from ..schemas.course import (
    CourseCreate, CourseUpdate, CourseResponse, CourseListResponse,
    CategoryCreate, CategoryResponse,
    ModuleCreate, ModuleResponse,
    LessonCreate, LessonResponse
)
from ..middleware.auth import get_current_active_user, require_roles
from ..config import settings

router = APIRouter(prefix="/api/v1/courses", tags=["Courses"])


# Categories
@router.get("/categories", response_model=List[CategoryResponse])
async def list_categories(
    db: Session = Depends(get_db)
):
    categories = db.query(CourseCategory).filter(
        CourseCategory.is_active == True
    ).order_by(CourseCategory.name).all()

    # Build response with course count
    result = []
    for cat in categories:
        cat_data = CategoryResponse.model_validate(cat)
        # Count courses in this category
        cat_data.course_count = db.query(Course).filter(Course.category_id == cat.id).count()
        result.append(cat_data)
    return result


@router.post("/categories", response_model=CategoryResponse)
async def create_category(
    category_data: CategoryCreate,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    category = CourseCategory(**category_data.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return CategoryResponse.model_validate(category)


# Courses
@router.get("/", response_model=List[CourseListResponse])
async def list_courses(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    category_id: Optional[UUID] = None,
    difficulty: Optional[str] = None,
    search: Optional[str] = None,
    is_published: Optional[str] = Query("true"),  # Changed to string to handle 'false' properly
    db: Session = Depends(get_db)
):
    query = db.query(Course)

    # Only filter by published status if explicitly set to 'true'
    if is_published and is_published.lower() == 'true':
        query = query.filter(Course.is_published == True)

    if category_id:
        query = query.filter(Course.category_id == category_id)

    if difficulty:
        query = query.filter(Course.difficulty_level == difficulty)

    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            (Course.title.ilike(search_filter)) |
            (Course.short_description.ilike(search_filter))
        )

    courses = query.order_by(Course.created_at.desc()).offset(skip).limit(limit).all()
    return [CourseListResponse.model_validate(course) for course in courses]


@router.get("/featured", response_model=List[CourseListResponse])
async def get_featured_courses(
    limit: int = Query(6, ge=1, le=20),
    db: Session = Depends(get_db)
):
    courses = db.query(Course).filter(
        Course.is_published == True,
        Course.is_featured == True
    ).order_by(Course.created_at.desc()).limit(limit).all()
    return [CourseListResponse.model_validate(course) for course in courses]


@router.get("/by-id/{course_id}", response_model=CourseResponse)
async def get_course_by_id(
    course_id: UUID,
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )
    return CourseResponse.model_validate(course)


@router.get("/{slug}", response_model=CourseResponse)
async def get_course(
    slug: str,
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.slug == slug).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )
    return CourseResponse.model_validate(course)


@router.post("/upload-image")
async def upload_course_image(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
):
    """Upload a course thumbnail image."""
    import uuid

    # Validate file type
    allowed_types = ['image/jpeg', 'image/png', 'image/webp', 'image/jpg']
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Allowed: JPG, PNG, WEBP"
        )

    # Validate file size (5MB max)
    contents = await file.read()
    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size must be less than 5MB"
        )

    # Generate unique filename
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else 'jpg'
    filename = f"course_{uuid.uuid4().hex[:12]}.{ext}"

    # Save to uploads directory
    upload_dir = os.path.join(settings.UPLOAD_DIR, 'courses')
    os.makedirs(upload_dir, exist_ok=True)

    filepath = os.path.join(upload_dir, filename)
    async with aiofiles.open(filepath, 'wb') as f:
        await f.write(contents)

    # Return the URL path
    url = f"/uploads/courses/{filename}"

    return {
        "message": "Image uploaded successfully",
        "filename": filename,
        "url": url
    }


@router.post("/", response_model=CourseResponse)
async def create_course(
    course_data: CourseCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    # Check slug uniqueness
    existing = db.query(Course).filter(Course.slug == course_data.slug).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Course slug already exists"
        )

    course = Course(
        **course_data.model_dump(),
        created_by=current_user.id
    )
    db.add(course)
    db.commit()
    db.refresh(course)

    return CourseResponse.model_validate(course)


@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: UUID,
    course_data: CourseUpdate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    # Check if user is lecturer for this course or admin
    user_roles = [role.name for role in current_user.roles]
    if "lecturer" in user_roles and "admin" not in user_roles and "superuser" not in user_roles:
        is_lecturer = db.query(CourseLecturer).filter(
            CourseLecturer.course_id == course_id,
            CourseLecturer.lecturer_id == current_user.id
        ).first()
        if not is_lecturer:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to edit this course"
            )

    update_data = course_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(course, field, value)

    db.commit()
    db.refresh(course)

    return CourseResponse.model_validate(course)


@router.delete("/{course_id}")
async def delete_course(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    db.delete(course)
    db.commit()

    return {"message": "Course deleted successfully"}


@router.post("/{course_id}/publish")
async def publish_course(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    course.is_published = True
    course.approval_status = "approved"
    course.approved_by = current_user.id
    db.commit()

    return {"message": "Course published successfully"}


@router.post("/{course_id}/unpublish")
async def unpublish_course(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    course.is_published = False
    db.commit()

    return {"message": "Course unpublished successfully"}


@router.post("/{course_id}/thumbnail")
async def upload_thumbnail(
    course_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    thumbnails_dir = os.path.join(settings.UPLOAD_DIR, "thumbnails")
    os.makedirs(thumbnails_dir, exist_ok=True)

    ext = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    filename = f"{course_id}.{ext}"
    filepath = os.path.join(thumbnails_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    course.thumbnail = f"/uploads/thumbnails/{filename}"
    db.commit()

    return {"message": "Thumbnail uploaded successfully", "url": course.thumbnail}


# Modules
@router.get("/{course_id}/curriculum", response_model=List[ModuleResponse])
async def get_course_curriculum(
    course_id: UUID,
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    modules = db.query(Module).filter(
        Module.course_id == course_id
    ).order_by(Module.order_index).all()

    results = []
    for module in modules:
        mod_data = ModuleResponse.model_validate(module)

        # Attach module test info if require_module_test is set
        if module.require_module_test:
            module_test = db.query(Quiz).filter(
                Quiz.module_id == module.id,
                Quiz.quiz_type == "module",
                Quiz.is_active == True
            ).first()
            if module_test:
                from ..schemas.course import ModuleTestInfo
                mod_data.module_test = ModuleTestInfo(
                    id=module_test.id,
                    title=module_test.title,
                    passing_score=module_test.passing_score,
                    max_attempts=module_test.max_attempts,
                    time_limit_minutes=module_test.time_limit_minutes,
                    question_count=len(module_test.questions)
                )

        results.append(mod_data)

    return results


@router.post("/{course_id}/modules", response_model=ModuleResponse)
async def create_module(
    course_id: UUID,
    module_data: ModuleCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    module = Module(
        course_id=course_id,
        **module_data.model_dump()
    )
    db.add(module)
    db.commit()
    db.refresh(module)

    return ModuleResponse.model_validate(module)


@router.put("/{course_id}/modules/{module_id}", response_model=ModuleResponse)
async def update_module(
    course_id: UUID,
    module_id: UUID,
    module_data: ModuleCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    module = db.query(Module).filter(
        Module.id == module_id,
        Module.course_id == course_id
    ).first()

    if not module:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Module not found"
        )

    update_data = module_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(module, field, value)

    db.commit()
    db.refresh(module)

    return ModuleResponse.model_validate(module)


@router.post("/{course_id}/modules/{module_id}/unlock")
async def unlock_module(
    course_id: UUID,
    module_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    module = db.query(Module).filter(
        Module.id == module_id,
        Module.course_id == course_id
    ).first()

    if not module:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Module not found"
        )

    module.is_locked = False
    # Also unlock all lessons in this module
    db.query(Lesson).filter(Lesson.module_id == module_id).update({"is_locked": False})
    db.commit()

    return {"message": "Module unlocked successfully"}


# Lessons
@router.post("/{course_id}/modules/{module_id}/lessons", response_model=LessonResponse)
async def create_lesson(
    course_id: UUID,
    module_id: UUID,
    lesson_data: LessonCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    module = db.query(Module).filter(
        Module.id == module_id,
        Module.course_id == course_id
    ).first()

    if not module:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Module not found"
        )

    lesson = Lesson(
        module_id=module_id,
        **lesson_data.model_dump()
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    return LessonResponse.model_validate(lesson)


@router.post("/{course_id}/modules/{module_id}/lessons/{lesson_id}/content")
async def upload_lesson_content(
    course_id: UUID,
    module_id: UUID,
    lesson_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    lesson = db.query(Lesson).filter(
        Lesson.id == lesson_id,
        Lesson.module_id == module_id
    ).first()

    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Determine content type from file
    content_type_map = {
        "video/mp4": "video",
        "video/webm": "video",
        "application/pdf": "pdf",
        "application/vnd.ms-powerpoint": "pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
        "application/msword": "document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "document"
    }

    content_dir = os.path.join(settings.UPLOAD_DIR, "content", str(course_id))
    os.makedirs(content_dir, exist_ok=True)

    ext = file.filename.split(".")[-1] if "." in file.filename else "bin"
    filename = f"{lesson_id}.{ext}"
    filepath = os.path.join(content_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    lesson.content_url = f"/uploads/content/{course_id}/{filename}"
    lesson.content_type = content_type_map.get(file.content_type, "document")
    db.commit()

    return {"message": "Content uploaded successfully", "url": lesson.content_url}


@router.post("/lessons/{lesson_id}/content/upload")
async def upload_lesson_content_simple(
    lesson_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Simplified endpoint for lesson content upload - derives course_id from lesson's module."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()

    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Get the course_id from the module
    module = db.query(Module).filter(Module.id == lesson.module_id).first()
    if not module:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Module not found"
        )
    course_id = module.course_id

    # Determine content type from file
    content_type_map = {
        "video/mp4": "video",
        "video/webm": "video",
        "video/quicktime": "video",
        "video/x-msvideo": "video",
        "application/pdf": "pdf",
        "application/vnd.ms-powerpoint": "pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
        "application/msword": "document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "document"
    }

    content_dir = os.path.join(settings.UPLOAD_DIR, "content", str(course_id))
    os.makedirs(content_dir, exist_ok=True)

    ext = file.filename.split(".")[-1] if "." in file.filename else "bin"
    filename = f"{lesson_id}.{ext}"
    filepath = os.path.join(content_dir, filename)

    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    lesson.content_url = f"/uploads/content/{course_id}/{filename}"
    lesson.content_type = content_type_map.get(file.content_type, "document")
    db.commit()

    return {"message": "Content uploaded successfully", "url": lesson.content_url, "content_type": lesson.content_type}


@router.get("/lessons/{lesson_id}")
async def get_lesson_by_id(
    lesson_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get lesson details by ID."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()

    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    return LessonResponse.model_validate(lesson)


# Lecturers
@router.post("/{course_id}/lecturers/{lecturer_id}")
async def assign_lecturer(
    course_id: UUID,
    lecturer_id: UUID,
    is_primary: bool = False,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    lecturer = db.query(User).filter(User.id == lecturer_id).first()
    if not lecturer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lecturer not found"
        )

    # Check if already assigned
    existing = db.query(CourseLecturer).filter(
        CourseLecturer.course_id == course_id,
        CourseLecturer.lecturer_id == lecturer_id
    ).first()

    if existing:
        existing.is_primary = is_primary
    else:
        course_lecturer = CourseLecturer(
            course_id=course_id,
            lecturer_id=lecturer_id,
            is_primary=is_primary
        )
        db.add(course_lecturer)

    db.commit()

    return {"message": "Lecturer assigned successfully"}


@router.delete("/{course_id}/lecturers/{lecturer_id}")
async def remove_lecturer(
    course_id: UUID,
    lecturer_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    result = db.query(CourseLecturer).filter(
        CourseLecturer.course_id == course_id,
        CourseLecturer.lecturer_id == lecturer_id
    ).delete()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lecturer assignment not found"
        )

    db.commit()

    return {"message": "Lecturer removed successfully"}


# Lesson Management
@router.get("/lessons/{lesson_id}")
async def get_lesson(
    lesson_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get lesson details including materials and quiz."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Get materials
    materials = db.query(LessonMaterial).filter(
        LessonMaterial.lesson_id == lesson_id
    ).order_by(LessonMaterial.order_index).all()

    # Get quiz for this lesson
    quiz = db.query(Quiz).filter(Quiz.lesson_id == lesson_id, Quiz.is_active == True).first()

    # Get quiz questions if quiz exists
    quiz_data = None
    if quiz:
        questions = db.query(QuizQuestion).filter(
            QuizQuestion.quiz_id == quiz.id
        ).order_by(QuizQuestion.order_index).all()

        quiz_data = {
            "id": str(quiz.id),
            "title": quiz.title,
            "description": quiz.description,
            "time_limit_minutes": quiz.time_limit_minutes,
            "passing_score": quiz.passing_score,
            "max_attempts": quiz.max_attempts,
            "quiz_type": quiz.quiz_type,
            "shuffle_questions": quiz.shuffle_questions,
            "show_correct_answers": quiz.show_correct_answers,
            "is_active": quiz.is_active,
            "questions": [{
                "id": str(q.id),
                "question_text": q.question_text,
                "question_type": q.question_type,
                "options": q.options,
                "correct_answer": q.correct_answer,
                "explanation": q.explanation,
                "points": q.points,
                "order_index": q.order_index
            } for q in questions]
        }

    return {
        "id": str(lesson.id),
        "module_id": str(lesson.module_id),
        "title": lesson.title,
        "description": lesson.description,
        "content_type": lesson.content_type,
        "content_url": lesson.content_url,
        "content_text": lesson.content_text,
        "duration_minutes": lesson.duration_minutes,
        "order_index": lesson.order_index,
        "is_locked": lesson.is_locked,
        "is_preview": lesson.is_preview,
        "materials": [{
            "id": str(m.id),
            "title": m.title,
            "description": m.description,
            "file_type": m.file_type,
            "file_url": m.file_url,
            "file_size_bytes": m.file_size_bytes,
            "order_index": m.order_index,
            "is_required": m.is_required
        } for m in materials],
        "quiz": quiz_data
    }


@router.put("/lessons/{lesson_id}")
async def update_lesson(
    lesson_id: UUID,
    title: Optional[str] = None,
    description: Optional[str] = None,
    content_type: Optional[str] = None,
    content_url: Optional[str] = None,
    content_text: Optional[str] = None,
    duration_minutes: Optional[int] = None,
    order_index: Optional[int] = None,
    is_locked: Optional[bool] = None,
    is_preview: Optional[bool] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update lesson details."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    if title is not None:
        lesson.title = title
    if description is not None:
        lesson.description = description
    if content_type is not None:
        lesson.content_type = content_type
    if content_url is not None:
        lesson.content_url = content_url
    if content_text is not None:
        lesson.content_text = content_text
    if duration_minutes is not None:
        lesson.duration_minutes = duration_minutes
    if order_index is not None:
        lesson.order_index = order_index
    if is_locked is not None:
        lesson.is_locked = is_locked
    if is_preview is not None:
        lesson.is_preview = is_preview

    db.commit()
    db.refresh(lesson)

    return {"message": "Lesson updated successfully", "id": str(lesson.id)}


@router.delete("/lessons/{lesson_id}")
async def delete_lesson(
    lesson_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    """Delete a lesson."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    db.delete(lesson)
    db.commit()

    return {"message": "Lesson deleted successfully"}


# Lesson Materials Management
@router.get("/lessons/{lesson_id}/materials")
async def get_lesson_materials(
    lesson_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Get all materials for a lesson."""
    materials = db.query(LessonMaterial).filter(
        LessonMaterial.lesson_id == lesson_id
    ).order_by(LessonMaterial.order_index).all()

    return [{
        "id": str(m.id),
        "lesson_id": str(m.lesson_id),
        "title": m.title,
        "description": m.description,
        "file_type": m.file_type,
        "file_url": m.file_url,
        "file_size_bytes": m.file_size_bytes,
        "order_index": m.order_index,
        "is_required": m.is_required
    } for m in materials]


@router.post("/lessons/{lesson_id}/materials")
async def create_lesson_material(
    lesson_id: UUID,
    title: str,
    file_url: str,
    description: Optional[str] = None,
    file_type: Optional[str] = None,
    file_size_bytes: Optional[int] = None,
    order_index: int = 0,
    is_required: bool = False,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Create a new material for a lesson."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    material = LessonMaterial(
        lesson_id=lesson_id,
        title=title,
        description=description,
        file_type=file_type,
        file_url=file_url,
        file_size_bytes=file_size_bytes,
        order_index=order_index,
        is_required=is_required
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    return {
        "message": "Material created successfully",
        "id": str(material.id)
    }


@router.post("/lessons/{lesson_id}/materials/upload")
async def upload_lesson_material(
    lesson_id: UUID,
    title: str,
    file: UploadFile = File(...),
    description: Optional[str] = None,
    is_required: bool = False,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Upload a material file for a lesson."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )

    # Create materials directory
    materials_dir = os.path.join(settings.UPLOAD_DIR, "materials", str(lesson_id))
    os.makedirs(materials_dir, exist_ok=True)

    # Get file extension and determine type
    ext = file.filename.split(".")[-1].lower() if "." in file.filename else "bin"
    file_type_map = {
        "pdf": "pdf",
        "doc": "doc",
        "docx": "docx",
        "xls": "xls",
        "xlsx": "xlsx",
        "ppt": "ppt",
        "pptx": "pptx",
        "zip": "zip",
        "rar": "rar",
        "txt": "txt",
        "mp4": "video",
        "mp3": "audio"
    }
    file_type = file_type_map.get(ext, ext)

    # Generate unique filename
    import uuid as uuid_module
    filename = f"{uuid_module.uuid4()}.{ext}"
    filepath = os.path.join(materials_dir, filename)

    # Save file
    async with aiofiles.open(filepath, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)
        file_size = len(content)

    # Get current max order_index
    max_order = db.query(LessonMaterial).filter(
        LessonMaterial.lesson_id == lesson_id
    ).count()

    # Create material record
    material = LessonMaterial(
        lesson_id=lesson_id,
        title=title,
        description=description,
        file_type=file_type,
        file_url=f"/uploads/materials/{lesson_id}/{filename}",
        file_size_bytes=file_size,
        order_index=max_order,
        is_required=is_required
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    return {
        "message": "Material uploaded successfully",
        "id": str(material.id),
        "file_url": material.file_url
    }


@router.put("/materials/{material_id}")
async def update_material(
    material_id: UUID,
    title: Optional[str] = None,
    description: Optional[str] = None,
    order_index: Optional[int] = None,
    is_required: Optional[bool] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update a material."""
    material = db.query(LessonMaterial).filter(LessonMaterial.id == material_id).first()
    if not material:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found"
        )

    if title is not None:
        material.title = title
    if description is not None:
        material.description = description
    if order_index is not None:
        material.order_index = order_index
    if is_required is not None:
        material.is_required = is_required

    db.commit()

    return {"message": "Material updated successfully"}


@router.delete("/materials/{material_id}")
async def delete_material(
    material_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Delete a material."""
    material = db.query(LessonMaterial).filter(LessonMaterial.id == material_id).first()
    if not material:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Material not found"
        )

    # Optionally delete the file from disk
    if material.file_url and material.file_url.startswith("/uploads/"):
        file_path = os.path.join(settings.UPLOAD_DIR, material.file_url.replace("/uploads/", ""))
        if os.path.exists(file_path):
            os.remove(file_path)

    db.delete(material)
    db.commit()

    return {"message": "Material deleted successfully"}
