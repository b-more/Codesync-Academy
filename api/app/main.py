from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import os

from .database import engine, Base, SessionLocal
from .models import Role, User, CourseCategory
from .utils.security import get_password_hash
from .config import settings
from .routers import (
    auth_router, users_router, courses_router,
    applications_router, enrollments_router, quizzes_router,
    assignments_router, attendance_router, payments_router,
    reports_router, settings_router, notifications_router,
    gamification_router, schedules_router, audit_router, instructors_router,
    careers_router, practical_exercises_router, ca_score_router, fees_router,
    expenses_router, students_router
)
from .seed_data import seed_sample_courses

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db():
    """Initialize database with default data"""
    db = SessionLocal()
    try:
        # Create tables
        Base.metadata.create_all(bind=engine)

        # Check if roles exist
        existing_roles = db.query(Role).first()
        if not existing_roles:
            # Create default roles
            roles = [
                Role(name="superuser", description="Full system access", permissions={"all": True}),
                Role(name="admin", description="Administrative access", permissions={"admin": True}),
                Role(name="business_manager", description="Business reports and analytics", permissions={"reports": True}),
                Role(name="accountant", description="Financial management", permissions={"payments": True}),
                Role(name="supervisor", description="Course supervision", permissions={"courses": True}),
                Role(name="lecturer", description="Teaching and course management", permissions={"teaching": True}),
                Role(name="student", description="Student access", permissions={"learning": True}),
            ]
            for role in roles:
                db.add(role)
            db.commit()
            logger.info("Default roles created")

        # Check if superuser exists
        superuser = db.query(User).join(User.roles).filter(Role.name == "superuser").first()
        if not superuser:
            # Create default superuser
            superuser = User(
                email="admin@codesync.co.zm",
                password_hash=get_password_hash("Admin@123"),
                first_name="System",
                last_name="Administrator",
                is_active=True,
                is_verified=True,
                must_change_password=True
            )
            db.add(superuser)
            db.flush()

            # Assign superuser role
            su_role = db.query(Role).filter(Role.name == "superuser").first()
            from .models import UserRole
            user_role = UserRole(user_id=superuser.id, role_id=su_role.id)
            db.add(user_role)
            db.commit()
            logger.info(f"Default superuser created: admin@codesync.co.zm")

        # Check if categories exist
        existing_categories = db.query(CourseCategory).first()
        if not existing_categories:
            categories = [
                CourseCategory(name="Programming", slug="programming", description="Programming and software development courses", icon="code"),
                CourseCategory(name="Web Development", slug="web-development", description="Web development and design courses", icon="globe"),
                CourseCategory(name="Data Science", slug="data-science", description="Data science and analytics courses", icon="chart-bar"),
                CourseCategory(name="Cybersecurity", slug="cybersecurity", description="Cybersecurity and ethical hacking courses", icon="shield"),
                CourseCategory(name="Cloud Computing", slug="cloud-computing", description="Cloud platforms and services courses", icon="cloud"),
                CourseCategory(name="Mobile Development", slug="mobile-development", description="Mobile app development courses", icon="mobile"),
                CourseCategory(name="Database", slug="database", description="Database management and administration", icon="database"),
                CourseCategory(name="DevOps", slug="devops", description="DevOps and CI/CD courses", icon="cogs"),
            ]
            for category in categories:
                db.add(category)
            db.commit()
            logger.info("Default categories created")

        # Seed sample courses
        seed_sample_courses(db)

    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        db.rollback()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting CodeSync Academy API...")
    init_db()

    # Create uploads directory structure
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "materials"), exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "thumbnails"), exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "assignments"), exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "courses"), exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "instructors"), exist_ok=True)
    logger.info(f"Uploads directory ready: {settings.UPLOAD_DIR}")

    yield

    # Shutdown
    logger.info("Shutting down CodeSync Academy API...")


app = FastAPI(
    title="CodeSync Academy API",
    description="Learning Management System API for CodeSync Technologies",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads directory exists before mounting
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

# Mount static files for uploads
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Include routers
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(courses_router)
app.include_router(applications_router)
app.include_router(enrollments_router)
app.include_router(quizzes_router)
app.include_router(assignments_router)
app.include_router(attendance_router)
app.include_router(payments_router)
app.include_router(reports_router)
app.include_router(settings_router)
app.include_router(notifications_router)
app.include_router(gamification_router)
app.include_router(schedules_router)
app.include_router(audit_router)
app.include_router(instructors_router)
app.include_router(careers_router)
app.include_router(practical_exercises_router)
app.include_router(ca_score_router)
app.include_router(fees_router)
app.include_router(expenses_router)
app.include_router(students_router)


@app.get("/")
async def root():
    return {
        "name": "CodeSync Academy API",
        "version": "1.0.0",
        "status": "running",
        "tagline": "Transforming Zambia's Digital Future"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )
