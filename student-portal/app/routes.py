from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, send_from_directory
import requests
import os

bp = Blueprint('main', __name__)


def get_api_url():
    return current_app.config.get('API_URL', 'http://api:8000')


def get_auth_headers():
    token = session.get('access_token')
    if token:
        return {'Authorization': f'Bearer {token}'}
    return {}


def refresh_access_token():
    """Attempt to refresh the access token using the refresh token."""
    refresh_token = session.get('refresh_token')
    if not refresh_token:
        return False

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/auth/refresh",
            json={'refresh_token': refresh_token},
            timeout=10
        )

        if response.status_code == 200:
            data = response.json()
            session['access_token'] = data['access_token']
            if 'refresh_token' in data:
                session['refresh_token'] = data['refresh_token']
            return True
    except:
        pass

    return False


def api_request(method, endpoint, **kwargs):
    """Make an API request with automatic token refresh on 401."""
    url = f"{get_api_url()}{endpoint}"
    kwargs.setdefault('headers', {}).update(get_auth_headers())
    kwargs.setdefault('timeout', 10)

    try:
        response = requests.request(method, url, **kwargs)

        # If unauthorized, try to refresh token
        if response.status_code == 401:
            if refresh_access_token():
                # Update headers with new token and retry
                kwargs['headers'].update(get_auth_headers())
                response = requests.request(method, url, **kwargs)
            else:
                # Refresh failed, clear session
                session.clear()
                return None

        return response
    except Exception as e:
        return None


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'access_token' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function


@bp.route('/')
def index():
    if 'access_token' in session:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('main.login'))


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/auth/login",
                json={'email': email, 'password': password},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()

                # Check if 2FA is required
                if data.get('requires_2fa'):
                    # Store temp token in session for 2FA verification
                    session['2fa_temp_token'] = data.get('temp_token')
                    session['2fa_email'] = email
                    return redirect(url_for('main.verify_2fa'))

                # Normal login flow
                session['access_token'] = data['access_token']
                session['refresh_token'] = data['refresh_token']
                session['user'] = data['user']

                # Check if password change required
                if data['user'].get('must_change_password'):
                    flash('You must change your password before continuing.', 'warning')
                    return redirect(url_for('main.change_password'))

                flash('Welcome back!', 'success')
                return redirect(url_for('main.dashboard'))
            else:
                error = response.json().get('detail', 'Login failed')
                flash(error, 'error')
        except Exception as e:
            flash('Unable to connect to server. Please try again.', 'error')

    return render_template('login.html')


@bp.route('/verify-2fa', methods=['GET', 'POST'])
def verify_2fa():
    # Check if we have a temp token
    temp_token = session.get('2fa_temp_token')
    if not temp_token:
        flash('Please log in first.', 'warning')
        return redirect(url_for('main.login'))

    if request.method == 'POST':
        code = request.form.get('code')

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/auth/login/2fa",
                json={
                    'temp_token': temp_token,
                    'code': code
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()

                # Clear 2FA session data
                session.pop('2fa_temp_token', None)
                session.pop('2fa_email', None)

                # Complete login
                session['access_token'] = data['access_token']
                session['refresh_token'] = data['refresh_token']
                session['user'] = data['user']

                # Check if password change required
                if data['user'].get('must_change_password'):
                    flash('You must change your password before continuing.', 'warning')
                    return redirect(url_for('main.change_password'))

                flash('Welcome back!', 'success')
                return redirect(url_for('main.dashboard'))
            else:
                error = response.json().get('detail', 'Invalid verification code')
                flash(error, 'error')
        except Exception as e:
            flash('Unable to verify code. Please try again.', 'error')

    return render_template('verify_2fa.html', temp_token=temp_token)


@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/auth/forgot-password",
                json={'email': email},
                timeout=10
            )

            # Always show success message to prevent email enumeration
            flash('If an account exists with that email, you will receive password reset instructions.', 'success')
            return redirect(url_for('main.login'))
        except Exception as e:
            flash('Unable to process request. Please try again.', 'error')

    return render_template('forgot_password.html')


@bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.login'))


@bp.route('/dashboard')
@login_required
def dashboard():
    # Check if password change required
    user = session.get('user', {})
    if user.get('must_change_password'):
        flash('You must change your password before continuing.', 'warning')
        return redirect(url_for('main.change_password'))

    # Get enrollments
    response = api_request('GET', '/api/v1/enrollments/')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    enrollments = response.json() if response.status_code == 200 else []

    # Get notifications
    response = api_request('GET', '/api/v1/notifications?unread_only=true')
    notifications = response.json() if response and response.status_code == 200 else []

    # Get daily challenge
    challenge_response = api_request('GET', '/api/v1/gamification/daily-challenge')
    daily_challenge = challenge_response.json() if challenge_response and challenge_response.status_code == 200 else None

    # Get gamification profile
    profile_response = api_request('GET', '/api/v1/gamification/profile')
    gamification = profile_response.json() if profile_response and profile_response.status_code == 200 else {}

    # Get today's schedule
    schedule_response = api_request('GET', '/api/v1/schedules/today')
    today_schedule = schedule_response.json() if schedule_response and schedule_response.status_code == 200 else {'schedules': []}

    # Get CA scores for active enrollments (limit to avoid slow loading)
    ca_scores = []
    for enrollment in enrollments[:3]:  # Only first 3 for dashboard
        if enrollment.get('status') in ['active', 'completed']:
            try:
                ca_response = api_request('GET', f'/api/v1/ca-scores/enrollment/{enrollment.get("id")}')
                if ca_response and ca_response.status_code == 200:
                    ca_scores.append(ca_response.json())
            except:
                pass

    # Get attendance summary
    attendance_summary = {'present': 0, 'absent': 0, 'late': 0, 'total': 0, 'percentage': 100}
    show_attendance = True
    try:
        settings_response = api_request('GET', '/api/v1/settings/show_attendance_to_students')
        if settings_response and settings_response.status_code == 200:
            setting = settings_response.json()
            show_attendance = str(setting.get('value', 'true')).lower() == 'true'
    except:
        pass

    if show_attendance:
        try:
            attendance_response = api_request('GET', '/api/v1/attendance/my')
            if attendance_response and attendance_response.status_code == 200:
                records = attendance_response.json()
                attendance_summary['total'] = len(records)
                attendance_summary['present'] = sum(1 for r in records if r.get('status') == 'present')
                attendance_summary['late'] = sum(1 for r in records if r.get('status') == 'late')
                attendance_summary['absent'] = sum(1 for r in records if r.get('status') == 'absent')
                if attendance_summary['total'] > 0:
                    attendance_summary['percentage'] = int((attendance_summary['present'] + attendance_summary['late']) / attendance_summary['total'] * 100)
        except:
            pass

    return render_template('dashboard.html',
                           enrollments=enrollments,
                           notifications=notifications,
                           daily_challenge=daily_challenge,
                           gamification=gamification,
                           today_schedule=today_schedule,
                           ca_scores=ca_scores,
                           attendance_summary=attendance_summary,
                           show_attendance=show_attendance)


@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        data = {
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'phone': request.form.get('phone'),
            'address': request.form.get('address'),
            'city': request.form.get('city')
        }

        response = api_request('PUT', '/api/v1/users/me', json=data)
        if response is None:
            flash('Session expired. Please log in again.', 'warning')
            return redirect(url_for('main.login'))

        if response.status_code == 200:
            session['user'] = response.json()
            flash('Profile updated successfully!', 'success')
        else:
            flash('Failed to update profile.', 'error')

    return render_template('profile.html', user=session.get('user'))


@bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        data = {
            'current_password': request.form.get('current_password'),
            'new_password': request.form.get('new_password')
        }

        if request.form.get('new_password') != request.form.get('confirm_password'):
            flash('New passwords do not match.', 'error')
            return render_template('change_password.html')

        response = api_request('POST', '/api/v1/auth/change-password', json=data)
        if response is None:
            flash('Session expired. Please log in again.', 'warning')
            return redirect(url_for('main.login'))

        if response.status_code == 200:
            session['user']['must_change_password'] = False
            flash('Password changed successfully!', 'success')
            return redirect(url_for('main.dashboard'))
        else:
            error = response.json().get('detail', 'Failed to change password')
            flash(error, 'error')

    return render_template('change_password.html')


@bp.route('/my-courses')
@login_required
def my_courses():
    response = api_request('GET', '/api/v1/enrollments/')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    enrollments = response.json() if response.status_code == 200 else []

    return render_template('my_courses.html', enrollments=enrollments)


@bp.route('/browse-courses')
@login_required
def browse_courses():
    """Browse all available courses."""
    # Get all published courses
    response = api_request('GET', '/api/v1/courses/?is_published=true&limit=50')
    courses = response.json() if response and response.status_code == 200 else []

    # Get user's enrollments to check which courses they're already enrolled in
    enroll_response = api_request('GET', '/api/v1/enrollments/')
    enrollments = enroll_response.json() if enroll_response and enroll_response.status_code == 200 else []
    enrolled_course_ids = [str(e.get('course_id') or e.get('course', {}).get('id')) for e in enrollments]

    # Get pending payments
    payments_response = api_request('GET', '/api/v1/payments/my-payments')
    payments = payments_response.json() if payments_response and payments_response.status_code == 200 else []
    pending_payment_course_ids = [
        str(p.get('course_id')) for p in payments
        if p.get('status') in ['pending', 'processing', 'awaiting_proof', 'awaiting_approval']
    ]

    return render_template('browse_courses.html',
                          courses=courses,
                          enrolled_course_ids=enrolled_course_ids,
                          pending_payment_course_ids=pending_payment_course_ids)


@bp.route('/course-details/<course_id>')
@login_required
def course_details(course_id):
    """View course details before enrolling."""
    # Get course details
    response = api_request('GET', f'/api/v1/courses/{course_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Course not found.', 'error')
        return redirect(url_for('main.browse_courses'))
    course = response.json()

    # Check if already enrolled
    enroll_response = api_request('GET', '/api/v1/enrollments/')
    enrollments = enroll_response.json() if enroll_response and enroll_response.status_code == 200 else []
    enrolled_course_ids = [str(e.get('course_id') or e.get('course', {}).get('id')) for e in enrollments]
    is_enrolled = str(course_id) in enrolled_course_ids

    # Check for pending payment
    payments_response = api_request('GET', '/api/v1/payments/my-payments')
    payments = payments_response.json() if payments_response and payments_response.status_code == 200 else []
    pending_payment = None
    for p in payments:
        if str(p.get('course_id')) == str(course_id) and p.get('status') in ['pending', 'processing', 'awaiting_proof', 'awaiting_approval']:
            pending_payment = p
            break

    return render_template('course_details.html',
                          course=course,
                          is_enrolled=is_enrolled,
                          pending_payment=pending_payment)


@bp.route('/course/<enrollment_id>')
@login_required
def course_view(enrollment_id):
    # Get enrollment details
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Course not found.', 'error')
        return redirect(url_for('main.my_courses'))
    enrollment = response.json()

    # Get course curriculum
    response = api_request('GET', f'/api/v1/courses/{enrollment["course_id"]}/curriculum')
    curriculum = response.json() if response and response.status_code == 200 else []

    # Get progress
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}/progress')
    progress_list = response.json() if response and response.status_code == 200 else []

    # Create a lookup dict for lesson progress by lesson_id
    progress_by_lesson = {}
    for p in progress_list:
        lesson_id = str(p.get('lesson_id', ''))
        if lesson_id:
            progress_by_lesson[lesson_id] = p

    # Merge progress data into curriculum lessons
    completed_count = 0
    for module in curriculum:
        for lesson in module.get('lessons', []):
            lesson_id = str(lesson.get('id', ''))
            if lesson_id in progress_by_lesson:
                prog = progress_by_lesson[lesson_id]
                lesson['is_completed'] = prog.get('is_completed', False)
                lesson['progress_percentage'] = 100 if lesson['is_completed'] else 0
                if lesson['is_completed']:
                    completed_count += 1
            else:
                lesson['is_completed'] = False
                lesson['progress_percentage'] = 0

        # Fetch module test attempt status if module has a test
        module_test = module.get('module_test')
        if module_test:
            test_id = module_test.get('id')
            if test_id:
                test_results = api_request('GET', f'/api/v1/quizzes/{test_id}/results')
                if test_results and test_results.status_code == 200:
                    attempts = test_results.json()
                    module_test['attempts_used'] = len(attempts)
                    module_test['has_passed'] = any(a.get('passed') for a in attempts)
                    module_test['attempts_remaining'] = max(0, module_test.get('max_attempts', 2) - len(attempts))
                else:
                    module_test['attempts_used'] = 0
                    module_test['has_passed'] = False
                    module_test['attempts_remaining'] = module_test.get('max_attempts', 2)

    # Get gamification data
    gamification = {}
    try:
        gam_response = api_request('GET', '/api/v1/gamification/profile')
        if gam_response and gam_response.status_code == 200:
            gamification = gam_response.json()
    except:
        pass

    # Get streak info
    streak_info = {}
    try:
        streak_response = api_request('GET', '/api/v1/gamification/streak')
        if streak_response and streak_response.status_code == 200:
            streak_info = streak_response.json()
    except:
        pass

    # Get continue learning suggestion
    continue_learning = None
    try:
        continue_response = api_request('GET', '/api/v1/gamification/continue-learning')
        if continue_response and continue_response.status_code == 200:
            continue_learning = continue_response.json()
    except:
        pass

    # Get user preferences (for dark mode)
    preferences = {'dark_mode': False}
    try:
        pref_response = api_request('GET', '/api/v1/gamification/preferences')
        if pref_response and pref_response.status_code == 200:
            preferences = pref_response.json()
    except:
        pass

    # Get CA score for this enrollment
    ca_score = None
    try:
        ca_response = api_request('GET', f'/api/v1/ca-scores/enrollment/{enrollment_id}')
        if ca_response and ca_response.status_code == 200:
            ca_score = ca_response.json()
    except:
        pass

    return render_template('course_view.html',
                           enrollment=enrollment,
                           curriculum=curriculum,
                           gamification=gamification,
                           streak_info=streak_info,
                           continue_learning=continue_learning,
                           preferences=preferences,
                           ca_score=ca_score)


@bp.route('/lesson/<enrollment_id>/<lesson_id>')
@login_required
def lesson_view(enrollment_id, lesson_id):
    # Get lesson details
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}/lessons/{lesson_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Lesson not found.', 'error')
        return redirect(url_for('main.course_view', enrollment_id=enrollment_id))

    lesson = response.json()
    prev_lesson = lesson.get('prev_lesson')
    next_lesson = lesson.get('next_lesson')

    # Check if lesson is bookmarked
    is_bookmarked = False
    bookmarks_response = api_request('GET', '/api/v1/gamification/bookmarks')
    if bookmarks_response and bookmarks_response.status_code == 200:
        bookmarks = bookmarks_response.json()
        is_bookmarked = any(b.get('lesson_id') == lesson_id for b in bookmarks)

    # Get notes for this lesson
    notes = []
    notes_response = api_request('GET', f'/api/v1/gamification/notes/{lesson_id}')
    if notes_response and notes_response.status_code == 200:
        notes = notes_response.json()

    return render_template('lesson_view.html',
                           enrollment_id=enrollment_id,
                           lesson=lesson,
                           prev_lesson=prev_lesson,
                           next_lesson=next_lesson,
                           is_bookmarked=is_bookmarked,
                           notes=notes)


@bp.route('/lesson/<enrollment_id>/<lesson_id>/complete', methods=['POST'])
@login_required
def mark_lesson_complete(enrollment_id, lesson_id):
    response = api_request('POST', f'/api/v1/enrollments/{enrollment_id}/lessons/{lesson_id}/complete')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code == 200:
        flash('Lesson marked as complete!', 'success')
    else:
        flash('Failed to mark lesson as complete.', 'error')

    return redirect(url_for('main.lesson_view', enrollment_id=enrollment_id, lesson_id=lesson_id))


@bp.route('/quiz/<quiz_id>', methods=['GET', 'POST'])
@login_required
def quiz_view(quiz_id):
    response = api_request('GET', f'/api/v1/quizzes/{quiz_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Quiz not found.', 'error')
        return redirect(url_for('main.dashboard'))

    quiz = response.json()

    # Get lesson and course info for navigation after quiz
    lesson_id = quiz.get('lesson_id')
    course_id = quiz.get('course_id')
    next_lesson = None
    current_lesson = None
    enrollment_id = None

    module_test = None  # Module test info if this is the last lesson in a module

    if course_id:
        # Get enrollment ID
        enroll_response = api_request('GET', f'/api/v1/enrollments/course/{course_id}')
        if enroll_response and enroll_response.status_code == 200:
            enrollment = enroll_response.json()
            enrollment_id = enrollment.get('id')

        # Get course curriculum (includes module test info)
        curriculum_response = api_request('GET', f'/api/v1/courses/{course_id}/curriculum')
        curriculum_modules = curriculum_response.json() if curriculum_response and curriculum_response.status_code == 200 else []

        if lesson_id and curriculum_modules:
            # Sort modules by order_index
            curriculum_modules = sorted(curriculum_modules, key=lambda m: m.get('order_index', 0))

            # Build a flat list of lessons in order, tracking module boundaries
            all_lessons = []
            lesson_module_map = {}  # lesson_id -> module data
            for module in curriculum_modules:
                lessons = sorted(module.get('lessons', []), key=lambda l: l.get('order_index', 0))
                for lesson in lessons:
                    lid = str(lesson.get('id', ''))
                    all_lessons.append({
                        'id': lesson.get('id'),
                        'title': lesson.get('title'),
                        'module_title': module.get('title')
                    })
                    lesson_module_map[lid] = module

            # Find current lesson index and get next
            for i, lesson in enumerate(all_lessons):
                if str(lesson.get('id')) == str(lesson_id):
                    current_lesson = lesson
                    current_module = lesson_module_map.get(str(lesson_id))

                    if i + 1 < len(all_lessons):
                        next_lid = str(all_lessons[i + 1].get('id', ''))
                        next_module = lesson_module_map.get(next_lid)

                        # Check if next lesson is in a different module (means this is last lesson in current module)
                        if current_module and next_module and str(current_module.get('id')) != str(next_module.get('id')):
                            # Last lesson in module - check for module test
                            mt = current_module.get('module_test')
                            if mt and current_module.get('require_module_test'):
                                module_test = mt
                            else:
                                next_lesson = all_lessons[i + 1]
                        else:
                            next_lesson = all_lessons[i + 1]
                    else:
                        # This is the last lesson in the entire course
                        if current_module:
                            mt = current_module.get('module_test')
                            if mt and current_module.get('require_module_test'):
                                module_test = mt
                    break

    if request.method == 'POST':
        # Start quiz attempt first (will return existing if already started)
        start_response = api_request('POST', f'/api/v1/quizzes/{quiz_id}/start')

        # Collect answers from form
        answers = {}
        for key, value in request.form.items():
            if key.startswith('q_'):
                question_id = key[2:]  # Remove 'q_' prefix
                answers[question_id] = value

        # Submit quiz attempt to API
        submit_response = api_request('POST', f'/api/v1/quizzes/{quiz_id}/submit', json={'answers': answers})
        if submit_response and submit_response.status_code == 200:
            result = submit_response.json()
            # Calculate score percentage for display
            if result.get('percentage'):
                score = float(result.get('percentage', 0))
            elif result.get('score') is not None and result.get('max_score'):
                score = (result['score'] / result['max_score']) * 100
            else:
                score = 0
            result['score'] = score
            result['passed'] = result.get('passed', score >= quiz.get('passing_score', 70))

            # Calculate attempts remaining
            attempts_remaining = 0
            max_attempts = quiz.get('max_attempts', 3)
            results_response = api_request('GET', f'/api/v1/quizzes/{quiz_id}/results')
            if results_response and results_response.status_code == 200:
                attempts_used = len(results_response.json())
                attempts_remaining = max(0, max_attempts - attempts_used)

            flash(f'Quiz submitted! Your score: {score:.0f}%', 'success')
            return render_template('quiz_result.html',
                                   quiz=quiz,
                                   result=result,
                                   lesson_id=lesson_id,
                                   enrollment_id=enrollment_id,
                                   next_lesson=next_lesson,
                                   module_test=module_test if result.get('passed') else None,
                                   attempts_remaining=attempts_remaining)
        else:
            error_msg = 'Failed to submit quiz.'
            if submit_response:
                try:
                    error_data = submit_response.json()
                    error_msg = error_data.get('detail', error_msg)
                except:
                    pass
            flash(error_msg, 'error')

    else:
        # GET request - start a quiz attempt
        start_response = api_request('POST', f'/api/v1/quizzes/{quiz_id}/start')
        if start_response and start_response.status_code == 200:
            # Attempt started successfully
            pass
        elif start_response and start_response.status_code == 400:
            # Might already have an active attempt, which is fine
            pass

    return render_template('quiz_view.html', quiz=quiz)


@bp.route('/quiz/<quiz_id>/export/<attempt_id>')
@login_required
def export_quiz_result(quiz_id, attempt_id):
    """Export quiz results with questions and answers as a printable page."""
    # Get quiz details with questions and answers
    response = api_request('GET', f'/api/v1/quizzes/{quiz_id}?include_answers=true')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Quiz not found.', 'error')
        return redirect(url_for('main.dashboard'))

    quiz = response.json()

    # Get the specific attempt details
    attempt_response = api_request('GET', f'/api/v1/quizzes/{quiz_id}/attempt/{attempt_id}')
    if attempt_response and attempt_response.status_code == 200:
        attempt = attempt_response.json()
    else:
        # Fallback: get latest attempt
        results_response = api_request('GET', f'/api/v1/quizzes/{quiz_id}/results')
        if results_response and results_response.status_code == 200:
            results = results_response.json()
            attempt = results[0] if results else None
        else:
            attempt = None

    if not attempt:
        flash('Quiz attempt not found.', 'error')
        return redirect(url_for('main.dashboard'))

    # Get user info
    user_response = api_request('GET', '/api/v1/users/me')
    user = user_response.json() if user_response and user_response.status_code == 200 else {}

    return render_template('quiz_export.html',
                           quiz=quiz,
                           attempt=attempt,
                           user=user)


@bp.route('/certificates')
@login_required
def certificates():
    # Get completed enrollments with certificates
    response = api_request('GET', '/api/v1/enrollments?status=completed')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    completed = response.json() if response.status_code == 200 else []

    return render_template('certificates.html', completed_courses=completed)


@bp.route('/notifications')
@login_required
def notifications():
    response = api_request('GET', '/api/v1/notifications')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    notifications = response.json() if response.status_code == 200 else []

    return render_template('notifications.html', notifications=notifications)


@bp.route('/uploads/<path:filename>')
def serve_upload(filename):
    """Serve uploaded files from the uploads directory (public access for images)."""
    # The uploads volume is mounted at /app/uploads, not relative to app root
    uploads_dir = '/app/uploads'
    return send_from_directory(uploads_dir, filename)


# ============================================
# GAMIFICATION ROUTES
# ============================================

@bp.route('/leaderboard')
@login_required
def leaderboard():
    """Show the XP leaderboard."""
    # Get leaderboard data
    response = api_request('GET', '/api/v1/gamification/leaderboard?limit=50')
    leaderboard_data = response.json() if response and response.status_code == 200 else []

    # Get user's gamification profile
    profile_response = api_request('GET', '/api/v1/gamification/profile')
    profile = profile_response.json() if profile_response and profile_response.status_code == 200 else {}

    return render_template('leaderboard.html',
                           leaderboard=leaderboard_data,
                           profile=profile)


@bp.route('/settings')
@login_required
def settings():
    """User settings and preferences page."""
    # Get user preferences
    pref_response = api_request('GET', '/api/v1/gamification/preferences')
    preferences = pref_response.json() if pref_response and pref_response.status_code == 200 else {}

    # Get user's bookmarks
    bookmarks_response = api_request('GET', '/api/v1/gamification/bookmarks')
    bookmarks = bookmarks_response.json() if bookmarks_response and bookmarks_response.status_code == 200 else []

    return render_template('settings.html',
                           user=session.get('user'),
                           preferences=preferences,
                           bookmarks=bookmarks)


@bp.route('/settings/update', methods=['POST'])
@login_required
def update_settings():
    """Update user preferences."""
    data = {
        'dark_mode': request.form.get('dark_mode') == 'on',
        'email_notifications': request.form.get('email_notifications') == 'on',
        'weekly_report': request.form.get('weekly_report') == 'on'
    }

    response = api_request('PATCH', '/api/v1/gamification/preferences', json=data)
    if response and response.status_code == 200:
        flash('Settings updated successfully!', 'success')
    else:
        flash('Failed to update settings.', 'error')

    return redirect(url_for('main.settings'))


# ============================================
# API PROXY ROUTES (for AJAX calls)
# ============================================

@bp.route('/api/bookmark/<lesson_id>', methods=['POST', 'DELETE'])
@login_required
def toggle_bookmark(lesson_id):
    """Toggle bookmark for a lesson."""
    from flask import jsonify

    if request.method == 'POST':
        response = api_request('POST', f'/api/v1/gamification/bookmarks/{lesson_id}')
    else:
        response = api_request('DELETE', f'/api/v1/gamification/bookmarks/{lesson_id}')

    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Failed to toggle bookmark'}), 400


@bp.route('/api/notes/<lesson_id>', methods=['GET', 'POST'])
@login_required
def handle_notes(lesson_id):
    """Get or create notes for a lesson."""
    from flask import jsonify

    if request.method == 'GET':
        response = api_request('GET', f'/api/v1/gamification/notes/{lesson_id}')
        if response and response.status_code == 200:
            return jsonify(response.json())
        return jsonify([])

    else:  # POST
        data = request.get_json()
        response = api_request('POST', f'/api/v1/gamification/notes/{lesson_id}', json=data)
        if response and response.status_code == 200:
            return jsonify(response.json())
        return jsonify({'error': 'Failed to save note'}), 400


@bp.route('/api/notes/<note_id>', methods=['DELETE'])
@login_required
def delete_note(note_id):
    """Delete a note."""
    from flask import jsonify

    response = api_request('DELETE', f'/api/v1/gamification/notes/{note_id}')
    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Failed to delete note'}), 400


# ============================================
# FLASHCARDS ROUTES
# ============================================

@bp.route('/flashcards')
@login_required
def flashcards():
    """Flashcard study page."""
    # Get all flashcards
    response = api_request('GET', '/api/v1/gamification/flashcards')
    flashcards_data = response.json() if response and response.status_code == 200 else []

    # Get study session (cards due for review)
    study_response = api_request('GET', '/api/v1/gamification/flashcards/study?limit=20')
    study_data = study_response.json() if study_response and study_response.status_code == 200 else {'cards': [], 'total_due': 0}

    # Get user's enrollments for course filter
    enrollments_response = api_request('GET', '/api/v1/enrollments/my-enrollments')
    enrollments = enrollments_response.json() if enrollments_response and enrollments_response.status_code == 200 else []

    return render_template('flashcards.html',
                           flashcards=flashcards_data,
                           study_cards=study_data.get('cards', []),
                           total_due=study_data.get('total_due', 0),
                           enrollments=enrollments)


@bp.route('/api/flashcards', methods=['GET', 'POST'])
@login_required
def api_flashcards():
    """API proxy for flashcards."""
    from flask import jsonify

    if request.method == 'GET':
        course_id = request.args.get('course_id')
        url = '/api/v1/gamification/flashcards'
        if course_id:
            url += f'?course_id={course_id}'
        response = api_request('GET', url)
        if response and response.status_code == 200:
            return jsonify(response.json())
        return jsonify([])
    else:  # POST
        data = request.get_json()
        response = api_request('POST', '/api/v1/gamification/flashcards', json=data)
        if response and response.status_code == 200:
            return jsonify(response.json())
        return jsonify({'error': 'Failed to create flashcard'}), 400


@bp.route('/api/flashcards/<flashcard_id>', methods=['PUT', 'DELETE'])
@login_required
def api_flashcard(flashcard_id):
    """API proxy for single flashcard operations."""
    from flask import jsonify

    if request.method == 'PUT':
        data = request.get_json()
        response = api_request('PUT', f'/api/v1/gamification/flashcards/{flashcard_id}', json=data)
    else:  # DELETE
        response = api_request('DELETE', f'/api/v1/gamification/flashcards/{flashcard_id}')

    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Operation failed'}), 400


@bp.route('/api/flashcards/<flashcard_id>/review', methods=['POST'])
@login_required
def api_flashcard_review(flashcard_id):
    """API proxy for flashcard review."""
    from flask import jsonify

    quality = request.args.get('quality', 3, type=int)
    response = api_request('POST', f'/api/v1/gamification/flashcards/{flashcard_id}/review?quality={quality}')
    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Failed to submit review'}), 400


# ============================================
# SCHEDULE ROUTES
# ============================================

@bp.route('/schedule')
@login_required
def schedule():
    """Class schedule page."""
    # Get user's schedule
    response = api_request('GET', '/api/v1/schedules/my-schedule')
    schedule_data = response.json() if response and response.status_code == 200 else {'role': 'student', 'schedules': []}

    # Get today's schedule
    today_response = api_request('GET', '/api/v1/schedules/today')
    today_data = today_response.json() if today_response and today_response.status_code == 200 else {'day': '', 'schedules': []}

    return render_template('schedule.html',
                           schedule=schedule_data,
                           today=today_data)


# ============================================
# DAILY CHALLENGE API PROXY
# ============================================

@bp.route('/api/daily-challenge')
@login_required
def api_daily_challenge():
    """API proxy for daily challenge."""
    from flask import jsonify

    response = api_request('GET', '/api/v1/gamification/daily-challenge')
    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Failed to get daily challenge'}), 400


@bp.route('/api/daily-challenge/progress', methods=['POST'])
@login_required
def api_daily_challenge_progress():
    """API proxy for daily challenge progress."""
    from flask import jsonify

    challenge_type = request.args.get('challenge_type', '')
    amount = request.args.get('amount', 1, type=int)
    response = api_request('POST', f'/api/v1/gamification/daily-challenge/progress?challenge_type={challenge_type}&amount={amount}')
    if response and response.status_code == 200:
        return jsonify(response.json())
    return jsonify({'error': 'Failed to update progress'}), 400


# ============================================
# PRACTICAL EXERCISES ROUTES
# ============================================

@bp.route('/exercises/<enrollment_id>')
@login_required
def course_exercises(enrollment_id):
    """View practical exercises for an enrolled course."""
    # Get enrollment details
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Enrollment not found.', 'error')
        return redirect(url_for('main.my_courses'))

    enrollment = response.json()
    course_id = enrollment.get('course', {}).get('id') or enrollment.get('course_id')

    # Get exercises for this course
    exercises_response = api_request('GET', f'/api/v1/practical-exercises/course/{course_id}')
    exercises = exercises_response.json() if exercises_response and exercises_response.status_code == 200 else []

    return render_template('practical_exercises.html',
                          enrollment=enrollment,
                          exercises=exercises)


@bp.route('/exercises/<enrollment_id>/<exercise_id>')
@login_required
def exercise_detail(enrollment_id, exercise_id):
    """View a specific practical exercise."""
    # Get enrollment details
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Enrollment not found.', 'error')
        return redirect(url_for('main.my_courses'))

    enrollment = response.json()

    # Get exercise details
    exercise_response = api_request('GET', f'/api/v1/practical-exercises/{exercise_id}')
    if exercise_response is None or exercise_response.status_code != 200:
        flash('Exercise not found.', 'error')
        return redirect(url_for('main.course_exercises', enrollment_id=enrollment_id))

    exercise = exercise_response.json()

    return render_template('exercise_detail.html',
                          enrollment=enrollment,
                          exercise=exercise)


@bp.route('/exercises/<enrollment_id>/<exercise_id>/submit', methods=['POST'])
@login_required
def submit_exercise(enrollment_id, exercise_id):
    """Submit a practical exercise."""
    # Get the uploaded file
    if 'submission_file' not in request.files:
        flash('No file uploaded.', 'error')
        return redirect(url_for('main.exercise_detail', enrollment_id=enrollment_id, exercise_id=exercise_id))

    file = request.files['submission_file']
    if file.filename == '':
        flash('No file selected.', 'error')
        return redirect(url_for('main.exercise_detail', enrollment_id=enrollment_id, exercise_id=exercise_id))

    notes = request.form.get('notes', '')

    # Submit to API
    try:
        files = {'file': (file.filename, file.stream, file.content_type)}
        data = {'notes': notes} if notes else {}

        submit_response = requests.post(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/submit",
            files=files,
            data=data,
            headers=get_auth_headers(),
            timeout=60
        )

        if submit_response.status_code == 200:
            flash('Exercise submitted successfully!', 'success')
        else:
            error = submit_response.json().get('detail', 'Failed to submit exercise.')
            flash(error, 'error')
    except Exception as e:
        flash(f'Error submitting exercise: {str(e)}', 'error')

    return redirect(url_for('main.exercise_detail', enrollment_id=enrollment_id, exercise_id=exercise_id))


# ============================================
# CERTIFICATE ROUTES
# ============================================

@bp.route('/certificates/<enrollment_id>/download')
@login_required
def download_certificate(enrollment_id):
    """Generate and download a certificate PDF."""
    # Get enrollment details
    response = api_request('GET', f'/api/v1/enrollments/{enrollment_id}')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if response.status_code != 200:
        flash('Enrollment not found.', 'error')
        return redirect(url_for('main.certificates'))

    enrollment = response.json()

    # Check if course is completed
    if enrollment.get('status') != 'completed':
        flash('Certificate is only available for completed courses.', 'error')
        return redirect(url_for('main.certificates'))

    # Get user info
    user_response = api_request('GET', '/api/v1/users/me')
    user = user_response.json() if user_response and user_response.status_code == 200 else {}

    # Get CA score for this enrollment
    ca_response = api_request('GET', f'/api/v1/ca-scores/enrollment/{enrollment_id}')
    ca_score = ca_response.json() if ca_response and ca_response.status_code == 200 else {}

    # Use course-specific certificate template if available
    course_id = enrollment.get('course', {}).get('id', '') if enrollment.get('course') else ''
    SMS_COURSE_ID = 'f19674ee-3b8f-414b-8650-4eba56047ccb'

    template = 'certificate_export_sms.html' if course_id == SMS_COURSE_ID else 'certificate_export.html'

    return render_template(template,
                          enrollment=enrollment,
                          user=user,
                          ca_score=ca_score)


# ============================================
# PAYMENT ROUTES
# ============================================

@bp.route('/course/<course_id>/pay')
@login_required
def course_payment(course_id):
    """Payment page for a course."""
    # Get course details
    course_response = api_request('GET', f'/api/v1/courses/{course_id}')
    if course_response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    if course_response.status_code != 200:
        flash('Course not found.', 'error')
        return redirect(url_for('main.my_courses'))

    course = course_response.json()

    # Get bank details
    bank_response = api_request('GET', '/api/v1/payments/bank-details')
    bank_details = bank_response.json() if bank_response and bank_response.status_code == 200 else {}

    # Check for existing pending payment
    payments_response = api_request('GET', '/api/v1/payments/my-payments')
    existing_payment = None
    if payments_response and payments_response.status_code == 200:
        payments = payments_response.json()
        for payment in payments:
            if str(payment.get('course_id')) == str(course_id) and payment.get('status') in ['pending', 'processing', 'awaiting_proof', 'awaiting_approval']:
                existing_payment = payment
                break

    return render_template('payment.html',
                          course=course,
                          bank_details=bank_details,
                          existing_payment=existing_payment)


@bp.route('/payments')
@login_required
def my_payments():
    """Payment history page."""
    response = api_request('GET', '/api/v1/payments/my-payments')
    if response is None:
        flash('Session expired. Please log in again.', 'warning')
        return redirect(url_for('main.login'))
    payments = response.json() if response.status_code == 200 else []

    return render_template('payment_history.html', payments=payments)


@bp.route('/api/payments/initiate', methods=['POST'])
@login_required
def initiate_payment():
    """Initiate a new payment."""
    from flask import jsonify

    data = request.get_json()
    response = api_request('POST', '/api/v1/payments/initiate', json=data)

    if response and response.status_code == 200:
        return jsonify(response.json())
    elif response:
        return jsonify(response.json()), response.status_code
    return jsonify({'detail': 'Payment service unavailable'}), 503


@bp.route('/api/payments/<payment_id>/upload-proof', methods=['POST'])
@login_required
def upload_payment_proof(payment_id):
    """Upload proof of payment."""
    from flask import jsonify

    if 'file' not in request.files:
        return jsonify({'detail': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'detail': 'No file selected'}), 400

    notes = request.form.get('notes', '')

    try:
        files = {'file': (file.filename, file.stream, file.content_type)}
        data = {'notes': notes} if notes else {}

        response = requests.post(
            f"{get_api_url()}/api/v1/payments/{payment_id}/upload-proof",
            files=files,
            data=data,
            headers=get_auth_headers(),
            timeout=60
        )

        if response.status_code == 200:
            return jsonify(response.json())
        return jsonify(response.json()), response.status_code
    except Exception as e:
        return jsonify({'detail': str(e)}), 500


@bp.route('/api/payments/<payment_id>/check-status')
@login_required
def check_payment_status(payment_id):
    """Check mobile money payment status."""
    from flask import jsonify

    response = api_request('GET', f'/api/v1/payments/{payment_id}/check-status')
    if response and response.status_code == 200:
        return jsonify(response.json())
    elif response:
        return jsonify(response.json()), response.status_code
    return jsonify({'detail': 'Unable to check payment status'}), 503


@bp.route('/api/payments/<payment_id>')
@login_required
def get_payment(payment_id):
    """Get payment details."""
    from flask import jsonify

    response = api_request('GET', f'/api/v1/payments/{payment_id}')
    if response and response.status_code == 200:
        return jsonify(response.json())
    elif response:
        return jsonify(response.json()), response.status_code
    return jsonify({'detail': 'Payment not found'}), 404
