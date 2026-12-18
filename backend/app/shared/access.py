"""Central authorization helpers. Every module (and the AI retrieval) uses these same rules."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotFound
from app.modules.content.models import Lesson
from app.modules.courses.models import Course
from app.modules.enrollments.models import Enrollment
from app.modules.users.models import User


def is_admin(user: User | None) -> bool:
    return bool(user) and "ADMIN" in user.roles


def can_manage_course(user: User | None, course: Course) -> bool:
    """Owner or administrator."""
    return bool(user) and (course.owner_id == user.id or is_admin(user))


def get_course_or_404(db: Session, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course:
        raise NotFound("Course not found.")
    return course


def require_manage(db: Session, user: User, course_id: int) -> Course:
    course = get_course_or_404(db, course_id)
    if not can_manage_course(user, course):
        raise Forbidden("Only the course owner or an administrator can do this.")
    return course


def active_enrollment(db: Session, user_id: int, course_id: int) -> Enrollment | None:
    return db.scalar(
        select(Enrollment).where(Enrollment.student_id == user_id, Enrollment.course_id == course_id, Enrollment.status == "ACTIVE")
    )


def can_view_course(user: User | None, course: Course) -> bool:
    return course.status == "PUBLISHED" or can_manage_course(user, course)


def lesson_access(db: Session, user: User | None, lesson: Lesson) -> str | None:
    """Returns 'manage', 'enrolled', 'preview' or None."""
    course = lesson.module.course
    if can_manage_course(user, course):
        return "manage"
    if not lesson.is_published:
        return None
    if lesson.is_preview and course.status == "PUBLISHED":
        return "preview"
    if user and course.status in ("PUBLISHED", "ARCHIVED") and active_enrollment(db, user.id, course.id):
        return "enrolled"
    return None


def require_course_participant(db: Session, user: User, course: Course) -> str:
    """Manager or actively enrolled student; returns 'manage' / 'enrolled'."""
    if can_manage_course(user, course):
        return "manage"
    if active_enrollment(db, user.id, course.id) and course.status in ("PUBLISHED", "ARCHIVED"):
        return "enrolled"
    raise Forbidden("You need to be enrolled in this course.")
