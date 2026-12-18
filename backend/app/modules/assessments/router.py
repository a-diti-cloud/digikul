from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.errors import Forbidden, NotFound
from app.modules.assessments import service
from app.modules.assessments.schemas import GradeRequest, QuizCreate, QuizUpdate, SubmitRequest
from app.modules.users.models import User
from app.shared.access import active_enrollment, can_manage_course, get_course_or_404, require_course_participant, require_manage

router = APIRouter(tags=["assessments"])


@router.post("/courses/{course_id}/quizzes", status_code=201)
def create_quiz(course_id: int, data: QuizCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = service.create_quiz(db, require_manage(db, user, course_id), data)
    return service.quiz_dict(quiz, True)


@router.get("/courses/{course_id}/quizzes")
def list_quizzes(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = get_course_or_404(db, course_id)
    require_course_participant(db, user, course)
    return service.list_for_course(db, user, course)


@router.get("/courses/{course_id}/quiz-attempts/pending")
def pending(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_manage(db, user, course_id)
    return service.pending_for_course(db, course_id)


@router.get("/quizzes/{quiz_id}")
def get_quiz(quiz_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = service.get_quiz(db, quiz_id)
    course = service.course_of(db, quiz)
    if can_manage_course(user, course):
        return service.quiz_dict(quiz, True)
    if not quiz.is_published or not active_enrollment(db, user.id, course.id):
        raise NotFound("Quiz not found.")
    atts = service.attempts_for(db, quiz, user, False, None)
    scores = [a["total_score"] for a in atts if a["total_score"] is not None]
    return service.quiz_dict(quiz, False, len(atts), max(scores) if scores else None)


@router.patch("/quizzes/{quiz_id}")
def update_quiz(quiz_id: int, data: QuizUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = service.get_quiz(db, quiz_id)
    course = require_manage(db, user, quiz.course_id)
    return service.quiz_dict(service.update_quiz(db, course, quiz, data), True)


@router.post("/quizzes/{quiz_id}/attempts", status_code=201)
def start(quiz_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.start_attempt(db, user, service.get_quiz(db, quiz_id))


@router.get("/quizzes/{quiz_id}/attempts")
def attempts(quiz_id: int, status: str | None = Query(None, pattern="^(IN_PROGRESS|PENDING_REVIEW|GRADED)$"),
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = service.get_quiz(db, quiz_id)
    course = service.course_of(db, quiz)
    return service.attempts_for(db, quiz, user, can_manage_course(user, course), status)


@router.post("/attempts/{attempt_id}/submit")
def submit(attempt_id: int, data: SubmitRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    attempt = service.submit_attempt(db, user, service.get_attempt(db, attempt_id), data)
    return service.attempt_dict(attempt)


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = service.get_attempt(db, attempt_id)
    course = service.course_of(db, a.quiz)
    if a.student_id != user.id and not can_manage_course(user, course):
        raise NotFound("Attempt not found.")
    d = service.attempt_dict(a)
    d["student_name"] = db.get(User, a.student_id).full_name
    return d


@router.put("/attempts/{attempt_id}/grade")
def grade(attempt_id: int, data: GradeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = service.get_attempt(db, attempt_id)
    require_manage(db, user, a.quiz.course_id)
    return service.attempt_dict(service.grade_attempt(db, user, a, data))
