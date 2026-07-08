from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from uuid import UUID
from datetime import date, datetime, timedelta
from decimal import Decimal

from ..database import get_db
from ..models import (
    User, Course, Enrollment, Payment, CourseApplication,
    StudentProgress, QuizAttempt, Role
)
from ..schemas.system import DashboardStats, ReportFilters
from ..middleware.auth import get_current_active_user, require_roles

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard_stats(
    current_user: User = Depends(require_roles(["superuser", "admin", "business_manager"])),
    db: Session = Depends(get_db)
):
    # Total students
    student_role = db.query(Role).filter(Role.name == "student").first()
    total_students = 0
    if student_role:
        total_students = db.query(User).join(User.roles).filter(
            Role.name == "student",
            User.is_active == True
        ).count()

    # Total courses
    total_courses = db.query(Course).filter(Course.is_published == True).count()

    # Total enrollments
    total_enrollments = db.query(Enrollment).filter(
        Enrollment.status.in_(["active", "completed"])
    ).count()

    # Total revenue
    total_revenue = db.query(func.sum(Payment.amount)).filter(
        Payment.status == "completed"
    ).scalar() or Decimal(0)

    # Pending applications
    pending_applications = db.query(CourseApplication).filter(
        CourseApplication.status == "pending"
    ).count()

    # Active courses (with enrollments)
    active_courses = db.query(Course).join(Enrollment).filter(
        Course.is_published == True,
        Enrollment.status == "active"
    ).distinct().count()

    return DashboardStats(
        total_students=total_students,
        total_courses=total_courses,
        total_enrollments=total_enrollments,
        total_revenue=total_revenue,
        pending_applications=pending_applications,
        active_courses=active_courses
    )


@router.get("/students")
async def get_student_reports(
    course_id: Optional[UUID] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "business_manager"])),
    db: Session = Depends(get_db)
):
    query = db.query(Enrollment)

    if course_id:
        query = query.filter(Enrollment.course_id == course_id)

    if start_date:
        query = query.filter(Enrollment.enrolled_at >= datetime.combine(start_date, datetime.min.time()))

    if end_date:
        query = query.filter(Enrollment.enrolled_at <= datetime.combine(end_date, datetime.max.time()))

    enrollments = query.all()

    report_data = []
    for enrollment in enrollments:
        user = db.query(User).filter(User.id == enrollment.user_id).first()
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()

        report_data.append({
            "student_id": str(enrollment.user_id),
            "student_name": user.full_name if user else "Unknown",
            "student_email": user.email if user else "",
            "course_id": str(enrollment.course_id),
            "course_name": course.title if course else "Unknown",
            "enrolled_at": enrollment.enrolled_at.isoformat(),
            "status": enrollment.status,
            "progress": enrollment.progress_percentage,
            "completed_at": enrollment.completed_at.isoformat() if enrollment.completed_at else None
        })

    return {
        "total": len(report_data),
        "data": report_data
    }


@router.get("/financial")
async def get_financial_reports(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    group_by: str = Query("day", enum=["day", "week", "month"]),
    current_user: User = Depends(require_roles(["superuser", "admin", "accountant", "business_manager"])),
    db: Session = Depends(get_db)
):
    # Default to last 30 days
    if not start_date:
        start_date = date.today() - timedelta(days=30)
    if not end_date:
        end_date = date.today()

    query = db.query(Payment).filter(
        Payment.status == "completed",
        Payment.payment_date >= datetime.combine(start_date, datetime.min.time()),
        Payment.payment_date <= datetime.combine(end_date, datetime.max.time())
    )

    payments = query.all()

    # Group payments
    grouped_data = {}
    for payment in payments:
        if group_by == "day":
            key = payment.payment_date.strftime("%Y-%m-%d")
        elif group_by == "week":
            key = payment.payment_date.strftime("%Y-W%W")
        else:
            key = payment.payment_date.strftime("%Y-%m")

        if key not in grouped_data:
            grouped_data[key] = {"period": key, "total": Decimal(0), "count": 0}

        grouped_data[key]["total"] += payment.amount
        grouped_data[key]["count"] += 1

    # Summary stats
    total_revenue = sum(p.amount for p in payments)
    total_transactions = len(payments)

    # Revenue by payment method
    by_method = {}
    for payment in payments:
        method = payment.payment_method or "unknown"
        if method not in by_method:
            by_method[method] = Decimal(0)
        by_method[method] += payment.amount

    return {
        "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "summary": {
            "total_revenue": float(total_revenue),
            "total_transactions": total_transactions,
            "average_transaction": float(total_revenue / total_transactions) if total_transactions > 0 else 0
        },
        "by_period": list(grouped_data.values()),
        "by_payment_method": {k: float(v) for k, v in by_method.items()}
    }


@router.get("/courses")
async def get_course_reports(
    current_user: User = Depends(require_roles(["superuser", "admin", "business_manager"])),
    db: Session = Depends(get_db)
):
    courses = db.query(Course).filter(Course.is_published == True).all()

    report_data = []
    for course in courses:
        # Enrollment count
        enrollment_count = db.query(Enrollment).filter(
            Enrollment.course_id == course.id
        ).count()

        # Active students
        active_count = db.query(Enrollment).filter(
            Enrollment.course_id == course.id,
            Enrollment.status == "active"
        ).count()

        # Completed students
        completed_count = db.query(Enrollment).filter(
            Enrollment.course_id == course.id,
            Enrollment.status == "completed"
        ).count()

        # Revenue
        revenue = db.query(func.sum(Payment.amount)).filter(
            Payment.course_id == course.id,
            Payment.status == "completed"
        ).scalar() or Decimal(0)

        # Average progress
        avg_progress = db.query(func.avg(Enrollment.progress_percentage)).filter(
            Enrollment.course_id == course.id
        ).scalar() or 0

        # Completion rate
        completion_rate = (completed_count / enrollment_count * 100) if enrollment_count > 0 else 0

        report_data.append({
            "course_id": str(course.id),
            "course_name": course.title,
            "category": course.category.name if course.category else "Uncategorized",
            "price": float(course.price),
            "total_enrollments": enrollment_count,
            "active_students": active_count,
            "completed_students": completed_count,
            "completion_rate": round(completion_rate, 2),
            "average_progress": round(float(avg_progress), 2),
            "total_revenue": float(revenue)
        })

    # Sort by revenue
    report_data.sort(key=lambda x: x["total_revenue"], reverse=True)

    return {
        "total_courses": len(report_data),
        "data": report_data
    }


@router.get("/enrollments-over-time")
async def get_enrollments_over_time(
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(require_roles(["superuser", "admin", "business_manager"])),
    db: Session = Depends(get_db)
):
    start_date = datetime.now() - timedelta(days=days)

    enrollments = db.query(Enrollment).filter(
        Enrollment.enrolled_at >= start_date
    ).all()

    # Group by date
    by_date = {}
    for enrollment in enrollments:
        date_key = enrollment.enrolled_at.strftime("%Y-%m-%d")
        if date_key not in by_date:
            by_date[date_key] = 0
        by_date[date_key] += 1

    # Fill in missing dates
    result = []
    current = start_date.date()
    end = date.today()
    while current <= end:
        date_key = current.strftime("%Y-%m-%d")
        result.append({
            "date": date_key,
            "enrollments": by_date.get(date_key, 0)
        })
        current += timedelta(days=1)

    return result
