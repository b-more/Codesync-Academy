from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, send_from_directory, session
import requests

bp = Blueprint('main', __name__)


def get_api_url():
    return current_app.config.get('API_URL', 'http://api:8000')


@bp.route('/')
def index():
    try:
        # Get featured courses
        response = requests.get(f"{get_api_url()}/api/v1/courses/featured", timeout=5)
        featured_courses = response.json() if response.status_code == 200 else []
    except:
        featured_courses = []

    try:
        # Get categories
        response = requests.get(f"{get_api_url()}/api/v1/courses/categories", timeout=5)
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    return render_template('index.html', featured_courses=featured_courses, categories=categories)


@bp.route('/courses')
def courses():
    category = request.args.get('category')
    difficulty = request.args.get('difficulty')
    search = request.args.get('search')

    params = {}
    if category:
        params['category_id'] = category
    if difficulty:
        params['difficulty'] = difficulty
    if search:
        params['search'] = search

    try:
        response = requests.get(f"{get_api_url()}/api/v1/courses", params=params, timeout=5)
        courses_list = response.json() if response.status_code == 200 else []
    except:
        courses_list = []

    try:
        response = requests.get(f"{get_api_url()}/api/v1/courses/categories", timeout=5)
        categories = response.json() if response.status_code == 200 else []
    except:
        categories = []

    return render_template('courses.html', courses=courses_list, categories=categories)


@bp.route('/course/<slug>')
def course_detail(slug):
    try:
        response = requests.get(f"{get_api_url()}/api/v1/courses/{slug}", timeout=5)
        if response.status_code == 200:
            course = response.json()
        else:
            flash('Course not found', 'error')
            return redirect(url_for('main.courses'))
    except:
        flash('Error loading course', 'error')
        return redirect(url_for('main.courses'))

    return render_template('course_detail.html', course=course)


@bp.route('/apply/<course_id>', methods=['GET', 'POST'])
def apply(course_id):
    if request.method == 'POST':
        data = {
            'course_id': course_id,
            'applicant_name': request.form.get('full_name'),
            'applicant_email': request.form.get('email'),
            'applicant_phone': request.form.get('phone'),
            'applicant_data': {
                'date_of_birth': request.form.get('date_of_birth'),
                'gender': request.form.get('gender'),
                'national_id': request.form.get('national_id'),
                'address': request.form.get('address'),
                'city': request.form.get('city'),
                'education': request.form.get('education'),
                'occupation': request.form.get('occupation'),
                'how_did_you_hear': request.form.get('how_did_you_hear'),
                'motivation': request.form.get('motivation')
            }
        }

        try:
            response = requests.post(f"{get_api_url()}/api/v1/applications", json=data, timeout=10)
            if response.status_code == 200:
                flash('Your application has been submitted successfully! You will receive a confirmation email shortly.', 'success')
                return redirect(url_for('main.application_success'))
            else:
                error = response.json().get('detail', 'Error submitting application')
                flash(error, 'error')
        except Exception as e:
            flash('Error submitting application. Please try again.', 'error')

    # Get course details for the form
    try:
        response = requests.get(f"{get_api_url()}/api/v1/courses", timeout=5)
        courses = response.json() if response.status_code == 200 else []
        course = next((c for c in courses if str(c['id']) == course_id), None)
    except:
        course = None

    return render_template('apply.html', course=course, course_id=course_id)


@bp.route('/application-success')
def application_success():
    return render_template('application_success.html')


@bp.route('/about')
def about():
    return render_template('about.html')


@bp.route('/instructors')
def instructors():
    try:
        response = requests.get(f"{get_api_url()}/api/v1/instructors/", timeout=5)
        instructors_list = response.json() if response.status_code == 200 else []
    except:
        instructors_list = []

    return render_template('instructors.html', instructors=instructors_list)


@bp.route('/instructor/<instructor_slug>')
def instructor_detail(instructor_slug):
    try:
        response = requests.get(f"{get_api_url()}/api/v1/instructors/{instructor_slug}", timeout=5)
        if response.status_code == 200:
            instructor = response.json()
            # Transform API data to match template expectations
            instructor['image'] = instructor.get('image_url') or ''
            instructor['courses'] = instructor.get('courses_taught', [])
            instructor['courses_count'] = len(instructor.get('courses_taught', []))
        else:
            flash('Instructor not found', 'error')
            return redirect(url_for('main.instructors'))
    except:
        flash('Error loading instructor', 'error')
        return redirect(url_for('main.instructors'))

    return render_template('instructor_detail.html', instructor=instructor)


@bp.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        # Handle contact form submission
        # In production, this would send an email or save to database
        flash('Thank you for your message. We will get back to you soon!', 'success')
        return redirect(url_for('main.contact'))

    return render_template('contact.html')


@bp.route('/careers')
def careers():
    try:
        response = requests.get(f"{get_api_url()}/api/v1/careers/positions", timeout=5)
        positions = response.json() if response.status_code == 200 else []
    except:
        positions = []

    # Check if applicant is logged in to show apply buttons
    applicant_token = session.get('applicant_token')
    return render_template('careers.html', positions=positions, applicant_token=applicant_token)


# ==================== JOB APPLICANT PORTAL ====================

@bp.route('/careers/register', methods=['GET', 'POST'])
def applicant_register():
    if session.get('applicant_token'):
        return redirect(url_for('main.applicant_dashboard'))

    if request.method == 'POST':
        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/careers/applicants/register",
                data={
                    'email': request.form.get('email'),
                    'password': request.form.get('password'),
                    'first_name': request.form.get('first_name'),
                    'last_name': request.form.get('last_name'),
                    'phone': request.form.get('phone')
                },
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                session['applicant_token'] = data['token']
                session['applicant'] = data['applicant']
                flash('Registration successful! Please complete your profile.', 'success')
                return redirect(url_for('main.applicant_dashboard'))
            else:
                flash(response.json().get('detail', 'Registration failed'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    return render_template('applicant_register.html')


@bp.route('/careers/login', methods=['GET', 'POST'])
def applicant_login():
    if session.get('applicant_token'):
        return redirect(url_for('main.applicant_dashboard'))

    if request.method == 'POST':
        try:
            response = requests.post(
                f"{get_api_url()}/api/v1/careers/applicants/login",
                data={
                    'email': request.form.get('email'),
                    'password': request.form.get('password')
                },
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                session['applicant_token'] = data['token']
                session['applicant'] = data['applicant']
                flash('Login successful!', 'success')
                return redirect(url_for('main.applicant_dashboard'))
            else:
                flash(response.json().get('detail', 'Invalid credentials'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    return render_template('applicant_login.html')


@bp.route('/careers/logout')
def applicant_logout():
    session.pop('applicant_token', None)
    session.pop('applicant', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.careers'))


@bp.route('/careers/dashboard')
def applicant_dashboard():
    if not session.get('applicant_token'):
        flash('Please log in to access your dashboard.', 'warning')
        return redirect(url_for('main.applicant_login'))

    try:
        # Get profile
        profile_response = requests.get(
            f"{get_api_url()}/api/v1/careers/applicants/profile",
            params={'token': session['applicant_token']},
            timeout=10
        )
        profile = profile_response.json() if profile_response.status_code == 200 else {}

        # Get applications
        apps_response = requests.get(
            f"{get_api_url()}/api/v1/careers/my-applications",
            params={'token': session['applicant_token']},
            timeout=10
        )
        applications = apps_response.json() if apps_response.status_code == 200 else []

        # Get available positions
        positions_response = requests.get(f"{get_api_url()}/api/v1/careers/positions", timeout=5)
        positions = positions_response.json() if positions_response.status_code == 200 else []

    except:
        profile = {}
        applications = []
        positions = []

    return render_template('applicant_dashboard.html', profile=profile, applications=applications, positions=positions)


@bp.route('/careers/profile', methods=['GET', 'POST'])
def applicant_profile():
    if not session.get('applicant_token'):
        return redirect(url_for('main.applicant_login'))

    if request.method == 'POST':
        try:
            data = {
                'token': session['applicant_token'],
                'first_name': request.form.get('first_name'),
                'last_name': request.form.get('last_name'),
                'phone': request.form.get('phone'),
                'date_of_birth': request.form.get('date_of_birth'),
                'gender': request.form.get('gender'),
                'nrc_number': request.form.get('nrc_number'),
                'address': request.form.get('address'),
                'city': request.form.get('city'),
                'current_occupation': request.form.get('current_occupation'),
                'years_of_experience': request.form.get('years_of_experience'),
                'highest_qualification': request.form.get('highest_qualification'),
                'skills_summary': request.form.get('skills_summary'),
                'linkedin_url': request.form.get('linkedin_url')
            }
            response = requests.put(
                f"{get_api_url()}/api/v1/careers/applicants/profile",
                data=data,
                timeout=10
            )
            if response.status_code == 200:
                flash('Profile updated successfully!', 'success')
            else:
                flash(response.json().get('detail', 'Update failed'), 'error')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')

    # Get current profile
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/applicants/profile",
            params={'token': session['applicant_token']},
            timeout=10
        )
        profile = response.json() if response.status_code == 200 else {}
    except:
        profile = {}

    return render_template('applicant_profile.html', profile=profile)


@bp.route('/careers/documents', methods=['GET', 'POST'])
def applicant_documents():
    from flask import jsonify

    if not session.get('applicant_token'):
        # Check if this is an AJAX request
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if is_ajax:
            return jsonify({'error': 'Not authenticated'}), 401
        return redirect(url_for('main.applicant_login'))

    if request.method == 'POST':
        document_type = request.form.get('document_type')
        file = request.files.get('file')
        # AJAX uploads come as multipart/form-data without X-Requested-With header
        is_ajax = True  # Treat all POST uploads as AJAX for progress bar support

        if file and document_type:
            try:
                response = requests.post(
                    f"{get_api_url()}/api/v1/careers/applicants/upload-document",
                    data={'token': session['applicant_token'], 'document_type': document_type},
                    files={'file': (file.filename, file.stream, file.content_type)},
                    timeout=120  # Increased timeout for large files
                )
                if response.status_code == 200:
                    if is_ajax:
                        return jsonify({'success': True, 'message': 'Document uploaded successfully!'})
                    flash('Document uploaded successfully!', 'success')
                else:
                    error_msg = response.json().get('detail', 'Upload failed')
                    if is_ajax:
                        return jsonify({'error': error_msg}), 400
                    flash(error_msg, 'error')
            except Exception as e:
                error_msg = f'Error: {str(e)}'
                if is_ajax:
                    return jsonify({'error': error_msg}), 500
                flash(error_msg, 'error')
        else:
            if is_ajax:
                return jsonify({'error': 'Missing file or document type'}), 400

    # Get current profile for document status
    try:
        response = requests.get(
            f"{get_api_url()}/api/v1/careers/applicants/profile",
            params={'token': session['applicant_token']},
            timeout=10
        )
        profile = response.json() if response.status_code == 200 else {}
    except:
        profile = {}

    return render_template('applicant_documents.html', profile=profile)


@bp.route('/careers/apply/<position_id>', methods=['POST'])
def apply_for_job(position_id):
    if not session.get('applicant_token'):
        flash('Please log in to apply for jobs.', 'warning')
        return redirect(url_for('main.applicant_login'))

    try:
        response = requests.post(
            f"{get_api_url()}/api/v1/careers/apply/{position_id}",
            data={
                'token': session['applicant_token'],
                'cover_message': request.form.get('cover_message', '')
            },
            timeout=10
        )
        if response.status_code == 200:
            flash('Application submitted successfully!', 'success')
        else:
            flash(response.json().get('detail', 'Application failed'), 'error')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')

    return redirect(url_for('main.applicant_dashboard'))


@bp.route('/uploads/<path:filename>')
def serve_uploads(filename):
    """Serve uploaded files from shared uploads directory."""
    uploads_dir = '/app/uploads'
    return send_from_directory(uploads_dir, filename)
