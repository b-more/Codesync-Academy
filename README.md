# CodeSync Academy - Learning Management System

A complete Learning Management System (LMS) for CodeSync Technologies (Zambia).

## Quick Start

### Using the Startup Script (Recommended)

```bash
# Start all services
./start.sh start

# View logs
./start.sh logs

# Stop services
./start.sh stop

# Restart services
./start.sh restart

# Run database migrations
./start.sh migrate

# Show service URLs
./start.sh urls
```

### Manual Docker Start

1. Copy the environment file:
```bash
cp .env.example .env
```

2. Start the application:
```bash
docker-compose up -d --build
```

3. Access the applications:
- **Public Website**: http://localhost:14000
- **Student Portal**: http://localhost:14001
- **Admin Panel**: http://localhost:14002
- **API Documentation**: http://localhost:14003/docs

## Default Admin Credentials

- **Email**: admin@codesync.co.zm
- **Password**: CodeSync@2024

**Important**: Change this password after first login!

## Architecture

```
codesync-academy/
├── api/                  # FastAPI Backend (Port 14003)
├── website/              # Public Landing Page (Port 14000)
├── student-portal/       # Student Application (Port 14001)
├── admin-panel/          # Admin & Lecturer Portal (Port 14002)
├── shared/               # Shared assets
└── nginx/                # Reverse proxy
```

## Technology Stack

- **Backend API**: FastAPI (Python 3.11+)
- **Frontend**: Flask with Jinja2, Bootstrap 5
- **Database**: PostgreSQL 15+
- **Cache**: Redis
- **Containerization**: Docker & Docker Compose

## Features

### Public Website
- Course catalog with search and filters
- Course details and curriculum preview
- Online application form

### Student Portal
- Dashboard with progress tracking
- Course learning with video/PDF/document viewer
- Quizzes and assessments
- Certificate downloads with QR verification
- Profile management
- Two-Factor Authentication (TOTP) support
- Notifications center

### Admin Panel
- User management (students, lecturers, staff)
- Course management
- Application review (approve/reject)
- Payment tracking
- Reports and analytics
- System settings

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/logout` - Logout
- `POST /api/v1/auth/refresh` - Refresh token
- `POST /api/v1/auth/change-password` - Change password

### Users
- `GET /api/v1/users/me` - Get current user
- `PUT /api/v1/users/me` - Update profile
- `GET /api/v1/users` - List users (admin)
- `POST /api/v1/users` - Create user (admin)

### Courses
- `GET /api/v1/courses` - List courses
- `GET /api/v1/courses/{slug}` - Get course details
- `POST /api/v1/courses` - Create course
- `GET /api/v1/courses/categories` - Get categories

### Applications
- `POST /api/v1/applications` - Submit application
- `GET /api/v1/applications` - List applications (admin)
- `POST /api/v1/applications/{id}/approve` - Approve
- `POST /api/v1/applications/{id}/reject` - Reject

### Enrollments
- `GET /api/v1/enrollments` - Get user enrollments
- `GET /api/v1/enrollments/{id}/progress` - Get progress
- `POST /api/v1/enrollments/{id}/lessons/{lid}/complete` - Mark complete

## Development

### Running locally without Docker

1. Start PostgreSQL and Redis
2. Install dependencies:
```bash
cd api && pip install -r requirements.txt
cd ../website && pip install -r requirements.txt
```

3. Run migrations:
```bash
cd api && alembic upgrade head
```

4. Start services:
```bash
# Terminal 1 - API
cd api && uvicorn app.main:app --reload --port 14003

# Terminal 2 - Website
cd website && flask run --port 14000

# Terminal 3 - Student Portal
cd student-portal && flask run --port 14001

# Terminal 4 - Admin Panel
cd admin-panel && flask run --port 14002
```

## Security Features

- **JWT Authentication** with access and refresh tokens
- **Two-Factor Authentication (TOTP)** using authenticator apps
- **Role-Based Access Control** (RBAC)
- **Password Policies** with mandatory change on first login
- **Audit Logging** for administrative actions

## Notification Services

### Email (SMTP)
Configure in `.env`:
```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
EMAIL_FROM=noreply@codesync.co.zm
```

### SMS (CloudServiceZM)
Configure in `.env`:
```
SMS_API_URL=https://api.cloudservicezm.com/sms
SMS_USERNAME=your-username
SMS_PASSWORD=your-password
SMS_SENDER_ID=CODESYNC
```

## Sample Courses

The system comes pre-seeded with 5 sample courses:
1. Python Programming Fundamentals (ZMW 1,500)
2. Web Development with Django (ZMW 2,500)
3. Data Science with Python (ZMW 3,500)
4. Cybersecurity Essentials (ZMW 2,000)
5. Cloud Computing with AWS (ZMW 3,000)

## Support

For support, contact: support@codesync.co.zm

---

**CodeSync Academy** - "Transforming Zambia's Digital Future"
