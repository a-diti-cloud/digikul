from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.db.base import utcnow
from app.modules.courses.models import Course
from app.modules.enrollments.models import Enrollment
from app.modules.notifications.service import notify
from app.modules.progress.service import course_progress
from app.modules.users.models import User
from app.shared.access import active_enrollment


def enroll(db: Session, user: User, course: Course) -> Enrollment:
    if "STUDENT" not in user.roles:
        raise Forbidden("Only users with the STUDENT role can enroll in courses.")
    if course.status != "PUBLISHED":
        raise NotFound("Course not found.")
    if course.owner_id == user.id:
        raise AppError("You cannot enroll in your own course.", "own_course")
    if active_enrollment(db, user.id, course.id):
        raise Conflict("You are already enrolled in this course.", "already_enrolled")
    e = Enrollment(student_id=user.id, course_id=course.id)
    db.add(e)
    notify(db, user.id, "ENROLLMENT", f"You're enrolled in {course.title}", "Happy learning!", f"#/learn/{course.id}")
    notify(db, course.owner_id, "ENROLLMENT", f"New student in {course.title}", f"{user.full_name} enrolled.", f"#/teach/{course.id}")
    try:
        db.commit()
    except IntegrityError:  # concurrent duplicate caught by the partial unique index
        db.rollback()
        raise Conflict("You are already enrolled in this course.", "already_enrolled")
    return e


def unenroll(db: Session, user: User, course_id: int) -> Enrollment:
    e = active_enrollment(db, user.id, course_id)
    if not e:
        raise NotFound("You have no active enrollment in this course.")
    e.status, e.unenrolled_at = "UNENROLLED", utcnow()  # history is kept; nothing else is touched
    db.commit()
    return e


def enrollment_dict(e: Enrollment, progress: float | None = None) -> dict:
    c = e.course
    return {"id": e.id, "status": e.status, "enrolled_at": e.enrolled_at, "unenrolled_at": e.unenrolled_at, "course_id": c.id,
            "course_title": c.title, "course_status": c.status, "delivery_mode": c.delivery_mode, "instructor": c.owner.full_name,
            "progress_percent": progress}


def my_enrollments(db: Session, user: User, status: str | None) -> list[dict]:
    stmt = select(Enrollment).where(Enrollment.student_id == user.id).order_by(Enrollment.enrolled_at.desc())
    if status:
        stmt = stmt.where(Enrollment.status == status)
    return [enrollment_dict(e, course_progress(db, user.id, e.course_id)["percent"]) for e in db.scalars(stmt).all()]


def roster(db: Session, course_id: int) -> list[dict]:
    rows = db.scalars(select(Enrollment).where(Enrollment.course_id == course_id).order_by(Enrollment.enrolled_at.desc())).all()
    return [{"enrollment_id": e.id, "student_id": e.student_id, "student_name": e.student.full_name, "student_email": e.student.email,
             "status": e.status, "enrolled_at": e.enrolled_at, "unenrolled_at": e.unenrolled_at,
             "progress_percent": course_progress(db, e.student_id, course_id)["percent"]} for e in rows]
