"""
Seed data for CodeSync Academy
Run this script to populate sample courses and data
"""
from sqlalchemy.orm import Session
from decimal import Decimal
from .database import SessionLocal
from .models import Course, CourseCategory, Module, Lesson, Quiz, QuizQuestion
import uuid


def seed_sample_courses(db: Session):
    """Create sample courses"""

    # Get categories
    programming_cat = db.query(CourseCategory).filter(CourseCategory.slug == "programming").first()
    web_dev_cat = db.query(CourseCategory).filter(CourseCategory.slug == "web-development").first()
    data_science_cat = db.query(CourseCategory).filter(CourseCategory.slug == "data-science").first()
    cybersecurity_cat = db.query(CourseCategory).filter(CourseCategory.slug == "cybersecurity").first()
    cloud_cat = db.query(CourseCategory).filter(CourseCategory.slug == "cloud-computing").first()

    # Check if courses already exist
    existing = db.query(Course).first()
    if existing:
        print("Sample courses already exist, skipping...")
        return

    sample_courses = [
        {
            "title": "Python Programming Fundamentals",
            "slug": "python-programming-fundamentals",
            "short_description": "Master Python from scratch. Learn core programming concepts, data structures, and build real projects.",
            "full_description": """This comprehensive course covers everything you need to become proficient in Python programming.

Starting from the basics, you'll learn:
- Variables, data types, and operators
- Control flow and loops
- Functions and modules
- Object-oriented programming
- File handling
- Error handling and debugging
- Working with libraries

By the end of this course, you'll be able to write clean, efficient Python code and tackle real-world programming challenges.""",
            "category_id": programming_cat.id if programming_cat else None,
            "price": Decimal("1500.00"),
            "currency": "ZMW",
            "duration_hours": 40,
            "difficulty_level": "beginner",
            "prerequisites": "Basic computer literacy",
            "requirements": "Computer with internet access, Python 3.11+ installed",
            "what_you_learn": [
                "Write Python programs from scratch",
                "Understand core programming concepts",
                "Work with data structures",
                "Build practical projects",
                "Debug and test code effectively"
            ],
            "target_audience": "Complete beginners who want to start programming",
            "is_published": True,
            "is_featured": True
        },
        {
            "title": "Web Development with Django",
            "slug": "web-development-with-django",
            "short_description": "Build powerful web applications using Python and Django framework.",
            "full_description": """Learn to build full-stack web applications with Django, Python's most popular web framework.

Course covers:
- Django architecture and MVT pattern
- Models and databases
- Views and templates
- Forms and authentication
- REST APIs
- Deployment

You'll build multiple projects including a blog, e-commerce site, and social network.""",
            "category_id": web_dev_cat.id if web_dev_cat else None,
            "price": Decimal("2500.00"),
            "currency": "ZMW",
            "duration_hours": 60,
            "difficulty_level": "intermediate",
            "prerequisites": "Basic Python knowledge, HTML/CSS fundamentals",
            "requirements": "Python 3.11+, VS Code or similar IDE",
            "what_you_learn": [
                "Build complete web applications",
                "Work with databases",
                "Implement user authentication",
                "Create REST APIs",
                "Deploy applications to production"
            ],
            "target_audience": "Developers who know Python and want to build web apps",
            "is_published": True,
            "is_featured": True
        },
        {
            "title": "Data Science with Python",
            "slug": "data-science-with-python",
            "short_description": "Analyze data, create visualizations, and build machine learning models.",
            "full_description": """Become a data scientist with this comprehensive course covering the entire data science pipeline.

Topics include:
- NumPy and Pandas for data manipulation
- Matplotlib and Seaborn for visualization
- Statistical analysis
- Machine learning with scikit-learn
- Deep learning introduction
- Real-world case studies

Work with real datasets and build a portfolio of data science projects.""",
            "category_id": data_science_cat.id if data_science_cat else None,
            "price": Decimal("3500.00"),
            "currency": "ZMW",
            "duration_hours": 80,
            "difficulty_level": "advanced",
            "prerequisites": "Strong Python skills, basic statistics knowledge",
            "requirements": "Python 3.11+, Jupyter Notebook, 8GB RAM recommended",
            "what_you_learn": [
                "Manipulate and clean data",
                "Create insightful visualizations",
                "Apply statistical methods",
                "Build machine learning models",
                "Work on real data science projects"
            ],
            "target_audience": "Programmers wanting to transition into data science",
            "is_published": True,
            "is_featured": True
        },
        {
            "title": "Cybersecurity Essentials",
            "slug": "cybersecurity-essentials",
            "short_description": "Learn to protect systems and networks from cyber threats.",
            "full_description": """Start your cybersecurity career with this foundational course covering essential security concepts.

You'll learn:
- Security fundamentals and CIA triad
- Network security
- Cryptography basics
- Vulnerability assessment
- Ethical hacking introduction
- Security best practices
- Incident response

Includes hands-on labs and real-world scenarios.""",
            "category_id": cybersecurity_cat.id if cybersecurity_cat else None,
            "price": Decimal("2000.00"),
            "currency": "ZMW",
            "duration_hours": 50,
            "difficulty_level": "beginner",
            "prerequisites": "Basic IT knowledge, networking fundamentals helpful",
            "requirements": "Computer with virtualization capability",
            "what_you_learn": [
                "Understand security principles",
                "Identify vulnerabilities",
                "Implement security measures",
                "Respond to security incidents",
                "Conduct basic penetration testing"
            ],
            "target_audience": "IT professionals and anyone interested in cybersecurity",
            "is_published": True,
            "is_featured": False
        },
        {
            "title": "Cloud Computing with AWS",
            "slug": "cloud-computing-with-aws",
            "short_description": "Master Amazon Web Services and cloud infrastructure.",
            "full_description": """Learn cloud computing with AWS, the world's leading cloud platform.

Course covers:
- AWS fundamentals and console
- EC2 and compute services
- S3 and storage
- VPC and networking
- IAM and security
- Lambda and serverless
- Database services (RDS, DynamoDB)
- Deployment and DevOps

Prepare for AWS certification exams.""",
            "category_id": cloud_cat.id if cloud_cat else None,
            "price": Decimal("3000.00"),
            "currency": "ZMW",
            "duration_hours": 70,
            "difficulty_level": "intermediate",
            "prerequisites": "Basic IT knowledge, Linux command line helpful",
            "requirements": "AWS Free Tier account",
            "what_you_learn": [
                "Navigate AWS console",
                "Deploy scalable applications",
                "Configure networking and security",
                "Use serverless technologies",
                "Prepare for AWS certifications"
            ],
            "target_audience": "Developers and IT professionals moving to cloud",
            "is_published": True,
            "is_featured": True
        }
    ]

    for course_data in sample_courses:
        course = Course(**course_data)
        db.add(course)
        db.flush()

        # Add sample modules and lessons for each course
        modules_data = [
            {"title": "Introduction", "order_index": 1, "is_locked": False},
            {"title": "Core Concepts", "order_index": 2, "is_locked": True},
            {"title": "Practical Applications", "order_index": 3, "is_locked": True},
            {"title": "Advanced Topics", "order_index": 4, "is_locked": True},
            {"title": "Final Project", "order_index": 5, "is_locked": True}
        ]

        for mod_data in modules_data:
            module = Module(
                course_id=course.id,
                title=mod_data["title"],
                order_index=mod_data["order_index"],
                is_locked=mod_data["is_locked"],
                description=f"Learn about {mod_data['title'].lower()} in this module."
            )
            db.add(module)
            db.flush()

            # Add sample lessons to each module
            for i in range(3):
                lesson = Lesson(
                    module_id=module.id,
                    title=f"Lesson {i + 1}: {mod_data['title']} Part {i + 1}",
                    description=f"This lesson covers part {i + 1} of {mod_data['title'].lower()}.",
                    content_type="video" if i == 0 else "pdf" if i == 1 else "text",
                    order_index=i + 1,
                    duration_minutes=30 + (i * 10),
                    is_locked=mod_data["is_locked"],
                    is_preview=(mod_data["order_index"] == 1 and i == 0)
                )
                db.add(lesson)

        # Add a pre-test quiz
        pretest = Quiz(
            course_id=course.id,
            title="Course Pre-Test",
            description="Assess your current knowledge before starting the course.",
            quiz_type="pre_test",
            time_limit_minutes=15,
            passing_score=50,
            max_attempts=1,
            shuffle_questions=True
        )
        db.add(pretest)
        db.flush()

        # Add sample questions
        questions = [
            {
                "question_text": f"What is the primary purpose of this {course.title.split()[0]} course?",
                "question_type": "multiple_choice",
                "options": [
                    {"id": "a", "text": "Entertainment", "is_correct": False},
                    {"id": "b", "text": "Learning practical skills", "is_correct": True},
                    {"id": "c", "text": "Social networking", "is_correct": False},
                    {"id": "d", "text": "Gaming", "is_correct": False}
                ],
                "points": 1,
                "order_index": 1
            },
            {
                "question_text": "Have you had any prior experience in this field?",
                "question_type": "true_false",
                "correct_answer": "true",
                "points": 1,
                "order_index": 2
            }
        ]

        for q_data in questions:
            question = QuizQuestion(
                quiz_id=pretest.id,
                **q_data
            )
            db.add(question)

    db.commit()
    print(f"Created {len(sample_courses)} sample courses with modules, lessons, and quizzes")


def run_seed():
    """Run all seed functions"""
    db = SessionLocal()
    try:
        seed_sample_courses(db)
        print("Seed data created successfully!")
    except Exception as e:
        print(f"Error seeding data: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
