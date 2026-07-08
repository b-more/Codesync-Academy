from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from uuid import UUID
from datetime import datetime, date, timedelta
from pydantic import BaseModel

from ..database import get_db
from ..models import (
    User, UserGamification, Badge, UserBadge, XPTransaction,
    LessonBookmark, LessonNote, DiscussionPost, UserPreferences,
    Lesson, StudentProgress, Enrollment, Course,
    DailyChallenge, UserDailyChallenge, Flashcard, UserFlashcardProgress
)
from ..middleware.auth import get_current_active_user

router = APIRouter(prefix="/api/v1/gamification", tags=["Gamification"])


# ============================================
# PYDANTIC SCHEMAS
# ============================================

class GamificationProfile(BaseModel):
    total_xp: int
    level: int
    xp_to_next_level: int
    level_progress_percentage: int
    current_streak: int
    longest_streak: int
    lessons_completed: int
    quizzes_passed: int
    courses_completed: int
    total_time_spent_minutes: int
    badges: List[dict]
    recent_xp: List[dict]

class BadgeResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    icon: str
    color: str
    category: str
    earned: bool
    earned_at: Optional[datetime]
    requirement_type: str
    requirement_value: int
    progress: int

class LeaderboardEntry(BaseModel):
    rank: int
    user_id: UUID
    name: str
    avatar: Optional[str]
    total_xp: int
    level: int
    badges_count: int

class BookmarkResponse(BaseModel):
    id: UUID
    lesson_id: UUID
    lesson_title: str
    course_title: str
    created_at: datetime

class NoteCreate(BaseModel):
    content: str
    timestamp_seconds: Optional[int] = None

class NoteResponse(BaseModel):
    id: UUID
    lesson_id: UUID
    content: str
    timestamp_seconds: Optional[int]
    created_at: datetime
    updated_at: datetime

class PreferencesUpdate(BaseModel):
    dark_mode: Optional[bool] = None
    video_playback_speed: Optional[float] = None
    email_notifications: Optional[bool] = None
    weekly_report: Optional[bool] = None


# ============================================
# XP & LEVELING SYSTEM
# ============================================

def calculate_level(xp: int) -> tuple:
    """Calculate level and progress from XP. Returns (level, xp_to_next, progress_percentage)"""
    # XP thresholds: 100, 250, 500, 1000, 2000, 3500, 5500, 8000, 11000, 15000...
    level = 1
    total_needed = 0
    thresholds = [100, 150, 250, 500, 1000, 1500, 2000, 2500, 3000, 4000]

    for i, threshold in enumerate(thresholds):
        if xp >= total_needed + threshold:
            total_needed += threshold
            level = i + 2
        else:
            xp_in_level = xp - total_needed
            progress = int((xp_in_level / threshold) * 100)
            return level, threshold - xp_in_level, progress

    # Beyond level 11, each level needs 5000 XP
    remaining = xp - total_needed
    extra_levels = remaining // 5000
    level += extra_levels
    xp_in_level = remaining % 5000
    progress = int((xp_in_level / 5000) * 100)
    return level, 5000 - xp_in_level, progress


def get_or_create_gamification(user_id: UUID, db: Session) -> UserGamification:
    """Get or create user gamification profile"""
    gamification = db.query(UserGamification).filter(
        UserGamification.user_id == user_id
    ).first()

    if not gamification:
        gamification = UserGamification(user_id=user_id)
        db.add(gamification)
        db.commit()
        db.refresh(gamification)

    return gamification


def award_xp(user_id: UUID, amount: int, source: str, source_id: UUID, description: str, db: Session):
    """Award XP to user and check for badge unlocks"""
    gamification = get_or_create_gamification(user_id, db)

    # Add XP
    gamification.total_xp += amount
    gamification.level, _, _ = calculate_level(gamification.total_xp)

    # Record transaction
    transaction = XPTransaction(
        user_id=user_id,
        amount=amount,
        source=source,
        source_id=source_id,
        description=description
    )
    db.add(transaction)

    # Update streak
    today = date.today()
    if gamification.last_activity_date:
        days_diff = (today - gamification.last_activity_date).days
        if days_diff == 1:
            gamification.current_streak += 1
            if gamification.current_streak > gamification.longest_streak:
                gamification.longest_streak = gamification.current_streak
        elif days_diff > 1:
            gamification.current_streak = 1
    else:
        gamification.current_streak = 1

    gamification.last_activity_date = today

    db.commit()

    # Check for new badges
    check_and_award_badges(user_id, db)


def check_and_award_badges(user_id: UUID, db: Session):
    """Check if user has earned any new badges"""
    gamification = get_or_create_gamification(user_id, db)

    # Get all badges user hasn't earned
    earned_badge_ids = db.query(UserBadge.badge_id).filter(
        UserBadge.user_gamification_id == gamification.id
    ).all()
    earned_ids = [b[0] for b in earned_badge_ids]

    available_badges = db.query(Badge).filter(
        Badge.is_active == True,
        ~Badge.id.in_(earned_ids) if earned_ids else True
    ).all()

    for badge in available_badges:
        earned = False

        if badge.requirement_type == 'lessons_completed':
            earned = gamification.lessons_completed >= badge.requirement_value
        elif badge.requirement_type == 'quizzes_passed':
            earned = gamification.quizzes_passed >= badge.requirement_value
        elif badge.requirement_type == 'courses_completed':
            earned = gamification.courses_completed >= badge.requirement_value
        elif badge.requirement_type == 'streak_days':
            earned = gamification.current_streak >= badge.requirement_value

        if earned:
            user_badge = UserBadge(
                user_gamification_id=gamification.id,
                badge_id=badge.id
            )
            db.add(user_badge)

            # Award badge XP
            if badge.xp_reward > 0:
                gamification.total_xp += badge.xp_reward
                transaction = XPTransaction(
                    user_id=user_id,
                    amount=badge.xp_reward,
                    source='badge_earned',
                    source_id=badge.id,
                    description=f"Earned badge: {badge.name}"
                )
                db.add(transaction)

    db.commit()


# ============================================
# API ENDPOINTS
# ============================================

@router.get("/profile", response_model=GamificationProfile)
async def get_gamification_profile(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's gamification profile with XP, level, streaks, and badges"""
    gamification = get_or_create_gamification(current_user.id, db)

    level, xp_to_next, progress = calculate_level(gamification.total_xp)

    # Get earned badges
    earned_badges = db.query(Badge, UserBadge.earned_at).join(
        UserBadge, UserBadge.badge_id == Badge.id
    ).filter(
        UserBadge.user_gamification_id == gamification.id
    ).all()

    badges = [{
        "id": str(b.id),
        "name": b.name,
        "description": b.description,
        "icon": b.icon,
        "color": b.color,
        "earned_at": earned_at.isoformat() if earned_at else None
    } for b, earned_at in earned_badges]

    # Get recent XP transactions
    recent_xp = db.query(XPTransaction).filter(
        XPTransaction.user_id == current_user.id
    ).order_by(desc(XPTransaction.created_at)).limit(10).all()

    recent = [{
        "amount": t.amount,
        "source": t.source,
        "description": t.description,
        "created_at": t.created_at.isoformat()
    } for t in recent_xp]

    return GamificationProfile(
        total_xp=gamification.total_xp,
        level=level,
        xp_to_next_level=xp_to_next,
        level_progress_percentage=progress,
        current_streak=gamification.current_streak,
        longest_streak=gamification.longest_streak,
        lessons_completed=gamification.lessons_completed,
        quizzes_passed=gamification.quizzes_passed,
        courses_completed=gamification.courses_completed,
        total_time_spent_minutes=gamification.total_time_spent_minutes,
        badges=badges,
        recent_xp=recent
    )


@router.get("/badges")
async def get_all_badges(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all badges with user's progress"""
    gamification = get_or_create_gamification(current_user.id, db)

    # Get all active badges
    all_badges = db.query(Badge).filter(Badge.is_active == True).all()

    # Get earned badge IDs
    earned = db.query(UserBadge.badge_id, UserBadge.earned_at).filter(
        UserBadge.user_gamification_id == gamification.id
    ).all()
    earned_map = {str(b_id): earned_at for b_id, earned_at in earned}

    result = []
    for badge in all_badges:
        # Calculate progress
        progress = 0
        if badge.requirement_type == 'lessons_completed':
            progress = min(gamification.lessons_completed, badge.requirement_value)
        elif badge.requirement_type == 'quizzes_passed':
            progress = min(gamification.quizzes_passed, badge.requirement_value)
        elif badge.requirement_type == 'courses_completed':
            progress = min(gamification.courses_completed, badge.requirement_value)
        elif badge.requirement_type == 'streak_days':
            progress = min(gamification.current_streak, badge.requirement_value)

        badge_id = str(badge.id)
        result.append({
            "id": badge_id,
            "name": badge.name,
            "description": badge.description,
            "icon": badge.icon,
            "color": badge.color,
            "category": badge.category,
            "earned": badge_id in earned_map,
            "earned_at": earned_map.get(badge_id),
            "requirement_type": badge.requirement_type,
            "requirement_value": badge.requirement_value,
            "progress": progress,
            "xp_reward": badge.xp_reward
        })

    return result


@router.get("/leaderboard")
async def get_leaderboard(
    course_id: Optional[UUID] = None,
    limit: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get XP leaderboard"""
    query = db.query(
        UserGamification,
        User,
        func.count(UserBadge.id).label('badges_count')
    ).join(
        User, User.id == UserGamification.user_id
    ).outerjoin(
        UserBadge, UserBadge.user_gamification_id == UserGamification.id
    ).group_by(
        UserGamification.id, User.id
    ).order_by(
        desc(UserGamification.total_xp)
    ).limit(limit)

    results = query.all()

    leaderboard = []
    for i, (gam, user, badges_count) in enumerate(results, 1):
        leaderboard.append({
            "rank": i,
            "user_id": str(user.id),
            "name": f"{user.first_name} {user.last_name[:1]}.",
            "avatar": user.profile_image,
            "total_xp": gam.total_xp,
            "level": gam.level,
            "badges_count": badges_count,
            "is_current_user": user.id == current_user.id
        })

    # Find current user's rank if not in top
    current_user_in_list = any(e['is_current_user'] for e in leaderboard)
    if not current_user_in_list:
        user_gam = get_or_create_gamification(current_user.id, db)
        rank = db.query(func.count(UserGamification.id)).filter(
            UserGamification.total_xp > user_gam.total_xp
        ).scalar() + 1

        badges_count = db.query(func.count(UserBadge.id)).filter(
            UserBadge.user_gamification_id == user_gam.id
        ).scalar()

        leaderboard.append({
            "rank": rank,
            "user_id": str(current_user.id),
            "name": f"{current_user.first_name} {current_user.last_name[:1]}.",
            "avatar": current_user.profile_image,
            "total_xp": user_gam.total_xp,
            "level": user_gam.level,
            "badges_count": badges_count,
            "is_current_user": True
        })

    return leaderboard


@router.get("/streak")
async def get_streak_info(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's streak information"""
    gamification = get_or_create_gamification(current_user.id, db)

    today = date.today()
    streak_active = (
        gamification.last_activity_date == today or
        gamification.last_activity_date == today - timedelta(days=1)
    ) if gamification.last_activity_date else False

    return {
        "current_streak": gamification.current_streak,
        "longest_streak": gamification.longest_streak,
        "streak_active": streak_active,
        "last_activity": gamification.last_activity_date.isoformat() if gamification.last_activity_date else None,
        "streak_bonus_xp": min(gamification.current_streak * 5, 50)  # Max 50 bonus XP
    }


# ============================================
# BOOKMARKS & NOTES
# ============================================

@router.get("/bookmarks")
async def get_bookmarks(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's bookmarked lessons"""
    bookmarks = db.query(LessonBookmark, Lesson).join(
        Lesson, Lesson.id == LessonBookmark.lesson_id
    ).filter(
        LessonBookmark.user_id == current_user.id
    ).order_by(desc(LessonBookmark.created_at)).all()

    return [{
        "id": str(b.id),
        "lesson_id": str(b.lesson_id),
        "lesson_title": lesson.title,
        "created_at": b.created_at.isoformat()
    } for b, lesson in bookmarks]


@router.post("/bookmarks/{lesson_id}")
async def add_bookmark(
    lesson_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Bookmark a lesson"""
    # Check if already bookmarked
    existing = db.query(LessonBookmark).filter(
        LessonBookmark.user_id == current_user.id,
        LessonBookmark.lesson_id == lesson_id
    ).first()

    if existing:
        return {"message": "Already bookmarked", "id": str(existing.id)}

    bookmark = LessonBookmark(user_id=current_user.id, lesson_id=lesson_id)
    db.add(bookmark)
    db.commit()

    return {"message": "Bookmark added", "id": str(bookmark.id)}


@router.delete("/bookmarks/{lesson_id}")
async def remove_bookmark(
    lesson_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Remove a bookmark"""
    bookmark = db.query(LessonBookmark).filter(
        LessonBookmark.user_id == current_user.id,
        LessonBookmark.lesson_id == lesson_id
    ).first()

    if bookmark:
        db.delete(bookmark)
        db.commit()

    return {"message": "Bookmark removed"}


@router.get("/notes/{lesson_id}")
async def get_lesson_notes(
    lesson_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's notes for a lesson"""
    notes = db.query(LessonNote).filter(
        LessonNote.user_id == current_user.id,
        LessonNote.lesson_id == lesson_id
    ).order_by(LessonNote.timestamp_seconds, LessonNote.created_at).all()

    return [{
        "id": str(n.id),
        "content": n.content,
        "timestamp_seconds": n.timestamp_seconds,
        "created_at": n.created_at.isoformat(),
        "updated_at": n.updated_at.isoformat()
    } for n in notes]


@router.post("/notes/{lesson_id}")
async def add_note(
    lesson_id: UUID,
    note_data: NoteCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Add a note to a lesson"""
    note = LessonNote(
        user_id=current_user.id,
        lesson_id=lesson_id,
        content=note_data.content,
        timestamp_seconds=note_data.timestamp_seconds
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    return {"message": "Note added", "id": str(note.id)}


@router.put("/notes/{note_id}")
async def update_note(
    note_id: UUID,
    note_data: NoteCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update a note"""
    note = db.query(LessonNote).filter(
        LessonNote.id == note_id,
        LessonNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(status_code=404, detail="Note not found")

    note.content = note_data.content
    if note_data.timestamp_seconds is not None:
        note.timestamp_seconds = note_data.timestamp_seconds

    db.commit()
    return {"message": "Note updated"}


@router.delete("/notes/{note_id}")
async def delete_note(
    note_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete a note"""
    note = db.query(LessonNote).filter(
        LessonNote.id == note_id,
        LessonNote.user_id == current_user.id
    ).first()

    if note:
        db.delete(note)
        db.commit()

    return {"message": "Note deleted"}


# ============================================
# USER PREFERENCES
# ============================================

@router.get("/preferences")
async def get_preferences(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user preferences"""
    prefs = db.query(UserPreferences).filter(
        UserPreferences.user_id == current_user.id
    ).first()

    if not prefs:
        prefs = UserPreferences(user_id=current_user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)

    return {
        "dark_mode": prefs.dark_mode,
        "video_playback_speed": float(prefs.video_playback_speed),
        "email_notifications": prefs.email_notifications,
        "weekly_report": prefs.weekly_report,
        "language": prefs.language
    }


@router.patch("/preferences")
async def update_preferences(
    prefs_data: PreferencesUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update user preferences"""
    prefs = db.query(UserPreferences).filter(
        UserPreferences.user_id == current_user.id
    ).first()

    if not prefs:
        prefs = UserPreferences(user_id=current_user.id)
        db.add(prefs)

    if prefs_data.dark_mode is not None:
        prefs.dark_mode = prefs_data.dark_mode
    if prefs_data.video_playback_speed is not None:
        prefs.video_playback_speed = prefs_data.video_playback_speed
    if prefs_data.email_notifications is not None:
        prefs.email_notifications = prefs_data.email_notifications
    if prefs_data.weekly_report is not None:
        prefs.weekly_report = prefs_data.weekly_report

    db.commit()
    return {"message": "Preferences updated"}


# ============================================
# CONTINUE LEARNING
# ============================================

@router.get("/continue-learning")
async def get_continue_learning(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get the next lesson to continue learning"""
    # Get active enrollments
    enrollments = db.query(Enrollment).filter(
        Enrollment.user_id == current_user.id,
        Enrollment.status == 'active'
    ).all()

    if not enrollments:
        return None

    # Find the most recently accessed incomplete lesson
    latest = db.query(StudentProgress, Lesson).join(
        Lesson, Lesson.id == StudentProgress.lesson_id
    ).filter(
        StudentProgress.enrollment_id.in_([e.id for e in enrollments])
    ).order_by(desc(StudentProgress.last_accessed)).first()

    if latest:
        progress, lesson = latest
        enrollment = next(e for e in enrollments if e.id == progress.enrollment_id)

        return {
            "enrollment_id": str(enrollment.id),
            "course_id": str(enrollment.course_id),
            "course_title": enrollment.course.title if enrollment.course else "Course",
            "lesson_id": str(lesson.id),
            "lesson_title": lesson.title,
            "is_completed": progress.is_completed
        }

    # If no progress, return first lesson of first enrollment
    enrollment = enrollments[0]
    from ..models import Module
    first_module = db.query(Module).filter(
        Module.course_id == enrollment.course_id
    ).order_by(Module.order_index).first()

    if first_module:
        first_lesson = db.query(Lesson).filter(
            Lesson.module_id == first_module.id
        ).order_by(Lesson.order_index).first()

        if first_lesson:
            return {
                "enrollment_id": str(enrollment.id),
                "course_id": str(enrollment.course_id),
                "course_title": enrollment.course.title if enrollment.course else "Course",
                "lesson_id": str(first_lesson.id),
                "lesson_title": first_lesson.title,
                "is_completed": False
            }

    return None


# ============================================
# DAILY CHALLENGES
# ============================================

class DailyChallengeResponse(BaseModel):
    id: UUID
    date: date
    title: str
    description: Optional[str]
    challenge_type: str
    target_value: int
    xp_reward: int
    course_id: Optional[UUID]
    course_title: Optional[str]
    progress: int
    completed: bool


@router.get("/daily-challenge")
async def get_today_challenge(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get today's daily challenge with user's progress"""
    today = date.today()

    # Get today's challenge
    challenge = db.query(DailyChallenge).filter(
        DailyChallenge.date == today
    ).first()

    if not challenge:
        # Auto-generate a challenge if none exists
        challenge = _generate_daily_challenge(db, today)

    # Get user's progress
    user_challenge = db.query(UserDailyChallenge).filter(
        UserDailyChallenge.user_id == current_user.id,
        UserDailyChallenge.challenge_id == challenge.id
    ).first()

    course_title = None
    if challenge.course_id:
        course = db.query(Course).filter(Course.id == challenge.course_id).first()
        course_title = course.title if course else None

    return {
        "id": str(challenge.id),
        "date": challenge.date.isoformat(),
        "title": challenge.title,
        "description": challenge.description,
        "challenge_type": challenge.challenge_type,
        "target_value": challenge.target_value,
        "xp_reward": challenge.xp_reward,
        "course_id": str(challenge.course_id) if challenge.course_id else None,
        "course_title": course_title,
        "progress": user_challenge.progress if user_challenge else 0,
        "completed": user_challenge.completed if user_challenge else False,
        "completed_at": user_challenge.completed_at.isoformat() if user_challenge and user_challenge.completed_at else None
    }


def _generate_daily_challenge(db: Session, challenge_date: date) -> DailyChallenge:
    """Auto-generate a daily challenge"""
    import random

    challenge_types = [
        {"type": "lesson", "title": "Lesson Learner", "desc": "Complete lessons today", "target": 2, "xp": 50},
        {"type": "quiz", "title": "Quiz Master", "desc": "Pass quizzes today", "target": 1, "xp": 75},
        {"type": "flashcard", "title": "Memory Champion", "desc": "Review flashcards today", "target": 10, "xp": 40},
        {"type": "discussion", "title": "Community Contributor", "desc": "Post in discussions today", "target": 1, "xp": 30},
    ]

    selected = random.choice(challenge_types)

    challenge = DailyChallenge(
        date=challenge_date,
        title=selected["title"],
        description=selected["desc"],
        challenge_type=selected["type"],
        target_value=selected["target"],
        xp_reward=selected["xp"]
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)

    return challenge


@router.post("/daily-challenge/progress")
async def update_challenge_progress(
    challenge_type: str,
    amount: int = 1,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update progress on today's daily challenge"""
    today = date.today()

    challenge = db.query(DailyChallenge).filter(
        DailyChallenge.date == today,
        DailyChallenge.challenge_type == challenge_type
    ).first()

    if not challenge:
        return {"message": "No matching challenge today", "progress": 0, "completed": False}

    # Get or create user challenge progress
    user_challenge = db.query(UserDailyChallenge).filter(
        UserDailyChallenge.user_id == current_user.id,
        UserDailyChallenge.challenge_id == challenge.id
    ).first()

    if not user_challenge:
        user_challenge = UserDailyChallenge(
            user_id=current_user.id,
            challenge_id=challenge.id,
            progress=0
        )
        db.add(user_challenge)

    if user_challenge.completed:
        return {"message": "Challenge already completed", "progress": user_challenge.progress, "completed": True}

    # Update progress
    user_challenge.progress += amount

    # Check if completed
    if user_challenge.progress >= challenge.target_value:
        user_challenge.completed = True
        user_challenge.completed_at = datetime.utcnow()

        # Award XP
        award_xp(
            current_user.id,
            challenge.xp_reward,
            'daily_challenge',
            challenge.id,
            f"Completed daily challenge: {challenge.title}",
            db
        )

    db.commit()

    return {
        "message": "Progress updated",
        "progress": user_challenge.progress,
        "target": challenge.target_value,
        "completed": user_challenge.completed,
        "xp_awarded": challenge.xp_reward if user_challenge.completed else 0
    }


@router.get("/daily-challenge/history")
async def get_challenge_history(
    limit: int = 7,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's daily challenge history"""
    history = db.query(DailyChallenge, UserDailyChallenge).outerjoin(
        UserDailyChallenge,
        (UserDailyChallenge.challenge_id == DailyChallenge.id) &
        (UserDailyChallenge.user_id == current_user.id)
    ).filter(
        DailyChallenge.date <= date.today()
    ).order_by(desc(DailyChallenge.date)).limit(limit).all()

    return [{
        "date": challenge.date.isoformat(),
        "title": challenge.title,
        "challenge_type": challenge.challenge_type,
        "target_value": challenge.target_value,
        "xp_reward": challenge.xp_reward,
        "progress": user_challenge.progress if user_challenge else 0,
        "completed": user_challenge.completed if user_challenge else False
    } for challenge, user_challenge in history]


# ============================================
# FLASHCARDS
# ============================================

class FlashcardCreate(BaseModel):
    front: str
    back: str
    lesson_id: Optional[UUID] = None
    course_id: Optional[UUID] = None
    is_public: bool = False


class FlashcardResponse(BaseModel):
    id: UUID
    front: str
    back: str
    lesson_id: Optional[UUID]
    course_id: Optional[UUID]
    is_public: bool
    created_at: datetime


class StudyResponse(BaseModel):
    quality: int  # 0-5 rating of how well user knew the answer


@router.get("/flashcards")
async def get_flashcards(
    course_id: Optional[UUID] = None,
    lesson_id: Optional[UUID] = None,
    include_public: bool = True,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get flashcards for studying"""
    query = db.query(Flashcard).filter(
        (Flashcard.created_by == current_user.id) |
        (Flashcard.is_public == True) if include_public else (Flashcard.created_by == current_user.id)
    )

    if course_id:
        query = query.filter(Flashcard.course_id == course_id)
    if lesson_id:
        query = query.filter(Flashcard.lesson_id == lesson_id)

    flashcards = query.all()

    return [{
        "id": str(f.id),
        "front": f.front,
        "back": f.back,
        "lesson_id": str(f.lesson_id) if f.lesson_id else None,
        "course_id": str(f.course_id) if f.course_id else None,
        "is_public": f.is_public,
        "is_owner": f.created_by == current_user.id,
        "created_at": f.created_at.isoformat()
    } for f in flashcards]


@router.post("/flashcards")
async def create_flashcard(
    data: FlashcardCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new flashcard"""
    flashcard = Flashcard(
        created_by=current_user.id,
        front=data.front,
        back=data.back,
        lesson_id=data.lesson_id,
        course_id=data.course_id,
        is_public=data.is_public
    )
    db.add(flashcard)
    db.commit()
    db.refresh(flashcard)

    return {"message": "Flashcard created", "id": str(flashcard.id)}


@router.put("/flashcards/{flashcard_id}")
async def update_flashcard(
    flashcard_id: UUID,
    data: FlashcardCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update a flashcard"""
    flashcard = db.query(Flashcard).filter(
        Flashcard.id == flashcard_id,
        Flashcard.created_by == current_user.id
    ).first()

    if not flashcard:
        raise HTTPException(status_code=404, detail="Flashcard not found or not owned by you")

    flashcard.front = data.front
    flashcard.back = data.back
    if data.lesson_id:
        flashcard.lesson_id = data.lesson_id
    if data.course_id:
        flashcard.course_id = data.course_id
    flashcard.is_public = data.is_public

    db.commit()
    return {"message": "Flashcard updated"}


@router.delete("/flashcards/{flashcard_id}")
async def delete_flashcard(
    flashcard_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete a flashcard"""
    flashcard = db.query(Flashcard).filter(
        Flashcard.id == flashcard_id,
        Flashcard.created_by == current_user.id
    ).first()

    if flashcard:
        db.delete(flashcard)
        db.commit()

    return {"message": "Flashcard deleted"}


@router.get("/flashcards/study")
async def get_study_session(
    course_id: Optional[UUID] = None,
    limit: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get flashcards due for review using spaced repetition"""
    now = datetime.utcnow()

    # Get flashcards due for review (next_review <= now or never reviewed)
    query = db.query(Flashcard, UserFlashcardProgress).outerjoin(
        UserFlashcardProgress,
        (UserFlashcardProgress.flashcard_id == Flashcard.id) &
        (UserFlashcardProgress.user_id == current_user.id)
    ).filter(
        (Flashcard.created_by == current_user.id) | (Flashcard.is_public == True)
    ).filter(
        (UserFlashcardProgress.next_review == None) |
        (UserFlashcardProgress.next_review <= now)
    )

    if course_id:
        query = query.filter(Flashcard.course_id == course_id)

    # Order by: never reviewed first, then by next_review
    results = query.order_by(
        UserFlashcardProgress.next_review.asc().nullsfirst()
    ).limit(limit).all()

    cards = []
    for flashcard, progress in results:
        cards.append({
            "id": str(flashcard.id),
            "front": flashcard.front,
            "back": flashcard.back,
            "review_count": progress.review_count if progress else 0,
            "last_reviewed": progress.last_reviewed.isoformat() if progress and progress.last_reviewed else None
        })

    return {
        "cards": cards,
        "total_due": len(cards)
    }


@router.post("/flashcards/{flashcard_id}/review")
async def review_flashcard(
    flashcard_id: UUID,
    quality: int,  # 0-5 rating: 0-2 = forgot, 3 = hard, 4 = good, 5 = easy
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Submit flashcard review result using SM-2 spaced repetition algorithm"""
    if quality < 0 or quality > 5:
        raise HTTPException(status_code=400, detail="Quality must be 0-5")

    # Get or create progress
    progress = db.query(UserFlashcardProgress).filter(
        UserFlashcardProgress.flashcard_id == flashcard_id,
        UserFlashcardProgress.user_id == current_user.id
    ).first()

    if not progress:
        progress = UserFlashcardProgress(
            user_id=current_user.id,
            flashcard_id=flashcard_id,
            ease_factor=2.5,
            interval_days=1
        )
        db.add(progress)

    # SM-2 Algorithm
    if quality < 3:
        # Failed - reset interval
        progress.interval_days = 1
    else:
        # Passed - calculate new interval
        if progress.review_count == 0:
            progress.interval_days = 1
        elif progress.review_count == 1:
            progress.interval_days = 6
        else:
            progress.interval_days = int(progress.interval_days * float(progress.ease_factor))

        # Update ease factor
        new_ef = float(progress.ease_factor) + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        progress.ease_factor = max(1.3, new_ef)

    progress.review_count += 1
    progress.last_reviewed = datetime.utcnow()
    progress.next_review = datetime.utcnow() + timedelta(days=progress.interval_days)

    db.commit()

    # Award XP for review (small amount)
    if quality >= 3:
        award_xp(
            current_user.id,
            2,  # 2 XP per successful review
            'flashcard_review',
            flashcard_id,
            "Flashcard review",
            db
        )

    return {
        "message": "Review recorded",
        "next_review": progress.next_review.isoformat(),
        "interval_days": progress.interval_days
    }
