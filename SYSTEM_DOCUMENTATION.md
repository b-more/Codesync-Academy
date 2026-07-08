# CodeSync Academy - Learning Management System (LMS)

## Complete System Documentation

**Version:** 1.0
**Last Updated:** January 24, 2026
**Platform:** Zambia's Premier Tech Education Platform

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Architecture](#architecture)
3. [Services & Ports](#services--ports)
4. [Public Website](#public-website)
5. [Student Portal](#student-portal)
6. [Admin Panel](#admin-panel)
7. [API Reference](#api-reference)
8. [Database Schema](#database-schema)
9. [Gamification System](#gamification-system)
10. [Email & Notifications](#email--notifications)
11. [Security Features](#security-features)
12. [Configuration](#configuration)

---

## System Overview

CodeSync Academy is a comprehensive Learning Management System (LMS) designed specifically for tech education in Zambia. The platform enables students to enroll in courses, track their progress, earn certificates, and engage with gamification features.

### Key Features

- **Course Management** - Create, publish, and manage courses with modules and lessons
- **Student Enrollment** - Application workflow with approval process
- **Progress Tracking** - Track lesson completion, quiz scores, and overall progress
- **Gamification** - XP system, badges, leaderboards, daily challenges, streaks
- **Certificates** - Auto-generated certificates upon course completion
- **Flashcards** - Spaced repetition learning with SM-2 algorithm
- **Scheduling** - Class schedules for online and in-person sessions
- **Notifications** - In-app, email, and SMS notifications
- **Two-Factor Authentication** - Enhanced security with TOTP

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         NGINX REVERSE PROXY                         │
│                    (SSL Termination & Routing)                      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
        ┌───────────────┬───────────┼───────────┬───────────────┐
        ▼               ▼           ▼           ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Website    │ │Student Portal│ │ Admin Panel  │ │   REST API   │
│  (Flask)     │ │   (Flask)    │ │   (Flask)    │ │  (FastAPI)   │
│  Port 14000  │ │  Port 14001  │ │  Port 14002  │ │  Port 14003  │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
                                                          │
                                    ┌─────────────────────┴─────────────────────┐
                                    ▼                                           ▼
                            ┌──────────────┐                           ┌──────────────┐
                            │  PostgreSQL  │                           │    Redis     │
                            │   Database   │                           │    Cache     │
                            │  Port 5432   │                           │  Port 6379   │
                            └──────────────┘                           └──────────────┘
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **API** | FastAPI (Python) | RESTful backend services |
| **Frontend** | Flask + Jinja2 | Server-side rendered templates |
| **Database** | PostgreSQL 15 | Primary data storage |
| **Cache** | Redis 7 | Session cache, rate limiting |
| **Containerization** | Docker Compose | Service orchestration |
| **CSS Framework** | Bootstrap 5.3 | Responsive UI components |
| **Icons** | Bootstrap Icons | UI iconography |

---

## Services & Ports

| Service | Internal Port | External Port | URL Path |
|---------|---------------|---------------|----------|
| Public Website | 5000 | 14000 | `/` |
| Student Portal | 5000 | 14001 | `/` |
| Admin Panel | 5000 | 14002 | `/` |
| REST API | 8000 | 14003 | `/api/v1/` |
| PostgreSQL | 5432 | 5432 | - |
| Redis | 6379 | 6379 | - |

---

## Public Website

**URL:** `http://[server]:14000`

### Pages

| Route | Description |
|-------|-------------|
| `/` | Homepage with hero section, featured courses, testimonials |
| `/courses` | Course catalog with filtering and search |
| `/courses/<slug>` | Individual course details page |
| `/about` | About CodeSync Academy |
| `/contact` | Contact form |
| `/apply/<course_id>` | Course application form |

### Features

- **Course Catalog** - Browse all published courses
- **Course Details** - View curriculum, duration, pricing, instructor info
- **Application Form** - Submit applications for courses
- **Contact Form** - Send inquiries to admin
- **Responsive Design** - Mobile-friendly layout

### Application Workflow

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Browse    │────▶│   Apply     │────▶│   Review    │────▶│  Approved/  │
│   Courses   │     │   (Form)    │     │   (Admin)   │     │  Rejected   │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                                                                   │
                                               ┌───────────────────┴───────────────────┐
                                               ▼                                       ▼
                                        ┌─────────────┐                         ┌─────────────┐
                                        │   Account   │                         │  Rejection  │
                                        │   Created   │                         │   Email     │
                                        └─────────────┘                         └─────────────┘
                                               │
                                               ▼
                                        ┌─────────────┐
                                        │   Welcome   │
                                        │   Email     │
                                        └─────────────┘
```

---

## Student Portal

**URL:** `http://[server]:14001`
**Login Required:** Yes

### Navigation Menu

```
MAIN MENU
├── Dashboard
├── My Courses
├── My Schedule
├── Flashcards
├── Leaderboard
├── Certificates
└── Notifications

ACCOUNT
├── My Profile
├── Security (Password & 2FA)
└── Settings

└── Sign Out
```

### Pages & Features

#### 1. Dashboard (`/dashboard`)

The main landing page after login.

**Widgets:**
- **Stats Grid**
  - Total XP earned
  - Current Level
  - Day Streak
  - Enrolled Courses count

- **Daily Challenge**
  - Today's challenge with progress bar
  - XP reward display
  - Auto-generated challenges (Complete lessons, Pass quizzes, Study flashcards)

- **Today's Schedule**
  - Classes scheduled for today
  - Time, course, instructor, location
  - Join button for online classes

- **Continue Learning**
  - Courses in progress
  - Progress percentage
  - Resume button

- **Recent Activity**
  - Latest completed lessons
  - Quiz attempts
  - Badges earned

#### 2. My Courses (`/my-courses`)

View and access enrolled courses.

**Features:**
- Course cards with progress bars
- Filter by status (In Progress, Completed, All)
- Course thumbnail images
- Quick access to lessons

#### 3. Course Learning (`/course/<id>`)

Individual course learning interface.

**Features:**
- Course overview and description
- Module accordion with lessons
- Progress tracking per module
- Lesson list with completion status
- Prerequisites display

#### 4. Lesson Viewer (`/lesson/<course_id>/<lesson_id>`)

Content consumption page.

**Features:**
- Video player (YouTube, Vimeo, direct)
- Text/article content
- Code snippets with syntax highlighting
- Downloadable materials
- Mark as complete button
- Quiz access (if available)
- Bookmarks and notes
- Previous/Next navigation

#### 5. Quiz (`/quiz/<quiz_id>`)

Interactive assessment system.

**Features:**
- Timed quizzes (optional)
- Multiple choice questions
- Question shuffling (configurable)
- Immediate or delayed feedback
- Score display
- Attempt history
- Passing score requirements

#### 6. My Schedule (`/schedule`)

Class timetable and schedule management.

**Sections:**
- **Today's Highlight** - Classes scheduled for today
- **Weekly Grid** - 7-day view of all classes
- **All Classes Table** - Complete schedule list

**Information Displayed:**
- Day of week
- Start/End time
- Course name
- Instructor
- Location (room or "Online")
- Join meeting button (for online classes)

#### 7. Flashcards (`/flashcards`)

Spaced repetition study tool.

**Tabs:**
- **Study** - Review due cards with flip animation
  - Front/Back card display
  - Rating buttons (Forgot, Hard, Good, Easy)
  - SM-2 algorithm for scheduling reviews
  - Progress through deck

- **Manage** - View all flashcards
  - Edit existing cards
  - Delete cards
  - Filter by course

- **Create** - Add new flashcards
  - Front text (question)
  - Back text (answer)
  - Course association (optional)

#### 8. Leaderboard (`/leaderboard`)

Gamification rankings.

**Features:**
- Top students by XP
- Current user's rank highlighted
- Profile avatars
- Level display
- Badge count
- Weekly/Monthly/All-time filters

#### 9. Certificates (`/certificates`)

Achievement certificates.

**Features:**
- List of earned certificates
- Certificate details (course, date, grade)
- Download PDF
- Share certificate link
- Verify certificate (public URL)

#### 10. Notifications (`/notifications`)

In-app notification center.

**Features:**
- Unread/All toggle
- Mark as read
- Mark all as read
- Delete notifications
- Notification types (enrollment, badge, reminder, announcement)

#### 11. Profile (`/profile`)

User profile management.

**Editable Fields:**
- First name, Last name
- Phone number
- Date of birth
- Gender
- Address, City, Country
- Profile image

#### 12. Security (`/change-password`)

Account security settings.

**Features:**
- Change password
- Enable/Disable 2FA (TOTP)
- QR code for authenticator app setup
- Backup codes

#### 13. Settings (`/settings`)

User preferences.

**Options:**
- Email notification preferences
- Dark mode toggle (if implemented)
- Language preference
- Timezone

---

## Admin Panel

**URL:** `http://[server]:14002`
**Access:** Staff roles only (superuser, admin, business_manager, accountant, supervisor, lecturer)

### Navigation Menu

```
├── Dashboard
├── Users
├── Courses
├── Applications
├── Payments
├── Reports
└── Settings
```

### Pages & Features

#### 1. Dashboard (`/dashboard`)

Admin overview and quick stats.

**Stats Cards:**
- Total Users
- Active Students
- Total Courses
- Pending Applications
- Revenue (MTD)
- Enrollments (MTD)

**Widgets:**
- Recent Applications (pending)
- Recent Enrollments
- Popular Courses
- Revenue Chart

#### 2. Users (`/users`)

User management.

**Features:**
- List all users with pagination
- Filter by role (Student, Lecturer, Admin, etc.)
- Search by name/email
- Create new user
- Edit user details
- Activate/Deactivate accounts
- Assign roles

**Create User Form:**
- Email (required)
- Password (required)
- First name, Last name
- Phone number
- Role selection (multiple)

#### 3. Courses (`/courses`)

Course management.

**Features:**
- List all courses
- Filter by category, status
- Search by title
- Create new course
- Edit course details
- Publish/Unpublish courses
- View enrollments

**Course Details:**
- Title, Slug
- Short/Full description
- Category
- Price (ZMW)
- Duration (hours)
- Difficulty level
- Delivery mode (Online/Hybrid/In-person)
- Start/End dates
- Prerequisites
- Featured flag

#### 4. Curriculum Management (`/courses/<id>/curriculum`)

Course content builder.

**Features:**
- Add/Edit/Delete modules
- Add/Edit/Delete lessons
- Reorder modules and lessons
- Lesson types:
  - Video (YouTube, Vimeo, Direct URL)
  - Text/Article
  - Document
  - Interactive
- Upload materials (PDF, documents)
- Create/Edit quizzes
- Quiz question management

**Lesson Details:**
- Title, Description
- Content type
- Content URL or text
- Duration (minutes)
- Order index
- Preview flag
- Lock status

**Quiz Settings:**
- Title, Description
- Time limit (minutes)
- Passing score (%)
- Max attempts
- Shuffle questions
- Show correct answers
- Active status

#### 5. Applications (`/applications`)

Course application management.

**Features:**
- List applications by status
- Status filters: Pending, Approved, Rejected
- View application details
- Approve application (creates student account)
- Reject application (with reason)
- Application history

**Application Details:**
- Applicant information
- Course applied for
- Application date
- Educational background
- Employment status
- How they heard about us
- Additional notes

#### 6. Payments (`/payments`)

Payment tracking and management.

**Features:**
- List all payments
- Filter by status (Pending, Completed, Failed)
- Payment details
- Manual payment recording
- Receipt generation
- Refund processing (future)

**Payment Information:**
- Student name
- Course
- Amount (ZMW)
- Payment method
- Transaction ID
- Status
- Date

#### 7. Reports (`/reports`)

Analytics and reporting.

**Available Reports:**
- Enrollment statistics
- Revenue reports
- Course completion rates
- Student progress
- Quiz performance
- Certificate issuance

#### 8. Settings (`/settings`)

System configuration.

**Tabs:**

**General:**
- Company name
- Tagline

**Email Settings:**
- SMTP Host (default: smtp.gmail.com)
- SMTP Port (default: 587)
- Gmail Address
- App Password
- Sender Name
- Test Email feature

**SMS Settings:**
- API URL
- API Key
- Sender ID

**Payment Settings:**
- CGrate API URL (future)
- API Key
- Callback URL

---

## API Reference

**Base URL:** `http://[server]:14003/api/v1`

### Authentication

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/auth/login` | POST | User login |
| `/auth/login/2fa` | POST | Complete 2FA login |
| `/auth/me` | GET | Get current user |
| `/auth/forgot-password` | POST | Request password reset |
| `/auth/reset-password` | POST | Reset password with token |

### Users

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/users` | GET | List users |
| `/users` | POST | Create user |
| `/users/{id}` | GET | Get user details |
| `/users/{id}` | PUT | Update user |
| `/users/{id}/2fa/enable` | POST | Enable 2FA |
| `/users/{id}/2fa/verify` | POST | Verify 2FA setup |
| `/users/{id}/2fa/disable` | POST | Disable 2FA |

### Courses

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/courses/` | GET | List published courses |
| `/courses/` | POST | Create course |
| `/courses/{slug}` | GET | Get course by slug |
| `/courses/by-id/{id}` | GET | Get course by ID |
| `/courses/{id}` | PUT | Update course |
| `/courses/{id}/curriculum` | GET | Get course curriculum |
| `/courses/{id}/modules` | POST | Create module |
| `/courses/{id}/modules/{mid}/lessons` | POST | Create lesson |
| `/courses/lessons/{id}` | GET | Get lesson details |
| `/courses/lessons/{id}` | PUT | Update lesson |
| `/courses/lessons/{id}/materials` | POST | Add material |
| `/courses/lessons/{id}/materials/upload` | POST | Upload material file |
| `/courses/categories` | GET | List categories |

### Enrollments

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/enrollments` | GET | Get user's enrollments |
| `/enrollments/all` | GET | List all enrollments (admin) |
| `/enrollments/{id}` | GET | Get enrollment details |
| `/enrollments/{id}/progress` | GET | Get enrollment progress |

### Progress

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/progress/lesson/{id}/complete` | POST | Mark lesson complete |
| `/progress/course/{id}` | GET | Get course progress |

### Quizzes

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/quizzes/{id}` | GET | Get quiz details |
| `/quizzes/{id}/start` | POST | Start quiz attempt |
| `/quizzes/{id}/submit` | POST | Submit quiz answers |
| `/quizzes/{id}/attempts` | GET | Get user's attempts |
| `/quizzes/{id}/settings` | PATCH | Update quiz settings |
| `/quizzes/{id}/questions` | POST | Add question |
| `/quizzes/questions/{id}` | PUT | Update question |
| `/quizzes/questions/{id}` | DELETE | Delete question |

### Applications

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/applications` | GET | List applications |
| `/applications` | POST | Submit application |
| `/applications/{id}` | GET | Get application details |
| `/applications/{id}/approve` | POST | Approve application |
| `/applications/{id}/reject` | POST | Reject application |

### Gamification

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/gamification/profile` | GET | Get user's gamification profile |
| `/gamification/leaderboard` | GET | Get leaderboard |
| `/gamification/badges` | GET | List all badges |
| `/gamification/my-badges` | GET | Get user's badges |
| `/gamification/daily-challenge` | GET | Get today's challenge |
| `/gamification/daily-challenge/progress` | POST | Update challenge progress |
| `/gamification/flashcards` | GET | List user's flashcards |
| `/gamification/flashcards` | POST | Create flashcard |
| `/gamification/flashcards/{id}` | PUT | Update flashcard |
| `/gamification/flashcards/{id}` | DELETE | Delete flashcard |
| `/gamification/flashcards/study` | GET | Get cards due for review |
| `/gamification/flashcards/{id}/review` | POST | Submit card review |

### Schedules

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/schedules/` | GET | List all schedules |
| `/schedules/` | POST | Create schedule |
| `/schedules/{id}` | GET | Get schedule details |
| `/schedules/{id}` | PUT | Update schedule |
| `/schedules/{id}` | DELETE | Delete schedule |
| `/schedules/my-schedule` | GET | Get current user's schedule |
| `/schedules/today` | GET | Get today's classes |
| `/schedules/course/{id}` | GET | Get course schedule |

### Certificates

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/certificates` | GET | Get user's certificates |
| `/certificates/{id}` | GET | Get certificate details |
| `/certificates/verify/{number}` | GET | Verify certificate |

### Notifications

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/notifications` | GET | Get user's notifications |
| `/notifications/unread-count` | GET | Get unread count |
| `/notifications/{id}/read` | PUT | Mark as read |
| `/notifications/mark-all-read` | PUT | Mark all as read |
| `/notifications/{id}` | DELETE | Delete notification |
| `/notifications/send` | POST | Send notification (admin) |
| `/notifications/broadcast` | POST | Broadcast to all (admin) |
| `/notifications/test-email` | POST | Send test email (admin) |

### Settings

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/settings/` | GET | List settings |
| `/settings/{key}` | GET | Get setting |
| `/settings/{key}` | PUT | Update setting |
| `/settings/notification-config/all` | GET | Get email/SMS config |
| `/settings/notification-config/all` | PUT | Update email/SMS config |
| `/settings/payment-config/all` | GET | Get payment config |
| `/settings/payment-config/all` | PUT | Update payment config |

### Bookmarks & Notes

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/bookmarks` | GET | Get user's bookmarks |
| `/bookmarks/lesson/{id}` | POST | Toggle bookmark |
| `/notes/lesson/{id}` | GET | Get lesson notes |
| `/notes/lesson/{id}` | POST | Save/Update note |

---

## Database Schema

### Core Tables

```
users
├── id (UUID, PK)
├── email (unique)
├── password_hash
├── first_name
├── last_name
├── phone
├── profile_image
├── date_of_birth
├── gender
├── address, city, country
├── national_id
├── is_active
├── is_verified
├── must_change_password
├── two_factor_enabled
├── two_factor_secret
├── last_login
└── created_at

roles
├── id (UUID, PK)
├── name (unique)
├── description
├── permissions (JSONB)
└── created_at

user_roles
├── id (UUID, PK)
├── user_id (FK → users)
└── role_id (FK → roles)
```

### Course Tables

```
course_categories
├── id (UUID, PK)
├── name
├── slug (unique)
├── description
├── icon
└── created_at

courses
├── id (UUID, PK)
├── title
├── slug (unique)
├── short_description
├── full_description
├── category_id (FK)
├── thumbnail_url
├── price
├── currency
├── duration_hours
├── difficulty_level
├── delivery_mode
├── start_date, end_date
├── is_published
├── is_featured
├── prerequisites
└── created_at

modules
├── id (UUID, PK)
├── course_id (FK)
├── title
├── description
├── order_index
├── is_locked
└── created_at

lessons
├── id (UUID, PK)
├── module_id (FK)
├── title
├── description
├── content_type
├── content_url
├── content_text
├── duration_minutes
├── order_index
├── is_locked
├── is_preview
└── created_at

lesson_materials
├── id (UUID, PK)
├── lesson_id (FK)
├── title
├── file_url
├── file_type
├── file_size
├── is_required
└── created_at
```

### Assessment Tables

```
quizzes
├── id (UUID, PK)
├── lesson_id (FK)
├── title
├── description
├── time_limit_minutes
├── passing_score
├── max_attempts
├── shuffle_questions
├── show_correct_answers
├── is_active
└── created_at

quiz_questions
├── id (UUID, PK)
├── quiz_id (FK)
├── question_text
├── question_type
├── options (JSONB)
├── correct_answer
├── points
├── explanation
├── order_index
└── created_at

quiz_attempts
├── id (UUID, PK)
├── quiz_id (FK)
├── user_id (FK)
├── enrollment_id (FK)
├── score
├── total_points
├── passed
├── started_at
├── completed_at
├── answers (JSONB)
└── created_at
```

### Enrollment & Progress

```
course_applications
├── id (UUID, PK)
├── course_id (FK)
├── first_name, last_name
├── email, phone
├── date_of_birth, gender
├── address, city, country
├── national_id
├── education_level
├── employment_status
├── how_heard_about_us
├── additional_notes
├── status (pending/approved/rejected)
├── rejection_reason
├── reviewed_by (FK)
├── reviewed_at
└── created_at

enrollments
├── id (UUID, PK)
├── user_id (FK)
├── course_id (FK)
├── enrolled_at
├── status (active/completed/suspended)
├── progress_percentage
├── completed_at
├── final_grade
└── created_at

student_progress
├── id (UUID, PK)
├── enrollment_id (FK)
├── lesson_id (FK)
├── is_completed
├── completed_at
├── time_spent_minutes
└── created_at
```

### Gamification Tables

```
user_gamification
├── id (UUID, PK)
├── user_id (FK, unique)
├── total_xp
├── level
├── current_streak
├── longest_streak
├── last_activity_date
└── created_at

badges
├── id (UUID, PK)
├── name
├── description
├── icon_url
├── badge_type
├── requirement_type
├── requirement_value
├── xp_reward
├── is_active
└── created_at

user_badges
├── id (UUID, PK)
├── user_id (FK)
├── badge_id (FK)
├── earned_at
└── created_at

xp_transactions
├── id (UUID, PK)
├── user_id (FK)
├── amount
├── transaction_type
├── description
├── reference_id
└── created_at

daily_challenges
├── id (UUID, PK)
├── challenge_date (unique)
├── challenge_type
├── title
├── description
├── target_value
├── xp_reward
└── created_at

user_daily_challenges
├── id (UUID, PK)
├── user_id (FK)
├── challenge_id (FK)
├── current_progress
├── is_completed
├── completed_at
└── created_at

flashcards
├── id (UUID, PK)
├── user_id (FK)
├── course_id (FK, optional)
├── front_text
├── back_text
└── created_at

user_flashcard_progress
├── id (UUID, PK)
├── user_id (FK)
├── flashcard_id (FK)
├── ease_factor
├── interval_days
├── repetitions
├── next_review_date
├── last_reviewed_at
└── created_at
```

### System Tables

```
teaching_schedule
├── id (UUID, PK)
├── course_id (FK)
├── lecturer_id (FK)
├── day_of_week (0-6)
├── start_time
├── end_time
├── room_location
├── is_online
├── meeting_link
└── created_at

certificates
├── id (UUID, PK)
├── enrollment_id (FK)
├── user_id (FK)
├── course_id (FK)
├── certificate_number (unique)
├── issue_date
├── final_grade
├── certificate_url
└── created_at

payments
├── id (UUID, PK)
├── user_id (FK)
├── enrollment_id (FK)
├── course_id (FK)
├── amount
├── currency
├── payment_method
├── payment_provider
├── transaction_id
├── status
├── payment_date
├── receipt_number
├── invoice_number
├── payment_metadata (JSONB)
└── created_at

notifications
├── id (UUID, PK)
├── user_id (FK)
├── title
├── message
├── notification_type
├── is_read
├── link
└── created_at

system_settings
├── id (UUID, PK)
├── setting_key (unique)
├── setting_value
├── setting_type
├── category
├── description
├── is_sensitive
├── updated_by (FK)
└── updated_at

audit_log
├── id (UUID, PK)
├── user_id (FK)
├── action
├── entity_type
├── entity_id
├── old_values (JSONB)
├── new_values (JSONB)
├── ip_address
├── user_agent
└── created_at
```

---

## Gamification System

### XP (Experience Points)

| Action | XP Reward |
|--------|-----------|
| Complete lesson | 10-50 XP |
| Pass quiz | 25-100 XP |
| Perfect quiz score | +50 XP bonus |
| Complete course | 200-500 XP |
| Daily login | 5 XP |
| Maintain streak | 10 XP/day |
| Complete daily challenge | 50-100 XP |
| Review flashcard | 2 XP |

### Levels

```
Level 1:    0 - 99 XP
Level 2:  100 - 299 XP
Level 3:  300 - 599 XP
Level 4:  600 - 999 XP
Level 5: 1000 - 1499 XP
...continues with increasing thresholds
```

### Badges

| Badge | Requirement |
|-------|-------------|
| First Steps | Complete first lesson |
| Quick Learner | Complete 10 lessons |
| Course Champion | Complete a course |
| Quiz Master | Pass 10 quizzes |
| Perfect Score | Get 100% on a quiz |
| Week Warrior | 7-day streak |
| Month Master | 30-day streak |
| Early Bird | Login before 7 AM |
| Night Owl | Complete lesson after 10 PM |
| Social Butterfly | Top 10 on leaderboard |

### Daily Challenges

Auto-generated challenges based on user activity:

- Complete X lessons today
- Pass a quiz
- Study X flashcards
- Maintain your streak
- Earn X XP today

### Streaks

- **Current Streak**: Consecutive days with learning activity
- **Longest Streak**: Personal best streak record
- Streak resets at midnight if no activity
- Activity = completing a lesson, passing a quiz, or reviewing flashcards

---

## Email & Notifications

### Email Templates

| Template | Trigger |
|----------|---------|
| Application Received | When user submits course application |
| Application Approved | When admin approves application |
| Application Rejected | When admin rejects application |
| Password Reset | When user requests password reset |
| Enrollment Confirmed | When payment is completed |
| Course Completed | When student completes a course |
| Certificate Ready | When certificate is generated |
| Badge Earned | When student earns a badge |
| Lesson Reminder | When student is inactive |
| Weekly Progress | Weekly summary email |

### Email Configuration

**Gmail Setup:**
1. Enable 2-Step Verification in Google Account
2. Generate App Password (Security → App passwords)
3. Use App Password in SMTP settings

**SMTP Settings:**
```
Host: smtp.gmail.com
Port: 587
TLS: Enabled
Username: your-email@gmail.com
Password: 16-character app password
```

### In-App Notifications

Types:
- `enrollment` - Enrollment updates
- `course` - Course announcements
- `badge` - Badge earned
- `certificate` - Certificate ready
- `reminder` - Learning reminders
- `system` - System announcements

---

## Security Features

### Authentication

- **Password Hashing**: bcrypt with salt
- **JWT Tokens**: Access (30 min) + Refresh (7 days)
- **2FA**: TOTP (Google Authenticator compatible)
- **Password Requirements**: Min 8 chars, mixed case, numbers

### Two-Factor Authentication

1. User enables 2FA in settings
2. System generates TOTP secret
3. User scans QR code with authenticator app
4. User verifies with first code
5. Backup codes generated
6. On login, 2FA code required if enabled

### Role-Based Access Control

| Role | Permissions |
|------|-------------|
| `superuser` | Full system access |
| `admin` | Manage users, courses, applications |
| `business_manager` | Reports, payments |
| `accountant` | Payments, financial reports |
| `supervisor` | Course management |
| `lecturer` | Own courses, student progress |
| `student` | Learning access |

### API Security

- JWT Bearer authentication
- Role-based endpoint protection
- Rate limiting (Redis-backed)
- Input validation (Pydantic)
- SQL injection prevention (SQLAlchemy ORM)
- XSS prevention (Jinja2 auto-escaping)

---

## Configuration

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://codesync:password@db:5432/codesync_academy

# Redis
REDIS_URL=redis://redis:6379/0

# JWT
JWT_SECRET_KEY=your-secret-key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Email (can be overridden via admin panel)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
EMAIL_FROM_NAME=CodeSync Academy
EMAIL_FROM=

# URLs
STUDENT_PORTAL_URL=http://localhost:14001
ADMIN_PANEL_URL=http://localhost:14002
API_URL=http://api:8000

# File Uploads
UPLOAD_DIR=/app/uploads
MAX_UPLOAD_SIZE=10485760  # 10MB
```

### Docker Compose

```yaml
services:
  db:
    image: postgres:15
    environment:
      POSTGRES_USER: codesync
      POSTGRES_PASSWORD: password
      POSTGRES_DB: codesync_academy
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U codesync -d codesync_academy"]

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    build: ./api
    ports:
      - "14003:8000"
    depends_on:
      - db
      - redis

  student-portal:
    build: ./student-portal
    ports:
      - "14001:5000"
    depends_on:
      - api

  admin-panel:
    build: ./admin-panel
    ports:
      - "14002:5000"
    depends_on:
      - api

  website:
    build: ./website
    ports:
      - "14000:5000"
    depends_on:
      - api
```

---

## Quick Start

### 1. Start Services

```bash
cd /var/www/html/academy/codesync-academy
docker-compose up -d
```

### 2. Access Points

- **Website**: http://localhost:14000
- **Student Portal**: http://localhost:14001
- **Admin Panel**: http://localhost:14002
- **API Docs**: http://localhost:14003/docs

### 3. Default Admin Login

```
Email: admin@codesync.co.zm
Password: Admin@123
```

### 4. Configure Email

1. Login to Admin Panel
2. Go to Settings → Email Settings
3. Enter Gmail address and App Password
4. Save and test

---

## Support

For issues and feature requests, contact the development team or create an issue in the project repository.

---

**CodeSync Academy** - *Transforming Zambia's Digital Future*
