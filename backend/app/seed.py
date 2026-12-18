"""Demo data. Run after migrations:  python -m app.seed   (idempotent)"""
from datetime import timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.db import registry  # noqa: F401
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.modules.assessments.models import Question, Quiz, QuizOption
from app.modules.assignments.models import Assignment
from app.modules.content.models import LearningMaterial, Lesson, Module
from app.modules.courses.models import Announcement, Category, Course, CourseSession
from app.modules.enrollments.models import Enrollment
from app.modules.users.models import User, UserRole

DEMO_USERS = [
    ("admin@digikul.dev", "Asha Admin", "Admin@12345", ["ADMIN"]),
    ("instructor@digikul.dev", "Ishaan Instructor", "Teach@12345", ["INSTRUCTOR", "STUDENT"]),
    ("student@digikul.dev", "Sneha Student", "Learn@12345", ["STUDENT"]),
    ("student2@digikul.dev", "Sameer Student", "Learn@12345", ["STUDENT"]),
]

NORMALIZATION = """Normalization is the process of organizing a relational database so the same fact is stored only once.
First Normal Form (1NF): every column holds a single atomic value and there are no repeating groups.
Second Normal Form (2NF): the table is in 1NF and every non-key column depends on the whole primary key, not just part of it.
Third Normal Form (3NF): the table is in 2NF and non-key columns depend only on the key, never on other non-key columns.
Example: instead of storing a student's city name in every enrollment row, store the city once in a students table and reference it by id.
Benefits: less duplicated data, fewer update anomalies, easier maintenance."""

SQL_BASICS = """SQL (Structured Query Language) is used to query relational databases.
SELECT chooses columns, FROM chooses the table, WHERE filters rows, ORDER BY sorts results.
JOIN combines rows from two tables that share a related column, for example students JOIN enrollments ON students.id = enrollments.student_id.
GROUP BY with aggregate functions such as COUNT and AVG summarizes rows per group."""


def main() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(User.id).where(User.email == "admin@digikul.dev")):
            print("Seed data already present - nothing to do.")
            return
        users = {}
        for email, name, pw, roles in DEMO_USERS:
            u = User(email=email, full_name=name, password_hash=hash_password(pw), bio="Demo account." if "INSTRUCTOR" in roles else None)
            u.role_links = [UserRole(role=r) for r in roles]
            db.add(u)
            users[email] = u
        cats = {n: Category(name=n) for n in ["Programming", "Data & AI", "Design", "Business", "Languages"]}
        db.add_all(cats.values())
        db.flush()
        teacher = users["instructor@digikul.dev"]

        # Course 1: self-paced
        c1 = Course(owner_id=teacher.id, category_id=cats["Data & AI"].id, title="Introduction to Databases",
                    description="Learn how relational databases work: tables, SQL and normalization, step by step.",
                    prerequisites="None - curious beginners welcome.", delivery_mode="SELF_PACED", status="PUBLISHED", published_at=utcnow())
        db.add(c1)
        db.flush()
        m1, m2 = Module(course_id=c1.id, title="Getting started", position=1), Module(course_id=c1.id, title="Designing good tables", position=2)
        db.add_all([m1, m2])
        db.flush()
        l1 = Lesson(module_id=m1.id, title="What is a database?", position=1, is_preview=True, is_published=True)
        l2 = Lesson(module_id=m1.id, title="SQL basics", position=2, is_published=True)
        l3 = Lesson(module_id=m2.id, title="Normalization (1NF, 2NF, 3NF)", position=1, is_published=True)
        l4 = Lesson(module_id=m2.id, title="Upcoming: indexing (draft)", position=2, is_published=False)
        db.add_all([l1, l2, l3, l4])
        db.flush()
        db.add_all([
            LearningMaterial(lesson_id=l1.id, kind="TEXT", title="Intro", position=1,
                             text_content="A database is an organized collection of data. A relational database stores data in tables made of rows and columns, and links tables using keys."),
            LearningMaterial(lesson_id=l1.id, kind="VIDEO", title="Databases in 10 minutes (link)", position=2, url="https://www.youtube.com/results?search_query=databases+explained"),
            LearningMaterial(lesson_id=l2.id, kind="TEXT", title="SQL cheat-sheet", position=1, text_content=SQL_BASICS),
            LearningMaterial(lesson_id=l3.id, kind="TEXT", title="Normalization explained", position=1, text_content=NORMALIZATION),
            LearningMaterial(lesson_id=l4.id, kind="TEXT", title="Draft notes", position=1, text_content="Indexes speed up reads. (Instructor-only draft: not visible to students.)"),
        ])
        quiz = Quiz(course_id=c1.id, title="Databases check-in", description="Quick quiz on the basics.", time_limit_minutes=15, max_attempts=2, is_published=True)
        q1 = Question(kind="MCQ", text="Which normal form removes partial dependencies on a composite key?", points=2, position=1,
                      options=[QuizOption(text="1NF", is_correct=False), QuizOption(text="2NF", is_correct=True), QuizOption(text="3NF", is_correct=False)])
        q2 = Question(kind="TRUE_FALSE", text="A primary key may contain duplicate values.", points=1, position=2,
                      options=[QuizOption(text="True", is_correct=False), QuizOption(text="False", is_correct=True)])
        q3 = Question(kind="DESCRIPTIVE", text="In your own words, why do we normalize a database?", points=5, position=3)
        quiz.questions = [q1, q2, q3]
        db.add(quiz)
        db.add(Assignment(course_id=c1.id, title="Design a library database", instructions="Sketch tables for a small library (books, members, loans). Explain your keys in text and/or upload your diagram.",
                          due_at=utcnow() + timedelta(days=7), max_points=100, accepts_text=True, accepts_file=True, max_submissions=2, allow_late=False))
        db.add(Announcement(course_id=c1.id, author_id=teacher.id, title="Welcome!", body="Welcome to Introduction to Databases. Start with the preview lesson."))

        # Course 2: instructor-led
        c2 = Course(owner_id=teacher.id, category_id=cats["Programming"].id, title="Python Foundations - Live Cohort",
                    description="Weekly live sessions with an instructor, plus self-study lessons.", delivery_mode="INSTRUCTOR_LED", status="PUBLISHED", published_at=utcnow())
        db.add(c2)
        db.flush()
        db.add_all([
            CourseSession(course_id=c2.id, title="Session 1: Variables and types", starts_at=utcnow() + timedelta(days=2), ends_at=utcnow() + timedelta(days=2, hours=1),
                          meeting_url="https://meet.example.com/python-1", notes="Bring any questions."),
            CourseSession(course_id=c2.id, title="Session 2: Functions", starts_at=utcnow() + timedelta(days=9), ends_at=utcnow() + timedelta(days=9, hours=1), location="Room 204"),
        ])
        mod = Module(course_id=c2.id, title="Week 1", position=1)
        db.add(mod)
        db.flush()
        les = Lesson(module_id=mod.id, title="Python in five minutes", position=1, is_preview=True, is_published=True)
        db.add(les)
        db.flush()
        db.add(LearningMaterial(lesson_id=les.id, kind="TEXT", title="Overview", position=1, text_content="Python is a readable, general purpose programming language. Variables are created by assignment, e.g. x = 5."))

        # Course 3: draft
        db.add(Course(owner_id=teacher.id, category_id=cats["Design"].id, title="UI Design Basics (draft)", description="Work in progress.", status="DRAFT"))
        db.flush()
        db.add(Enrollment(student_id=users["student@digikul.dev"].id, course_id=c1.id))
        db.commit()
        print("Seeded. Demo logins:")
        for email, _, pw, roles in DEMO_USERS:
            print(f"  {email:28} {pw:14} {'/'.join(roles)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
