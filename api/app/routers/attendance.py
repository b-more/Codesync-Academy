from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import date

from ..database import get_db
from ..models import Attendance, Enrollment, User, Course, CourseLecturer
from ..schemas.system import AttendanceCreate, AttendanceResponse
from ..middleware.auth import get_current_active_user, require_roles

router = APIRouter(prefix="/api/v1/attendance", tags=["Attendance"])


@router.get("/course/{course_id}", response_model=List[AttendanceResponse])
async def get_course_attendance(
    course_id: UUID,
    session_date: Optional[date] = None,
    user_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    # Check if lecturer is assigned to this course
    user_roles = [role.name for role in current_user.roles]
    if "lecturer" in user_roles and "admin" not in user_roles and "superuser" not in user_roles:
        is_lecturer = db.query(CourseLecturer).filter(
            CourseLecturer.course_id == course_id,
            CourseLecturer.lecturer_id == current_user.id
        ).first()
        if not is_lecturer:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized for this course"
            )

    query = db.query(Attendance).filter(Attendance.course_id == course_id)

    if session_date:
        query = query.filter(Attendance.session_date == session_date)

    if user_id:
        query = query.filter(Attendance.user_id == user_id)

    records = query.order_by(Attendance.session_date.desc()).all()
    return [AttendanceResponse.model_validate(r) for r in records]


@router.post("/course/{course_id}/mark", response_model=List[AttendanceResponse])
async def mark_attendance(
    course_id: UUID,
    attendance_records: List[AttendanceCreate],
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    # Check course exists
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    results = []
    for record in attendance_records:
        # Check if attendance already exists for this date and user
        existing = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == record.user_id,
            Attendance.session_date == record.session_date
        ).first()

        if existing:
            existing.status = record.status
            existing.notes = record.notes
            existing.marked_by = current_user.id
            db.flush()
            results.append(existing)
        else:
            attendance = Attendance(
                course_id=course_id,
                user_id=record.user_id,
                session_date=record.session_date,
                status=record.status,
                notes=record.notes,
                marked_by=current_user.id
            )
            db.add(attendance)
            db.flush()
            results.append(attendance)

    db.commit()
    return [AttendanceResponse.model_validate(r) for r in results]


@router.get("/my", response_model=List[AttendanceResponse])
async def get_my_attendance(
    course_id: Optional[UUID] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    query = db.query(Attendance).filter(Attendance.user_id == current_user.id)

    if course_id:
        query = query.filter(Attendance.course_id == course_id)

    records = query.order_by(Attendance.session_date.desc()).all()
    return [AttendanceResponse.model_validate(r) for r in records]


@router.get("/summary/{course_id}")
async def get_attendance_summary(
    course_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    # Get all enrolled students
    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.status == "active"
    ).all()

    student_ids = [e.user_id for e in enrollments]

    # Get attendance stats for each student
    summary = []
    for student_id in student_ids:
        student = db.query(User).filter(User.id == student_id).first()

        total = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == student_id
        ).count()

        present = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == student_id,
            Attendance.status == "present"
        ).count()

        late = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == student_id,
            Attendance.status == "late"
        ).count()

        absent = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == student_id,
            Attendance.status == "absent"
        ).count()

        excused = db.query(Attendance).filter(
            Attendance.course_id == course_id,
            Attendance.user_id == student_id,
            Attendance.status == "excused"
        ).count()

        attendance_rate = ((present + late) / total * 100) if total > 0 else 0

        summary.append({
            "student_id": str(student_id),
            "student_name": student.full_name if student else "Unknown",
            "total_sessions": total,
            "present": present,
            "late": late,
            "absent": absent,
            "excused": excused,
            "attendance_rate": round(attendance_rate, 2)
        })

    return summary
