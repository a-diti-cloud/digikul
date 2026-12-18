from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.db.base import utcnow
from app.modules.content.models import Lesson, Module
from app.modules.courses.models import Announcement, Category, Course, CourseSession
from app.modules.courses.schemas import (AnnouncementCreate, CourseCreate, CourseOut, CourseUpdate, SessionCreate)
from app.modules.enrollments.models import Enrollment
from app.modules.notifications.service import notify_course_students
from app.modules.users.models import User
from app.shared.audit import audit


def to_out(db: Session, courses: list[Course]) -> list[CourseOut]:
    ids = [c.id for c in courses]
    enr, les = {}, {}
    if ids:
        enr = dict(db.execute(select(Enrollment.course_id, func.count()).where(Enrollment.course_id.in_(ids), Enrollment.status == "ACTIVE").group_by(Enrollment.course_id)).all())
        les = dict(db.execute(select(Module.course_id, func.count(Lesson.id)).join(Lesson, Lesson.module_id == Module.id).where(Module.course_id.in_(ids), Lesson.is_published.is_(True)).group_by(Module.course_id)).all())
    return [CourseOut.model_validate(c).model_copy(update={"enrollment_count": enr.get(c.id, 0), "lesson_count": les.get(c.id, 0)}) for c in courses]


def search_published(q: str | None, category_id: int | None, delivery_mode: str | None):
    stmt = select(Course).where(Course.status == "PUBLISHED").order_by(Course.published_at.desc().nullslast(), Course.id.desc())
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Course.title.ilike(like), Course.description.ilike(like)))
    if category_id:
        stmt = stmt.where(Course.category_id == category_id)
    if delivery_mode:
        stmt = stmt.where(Course.delivery_mode == delivery_mode)
    return stmt


def _check_category(db: Session, category_id: int | None):
    if category_id is not None and not db.get(Category, category_id):
        raise AppError("Unknown category.", "invalid_category")


def create_course(db: Session, user: User, data: CourseCreate) -> Course:
    _check_category(db, data.category_id)
    course = Course(owner_id=user.id, **data.model_dump())
    db.add(course)
    db.flush()
    audit(db, user.id, "course.create", "course", course.id, course.title)
    db.commit()
    db.refresh(course)
    return course


def update_course(db: Session, course: Course, data: CourseUpdate) -> Course:
    values = data.model_dump(exclude_unset=True)
    if "category_id" in values:
        _check_category(db, values["category_id"])
    for k, v in values.items():
        if v is None and k in ("title", "delivery_mode"):
            continue
        setattr(course, k, v)
    db.commit()
    return course


def publish(db: Session, user: User, course: Course) -> Course:
    if course.status != "DRAFT":
        raise AppError(f"Only DRAFT courses can be published (current: {course.status}).", "invalid_transition")
    course.status, course.published_at = "PUBLISHED", utcnow()
    audit(db, user.id, "course.publish", "course", course.id)
    db.commit()
    return course


def archive(db: Session, user: User, course: Course) -> Course:
    if course.status != "PUBLISHED":
        raise AppError(f"Only PUBLISHED courses can be archived (current: {course.status}).", "invalid_transition")
    course.status = "ARCHIVED"
    audit(db, user.id, "course.archive", "course", course.id)
    db.commit()
    return course


def add_session(db: Session, course: Course, data: SessionCreate) -> CourseSession:
    if course.delivery_mode != "INSTRUCTOR_LED":
        raise AppError("Sessions can only be scheduled for INSTRUCTOR_LED courses.", "not_instructor_led")
    s = CourseSession(course_id=course.id, **data.model_dump())
    db.add(s)
    notify_course_students(db, course.id, "SESSION", f"New session: {data.title}", f"{data.starts_at:%d %b %Y, %H:%M} UTC", f"#/course/{course.id}")
    db.commit()
    return s


def delete_session(db: Session, course: Course, session_id: int) -> None:
    s = db.get(CourseSession, session_id)
    if not s or s.course_id != course.id:
        raise NotFound("Session not found.")
    db.delete(s)
    db.commit()


def post_announcement(db: Session, user: User, course: Course, data: AnnouncementCreate) -> Announcement:
    a = Announcement(course_id=course.id, author_id=user.id, **data.model_dump())
    db.add(a)
    notify_course_students(db, course.id, "ANNOUNCEMENT", f"{course.title}: {data.title}", data.body[:300], f"#/course/{course.id}")
    db.commit()
    return a
