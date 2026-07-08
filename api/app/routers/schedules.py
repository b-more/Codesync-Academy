from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional
from uuid import UUID
from datetime import datetime, time, date
from pydantic import BaseModel

from ..database import get_db
from ..models import TeachingSchedule, User, Course, Enrollment
from ..middleware.auth import get_current_active_user, require_roles

router = APIRouter(prefix="/api/v1/schedules", tags=["Teaching Schedules"])


# ============================================
# PYDANTIC SCHEMAS
# ============================================

class ScheduleCreate(BaseModel):
    course_id: UUID
    lecturer_id: UUID
    day_of_week: int  # 0=Monday, 6=Sunday
    start_time: str  # HH:MM format
    end_time: str  # HH:MM format
    room_location: Optional[str] = None
    is_online: bool = False
    meeting_link: Optional[str] = None


class ScheduleUpdate(BaseModel):
    day_of_week: Optional[int] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    room_location: Optional[str] = None
    is_online: Optional[bool] = None
    meeting_link: Optional[str] = None


class ScheduleResponse(BaseModel):
    id: UUID
    course_id: UUID
    course_title: str
    lecturer_id: UUID
    lecturer_name: str
    day_of_week: int
    day_name: str
    start_time: str
    end_time: str
    room_location: Optional[str]
    is_online: bool
    meeting_link: Optional[str]


# ============================================
# HELPER FUNCTIONS
# ============================================

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def parse_time(time_str: str) -> time:
    """Parse HH:MM string to time object"""
    try:
        return datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid time format. Use HH:MM"
        )


def schedule_to_response(schedule: TeachingSchedule, course: Course, lecturer: User) -> dict:
    """Convert schedule to response dict"""
    return {
        "id": str(schedule.id),
        "course_id": str(schedule.course_id),
        "course_title": course.title if course else "Unknown Course",
        "lecturer_id": str(schedule.lecturer_id),
        "lecturer_name": f"{lecturer.first_name} {lecturer.last_name}" if lecturer else "Unknown",
        "day_of_week": schedule.day_of_week,
        "day_name": DAY_NAMES[schedule.day_of_week] if schedule.day_of_week < 7 else "Unknown",
        "start_time": schedule.start_time.strftime("%H:%M") if schedule.start_time else None,
        "end_time": schedule.end_time.strftime("%H:%M") if schedule.end_time else None,
        "room_location": schedule.room_location,
        "is_online": schedule.is_online,
        "meeting_link": schedule.meeting_link if schedule.is_online else None
    }


# ============================================
# ADMIN ENDPOINTS
# ============================================

@router.post("/")
async def create_schedule(
    data: ScheduleCreate,
    current_user: User = Depends(require_roles(["admin", "superuser", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Create a new teaching schedule"""
    # Validate course exists
    course = db.query(Course).filter(Course.id == data.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # Validate lecturer exists
    lecturer = db.query(User).filter(User.id == data.lecturer_id).first()
    if not lecturer:
        raise HTTPException(status_code=404, detail="Lecturer not found")

    # Validate day of week
    if data.day_of_week < 0 or data.day_of_week > 6:
        raise HTTPException(status_code=400, detail="Day of week must be 0-6")

    # Check for time conflicts
    start = parse_time(data.start_time)
    end = parse_time(data.end_time)

    if start >= end:
        raise HTTPException(status_code=400, detail="Start time must be before end time")

    # Check if lecturer has conflicting schedule
    conflict = db.query(TeachingSchedule).filter(
        TeachingSchedule.lecturer_id == data.lecturer_id,
        TeachingSchedule.day_of_week == data.day_of_week,
        # Check time overlap
        TeachingSchedule.start_time < end,
        TeachingSchedule.end_time > start
    ).first()

    if conflict:
        raise HTTPException(
            status_code=400,
            detail=f"Lecturer has a conflicting schedule on {DAY_NAMES[data.day_of_week]}"
        )

    schedule = TeachingSchedule(
        course_id=data.course_id,
        lecturer_id=data.lecturer_id,
        day_of_week=data.day_of_week,
        start_time=start,
        end_time=end,
        room_location=data.room_location,
        is_online=data.is_online,
        meeting_link=data.meeting_link if data.is_online else None
    )

    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    return {"message": "Schedule created", "id": str(schedule.id)}


@router.get("/")
async def list_schedules(
    course_id: Optional[UUID] = None,
    lecturer_id: Optional[UUID] = None,
    day_of_week: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """List all teaching schedules"""
    query = db.query(TeachingSchedule, Course, User).join(
        Course, Course.id == TeachingSchedule.course_id
    ).join(
        User, User.id == TeachingSchedule.lecturer_id
    )

    if course_id:
        query = query.filter(TeachingSchedule.course_id == course_id)
    if lecturer_id:
        query = query.filter(TeachingSchedule.lecturer_id == lecturer_id)
    if day_of_week is not None:
        query = query.filter(TeachingSchedule.day_of_week == day_of_week)

    results = query.order_by(
        TeachingSchedule.day_of_week,
        TeachingSchedule.start_time
    ).all()

    return [schedule_to_response(s, c, l) for s, c, l in results]


@router.get("/course/{course_id}")
async def get_course_schedule(
    course_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get schedule for a specific course"""
    results = db.query(TeachingSchedule, Course, User).join(
        Course, Course.id == TeachingSchedule.course_id
    ).join(
        User, User.id == TeachingSchedule.lecturer_id
    ).filter(
        TeachingSchedule.course_id == course_id
    ).order_by(
        TeachingSchedule.day_of_week,
        TeachingSchedule.start_time
    ).all()

    return [schedule_to_response(s, c, l) for s, c, l in results]


@router.get("/my-schedule")
async def get_my_schedule(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user's schedule (enrolled courses for students, teaching for lecturers)"""
    user_roles = [role.name for role in current_user.roles]

    if "lecturer" in user_roles:
        # Get lecturer's teaching schedule
        results = db.query(TeachingSchedule, Course, User).join(
            Course, Course.id == TeachingSchedule.course_id
        ).join(
            User, User.id == TeachingSchedule.lecturer_id
        ).filter(
            TeachingSchedule.lecturer_id == current_user.id
        ).order_by(
            TeachingSchedule.day_of_week,
            TeachingSchedule.start_time
        ).all()

        return {
            "role": "lecturer",
            "schedules": [schedule_to_response(s, c, l) for s, c, l in results]
        }
    else:
        # Get student's enrolled course schedules
        enrollments = db.query(Enrollment).filter(
            Enrollment.user_id == current_user.id,
            Enrollment.status == 'active'
        ).all()

        course_ids = [e.course_id for e in enrollments]

        if not course_ids:
            return {"role": "student", "schedules": []}

        results = db.query(TeachingSchedule, Course, User).join(
            Course, Course.id == TeachingSchedule.course_id
        ).join(
            User, User.id == TeachingSchedule.lecturer_id
        ).filter(
            TeachingSchedule.course_id.in_(course_ids)
        ).order_by(
            TeachingSchedule.day_of_week,
            TeachingSchedule.start_time
        ).all()

        return {
            "role": "student",
            "schedules": [schedule_to_response(s, c, l) for s, c, l in results]
        }


@router.get("/today")
async def get_today_schedule(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get today's schedule for current user"""
    today = date.today().weekday()  # 0=Monday

    user_roles = [role.name for role in current_user.roles]

    if "lecturer" in user_roles:
        results = db.query(TeachingSchedule, Course, User).join(
            Course, Course.id == TeachingSchedule.course_id
        ).join(
            User, User.id == TeachingSchedule.lecturer_id
        ).filter(
            TeachingSchedule.lecturer_id == current_user.id,
            TeachingSchedule.day_of_week == today
        ).order_by(
            TeachingSchedule.start_time
        ).all()
    else:
        enrollments = db.query(Enrollment).filter(
            Enrollment.user_id == current_user.id,
            Enrollment.status == 'active'
        ).all()

        course_ids = [e.course_id for e in enrollments]

        if not course_ids:
            return {"day": DAY_NAMES[today], "schedules": []}

        results = db.query(TeachingSchedule, Course, User).join(
            Course, Course.id == TeachingSchedule.course_id
        ).join(
            User, User.id == TeachingSchedule.lecturer_id
        ).filter(
            TeachingSchedule.course_id.in_(course_ids),
            TeachingSchedule.day_of_week == today
        ).order_by(
            TeachingSchedule.start_time
        ).all()

    return {
        "day": DAY_NAMES[today],
        "schedules": [schedule_to_response(s, c, l) for s, c, l in results]
    }


@router.put("/{schedule_id}")
async def update_schedule(
    schedule_id: UUID,
    data: ScheduleUpdate,
    current_user: User = Depends(require_roles(["admin", "superuser", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update a teaching schedule"""
    schedule = db.query(TeachingSchedule).filter(TeachingSchedule.id == schedule_id).first()

    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    # Check permission - lecturers can only update their own schedules
    user_roles = [role.name for role in current_user.roles]
    if "lecturer" in user_roles and "admin" not in user_roles and "superuser" not in user_roles:
        if schedule.lecturer_id != current_user.id:
            raise HTTPException(status_code=403, detail="You can only update your own schedules")

    if data.day_of_week is not None:
        if data.day_of_week < 0 or data.day_of_week > 6:
            raise HTTPException(status_code=400, detail="Day of week must be 0-6")
        schedule.day_of_week = data.day_of_week

    if data.start_time:
        schedule.start_time = parse_time(data.start_time)
    if data.end_time:
        schedule.end_time = parse_time(data.end_time)

    if schedule.start_time >= schedule.end_time:
        raise HTTPException(status_code=400, detail="Start time must be before end time")

    if data.room_location is not None:
        schedule.room_location = data.room_location
    if data.is_online is not None:
        schedule.is_online = data.is_online
    if data.meeting_link is not None:
        schedule.meeting_link = data.meeting_link if schedule.is_online else None

    db.commit()

    return {"message": "Schedule updated"}


@router.delete("/{schedule_id}")
async def delete_schedule(
    schedule_id: UUID,
    current_user: User = Depends(require_roles(["admin", "superuser"])),
    db: Session = Depends(get_db)
):
    """Delete a teaching schedule"""
    schedule = db.query(TeachingSchedule).filter(TeachingSchedule.id == schedule_id).first()

    if schedule:
        db.delete(schedule)
        db.commit()

    return {"message": "Schedule deleted"}
