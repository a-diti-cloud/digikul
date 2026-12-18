from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assessments.models import Quiz, QuizAttempt
from app.modules.assignments.models import Assignment, Submission
from app.modules.courses.models import Course
from app.modules.enrollments.models import Enrollment


def _pct(earned: float, maximum: float) -> float | None:
    return round(100 * earned / maximum, 1) if maximum else None


def student_course_grades(db: Session, student_id: int, course_id: int) -> dict:
    """Quiz scores and assignment grades are kept separate; overall is a points-weighted blend of graded items only."""
    quizzes, q_earned, q_max = [], 0.0, 0.0
    for q in db.scalars(select(Quiz).where(Quiz.course_id == course_id, Quiz.is_published.is_(True)).order_by(Quiz.id)).all():
        atts = db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == q.id, QuizAttempt.student_id == student_id)).all()
        graded = [a for a in atts if a.total_score is not None]
        best = max((a.total_score for a in graded), default=None)  # best graded attempt counts
        maxs = sum(x.points for x in q.questions)
        quizzes.append({"quiz_id": q.id, "title": q.title, "attempts": len(atts), "pending_review": sum(a.status == "PENDING_REVIEW" for a in atts),
                        "best_score": best, "max_score": maxs, "percent": _pct(best, maxs) if best is not None else None})
        if best is not None:
            q_earned += best
            q_max += maxs
    assignments, a_earned, a_max = [], 0.0, 0.0
    for a in db.scalars(select(Assignment).where(Assignment.course_id == course_id, Assignment.is_published.is_(True)).order_by(Assignment.id)).all():
        latest = db.scalar(select(Submission).where(Submission.assignment_id == a.id, Submission.student_id == student_id).order_by(Submission.attempt_no.desc()).limit(1))
        pts = latest.points if latest else None
        assignments.append({"assignment_id": a.id, "title": a.title, "submitted": bool(latest), "is_late": bool(latest and latest.is_late), "points": pts,
                            "max_points": a.max_points, "percent": _pct(pts, a.max_points) if pts is not None else None, "feedback": latest.feedback if latest else None})
        if pts is not None:
            a_earned += pts
            a_max += a.max_points
    return {"quizzes": quizzes, "assignments": assignments, "quiz_percent": _pct(q_earned, q_max), "assignment_percent": _pct(a_earned, a_max),
            "overall_percent": _pct(q_earned + a_earned, q_max + a_max)}


def my_grades(db: Session, student_id: int) -> list[dict]:
    ids = list(dict.fromkeys(db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == student_id).order_by(Enrollment.id.desc())).all()))
    out = []
    for cid in ids:  # includes courses the student has since left: history is preserved
        c = db.get(Course, cid)
        out.append({"course_id": cid, "course_title": c.title, **student_course_grades(db, student_id, cid)})
    return out


def course_summary(db: Session, course_id: int) -> list[dict]:
    rows = db.scalars(select(Enrollment).where(Enrollment.course_id == course_id)).all()
    seen, out = set(), []
    for e in rows:
        if e.student_id in seen:
            continue
        seen.add(e.student_id)
        g = student_course_grades(db, e.student_id, course_id)
        out.append({"student_id": e.student_id, "student_name": e.student.full_name, "student_email": e.student.email,
                    "enrollment_status": "ACTIVE" if any(x.student_id == e.student_id and x.status == "ACTIVE" for x in rows) else "UNENROLLED",
                    "quiz_percent": g["quiz_percent"], "assignment_percent": g["assignment_percent"], "overall_percent": g["overall_percent"],
                    "pending_quiz_reviews": sum(q["pending_review"] for q in g["quizzes"])})
    return out
