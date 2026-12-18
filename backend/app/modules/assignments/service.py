from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.db.base import utcnow
from app.modules.assignments.models import Assignment, Submission
from app.modules.assignments.schemas import AssignmentCreate, AssignmentUpdate, SubmissionGrade
from app.modules.courses.models import Course
from app.modules.notifications.service import notify, notify_course_students
from app.modules.users.models import User
from app.shared import storage
from app.shared.access import active_enrollment, can_manage_course


def get_assignment(db: Session, assignment_id: int) -> Assignment:
    a = db.get(Assignment, assignment_id)
    if not a:
        raise NotFound("Assignment not found.")
    return a


def get_submission(db: Session, submission_id: int) -> Submission:
    s = db.get(Submission, submission_id)
    if not s:
        raise NotFound("Submission not found.")
    return s


def create_assignment(db: Session, course: Course, data: AssignmentCreate) -> Assignment:
    a = Assignment(course_id=course.id, **data.model_dump())
    db.add(a)
    db.flush()
    if a.is_published:
        notify_course_students(db, course.id, "ASSIGNMENT", f"New assignment: {a.title}", course.title, f"#/assignment/{a.id}", f"assignment:{a.id}")
    db.commit()
    return a


def update_assignment(db: Session, course: Course, a: Assignment, data: AssignmentUpdate) -> Assignment:
    was = a.is_published
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is None and k not in ("due_at",):
            continue
        setattr(a, k, v)
    if not (a.accepts_text or a.accepts_file):
        raise AppError("At least one submission format must be accepted.", "no_format")
    if a.is_published and not was:
        notify_course_students(db, course.id, "ASSIGNMENT", f"New assignment: {a.title}", course.title, f"#/assignment/{a.id}", f"assignment:{a.id}")
    db.commit()
    return a


def student_visible(db: Session, user: User, a: Assignment) -> Course:
    course = db.get(Course, a.course_id)
    if not a.is_published or course.status not in ("PUBLISHED", "ARCHIVED"):
        raise NotFound("Assignment not found.")
    if not active_enrollment(db, user.id, course.id):
        raise Forbidden("Enroll in this course to access this assignment.", "enrollment_required")
    return course


def submit(db: Session, user: User, a: Assignment, text: str | None, file: UploadFile | None) -> Submission:
    course = student_visible(db, user, a)
    text = (text or "").strip() or None
    has_file = bool(file and file.filename)
    if not text and not has_file:
        raise AppError("Provide a text answer or a file.", "empty_submission")
    if text and not a.accepts_text:
        raise AppError("This assignment does not accept text submissions.", "text_not_accepted")
    if has_file and not a.accepts_file:
        raise AppError("This assignment does not accept file submissions.", "file_not_accepted")
    now = utcnow()
    late = bool(a.due_at and now > a.due_at)
    if late and not a.allow_late:
        raise AppError("The deadline has passed and late submissions are not allowed.", "deadline_passed")
    db.execute(select(Assignment.id).where(Assignment.id == a.id).with_for_update())  # serialise concurrent submissions
    used = db.scalar(select(func.count()).select_from(Submission).where(Submission.assignment_id == a.id, Submission.student_id == user.id)) or 0
    if used >= a.max_submissions:
        db.rollback()
        msg = "Resubmission is not allowed for this assignment." if a.max_submissions == 1 else f"You have used all {a.max_submissions} submissions."
        raise Conflict(msg, "submission_limit_reached")
    rel = original = None
    if has_file:
        rel, original = storage.save_upload(file, "submissions")
    s = Submission(assignment_id=a.id, student_id=user.id, attempt_no=used + 1, text_content=text, file_path=rel, original_filename=original, is_late=late)
    db.add(s)
    notify(db, course.owner_id, "SUBMISSION", f"New submission: {a.title}", f"{user.full_name} submitted.", f"#/teach/{course.id}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("Submission conflict; please retry.", "submission_conflict")
    return s


def submission_dict(s: Submission, student_name: str | None = None) -> dict:
    return {"id": s.id, "assignment_id": s.assignment_id, "student_id": s.student_id, "student_name": student_name, "attempt_no": s.attempt_no,
            "text_content": s.text_content, "has_file": bool(s.file_path), "original_filename": s.original_filename, "submitted_at": s.submitted_at,
            "is_late": s.is_late, "points": s.points, "feedback": s.feedback, "graded_at": s.graded_at}


def list_submissions(db: Session, a: Assignment, user: User, manager: bool) -> list[dict]:
    stmt = select(Submission).where(Submission.assignment_id == a.id).order_by(Submission.submitted_at.desc(), Submission.id.desc())
    if not manager:
        stmt = stmt.where(Submission.student_id == user.id)
    return [submission_dict(s, db.get(User, s.student_id).full_name) for s in db.scalars(stmt).all()]


def grade(db: Session, grader: User, s: Submission, a: Assignment, data: SubmissionGrade) -> Submission:
    if data.points > a.max_points:
        raise AppError(f"Points cannot exceed {a.max_points:g}.", "points_too_high")
    s.points, s.feedback, s.graded_at, s.graded_by = data.points, data.feedback, utcnow(), grader.id
    notify(db, s.student_id, "GRADE", f"Assignment graded: {a.title}", f"Score {data.points:g}/{a.max_points:g}" + (f" — {data.feedback[:200]}" if data.feedback else ""), f"#/assignment/{a.id}")
    db.commit()
    return s


def can_view_submission(db: Session, user: User, s: Submission) -> bool:
    a = db.get(Assignment, s.assignment_id)
    return s.student_id == user.id or can_manage_course(user, db.get(Course, a.course_id))
