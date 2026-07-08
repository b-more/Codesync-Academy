from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
import random

from ..database import get_db
from ..models import Quiz, QuizQuestion, QuizAttempt, Enrollment, User, Module, UserGamification, Lesson
from ..schemas.course import (
    QuizCreate, QuizResponse, QuizQuestionCreate, QuizQuestionResponse,
    QuizAttemptCreate, QuizAttemptResponse
)
from ..middleware.auth import get_current_active_user, require_roles
from .gamification import award_xp, get_or_create_gamification, check_and_award_badges

router = APIRouter(prefix="/api/v1/quizzes", tags=["Quizzes"])


@router.get("/{quiz_id}", response_model=QuizResponse)
async def get_quiz(
    quiz_id: UUID,
    include_answers: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    # Check if user has access (enrolled in course or is admin/lecturer)
    user_roles = [role.name for role in current_user.roles]
    is_admin = any(r in user_roles for r in ["superuser", "admin", "lecturer"])

    if not is_admin:
        enrollment = db.query(Enrollment).filter(
            Enrollment.user_id == current_user.id,
            Enrollment.course_id == quiz.course_id,
            Enrollment.status.in_(["active", "pending", "completed"])
        ).first()

        if not enrollment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enrolled in this course"
            )

    response = QuizResponse.model_validate(quiz)

    # If not including answers and not admin, remove correct answers
    if not include_answers and not is_admin:
        for question in response.questions:
            question.correct_answer = None
            if question.options:
                for option in question.options:
                    option.pop("is_correct", None)

    return response


@router.post("/", response_model=QuizResponse)
async def create_quiz(
    quiz_data: QuizCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    quiz = Quiz(
        lesson_id=quiz_data.lesson_id,
        module_id=quiz_data.module_id,
        course_id=quiz_data.course_id,
        title=quiz_data.title,
        description=quiz_data.description,
        quiz_type=quiz_data.quiz_type,
        time_limit_minutes=quiz_data.time_limit_minutes,
        passing_score=quiz_data.passing_score,
        max_attempts=quiz_data.max_attempts,
        shuffle_questions=quiz_data.shuffle_questions,
        show_correct_answers=quiz_data.show_correct_answers
    )

    db.add(quiz)
    db.flush()

    # Add questions
    for i, q_data in enumerate(quiz_data.questions):
        question = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q_data.question_text,
            question_type=q_data.question_type,
            options=q_data.options,
            correct_answer=q_data.correct_answer,
            explanation=q_data.explanation,
            points=q_data.points,
            order_index=q_data.order_index if q_data.order_index else i
        )
        db.add(question)

    db.commit()
    db.refresh(quiz)

    return QuizResponse.model_validate(quiz)


@router.put("/{quiz_id}", response_model=QuizResponse)
async def update_quiz(
    quiz_id: UUID,
    quiz_data: QuizCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    # Update quiz fields
    quiz.title = quiz_data.title
    quiz.description = quiz_data.description
    quiz.quiz_type = quiz_data.quiz_type
    quiz.time_limit_minutes = quiz_data.time_limit_minutes
    quiz.passing_score = quiz_data.passing_score
    quiz.max_attempts = quiz_data.max_attempts
    quiz.shuffle_questions = quiz_data.shuffle_questions
    quiz.show_correct_answers = quiz_data.show_correct_answers

    # Delete existing questions and add new ones
    db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz_id).delete()

    for i, q_data in enumerate(quiz_data.questions):
        question = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q_data.question_text,
            question_type=q_data.question_type,
            options=q_data.options,
            correct_answer=q_data.correct_answer,
            explanation=q_data.explanation,
            points=q_data.points,
            order_index=q_data.order_index if q_data.order_index else i
        )
        db.add(question)

    db.commit()
    db.refresh(quiz)

    return QuizResponse.model_validate(quiz)


@router.delete("/{quiz_id}")
async def delete_quiz(
    quiz_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin"])),
    db: Session = Depends(get_db)
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    db.delete(quiz)
    db.commit()

    return {"message": "Quiz deleted successfully"}


@router.patch("/{quiz_id}/settings")
async def update_quiz_settings(
    quiz_id: UUID,
    title: Optional[str] = None,
    description: Optional[str] = None,
    time_limit_minutes: Optional[int] = None,
    passing_score: Optional[int] = None,
    max_attempts: Optional[int] = None,
    shuffle_questions: Optional[bool] = None,
    show_correct_answers: Optional[bool] = None,
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update quiz settings without modifying questions."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    if title is not None:
        quiz.title = title
    if description is not None:
        quiz.description = description
    if time_limit_minutes is not None:
        quiz.time_limit_minutes = time_limit_minutes
    if passing_score is not None:
        quiz.passing_score = passing_score
    if max_attempts is not None:
        quiz.max_attempts = max_attempts
    if shuffle_questions is not None:
        quiz.shuffle_questions = shuffle_questions
    if show_correct_answers is not None:
        quiz.show_correct_answers = show_correct_answers
    if is_active is not None:
        quiz.is_active = is_active

    db.commit()
    db.refresh(quiz)

    return {
        "message": "Quiz settings updated successfully",
        "quiz": {
            "id": str(quiz.id),
            "title": quiz.title,
            "description": quiz.description,
            "time_limit_minutes": quiz.time_limit_minutes,
            "passing_score": quiz.passing_score,
            "max_attempts": quiz.max_attempts,
            "shuffle_questions": quiz.shuffle_questions,
            "show_correct_answers": quiz.show_correct_answers,
            "is_active": quiz.is_active
        }
    }


@router.post("/{quiz_id}/start", response_model=QuizAttemptResponse)
async def start_quiz_attempt(
    quiz_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    # Check enrollment
    enrollment = db.query(Enrollment).filter(
        Enrollment.user_id == current_user.id,
        Enrollment.course_id == quiz.course_id,
        Enrollment.status.in_(["active", "pending", "completed"])
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enrolled in this course"
        )

    # Check attempt count (only count completed attempts)
    attempt_count = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.completed_at != None
    ).count()

    if attempt_count >= quiz.max_attempts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum attempts ({quiz.max_attempts}) reached"
        )

    # Check for incomplete attempts
    incomplete = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.completed_at == None
    ).first()

    if incomplete:
        return QuizAttemptResponse.model_validate(incomplete)

    # Create new attempt
    attempt = QuizAttempt(
        user_id=current_user.id,
        quiz_id=quiz_id,
        enrollment_id=enrollment.id,
        started_at=datetime.utcnow()
    )

    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return QuizAttemptResponse.model_validate(attempt)


@router.post("/{quiz_id}/submit", response_model=QuizAttemptResponse)
async def submit_quiz(
    quiz_id: UUID,
    submission: QuizAttemptCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()

    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    # Find the current attempt
    attempt = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.completed_at == None
    ).first()

    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active quiz attempt found"
        )

    # Calculate score
    questions = db.query(QuizQuestion).filter(
        QuizQuestion.quiz_id == quiz_id
    ).all()

    total_points = sum(q.points for q in questions)
    earned_points = 0

    for question in questions:
        question_id = str(question.id)
        if question_id in submission.answers:
            user_answer = submission.answers[question_id]

            if question.question_type == "multiple_choice":
                # Check if the selected option is correct
                if question.options:
                    for option in question.options:
                        if option.get("id") == user_answer and option.get("is_correct"):
                            earned_points += question.points
                            break
            elif question.question_type == "true_false":
                if str(user_answer).lower() == str(question.correct_answer).lower():
                    earned_points += question.points
            elif question.question_type == "short_answer":
                if str(user_answer).strip().lower() == str(question.correct_answer).strip().lower():
                    earned_points += question.points

    # Update attempt
    attempt.answers = submission.answers
    attempt.score = earned_points
    attempt.max_score = total_points
    attempt.percentage = Decimal(earned_points / total_points * 100) if total_points > 0 else Decimal(0)
    attempt.passed = attempt.percentage >= quiz.passing_score
    attempt.completed_at = datetime.utcnow()

    if attempt.started_at:
        time_diff = attempt.completed_at - attempt.started_at
        attempt.time_taken_seconds = int(time_diff.total_seconds())

    db.commit()
    db.refresh(attempt)

    # If this is a pre-test and passed, unlock first module
    if quiz.quiz_type == "pre_test" and attempt.passed:
        first_module = db.query(Module).filter(
            Module.course_id == quiz.course_id
        ).order_by(Module.order_index).first()

        if first_module and first_module.is_locked:
            first_module.is_locked = False
            db.commit()

    # If lesson quiz passed, mark lesson as complete and find next lesson
    next_lesson_info = None
    if quiz.quiz_type in ("lesson", "lesson_quiz") and attempt.passed and quiz.lesson_id:
        from ..models.course import StudentProgress

        # Mark lesson as complete if not already
        progress = db.query(StudentProgress).filter(
            StudentProgress.enrollment_id == attempt.enrollment_id,
            StudentProgress.lesson_id == quiz.lesson_id
        ).first()

        if not progress:
            progress = StudentProgress(
                enrollment_id=attempt.enrollment_id,
                lesson_id=quiz.lesson_id,
                is_completed=True,
                completed_at=datetime.utcnow()
            )
            db.add(progress)
        elif not progress.is_completed:
            progress.is_completed = True
            progress.completed_at = datetime.utcnow()

        db.commit()

        # Find the next lesson
        current_lesson = db.query(Lesson).filter(Lesson.id == quiz.lesson_id).first()
        if current_lesson:
            # Get all lessons in order
            all_lessons = db.query(Lesson).join(Module).filter(
                Module.course_id == quiz.course_id
            ).order_by(Module.order_index, Lesson.order_index).all()

            # Find current index and get next
            for i, lesson in enumerate(all_lessons):
                if lesson.id == current_lesson.id and i + 1 < len(all_lessons):
                    next_lesson = all_lessons[i + 1]
                    next_lesson_info = {
                        "id": str(next_lesson.id),
                        "title": next_lesson.title,
                        "module_id": str(next_lesson.module_id)
                    }
                    break

    # If module test passed, unlock next module
    if quiz.quiz_type in ("module", "module_test") and attempt.passed and quiz.module_id:
        current_module = db.query(Module).filter(Module.id == quiz.module_id).first()
        if current_module:
            next_module = db.query(Module).filter(
                Module.course_id == quiz.course_id,
                Module.order_index > current_module.order_index
            ).order_by(Module.order_index).first()

            if next_module and next_module.is_locked:
                next_module.is_locked = False
                # Also unlock lessons in the next module
                for lesson in next_module.lessons:
                    if lesson.is_locked:
                        lesson.is_locked = False
                db.commit()

    # Award XP for quiz completion
    try:
        if attempt.passed:
            # Award 50 XP for passing a quiz
            xp_amount = 50
            # Bonus XP for perfect score
            if attempt.percentage == 100:
                xp_amount = 100
            award_xp(current_user.id, xp_amount, 'quiz_pass', quiz_id, f"Passed quiz: {quiz.title}", db)

            # Update gamification stats
            gamification = get_or_create_gamification(current_user.id, db)
            gamification.quizzes_passed += 1
            db.commit()
            check_and_award_badges(current_user.id, db)
    except Exception as e:
        # Don't fail the request if gamification fails
        pass

    # Recalculate CA score and check for course completion
    course_completed = False
    try:
        if attempt.enrollment_id:
            from .ca_score import calculate_student_ca, check_and_complete_course
            calculate_student_ca(attempt.enrollment_id, db)

            # If this is a final exam, check for course completion
            if quiz.quiz_type == "final_exam" and attempt.passed:
                course_completed = check_and_complete_course(attempt.enrollment_id, db)

            # If this is the last module test, also check for course completion
            if quiz.quiz_type in ("module", "module_test") and attempt.passed and quiz.module_id:
                current_mod = db.query(Module).filter(Module.id == quiz.module_id).first()
                if current_mod:
                    next_mod = db.query(Module).filter(
                        Module.course_id == quiz.course_id,
                        Module.order_index > current_mod.order_index
                    ).first()
                    if not next_mod:
                        # This is the last module - complete the course
                        course_completed = check_and_complete_course(attempt.enrollment_id, db)
    except Exception as e:
        # Don't fail the request if CA calculation fails
        print(f"CA calculation error: {e}")

    # Build response with additional info
    response = QuizAttemptResponse.model_validate(attempt)
    response_dict = response.model_dump()
    response_dict["next_lesson"] = next_lesson_info if 'next_lesson_info' in dir() else None
    response_dict["course_completed"] = course_completed

    return response_dict


@router.get("/{quiz_id}/results", response_model=List[QuizAttemptResponse])
async def get_quiz_results(
    quiz_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.completed_at != None
    ).order_by(QuizAttempt.completed_at.desc()).all()

    return [QuizAttemptResponse.model_validate(a) for a in attempts]


@router.get("/{quiz_id}/attempt/{attempt_id}", response_model=QuizAttemptResponse)
async def get_quiz_attempt(
    quiz_id: UUID,
    attempt_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get a specific quiz attempt with answers."""
    attempt = db.query(QuizAttempt).filter(
        QuizAttempt.id == attempt_id,
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.user_id == current_user.id
    ).first()

    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz attempt not found"
        )

    return QuizAttemptResponse.model_validate(attempt)


@router.get("/{quiz_id}/all-results", response_model=List[QuizAttemptResponse])
async def get_all_quiz_results(
    quiz_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.quiz_id == quiz_id,
        QuizAttempt.completed_at != None
    ).order_by(QuizAttempt.completed_at.desc()).all()

    return [QuizAttemptResponse.model_validate(a) for a in attempts]


# Question Management Endpoints
@router.get("/{quiz_id}/questions")
async def get_quiz_questions(
    quiz_id: UUID,
    include_answers: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get all questions for a quiz."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    questions = db.query(QuizQuestion).filter(
        QuizQuestion.quiz_id == quiz_id
    ).order_by(QuizQuestion.order_index).all()

    user_roles = [role.name for role in current_user.roles]
    is_admin = any(r in user_roles for r in ["superuser", "admin", "lecturer"])

    result = []
    for q in questions:
        question_data = {
            "id": str(q.id),
            "question_text": q.question_text,
            "question_type": q.question_type,
            "options": q.options,
            "points": q.points,
            "explanation": q.explanation if include_answers or is_admin else None,
            "order_index": q.order_index
        }
        if include_answers or is_admin:
            question_data["correct_answer"] = q.correct_answer
        result.append(question_data)

    return result


@router.post("/{quiz_id}/questions")
async def add_question(
    quiz_id: UUID,
    question_data: QuizQuestionCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Add a new question to a quiz."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz not found"
        )

    # Get max order_index
    max_order = db.query(QuizQuestion).filter(
        QuizQuestion.quiz_id == quiz_id
    ).count()

    question = QuizQuestion(
        quiz_id=quiz_id,
        question_text=question_data.question_text,
        question_type=question_data.question_type,
        options=question_data.options,
        correct_answer=question_data.correct_answer,
        explanation=question_data.explanation,
        points=question_data.points,
        order_index=question_data.order_index if question_data.order_index is not None else max_order
    )

    db.add(question)
    db.commit()
    db.refresh(question)

    return {
        "message": "Question added successfully",
        "id": str(question.id),
        "question": {
            "id": str(question.id),
            "question_text": question.question_text,
            "question_type": question.question_type,
            "options": question.options,
            "correct_answer": question.correct_answer,
            "points": question.points,
            "explanation": question.explanation,
            "order_index": question.order_index
        }
    }


@router.put("/questions/{question_id}")
async def update_question(
    question_id: UUID,
    question_data: QuizQuestionCreate,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Update a quiz question."""
    question = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )

    question.question_text = question_data.question_text
    question.question_type = question_data.question_type
    question.options = question_data.options
    question.correct_answer = question_data.correct_answer
    question.explanation = question_data.explanation
    question.points = question_data.points
    if question_data.order_index is not None:
        question.order_index = question_data.order_index

    db.commit()
    db.refresh(question)

    return {
        "message": "Question updated successfully",
        "question": {
            "id": str(question.id),
            "question_text": question.question_text,
            "question_type": question.question_type,
            "options": question.options,
            "correct_answer": question.correct_answer,
            "points": question.points,
            "explanation": question.explanation,
            "order_index": question.order_index
        }
    }


@router.delete("/questions/{question_id}")
async def delete_question(
    question_id: UUID,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Delete a quiz question."""
    question = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )

    db.delete(question)
    db.commit()

    return {"message": "Question deleted successfully"}


@router.patch("/questions/{question_id}/reorder")
async def reorder_question(
    question_id: UUID,
    new_order: int,
    current_user: User = Depends(require_roles(["superuser", "admin", "lecturer"])),
    db: Session = Depends(get_db)
):
    """Reorder a quiz question."""
    question = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found"
        )

    old_order = question.order_index

    # Update other questions' order_index
    if new_order > old_order:
        # Moving down - shift questions up
        db.query(QuizQuestion).filter(
            QuizQuestion.quiz_id == question.quiz_id,
            QuizQuestion.order_index > old_order,
            QuizQuestion.order_index <= new_order
        ).update({"order_index": QuizQuestion.order_index - 1})
    else:
        # Moving up - shift questions down
        db.query(QuizQuestion).filter(
            QuizQuestion.quiz_id == question.quiz_id,
            QuizQuestion.order_index >= new_order,
            QuizQuestion.order_index < old_order
        ).update({"order_index": QuizQuestion.order_index + 1})

    question.order_index = new_order
    db.commit()

    return {"message": "Question reordered successfully"}
