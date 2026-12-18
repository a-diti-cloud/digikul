from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, NotFound
from app.db.base import utcnow
from app.modules.content.models import Lesson, Module
from app.modules.courses.models import Course
from app.modules.enrollments.models import Enrollment
from app.modules.progress.models import LessonProgress
from app.shared.access import active_enrollment


def course_progress(db: Session, student_id: int, course_id: int) -> dict:
    lessons = db.execute(
        select(Lesson, Module.title).join(Module, Module.id == Lesson.module_id)
        .where(Module.course_id == course_id, Lesson.is_published.is_(True)).order_by(Module.position, Module.id, Lesson.position, Lesson.id)
    ).all()
    done = {p.lesson_id: p.completed_at for p in db.scalars(select(LessonProgress).where(LessonProgress.student_id == student_id, LessonProgress.course_id == course_id)).all()}
    required = [(l, mt) for l, mt in lessons if l.is_required]
    completed_required = [l for l, _ in required if l.id in done]
    pending = [{"lesson_id": l.id, "title": l.title, "module_title": mt} for l, mt in required if l.id not in done]
    percent = round(100 * len(completed_required) / len(required), 1) if required else 0.0
    return {
        "course_id": course_id,
        "percent": percent,
        "completed_count": len(completed_required),
        "required_count": len(required),
        "is_complete": bool(required) and not pending,
        "completed": [{"lesson_id": l.id, "title": l.title, "completed_at": done[l.id]} for l, _ in lessons if l.id in done],
        "pending": pending,
        "resume_lesson_id": pending[0]["lesson_id"] if pending else None,
    }


def complete_lesson(db: Session, student_id: int, lesson: Lesson) -> LessonProgress:
    course = lesson.module.course
    if not lesson.is_published or course.status not in ("PUBLISHED", "ARCHIVED"):
        raise NotFound("Lesson not found.")
    # Previewing never completes anything: an ACTIVE enrollment is required.
    if not active_enrollment(db, student_id, course.id):
        raise Forbidden("Enroll in this course to track progress.", "enrollment_required")
    existing = db.scalar(select(LessonProgress).where(LessonProgress.student_id == student_id, LessonProgress.lesson_id == lesson.id))
    if existing:
        return existing
    p = LessonProgress(student_id=student_id, lesson_id=lesson.id, course_id=course.id, completed_at=utcnow())
    db.add(p)
    db.commit()
    return p


def uncomplete_lesson(db: Session, student_id: int, lesson: Lesson) -> None:
    if not active_enrollment(db, student_id, lesson.module.course_id):
        raise Forbidden("Enroll in this course to track progress.", "enrollment_required")
    p = db.scalar(select(LessonProgress).where(LessonProgress.student_id == student_id, LessonProgress.lesson_id == lesson.id))
    if p:
        db.delete(p)
        db.commit()


def ever_enrolled(db: Session, student_id: int, course_id: int) -> bool:
    return bool(db.scalar(select(Enrollment.id).where(Enrollment.student_id == student_id, Enrollment.course_id == course_id).limit(1)))


def history(db: Session, student_id: int) -> list[dict]:
    rows = db.execute(
        select(LessonProgress, Lesson.title, Course.title, Course.id)
        .join(Lesson, Lesson.id == LessonProgress.lesson_id).join(Course, Course.id == LessonProgress.course_id)
        .where(LessonProgress.student_id == student_id).order_by(LessonProgress.completed_at.desc())
    ).all()
    return [{"lesson_id": p.lesson_id, "lesson_title": lt, "course_id": cid, "course_title": ct, "completed_at": p.completed_at} for p, lt, ct, cid in rows]
