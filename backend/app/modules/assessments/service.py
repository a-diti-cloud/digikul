from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.db.base import utcnow
from app.modules.assessments.models import Question, Quiz, QuizAttempt, QuizOption, SubmittedAnswer
from app.modules.assessments.schemas import GradeRequest, QuizCreate, QuizUpdate, SubmitRequest
from app.modules.courses.models import Course
from app.modules.notifications.service import notify, notify_course_students
from app.modules.users.models import User
from app.shared.access import active_enrollment, can_manage_course

GRACE = timedelta(seconds=15)


def get_quiz(db: Session, quiz_id: int) -> Quiz:
    q = db.get(Quiz, quiz_id)
    if not q:
        raise NotFound("Quiz not found.")
    return q


def get_attempt(db: Session, attempt_id: int) -> QuizAttempt:
    a = db.get(QuizAttempt, attempt_id)
    if not a:
        raise NotFound("Attempt not found.")
    return a


def course_of(db: Session, quiz: Quiz) -> Course:
    return db.get(Course, quiz.course_id)


def _student_gate(db: Session, user: User, quiz: Quiz) -> Course:
    course = course_of(db, quiz)
    if not quiz.is_published or course.status not in ("PUBLISHED", "ARCHIVED"):
        raise NotFound("Quiz not found.")
    if not active_enrollment(db, user.id, course.id):
        raise Forbidden("Enroll in this course to take this quiz.", "enrollment_required")
    return course


def create_quiz(db: Session, course: Course, data: QuizCreate) -> Quiz:
    quiz = Quiz(course_id=course.id, title=data.title, description=data.description, time_limit_minutes=data.time_limit_minutes,
                max_attempts=data.max_attempts, is_published=data.is_published)
    for pos, qi in enumerate(data.questions, start=1):
        q = Question(kind=qi.kind, text=qi.text, points=qi.points, position=pos)
        if qi.kind == "MCQ":
            q.options = [QuizOption(text=o.text, is_correct=o.is_correct) for o in qi.options]
        elif qi.kind == "TRUE_FALSE":
            q.options = [QuizOption(text="True", is_correct=qi.correct_bool is True), QuizOption(text="False", is_correct=qi.correct_bool is False)]
        quiz.questions.append(q)
    db.add(quiz)
    db.flush()
    if quiz.is_published:
        notify_course_students(db, course.id, "QUIZ", f"New quiz: {quiz.title}", course.title, f"#/quiz/{quiz.id}", f"quiz:{quiz.id}")
    db.commit()
    return quiz


def update_quiz(db: Session, course: Course, quiz: Quiz, data: QuizUpdate) -> Quiz:
    was = quiz.is_published
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is None and k in ("title", "max_attempts", "is_published"):
            continue
        setattr(quiz, k, v)
    if quiz.is_published and not was:
        notify_course_students(db, course.id, "QUIZ", f"New quiz: {quiz.title}", course.title, f"#/quiz/{quiz.id}", f"quiz:{quiz.id}")
    db.commit()
    return quiz


def quiz_dict(quiz: Quiz, manager: bool, attempts_used: int | None = None, best: float | None = None) -> dict:
    d = {"id": quiz.id, "course_id": quiz.course_id, "title": quiz.title, "description": quiz.description, "time_limit_minutes": quiz.time_limit_minutes,
         "max_attempts": quiz.max_attempts, "is_published": quiz.is_published, "question_count": len(quiz.questions),
         "max_score": sum(q.points for q in quiz.questions)}
    if attempts_used is not None:
        d.update(attempts_used=attempts_used, attempts_left=max(quiz.max_attempts - attempts_used, 0), best_score=best)
    if manager:
        d["questions"] = [{"id": q.id, "kind": q.kind, "text": q.text, "points": q.points,
                           "options": [{"id": o.id, "text": o.text, "is_correct": o.is_correct} for o in q.options]} for q in quiz.questions]
    return d


def student_questions(quiz: Quiz) -> list[dict]:
    """Never includes is_correct."""
    return [{"id": q.id, "kind": q.kind, "text": q.text, "points": q.points, "options": [{"id": o.id, "text": o.text} for o in q.options]} for q in quiz.questions]


def list_for_course(db: Session, user: User, course: Course) -> list[dict]:
    manager = can_manage_course(user, course)
    quizzes = db.scalars(select(Quiz).where(Quiz.course_id == course.id).order_by(Quiz.id)).all()
    out = []
    for q in quizzes:
        if manager:
            out.append(quiz_dict(q, False))
        elif q.is_published:
            atts = db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == q.id, QuizAttempt.student_id == user.id)).all()
            scores = [a.total_score for a in atts if a.total_score is not None]
            out.append(quiz_dict(q, False, len(atts), max(scores) if scores else None))
    return out


def _deadline(attempt: QuizAttempt, quiz: Quiz):
    return attempt.started_at + timedelta(minutes=quiz.time_limit_minutes) if quiz.time_limit_minutes else None


def _timeout(attempt: QuizAttempt) -> None:
    attempt.status, attempt.timed_out = "GRADED", True
    attempt.submitted_at = _deadline(attempt, attempt.quiz) or utcnow()
    attempt.auto_score = attempt.manual_score = 0
    attempt.total_score = 0


def start_attempt(db: Session, user: User, quiz: Quiz) -> dict:
    _student_gate(db, user, quiz)
    db.execute(select(Quiz.id).where(Quiz.id == quiz.id).with_for_update())  # serialises concurrent starts on PostgreSQL
    attempts = list(db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id, QuizAttempt.student_id == user.id)).all())
    now = utcnow()
    for a in attempts:
        if a.status == "IN_PROGRESS":
            dl = _deadline(a, quiz)
            if dl and now > dl + GRACE:
                _timeout(a)
            else:
                db.commit()
                return attempt_start_payload(quiz, a)  # resume the open attempt; does not use another slot
    if len(attempts) >= quiz.max_attempts:
        db.commit()
        raise Conflict(f"You have used all {quiz.max_attempts} attempt(s) for this quiz.", "attempt_limit_reached")
    attempt = QuizAttempt(quiz_id=quiz.id, student_id=user.id, attempt_no=max([a.attempt_no for a in attempts], default=0) + 1,
                          max_score=sum(q.points for q in quiz.questions))
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("Could not start the attempt; please retry.", "attempt_conflict")
    return attempt_start_payload(quiz, attempt)


def attempt_start_payload(quiz: Quiz, attempt: QuizAttempt) -> dict:
    dl = _deadline(attempt, quiz)
    return {"attempt_id": attempt.id, "attempt_no": attempt.attempt_no, "started_at": attempt.started_at, "deadline": dl,
            "time_limit_minutes": quiz.time_limit_minutes, "title": quiz.title, "questions": student_questions(quiz)}


def submit_attempt(db: Session, user: User, attempt: QuizAttempt, data: SubmitRequest) -> QuizAttempt:
    if attempt.student_id != user.id:
        raise NotFound("Attempt not found.")
    db.execute(select(QuizAttempt.id).where(QuizAttempt.id == attempt.id).with_for_update())
    db.refresh(attempt)
    if attempt.status != "IN_PROGRESS":
        raise Conflict("This attempt has already been submitted.", "already_submitted")
    quiz = attempt.quiz
    dl = _deadline(attempt, quiz)
    if dl and utcnow() > dl + GRACE:
        _timeout(attempt)
        db.commit()
        raise AppError("Time limit exceeded; the attempt was closed with no score.", "time_expired")
    questions = {q.id: q for q in quiz.questions}
    given = {}
    for a in data.answers:
        if a.question_id not in questions:
            raise AppError("Answer refers to a question outside this quiz.", "invalid_question")
        if a.question_id in given:
            raise AppError("Duplicate answer for a question.", "duplicate_answer")
        given[a.question_id] = a
    auto, pending = 0.0, False
    for q in quiz.questions:
        a = given.get(q.id)
        sa = SubmittedAnswer(attempt_id=attempt.id, question_id=q.id)
        if q.kind == "DESCRIPTIVE":
            text = (a.answer_text or "").strip() if a else ""
            sa.answer_text = text or None
            if text:
                pending = True  # points stay NULL until an instructor grades it
            else:
                sa.points_awarded = 0
        else:
            opt = next((o for o in q.options if a and o.id == a.selected_option_id), None)
            if a and a.selected_option_id is not None and not opt:
                raise AppError("Selected option does not belong to the question.", "invalid_option")
            sa.selected_option_id = opt.id if opt else None
            sa.is_correct = bool(opt and opt.is_correct)
            sa.points_awarded = q.points if sa.is_correct else 0
            auto += sa.points_awarded
        db.add(sa)
    attempt.auto_score, attempt.submitted_at = auto, utcnow()
    attempt.manual_score = 0
    course = course_of(db, quiz)
    if pending:
        attempt.status, attempt.total_score = "PENDING_REVIEW", None
        notify(db, course.owner_id, "QUIZ_REVIEW", f"Quiz needs grading: {quiz.title}", f"{user.full_name} submitted descriptive answers.", f"#/teach/{course.id}")
    else:
        attempt.status, attempt.total_score = "GRADED", auto
        notify(db, user.id, "QUIZ_RESULT", f"Quiz graded: {quiz.title}", f"Score {auto:g}/{attempt.max_score:g}", f"#/quiz/{quiz.id}")
    db.commit()
    return attempt


def grade_attempt(db: Session, grader: User, attempt: QuizAttempt, data: GradeRequest) -> QuizAttempt:
    if attempt.status == "IN_PROGRESS":
        raise Conflict("This attempt has not been submitted yet.", "not_submitted")
    by_id = {a.id: a for a in attempt.answers}
    for g in data.grades:
        a = by_id.get(g.answer_id)
        if not a:
            raise AppError("Answer does not belong to this attempt.", "invalid_answer")
        if a.question.kind != "DESCRIPTIVE":
            raise AppError("Only descriptive answers are graded manually.", "not_descriptive")
        if g.points > a.question.points:
            raise AppError(f"Points cannot exceed {a.question.points:g} for this question.", "points_too_high")
        a.points_awarded, a.feedback = g.points, g.feedback
    if data.feedback is not None:
        attempt.feedback = data.feedback
    desc = [a for a in attempt.answers if a.question.kind == "DESCRIPTIVE"]
    attempt.manual_score = sum(a.points_awarded or 0 for a in desc)
    if all(a.points_awarded is not None for a in desc):
        was_graded = attempt.status == "GRADED"
        attempt.status = "GRADED"
        attempt.total_score = attempt.auto_score + attempt.manual_score  # automatic + manual combined
        if not was_graded:
            notify(db, attempt.student_id, "QUIZ_RESULT", f"Quiz graded: {attempt.quiz.title}", f"Score {attempt.total_score:g}/{attempt.max_score:g}", f"#/quiz/{attempt.quiz_id}")
    db.commit()
    return attempt


def attempt_dict(attempt: QuizAttempt, include_answers: bool = True) -> dict:
    d = {"id": attempt.id, "quiz_id": attempt.quiz_id, "quiz_title": attempt.quiz.title, "student_id": attempt.student_id,
         "student_name": None, "attempt_no": attempt.attempt_no, "status": attempt.status, "started_at": attempt.started_at,
         "submitted_at": attempt.submitted_at, "auto_score": attempt.auto_score, "manual_score": attempt.manual_score,
         "total_score": attempt.total_score, "max_score": attempt.max_score, "feedback": attempt.feedback, "timed_out": attempt.timed_out}
    if include_answers:
        d["answers"] = [{"id": a.id, "question_id": a.question_id, "question_text": a.question.text, "kind": a.question.kind, "max_points": a.question.points,
                         "selected_option_id": a.selected_option_id, "answer_text": a.answer_text, "is_correct": a.is_correct,
                         "points_awarded": a.points_awarded, "feedback": a.feedback} for a in attempt.answers]
    return d


def attempts_for(db: Session, quiz: Quiz, user: User, manager: bool, status: str | None) -> list[dict]:
    stmt = select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id).order_by(QuizAttempt.id.desc())
    if not manager:
        stmt = stmt.where(QuizAttempt.student_id == user.id)
    if status:
        stmt = stmt.where(QuizAttempt.status == status)
    out = []
    for a in db.scalars(stmt).all():
        d = attempt_dict(a, include_answers=False)
        d["student_name"] = db.get(User, a.student_id).full_name
        out.append(d)
    return out


def pending_for_course(db: Session, course_id: int) -> list[dict]:
    rows = db.scalars(select(QuizAttempt).join(Quiz, Quiz.id == QuizAttempt.quiz_id).where(Quiz.course_id == course_id, QuizAttempt.status == "PENDING_REVIEW")
                      .order_by(QuizAttempt.submitted_at)).all()
    out = []
    for a in rows:
        d = attempt_dict(a, include_answers=False)
        d["student_name"] = db.get(User, a.student_id).full_name
        out.append(d)
    return out
