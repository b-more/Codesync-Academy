from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, send_from_directory, Response
from datetime import datetime, date
import os
import requests

bp = Blueprint('main', __name__)


def get_api_url():
    return current_app.config.get('API_URL', 'http://api:8000')


def get_auth_headers():
    token = session.get('access_token')
    if token:
        return {'Authorization': f'Bearer {token}'}
    return {}


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'access_token' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'access_token' not in session:
            return redirect(url_for('main.login'))
        user = session.get('user', {})
        roles = [r.get('name') for r in user.get('roles', [])]
        allowed = ['superuser', 'admin', 'business_manager', 'accountant', 'supervisor', 'lecturer']
        if not any(role in allowed for role in roles):
            flash('Access denied. Insufficient permissions.', 'error')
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
        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/auth/login",
                json={
                    'email': request.form.get('email'),
                    'password': request.form.get('password')
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                user = data['user']
                roles = [r.get('name') for r in user.get('roles', [])]
                allowed = ['superuser', 'admin', 'business_manager', 'accountant', 'supervisor', 'lecturer']

                if not any(role in allowed for role in roles):
                    flash('Access denied. This portal is for staff only.', 'error')
                    return render_template('login.html')

                session['access_token'] = data['access_token']
                session['refresh_token'] = data['refresh_token']
                session['user'] = user

                flash('Welcome!', 'success')
                return redirect(url_for('main.dashboard'))
            else:
                flash(response.json().get('detail', 'Login failed'), 'error')
        except:
            flash('Connection error. Please try again.', 'error')

    return render_template('login.html')


@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('main.login'))


@bp.route('/dashboard')
@admin_required
def dashboard():
    from datetime import datetime

    # Get dashboard stats
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/reports/dashboard",
            headers=get_auth_headers(),
            timeout=5
        )
        stats = response.json() if response.status_code == 200 else {}
    except:
        stats = {}

    # Get financial summary (income/expenses for today, week, month, year)
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/expenses/summary/dashboard",
            headers=get_auth_headers(),
            timeout=5
        )
        financial_summary = response.json() if response.status_code == 200 else {}
        # Convert numeric fields
        for period in ['today', 'this_week', 'this_month', 'this_year']:
            if period in financial_summary:
                for field in ['income', 'expenses', 'net']:
                    if field in financial_summary[period]:
                        try:
                            financial_summary[period][field] = float(financial_summary[period][field])
                        except (ValueError, TypeError):
                            financial_summary[period][field] = 0.0
    except:
        financial_summary = {}

    # Get pending applications
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/applications?status=pending&limit=5",
            headers=get_auth_headers(),
            timeout=5
        )
        pending_apps = response.json() if response.status_code == 200 else []
    except:
        pending_apps = []

    # Get recent enrollments
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/enrollments?limit=5",
            headers=get_auth_headers(),
            timeout=5
        )
        recent_enrollments = response.json() if response.status_code == 200 else []
    except:
        recent_enrollments = []

    # Get active courses
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses?status=published&limit=5",
            headers=get_auth_headers(),
            timeout=5
        )
        active_courses = response.json() if response.status_code == 200 else []
    except:
        active_courses = []

    # Get recent payments
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/payments?limit=5",
            headers=get_auth_headers(),
            timeout=5
        )
        recent_payments = response.json() if response.status_code == 200 else []
    except:
        recent_payments = []

    # Time-based greeting
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    return render_template('dashboard.html',
        stats=stats,
        pending_apps=pending_apps,
        recent_enrollments=recent_enrollments,
        active_courses=active_courses,
        recent_payments=recent_payments,
        financial_summary=financial_summary,
        greeting=greeting,
        current_date=datetime.now().strftime("%A, %B %d, %Y")
    )


@bp.route('/users')
@admin_required
def users():
    role = request.args.get('role')
    search = request.args.get('search')

    params = {'limit': 50}
    if role:
        params['role'] = role
    if search:
        params['search'] = search

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/users",
            params=params,
            headers=get_auth_headers(),
            timeout=5
        )
        users_list = response.json() if response.status_code == 200 else []
    except:
        users_list = []

    return render_template('users.html', users=users_list)


@bp.route('/users/create', methods=['GET', 'POST'])
@admin_required
def create_user():
    if request.method == 'POST':
        data = {
            'email': request.form.get('email'),
            'password': request.form.get('password'),
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'phone': request.form.get('phone'),
            'roles': request.form.getlist('roles')
        }

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/users",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('User created successfully!', 'success')
                return redirect(url_for('main.users'))
            else:
                flash(response.json().get('detail', 'Error creating user'), 'error')
        except:
            flash('Error creating user.', 'error')

    return render_template('create_user.html')


@bp.route('/courses')
@admin_required
def courses():
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    status = request.args.get('status', '')

    params = {'limit': 100, 'is_published': 'false'}  # Get all courses including drafts
    if search:
        params['search'] = search
    if category:
        params['category_id'] = category

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            params=params,
            headers=get_auth_headers(),
            timeout=5
        )
        courses_list = response.json() if response.status_code == 200 else []
    except:
        courses_list = []

    # Filter by status if specified
    if status == 'published':
        courses_list = [c for c in courses_list if c.get('is_published')]
    elif status == 'draft':
        courses_list = [c for c in courses_list if not c.get('is_published')]

    # Get categories for filter
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/categories",
            headers=get_auth_headers(),
            timeout=5
        )
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    # Calculate stats
    stats = {
        'total': len(courses_list),
        'published': len([c for c in courses_list if c.get('is_published')]),
        'draft': len([c for c in courses_list if not c.get('is_published')]),
        'featured': len([c for c in courses_list if c.get('is_featured')])
    }

    return render_template('courses.html',
                           courses=courses_list,
                           categories=categories,
                           stats=stats,
                           filters={'search': search, 'category': category, 'status': status})


@bp.route('/courses/create', methods=['POST'])
@admin_required
def create_course():
    from slugify import slugify
    import uuid

    title = request.form.get('title')

    # Handle thumbnail - either from URL or file upload
    thumbnail_url = request.form.get('thumbnail_url', '').strip()

    # Check if an image file was uploaded
    if 'course_image' in request.files:
        file = request.files['course_image']
        if file and file.filename:
            # Save the file locally and upload to API or storage
            try:
                # Generate unique filename
                ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else 'jpg'
                filename = f"course_{uuid.uuid4().hex[:8]}.{ext}"

                # Try to upload to API
                upload_response = requests.post(
                    f"{get_api_url()}/api/v1/courses/upload-image",
                    files={'file': (filename, file.read(), file.content_type)},
                    headers=get_auth_headers(),
                    timeout=30
                )

                if upload_response.status_code == 200:
                    upload_data = upload_response.json()
                    thumbnail_url = upload_data.get('url', '')
                else:
                    # If API upload fails, try saving locally
                    import os
                    upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'courses')
                    os.makedirs(upload_dir, exist_ok=True)

                    file.seek(0)  # Reset file pointer
                    filepath = os.path.join(upload_dir, filename)
                    file.save(filepath)
                    thumbnail_url = f"/static/uploads/courses/{filename}"
            except Exception as e:
                # Log error but continue with course creation
                print(f"Image upload error: {str(e)}")

    data = {
        'title': title,
        'slug': slugify(title),
        'short_description': request.form.get('short_description'),
        'full_description': request.form.get('full_description'),
        'category_id': request.form.get('category_id') or None,
        'price': float(request.form.get('price', 0)),
        'duration_hours': int(request.form.get('duration_hours')) if request.form.get('duration_hours') else None,
        'difficulty_level': request.form.get('difficulty_level'),
        'delivery_mode': request.form.get('delivery_mode', 'online'),
        'start_date': request.form.get('start_date') or None,
        'end_date': request.form.get('end_date') or None,
        'prerequisites': request.form.get('prerequisites'),
        'is_featured': 'is_featured' in request.form,
        'thumbnail': thumbnail_url if thumbnail_url else None
    }

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/courses/",
            json=data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Course created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating course'), 'error')
    except Exception as e:
        flash(f'Error creating course: {str(e)}', 'error')

    return redirect(url_for('main.courses'))


@bp.route('/courses/<course_id>')
@admin_required
def course_detail(course_id):
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{course_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        if response.status_code == 200:
            course = response.json()
        else:
            flash('Course not found.', 'error')
            return redirect(url_for('main.courses'))
    except:
        flash('Error loading course.', 'error')
        return redirect(url_for('main.courses'))

    # Get enrollments for this course
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/enrollments/all?course_id={course_id}&limit=50",
            headers=get_auth_headers(),
            timeout=5
        )
        enrollments = response.json() if response.status_code == 200 else []
    except:
        enrollments = []

    return render_template('course_detail.html', course=course, enrollments=enrollments)


@bp.route('/courses/<course_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_course(course_id):
    if request.method == 'POST':
        data = {
            'title': request.form.get('title'),
            'short_description': request.form.get('short_description'),
            'full_description': request.form.get('full_description'),
            'category_id': request.form.get('category_id') or None,
            'price': float(request.form.get('price', 0)),
            'duration_hours': int(request.form.get('duration_hours')) if request.form.get('duration_hours') else None,
            'difficulty_level': request.form.get('difficulty_level'),
            'delivery_mode': request.form.get('delivery_mode', 'online'),
            'start_date': request.form.get('start_date') or None,
            'end_date': request.form.get('end_date') or None,
            'prerequisites': request.form.get('prerequisites'),
            'is_featured': 'is_featured' in request.form
        }

        # Handle image removal
        if 'remove_image' in request.form:
            data['thumbnail'] = None

        # Handle image URL
        thumbnail_url = request.form.get('thumbnail_url')
        if thumbnail_url and thumbnail_url.strip():
            data['thumbnail'] = thumbnail_url.strip()

        try:
            # First update course data
            response = requests.put(
                f"{get_api_url()}/api/v1/courses/{course_id}",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                # Handle image file upload using the dedicated thumbnail endpoint
                course_image = request.files.get('course_image')
                if course_image and course_image.filename:
                    try:
                        # Reset file stream position
                        course_image.seek(0)
                        files = {'file': (course_image.filename, course_image.stream, course_image.content_type)}
                        upload_response = requests.post(
                            f"{get_api_url()}/api/v1/courses/{course_id}/thumbnail",
                            files=files,
                            headers=get_auth_headers(),
                            timeout=30
                        )
                        if upload_response.status_code != 200:
                            flash(f'Course updated but image upload failed: {upload_response.text}', 'warning')
                    except Exception as e:
                        flash(f'Course updated but image upload failed: {str(e)}', 'warning')

                flash('Course updated successfully!', 'success')
                return redirect(url_for('main.course_detail', course_id=course_id))
            else:
                flash(response.json().get('detail', 'Error updating course'), 'error')
        except:
            flash('Error updating course.', 'error')

    # Get course details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{course_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        course = response.json() if response.status_code == 200 else None
    except:
        course = None

    if not course:
        flash('Course not found.', 'error')
        return redirect(url_for('main.courses'))

    # Get categories
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/categories",
            headers=get_auth_headers(),
            timeout=5
        )
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    return render_template('edit_course.html', course=course, categories=categories)


@bp.route('/courses/<course_id>/publish', methods=['POST'])
@admin_required
def publish_course(course_id):
    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/courses/{course_id}",
            json={'is_published': True},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Course published successfully!', 'success')
        else:
            flash('Error publishing course', 'error')
    except:
        flash('Error publishing course.', 'error')

    return redirect(url_for('main.courses'))


@bp.route('/courses/<course_id>/unpublish', methods=['POST'])
@admin_required
def unpublish_course(course_id):
    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/courses/{course_id}",
            json={'is_published': False},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Course unpublished.', 'info')
        else:
            flash('Error unpublishing course', 'error')
    except:
        flash('Error unpublishing course.', 'error')

    return redirect(url_for('main.courses'))


# ==================== Course Content Management ====================

@bp.route('/courses/categories')
@admin_required
def course_categories():
    """Manage course categories."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/categories",
            headers=get_auth_headers(),
            timeout=5
        )
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    return render_template('course_categories.html', categories=categories)


@bp.route('/courses/categories/create', methods=['POST'])
@admin_required
def create_category():
    """Create a new course category."""
    from slugify import slugify
    name = request.form.get('name')
    data = {
        'name': name,
        'slug': slugify(name),
        'description': request.form.get('description'),
        'icon': request.form.get('icon', 'bi-folder'),
        'color': request.form.get('color', '#1a2744')
    }

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/courses/categories",
            json=data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Category created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating category'), 'error')
    except:
        flash('Error creating category.', 'error')

    return redirect(url_for('main.course_categories'))


@bp.route('/courses/categories/<category_id>/delete', methods=['POST'])
@admin_required
def delete_category(category_id):
    """Delete a course category."""
    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/courses/categories/{category_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Category deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting category'), 'error')
    except:
        flash('Error deleting category.', 'error')

    return redirect(url_for('main.course_categories'))


@bp.route('/modules/add', methods=['GET', 'POST'])
@admin_required
def add_module():
    """Add a module to an existing course."""
    # Get all courses for the dropdown
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    if request.method == 'POST':
        course_id = request.form.get('course_id')
        data = {
            'title': request.form.get('title'),
            'description': request.form.get('description'),
            'order_index': int(request.form.get('order_index', 0)),
            'is_locked': 'is_locked' in request.form
        }

        if 'has_unlock_date' in request.form and request.form.get('unlock_date'):
            data['unlock_date'] = request.form.get('unlock_date')

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/courses/{course_id}/modules",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Module created successfully!', 'success')
                return redirect(url_for('main.course_curriculum', course_id=course_id))
            else:
                flash(response.json().get('detail', 'Error creating module'), 'error')
        except:
            flash('Error creating module.', 'error')

    return render_template('add_module.html', courses=courses)


@bp.route('/lessons/add', methods=['GET', 'POST'])
@admin_required
def add_lesson():
    """Add a lesson to an existing module."""
    # Get all courses and their modules
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Build courses with modules
    courses_with_modules = []
    for course in courses:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/courses/{course['id']}/curriculum",
                headers=get_auth_headers(),
                timeout=5
            )
            modules = response.json() if response.status_code == 200 else []
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': modules
            })
        except:
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': []
            })

    if request.method == 'POST':
        course_id = request.form.get('course_id')
        module_id = request.form.get('module_id')
        content_type = request.form.get('content_type', 'video')

        content_url = None
        if content_type == 'video':
            content_url = request.form.get('content_url')
        elif content_type == 'pdf':
            content_url = request.form.get('pdf_url')

        data = {
            'title': request.form.get('title'),
            'description': request.form.get('description'),
            'content_type': content_type,
            'content_url': content_url,
            'content_text': request.form.get('content_text') if content_type == 'text' else None,
            'duration_minutes': int(request.form.get('duration_minutes')) if request.form.get('duration_minutes') else None,
            'order_index': int(request.form.get('order_index', 0)),
            'is_locked': 'is_locked' in request.form,
            'is_preview': 'is_preview' in request.form
        }

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/courses/{course_id}/modules/{module_id}/lessons",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Lesson created successfully!', 'success')
                return redirect(url_for('main.course_curriculum', course_id=course_id))
            else:
                flash(response.json().get('detail', 'Error creating lesson'), 'error')
        except:
            flash('Error creating lesson.', 'error')

    return render_template('add_lesson.html', courses=courses_with_modules)


@bp.route('/quizzes/add', methods=['GET', 'POST'])
@admin_required
def add_quiz():
    """Add a quiz to an existing lesson."""
    # Get all courses, modules, and lessons
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Build nested structure
    courses_data = []
    for course in courses:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/courses/{course['id']}/curriculum",
                headers=get_auth_headers(),
                timeout=5
            )
            modules = response.json() if response.status_code == 200 else []
            courses_data.append({
                'id': course['id'],
                'title': course['title'],
                'modules': modules
            })
        except:
            courses_data.append({
                'id': course['id'],
                'title': course['title'],
                'modules': []
            })

    if request.method == 'POST':
        lesson_id = request.form.get('lesson_id')

        # Parse questions
        questions = []
        question_count = int(request.form.get('question_count', 0))

        for i in range(question_count):
            question_text = request.form.get(f'question_{i}_text')
            if not question_text:
                continue

            question_type = request.form.get(f'question_{i}_type', 'multiple_choice')
            points = int(request.form.get(f'question_{i}_points', 1))
            explanation = request.form.get(f'question_{i}_explanation', '')

            question = {
                'question_text': question_text,
                'question_type': question_type,
                'points': points,
                'explanation': explanation,
                'order_index': i
            }

            if question_type == 'multiple_choice':
                options = []
                correct_option = request.form.get(f'question_{i}_correct')
                for j in range(4):
                    option_text = request.form.get(f'question_{i}_option_{j}')
                    if option_text:
                        options.append({
                            'id': str(j),
                            'text': option_text,
                            'is_correct': str(j) == correct_option
                        })
                question['options'] = options
                question['correct_answer'] = correct_option
            elif question_type == 'true_false':
                question['correct_answer'] = request.form.get(f'question_{i}_correct', 'true')
                question['options'] = [
                    {'id': 'true', 'text': 'True', 'is_correct': question['correct_answer'] == 'true'},
                    {'id': 'false', 'text': 'False', 'is_correct': question['correct_answer'] == 'false'}
                ]

            questions.append(question)

        quiz_data = {
            'lesson_id': lesson_id,
            'title': request.form.get('title'),
            'description': request.form.get('description', ''),
            'quiz_type': request.form.get('quiz_type', 'lesson'),
            'time_limit_minutes': int(request.form.get('time_limit_minutes')) if request.form.get('time_limit_minutes') else None,
            'passing_score': int(request.form.get('passing_score', 70)),
            'max_attempts': int(request.form.get('max_attempts', 3)),
            'shuffle_questions': 'shuffle_questions' in request.form,
            'show_correct_answers': 'show_correct_answers' in request.form,
            'questions': questions
        }

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/quizzes/",
                json=quiz_data,
                headers=get_auth_headers(),
                timeout=15
            )

            if response.status_code == 200:
                flash('Quiz created successfully!', 'success')
                return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
            else:
                flash(response.json().get('detail', 'Error creating quiz'), 'error')
        except Exception as e:
            flash(f'Error creating quiz: {str(e)}', 'error')

    return render_template('add_quiz.html', courses=courses_data)


@bp.route('/courses/tests')
@admin_required
def course_tests():
    """Manage course final tests/exams."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Get final tests for each course
    courses_with_tests = []
    for course in courses:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/quizzes?course_id={course['id']}&quiz_type=final",
                headers=get_auth_headers(),
                timeout=5
            )
            tests = response.json() if response.status_code == 200 else []
            courses_with_tests.append({
                **course,
                'final_test': tests[0] if tests else None
            })
        except:
            courses_with_tests.append({
                **course,
                'final_test': None
            })

    return render_template('course_tests.html', courses=courses_with_tests)


@bp.route('/courses/<course_id>/test/create', methods=['POST'])
@admin_required
def create_course_test(course_id):
    """Create a final test for a course."""
    # Parse questions
    questions = []
    question_count = int(request.form.get('question_count', 0))

    for i in range(question_count):
        question_text = request.form.get(f'question_{i}_text')
        if not question_text:
            continue

        question_type = request.form.get(f'question_{i}_type', 'multiple_choice')
        points = int(request.form.get(f'question_{i}_points', 1))
        explanation = request.form.get(f'question_{i}_explanation', '')

        question = {
            'question_text': question_text,
            'question_type': question_type,
            'points': points,
            'explanation': explanation,
            'order_index': i
        }

        if question_type == 'multiple_choice':
            options = []
            correct_option = request.form.get(f'question_{i}_correct')
            for j in range(4):
                option_text = request.form.get(f'question_{i}_option_{j}')
                if option_text:
                    options.append({
                        'id': str(j),
                        'text': option_text,
                        'is_correct': str(j) == correct_option
                    })
            question['options'] = options
            question['correct_answer'] = correct_option
        elif question_type == 'true_false':
            question['correct_answer'] = request.form.get(f'question_{i}_correct', 'true')
            question['options'] = [
                {'id': 'true', 'text': 'True', 'is_correct': question['correct_answer'] == 'true'},
                {'id': 'false', 'text': 'False', 'is_correct': question['correct_answer'] == 'false'}
            ]

        questions.append(question)

    test_data = {
        'course_id': course_id,
        'title': request.form.get('title'),
        'description': request.form.get('description', ''),
        'quiz_type': 'final',
        'time_limit_minutes': int(request.form.get('time_limit_minutes')) if request.form.get('time_limit_minutes') else None,
        'passing_score': int(request.form.get('passing_score', 70)),
        'max_attempts': int(request.form.get('max_attempts', 1)),
        'shuffle_questions': 'shuffle_questions' in request.form,
        'show_correct_answers': 'show_correct_answers' in request.form,
        'questions': questions
    }

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/quizzes/",
            json=test_data,
            headers=get_auth_headers(),
            timeout=15
        )

        if response.status_code == 200:
            flash('Course test created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating test'), 'error')
    except Exception as e:
        flash(f'Error creating test: {str(e)}', 'error')

    return redirect(url_for('main.course_tests'))


@bp.route('/applications')
@admin_required
def applications():
    status = request.args.get('status', 'pending')

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/applications?status={status}&limit=50",
            headers=get_auth_headers(),
            timeout=5
        )
        apps = response.json() if response.status_code == 200 else []
    except:
        apps = []

    return render_template('applications.html', applications=apps, current_status=status)


@bp.route('/applications/<app_id>')
@admin_required
def application_detail(app_id):
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/applications/{app_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        if response.status_code == 200:
            application = response.json()
        else:
            flash('Application not found.', 'error')
            return redirect(url_for('main.applications'))
    except:
        flash('Error loading application.', 'error')
        return redirect(url_for('main.applications'))

    return render_template('application_detail.html', application=application)


@bp.route('/applications/<app_id>/approve', methods=['POST'])
@admin_required
def approve_application(app_id):
    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/applications/{app_id}/approve",
            headers=get_auth_headers(),
            timeout=15
        )

        if response.status_code == 200:
            flash('Application approved successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error approving application'), 'error')
    except:
        flash('Error processing request.', 'error')

    return redirect(url_for('main.applications'))


@bp.route('/applications/<app_id>/reject', methods=['POST'])
@admin_required
def reject_application(app_id):
    reason = request.form.get('reason', 'Application does not meet requirements')

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/applications/{app_id}/reject",
            params={'rejection_reason': reason},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Application rejected.', 'info')
        else:
            flash(response.json().get('detail', 'Error rejecting application'), 'error')
    except:
        flash('Error processing request.', 'error')

    return redirect(url_for('main.applications'))


@bp.route('/payments')
@admin_required
def payments():
    status_filter = request.args.get('status')
    payment_method = request.args.get('method')

    try:
        url = f"{get_api_url()}/api/v1/payments/admin/all"
        params = []
        if status_filter:
            params.append(f"status_filter={status_filter}")
        if payment_method:
            params.append(f"payment_method={payment_method}")
        if params:
            url += "?" + "&".join(params)

        response = requests.get(url, headers=get_auth_headers(), timeout=10)
        payments_list = response.json() if response.status_code == 200 else []
    except Exception as e:
        payments_list = []
        flash(f'Error loading payments: {str(e)}', 'error')

    # Get pending count for badge
    pending_count = 0
    try:
        pending_response = requests.get(
            f"{get_api_url()}/api/v1/payments/admin/pending",
            headers=get_auth_headers(),
            timeout=5
        )
        if pending_response.status_code == 200:
            pending_count = len(pending_response.json())
    except:
        pass

    return render_template('payments.html',
                          payments=payments_list,
                          pending_count=pending_count,
                          status_filter=status_filter,
                          payment_method=payment_method)


@bp.route('/payments/<payment_id>/approve', methods=['POST'])
@admin_required
def approve_payment(payment_id):
    review_notes = request.form.get('review_notes', '')

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/payments/admin/{payment_id}/approve",
            json={'status': 'approved', 'review_notes': review_notes},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Payment approved successfully. Student has been enrolled.', 'success')
        else:
            error = response.json().get('detail', 'Failed to approve payment')
            flash(error, 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.payments'))


@bp.route('/payments/<payment_id>/reject', methods=['POST'])
@admin_required
def reject_payment(payment_id):
    rejection_reason = request.form.get('rejection_reason', '')

    if not rejection_reason:
        flash('Rejection reason is required.', 'error')
        return redirect(url_for('main.payments'))

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/payments/admin/{payment_id}/reject",
            json={'status': 'rejected', 'rejection_reason': rejection_reason},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Payment rejected.', 'info')
        else:
            error = response.json().get('detail', 'Failed to reject payment')
            flash(error, 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.payments'))


# ============================================
# FEE COLLECTION ROUTES
# ============================================

@bp.route('/fee-collection')
@admin_required
def fee_collection():
    """Fee collection management page."""
    # Get all filter parameters
    status_filter = request.args.get('status')
    search = request.args.get('search')
    course_id = request.args.get('course_id')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    month = request.args.get('month')
    year = request.args.get('year')
    payment_status = request.args.get('payment_status')

    try:
        # Build API request with filters
        url = f"{get_api_url()}/api/v1/fees/accounts"
        params = []
        if status_filter:
            params.append(f"status_filter={status_filter}")
        if search:
            params.append(f"search={search}")
        if course_id:
            params.append(f"course_id={course_id}")
        if date_from:
            params.append(f"date_from={date_from}")
        if date_to:
            params.append(f"date_to={date_to}")
        if month:
            params.append(f"month={month}")
        if year:
            params.append(f"year={year}")
        if payment_status:
            params.append(f"payment_status={payment_status}")
        if params:
            url += "?" + "&".join(params)

        response = requests.get(url, headers=get_auth_headers(), timeout=10)
        accounts = response.json() if response.status_code == 200 else []
    except Exception as e:
        accounts = []
        flash(f'Error loading fee accounts: {str(e)}', 'error')

    # Get statistics
    stats = {'total_students': 0, 'total_fees_expected': 0, 'total_collected': 0,
             'total_outstanding': 0, 'fully_paid_count': 0, 'partial_paid_count': 0, 'unpaid_count': 0}
    try:
        stats_response = requests.get(
            f"{get_api_url()}/api/v1/fees/statistics",
            headers=get_auth_headers(),
            timeout=5
        )
        if stats_response.status_code == 200:
            stats = stats_response.json()
    except:
        pass

    # Get courses that have fee accounts (for filter dropdown)
    courses = []
    try:
        courses_response = requests.get(
            f"{get_api_url()}/api/v1/fees/courses-with-accounts",
            headers=get_auth_headers(),
            timeout=5
        )
        if courses_response.status_code == 200:
            courses = courses_response.json()
    except:
        pass

    # Build filters dict for template
    filters = {
        'status': status_filter,
        'search': search,
        'course_id': course_id,
        'date_from': date_from,
        'date_to': date_to,
        'month': month,
        'year': year,
        'payment_status': payment_status
    }

    return render_template('fee_collection.html',
                          accounts=accounts,
                          stats=stats,
                          courses=courses,
                          filters=filters)


@bp.route('/fee-collection/<account_id>')
@admin_required
def fee_account_detail(account_id):
    """View fee account details and payment history."""
    try:
        # Get account details
        response = requests.get(
            f"{get_api_url()}/api/v1/fees/accounts/{account_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code != 200:
            flash('Fee account not found.', 'error')
            return redirect(url_for('main.fee_collection'))
        account = response.json()

        # Get payment history
        payments_response = requests.get(
            f"{get_api_url()}/api/v1/fees/accounts/{account_id}/payments",
            headers=get_auth_headers(),
            timeout=10
        )
        payments = payments_response.json() if payments_response.status_code == 200 else []

    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('main.fee_collection'))

    return render_template('fee_account_detail.html',
                          account=account,
                          payments=payments)


@bp.route('/fee-collection/<account_id>/collect', methods=['POST'])
@admin_required
def collect_fee(account_id):
    """Collect a payment for a fee account."""
    amount = request.form.get('amount')
    payment_method = request.form.get('payment_method')
    reference_number = request.form.get('reference_number')
    notes = request.form.get('notes')

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/fees/accounts/{account_id}/collect",
            json={
                'amount': float(amount),
                'payment_method': payment_method,
                'reference_number': reference_number,
                'notes': notes
            },
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            flash(f'Payment collected successfully! Receipt: {result.get("receipt_number")}', 'success')
        else:
            error = response.json().get('detail', 'Failed to collect payment')
            flash(error, 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.fee_account_detail', account_id=account_id))


@bp.route('/fee-collection/<account_id>/waiver', methods=['POST'])
@admin_required
def apply_waiver(account_id):
    """Apply a fee waiver."""
    amount = request.form.get('amount')
    reason = request.form.get('reason')

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/fees/accounts/{account_id}/waiver",
            json={
                'amount': float(amount),
                'reason': reason
            },
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Waiver applied successfully!', 'success')
        else:
            error = response.json().get('detail', 'Failed to apply waiver')
            flash(error, 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.fee_account_detail', account_id=account_id))


def convert_numeric_fields(data, fields):
    """Convert string numeric fields to float."""
    for field in fields:
        if field in data and data[field] is not None:
            try:
                data[field] = float(data[field])
            except (ValueError, TypeError):
                data[field] = 0.0
    return data


@bp.route('/receipt/<payment_id>')
@admin_required
def view_receipt(payment_id):
    """View a payment receipt."""
    from datetime import datetime

    try:
        # Get payment details
        response = requests.get(
            f"{get_api_url()}/api/v1/payments/{payment_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code != 200:
            flash('Payment not found', 'error')
            return redirect(url_for('main.fee_collection'))

        payment_data = response.json()

        # Convert payment_date string to datetime if it's a string
        if payment_data.get('payment_date') and isinstance(payment_data['payment_date'], str):
            payment_data['payment_date'] = datetime.fromisoformat(payment_data['payment_date'].replace('Z', '+00:00'))

        # Convert numeric fields
        payment_data = convert_numeric_fields(payment_data, ['amount'])

        # Create a simple object for template access
        class PaymentObj:
            def __init__(self, data):
                for key, value in data.items():
                    setattr(self, key, value)

        payment = PaymentObj(payment_data)

        # Get student info
        student_response = requests.get(
            f"{get_api_url()}/api/v1/users/{payment_data['user_id']}",
            headers=get_auth_headers(),
            timeout=10
        )
        student = PaymentObj(student_response.json()) if student_response.status_code == 200 else PaymentObj({'first_name': 'Unknown', 'last_name': 'Student', 'email': '', 'phone': ''})

        # Get course info (use by-id endpoint)
        course_response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{payment_data['course_id']}",
            headers=get_auth_headers(),
            timeout=10
        )
        if course_response.status_code == 200:
            course_data = course_response.json()
            # Convert date strings to date objects
            if course_data.get('start_date') and isinstance(course_data['start_date'], str):
                course_data['start_date'] = datetime.strptime(course_data['start_date'], '%Y-%m-%d').date()
            if course_data.get('end_date') and isinstance(course_data['end_date'], str):
                course_data['end_date'] = datetime.strptime(course_data['end_date'], '%Y-%m-%d').date()
            # Convert numeric fields
            course_data = convert_numeric_fields(course_data, ['price', 'discount_price'])
            course = PaymentObj(course_data)
        else:
            course = PaymentObj({'title': 'Unknown Course', 'price': 0})

        # Get fee account info if available
        fee_account = None
        if payment_data.get('fee_account_id'):
            fee_response = requests.get(
                f"{get_api_url()}/api/v1/fees/accounts/{payment_data['fee_account_id']}",
                headers=get_auth_headers(),
                timeout=10
            )
            if fee_response.status_code == 200:
                fee_data = fee_response.json()
                # Convert numeric fields
                fee_data = convert_numeric_fields(fee_data, ['total_fee', 'amount_paid', 'balance', 'waiver_amount'])
                fee_account = PaymentObj(fee_data)

        # Get school settings
        settings = {}
        try:
            settings_response = requests.get(
                f"{get_api_url()}/api/v1/settings/notification-config/general",
                headers=get_auth_headers(),
                timeout=5
            )
            if settings_response.status_code == 200:
                settings = settings_response.json()
        except:
            pass

        return render_template('receipt.html',
                             payment=payment,
                             student=student,
                             course=course,
                             fee_account=fee_account,
                             settings=settings,
                             now=datetime.now())

    except Exception as e:
        flash(f'Error loading receipt: {str(e)}', 'error')
        return redirect(url_for('main.fee_collection'))


@bp.route('/receipt/<payment_id>/download')
@admin_required
def download_receipt(payment_id):
    """Download a payment receipt as PDF."""
    from datetime import datetime
    import io

    try:
        # Get payment details
        response = requests.get(
            f"{get_api_url()}/api/v1/payments/{payment_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code != 200:
            flash('Payment not found', 'error')
            return redirect(url_for('main.fee_collection'))

        payment_data = response.json()

        # Convert payment_date string to datetime
        if payment_data.get('payment_date') and isinstance(payment_data['payment_date'], str):
            payment_data['payment_date'] = datetime.fromisoformat(payment_data['payment_date'].replace('Z', '+00:00'))

        # Convert numeric fields
        payment_data = convert_numeric_fields(payment_data, ['amount'])

        class PaymentObj:
            def __init__(self, data):
                for key, value in data.items():
                    setattr(self, key, value)

        payment = PaymentObj(payment_data)

        # Get student info
        student_response = requests.get(
            f"{get_api_url()}/api/v1/users/{payment_data['user_id']}",
            headers=get_auth_headers(),
            timeout=10
        )
        student = PaymentObj(student_response.json()) if student_response.status_code == 200 else PaymentObj({'first_name': 'Unknown', 'last_name': 'Student', 'email': '', 'phone': ''})

        # Get course info (use by-id endpoint)
        course_response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{payment_data['course_id']}",
            headers=get_auth_headers(),
            timeout=10
        )
        if course_response.status_code == 200:
            course_data = course_response.json()
            # Convert date strings to date objects
            if course_data.get('start_date') and isinstance(course_data['start_date'], str):
                course_data['start_date'] = datetime.strptime(course_data['start_date'], '%Y-%m-%d').date()
            if course_data.get('end_date') and isinstance(course_data['end_date'], str):
                course_data['end_date'] = datetime.strptime(course_data['end_date'], '%Y-%m-%d').date()
            # Convert numeric fields
            course_data = convert_numeric_fields(course_data, ['price', 'discount_price'])
            course = PaymentObj(course_data)
        else:
            course = PaymentObj({'title': 'Unknown Course', 'price': 0})

        # Get fee account
        fee_account = None
        if payment_data.get('fee_account_id'):
            fee_response = requests.get(
                f"{get_api_url()}/api/v1/fees/accounts/{payment_data['fee_account_id']}",
                headers=get_auth_headers(),
                timeout=10
            )
            if fee_response.status_code == 200:
                fee_data = fee_response.json()
                # Convert numeric fields
                fee_data = convert_numeric_fields(fee_data, ['total_fee', 'amount_paid', 'balance', 'waiver_amount'])
                fee_account = PaymentObj(fee_data)

        settings = {}

        # Render HTML
        html_content = render_template('receipt.html',
                                      payment=payment,
                                      student=student,
                                      course=course,
                                      fee_account=fee_account,
                                      settings=settings,
                                      now=datetime.now())

        # Return as HTML file for printing (PDF generation would require additional library)
        from flask import Response
        response = Response(html_content, mimetype='text/html')
        response.headers['Content-Disposition'] = f'attachment; filename=Receipt_{payment.receipt_number}.html'
        return response

    except Exception as e:
        flash(f'Error downloading receipt: {str(e)}', 'error')
        return redirect(url_for('main.fee_collection'))


# ============================================
# EXPENSE MANAGEMENT ROUTES
# ============================================

@bp.route('/expenses')
@admin_required
def expenses():
    """Expense management page."""
    category_id = request.args.get('category_id')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')

    try:
        # Get expense categories
        cat_response = requests.get(
            f"{get_api_url()}/api/v1/expenses/categories",
            headers=get_auth_headers(),
            timeout=10
        )
        categories = cat_response.json() if cat_response.status_code == 200 else []

        # Get expenses with filters
        url = f"{get_api_url()}/api/v1/expenses/"
        params = []
        if category_id:
            params.append(f"category_id={category_id}")
        if date_from:
            params.append(f"date_from={date_from}")
        if date_to:
            params.append(f"date_to={date_to}")
        if params:
            url += "?" + "&".join(params)

        exp_response = requests.get(url, headers=get_auth_headers(), timeout=10)
        expenses_list = exp_response.json() if exp_response.status_code == 200 else []

        # Get dashboard summary
        summary_response = requests.get(
            f"{get_api_url()}/api/v1/expenses/summary/dashboard",
            headers=get_auth_headers(),
            timeout=10
        )
        summary = summary_response.json() if summary_response.status_code == 200 else {}

    except Exception as e:
        categories = []
        expenses_list = []
        summary = {}
        flash(f'Error loading expenses: {str(e)}', 'error')

    filters = {
        'category_id': category_id,
        'date_from': date_from,
        'date_to': date_to
    }

    return render_template('expenses.html',
                          categories=categories,
                          expenses=expenses_list,
                          summary=summary,
                          filters=filters)


@bp.route('/expenses/add', methods=['GET', 'POST'])
@admin_required
def add_expense():
    """Add a new expense."""
    if request.method == 'POST':
        try:
            data = {
                'category_id': request.form.get('category_id'),
                'amount': float(request.form.get('amount')),
                'description': request.form.get('description'),
                'vendor': request.form.get('vendor'),
                'reference_number': request.form.get('reference_number'),
                'expense_date': request.form.get('expense_date'),
                'payment_method': request.form.get('payment_method'),
                'payment_status': request.form.get('payment_status', 'paid'),
                'notes': request.form.get('notes')
            }

            response = requests.post(
                f"{get_api_url()}/api/v1/expenses/",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Expense added successfully!', 'success')
                return redirect(url_for('main.expenses'))
            else:
                error = response.json().get('detail', 'Failed to add expense')
                flash(error, 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # GET request - show form
    try:
        cat_response = requests.get(
            f"{get_api_url()}/api/v1/expenses/categories",
            headers=get_auth_headers(),
            timeout=10
        )
        categories = cat_response.json() if cat_response.status_code == 200 else []
    except:
        categories = []

    return render_template('expense_form.html', categories=categories, expense=None)


@bp.route('/expenses/<expense_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_expense(expense_id):
    """Edit an expense."""
    if request.method == 'POST':
        try:
            data = {
                'category_id': request.form.get('category_id'),
                'amount': float(request.form.get('amount')),
                'description': request.form.get('description'),
                'vendor': request.form.get('vendor'),
                'reference_number': request.form.get('reference_number'),
                'expense_date': request.form.get('expense_date'),
                'payment_method': request.form.get('payment_method'),
                'payment_status': request.form.get('payment_status', 'paid'),
                'notes': request.form.get('notes')
            }

            response = requests.put(
                f"{get_api_url()}/api/v1/expenses/{expense_id}",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Expense updated successfully!', 'success')
                return redirect(url_for('main.expenses'))
            else:
                error = response.json().get('detail', 'Failed to update expense')
                flash(error, 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # GET request
    try:
        exp_response = requests.get(
            f"{get_api_url()}/api/v1/expenses/{expense_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        expense = exp_response.json() if exp_response.status_code == 200 else None

        cat_response = requests.get(
            f"{get_api_url()}/api/v1/expenses/categories",
            headers=get_auth_headers(),
            timeout=10
        )
        categories = cat_response.json() if cat_response.status_code == 200 else []
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('main.expenses'))

    return render_template('expense_form.html', categories=categories, expense=expense)


@bp.route('/expenses/<expense_id>/delete', methods=['POST'])
@admin_required
def delete_expense(expense_id):
    """Delete an expense."""
    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/expenses/{expense_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Expense deleted successfully!', 'success')
        else:
            flash('Failed to delete expense', 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.expenses'))


@bp.route('/expenses/categories')
@admin_required
def expense_categories():
    """Manage expense categories."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/expenses/categories",
            headers=get_auth_headers(),
            timeout=10
        )
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    return render_template('expense_categories.html', categories=categories)


@bp.route('/expenses/categories/add', methods=['POST'])
@admin_required
def add_expense_category():
    """Add expense category."""
    try:
        data = {
            'name': request.form.get('name'),
            'description': request.form.get('description'),
            'icon': request.form.get('icon', 'bi-tag'),
            'color': request.form.get('color', '#6c757d'),
            'budget_limit': float(request.form.get('budget_limit')) if request.form.get('budget_limit') else None
        }

        response = requests.post(
            f"{get_api_url()}/api/v1/expenses/categories",
            json=data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Category added successfully!', 'success')
        else:
            flash('Failed to add category', 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.expense_categories'))


@bp.route('/reports')
@admin_required
def reports():
    return render_template('reports.html')


@bp.route('/settings')
@admin_required
def settings():
    # Load current settings
    email_config = {}
    sms_config = {}
    general_config = {}

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/settings/notification-config/all",
            headers=get_auth_headers(),
            timeout=5
        )
        if response.status_code == 200:
            config = response.json()
            email_config = {
                'smtp_host': config.get('smtp_host', 'smtp.gmail.com'),
                'smtp_port': config.get('smtp_port', '587'),
                'smtp_username': config.get('smtp_username', ''),
                'smtp_password': config.get('smtp_password', ''),
                'email_from_name': config.get('email_from_name', 'CodeSync Academy'),
                'email_from': config.get('email_from', '')
            }
            sms_config = {
                'sms_api_url': config.get('sms_api_url', ''),
                'sms_api_key': config.get('sms_api_key', ''),
                'sms_sender_id': config.get('sms_sender_id', '')
            }
    except:
        pass

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/settings?category=general",
            headers=get_auth_headers(),
            timeout=5
        )
        if response.status_code == 200:
            for setting in response.json():
                general_config[setting['setting_key']] = setting['setting_value']
    except:
        pass

    return render_template('settings.html',
                          email_config=email_config,
                          sms_config=sms_config,
                          general_config=general_config)


@bp.route('/settings/email', methods=['POST'])
@admin_required
def save_email_settings():
    """Save email/SMTP configuration."""
    config = {
        'smtp_host': request.form.get('smtp_host', 'smtp.gmail.com'),
        'smtp_port': request.form.get('smtp_port', '587'),
        'smtp_username': request.form.get('smtp_username'),
        'smtp_password': request.form.get('smtp_password'),
        'email_from_name': request.form.get('email_from_name', 'CodeSync Academy'),
        'email_from': request.form.get('email_from') or request.form.get('smtp_username')
    }

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/settings/notification-config/all",
            json=config,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Email settings saved successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error saving email settings'), 'error')
    except Exception as e:
        flash(f'Error saving settings: {str(e)}', 'error')

    return redirect(url_for('main.settings') + '#email')


@bp.route('/settings/email/test', methods=['POST'])
@admin_required
def test_email():
    """Send a test email to verify SMTP configuration."""
    test_recipient = request.form.get('test_email')

    if not test_recipient:
        flash('Please provide a test email address.', 'warning')
        return redirect(url_for('main.settings') + '#email')

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/notifications/test-email",
            params={'recipient': test_recipient},
            headers=get_auth_headers(),
            timeout=30
        )

        if response.status_code == 200:
            flash(f'Test email sent successfully to {test_recipient}!', 'success')
        else:
            flash(response.json().get('detail', 'Failed to send test email'), 'error')
    except Exception as e:
        flash(f'Error sending test email: {str(e)}', 'error')

    return redirect(url_for('main.settings') + '#email')


@bp.route('/settings/sms', methods=['POST'])
@admin_required
def save_sms_settings():
    """Save SMS configuration."""
    config = {
        'sms_api_url': request.form.get('sms_api_url'),
        'sms_api_key': request.form.get('sms_api_key'),
        'sms_sender_id': request.form.get('sms_sender_id')
    }

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/settings/notification-config/all",
            json=config,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('SMS settings saved successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error saving SMS settings'), 'error')
    except Exception as e:
        flash(f'Error saving settings: {str(e)}', 'error')

    return redirect(url_for('main.settings') + '#sms')


@bp.route('/settings/general', methods=['POST'])
@admin_required
def save_general_settings():
    """Save general settings."""
    settings_to_save = {
        'company_name': request.form.get('company_name', 'CodeSync Academy'),
        'company_tagline': request.form.get('company_tagline', "Transforming Zambia's Digital Future")
    }

    try:
        for key, value in settings_to_save.items():
            response = requests.put(
                f"{get_api_url()}/api/v1/settings/{key}",
                json={'setting_value': value, 'setting_type': 'string'},
                headers=get_auth_headers(),
                timeout=10
            )

        flash('General settings saved successfully!', 'success')
    except Exception as e:
        flash(f'Error saving settings: {str(e)}', 'error')

    return redirect(url_for('main.settings') + '#general')


# Curriculum Management
@bp.route('/courses/<course_id>/curriculum')
@admin_required
def course_curriculum(course_id):
    """View and manage course curriculum (modules, lessons, quizzes, materials)."""
    # Get course details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{course_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        course = response.json() if response.status_code == 200 else None
    except:
        course = None

    if not course:
        flash('Course not found.', 'error')
        return redirect(url_for('main.courses'))

    # Get curriculum (modules with lessons)
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/{course_id}/curriculum",
            headers=get_auth_headers(),
            timeout=5
        )
        curriculum = response.json() if response.status_code == 200 else []
    except:
        curriculum = []

    return render_template('course_curriculum.html', course=course, curriculum=curriculum)


@bp.route('/courses/<course_id>/modules/create', methods=['POST'])
@admin_required
def create_module(course_id):
    """Create a new module with enhanced settings."""
    data = {
        'title': request.form.get('title'),
        'description': request.form.get('description'),
        'order_index': int(request.form.get('order_index', 0)),
        'is_locked': 'is_locked' in request.form
    }

    # Handle optional unlock date
    if 'has_unlock_date' in request.form and request.form.get('unlock_date'):
        data['unlock_date'] = request.form.get('unlock_date')

    # Handle optional duration
    if request.form.get('duration_hours'):
        try:
            data['duration_hours'] = float(request.form.get('duration_hours'))
        except ValueError:
            pass

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/courses/{course_id}/modules",
            json=data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Module created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating module'), 'error')
    except:
        flash('Error creating module.', 'error')

    return redirect(url_for('main.course_curriculum', course_id=course_id))


@bp.route('/courses/<course_id>/modules/<module_id>/lessons/create', methods=['POST'])
@admin_required
def create_lesson(course_id, module_id):
    """Create a new lesson with file upload support."""
    content_type = request.form.get('content_type', 'video')

    # Handle content URL based on content type
    content_url = None
    if content_type == 'video':
        content_url = request.form.get('content_url')
    elif content_type == 'pdf':
        content_url = request.form.get('pdf_url')

    data = {
        'title': request.form.get('title'),
        'description': request.form.get('description'),
        'content_type': content_type,
        'content_url': content_url,
        'content_text': request.form.get('content_text') if content_type == 'text' else None,
        'duration_minutes': int(request.form.get('duration_minutes')) if request.form.get('duration_minutes') else None,
        'order_index': int(request.form.get('order_index', 0)),
        'is_locked': 'is_locked' in request.form,
        'is_preview': 'is_preview' in request.form
    }

    try:
        # First create the lesson
        response = requests.post(
            f"{get_api_url()}/api/v1/courses/{course_id}/modules/{module_id}/lessons",
            json=data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            lesson_data = response.json()
            lesson_id = lesson_data.get('id')

            # Handle file upload if present
            file = None
            if content_type == 'video' and 'video_file' in request.files:
                file = request.files['video_file']
            elif content_type == 'pdf' and 'pdf_file' in request.files:
                file = request.files['pdf_file']

            if file and file.filename:
                try:
                    upload_response = requests.post(
                        f"{get_api_url()}/api/v1/courses/{course_id}/modules/{module_id}/lessons/{lesson_id}/content",
                        files={'file': (file.filename, file.read(), file.content_type)},
                        headers=get_auth_headers(),
                        timeout=120
                    )
                    if upload_response.status_code != 200:
                        flash('Lesson created but file upload failed.', 'warning')
                except Exception as e:
                    flash(f'Lesson created but file upload failed: {str(e)}', 'warning')

            flash('Lesson created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating lesson'), 'error')
    except Exception as e:
        flash(f'Error creating lesson: {str(e)}', 'error')

    return redirect(url_for('main.course_curriculum', course_id=course_id))


@bp.route('/lessons/<lesson_id>')
@admin_required
def lesson_detail(lesson_id):
    """View and edit lesson details, materials, and quiz."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        lesson = response.json() if response.status_code == 200 else None
    except:
        lesson = None

    if not lesson:
        flash('Lesson not found.', 'error')
        return redirect(url_for('main.courses'))

    return render_template('lesson_detail.html', lesson=lesson)


@bp.route('/lessons/<lesson_id>/update', methods=['POST'])
@admin_required
def update_lesson(lesson_id):
    """Update lesson details."""
    params = {
        'title': request.form.get('title'),
        'description': request.form.get('description'),
        'content_type': request.form.get('content_type'),
        'content_url': request.form.get('content_url'),
        'content_text': request.form.get('content_text'),
        'duration_minutes': int(request.form.get('duration_minutes')) if request.form.get('duration_minutes') else None,
        'is_locked': 'is_locked' in request.form,
        'is_preview': 'is_preview' in request.form
    }

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}",
            params={k: v for k, v in params.items() if v is not None},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Lesson updated successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error updating lesson'), 'error')
    except:
        flash('Error updating lesson.', 'error')

    return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))


@bp.route('/lessons/<lesson_id>/materials/create', methods=['POST'])
@admin_required
def create_material(lesson_id):
    """Create a new material for a lesson."""
    # Check if file is uploaded
    if 'file' in request.files and request.files['file'].filename:
        file = request.files['file']
        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}/materials/upload",
                params={
                    'title': request.form.get('title'),
                    'description': request.form.get('description', ''),
                    'is_required': 'is_required' in request.form
                },
                files={'file': (file.filename, file.read(), file.content_type)},
                headers=get_auth_headers(),
                timeout=60
            )

            if response.status_code == 200:
                flash('Material uploaded successfully!', 'success')
            else:
                flash(response.json().get('detail', 'Error uploading material'), 'error')
        except Exception as e:
            flash(f'Error uploading material: {str(e)}', 'error')
    else:
        # Create material with URL
        params = {
            'title': request.form.get('title'),
            'file_url': request.form.get('file_url'),
            'description': request.form.get('description', ''),
            'file_type': request.form.get('file_type', ''),
            'is_required': 'is_required' in request.form
        }

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}/materials",
                params=params,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Material added successfully!', 'success')
            else:
                flash(response.json().get('detail', 'Error adding material'), 'error')
        except:
            flash('Error adding material.', 'error')

    return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))


@bp.route('/materials/<material_id>/delete', methods=['POST'])
@admin_required
def delete_material(material_id):
    """Delete a material."""
    lesson_id = request.form.get('lesson_id')

    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/courses/materials/{material_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Material deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting material'), 'error')
    except:
        flash('Error deleting material.', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/quizzes/<quiz_id>/settings', methods=['POST'])
@admin_required
def update_quiz_settings(quiz_id):
    """Update quiz settings."""
    lesson_id = request.form.get('lesson_id')
    params = {
        'title': request.form.get('title'),
        'description': request.form.get('description'),
        'time_limit_minutes': int(request.form.get('time_limit_minutes')) if request.form.get('time_limit_minutes') else None,
        'passing_score': int(request.form.get('passing_score')) if request.form.get('passing_score') else None,
        'max_attempts': int(request.form.get('max_attempts')) if request.form.get('max_attempts') else None,
        'shuffle_questions': 'shuffle_questions' in request.form,
        'show_correct_answers': 'show_correct_answers' in request.form,
        'is_active': 'is_active' in request.form
    }

    try:
        response = requests.patch(
            f"{get_api_url()}/api/v1/quizzes/{quiz_id}/settings",
            params={k: v for k, v in params.items() if v is not None},
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Quiz settings updated successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error updating quiz settings'), 'error')
    except:
        flash('Error updating quiz settings.', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/lessons/<lesson_id>/quiz/create', methods=['POST'])
@admin_required
def create_quiz(lesson_id):
    """Create a new quiz for a lesson."""
    # Get lesson to determine course_id
    try:
        lesson_response = requests.get(
            f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        if lesson_response.status_code != 200:
            flash('Lesson not found.', 'error')
            return redirect(url_for('main.courses'))
        lesson = lesson_response.json()
    except:
        flash('Error fetching lesson.', 'error')
        return redirect(url_for('main.courses'))

    # Parse questions from form
    questions = []
    question_count = int(request.form.get('question_count', 0))

    for i in range(question_count):
        question_text = request.form.get(f'question_{i}_text')
        if not question_text:
            continue

        question_type = request.form.get(f'question_{i}_type', 'multiple_choice')
        points = int(request.form.get(f'question_{i}_points', 1))
        explanation = request.form.get(f'question_{i}_explanation', '')

        question = {
            'question_text': question_text,
            'question_type': question_type,
            'points': points,
            'explanation': explanation,
            'order_index': i
        }

        if question_type == 'multiple_choice':
            options = []
            correct_option = request.form.get(f'question_{i}_correct')
            for j in range(4):  # Max 4 options
                option_text = request.form.get(f'question_{i}_option_{j}')
                if option_text:
                    options.append({
                        'id': str(j),
                        'text': option_text,
                        'is_correct': str(j) == correct_option
                    })
            question['options'] = options
            question['correct_answer'] = correct_option
        elif question_type == 'true_false':
            question['correct_answer'] = request.form.get(f'question_{i}_correct', 'true')
            question['options'] = [
                {'id': 'true', 'text': 'True', 'is_correct': question['correct_answer'] == 'true'},
                {'id': 'false', 'text': 'False', 'is_correct': question['correct_answer'] == 'false'}
            ]

        questions.append(question)

    # Get module to find course_id
    try:
        module_response = requests.get(
            f"{get_api_url()}/api/v1/courses/{lesson.get('module_id')}/curriculum",
            headers=get_auth_headers(),
            timeout=5
        )
    except:
        pass

    quiz_data = {
        'lesson_id': lesson_id,
        'title': request.form.get('title', f"Quiz: {lesson.get('title')}"),
        'description': request.form.get('description', ''),
        'quiz_type': request.form.get('quiz_type', 'lesson'),
        'time_limit_minutes': int(request.form.get('time_limit_minutes')) if request.form.get('time_limit_minutes') else None,
        'passing_score': int(request.form.get('passing_score', 70)),
        'max_attempts': int(request.form.get('max_attempts', 3)),
        'shuffle_questions': 'shuffle_questions' in request.form,
        'show_correct_answers': 'show_correct_answers' in request.form,
        'questions': questions
    }

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/quizzes/",
            json=quiz_data,
            headers=get_auth_headers(),
            timeout=15
        )

        if response.status_code == 200:
            flash('Quiz created successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error creating quiz'), 'error')
    except Exception as e:
        flash(f'Error creating quiz: {str(e)}', 'error')

    return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))


@bp.route('/quizzes/<quiz_id>/delete', methods=['POST'])
@admin_required
def delete_quiz(quiz_id):
    """Delete a quiz."""
    lesson_id = request.form.get('lesson_id')

    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/quizzes/{quiz_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Quiz deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting quiz'), 'error')
    except:
        flash('Error deleting quiz.', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/quizzes/<quiz_id>/questions/add', methods=['POST'])
@admin_required
def add_question(quiz_id):
    """Add a question to a quiz."""
    lesson_id = request.form.get('lesson_id')
    question_type = request.form.get('question_type', 'multiple_choice')

    question_data = {
        'question_text': request.form.get('question_text'),
        'question_type': question_type,
        'points': int(request.form.get('points', 1)),
        'explanation': request.form.get('explanation', ''),
        'order_index': int(request.form.get('order_index', 0))
    }

    if question_type == 'multiple_choice':
        options = []
        correct_option = request.form.get('correct_option')
        for i in range(4):
            option_text = request.form.get(f'option_{i}')
            if option_text:
                options.append({
                    'id': str(i),
                    'text': option_text,
                    'is_correct': str(i) == correct_option
                })
        question_data['options'] = options
        question_data['correct_answer'] = correct_option
    elif question_type == 'true_false':
        question_data['correct_answer'] = request.form.get('correct_answer', 'true')
        question_data['options'] = [
            {'id': 'true', 'text': 'True', 'is_correct': question_data['correct_answer'] == 'true'},
            {'id': 'false', 'text': 'False', 'is_correct': question_data['correct_answer'] == 'false'}
        ]

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/quizzes/{quiz_id}/questions",
            json=question_data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Question added successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error adding question'), 'error')
    except Exception as e:
        flash(f'Error adding question: {str(e)}', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/questions/<question_id>/update', methods=['POST'])
@admin_required
def update_question(question_id):
    """Update a quiz question."""
    lesson_id = request.form.get('lesson_id')
    question_type = request.form.get('question_type', 'multiple_choice')

    question_data = {
        'question_text': request.form.get('question_text'),
        'question_type': question_type,
        'points': int(request.form.get('points', 1)),
        'explanation': request.form.get('explanation', ''),
    }

    if question_type == 'multiple_choice':
        options = []
        correct_option = request.form.get('correct_option')
        for i in range(4):
            option_text = request.form.get(f'option_{i}')
            if option_text:
                options.append({
                    'id': str(i),
                    'text': option_text,
                    'is_correct': str(i) == correct_option
                })
        question_data['options'] = options
        question_data['correct_answer'] = correct_option
    elif question_type == 'true_false':
        question_data['correct_answer'] = request.form.get('correct_answer', 'true')
        question_data['options'] = [
            {'id': 'true', 'text': 'True', 'is_correct': question_data['correct_answer'] == 'true'},
            {'id': 'false', 'text': 'False', 'is_correct': question_data['correct_answer'] == 'false'}
        ]

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/quizzes/questions/{question_id}",
            json=question_data,
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Question updated successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error updating question'), 'error')
    except Exception as e:
        flash(f'Error updating question: {str(e)}', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/questions/<question_id>/delete', methods=['POST'])
@admin_required
def delete_question(question_id):
    """Delete a quiz question."""
    lesson_id = request.form.get('lesson_id')

    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/quizzes/questions/{question_id}",
            headers=get_auth_headers(),
            timeout=10
        )

        if response.status_code == 200:
            flash('Question deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting question'), 'error')
    except:
        flash('Error deleting question.', 'error')

    if lesson_id:
        return redirect(url_for('main.lesson_detail', lesson_id=lesson_id))
    return redirect(url_for('main.courses'))


@bp.route('/lessons/<lesson_id>/upload-content', methods=['POST'])
@admin_required
def upload_lesson_content(lesson_id):
    """Upload video or PDF content for a lesson."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'No file selected'}), 400

    # Upload to the API
    try:
        # Read file content
        file_content = file.read()
        file.seek(0)  # Reset file pointer

        response = requests.post(
            f"{get_api_url()}/api/v1/courses/lessons/{lesson_id}/content/upload",
            files={'file': (file.filename, file_content, file.content_type)},
            headers=get_auth_headers(),
            timeout=600  # 10 minutes for large video files
        )

        if response.status_code == 200:
            return jsonify(response.json())
        else:
            error_detail = 'Upload failed'
            try:
                error_detail = response.json().get('detail', error_detail)
            except:
                pass
            return jsonify({'error': error_detail}), response.status_code
    except requests.exceptions.Timeout:
        return jsonify({'error': 'Upload timed out. Try a smaller file or try again.'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@bp.route('/uploads/<path:filename>')
def serve_upload(filename):
    """Serve uploaded files from the uploads directory (public access for images)."""
    # The uploads volume is mounted at /app/uploads, not relative to app root
    uploads_dir = '/app/uploads'
    return send_from_directory(uploads_dir, filename)


# ============================================================================
# INSTRUCTOR MANAGEMENT
# ============================================================================

@bp.route('/instructors')
@admin_required
def instructors_list():
    """List all instructors."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/instructors/?active_only=false",
            headers=get_auth_headers(),
            timeout=10
        )
        instructors = response.json() if response.status_code == 200 else []
    except:
        instructors = []
        flash('Error loading instructors', 'error')

    return render_template('instructors_list.html', instructors=instructors)


@bp.route('/instructors/create', methods=['GET', 'POST'])
@admin_required
def create_instructor():
    """Create a new instructor."""
    if request.method == 'POST':
        try:
            import json

            # Build courses_taught JSON
            courses_taught = []
            course_names = request.form.getlist('course_name[]')
            course_descriptions = request.form.getlist('course_description[]')
            course_icons = request.form.getlist('course_icon[]')
            course_colors = request.form.getlist('course_color[]')

            for i, name in enumerate(course_names):
                if name.strip():
                    courses_taught.append({
                        'name': name,
                        'description': course_descriptions[i] if i < len(course_descriptions) else '',
                        'icon': course_icons[i] if i < len(course_icons) else 'bi-book',
                        'color': course_colors[i] if i < len(course_colors) else 'linear-gradient(135deg, #14b8a6, #0d9488)'
                    })

            # Build certifications list
            certifications = [c.strip() for c in request.form.get('certifications', '').split('\n') if c.strip()]

            # Build skills list
            skills = [s.strip() for s in request.form.get('skills', '').split(',') if s.strip()]

            # Build bio paragraphs
            bio_paragraphs = [p.strip() for p in request.form.get('bio_full', '').split('\n\n') if p.strip()]

            data = {
                'name': request.form.get('name'),
                'title': request.form.get('title'),
                'specialty': request.form.get('specialty'),
                'tagline': request.form.get('tagline'),
                'years_experience': int(request.form.get('years_experience', 0)),
                'students_trained': request.form.get('students_trained'),
                'bio_full': json.dumps(bio_paragraphs),
                'certifications': json.dumps(certifications),
                'skills': json.dumps(skills),
                'courses_taught': json.dumps(courses_taught),
                'quote': request.form.get('quote'),
                'linkedin_url': request.form.get('linkedin_url'),
                'twitter_url': request.form.get('twitter_url'),
                'email': request.form.get('email'),
                'display_order': int(request.form.get('display_order', 0))
            }

            response = requests.post(
                f"{get_api_url()}/api/v1/instructors/",
                params=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                result = response.json()
                instructor_id = result.get('id')

                # Upload image if provided
                if 'image' in request.files and request.files['image'].filename:
                    image = request.files['image']
                    try:
                        image.seek(0)
                        files = {'file': (image.filename, image.stream, image.content_type)}
                        upload_response = requests.post(
                            f"{get_api_url()}/api/v1/instructors/{instructor_id}/image",
                            files=files,
                            headers=get_auth_headers(),
                            timeout=30
                        )
                    except Exception as e:
                        flash(f'Instructor created but image upload failed: {str(e)}', 'warning')

                flash('Instructor created successfully!', 'success')
                return redirect(url_for('main.instructors_list'))
            else:
                flash(response.json().get('detail', 'Error creating instructor'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    return render_template('instructor_form.html', instructor=None)


@bp.route('/instructors/<instructor_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_instructor(instructor_id):
    """Edit an instructor."""
    if request.method == 'POST':
        try:
            import json

            # Build courses_taught JSON
            courses_taught = []
            course_names = request.form.getlist('course_name[]')
            course_descriptions = request.form.getlist('course_description[]')
            course_icons = request.form.getlist('course_icon[]')
            course_colors = request.form.getlist('course_color[]')

            for i, name in enumerate(course_names):
                if name.strip():
                    courses_taught.append({
                        'name': name,
                        'description': course_descriptions[i] if i < len(course_descriptions) else '',
                        'icon': course_icons[i] if i < len(course_icons) else 'bi-book',
                        'color': course_colors[i] if i < len(course_colors) else 'linear-gradient(135deg, #14b8a6, #0d9488)'
                    })

            # Build certifications list
            certifications = [c.strip() for c in request.form.get('certifications', '').split('\n') if c.strip()]

            # Build skills list
            skills = [s.strip() for s in request.form.get('skills', '').split(',') if s.strip()]

            # Build bio paragraphs
            bio_paragraphs = [p.strip() for p in request.form.get('bio_full', '').split('\n\n') if p.strip()]

            data = {
                'name': request.form.get('name'),
                'title': request.form.get('title'),
                'specialty': request.form.get('specialty'),
                'tagline': request.form.get('tagline'),
                'years_experience': int(request.form.get('years_experience', 0)),
                'students_trained': request.form.get('students_trained'),
                'bio_full': json.dumps(bio_paragraphs),
                'certifications': json.dumps(certifications),
                'skills': json.dumps(skills),
                'courses_taught': json.dumps(courses_taught),
                'quote': request.form.get('quote'),
                'linkedin_url': request.form.get('linkedin_url'),
                'twitter_url': request.form.get('twitter_url'),
                'email': request.form.get('email'),
                'display_order': int(request.form.get('display_order', 0)),
                'is_active': request.form.get('is_active') == 'on'
            }

            response = requests.put(
                f"{get_api_url()}/api/v1/instructors/{instructor_id}",
                params=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                # Upload image if provided
                if 'image' in request.files and request.files['image'].filename:
                    image = request.files['image']
                    try:
                        image.seek(0)
                        files = {'file': (image.filename, image.stream, image.content_type)}
                        upload_response = requests.post(
                            f"{get_api_url()}/api/v1/instructors/{instructor_id}/image",
                            files=files,
                            headers=get_auth_headers(),
                            timeout=30
                        )
                    except Exception as e:
                        flash(f'Instructor updated but image upload failed: {str(e)}', 'warning')

                flash('Instructor updated successfully!', 'success')
                return redirect(url_for('main.instructors_list'))
            else:
                flash(response.json().get('detail', 'Error updating instructor'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # GET request - fetch instructor data
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/instructors/by-id/{instructor_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            instructor = response.json()
        else:
            flash('Instructor not found', 'error')
            return redirect(url_for('main.instructors_list'))
    except:
        flash('Error loading instructor', 'error')
        return redirect(url_for('main.instructors_list'))

    return render_template('instructor_form.html', instructor=instructor)


@bp.route('/instructors/<instructor_id>/delete', methods=['POST'])
@admin_required
def delete_instructor(instructor_id):
    """Delete an instructor."""
    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/instructors/{instructor_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            flash('Instructor deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting instructor'), 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.instructors_list'))


# ==================== CAREER POSITIONS MANAGEMENT ====================

@bp.route('/careers')
@admin_required
def careers_list():
    """List all job positions."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/positions?active_only=false",
            headers=get_auth_headers(),
            timeout=10
        )
        positions = response.json() if response.status_code == 200 else []
    except:
        positions = []
        flash('Error loading positions', 'error')

    return render_template('careers_list.html', positions=positions)


@bp.route('/careers/create', methods=['GET', 'POST'])
@admin_required
def create_position():
    """Create a new job position."""
    if request.method == 'POST':
        import json

        # Build skills list from comma-separated input
        skills_raw = request.form.get('skills', '')
        skills = [s.strip() for s in skills_raw.split(',') if s.strip()]

        data = {
            'title': request.form.get('title'),
            'department': request.form.get('department'),
            'location': request.form.get('location', 'Lusaka, Zambia'),
            'job_type': request.form.get('job_type', 'Full-time'),
            'experience': request.form.get('experience'),
            'description': request.form.get('description'),
            'requirements': request.form.get('requirements'),
            'responsibilities': request.form.get('responsibilities'),
            'skills': json.dumps(skills),
            'salary_range': request.form.get('salary_range'),
            'application_email': request.form.get('application_email', 'careers@codesync.co.zm'),
            'application_deadline': request.form.get('application_deadline') or None,
            'display_order': int(request.form.get('display_order', 0))
        }

        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/careers/positions",
                params=data,
                headers=get_auth_headers(),
                timeout=10
            )
            if response.status_code == 200:
                flash('Position created successfully!', 'success')
                return redirect(url_for('main.careers_list'))
            else:
                flash(response.json().get('detail', 'Error creating position'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    return render_template('position_form.html', position=None)


@bp.route('/careers/<position_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_position(position_id):
    """Edit a job position."""
    if request.method == 'POST':
        import json

        # Build skills list from comma-separated input
        skills_raw = request.form.get('skills', '')
        skills = [s.strip() for s in skills_raw.split(',') if s.strip()]

        data = {
            'title': request.form.get('title'),
            'department': request.form.get('department'),
            'location': request.form.get('location'),
            'job_type': request.form.get('job_type'),
            'experience': request.form.get('experience'),
            'description': request.form.get('description'),
            'requirements': request.form.get('requirements'),
            'responsibilities': request.form.get('responsibilities'),
            'skills': json.dumps(skills),
            'salary_range': request.form.get('salary_range'),
            'application_email': request.form.get('application_email'),
            'application_deadline': request.form.get('application_deadline') or None,
            'display_order': int(request.form.get('display_order', 0)),
            'is_active': 'is_active' in request.form
        }

        try:
            response = requests.put(
                f"{get_api_url()}/api/v1/careers/positions/{position_id}",
                params=data,
                headers=get_auth_headers(),
                timeout=10
            )
            if response.status_code == 200:
                flash('Position updated successfully!', 'success')
                return redirect(url_for('main.careers_list'))
            else:
                flash(response.json().get('detail', 'Error updating position'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # Get position data
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/positions/{position_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            position = response.json()
        else:
            flash('Position not found', 'error')
            return redirect(url_for('main.careers_list'))
    except:
        flash('Error loading position', 'error')
        return redirect(url_for('main.careers_list'))

    return render_template('position_form.html', position=position)


@bp.route('/careers/<position_id>/delete', methods=['POST'])
@admin_required
def delete_position(position_id):
    """Delete a job position."""
    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/careers/positions/{position_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            flash('Position deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting position'), 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.careers_list'))


# ==================== JOB APPLICANTS MANAGEMENT ====================

@bp.route('/applicants')
@admin_required
def applicants_list():
    """List all job applicants."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/admin/applicants",
            headers=get_auth_headers(),
            timeout=10
        )
        applicants = response.json() if response.status_code == 200 else []
    except:
        applicants = []
        flash('Error loading applicants', 'error')

    return render_template('applicants_list.html', applicants=applicants)


@bp.route('/applicants/<applicant_id>')
@admin_required
def applicant_detail(applicant_id):
    """View applicant details."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/admin/applicants/{applicant_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            applicant = response.json()
        else:
            flash('Applicant not found', 'error')
            return redirect(url_for('main.applicants_list'))
    except:
        flash('Error loading applicant', 'error')
        return redirect(url_for('main.applicants_list'))

    # Get applications for this applicant
    try:
        apps_response = requests.get(
            f"{get_api_url()}/api/v1/careers/admin/applications?applicant_id={applicant_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        applications = apps_response.json() if apps_response.status_code == 200 else []
    except:
        applications = []

    return render_template('applicant_detail.html', applicant=applicant, applications=applications)


@bp.route('/job-applications')
@admin_required
def job_applications_list():
    """List all job applications."""
    status = request.args.get('status', '')
    position_id = request.args.get('position_id', '')

    params = {}
    if status:
        params['status'] = status
    if position_id:
        params['position_id'] = position_id

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/admin/applications",
            params=params,
            headers=get_auth_headers(),
            timeout=10
        )
        applications = response.json() if response.status_code == 200 else []
    except:
        applications = []
        flash('Error loading applications', 'error')

    # Get positions for filter dropdown
    try:
        pos_response = requests.get(
            f"{get_api_url()}/api/v1/careers/positions?active_only=false",
            headers=get_auth_headers(),
            timeout=10
        )
        positions = pos_response.json() if pos_response.status_code == 200 else []
    except:
        positions = []

    return render_template('job_applications_list.html',
                          applications=applications,
                          positions=positions,
                          current_status=status,
                          current_position=position_id)


@bp.route('/job-applications/<application_id>/update-status', methods=['POST'])
@admin_required
def update_job_application_status(application_id):
    """Update job application status."""
    new_status = request.form.get('status')
    admin_notes = request.form.get('admin_notes', '')

    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/careers/admin/applications/{application_id}",
            params={'status': new_status, 'admin_notes': admin_notes},
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            flash(f'Application status updated to {new_status}', 'success')
        else:
            flash(response.json().get('detail', 'Error updating status'), 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.job_applications_list'))


# ==================== PRACTICAL EXERCISES MANAGEMENT ====================

@bp.route('/exercises')
@admin_required
def practical_exercises_list():
    """List all practical exercises with optional course filter."""
    course_id = request.args.get('course_id', '')

    # Get all courses for filter dropdown
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Get exercises - if course selected, filter by course
    exercises = []
    if course_id:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/practical-exercises/course/{course_id}",
                headers=get_auth_headers(),
                timeout=10
            )
            exercises = response.json() if response.status_code == 200 else []
        except:
            flash('Error loading exercises', 'error')

    # Calculate stats
    stats = {
        'total': len(exercises),
        'required': len([e for e in exercises if e.get('is_required')]),
        'optional': len([e for e in exercises if not e.get('is_required')])
    }

    return render_template('practical_exercises.html',
                          exercises=exercises,
                          courses=courses,
                          current_course=course_id,
                          stats=stats)


@bp.route('/exercises/create', methods=['GET', 'POST'])
@admin_required
def create_practical_exercise():
    """Create a new practical exercise."""
    # Get all courses
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Get modules for each course
    courses_with_modules = []
    for course in courses:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/courses/{course['id']}/curriculum",
                headers=get_auth_headers(),
                timeout=5
            )
            modules = response.json() if response.status_code == 200 else []
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': modules
            })
        except:
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': []
            })

    if request.method == 'POST':
        import json

        data = {
            'course_id': request.form.get('course_id'),
            'module_id': request.form.get('module_id') or None,
            'lesson_id': request.form.get('lesson_id') or None,
            'title': request.form.get('title'),
            'description': request.form.get('description'),
            'instructions': request.form.get('instructions'),
            'max_score': int(request.form.get('max_score', 100)),
            'weight_percentage': int(request.form.get('weight_percentage', 10)),
            'due_date': request.form.get('due_date') or None,
            'is_required': 'is_required' in request.form,
            'allow_late_submission': 'allow_late_submission' in request.form,
            'late_penalty_percentage': int(request.form.get('late_penalty_percentage', 10)),
            'order_index': int(request.form.get('order_index', 0))
        }

        try:
            # Create the exercise
            response = requests.post(
                f"{get_api_url()}/api/v1/practical-exercises/",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                exercise = response.json()
                exercise_id = exercise.get('id')

                # Upload exercise file if provided
                if 'exercise_file' in request.files and request.files['exercise_file'].filename:
                    file = request.files['exercise_file']
                    try:
                        file.seek(0)
                        files = {'file': (file.filename, file.stream, file.content_type)}
                        upload_response = requests.post(
                            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/upload-file",
                            files=files,
                            headers=get_auth_headers(),
                            timeout=30
                        )
                        if upload_response.status_code != 200:
                            flash('Exercise created but file upload failed', 'warning')
                    except Exception as e:
                        flash(f'Exercise created but file upload failed: {str(e)}', 'warning')

                flash('Practical exercise created successfully!', 'success')
                return redirect(url_for('main.practical_exercises_list', course_id=data['course_id']))
            else:
                flash(response.json().get('detail', 'Error creating exercise'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    return render_template('practical_exercise_form.html',
                          courses=courses_with_modules,
                          exercise=None)


@bp.route('/exercises/<exercise_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_practical_exercise(exercise_id):
    """Edit a practical exercise."""
    if request.method == 'POST':
        data = {
            'title': request.form.get('title'),
            'description': request.form.get('description'),
            'instructions': request.form.get('instructions'),
            'max_score': int(request.form.get('max_score', 100)),
            'weight_percentage': int(request.form.get('weight_percentage', 10)),
            'due_date': request.form.get('due_date') or None,
            'is_required': 'is_required' in request.form,
            'allow_late_submission': 'allow_late_submission' in request.form,
            'late_penalty_percentage': int(request.form.get('late_penalty_percentage', 10)),
            'order_index': int(request.form.get('order_index', 0)),
            'is_active': 'is_active' in request.form
        }

        try:
            response = requests.put(
                f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                # Upload new file if provided
                if 'exercise_file' in request.files and request.files['exercise_file'].filename:
                    file = request.files['exercise_file']
                    try:
                        file.seek(0)
                        files = {'file': (file.filename, file.stream, file.content_type)}
                        upload_response = requests.post(
                            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/upload-file",
                            files=files,
                            headers=get_auth_headers(),
                            timeout=30
                        )
                        if upload_response.status_code != 200:
                            flash('Exercise updated but file upload failed', 'warning')
                    except Exception as e:
                        flash(f'Exercise updated but file upload failed: {str(e)}', 'warning')

                flash('Exercise updated successfully!', 'success')
                return redirect(url_for('main.practical_exercises_list'))
            else:
                flash(response.json().get('detail', 'Error updating exercise'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # Get exercise details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            exercise = response.json()
        else:
            flash('Exercise not found', 'error')
            return redirect(url_for('main.practical_exercises_list'))
    except:
        flash('Error loading exercise', 'error')
        return redirect(url_for('main.practical_exercises_list'))

    # Get courses with modules
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    courses_with_modules = []
    for course in courses:
        try:
            response = requests.get(
                f"{get_api_url()}/api/v1/courses/{course['id']}/curriculum",
                headers=get_auth_headers(),
                timeout=5
            )
            modules = response.json() if response.status_code == 200 else []
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': modules
            })
        except:
            courses_with_modules.append({
                'id': course['id'],
                'title': course['title'],
                'modules': []
            })

    return render_template('practical_exercise_form.html',
                          courses=courses_with_modules,
                          exercise=exercise)


@bp.route('/exercises/<exercise_id>/delete', methods=['POST'])
@admin_required
def delete_practical_exercise(exercise_id):
    """Delete a practical exercise."""
    try:
        response = requests.delete(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            flash('Exercise deleted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Error deleting exercise'), 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.practical_exercises_list'))


@bp.route('/exercises/<exercise_id>/toggle-lock', methods=['POST'])
@admin_required
def toggle_exercise_lock(exercise_id):
    """Toggle the lock status of a practical exercise."""
    try:
        response = requests.put(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/toggle-lock",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            return {
                'success': True,
                'is_locked': data.get('is_locked'),
                'is_manually_unlocked': data.get('is_manually_unlocked'),
                'unlock_type': data.get('unlock_type'),
                'message': data.get('message')
            }
        else:
            return {'success': False, 'error': response.json().get('detail', 'Error toggling lock')}, 400
    except Exception as e:
        return {'success': False, 'error': str(e)}, 500


@bp.route('/exercises/<exercise_id>/unlock-settings', methods=['POST'])
@admin_required
def update_unlock_settings(exercise_id):
    """Update the unlock settings for a practical exercise."""
    try:
        data = request.get_json()
        response = requests.put(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/unlock-settings",
            headers=get_auth_headers(),
            json=data,
            timeout=10
        )
        if response.status_code == 200:
            result = response.json()
            return {
                'success': True,
                'unlock_type': result.get('unlock_type'),
                'is_locked': result.get('is_locked'),
                'message': result.get('message')
            }
        else:
            return {'success': False, 'error': response.json().get('detail', 'Error updating settings')}, 400
    except Exception as e:
        return {'success': False, 'error': str(e)}, 500


@bp.route('/exercises/<exercise_id>/submissions')
@admin_required
def exercise_submissions(exercise_id):
    """View submissions for a specific exercise."""
    status_filter = request.args.get('status', '')

    # Get exercise details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            exercise = response.json()
        else:
            flash('Exercise not found', 'error')
            return redirect(url_for('main.practical_exercises_list'))
    except:
        flash('Error loading exercise', 'error')
        return redirect(url_for('main.practical_exercises_list'))

    # Get submissions
    try:
        params = {}
        if status_filter:
            params['status_filter'] = status_filter

        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/{exercise_id}/submissions",
            params=params,
            headers=get_auth_headers(),
            timeout=10
        )
        submissions = response.json() if response.status_code == 200 else []
    except:
        submissions = []
        flash('Error loading submissions', 'error')

    # Calculate stats
    stats = {
        'total': len(submissions),
        'pending': len([s for s in submissions if s.get('status') == 'submitted']),
        'graded': len([s for s in submissions if s.get('status') == 'graded']),
        'late': len([s for s in submissions if s.get('is_late')])
    }

    return render_template('exercise_submissions.html',
                          exercise=exercise,
                          submissions=submissions,
                          stats=stats,
                          current_status=status_filter)


@bp.route('/submissions/<submission_id>/grade', methods=['GET', 'POST'])
@admin_required
def grade_submission(submission_id):
    """Grade a student submission."""
    if request.method == 'POST':
        data = {
            'score': int(request.form.get('score', 0)),
            'feedback': request.form.get('feedback', '')
        }

        try:
            response = requests.put(
                f"{get_api_url()}/api/v1/practical-exercises/submissions/{submission_id}/grade",
                json=data,
                headers=get_auth_headers(),
                timeout=10
            )

            if response.status_code == 200:
                flash('Submission graded successfully!', 'success')
                # Redirect back to submissions list
                exercise_id = request.form.get('exercise_id')
                if exercise_id:
                    return redirect(url_for('main.exercise_submissions', exercise_id=exercise_id))
                return redirect(url_for('main.practical_exercises_list'))
            else:
                flash(response.json().get('detail', 'Error grading submission'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # Get submission details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/submissions/{submission_id}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            submission = response.json()
        else:
            flash('Submission not found', 'error')
            return redirect(url_for('main.practical_exercises_list'))
    except:
        flash('Error loading submission', 'error')
        return redirect(url_for('main.practical_exercises_list'))

    # Get exercise details
    exercise = None
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/{submission.get('exercise_id')}",
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code == 200:
            exercise = response.json()
    except:
        pass

    return render_template('grade_submission.html',
                          submission=submission,
                          exercise=exercise)


@bp.route('/courses/<course_id>/submissions')
@admin_required
def course_submissions(course_id):
    """View all practical exercise submissions for a course."""
    status_filter = request.args.get('status', '')

    # Get course details
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses/by-id/{course_id}",
            headers=get_auth_headers(),
            timeout=5
        )
        if response.status_code == 200:
            course = response.json()
        else:
            flash('Course not found', 'error')
            return redirect(url_for('main.courses'))
    except:
        flash('Error loading course', 'error')
        return redirect(url_for('main.courses'))

    # Get submissions
    try:
        params = {}
        if status_filter:
            params['status_filter'] = status_filter

        response = requests.get(
            f"{get_api_url()}/api/v1/practical-exercises/course/{course_id}/submissions",
            params=params,
            headers=get_auth_headers(),
            timeout=10
        )
        submissions = response.json() if response.status_code == 200 else []
    except:
        submissions = []
        flash('Error loading submissions', 'error')

    # Calculate stats
    stats = {
        'total': len(submissions),
        'pending': len([s for s in submissions if s.get('status') == 'submitted']),
        'graded': len([s for s in submissions if s.get('status') == 'graded'])
    }

    return render_template('course_submissions.html',
                          course=course,
                          submissions=submissions,
                          stats=stats,
                          current_status=status_filter)


# ============================================
# COMPREHENSIVE STUDENTS MODULE
# ============================================

@bp.route('/students')
@admin_required
def students():
    """Comprehensive students list with full journey data."""
    # Get filters from query params
    search = request.args.get('search', '')
    course_id = request.args.get('course_id', '')
    enrollment_status = request.args.get('enrollment_status', '')
    fee_status = request.args.get('fee_status', '')
    grade_range = request.args.get('grade_range', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')

    # Build params
    params = {'limit': 100}
    if search:
        params['search'] = search
    if course_id:
        params['course_id'] = course_id
    if enrollment_status:
        params['enrollment_status'] = enrollment_status
    if fee_status:
        params['fee_status'] = fee_status
    if grade_range:
        params['grade_range'] = grade_range
    if date_from:
        params['date_from'] = date_from
    if date_to:
        params['date_to'] = date_to

    # Get students data
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/students/comprehensive",
            params=params,
            headers=get_auth_headers(),
            timeout=15
        )
        if response.status_code == 401:
            flash('Session expired. Please log in again.', 'error')
            return redirect(url_for('main.logout'))
        data = response.json() if response.status_code == 200 else {'students': [], 'total': 0}
        students_list = data.get('students', [])
        total_count = data.get('total', 0)
    except Exception as e:
        students_list = []
        total_count = 0
        flash(f'Error loading students: {str(e)}', 'error')

    # Get courses for filter dropdown
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses?limit=100",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    # Calculate summary stats
    summary = {
        'total_students': total_count,
        'total_fees': sum(s.get('summary', {}).get('total_fees', 0) for s in students_list),
        'total_paid': sum(s.get('summary', {}).get('total_paid', 0) for s in students_list),
        'total_balance': sum(s.get('summary', {}).get('total_balance', 0) for s in students_list),
        'with_balance': sum(1 for s in students_list if s.get('summary', {}).get('has_outstanding_fees')),
        'fully_paid': sum(1 for s in students_list if not s.get('summary', {}).get('has_outstanding_fees')),
        'completed': sum(s.get('summary', {}).get('courses_completed', 0) for s in students_list),
        'certified': sum(s.get('summary', {}).get('certificates_earned', 0) for s in students_list)
    }

    filters = {
        'search': search,
        'course_id': course_id,
        'enrollment_status': enrollment_status,
        'fee_status': fee_status,
        'grade_range': grade_range,
        'date_from': date_from,
        'date_to': date_to
    }

    return render_template('students.html',
                          students=students_list,
                          courses=courses,
                          filters=filters,
                          summary=summary,
                          total_count=total_count)


@bp.route('/students/<student_id>')
@admin_required
def student_detail(student_id):
    """View comprehensive student profile."""
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/students/comprehensive/{student_id}",
            headers=get_auth_headers(),
            timeout=15
        )
        if response.status_code != 200:
            flash('Student not found', 'error')
            return redirect(url_for('main.students'))
        student = response.json()
    except Exception as e:
        flash(f'Error loading student: {str(e)}', 'error')
        return redirect(url_for('main.students'))

    return render_template('student_detail.html', student=student)


@bp.route('/students/<student_id>/statement')
@admin_required
def student_statement(student_id):
    """View/download student financial statement."""
    enrollment_id = request.args.get('enrollment_id')

    try:
        params = {}
        if enrollment_id:
            params['enrollment_id'] = enrollment_id

        response = requests.get(
            f"{get_api_url()}/api/v1/students/{student_id}/statement",
            params=params,
            headers=get_auth_headers(),
            timeout=10
        )
        if response.status_code != 200:
            flash('Error generating statement', 'error')
            return redirect(url_for('main.student_detail', student_id=student_id))
        statement = response.json()
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('main.student_detail', student_id=student_id))

    return render_template('student_statement.html', statement=statement, student_id=student_id)


@bp.route('/students/<student_id>/reset-quiz-attempts', methods=['POST'])
@admin_required
def reset_quiz_attempts(student_id):
    """Reset a student's quiz attempts so they can retake it."""
    quiz_id = request.form.get('quiz_id')
    if not quiz_id:
        flash('No quiz specified.', 'error')
        return redirect(url_for('main.student_detail', student_id=student_id))

    try:
        import psycopg2
        conn = psycopg2.connect(
            host='db', port=5432, dbname='codesync_academy',
            user='codesync', password='codesync123'
        )
        cur = conn.cursor()

        # Get quiz title for flash message
        cur.execute("SELECT title FROM quizzes WHERE id = %s", (quiz_id,))
        quiz_row = cur.fetchone()
        quiz_title = quiz_row[0] if quiz_row else 'Unknown Quiz'

        # Delete all attempts for this student on this quiz
        cur.execute(
            "DELETE FROM quiz_attempts WHERE user_id = %s AND quiz_id = %s",
            (student_id, quiz_id)
        )
        deleted = cur.rowcount

        conn.commit()
        cur.close()
        conn.close()

        flash(f'Reset {deleted} attempt(s) for "{quiz_title}". Student can now retake the quiz.', 'success')
    except Exception as e:
        flash(f'Error resetting attempts: {str(e)}', 'error')

    return redirect(url_for('main.student_detail', student_id=student_id))


@bp.route('/certificates')
@admin_required
def certificates():
    """View all certificates issued."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            host='db', port=5432, dbname='codesync_academy',
            user='codesync', password='codesync123'
        )
        cur = conn.cursor()
        cur.execute("""
            SELECT c.id, c.certificate_number, c.final_grade, c.issue_date,
                   c.enrollment_id, c.user_id,
                   u.first_name, u.last_name, u.email,
                   co.title as course_title, co.id as course_id,
                   e.status as enrollment_status
            FROM certificates c
            JOIN enrollments e ON e.id = c.enrollment_id
            JOIN users u ON u.id = c.user_id
            JOIN courses co ON co.id = c.course_id
            ORDER BY c.issue_date DESC, u.last_name ASC
        """)
        rows = cur.fetchall()
        certs = []
        for r in rows:
            grade_val = float(r[2]) if r[2] else 0
            if grade_val >= 80:
                grade_label = 'Distinction'
            elif grade_val >= 70:
                grade_label = 'Merit'
            elif grade_val >= 60:
                grade_label = 'Credit'
            else:
                grade_label = 'Pass'
            certs.append({
                'id': str(r[0]),
                'certificate_number': r[1],
                'final_grade': grade_val,
                'grade_label': grade_label,
                'issue_date': str(r[3]) if r[3] else '',
                'enrollment_id': str(r[4]),
                'user_id': str(r[5]),
                'first_name': r[6],
                'last_name': r[7],
                'email': r[8],
                'course_title': r[9],
                'course_id': str(r[10]),
                'enrollment_status': r[11]
            })
        cur.close()
        conn.close()
    except Exception as e:
        flash(f'Error loading certificates: {str(e)}', 'error')
        certs = []

    return render_template('certificates.html', certificates=certs)


@bp.route('/certificates/<enrollment_id>/view')
@admin_required
def view_certificate(enrollment_id):
    """View a student's certificate (admin access)."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            host='db', port=5432, dbname='codesync_academy',
            user='codesync', password='codesync123'
        )
        cur = conn.cursor()

        # Get certificate, enrollment, user, and course data
        cur.execute("""
            SELECT c.id, c.certificate_number, c.final_grade, c.issue_date,
                   e.id as enrollment_id, e.status, e.completed_at,
                   u.first_name, u.last_name, u.email,
                   co.id as course_id, co.title as course_title
            FROM certificates c
            JOIN enrollments e ON e.id = c.enrollment_id
            JOIN users u ON u.id = c.user_id
            JOIN courses co ON co.id = c.course_id
            WHERE c.enrollment_id = %s
            LIMIT 1
        """, (enrollment_id,))
        row = cur.fetchone()

        if not row:
            cur.close()
            conn.close()
            flash('Certificate not found.', 'error')
            return redirect(url_for('main.certificates'))

        # Get CA score
        cur.execute("""
            SELECT final_grade, grade_letter, ca_score, passed
            FROM student_ca_scores WHERE enrollment_id = %s LIMIT 1
        """, (enrollment_id,))
        ca_row = cur.fetchone()

        cur.close()
        conn.close()

        # Build template-compatible objects
        enrollment = {
            'id': str(row[4]),
            'status': row[5],
            'completed_at': row[6].isoformat() if row[6] else None,
            'course': {
                'id': str(row[10]),
                'title': row[11]
            }
        }
        user = {
            'first_name': row[7],
            'last_name': row[8],
            'email': row[9]
        }
        ca_score = {
            'final_grade': float(ca_row[0]) if ca_row and ca_row[0] else None,
            'grade_letter': ca_row[1] if ca_row else None,
            'total_weighted_score': float(ca_row[2]) if ca_row and ca_row[2] else None,  # ca_score column
            'passed': ca_row[3] if ca_row else False
        }

        # Choose template based on course
        SMS_COURSE_ID = 'f19674ee-3b8f-414b-8650-4eba56047ccb'
        course_id = str(row[10])
        template = 'certificate_view_sms.html' if course_id == SMS_COURSE_ID else 'certificate_view.html'

        return render_template(template,
                              enrollment=enrollment,
                              user=user,
                              ca_score=ca_score)

    except Exception as e:
        flash(f'Error loading certificate: {str(e)}', 'error')
        return redirect(url_for('main.certificates'))


@bp.route('/students/<student_id>/academic-transcript')
@admin_required
def student_academic_transcript(student_id):
    """Generate comprehensive academic progress report for a student."""
    api_url = get_api_url()
    headers = get_auth_headers()

    # Get student details
    try:
        resp = requests.get(f"{api_url}/api/v1/students/comprehensive/{student_id}", headers=headers, timeout=15)
        if resp.status_code != 200:
            flash('Student not found', 'error')
            return redirect(url_for('main.students'))
        student = resp.json()
    except Exception as e:
        flash(f'Error loading student: {str(e)}', 'error')
        return redirect(url_for('main.students'))

    # For each enrollment, fetch detailed quiz data
    enriched_enrollments = []
    for enrollment in student.get('enrollments', []):
        course_id = enrollment.get('course', {}).get('id')
        enrollment_id = enrollment.get('id')
        if not course_id:
            continue

        # Get curriculum (modules + lessons)
        try:
            curr_resp = requests.get(f"{api_url}/api/v1/courses/{course_id}/curriculum", headers=headers, timeout=10)
            modules = curr_resp.json() if curr_resp.status_code == 200 else []
        except:
            modules = []

        # Get all quizzes for this course
        try:
            quiz_resp = requests.get(f"{api_url}/api/v1/courses/{course_id}", headers=headers, timeout=10)
            course_data = quiz_resp.json() if quiz_resp.status_code == 200 else {}
        except:
            course_data = {}

        # Get all quiz attempts for this enrollment from DB
        try:
            import psycopg2
            import json as json_lib
            conn = psycopg2.connect(
                host='db', port=5432, dbname='codesync_academy',
                user='codesync', password='codesync123'
            )
            cur = conn.cursor()
            cur.execute("""
                SELECT qa.id, qa.quiz_id, qa.score, qa.max_score, qa.percentage,
                       qa.passed, qa.time_taken_seconds, qa.completed_at, qa.answers,
                       q.title as quiz_title, q.quiz_type, q.passing_score,
                       q.module_id, q.lesson_id
                FROM quiz_attempts qa
                JOIN quizzes q ON q.id = qa.quiz_id
                WHERE qa.enrollment_id = %s
                ORDER BY qa.completed_at ASC
            """, (enrollment_id,))
            columns = [desc[0] for desc in cur.description]
            attempts = [dict(zip(columns, row)) for row in cur.fetchall()]

            # Get quiz questions for answer mapping
            quiz_ids = list(set(str(a['quiz_id']) for a in attempts))
            questions_map = {}
            if quiz_ids:
                cur.execute("""
                    SELECT qq.id, qq.quiz_id, qq.question_text, qq.options, qq.correct_answer, qq.order_index
                    FROM quiz_questions qq
                    WHERE qq.quiz_id = ANY(%s::uuid[])
                    ORDER BY qq.quiz_id, qq.order_index
                """, (quiz_ids,))
                q_columns = [desc[0] for desc in cur.description]
                for row in cur.fetchall():
                    q = dict(zip(q_columns, row))
                    qid = str(q['quiz_id'])
                    if qid not in questions_map:
                        questions_map[qid] = []
                    questions_map[qid].append(q)

            # Get CA score
            cur.execute("""
                SELECT ca.quiz_average_score, ca.module_test_average_score,
                       ca.ca_score, ca.final_grade, ca.grade_letter, ca.passed,
                       ca.all_quizzes_passed, ca.module_tests_passed
                FROM student_ca_scores ca
                WHERE ca.enrollment_id = %s
            """, (enrollment_id,))
            ca_row = cur.fetchone()
            ca_score = None
            if ca_row:
                ca_columns = [desc[0] for desc in cur.description]
                ca_score = dict(zip(ca_columns, ca_row))

            conn.close()

            # Enrich attempts with question details
            for attempt in attempts:
                attempt['quiz_id'] = str(attempt['quiz_id'])
                attempt['id'] = str(attempt['id'])
                attempt['questions'] = questions_map.get(attempt['quiz_id'], [])
                if attempt['completed_at']:
                    attempt['completed_at'] = attempt['completed_at'].strftime('%Y-%m-%d %H:%M')
                if attempt['percentage']:
                    attempt['percentage'] = float(attempt['percentage'])
                # Map student answers to question details
                if attempt['answers'] and attempt['questions']:
                    for q in attempt['questions']:
                        q_id = str(q['id'])
                        student_answer_id = attempt['answers'].get(q_id) if isinstance(attempt['answers'], dict) else None
                        q['student_answer'] = student_answer_id
                        # Find option text for student's answer and correct answer
                        if q.get('options') and isinstance(q['options'], list):
                            for opt in q['options']:
                                if isinstance(opt, dict):
                                    if opt.get('id') == student_answer_id:
                                        q['student_answer_text'] = opt.get('text', student_answer_id)
                                    if opt.get('is_correct'):
                                        q['correct_answer_text'] = opt.get('text', '')

            # Group attempts by quiz
            quiz_groups = {}
            for attempt in attempts:
                qid = attempt['quiz_id']
                if qid not in quiz_groups:
                    quiz_groups[qid] = {
                        'title': attempt['quiz_title'],
                        'quiz_type': attempt['quiz_type'],
                        'passing_score': attempt['passing_score'],
                        'attempts': []
                    }
                quiz_groups[qid]['attempts'].append(attempt)

        except Exception as e:
            attempts = []
            quiz_groups = {}
            ca_score = None
            print(f"Error fetching quiz data: {e}")

        enriched_enrollments.append({
            'enrollment': enrollment,
            'modules': modules,
            'attempts': attempts,
            'quiz_groups': quiz_groups,
            'ca_score': ca_score
        })

    return render_template('student_academic_transcript.html',
                          student=student,
                          enriched_enrollments=enriched_enrollments,
                          now=datetime.utcnow())


@bp.route('/students/report')
@admin_required
def students_report():
    """Generate students report for download."""
    course_id = request.args.get('course_id', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    format_type = request.args.get('format', 'html')  # html, csv

    params = {}
    if course_id:
        params['course_id'] = course_id
    if date_from:
        params['date_from'] = date_from
    if date_to:
        params['date_to'] = date_to

    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/students/report/summary",
            params=params,
            headers=get_auth_headers(),
            timeout=15
        )
        if response.status_code != 200:
            flash('Error generating report', 'error')
            return redirect(url_for('main.students'))
        report = response.json()
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('main.students'))

    if format_type == 'csv':
        # Generate CSV
        import csv
        from io import StringIO
        from flask import Response

        output = StringIO()
        writer = csv.writer(output)

        # Header row
        writer.writerow([
            'Student Name', 'Email', 'Phone', 'National ID',
            'Course', 'Course Code', 'Enrolled Date', 'Status', 'Progress %',
            'Total Fee', 'Amount Paid', 'Balance', 'Fee Status',
            'Final Score', 'Grade', 'Passed', 'Certificate #', 'Certificate Date'
        ])

        # Data rows
        for student in report.get('students', []):
            writer.writerow([
                student.get('student_name'),
                student.get('email'),
                student.get('phone'),
                student.get('national_id'),
                student.get('course_title'),
                student.get('course_code'),
                student.get('enrolled_at', '')[:10] if student.get('enrolled_at') else '',
                student.get('enrollment_status'),
                student.get('progress_percentage'),
                student.get('total_fee'),
                student.get('amount_paid'),
                student.get('balance'),
                student.get('fee_status'),
                student.get('final_score'),
                student.get('grade_letter'),
                'Yes' if student.get('passed') else 'No',
                student.get('certificate_number'),
                student.get('certificate_date', '')[:10] if student.get('certificate_date') else ''
            ])

        output.seek(0)
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=students_report_{date.today().isoformat()}.csv'}
        )

    # Get courses for filter dropdown
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/courses?limit=100",
            headers=get_auth_headers(),
            timeout=5
        )
        courses = response.json() if response.status_code == 200 else []
    except:
        courses = []

    filters = {
        'course_id': course_id,
        'date_from': date_from,
        'date_to': date_to
    }

    return render_template('students_report.html',
                          report=report,
                          courses=courses,
                          filters=filters)
