-- Migration: Add Practical Exercises and CA Score Tracking
-- Date: 2026-01-27

-- Add new columns to modules table
ALTER TABLE modules ADD COLUMN IF NOT EXISTS require_module_test BOOLEAN DEFAULT FALSE;
ALTER TABLE modules ADD COLUMN IF NOT EXISTS module_test_passing_score INTEGER DEFAULT 70;

-- Create practical_exercises table
CREATE TABLE IF NOT EXISTS practical_exercises (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    course_id UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    module_id UUID REFERENCES modules(id) ON DELETE SET NULL,
    lesson_id UUID REFERENCES lessons(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    instructions TEXT NOT NULL,
    exercise_file_url VARCHAR(500),
    exercise_file_name VARCHAR(255),
    max_score INTEGER DEFAULT 100,
    weight_percentage INTEGER DEFAULT 10,
    due_date TIMESTAMP,
    is_required BOOLEAN DEFAULT TRUE,
    allow_late_submission BOOLEAN DEFAULT FALSE,
    late_penalty_percentage INTEGER DEFAULT 10,
    order_index INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Create practical_submissions table
CREATE TABLE IF NOT EXISTS practical_submissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exercise_id UUID NOT NULL REFERENCES practical_exercises(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    enrollment_id UUID NOT NULL REFERENCES enrollments(id) ON DELETE CASCADE,
    submission_file_url VARCHAR(500),
    submission_file_name VARCHAR(255),
    submission_notes TEXT,
    submitted_at TIMESTAMP DEFAULT NOW(),
    is_late BOOLEAN DEFAULT FALSE,
    score INTEGER,
    feedback TEXT,
    graded_by UUID REFERENCES users(id),
    graded_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'submitted',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT unique_exercise_submission UNIQUE (exercise_id, user_id)
);

-- Create course_assessment_config table
CREATE TABLE IF NOT EXISTS course_assessment_config (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    course_id UUID NOT NULL UNIQUE REFERENCES courses(id) ON DELETE CASCADE,
    quiz_weight_percentage INTEGER DEFAULT 30,
    require_all_quizzes_passed BOOLEAN DEFAULT TRUE,
    quiz_passing_score INTEGER DEFAULT 50,
    module_test_required BOOLEAN DEFAULT FALSE,
    module_test_weight_percentage INTEGER DEFAULT 20,
    practical_weight_percentage INTEGER DEFAULT 20,
    require_all_practicals BOOLEAN DEFAULT TRUE,
    final_exam_required BOOLEAN DEFAULT TRUE,
    final_exam_weight_percentage INTEGER DEFAULT 30,
    final_exam_passing_score INTEGER DEFAULT 50,
    attendance_required BOOLEAN DEFAULT FALSE,
    minimum_attendance_percentage INTEGER DEFAULT 75,
    show_attendance_to_students BOOLEAN DEFAULT TRUE,
    overall_passing_score INTEGER DEFAULT 50,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Create student_ca_scores table
CREATE TABLE IF NOT EXISTS student_ca_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrollment_id UUID NOT NULL UNIQUE REFERENCES enrollments(id) ON DELETE CASCADE,
    quiz_average_score NUMERIC(5,2) DEFAULT 0,
    quiz_total_weight NUMERIC(5,2) DEFAULT 0,
    practical_average_score NUMERIC(5,2) DEFAULT 0,
    practical_total_weight NUMERIC(5,2) DEFAULT 0,
    module_test_average_score NUMERIC(5,2) DEFAULT 0,
    module_test_total_weight NUMERIC(5,2) DEFAULT 0,
    final_exam_score NUMERIC(5,2),
    final_exam_weight NUMERIC(5,2) DEFAULT 0,
    attendance_percentage NUMERIC(5,2) DEFAULT 0,
    attendance_met BOOLEAN DEFAULT TRUE,
    ca_score NUMERIC(5,2) DEFAULT 0,
    final_grade NUMERIC(5,2),
    grade_letter VARCHAR(2),
    passed BOOLEAN,
    all_quizzes_passed BOOLEAN DEFAULT FALSE,
    all_practicals_completed BOOLEAN DEFAULT FALSE,
    module_tests_passed BOOLEAN DEFAULT FALSE,
    final_exam_passed BOOLEAN,
    last_calculated TIMESTAMP DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_practical_exercises_course ON practical_exercises(course_id);
CREATE INDEX IF NOT EXISTS idx_practical_exercises_module ON practical_exercises(module_id);
CREATE INDEX IF NOT EXISTS idx_practical_exercises_lesson ON practical_exercises(lesson_id);
CREATE INDEX IF NOT EXISTS idx_practical_submissions_exercise ON practical_submissions(exercise_id);
CREATE INDEX IF NOT EXISTS idx_practical_submissions_user ON practical_submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_practical_submissions_enrollment ON practical_submissions(enrollment_id);
CREATE INDEX IF NOT EXISTS idx_student_ca_scores_enrollment ON student_ca_scores(enrollment_id);

-- Add system settings for attendance visibility
INSERT INTO system_settings (id, setting_key, setting_value, setting_type, category, description)
VALUES 
    (gen_random_uuid(), 'show_attendance_to_students', 'true', 'boolean', 'academic', 'Show attendance records to students on their dashboard'),
    (gen_random_uuid(), 'show_ca_to_students', 'true', 'boolean', 'academic', 'Show CA scores to students on their dashboard')
ON CONFLICT (setting_key) DO NOTHING;
