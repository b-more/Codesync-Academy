from .auth import router as auth_router
from .users import router as users_router
from .courses import router as courses_router
from .applications import router as applications_router
from .enrollments import router as enrollments_router
from .quizzes import router as quizzes_router
from .assignments import router as assignments_router
from .attendance import router as attendance_router
from .payments import router as payments_router
from .reports import router as reports_router
from .settings import router as settings_router
from .notifications import router as notifications_router
from .gamification import router as gamification_router
from .schedules import router as schedules_router
from .audit import router as audit_router
from .instructors import router as instructors_router
from .careers import router as careers_router
from .practical_exercises import router as practical_exercises_router
from .ca_score import router as ca_score_router
from .fees import router as fees_router
from .expenses import router as expenses_router
from .students import router as students_router

__all__ = [
    "auth_router",
    "users_router",
    "courses_router",
    "applications_router",
    "enrollments_router",
    "quizzes_router",
    "assignments_router",
    "attendance_router",
    "payments_router",
    "reports_router",
    "settings_router",
    "notifications_router",
    "gamification_router",
    "schedules_router",
    "audit_router",
    "instructors_router",
    "careers_router",
    "practical_exercises_router",
    "ca_score_router",
    "fees_router",
    "expenses_router",
    "students_router"
]
