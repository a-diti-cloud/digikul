from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.modules.assignments.models import Assignment, Submission
from app.modules.enrollments.models import Enrollment
from app.modules.notifications.models import Notification


def notify(db: Session, user_id: int, type_: str, title: str, body: str | None = None, link: str | None = None, dedupe_key: str | None = None) -> None:
    """Adds a notification to the current transaction (caller commits). Skips duplicates by dedupe_key."""
    if dedupe_key:
        exists = db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.dedupe_key == dedupe_key))
        if exists:
            return
    db.add(Notification(user_id=user_id, type=type_, title=title, body=body, link=link, dedupe_key=dedupe_key))


def notify_course_students(db: Session, course_id: int, type_: str, title: str, body: str | None = None, link: str | None = None, dedupe_prefix: str | None = None) -> int:
    ids = db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course_id, Enrollment.status == "ACTIVE")).all()
    for sid in ids:
        notify(db, sid, type_, title, body, link, f"{dedupe_prefix}:{sid}" if dedupe_prefix else None)
    return len(ids)


def generate_deadline_notifications(db: Session, user_id: int, hours: int = 48) -> None:
    """Creates 'upcoming deadline' notifications on demand for assignments the student has not submitted."""
    now = utcnow()
    rows = db.execute(
        select(Assignment)
        .join(Enrollment, Enrollment.course_id == Assignment.course_id)
        .where(
            Enrollment.student_id == user_id,
            Enrollment.status == "ACTIVE",
            Assignment.is_published.is_(True),
            Assignment.due_at.is_not(None),
            Assignment.due_at > now,
            Assignment.due_at <= now + timedelta(hours=hours),
        )
    ).scalars().all()
    for a in rows:
        submitted = db.scalar(select(Submission.id).where(Submission.assignment_id == a.id, Submission.student_id == user_id).limit(1))
        if not submitted:
            notify(db, user_id, "DEADLINE", f"Deadline soon: {a.title}", f"Due {a.due_at:%d %b %Y, %H:%M} UTC", f"#/assignment/{a.id}", f"deadline:{a.id}")
    try:
        db.commit()
    except IntegrityError:  # concurrent request created the same notification
        db.rollback()
