"""
Comprehensive Students API Router
Handles student journey from application to certification
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import Optional, List
from uuid import UUID
from datetime import date, datetime, timedelta
from decimal import Decimal

from ..database import get_db
from ..models import (
    User, Role, UserRole, CourseApplication, Course, Enrollment,
    StudentProgress, QuizAttempt, StudentFeeAccount, Payment,
    Certificate, UserGamification, StudentCAScore, Attendance
)
from ..middleware.auth import get_current_user, get_current_active_user

router = APIRouter(prefix="/api/v1/students", tags=["students"])


@router.get("/comprehensive")
async def get_comprehensive_students(
    search: Optional[str] = None,
    course_id: Optional[UUID] = None,
    enrollment_status: Optional[str] = None,
    fee_status: Optional[str] = None,
    limit: int = Query(50, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get comprehensive student list with full journey data.
    """
    # Get student role
    student_role = db.query(Role).filter(Role.name == "student").first()
    if not student_role:
        return {"total": 0, "offset": offset, "limit": limit, "students": []}

    # Base query - users with student role (explicit join condition)
    query = db.query(User).join(
        UserRole, User.id == UserRole.user_id
    ).filter(UserRole.role_id == student_role.id)

    # Search filter
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                User.first_name.ilike(search_term),
                User.last_name.ilike(search_term),
                User.email.ilike(search_term),
                User.phone.ilike(search_term)
            )
        )

    total_count = query.count()
    students = query.order_by(User.created_at.desc()).offset(offset).limit(limit).all()

    result = []
    for student in students:
        # Get enrollments
        enrollments_query = db.query(Enrollment).filter(Enrollment.user_id == student.id)

        if course_id:
            enrollments_query = enrollments_query.filter(Enrollment.course_id == course_id)
        if enrollment_status:
            enrollments_query = enrollments_query.filter(Enrollment.status == enrollment_status)

        enrollments = enrollments_query.all()

        enrollments_data = []
        total_fees = 0
        total_paid = 0
        total_balance = 0

        for enrollment in enrollments:
            # Get course info
            course = db.query(Course).filter(Course.id == enrollment.course_id).first()

            # Get fee account
            fee_account = db.query(StudentFeeAccount).filter(
                StudentFeeAccount.enrollment_id == enrollment.id
            ).first()

            # Filter by fee status if specified
            if fee_status and fee_account:
                if fee_account.status != fee_status:
                    continue
            elif fee_status and not fee_account:
                continue

            # Get CA score
            ca_score = db.query(StudentCAScore).filter(
                StudentCAScore.enrollment_id == enrollment.id
            ).first()

            # Get certificate
            certificate = db.query(Certificate).filter(
                Certificate.enrollment_id == enrollment.id
            ).first()

            # Get payments count
            payments_count = db.query(Payment).filter(
                Payment.enrollment_id == enrollment.id
            ).count()

            enrollment_data = {
                "id": str(enrollment.id),
                "course": {
                    "id": str(course.id) if course else None,
                    "title": course.title if course else "Unknown Course",
                    "code": course.slug if course else None,
                    "duration_weeks": course.duration_weeks if course else None,
                    "price": float(course.price or 0) if course else 0
                } if course else None,
                "status": enrollment.status,
                "enrolled_at": enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
                "progress_percentage": enrollment.progress_percentage or 0,
                "fee_account": {
                    "total_fee": float(fee_account.total_fee or 0),
                    "amount_paid": float(fee_account.amount_paid or 0),
                    "balance": float(fee_account.balance or 0),
                    "status": fee_account.status
                } if fee_account else None,
                "grades": {
                    "final_score": float(ca_score.final_grade or 0) if ca_score and ca_score.final_grade else None,
                    "grade_letter": ca_score.grade_letter if ca_score else None
                } if ca_score else None,
                "certificate": {
                    "certificate_number": certificate.certificate_number
                } if certificate else None,
                "payments_count": payments_count
            }
            enrollments_data.append(enrollment_data)

            if fee_account:
                total_fees += float(fee_account.total_fee or 0)
                total_paid += float(fee_account.amount_paid or 0)
                total_balance += float(fee_account.balance or 0)

        # Skip if filtering by course/fee_status and no matching enrollments
        if (course_id or fee_status) and not enrollments_data:
            continue

        student_data = {
            "id": str(student.id),
            "first_name": student.first_name,
            "last_name": student.last_name,
            "full_name": f"{student.first_name} {student.last_name}",
            "email": student.email,
            "phone": student.phone,
            "national_id": student.national_id,
            "is_active": student.is_active,
            "created_at": student.created_at.isoformat() if student.created_at else None,
            "enrollments_count": len(enrollments_data),
            "enrollments": enrollments_data,
            "summary": {
                "total_fees": total_fees,
                "total_paid": total_paid,
                "total_balance": total_balance,
                "courses_enrolled": len(enrollments_data),
                "courses_completed": sum(1 for e in enrollments_data if e["status"] == "completed"),
                "certificates_earned": sum(1 for e in enrollments_data if e.get("certificate")),
                "has_outstanding_fees": total_balance > 0
            }
        }
        result.append(student_data)

    return {
        "total": total_count,
        "offset": offset,
        "limit": limit,
        "students": result
    }


@router.get("/comprehensive/{student_id}")
async def get_student_detail(
    student_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get complete student profile with full journey details."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    enrollments = db.query(Enrollment).filter(Enrollment.user_id == student_id).all()

    enrollments_data = []
    total_fees = 0
    total_paid = 0

    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        fee_account = db.query(StudentFeeAccount).filter(
            StudentFeeAccount.enrollment_id == enrollment.id
        ).first()
        ca_score = db.query(StudentCAScore).filter(
            StudentCAScore.enrollment_id == enrollment.id
        ).first()
        certificate = db.query(Certificate).filter(
            Certificate.enrollment_id == enrollment.id
        ).first()

        # Get payments
        payments = db.query(Payment).filter(
            Payment.enrollment_id == enrollment.id
        ).order_by(Payment.payment_date.desc()).all()

        # Get quiz attempts
        quiz_attempts = db.query(QuizAttempt).filter(
            QuizAttempt.enrollment_id == enrollment.id
        ).all()

        enrollment_data = {
            "id": str(enrollment.id),
            "course": {
                "id": str(course.id) if course else None,
                "title": course.title if course else "Unknown",
                "code": course.slug if course else None,
                "duration_weeks": course.duration_weeks if course else None,
                "price": float(course.price or 0) if course else 0
            } if course else None,
            "status": enrollment.status,
            "enrolled_at": enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
            "completed_at": enrollment.completed_at.isoformat() if enrollment.completed_at else None,
            "progress_percentage": enrollment.progress_percentage or 0,
            "fee_account": {
                "id": str(fee_account.id),
                "total_fee": float(fee_account.total_fee or 0),
                "amount_paid": float(fee_account.amount_paid or 0),
                "balance": float(fee_account.balance or 0),
                "status": fee_account.status,
                "payment_plan": fee_account.payment_plan
            } if fee_account else None,
            "grades": {
                "final_score": float(ca_score.final_grade or 0) if ca_score and ca_score.final_grade else None,
                "grade_letter": ca_score.grade_letter if ca_score else None,
                "passed": ca_score.passed if ca_score else False
            } if ca_score else None,
            "certificate": {
                "id": str(certificate.id),
                "certificate_number": certificate.certificate_number,
                "issue_date": certificate.issue_date.isoformat() if certificate and certificate.issue_date else None
            } if certificate else None,
            "quiz_attempts": [{
                "id": str(q.id),
                "quiz_id": str(q.quiz_id),
                "quiz_title": q.quiz.title if q.quiz else None,
                "quiz_type": q.quiz.quiz_type if q.quiz else None,
                "score": float(q.percentage or 0) if q.percentage else (float(q.score / q.max_score * 100) if q.score and q.max_score else 0),
                "passed": q.passed,
                "completed_at": q.completed_at.isoformat() if q.completed_at else None
            } for q in quiz_attempts[:10]],
            "payments": [{
                "id": str(p.id),
                "amount": float(p.amount or 0),
                "payment_date": p.payment_date.isoformat() if p.payment_date else None,
                "payment_method": p.payment_method,
                "status": p.status,
                "receipt_number": p.receipt_number
            } for p in payments]
        }
        enrollments_data.append(enrollment_data)

        if fee_account:
            total_fees += float(fee_account.total_fee or 0)
            total_paid += float(fee_account.amount_paid or 0)

    return {
        "id": str(student.id),
        "first_name": student.first_name,
        "last_name": student.last_name,
        "full_name": f"{student.first_name} {student.last_name}",
        "email": student.email,
        "phone": student.phone,
        "national_id": student.national_id,
        "date_of_birth": student.date_of_birth.isoformat() if student.date_of_birth else None,
        "gender": student.gender,
        "address": student.address,
        "city": student.city,
        "is_active": student.is_active,
        "is_verified": student.is_verified,
        "created_at": student.created_at.isoformat() if student.created_at else None,
        "enrollments": enrollments_data,
        "summary": {
            "total_fees": total_fees,
            "total_paid": total_paid,
            "total_balance": total_fees - total_paid,
            "courses_enrolled": len(enrollments_data),
            "courses_completed": sum(1 for e in enrollments_data if e["status"] == "completed"),
            "certificates_earned": sum(1 for e in enrollments_data if e.get("certificate"))
        }
    }


@router.get("/{student_id}/statement")
async def get_student_statement(
    student_id: UUID,
    enrollment_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generate a financial statement for a student."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    enrollments_query = db.query(Enrollment).filter(Enrollment.user_id == student_id)
    if enrollment_id:
        enrollments_query = enrollments_query.filter(Enrollment.id == enrollment_id)
    enrollments = enrollments_query.all()

    statement_items = []
    grand_total_fees = 0
    grand_total_paid = 0

    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        fee_account = db.query(StudentFeeAccount).filter(
            StudentFeeAccount.enrollment_id == enrollment.id
        ).first()
        payments = db.query(Payment).filter(
            Payment.enrollment_id == enrollment.id,
            Payment.status == "completed"
        ).order_by(Payment.payment_date).all()

        transactions = []
        running_balance = float(fee_account.total_fee or 0) if fee_account else 0

        # Add fee as first transaction
        if fee_account:
            transactions.append({
                "date": enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
                "description": f"Course Fee - {course.title if course else 'Course'}",
                "debit": float(fee_account.total_fee or 0),
                "credit": 0,
                "balance": running_balance
            })
            grand_total_fees += float(fee_account.total_fee or 0)

        # Add payments
        for payment in payments:
            running_balance -= float(payment.amount or 0)
            transactions.append({
                "date": payment.payment_date.isoformat() if payment.payment_date else None,
                "description": f"Payment - {payment.payment_method or 'N/A'}",
                "debit": 0,
                "credit": float(payment.amount or 0),
                "balance": running_balance
            })
            grand_total_paid += float(payment.amount or 0)

        statement_items.append({
            "course_title": course.title if course else "Unknown Course",
            "enrolled_at": enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
            "total_fee": float(fee_account.total_fee or 0) if fee_account else 0,
            "transactions": transactions,
            "current_balance": running_balance
        })

    return {
        "student": {
            "id": str(student.id),
            "name": f"{student.first_name} {student.last_name}",
            "email": student.email,
            "phone": student.phone
        },
        "statement_date": datetime.now().isoformat(),
        "courses": statement_items,
        "summary": {
            "total_fees": grand_total_fees,
            "total_paid": grand_total_paid,
            "total_balance": grand_total_fees - grand_total_paid
        }
    }


@router.get("/report/summary")
async def get_students_summary_report(
    course_id: Optional[UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get summary report of all students for export."""
    query = db.query(Enrollment)

    if course_id:
        query = query.filter(Enrollment.course_id == course_id)
    if date_from:
        query = query.filter(Enrollment.enrolled_at >= date_from)
    if date_to:
        query = query.filter(Enrollment.enrolled_at <= date_to)

    enrollments = query.all()

    report_data = []
    total_fees = 0
    total_paid = 0

    for enrollment in enrollments:
        student = db.query(User).filter(User.id == enrollment.user_id).first()
        if not student:
            continue

        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        fee_account = db.query(StudentFeeAccount).filter(
            StudentFeeAccount.enrollment_id == enrollment.id
        ).first()
        ca_score = db.query(StudentCAScore).filter(
            StudentCAScore.enrollment_id == enrollment.id
        ).first()
        certificate = db.query(Certificate).filter(
            Certificate.enrollment_id == enrollment.id
        ).first()

        report_row = {
            "student_id": str(student.id),
            "student_name": f"{student.first_name} {student.last_name}",
            "email": student.email,
            "phone": student.phone,
            "national_id": student.national_id,
            "course_title": course.title if course else None,
            "course_code": course.slug if course else None,
            "enrolled_at": enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None,
            "enrollment_status": enrollment.status,
            "progress_percentage": enrollment.progress_percentage or 0,
            "total_fee": float(fee_account.total_fee or 0) if fee_account else 0,
            "amount_paid": float(fee_account.amount_paid or 0) if fee_account else 0,
            "balance": float(fee_account.balance or 0) if fee_account else 0,
            "fee_status": fee_account.status if fee_account else "pending",
            "final_score": float(ca_score.final_grade or 0) if ca_score and ca_score.final_grade else None,
            "grade_letter": ca_score.grade_letter if ca_score else None,
            "passed": ca_score.passed if ca_score else False,
            "certificate_number": certificate.certificate_number if certificate else None,
            "certificate_date": certificate.issue_date.isoformat() if certificate and certificate.issue_date else None
        }
        report_data.append(report_row)

        if fee_account:
            total_fees += float(fee_account.total_fee or 0)
            total_paid += float(fee_account.amount_paid or 0)

    return {
        "report_date": datetime.now().isoformat(),
        "filters": {
            "course_id": str(course_id) if course_id else None,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None
        },
        "students": report_data,
        "summary": {
            "total_students": len(report_data),
            "total_fees": total_fees,
            "total_paid": total_paid,
            "total_balance": total_fees - total_paid,
            "completed": sum(1 for r in report_data if r["enrollment_status"] == "completed"),
            "active": sum(1 for r in report_data if r["enrollment_status"] == "active"),
            "certified": sum(1 for r in report_data if r["certificate_number"]),
            "fully_paid": sum(1 for r in report_data if r["fee_status"] == "paid"),
            "with_balance": sum(1 for r in report_data if r["balance"] > 0)
        }
    }
